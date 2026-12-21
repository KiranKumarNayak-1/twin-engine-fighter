"""Aeroelastic stability of a Wing (fem.py): Theodorsen strip theory, modal p-k method, static divergence.

Per-unit-span loads in the convention w up, twist nose up, a = elastic axis from mid-chord in semichords (+aft), lift up,
moment about the elastic axis nose up:
  L = pi rho b^2 (-w'' + V al' - b a al'') + 2 pi rho V b C(k) (-w' + V al + b(1/2 - a) al')
  M = pi rho b^2 (-b a w'' - V b (1/2 - a) al' - b^2 (1/8 + a^2) al'') + 2 pi rho V b^2 (a + 1/2) C(k) (-w' + V al + b(1/2 - a) al')
(Theodorsen 1935 / Bisplinghoff, Ashley & Halfman, signs converted from h-down to w-up). Strip theory: no 3-D, sweep or
compressibility correction. C(k) is evaluated with the LOCAL reduced frequency k = omega b(y)/V at each strip.
"""
import numpy as np
from scipy.special import hankel2
from .fem import GP, GW


def theodorsen(k):
    k = max(float(k), 1e-5)
    h1, h0 = hankel2(1, k), hankel2(0, k)
    return h1 / (h1 + 1j * h0)


class Flutter:
    def __init__(self, wing, rho, nm=6):
        self.W, self.rho = wing, rho
        self.om, self.Phi = wing.modes(nm)
        self.nm = nm
        P = wing.p
        # quadrature points over the span
        self.pts = []
        for e in range(wing.n):
            y0, y1 = wing.y[e], wing.y[e + 1]
            for g, wg in zip(GP, GW):
                y = y0 + 0.5 * (g + 1) * (y1 - y0); w = 0.5 * wg * (y1 - y0)
                rw, rp = wing.shape_at(y)
                qw, qa = rw @ self.Phi, rp @ self.Phi          # modal shape rows
                b, a = P["b"](y), P["a"](y)
                self.pts.append((w, b, a, qw, qa))
        self.Mh = np.eye(nm); self.Kh = np.diag(self.om ** 2)
        self._pre()

    def _pre(self):
        """Pre-assemble modal matrices of the aerodynamic terms (per strip, so C(k) can vary with b)."""
        rho = self.rho; self.nc2 = 0; self.nc1 = 0; self.circ = []
        for (w, b, a, qw, qa) in self.pts:
            # w'' coefficient: L: -pi rho b^2 ; M: -pi rho b^3 a  ; al'': L: -pi rho b^3 a ; M: -pi rho b^4 (1/8+a^2)
            Lw2, Lw1, La2, La1 = -np.pi*rho*b**2, 0.0, -np.pi*rho*b**3*a, 0.0
            Mw2, Ma2 = -np.pi*rho*b**3*a, -np.pi*rho*b**4*(0.125 + a*a)
            self.nc2 = self.nc2 + w * (np.outer(qw, Lw2*qw + La2*qa) + np.outer(qa, Mw2*qw + Ma2*qa))
        # first-order and velocity-dependent parts depend on V: stored as V-independent coefficient matrices
        self.nc1_V = 0; self.circ1 = []; self.circ0 = []
        for (w, b, a, qw, qa) in self.pts:
            # al' terms (non-circulatory): L: pi rho b^2 V al' ; M: -pi rho b^3 (1/2 - a) V al'
            L1 = np.pi*rho*b**2; M1 = -np.pi*rho*b**3*(0.5 - a)
            self.nc1_V = self.nc1_V + w * (np.outer(qw, L1*qa) + np.outer(qa, M1*qa))
            # circulatory: Q = -w' + V al + b(1/2-a) al' ; L_c = 2 pi rho V b C Q ; M_c = 2 pi rho V b^2 (a+1/2) C Q
            Lc, Mc = 2*np.pi*rho*b, 2*np.pi*rho*b**2*(a + 0.5)
            row = Lc*qw + Mc*qa
            qvec_w1 = -qw                               # coefficient of p (w' -> p w)
            qvec_a1 = b*(0.5 - a)*qa                    # coefficient of p (al')
            self.circ1.append((w, b, np.outer(row, qvec_w1 + qvec_a1)))   # times V*C*p
            self.circ0.append((w, b, np.outer(Lc*qw + Mc*qa, qa)))                                          # times V^2*C

    def matrices(self, V, p, kref_scale):
        """Return modal quadratic-eigenproblem matrices at complex frequency estimate p (for C(k))."""
        om_im = abs(p.imag)
        A2 = self.Mh - self.nc2
        A1 = -V * self.nc1_V
        A0 = self.Kh.copy()
        for (w1, b, c1), (w0, _, c0) in zip(self.circ1, self.circ0):
            C = theodorsen(om_im * b / V)
            A1 = A1 - w1 * V * C * c1
            A0 = A0 - w0 * V * V * C * c0
        return A2, A1, A0

    def _eig(self, V, p_est):
        A2, A1, A0 = self.matrices(V, p_est, 1.0)
        n = self.nm
        Z = np.zeros((n, n)); I = np.eye(n)
        S = np.linalg.solve(A2, np.hstack([A0, A1]))
        comp = np.block([[Z, I], [-S[:, :n], -S[:, n:]]])
        return np.linalg.eigvals(comp)

    def pk(self, Vs):
        """Track the nm structural branches versus speed. Returns arrays p[V, branch] (complex)."""
        out = np.zeros((len(Vs), self.nm), complex)
        guess = 1j * self.om
        for i, V in enumerate(Vs):
            for j in range(self.nm):
                p = guess[j]
                for _ in range(60):
                    ev = self._eig(V, p)
                    ev = ev[ev.imag > -1e-9] if p.imag > 1e-9 else ev
                    pn = ev[np.argmin(np.abs(ev - p))]
                    if abs(pn - p) < 1e-7 * max(abs(p), 1.0):
                        p = pn; break
                    p = 0.5 * p + 0.5 * pn
                out[i, j] = p; guess[j] = p
        return out

    def flutter_speed(self, V0, V1, dV=1.0):
        Vs = np.arange(V0, V1 + dV, dV)
        P = self.pk(Vs)
        for j in range(self.nm):
            re = P[:, j].real
            for i in range(1, len(Vs)):
                if re[i - 1] < 0 <= re[i] and abs(P[i, j].imag) > 1e-3:
                    t = -re[i - 1] / (re[i] - re[i - 1])
                    return dict(V=float(Vs[i - 1] + t * dV), omega=float(abs(P[i - 1, j].imag) * (1 - t) + abs(P[i, j].imag) * t), branch=j, Vs=Vs, P=P)
        return dict(V=None, omega=None, branch=None, Vs=Vs, P=P)

    def divergence_speed(self):
        """Static: K q = V^2 B q with B from the quasi-steady circulatory terms (p = 0, C = 1)."""
        B = 0
        for (w0, b, c0) in self.circ0: B = B + w0 * c0
        import scipy.linalg as sl
        lam = sl.eigvals(B, self.Kh)       # lam = 1/V^2 ... K q = V^2 B q  ->  B q = (1/V^2) K q
        lam = lam[np.isfinite(lam)]
        pos = np.sort(lam.real[(lam.real > 1e-12) & (np.abs(lam.imag) < 1e-6 * np.abs(lam))])
        return float(1.0 / np.sqrt(pos[-1])) if len(pos) else None
