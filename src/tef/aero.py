"""Aerodynamic model: VLM lift/stability, component drag build-up, area-rule wave drag, vortex lift."""
import numpy as np
from . import vlm
from .atmos import isa
from .wavedrag import mach_cut_drag

MS = [1.0, 1.1, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.5]


def planform(v):
    w = np.array(v["wing"], float)
    s = np.concatenate([[0.0], w[:, 0]]); c = np.concatenate([[w[0, 2]], w[:, 2]]); xl = np.concatenate([[w[0, 1]], w[:, 1]])
    S = 2 * np.trapezoid(c, s)
    b = 2 * w[-1, 0]
    cbar = 2 * np.trapezoid(c ** 2, s) / S
    # LE position of the MAC from root chord distribution
    xmac = 2 * np.trapezoid(xl * c, s) / S
    qc = xl + 0.25 * c
    sweep_c4 = np.degrees(np.arctan((qc[-1] - qc[-2]) / (s[-1] - s[-2])))
    sweep_le = np.degrees(np.arctan((xl[-1] - xl[-2]) / (s[-1] - s[-2])))
    return dict(S=S, b=b, AR=b * b / S, cbar=cbar, xmac=xmac, sweep_c4=sweep_c4, sweep_le=sweep_le,
                tc=float(np.average(w[:, 3], weights=c[1:])), taper=w[-1, 2] / w[0, 2])


