"""Stability and control: static margin, linear longitudinal/lateral modes, fly-by-wire LQR for relaxed stability.

Derivatives are semi-empirical (DATCOM/Roskam-style estimates) driven by the VLM and geometry.
"""
import numpy as np
from scipy.linalg import solve_continuous_are
from .atmos import isa, G0
from . import sizing


def tail_geom(v, aero):
    ht = [p for p in aero.ac.parts if p.name == "htail"][0]
    vt = [p for p in aero.ac.parts if p.name == "vtail"][0]
    Sht = 2 * ht.secs[-1, 0] * 0.5 * (ht.secs[0, 2] + ht.secs[-1, 2])
    bh = 2 * ht.secs[-1, 0] + 2 * ht.P0[1]
    Svt = 2 * vt.secs[-1, 0] * 0.5 * (vt.secs[0, 2] + vt.secs[-1, 2])
    x_ht = ht.secs[0, 1] + 0.7 * ht.secs[0, 2]
    x_vt = vt.secs[0, 1] + 0.5 * vt.secs[0, 2]
    z_vt = vt.P0[2] + 0.5 * vt.secs[-1, 0] * vt.d[2]
    Ah = (2 * ht.secs[-1, 0]) ** 2 / Sht
    Av = (vt.secs[-1, 0]) ** 2 / (Svt / 2)
    return dict(Sht=Sht, Svt=Svt, x_ht=x_ht, x_vt=x_vt, z_vt=z_vt, Ah=Ah, Av=Av, cant=np.radians(v["vt_cant"]), bh=bh)


def body_volume(aero):
    pts, dv = aero.ac.occupancy(dx=0.15, dy=0.15, dz=0.06)
    return len(pts) * dv


def clalpha_lowAR(A, M, sweep=0.0):
    b2 = max(1 - M * M, 0.04)
    return 2 * np.pi * A / (2 + np.sqrt(4 + A * A * b2 * (1 + np.tan(sweep) ** 2 / b2)))


