"""Component-level two-spool mixed-flow turbofan (dry): compressor characteristics, turbine flow functions, mixer, choked nozzle,
steady matching and spool transients with surge margin.

Compressor/fan characteristics are a generic family built from a cubic pressure-rise curve (Moore-Greitzer type) scaled with corrected
speed; they are NOT measured maps of any real engine. Turbine flow capacity follows a generic nozzle-guide-vane law. All loss factors,
spool inertias and map-shape constants are assumed values (see ASSUME). The model is for teaching and screening: it shows how matching,
throttle lapse, surge margin and transient behaviour arise, not what a particular engine does.
"""
import numpy as np
from scipy.optimize import fsolve
from .atmos import isa
from .engine import ram_recovery

CPC, CPT, RG = 1004.5, 1156.0, 287.0
GC, GT = 1.4, 1.33
HPR = 43.0e6
ASSUME = dict(eta_fan=0.88, eta_hpc=0.87, eta_hpt=0.90, eta_lpt=0.91, eta_mech=0.99, eta_burn=0.99, dp_burn=0.95, dp_core_duct=0.99,
              dp_mix=0.98, dp_noz=0.98, cd_noz=0.985, I_lp=4.5, I_hp=2.2, w_lp_d=1050.0, w_hp_d=1450.0, s1=0.6, s2=9.0)


def char_psi(phi, s1, s2):
    u = 1.0 - phi
    return 1.0 + s1 * u - s2 * u ** 3 - 4.0 * max(phi - 1.0, 0.0) ** 2     # last term: choke droop at high flow


def surge_phi(s1, s2):
    return 1.0 - np.sqrt(s1 / (3.0 * s2))


def comp_map(n, phi, tau_d, eta_d, s1, s2):
    """Returns (tau, pi, eta, w_rel) for relative corrected speed n and relative flow coefficient phi."""
    psi = max(char_psi(phi, s1, s2), 0.02)
    tau = 1.0 + psi * n * n * (tau_d - 1.0)
    eta = max(eta_d * (1.0 - 0.8 * (phi - 1.0) ** 2 - 0.5 * (n - 1.0) ** 2), 0.3)
    pi = (1.0 + eta * (tau - 1.0)) ** (GC / (GC - 1.0))
    return tau, pi, eta, phi * n


def tflow(pi, pi_d):
    """Generic turbine flow function (1 at the design pressure ratio, saturating when choked)."""
    g = lambda p: np.sqrt(max(1.0 - p ** -2.0, 1e-9))
    return g(pi) / g(pi_d)


def tstat_ratio(Tt, M=1.0, g=GT):
    return Tt / (1 + 0.5 * (g - 1) * M * M)


