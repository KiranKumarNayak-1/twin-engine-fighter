"""Nonlinear six-degree-of-freedom rigid-body flight simulation.

Body axes x forward, y starboard, z down (aircraft convention, converted from the geometry axes only at the
coefficient level). Attitude by unit quaternion, flat non-rotating earth, ISA atmosphere.

Aerodynamics: lift and drag come from the same tables the performance code uses (CL(alpha, M) with vortex lift
and post-stall roll-off, CD(M, h, CL) with wave drag). Moments and side force use linear stability derivatives from
`Stability.derivs`, scheduled with Mach number. Control-surface effectiveness (aileron, rudder) and actuator limits are
ASSUMED values; they are not derived from the geometry and are listed in CONTROL below. This is a simulation model for
studying trends, not a certified flight-test model.
"""
import numpy as np
from scipy.interpolate import RegularGridInterpolator, interp1d
from scipy.optimize import fsolve
from .atmos import isa, G0

# assumed control-effectiveness and limits (documented in docs/ASSUMPTIONS.md)
CONTROL = dict(Clda=0.10, Cnda=-0.008, Cydr_over_Cyb=-0.8, de_lim=np.radians(25), da_lim=np.radians(20),
               dr_lim=np.radians(30), tau_act=0.04, idle_frac=0.08)


def quat_mul(a, b):
    w1, x1, y1, z1 = a; w2, x2, y2, z2 = b
    return np.array([w1*w2 - x1*x2 - y1*y2 - z1*z2, w1*x2 + x1*w2 + y1*z2 - z1*y2,
                     w1*y2 - x1*z2 + y1*w2 + z1*x2, w1*z2 + x1*y2 - y1*x2 + z1*w2])


def quat_to_dcm(q):
    """Rotation matrix body -> earth (NED)."""
    w, x, y, z = q
    return np.array([[1 - 2*(y*y + z*z), 2*(x*y - w*z), 2*(x*z + w*y)],
                     [2*(x*y + w*z), 1 - 2*(x*x + z*z), 2*(y*z - w*x)],
                     [2*(x*z - w*y), 2*(y*z + w*x), 1 - 2*(x*x + y*y)]])


def euler_to_quat(phi, th, psi):
    c1, s1, c2, s2, c3, s3 = np.cos(phi/2), np.sin(phi/2), np.cos(th/2), np.sin(th/2), np.cos(psi/2), np.sin(psi/2)
    return np.array([c1*c2*c3 + s1*s2*s3, s1*c2*c3 - c1*s2*s3, c1*s2*c3 + s1*c2*s3, c1*c2*s3 - s1*s2*c3])


def quat_to_euler(q):
    R = quat_to_dcm(q)
    th = -np.arcsin(np.clip(R[2, 0], -1, 1))
    return np.arctan2(R[2, 1], R[2, 2]), th, np.arctan2(R[1, 0], R[0, 0])


