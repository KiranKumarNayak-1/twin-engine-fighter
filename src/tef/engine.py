"""Afterburning mixed-flow low-bypass turbofan: parametric cycle with inlet shock recovery.

Component efficiencies and gas properties are textbook values (Mattingly, Hill & Peterson).
Off-design: corrected air flow scales with Pt2/sqrt(Tt2), compressor exit temperature is limited,
turbine inlet and afterburner temperatures are capped. This is a screening model, not an engine deck.
"""
import numpy as np
from scipy.optimize import brentq
from .atmos import isa

CP_C, CP_T, CP_AB, R = 1004.5, 1156.0, 1244.0, 287.0
G_C, G_T, G_AB = 1.4, 1.33, 1.30
HPR = 43.0e6
T3MAX = 880.0
NPR_MAX = 18.0


def ram_recovery(M):
    """MIL-E-5008B inlet total-pressure recovery."""
    M = np.asarray(M, float)
    return np.where(M <= 1.0, 1.0, np.where(M < 5.0, 1 - 0.075 * (np.maximum(M, 1.0) - 1) ** 1.35, 800 / (M ** 4 + 935)))


def oblique(M1, theta):
    """Weak oblique shock: returns (M2, pt2/pt1, beta) for deflection theta [rad], gamma=1.4."""
    g = 1.4
    f = lambda b: np.tan(theta) - 2 / np.tan(b) * (M1 ** 2 * np.sin(b) ** 2 - 1) / (M1 ** 2 * (g + np.cos(2 * b)) + 2)
    mu = np.arcsin(1 / M1)
    bs = np.linspace(mu + 1e-4, np.pi / 2 - 1e-4, 800)
    vals = f(bs)
    i = np.where(np.sign(vals[:-1]) != np.sign(vals[1:]))[0]
    if len(i) == 0:
        return None
    b = brentq(f, bs[i[0]], bs[i[0] + 1])
    Mn1 = M1 * np.sin(b)
    Mn2 = np.sqrt((1 + 0.2 * Mn1 ** 2) / (1.4 * Mn1 ** 2 - 0.2))
    pr = ((2.4 * Mn1 ** 2) / (0.4 * Mn1 ** 2 + 2)) ** 3.5 * (2.4 / (2.8 * Mn1 ** 2 - 0.4)) ** 2.5
    return Mn2 / np.sin(b - theta), pr, b


def ramp_inlet(M, ramps_deg=(6, 6, 7)):
    """Total-pressure recovery of a multi-ramp external-compression inlet with a terminal normal shock."""
    pt, Mc = 1.0, M
    if M <= 1.0:
        return 1.0
    for d in ramps_deg:
        r = oblique(Mc, np.radians(d))
        if r is None:
            break
        Mc, pr, _ = r
        pt *= pr
        if Mc <= 1.05:
            break
    if Mc > 1.0:
        Mn2 = np.sqrt((1 + 0.2 * Mc ** 2) / (1.4 * Mc ** 2 - 0.2))
        pt *= ((2.4 * Mc ** 2) / (0.4 * Mc ** 2 + 2)) ** 3.5 * (2.4 / (2.8 * Mc ** 2 - 0.4)) ** 2.5
    return pt