class Stability:
    def __init__(self, v, aero, siz):
        self.v, self.aero, self.siz = v, aero, siz
        self.pf = aero.pf
        self.tg = tail_geom(v, aero)
        self.comps = siz["comps"]
        self.W0 = siz["W0"]
        fus = [p for p in aero.ac.parts if p.name == "fuselage"][0]
        self.Vfus = self._vol(aero, ["fuselage", "nacelle"])
        self._inertia()

    def _vol(self, aero, names):
        ac = aero.ac
        keep = [p for p in ac.parts if p.name in names]
        from .geometry import Aircraft
        pts, dv = Aircraft(keep).occupancy(dx=0.15, dy=0.15, dz=0.06)
        return len(pts) * dv

    def x_cg(self, fuel_frac=0.5, payload_on=True):
        _, _, env = sizing.cg_envelope(self.v, self.aero, self.comps, self.siz["fuel"], self.v["payload"], self.siz["empty"])
        best = [e for e in env if abs(e[0] - fuel_frac) < 1e-6 and ((e[1] > 0) == payload_on)]
        return best[0][3], best[0][2]

    def x_np(self, M):
        a = self.aero
        dxm = 2 * self.Vfus * 0.5 / (a.S * a.cbar) / a.cla0 * a.cbar    # Munk fuselage term, halved for wing carry-over
        base = a.x_np_vlm - dxm
        shift = 0.20 * a.cbar * float(np.clip((M - 0.9) / 0.7, 0, 1))
        return base + shift

    def static_margin(self, M, fuel_frac=0.5, payload_on=True):
        xcg, m = self.x_cg(fuel_frac, payload_on)
        return (self.x_np(M) - xcg) / self.aero.cbar

    def _inertia(self):
        v, a = self.v, self.aero
        xs = sizing.component_x(v, a)
        c = self.comps
        xcg, m = self.x_cg(0.5)
        crew, pay, fuel = self.siz["crew"], v["payload"], self.siz["fuel"] * 0.5
        items = [(c[k], xs[k]) for k in c] + [(crew, xs["crew"]), (pay, xs["payload"]), (fuel, xs["fuel"])]
        Iyy = sum(mi * (xi - xcg) ** 2 for mi, xi in items) + c["fuselage"] * v["length"] ** 2 / 12 + c["wing"] * a.cbar ** 2 / 12 * 3
        mt = m
        b = self.pf["b"]
        Ixx = c["wing"] * b ** 2 / 12 * 0.55 + c["engines"] * v["nac"][3][1] ** 2 + 0.25 * c["fuselage"] * 1.6 ** 2 + fuel * 1.5 ** 2 + 0.4 * c["htail"] * 3 ** 2 + 0.6 * c["vtail"] * 2.5 ** 2 + 0.8 * pay * 2.0 ** 2
        Izz = Iyy + Ixx * 0.85
        self.I = dict(Ixx=Ixx, Iyy=Iyy, Izz=Izz, m=mt, xcg=xcg)

    def derivs(self, M, h, fuel_frac=0.5, payload_on=True, sm_override=None):
        a, tg, pf, v = self.aero, self.tg, self.pf, self.v
        T, p, rho, aa, _ = isa(h)
        V = M * float(aa); q = 0.5 * float(rho) * V * V
        xcg, m = self.x_cg(fuel_frac, payload_on)
        I = {k: x for k, x in self.I.items() if k not in ('m', 'xcg')}
        S, c, b = a.S, a.cbar, pf["b"]
        CL = m * G0 / (q * S)
        CLa = a.cla(M); CD = a.cd(M, h, CL)
        alpha = np.radians(a.alpha_for_cl(M, CL))
        sm = self.static_margin(M, fuel_frac, payload_on) if sm_override is None else sm_override
        Cma = -CLa * sm
        lt = tg["x_ht"] - xcg
        CLat = clalpha_lowAR(tg["Ah"], M, np.radians(35)) if M < 1 else 4 / max(np.sqrt(M * M - 1), 0.5) * 0.6
        eta, dE = 0.95, 0.35
        St_S = tg["Sht"] / S
        Cmq = -2 * eta * CLat * St_S * (lt / c) ** 2
        Cmad = -2 * eta * CLat * St_S * (lt / c) ** 2 * dE
        Cmde = -eta * CLat * St_S * (lt / c)
        CLde = eta * CLat * St_S
        CLq = 2 * eta * CLat * St_S * lt / c
        K = a.k_ind(M)
        CDa = 2 * K * CL * CLa
        L = dict(V=V, q=q, mass=m, CL=CL, CD=CD, alpha=alpha, sm=sm, xcg=xcg, CLa=CLa, Cma=Cma, Cmq=Cmq, Cmad=Cmad, Cmde=Cmde, CLde=CLde, CLq=CLq, CDa=CDa, **I)
        # lateral
        cant = tg["cant"]
        CLav = clalpha_lowAR(tg["Av"], M, np.radians(45)) if M < 1 else 4 / max(np.sqrt(M * M - 1), 0.5) * 0.5
        sv = 0.9 if np.degrees(alpha) < 18 else max(0.35, 0.9 - 0.04 * (np.degrees(alpha) - 18))
        Cyb_vt = -1.0 * CLav * sv * (tg["Svt"] / S) * np.cos(cant) ** 2
        lv = tg["x_vt"] - xcg
        Cyb = Cyb_vt - 0.6 * (self.Vfus ** (2 / 3)) / S * 0.5
        Cnb_vt = -Cyb_vt * (lv * np.cos(alpha) + tg["z_vt"] * np.sin(alpha)) / b
        Cnb_fus = -1.3 * self.Vfus / (S * b) * (1.6 / 3.0)
        Cnb = Cnb_vt + Cnb_fus
        Lam = np.radians(pf["sweep_c4"])
        Clb = -0.30 * CL * np.sin(Lam) + Cyb_vt * (tg["z_vt"] * np.cos(alpha) - lv * np.sin(alpha)) / b * np.cos(cant) - 0.02
        Clp = -CLa / 12 * (1 + 3 * pf["taper"]) / (1 + pf["taper"]) * 1.0
        Clr = CL / 4
        Cnp = -CL / 8
        Cnr = 2 * Cyb_vt * (lv / b) ** 2 - 0.2 * CD
        L.update(Cyb=Cyb, Cnb=Cnb, Clb=Clb, Clp=Clp, Clr=Clr, Cnp=Cnp, Cnr=Cnr, Cnb_dyn=Cnb * np.cos(alpha) - I["Izz"] / I["Ixx"] * Clb * np.sin(alpha))
        return L

    def long_ss(self, L, M=None):
        a = self.aero
        S, c = a.S, a.cbar
        qS = L["q"] * S; m = L["mass"]; V = L["V"]; Iyy = L["Iyy"]
        Xu = -2 * L["CD"] * qS / (m * V) * 0.5
        Xa = (L["CL"] - L["CDa"]) * qS / m
        Zu = -2 * L["CL"] * qS / (m * V)
        Za = -(L["CLa"] + L["CD"]) * qS / m
        Zq = -L["CLq"] * qS * c / (2 * V * m)
        Ma = L["Cma"] * qS * c / Iyy
        Mq = L["Cmq"] * qS * c ** 2 / (2 * V * Iyy)
        Mad = L["Cmad"] * qS * c ** 2 / (2 * V * Iyy)
        Zd = -L["CLde"] * qS / m
        Md = L["Cmde"] * qS * c / Iyy
        # states u, alpha, q, theta ; input stabilator delta (rad)
        A = np.array([[Xu, Xa, 0, -G0], [Zu / V, Za / V, 1 + Zq / V, 0], [0, Ma, Mq, 0], [0, 0, 1, 0]])
        B = np.array([[0], [Zd / V], [Md], [0]])
        # include alpha-dot moment via substitution q-dot += Mad * alpha-dot
        A[2] += Mad * A[1]; B[2] += Mad * B[1]
        return A, B

    def lat_ss(self, L):
        a = self.aero
        S, b = a.S, self.pf["b"]
        qS = L["q"] * S; m = L["mass"]; V = L["V"]; Ixx, Izz = L["Ixx"], L["Izz"]
        Yb = L["Cyb"] * qS / (m * V)
        Lb = L["Clb"] * qS * b / Ixx; Lp = L["Clp"] * qS * b * b / (2 * V * Ixx); Lr = L["Clr"] * qS * b * b / (2 * V * Ixx)
        Nb = L["Cnb"] * qS * b / Izz; Np = L["Cnp"] * qS * b * b / (2 * V * Izz); Nr = L["Cnr"] * qS * b * b / (2 * V * Izz)
        al = L["alpha"]
        A = np.array([[Yb, np.sin(al), -np.cos(al), G0 / V], [Lb, Lp, Lr, 0], [Nb, Np, Nr, 0], [0, 1, np.tan(0.0), 0]])
        return A

    @staticmethod
    def modes(A):
        ev = np.linalg.eigvals(A)
        out = []
        for e in ev:
            if abs(e.imag) > 1e-6:
                if e.imag > 0:
                    wn = abs(e); out.append(dict(kind="osc", wn=float(wn), zeta=float(-e.real / wn), re=float(e.real), im=float(e.imag)))
            else:
                out.append(dict(kind="real", re=float(e.real), tau=float(-1 / e.real) if e.real != 0 else np.inf))
        return sorted(out, key=lambda d: abs(d.get("wn", abs(d["re"]))))

    # ---- fly-by-wire: LQR on the short-period with actuator lag ----
    def fbw(self, L, tau_act=0.04):
        A, B = self.long_ss(L)
        # reduced short-period model [alpha, q, delta]
        Asp = np.zeros((3, 3)); Bsp = np.zeros((3, 1))
        Asp[:2, :2] = A[1:3, 1:3]; Asp[:2, 2] = B[1:3, 0]
        Asp[2, 2] = -1 / tau_act; Bsp[2, 0] = 1 / tau_act
        Q = np.diag([300.0, 15.0, 0.05]); R = np.array([[1.0]])
        P = solve_continuous_are(Asp, Bsp, Q, R)
        K = np.linalg.solve(R, Bsp.T @ P)
        Acl = Asp - Bsp @ K
        # command alpha: scale feedforward for unit DC gain on alpha
        Nbar = -1.0 / (np.array([[1, 0, 0]]) @ np.linalg.solve(Acl, Bsp))[0, 0]
        return dict(Asp=Asp, Bsp=Bsp, K=K, Acl=Acl, open=np.linalg.eigvals(Asp), closed=np.linalg.eigvals(Acl), Nbar=float(Nbar))

    def step(self, fb, t, cmd=1.0):
        Acl, Bsp, Nb = fb["Acl"], fb["Bsp"], fb["Nbar"]
        x = np.zeros(3); out = []; dt = t[1] - t[0]
        for _ in t:
            out.append(x.copy())
            x = x + dt * (Acl @ x + Bsp[:, 0] * Nb * cmd)
        return np.array(out)


def departure(stab, M, h):
    """Dutch-roll departure parameter Cn_beta,dyn versus angle of attack at fixed (M, h)."""
    out = []
    a = stab.aero
    for ad in np.arange(0, 31, 3.0):
        CL = float(a.cl_alpha_curve(M, ad))
        L = stab.derivs(M, h)
        L2 = dict(L)
        Lam = np.radians(stab.pf["sweep_c4"])
        sv = 0.9 if ad < 18 else max(0.35, 0.9 - 0.04 * (ad - 18))
        scale = sv / (0.9 if np.degrees(L["alpha"]) < 18 else max(0.35, 0.9 - 0.04 * (np.degrees(L["alpha"]) - 18)))
        al = np.radians(ad)
        Cnb = (L["Cnb"] - 0.0) * scale
        Clb = -0.30 * CL * np.sin(Lam) - 0.02 + 0.0
        out.append((ad, Cnb * np.cos(al) - L["Izz"] / L["Ixx"] * Clb * np.sin(al)))
    return np.array(out)