class Sim:
    """State x = [u v w  p q r  q0 q1 q2 q3  N E h  mass  de da dr  thr_state]."""

    def __init__(self, X, fuel_frac=0.5):
        self.v, self.A, self.eng, self.P, self.stab, self.siz = X["v"], X["A"], X["eng"], X["P"], X["stab"], X["siz"]
        a = self.A
        self.S, self.cbar, self.b = a.S, a.cbar, a.pf["b"]
        self.Ms = np.round(np.arange(0.2, 2.41, 0.1), 2)
        self._tables(fuel_frac)

    # ---------------------------------------------------------------- tables
    def _tables(self, fuel_frac):
        a, eng = self.A, self.eng
        hs = np.arange(0, 20001, 2500.0)
        F = {m: np.array([[eng.thrust(M, h, m)["F"] for M in self.Ms] for h in hs]) for m in ("mil", "ab")}
        mf = {m: np.array([[eng.thrust(M, h, m)["mdot_fuel"] for M in self.Ms] for h in hs]) for m in ("mil", "ab")}
        mk = lambda T: RegularGridInterpolator((hs, self.Ms), T, bounds_error=False, fill_value=None)
        self.F = {m: mk(F[m]) for m in F}; self.mf = {m: mk(mf[m]) for m in mf}
        al = np.arange(0, self.v["alpha_max"] + 0.1, 1.0)
        self.alpha_max = np.radians(al[-1])
        CLt = np.array([[float(a.cl_alpha_curve(M, x)) for x in al] for M in self.Ms])
        self.CLtab = RegularGridInterpolator((self.Ms, np.radians(al)), CLt, bounds_error=False, fill_value=None)
        cls = np.arange(0, CLt.max() + 0.15, 0.15)
        hh = np.array([0.0, 6000.0, 12000.0, 20000.0])
        CDt = np.array([[[a.cd(M, h, c) for c in cls] for h in hh] for M in self.Ms])
        self.CDtab = RegularGridInterpolator((self.Ms, hh, cls), CDt, bounds_error=False, fill_value=None)
        self.cl_top = cls[-1]
        # stability derivatives scheduled in Mach number at 5 km
        keys = ("Cyb", "Cnb", "Clb", "Clp", "Clr", "Cnp", "Cnr", "Cma", "Cmq", "Cmad", "Cmde", "Iyy", "Ixx", "Izz", "mass", "alpha", "CL")
        Mg = np.array([0.3, 0.5, 0.7, 0.9, 1.1, 1.3, 1.6, 2.0])
        rows = [self.stab.derivs(M, 5000.0, fuel_frac=fuel_frac) for M in Mg]
        self.der = {k: interp1d(Mg, [float(r[k]) for r in rows], bounds_error=False, fill_value=(float(rows[0][k]), float(rows[-1][k]))) for k in keys}
        self.alpha_ref = {M: r["alpha"] for M, r in zip(Mg, rows)}
        self.m0 = float(rows[0]["mass"]); self.fuel_frac = fuel_frac
        # alpha at which Cm = 0 with zero stabilator at each Mach: choose alpha at 1 g cruise CL, so de=0 near that point
        self.alpha_ref_fn = interp1d(Mg, [float(r["alpha"]) for r in rows], bounds_error=False, fill_value=(rows[0]["alpha"], rows[-1]["alpha"]))
        self.xcg = float(rows[0]["xcg"])

    # ---------------------------------------------------------------- forces
    def coefficients(self, M, h, alpha, beta, p, q, r, V, de, da, dr):
        d = {k: float(f(M)) for k, f in self.der.items()}
        sgn = np.sign(alpha) if alpha != 0 else 1.0
        am = float(np.clip(abs(alpha), 0, self.alpha_max))
        CL = sgn * float(self.CLtab([[M, am]])[0])
        cl_abs = min(abs(CL), self.cl_top)
        CD = float(self.CDtab([[M, min(h, 20000.0), cl_abs]])[0])
        ph = p * self.b / (2 * V); qh = q * self.cbar / (2 * V); rh = r * self.b / (2 * V)
        aref = float(self.alpha_ref_fn(M))
        Cm = d["Cma"] * (alpha - aref) + (d["Cmq"] + d["Cmad"]) * qh + d["Cmde"] * de
        Cydr = CONTROL["Cydr_over_Cyb"] * d["Cyb"]
        Cy = d["Cyb"] * beta + Cydr * dr
        Cl = d["Clb"] * beta + d["Clp"] * ph + d["Clr"] * rh + CONTROL["Clda"] * da
        Cn = d["Cnb"] * beta + d["Cnp"] * ph + d["Cnr"] * rh + CONTROL["Cnda"] * da + Cydr * d["Cnb"] / d["Cyb"] * dr
        return CL, CD, Cy, Cl, Cm, Cn

    def thrust(self, M, h, thr):
        """thr in [0, 1]: 0 idle, 0.5 military, 1 full afterburner. Returns thrust (N) and fuel flow (kg/s)."""
        thr = float(np.clip(thr, 0, 1))
        pt = [[h, M]]
        Fm = 2 * float(self.F["mil"](pt)[0]); Fa = 2 * float(self.F["ab"](pt)[0])
        mm = 2 * float(self.mf["mil"](pt)[0]); ma = 2 * float(self.mf["ab"](pt)[0])
        if thr <= 0.5:
            s = thr / 0.5; f0 = CONTROL["idle_frac"]
            return Fm * (f0 + (1 - f0) * s), mm * (0.25 + 0.75 * s)
        s = (thr - 0.5) / 0.5
        return Fm + (Fa - Fm) * s, mm + (ma - mm) * s

    # ---------------------------------------------------------------- dynamics
    def deriv(self, x, cmd, wind=(0.0, 0.0, 0.0)):
        u, v_, w, p, q, r = x[0:6]; qt = x[6:10] / np.linalg.norm(x[6:10]); h = x[12]; m = x[13]
        de, da, dr = x[14:17]; thr = x[17]
        de_c, da_c, dr_c, thr_c = cmd
        R = quat_to_dcm(qt)
        wb = R.T @ np.asarray(wind, float)
        ur, vr, wr = u - wb[0], v_ - wb[1], w - wb[2]
        V = max(np.sqrt(ur*ur + vr*vr + wr*wr), 5.0)
        T, pr, rho, a_s, _ = isa(max(h, 0.0)); rho = float(rho); a_s = float(a_s)
        M = V / a_s; qbar = 0.5 * rho * V * V
        alpha = np.arctan2(wr, ur); beta = np.arcsin(np.clip(vr / V, -1, 1))
        CL, CD, Cy, Cl, Cm, Cn = self.coefficients(M, h, alpha, beta, p, q, r, V, de, da, dr)
        d = {k: float(f(M)) for k, f in self.der.items()}
        Ixx, Iyy, Izz = d["Ixx"], d["Iyy"], d["Izz"]
        # wind axes -> body axes
        ca, sa, cb, sb = np.cos(alpha), np.sin(alpha), np.cos(beta), np.sin(beta)
        D = qbar * self.S * CD; L = qbar * self.S * CL; Y = qbar * self.S * Cy
        Fx = -D * ca * cb + L * sa - Y * ca * sb
        Fy = -D * sb + Y * cb
        Fz = -D * sa * cb - L * ca - Y * sa * sb
        Tn, mdot = self.thrust(M, h, thr)
        Fb = np.array([Fx + Tn, Fy, Fz]) / m + R.T @ np.array([0.0, 0.0, G0])
        om = np.array([p, q, r])
        acc = Fb - np.cross(om, np.array([u, v_, w]))
        Lm, Mm, Nm = qbar * self.S * self.b * Cl, qbar * self.S * self.cbar * Cm, qbar * self.S * self.b * Cn
        pd = (Lm + (Iyy - Izz) * q * r) / Ixx
        qd = (Mm + (Izz - Ixx) * p * r) / Iyy
        rd = (Nm + (Ixx - Iyy) * p * q) / Izz
        qdot = 0.5 * quat_mul(qt, np.array([0.0, p, q, r]))
        vel_e = R @ np.array([u, v_, w])
        tau = CONTROL["tau_act"]
        lim = lambda c, L_: float(np.clip(c, -L_, L_))
        dx = np.zeros_like(x)
        dx[0:3] = acc; dx[3:6] = [pd, qd, rd]; dx[6:10] = qdot
        dx[10] = vel_e[0]; dx[11] = vel_e[1]; dx[12] = -vel_e[2]; dx[13] = -mdot if m > 0.4 * self.m0 else 0.0
        dx[14] = (lim(de_c, CONTROL["de_lim"]) - de) / tau; dx[15] = (lim(da_c, CONTROL["da_lim"]) - da) / tau
        dx[16] = (lim(dr_c, CONTROL["dr_lim"]) - dr) / tau; dx[17] = (np.clip(thr_c, 0, 1) - thr) / 0.5
        return dx

    def rk4(self, x, cmd, dt, wind=(0.0, 0.0, 0.0)):
        k1 = self.deriv(x, cmd, wind); k2 = self.deriv(x + 0.5*dt*k1, cmd, wind)
        k3 = self.deriv(x + 0.5*dt*k2, cmd, wind); k4 = self.deriv(x + dt*k3, cmd, wind)
        xn = x + dt / 6 * (k1 + 2*k2 + 2*k3 + k4)
        xn[6:10] /= np.linalg.norm(xn[6:10])
        return xn

    # ---------------------------------------------------------------- trim
    def trim(self, M, h, gamma=0.0, phi=0.0):
        """Wings-level (phi=0) or steady coordinated-turn-free trim: solve alpha, stabilator, throttle."""
        a_s = float(isa(h)[3]); V = M * a_s

        def state(alpha, de, thr):
            th = alpha + gamma
            qt = euler_to_quat(phi, th, 0.0)
            x = np.zeros(18)
            x[0], x[2] = V*np.cos(alpha), V*np.sin(alpha); x[6:10] = qt; x[12] = h; x[13] = self.m0
            x[14] = de; x[17] = thr
            return x

        def res(z):
            x = state(*z); dx = self.deriv(x, (z[1], 0.0, 0.0, z[2]))
            return [dx[0], dx[2], dx[4]]

        z0 = [np.radians(self.A.alpha_for_cl(M, self.m0 * G0 / (0.5 * float(isa(h)[2]) * V * V * self.S))), 0.0, 0.6]
        z, info, ier, msg = fsolve(res, z0, full_output=True)
        return state(*z), dict(alpha=z[0], de=z[1], thr=z[2], resid=float(np.max(np.abs(res(z)))), ok=ier == 1)

    def run(self, x0, ctrl, T, dt=0.01):
        """ctrl(t, x) -> (de_cmd, da_cmd, dr_cmd, throttle_cmd). Returns time history array and column names."""
        n = int(T / dt); x = x0.copy(); H = np.zeros((n + 1, 19)); t = 0.0
        for i in range(n + 1):
            H[i, 0] = t; H[i, 1:] = x
            if i == n:
                break
            x = self.rk4(x, ctrl(t, x), dt); t += dt
        return H

    @staticmethod
    def outputs(H, sim):
        """Derived channels: V, Mach, alpha, beta, load factor nz, euler angles."""
        out = []
        for row in H:
            x = row[1:]
            u, v_, w = x[0:3]; V = np.sqrt(u*u + v_*v_ + w*w); h = x[12]
            a_s = float(isa(max(h, 0))[3])
            qt = x[6:10]; phi, th, psi = quat_to_euler(qt)
            dx = sim.deriv(x, (x[14], x[15], x[16], x[17]))
            R = quat_to_dcm(qt)
            fspec = dx[0:3] + np.cross(x[3:6], x[0:3]) - R.T @ np.array([0.0, 0.0, G0])
            nz = -fspec[2] / G0
            out.append([row[0], V, V / a_s, np.degrees(np.arctan2(w, u)), np.degrees(np.arcsin(v_ / V)), np.degrees(phi), np.degrees(th), np.degrees(psi), h, nz])
        return np.array(out)