class Engine:
    def __init__(self, spec, installed=0.97):
        self.s = spec
        self.inst = installed
        self.mref = 100.0
        self.mref = self._calibrate()

    def _calibrate(self):
        tgt = self.s["thrust_ab"]
        f = lambda m: self._cycle(0.0, 0.0, "ab", m)["F"] / self.inst - tgt
        return brentq(f, 20.0, 400.0)

    def _cycle(self, M0, h, mode, mref=None):
        s = self.s
        mref = self.mref if mref is None else mref
        T0, p0, rho0, a0, _ = isa(h)
        T0, p0, a0 = float(T0), float(p0), float(a0)
        V0 = M0 * a0
        tr = 1 + 0.2 * M0 ** 2
        Tt2 = T0 * tr
        pd = self.s.get("duct_pr", 0.985) * float(ram_recovery(M0))
        Pt2 = p0 * tr ** 3.5 * pd
        alpha = s["bpr"]
        pf = s["fpr"]
        tf = 1 + (pf ** 0.2857 - 1) / 0.88
        pc0 = s["opr"] / pf
        tc0 = 1 + (pc0 ** 0.2857 - 1) / 0.87
        tc = min(tc0, T3MAX / (Tt2 * tf)) if T3MAX / (Tt2 * tf) > 1.05 else 1.05
        pc = (1 + 0.87 * (tc - 1)) ** 3.5
        if mode == "ab":
            T4 = s["t4"]; flow = 1.0
        else:
            thr = 1.0 if mode == "mil" else float(mode)
            T4 = 1150 + (s["t4"] - 1150) * thr; flow = 0.62 + 0.38 * thr
        Tt3 = Tt2 * tf * tc
        # burner fuel (per kg core air), cp averaged
        f = max((CP_T * T4 - CP_C * Tt3) / (0.99 * HPR - CP_T * T4), 0.0)
        # turbine work balance
        wc = CP_C * Tt2 * ((1 + alpha) * (tf - 1) + tf * (tc - 1))
        tt = 1 - wc / (0.99 * (1 + f) * CP_T * T4)
        if tt < 0.4:
            tt = 0.4
        pt = tt ** (G_T / ((G_T - 1) * 0.90))
        Pt4 = Pt2 * pf * pc * 0.95
        Pt5 = Pt4 * pt
        Tt5 = T4 * tt
        Tt13 = Tt2 * tf
        Pt13 = Pt2 * pf * 0.97
        hm = ((1 + f) * CP_T * Tt5 + alpha * CP_C * Tt13)
        cpm = ((1 + f) * CP_T + alpha * CP_C) / (1 + f + alpha)
        Tt6 = hm / ((1 + f + alpha) * cpm)
        Pt6 = 0.97 * ((1 + f) * Pt5 + alpha * Pt13) / (1 + f + alpha)
        fab = 0.0
        if mode == "ab":
            Tt7 = s["t7"]
            fab = (1 + f + alpha) * (CP_AB * Tt7 - cpm * Tt6) / (0.95 * HPR - CP_AB * Tt7)
            Pt7 = Pt6 * 0.92; cp7, g7 = CP_AB, G_AB
        else:
            Tt7 = Tt6; Pt7 = Pt6 * 0.97; cp7, g7 = cpm, G_T
        mgas = 1 + f + alpha + fab
        npr = Pt7 / p0
        pe = max(p0, Pt7 / NPR_MAX)
        V9 = np.sqrt(2 * cp7 * Tt7 * 0.97 * (1 - (pe / Pt7) ** ((g7 - 1) / g7)))
        T9 = Tt7 - V9 ** 2 / (2 * cp7)
        R9 = 287.0
        flow *= min(1.05, max(tc - 1, 0.02) / (tc0 - 1))
        m0 = mref * flow * (Pt2 / 101325.0) / np.sqrt(Tt2 / 288.15)
        mc = m0 / (1 + alpha)
        A9 = mgas * mc / (pe / (R9 * max(T9, 300)) * V9)
        F = (mgas * mc * V9 - m0 * V0 + (pe - p0) * A9)
        mf = (f + fab) * mc
        inst = self.inst - 0.05 * max(M0 - 1.0, 0.0)
        return dict(F=float(F * inst), mdot_fuel=float(mf * self.inst ** 0), tsfc=float(mf / max(F, 1)), m0=float(m0), T4=T4,
                    Tt3=float(Tt3), pd=float(pd), NPR=float(npr), V9=float(V9), A9=float(A9), tc=float(tc), Pt2=float(Pt2), Tt2=float(Tt2))

    def thrust(self, M, h, mode="ab"):
        return self._cycle(M, h, mode)

    def table(self, Ms, hs, mode):
        return np.array([[self._cycle(M, h, mode)["F"] for M in Ms] for h in hs])
