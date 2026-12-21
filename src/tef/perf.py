"""Flight performance: excess power, envelopes, turns, climb, takeoff/landing."""
import numpy as np
from .atmos import isa, G0
from .engine import Engine


class Perf:
    def __init__(self, v, aero, eng: Engine):
        self.v, self.aero, self.eng = v, aero, eng
        self.S = aero.S
        self.n_eng = v["n_eng"]
        self.W0 = None

    def thrust(self, M, h, mode="ab"):
        r = self.eng.thrust(M, h, mode)
        return self.n_eng * r["F"], self.n_eng * r["mdot_fuel"]

    def drag(self, W, M, h, n=1.0):
        T, p, rho, a, mu = isa(h)
        q = 0.5 * rho * (M * a) ** 2
        CL = n * W * G0 / (q * self.S)
        return q * self.S * self.aero.cd(M, h, CL), CL

    def ps(self, W, M, h, n=1.0, mode="ab"):
        a = float(isa(h)[3]); V = M * a
        Tt, _ = self.thrust(M, h, mode)
        D, CL = self.drag(W, M, h, n)
        return V * (Tt - D) / (W * G0), CL

    # -------- envelopes --------
    def max_mach(self, W, h, mode="ab"):
        Ms = np.linspace(0.3, 2.6, 80)
        ps = np.array([self.ps(W, M, h, 1.0, mode)[0] for M in Ms])
        ok = np.where(ps > 0)[0]
        if len(ok) == 0:
            return 0.0
        i = ok[-1]
        if i + 1 < len(Ms) and ps[i] > 0 > ps[i + 1]:
            return float(Ms[i] + (Ms[i + 1] - Ms[i]) * ps[i] / (ps[i] - ps[i + 1]))
        return float(Ms[i])

    def ps_map(self, W, Ms, hs, n=1.0, mode="ab"):
        return np.array([[self.ps(W, M, h, n, mode)[0] for M in Ms] for h in hs])

    def ceiling(self, W, mode="ab", ps_min=0.5):
        best = 0
        for h in np.arange(8000, 22000, 500):
            Ms = np.linspace(0.8, 2.4, 33)
            if max(self.ps(W, M, h, 1.0, mode)[0] for M in Ms) > ps_min:
                best = h
        return float(best)

    # -------- turning --------
    def n_limit_aero(self, W, M, h):
        T, p, rho, a, mu = isa(h)
        q = 0.5 * rho * (M * a) ** 2
        return q * self.S * self.aero.cl_max(M) / (W * G0)

    def n_sustained(self, W, M, h, mode="ab"):
        lo, hi = 1.0, self.v["g_limit"]
        if self.ps(W, M, h, 1.0, mode)[0] < 0:
            return 0.0
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            if self.ps(W, M, h, mid, mode)[0] >= 0:
                lo = mid
            else:
                hi = mid
        return min(lo, self.n_limit_aero(W, M, h))

    def turn_rate(self, n, M, h):
        V = M * float(isa(h)[3])
        return np.degrees(G0 * np.sqrt(max(n * n - 1, 0)) / V)

    def turn_map(self, W, Ms, h, mode="ab"):
        ninst = np.array([min(self.n_limit_aero(W, M, h), self.v["g_limit"]) for M in Ms])
        nsus = np.array([self.n_sustained(W, M, h, mode) for M in Ms])
        return ninst, nsus, np.array([self.turn_rate(n, M, h) for n, M in zip(ninst, Ms)]), np.array([self.turn_rate(n, M, h) for n, M in zip(nsus, Ms)])

    def corner_speed(self, W, h):
        Ms = np.linspace(0.3, 1.2, 91)
        n = np.array([min(self.n_limit_aero(W, M, h), 1e9) for M in Ms])
        i = np.argmin(np.abs(n - self.v["g_limit"]))
        return float(Ms[i])

    # -------- level flight / climb --------
    def level(self, W, M, h):
        """Cruise at drag = thrust: returns drag [N], fuel flow [kg/s], mode label."""
        D, CL = self.drag(W, M, h)
        Tmil, _ = self.thrust(M, h, "mil")
        if D <= Tmil:
            lo, hi = 0.0, 1.0
            for _ in range(30):
                mid = 0.5 * (lo + hi)
                T, _ = self.thrust(M, h, mid)
                lo, hi = (mid, hi) if T < D else (lo, mid)
            T, mf = self.thrust(M, h, hi)
            return D, mf, "dry"
        Tab, mf = self.thrust(M, h, "ab")
        return D, mf * min(1.0, D / Tab) * 1.0, "ab" if D <= Tab else "infeasible"

    def cruise_fuel(self, W0, M, h, dist, steps=20):
        a = float(isa(h)[3]); V = M * a
        W = W0; dt = dist / V / steps
        for _ in range(steps):
            D, mf, mode = self.level(W, M, h)
            W -= mf * dt
        return W0 - W, mode

    def endurance_fuel(self, W0, M, h, t, steps=10):
        W = W0
        for _ in range(steps):
            D, mf, _ = self.level(W, M, h)
            W -= mf * t / steps
        return W0 - W

    def climb(self, W0, h0, h1, M=0.9, steps=12, mode="mil"):
        hs = np.linspace(h0, h1, steps + 1); W = W0; t = 0.0; dist = 0.0
        for a, b in zip(hs[:-1], hs[1:]):
            hm = 0.5 * (a + b)
            Tm, mfl = self.thrust(M, hm, mode)
            D, _ = self.drag(W, M, hm)
            V = M * float(isa(hm)[3])
            roc = max(V * (Tm - D) / (W * G0) * 0.9, 1.0)
            dt = (b - a) / roc
            W -= mfl * dt; t += dt; dist += V * dt * 0.95
        return W0 - W, t, dist

    def accel_fuel(self, W, M0, M1, h, steps=8, mode="mil"):
        Ms = np.linspace(M0, M1, steps + 1); used = 0.0; t = 0.0; dist = 0
        for a, b in zip(Ms[:-1], Ms[1:]):
            Mm = 0.5 * (a + b); V = Mm * float(isa(h)[3]); dV = (b - a) * float(isa(h)[3])
            Tm, mf = self.thrust(Mm, h, mode); D, _ = self.drag(W - used, Mm, h)
            acc = max((Tm - D) / (W - used), 0.2)
            dt = dV / acc; used += mf * dt; t += dt; dist += V * dt
        return used, t, dist

    # -------- field performance --------
    def takeoff(self, W, h=0.0, mu=0.04, alpha_to_deg=11.0):
        T, p, rho, a, _ = isa(h)
        CLto = float(self.aero.cl_alpha_curve(0.2, alpha_to_deg))
        Vs = np.sqrt(2 * W * G0 / (rho * self.S * CLto))
        Vlof = 1.1 * Vs
        s, V, t = 0.0, 0.0, 0.0
        dV = 0.5
        while V < Vlof:
            M = V / a
            Tt, _ = self.thrust(M, h, "ab")
            CLg = 0.25
            D = 0.5 * rho * V * V * self.S * (self.aero.cd0(max(M, 0.05), h) + self.aero.k_ind(M) * CLg ** 2 + 0.01)
            Lf = 0.5 * rho * V * V * self.S * CLg
            acc = G0 / W / G0 * (Tt - D - mu * (W * G0 - Lf))
            acc = acc * 1.0
            Vm = max(V + dV / 2, 1.0)
            s += (V + dV / 2) * dV / max(acc, 0.1)
            V += dV
        # rotation 3 s and air phase to 15 m
        s_rot = 3.0 * Vlof
        s_air = 15.0 / np.tan(np.radians(6.0))
        return dict(ground=float(s), total=float(s + s_rot * 0.5 + s_air), Vlof=float(Vlof), Vs=float(Vs), CLto=CLto)

    def landing(self, W, h=0.0, alpha_ld_deg=14.0, mu_b=0.35, brake_chute=False):
        T, p, rho, a, _ = isa(h)
        CLl = float(self.aero.cl_alpha_curve(0.2, alpha_ld_deg))
        Vs = np.sqrt(2 * W * G0 / (rho * self.S * CLl))
        Vtd = 1.15 * Vs
        Va = 1.3 * Vs
        s_air = (15.0 / np.tan(np.radians(3.0)) + (Va ** 2 - Vtd ** 2) / (2 * 0.1 * G0) * 0.5)
        decel = mu_b * G0 + (0.5 * rho * Vtd ** 2 * self.S * 0.1) / (W) * 0.5
        s_g = Vtd ** 2 / (2 * decel) + 3.0 * Vtd
        return dict(ground=float(s_g), total=float(s_g + s_air * 0.5), Vtd=float(Vtd), Vs=float(Vs), CLl=CLl)