class FlightControl:
    """Fly-by-wire laws: pitch LQR (from Stability.fbw) on alpha/q, roll-rate command, yaw damper, speed hold.

    Gains are scheduled for one trim point (M, h); they are not a certified control law."""

    def __init__(self, sim, x_trim, info, M, h, kp_roll=0.35, kr=0.6, kb=0.5, kv_thr=0.02):
        L = sim.stab.derivs(M, h, fuel_frac=sim.fuel_frac)
        fb = sim.stab.fbw(L)
        self.K = fb["K"][0]; self.Nbar = fb["Nbar"]
        self.a0, self.de0, self.thr0 = info["alpha"], info["de"], info["thr"]
        self.V0 = float(np.linalg.norm(x_trim[0:3])); self.kp, self.kr, self.kb, self.kv = kp_roll, kr, kb, kv_thr
        self.cmd_alpha = 0.0; self.cmd_p = 0.0; self.cmd_beta = 0.0

    def __call__(self, t, x):
        u, v_, w, p, q, r = x[:6]; V = np.sqrt(u*u + v_*v_ + w*w)
        alpha = np.arctan2(w, u); beta = np.arcsin(np.clip(v_ / V, -1, 1))
        xs = np.array([alpha - self.a0, q, x[14] - self.de0])
        de = self.de0 - self.K @ xs + self.Nbar * self.cmd_alpha
        da = -self.kp * (p - self.cmd_p)
        dr = self.kr * r - self.kb * beta
        thr = self.thr0 - self.kv * (V - self.V0)
        return de, da, dr, thr