class Engine:
    def __init__(self, fpr=3.6, opr=26.0, bpr=0.4, t4=1750.0, m0=95.0, a8_scale=1.0, assume=None):
        self.A = dict(ASSUME); self.A.update(assume or {})
        self.d = dict(fpr=fpr, opr=opr, bpr=bpr, t4=t4, m0=m0)
        self._design()

    # ---------------------------------------------------------------- design point (SLS, static, ISA)
    def _design(self):
        A, d = self.A, self.d
        T0, p0 = 288.15, 101325.0
        self.Tt2d, self.Pt2d = T0, p0
        self.tau_fd = 1 + (d["fpr"] ** ((GC - 1) / GC) - 1) / A["eta_fan"]
        pic = d["opr"] / (d["fpr"] * A["dp_core_duct"])
        self.tau_cd = 1 + (pic ** ((GC - 1) / GC) - 1) / A["eta_hpc"]
        self.eta_fd, self.eta_cd = A["eta_fan"], A["eta_hpc"]
        W2 = d["m0"]; Wc = W2 / (1 + d["bpr"]); Wb = W2 - Wc
        Tt25 = T0 * self.tau_fd; Pt25 = p0 * d["fpr"] * A["dp_core_duct"]
        Tt3 = Tt25 * self.tau_cd; Pt3 = Pt25 * pic; Pt4 = Pt3 * A["dp_burn"]; Tt4 = d["t4"]
        f = max((CPT * Tt4 - CPC * Tt3) / (A["eta_burn"] * HPR - CPT * Tt4), 0.0)
        W4 = Wc * (1 + f)
        self.Wd_f, self.Wd_c = W2, Wc
        self.Pt25d, self.Tt25d = Pt25, Tt25
        self.Kh = W4 * np.sqrt(Tt4) / Pt4
        # HPT
        Tt45 = Tt4 - Wc * CPC * (Tt3 - Tt25) / (A["eta_mech"] * W4 * CPT)
        tau_h = Tt45 / Tt4
        self.pih_d = (1 - (1 - tau_h) / A["eta_hpt"]) ** (-GT / (GT - 1)); Pt45 = Pt4 / self.pih_d
        # LPT
        Tt5 = Tt45 - W2 * CPC * (T0 * self.tau_fd - T0) / (A["eta_mech"] * W4 * CPT)
        tau_l = Tt5 / Tt45; self.pil_d = (1 - (1 - tau_l) / A["eta_lpt"]) ** (-GT / (GT - 1)); Pt5 = Pt45 / self.pil_d
        self.Kl = W4 * np.sqrt(Tt45) / Pt45
        # bypass duct loss so that the mixer pressures balance at design
        Tt13 = T0 * self.tau_fd; self.kb = Pt5 / (p0 * d["fpr"])
        # mixer and nozzle area
        cpm = (W4 * CPT + Wb * CPC) / (W4 + Wb)
        Tt6 = (W4 * CPT * Tt5 + Wb * CPC * Tt13) / ((W4 + Wb) * cpm)
        Pt7 = Pt5 * A["dp_mix"] * A["dp_noz"]
        Wm = W4 + Wb
        self.A8 = Wm * np.sqrt(RG * Tt6) / (A["cd_noz"] * Pt7 * np.sqrt(GT) * (2 / (GT + 1)) ** ((GT + 1) / (2 * (GT - 1))))
        self.design = dict(W2=W2, Wc=Wc, Wb=Wb, f=f, Tt3=Tt3, Tt25=Tt25, Tt45=Tt45, Tt5=Tt5, Tt6=Tt6, Pt3=Pt3, Pt4=Pt4, Pt45=Pt45, Pt5=Pt5, Pt7=Pt7,
                           pih=self.pih_d, pil=self.pil_d, A8=self.A8)
        self.u_design = np.array([1.0, np.log(d["bpr"]), 1.0, self.pih_d, self.pil_d])
        self.w_lp0 = A["w_lp_d"]; self.w_hp0 = A["w_hp_d"]

    # ---------------------------------------------------------------- gas path
    def path(self, u, n1, n2, T4, Tt2, Pt2, p0, V0):
        """Gas-path residuals (5) and outputs for unknowns u = [phi_f, bpr, phi_c, pi_h, pi_l] at corrected relative speeds n1, n2."""
        A, d = self.A, self.d
        phif, lbpr, phic, pih, pil = u
        bpr = float(np.exp(lbpr))          # unknown is ln(BPR): keeps the bypass ratio positive
        th2 = Tt2 / self.Tt2d; dl2 = Pt2 / self.Pt2d
        tau_f, pif, eta_f, wf = comp_map(n1, phif, self.tau_fd, self.eta_fd, A["s1"], A["s2"])
        W2 = self.Wd_f * wf * dl2 / np.sqrt(th2)
        Wc = W2 / (1 + bpr); Wb = W2 - Wc
        Tt25 = Tt2 * tau_f; Pt25 = Pt2 * pif * A["dp_core_duct"]; Pt13 = Pt2 * pif * self.kb
        th25 = Tt25 / self.Tt25d; dl25 = Pt25 / self.Pt25d
        tau_c, pic, eta_c, wcr = comp_map(n2, phic, self.tau_cd, self.eta_cd, A["s1"], A["s2"])
        Wc_map = self.Wd_c * wcr * dl25 / np.sqrt(th25)
        Tt3 = Tt25 * tau_c; Pt3 = Pt25 * pic; Pt4 = Pt3 * A["dp_burn"]
        f = max((CPT * T4 - CPC * Tt3) / (A["eta_burn"] * HPR - CPT * T4), 1e-4)
        W4 = Wc * (1 + f)
        # turbine temperatures from pressure ratios
        Tt45 = T4 * (1 - A["eta_hpt"] * (1 - pih ** (-(GT - 1) / GT))); Pt45 = Pt4 / pih
        Tt5 = Tt45 * (1 - A["eta_lpt"] * (1 - pil ** (-(GT - 1) / GT))); Pt5 = Pt45 / pil
        P_hpt = A["eta_mech"] * W4 * CPT * (T4 - Tt45); P_hpc = Wc * CPC * (Tt3 - Tt25)
        P_lpt = A["eta_mech"] * W4 * CPT * (Tt45 - Tt5); P_fan = W2 * CPC * (Tt25 - Tt2)
        Wm = W4 + Wb; cpm = (W4 * CPT + Wb * CPC) / Wm
        Tt6 = (W4 * CPT * Tt5 + Wb * CPC * Tt25) / (Wm * cpm); Pt6 = 0.5 * (Pt5 + Pt13) * A["dp_mix"] if False else Pt5 * A["dp_mix"]
        Pt7 = Pt6 * A["dp_noz"]
        W_noz = A["cd_noz"] * self.A8 * Pt7 * np.sqrt(GT) / np.sqrt(RG * Tt6) * (2 / (GT + 1)) ** ((GT + 1) / (2 * (GT - 1)))
        r = np.array([Wc_map / Wc - 1.0,
                      W4 * np.sqrt(T4) / Pt4 / (self.Kh * tflow(pih, self.pih_d)) - 1.0,
                      W4 * np.sqrt(Tt45) / Pt45 / (self.Kl * tflow(pil, self.pil_d)) - 1.0,
                      Pt13 / Pt5 - 1.0,
                      W_noz / Wm - 1.0])
        # nozzle (choked assumed; unchoked handled by pressure ratio check)
        npr = Pt7 / p0
        if npr >= 1.0 / (2 / (GT + 1)) ** (GT / (GT - 1)):
            Te = Tt6 * 2 / (GT + 1); Ve = np.sqrt(GT * RG * Te); pe = Pt7 * (2 / (GT + 1)) ** (GT / (GT - 1))
        else:
            pe = p0; Ve = np.sqrt(2 * CPT * Tt6 * (1 - (p0 / Pt7) ** ((GT - 1) / GT)))
            Te = Tt6 - Ve ** 2 / (2 * CPT)
        rho_e = pe / (RG * max(Te, 200.0)); Ae = Wm / (rho_e * Ve)
        F = Wm * Ve + (pe - p0) * Ae - W2 * V0
        sm_f = self.surge_margin(n1, phif, self.tau_fd, self.eta_fd); sm_c = self.surge_margin(n2, phic, self.tau_cd, self.eta_cd)
        out = dict(F=F, W2=W2, Wc=Wc, Wb=Wb, f=f, mdot_fuel=f * Wc, pif=pif, pic=pic, eta_f=eta_f, eta_c=eta_c, Tt3=Tt3, Tt45=Tt45, Tt5=Tt5, Tt6=Tt6,
                   Pt4=Pt4, Pt5=Pt5, P_hpt=P_hpt, P_hpc=P_hpc, P_lpt=P_lpt, P_fan=P_fan, Wm=Wm, Ve=Ve, pe=pe, sm_fan=sm_f, sm_hpc=sm_c, bpr=bpr, npr=npr)
        return r, out

    def surge_margin(self, n, phi, tau_d, eta_d):
        """Stall margin at constant corrected speed: (PR_s/PR_o)(W_o/W_s) - 1, using the characteristic's peak as the surge point."""
        A = self.A; ps = surge_phi(A["s1"], A["s2"])
        _, pi_s, _, w_s = comp_map(n, ps, tau_d, eta_d, A["s1"], A["s2"]); _, pi_o, _, w_o = comp_map(n, phi, tau_d, eta_d, A["s1"], A["s2"])
        return (pi_s / pi_o) * (w_o / w_s) - 1.0

    # ---------------------------------------------------------------- steady matching
    def flight(self, M, h):
        T0, p0, _, a0, _ = isa(h); T0, p0, a0 = float(T0), float(p0), float(a0)
        tr = 1 + 0.2 * M * M
        return T0 * tr, p0 * tr ** 3.5 * float(ram_recovery(M)) * 0.985, p0, M * a0

    def steady(self, M, h, T4, guess=None):
        Tt2, Pt2, p0, V0 = self.flight(M, h)
        x0 = np.r_[self.u_design, 1.0, 1.0] if guess is None else guess

        def F(x):
            u, n1, n2 = x[:5], x[5], x[6]
            r, o = self.path(u, n1, n2, T4, Tt2, Pt2, p0, V0)
            return np.r_[r, o["P_hpt"] / o["P_hpc"] - 1.0, o["P_lpt"] / o["P_fan"] - 1.0]

        x, info, ier, msg = fsolve(F, x0, full_output=True, xtol=1e-11)
        r, o = self.path(x[:5], x[5], x[6], T4, Tt2, Pt2, p0, V0)
        o.update(ok=(ier == 1 and np.max(np.abs(F(x))) < 1e-7), resid=float(np.max(np.abs(F(x)))), n1=float(x[5]), n2=float(x[6]), x=x, T4=T4)
        o["n1_phys"] = o["n1"] * np.sqrt(Tt2 / self.Tt2d); o["n2_phys"] = o["n2"] * np.sqrt(o["Tt3"] / o["Tt3"]) if False else o["n2"]
        return o

    def lapse(self, M, h, T4s):
        """Continuation over a list of T4 values (start at the largest, step down)."""
        out = []; g = None
        for T4 in T4s:
            o = self.steady(M, h, T4, g); g = o["x"]; out.append(o)
        return out

    # ---------------------------------------------------------------- transient
    def transient(self, M, h, T4_of_t, n1_0, n2_0, T, dt=0.005, u0=None, stop_on_surge=True):
        """Spool dynamics: I w dw/dt = net power. States are relative corrected speeds. Returns time history dict."""
        Tt2, Pt2, p0, V0 = self.flight(M, h)
        A = self.A; wl, wh = self.w_lp0, self.w_hp0
        n1, n2 = n1_0, n2_0
        u = self.u_design.copy() if u0 is None else u0.copy(); H = []
        for k in range(int(T / dt) + 1):
            t = k * dt; T4 = T4_of_t(t)
            f = lambda uu: self.path(uu, n1, n2, T4, Tt2, Pt2, p0, V0)[0]
            u, info, ier, _ = fsolve(f, u, full_output=True)
            r, o = self.path(u, n1, n2, T4, Tt2, Pt2, p0, V0)
            thr = np.sqrt(Tt2 / self.Tt2d)
            w1 = wl * n1 * thr; w2 = wh * n2 * np.sqrt(o["Tt3"] / self.design["Tt3"]) * 0 + wh * n2 * thr
            dw1 = (o["P_lpt"] - o["P_fan"]) / (A["I_lp"] * w1); dw2 = (o["P_hpt"] - o["P_hpc"]) / (A["I_hp"] * w2)
            H.append((t, T4, n1, n2, o["F"], o["sm_fan"], o["sm_hpc"], o["W2"], o["mdot_fuel"], float(np.max(np.abs(r)))))
            if stop_on_surge and (o["sm_fan"] < 0.0 or o["sm_hpc"] < 0.0):
                break                                   # compressor has crossed its surge line: the quasi-steady model is no longer valid
            n1 += dt * dw1 / (wl * thr); n2 += dt * dw2 / (wh * thr)
        return np.array(H)
