"""Finite-element beam model of a cantilever wing: Euler-Bernoulli bending + St-Venant torsion, with mass coupling.

Nodes carry [w, w', phi] (vertical deflection, bending slope, twist about the elastic axis, nose up positive).
Element: Hermite cubic bending, linear torsion, consistent mass with the static-unbalance coupling term.
Spanwise properties are given as functions of span station y (array interpolation), so tapered wings work.
Limitations: straight beam (no sweep), no warping restraint, no shear deformation. Not valid for low-aspect-ratio
plate-like wings; use a shell model (see the Abaqus/ANSYS exports) for those.
"""
import numpy as np
from scipy.linalg import eigh

GP = np.array([-np.sqrt(3/5), 0.0, np.sqrt(3/5)]); GW = np.array([5/9, 8/9, 5/9])


def hermite(xi, le):
    """Shape functions and their values for w (4 dofs: w1, th1, w2, th2) at local coordinate xi in [0,1]."""
    N = np.array([1 - 3*xi**2 + 2*xi**3, le*(xi - 2*xi**2 + xi**3), 3*xi**2 - 2*xi**3, le*(-xi**2 + xi**3)])
    d2 = np.array([-6 + 12*xi, le*(-4 + 6*xi), 6 - 12*xi, le*(-2 + 6*xi)]) / le**2
    return N, d2


class Wing:
    """props: dict of callables of y -> EI, GJ, mu (mass/length), Ia (inertia about EA per length), Sa (static unbalance mu*x_cg_aft_of_EA),
    b (semichord), a (EA position from midchord in semichords, + aft)."""

    def __init__(self, L, props, n_el=20):
        self.L, self.p, self.n = L, props, n_el
        self.y = np.linspace(0, L, n_el + 1)
        nd = 3 * (n_el + 1)
        K = np.zeros((nd, nd)); M = np.zeros((nd, nd))
        for e in range(n_el):
            y0, y1 = self.y[e], self.y[e + 1]; le = y1 - y0
            ke = np.zeros((6, 6)); me = np.zeros((6, 6))
            for g, wg in zip(GP, GW):
                xi = 0.5 * (g + 1); y = y0 + xi * le; w = 0.5 * wg * le
                N, d2 = hermite(xi, le)
                Nt = np.array([1 - xi, xi]); dNt = np.array([-1.0, 1.0]) / le
                EI, GJ, mu, Ia, Sa = (props[k](y) for k in ("EI", "GJ", "mu", "Ia", "Sa"))
                # dof order inside element: [w1, th1, phi1, w2, th2, phi2]
                idx_w = [0, 1, 3, 4]; idx_t = [2, 5]
                ke[np.ix_(idx_w, idx_w)] += w * EI * np.outer(d2, d2)
                ke[np.ix_(idx_t, idx_t)] += w * GJ * np.outer(dNt, dNt)
                me[np.ix_(idx_w, idx_w)] += w * mu * np.outer(N, N)
                me[np.ix_(idx_t, idx_t)] += w * Ia * np.outer(Nt, Nt)
                C = -w * Sa * np.outer(N, Nt)      # cg aft of EA: nose-up twist moves the cg down (w up positive)
                me[np.ix_(idx_w, idx_t)] += C; me[np.ix_(idx_t, idx_w)] += C.T
            s = slice(3 * e, 3 * e + 6)
            K[s, s] += ke; M[s, s] += me
        keep = np.arange(3, nd)                      # clamp node 0
        self.K, self.M = K[np.ix_(keep, keep)], M[np.ix_(keep, keep)]
        self.keep, self.nd = keep, nd

    def modes(self, nm=6):
        lam, V = eigh(self.K, self.M, subset_by_index=[0, nm - 1])
        # mass-normalised already by scipy (V^T M V = I)
        return np.sqrt(np.maximum(lam, 0)), V

    def shape_at(self, y):
        """Interpolation rows mapping reduced dof vector -> (w, phi) at span station y."""
        e = min(int(np.searchsorted(self.y, y, side="right") - 1), self.n - 1)
        y0, y1 = self.y[e], self.y[e + 1]; le = y1 - y0; xi = (y - y0) / le
        N, _ = hermite(xi, le); Nt = np.array([1 - xi, xi])
        rw = np.zeros(self.nd); rp = np.zeros(self.nd)
        base = 3 * e
        for i, j in zip(range(4), [0, 1, 3, 4]): rw[base + j] = N[i]
        rp[base + 2] = Nt[0]; rp[base + 5] = Nt[1]
        return rw[self.keep], rp[self.keep]

    def static_tip(self, Fz):
        """Tip deflection for a unit tip force Fz (N): used to verify against PL^3/(3EI)."""
        f = np.zeros(self.nd); f[3 * self.n] = Fz
        u = np.linalg.solve(self.K, f[self.keep])
        return u[3 * (self.n - 1)]


def uniform_props(EI, GJ, mu, Ia, Sa, b, a):
    return dict(EI=lambda y: EI, GJ=lambda y: GJ, mu=lambda y: mu, Ia=lambda y: Ia, Sa=lambda y: Sa, b=lambda y: b, a=lambda y: a)