class Aero:
    def __init__(self, v, ac, surfaces):
        self.v, self.ac = v, ac
        self.pf = planform(v)
        self.S, self.cbar = self.pf["S"], self.pf["cbar"]
        self.tail_total = {"htail": None}
        self.swet, self.swet_parts = ac.wetted_area()
        self.surfaces = surfaces
        self._wave_table()

    # ---------- wave drag (Mach cuts) ----------
    def _wave_table(self):
        pts, dv = self.ac.occupancy()
        self.volume = len(pts) * dv
        self.pts, self.dv = pts, dv
        self.wd = []
        for M in MS:
            self.wd.append(mach_cut_drag(pts, dv, M) / self.S)
        self.cdw1 = self.wd[0]

    def cd_wave(self, M, CL=0.0):
        if M >= 1.0:
            base = float(np.interp(M, MS, self.wd))
            return base * (1 + 0.15 * min(M - 1.0, 0.3) / 0.3 * 0)  # volume wave drag only; lift-wave drag is in K
        pf = self.pf
        lam = np.radians(pf["sweep_c4"])
        mdd = 0.90 / np.cos(lam) - pf["tc"] / np.cos(lam) ** 2 - abs(CL) / (10 * np.cos(lam) ** 3)
        mcrit = mdd - (0.1 / 80) ** (1 / 3)
        if M <= mcrit:
            return 0.0
        return self.cdw1 * ((M - mcrit) / (1 - mcrit)) ** 4

    # ---------- zero-lift friction + form ----------
    def cd0_friction(self, M, h):
        T, p, rho, a, mu = isa(h)
        Vv = M * a
        tot = 0.0
        pf, v = self.pf, self.v
        L = v["length"]
        dmax = 2 * v["body"][3][3]
        fine = L / max(dmax, 1.0)
        spec = [("fuselage", L, "fus"), ("nacelle", 14.0, "nac"), ("wing", pf["cbar"], "wing"), ("htail", 2.3, "wing"),
                ("vtail", 2.7, "wing"), ("canard", 1.5, "wing")]
        lam = np.radians(pf["sweep_c4"])
        for name, l, kind in spec:
            if name not in self.swet_parts:
                continue
            Re = rho * Vv * l / mu
            k = 0.634e-5
            Re = min(Re, 38.21 * (l / k) ** 1.053)
            Cf = 0.455 / (np.log10(Re) ** 2.58 * (1 + 0.144 * M * M) ** 0.65)
            tc = pf["tc"] if name == "wing" else 0.04
            if kind == "wing":
                FF = (1 + 0.6 / 0.3 * tc + 100 * tc ** 4) * (1.34 * max(M, 0.05) ** 0.18 * np.cos(lam) ** 0.28)
                Q = 1.0 if name == "wing" else 1.05
            elif kind == "fus":
                FF = 0.9 + 5 / fine ** 1.5 + fine / 400; Q = 1.0
            else:
                FF = 1 + 0.35 / 5.0; Q = 1.3
            tot += Cf * FF * Q * self.swet_parts[name]
        return 1.05 * tot / self.S  # 5 % leakage and protuberance

    def cd0(self, M, h):
        stores = self.v["stores_cd"] * (1.0 if M < 0.95 else 1.35)
        base = 0.0008 + (0.0004 if M > 1 else 0)
        return 1.08 * (self.cd0_friction(M, h) + self.cd_wave(M)) + stores + base

    # ---------- lift ----------
    def vlm_run(self, alpha=(2.0, 4.0), xref=None):
        xref = xref if xref is not None else self.pf["xmac"] + 0.25 * self.pf["cbar"]
        P = vlm.build(self.surfaces, nch=4, nsp=12)
        r = [vlm.solve(P, a, self.S, self.cbar, xref) for a in alpha]
        return P, r

    def calibrate(self):
        P, r = self.vlm_run()
        da = np.radians(r[1]["CL"] * 0 + 2.0)
        self.cla0 = (r[1]["CL"] - r[0]["CL"]) / da
        self.cl_a0 = r[0]["CL"] - self.cla0 * np.radians(2.0)
        kv = r[1]["CDi"] / r[1]["CL"] ** 2 if r[1]["CL"] > 0 else 0.2
        self.K_vlm = kv
        # real fighters: viscous and leading-edge-suction losses, trim; e_eff about 0.75-0.8
        self.K_sub = 1.25 * max(kv, 1 / (np.pi * self.pf["AR"] * 0.95))
        dcm = (r[1]["Cm"] - r[0]["Cm"]) / (r[1]["CL"] - r[0]["CL"])
        self.dcm_dcl = dcm
        self.xref0 = self.pf["xmac"] + 0.25 * self.pf["cbar"]
        self.x_np_vlm = self.xref0 - dcm * self.cbar
        self.P = P
        self.AR_eff = self.pf["AR"]
        return self

    def cla(self, M):
        pf = self.pf
        A = pf["AR"]; lam = np.radians(pf["sweep_c4"]); lm = np.radians(pf["sweep_le"])
        if M < 0.9:
            b2 = 1 - M * M
            f = 2 * np.pi * A / (2 + np.sqrt(4 + A * A * b2 * (1 + np.tan(lam) ** 2 / b2)))
            f0 = 2 * np.pi * A / (2 + np.sqrt(4 + A * A * (1 + np.tan(lam) ** 2)))
            return self.cla0 * f / f0
        b = np.sqrt(max(M * M - 1, 1e-4))
        sup = 4 / b * (1 - 1 / (2 * A * b)) if A * b > 1 else np.pi * A / 2 * 1.0
        sup = min(sup, 4 / max(b, 0.5)) * 0.96
        sup_val = max(sup * 1.0, 0.8)
        m09 = self.cla(0.89)
        if M <= 1.2:
            t = (M - 0.9) / 0.3
            m12 = self._cla_sup(1.2)
            return (1 - t) * m09 + t * m12
        return self._cla_sup(M)

    def _cla_sup(self, M):
        pf = self.pf
        A = pf["AR"]; b = np.sqrt(M * M - 1)
        return max(0.96 * min(4 / b * (1 - 1 / (2 * A * b)) if A * b > 1 else np.pi * A / 2, 4 / b), 1.0)

    def k_ind(self, M):
        pf = self.pf
        if M < 0.9:
            return self.K_sub / (1.0)
        if M >= 1.2:
            b = np.sqrt(M * M - 1)
            Kc = pf["AR"] * b / (4 * pf["AR"] * b - 2) * np.cos(np.radians(pf["sweep_le"]))
            return max(Kc, 1 / (np.pi * pf["AR"]) * 1.1)
        t = (M - 0.9) / 0.3
        return (1 - t) * self.K_sub + t * self.k_ind(1.2)

    def kv_eff(self, M):
        return self.v["vortex_kv"] * float(np.clip(1.0 - 0.6 * (M - 0.9), 0.35, 1.0))

    def cl_alpha_curve(self, M, alpha_deg):
        a = np.radians(np.asarray(alpha_deg, float))
        Kp = self.cla(M); Kv = self.kv_eff(M)
        ad = np.degrees(a)
        ss = np.clip((ad - 12.0) / 20.0, 0, 1); ss = ss * ss * (3 - 2 * ss)
        return (Kp * np.sin(a) * np.cos(a) ** 2 + Kv * np.cos(a) * np.sin(a) ** 2) * (1 - 0.35 * ss)

    def cl_max(self, M):
        return float(self.cl_alpha_curve(M, self.v["alpha_max"]))

    def alpha_for_cl(self, M, CL):
        al = np.linspace(0, self.v["alpha_max"], 300)
        cl = self.cl_alpha_curve(M, al)
        if CL >= cl.max():
            return float(al[np.argmax(cl)])
        return float(np.interp(CL, cl, al))

    def cd(self, M, h, CL):
        a_deg = self.alpha_for_cl(M, abs(CL))
        a = np.radians(a_deg)
        f = float(np.clip((a_deg - 8) / 14, 0, 1)) ** 1.5 * (1.0 if M < 1.2 else 0.6)
        K = self.k_ind(M)
        cdi = (1 - f) * K * CL ** 2 + f * (K * CL ** 2 * 0.5 + abs(CL) * np.tan(a) * 0.5)
        return self.cd0(M, h) + cdi + self.cd_wave_lift(M, CL)

    def cd_wave_lift(self, M, CL):
        if M < 0.9 or M > 1.0:
            return 0.0
        return 0.0
