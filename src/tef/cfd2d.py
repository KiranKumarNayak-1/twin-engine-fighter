"""Two-dimensional compressible Euler solver on structured body-fitted grids (finite volume, MUSCL + HLLC, SSP-RK3).

Grid: nodes X[ni+1, nj+1], Y[ni+1, nj+1] define ni x nj quadrilateral cells; i runs mostly along +x, j along +y (right-handed).
Two ghost layers per side. Boundary types per side (west, east, south, north): 'in' (fixed free stream), 'out' (zero gradient),
'wall' (slip wall, mirror state), 'sym' (same as wall).
Second order on smooth grids (van Albada limiter on index-space slopes); first order at shocks by limiting. Inviscid: it predicts pressure
(wave) drag and shock structure, not skin friction or separation. gamma = 1.4.
"""
import numpy as np
from numba import njit

GAM = 1.4


@njit(cache=True)
def _hllc(rl, ul, vl, pl, rr, ur, vr, pr, nx, ny, g):
    unl = ul * nx + vl * ny; unr = ur * nx + vr * ny
    cl = np.sqrt(g * pl / rl); cr = np.sqrt(g * pr / rr)
    El = pl / (g - 1) + 0.5 * rl * (ul * ul + vl * vl); Er = pr / (g - 1) + 0.5 * rr * (ur * ur + vr * vr)
    sL = min(unl - cl, unr - cr); sR = max(unl + cl, unr + cr)
    out = np.empty(4)
    if sL >= 0:
        out[0] = rl * unl; out[1] = rl * ul * unl + pl * nx; out[2] = rl * vl * unl + pl * ny; out[3] = (El + pl) * unl
        return out
    if sR <= 0:
        out[0] = rr * unr; out[1] = rr * ur * unr + pr * nx; out[2] = rr * vr * unr + pr * ny; out[3] = (Er + pr) * unr
        return out
    sM = (pr - pl + rl * unl * (sL - unl) - rr * unr * (sR - unr)) / (rl * (sL - unl) - rr * (sR - unr))
    if sM >= 0:
        f = rl * (sL - unl) / (sL - sM)
        Us0 = f; Us1 = f * (ul + (sM - unl) * nx); Us2 = f * (vl + (sM - unl) * ny)
        Us3 = f * (El / rl + (sM - unl) * (sM + pl / (rl * (sL - unl))))
        out[0] = rl * unl + sL * (Us0 - rl); out[1] = rl * ul * unl + pl * nx + sL * (Us1 - rl * ul)
        out[2] = rl * vl * unl + pl * ny + sL * (Us2 - rl * vl); out[3] = (El + pl) * unl + sL * (Us3 - El)
    else:
        f = rr * (sR - unr) / (sR - sM)
        Us0 = f; Us1 = f * (ur + (sM - unr) * nx); Us2 = f * (vr + (sM - unr) * ny)
        Us3 = f * (Er / rr + (sM - unr) * (sM + pr / (rr * (sR - unr))))
        out[0] = rr * unr + sR * (Us0 - rr); out[1] = rr * ur * unr + pr * nx + sR * (Us1 - rr * ur)
        out[2] = rr * vr * unr + pr * ny + sR * (Us2 - rr * vr); out[3] = (Er + pr) * unr + sR * (Us3 - Er)
    return out


@njit(cache=True)
def _vanalbada(a, b):
    eps = 1e-12
    return (a * (b * b + eps) + b * (a * a + eps)) / (a * a + b * b + 2 * eps)


@njit(cache=True)
def _residual(W, Sx_i, Sy_i, Sx_j, Sy_j, vol, ni, nj, g, order, R, lam):
    """W: primitive (4, ni+4, nj+4). R: output dU/dt*vol (4, ni, nj). lam: spectral radius sum per cell (ni, nj)."""
    R[:] = 0.0; lam[:] = 0.0
    wl = np.empty(4); wr = np.empty(4)
    for i in range(ni + 1):                       # faces between cells i-1 and i (padded index i+1, i+2)
        for j in range(nj):
            a = i + 1; b = i + 2; jj = j + 2
            for k in range(4):
                if order == 2:
                    dl = W[k, a, jj] - W[k, a - 1, jj]; dr = W[k, b, jj] - W[k, a, jj]
                    wl[k] = W[k, a, jj] + 0.5 * _vanalbada(dl, dr)
                    dl2 = W[k, b, jj] - W[k, a, jj]; dr2 = W[k, b + 1, jj] - W[k, b, jj]
                    wr[k] = W[k, b, jj] - 0.5 * _vanalbada(dl2, dr2)
                else:
                    wl[k] = W[k, a, jj]; wr[k] = W[k, b, jj]
            if wl[0] <= 0 or wl[3] <= 0 or wr[0] <= 0 or wr[3] <= 0:
                for k in range(4): wl[k] = W[k, a, jj]; wr[k] = W[k, b, jj]
            sx = Sx_i[i, j]; sy = Sy_i[i, j]; s = np.sqrt(sx * sx + sy * sy); nx = sx / s; ny = sy / s
            F = _hllc(wl[0], wl[1], wl[2], wl[3], wr[0], wr[1], wr[2], wr[3], nx, ny, g)
            if i > 0:
                for k in range(4): R[k, i - 1, j] -= F[k] * s
            if i < ni:
                for k in range(4): R[k, i, j] += F[k] * s
            c = np.sqrt(g * W[3, b, jj] / W[0, b, jj]); sp = abs(W[1, b, jj] * nx + W[2, b, jj] * ny) + c
            if i < ni: lam[i, j] += sp * s
            if i > 0: lam[i - 1, j] += sp * s
    for i in range(ni):
        for j in range(nj + 1):
            a = j + 1; b = j + 2; ii = i + 2
            for k in range(4):
                if order == 2:
                    dl = W[k, ii, a] - W[k, ii, a - 1]; dr = W[k, ii, b] - W[k, ii, a]
                    wl[k] = W[k, ii, a] + 0.5 * _vanalbada(dl, dr)
                    dl2 = W[k, ii, b] - W[k, ii, a]; dr2 = W[k, ii, b + 1] - W[k, ii, b]
                    wr[k] = W[k, ii, b] - 0.5 * _vanalbada(dl2, dr2)
                else:
                    wl[k] = W[k, ii, a]; wr[k] = W[k, ii, b]
            if wl[0] <= 0 or wl[3] <= 0 or wr[0] <= 0 or wr[3] <= 0:
                for k in range(4): wl[k] = W[k, ii, a]; wr[k] = W[k, ii, b]
            sx = Sx_j[i, j]; sy = Sy_j[i, j]; s = np.sqrt(sx * sx + sy * sy); nx = sx / s; ny = sy / s
            F = _hllc(wl[0], wl[1], wl[2], wl[3], wr[0], wr[1], wr[2], wr[3], nx, ny, g)
            if j > 0:
                for k in range(4): R[k, i, j - 1] -= F[k] * s
            if j < nj:
                for k in range(4): R[k, i, j] += F[k] * s
            c = np.sqrt(g * W[3, ii, b] / W[0, ii, b]); sp = abs(W[1, ii, b] * nx + W[2, ii, b] * ny) + c
            if j < nj: lam[i, j] += sp * s
            if j > 0: lam[i, j - 1] += sp * s
    for i in range(ni):
        for j in range(nj):
            for k in range(4): R[k, i, j] /= vol[i, j]


class Euler2D:
    def __init__(self, X, Y, bc, fs, order=2):
        """bc: dict with keys 'w','e','s','n' in {'in','out','wall'}; fs: free stream (rho,u,v,p) for 'in' faces."""
        self.X, self.Y = X, Y; self.ni, self.nj = X.shape[0] - 1, X.shape[1] - 1
        self.bc, self.fs, self.order = bc, np.array(fs, float), order
        ni, nj = self.ni, self.nj
        dxi, dyi = X[:, 1:] - X[:, :-1], Y[:, 1:] - Y[:, :-1]            # edges along j at each i-node line
        self.Sx_i, self.Sy_i = dyi, -dxi                                  # (ni+1, nj)
        dxj, dyj = X[1:, :] - X[:-1, :], Y[1:, :] - Y[:-1, :]            # edges along i at each j-node line
        self.Sx_j, self.Sy_j = -dyj, dxj                                  # (ni, nj+1)
        x = X; y = Y
        self.vol = 0.5 * np.abs((x[1:, 1:] - x[:-1, :-1]) * (y[:-1, 1:] - y[1:, :-1]) - (y[1:, 1:] - y[:-1, :-1]) * (x[:-1, 1:] - x[1:, :-1]))
        self.xc = 0.25 * (X[1:, 1:] + X[:-1, 1:] + X[1:, :-1] + X[:-1, :-1]); self.yc = 0.25 * (Y[1:, 1:] + Y[:-1, 1:] + Y[1:, :-1] + Y[:-1, :-1])
        self.W = np.zeros((4, ni + 4, nj + 4)); self.W[0] = fs[0]; self.W[1] = fs[1]; self.W[2] = fs[2]; self.W[3] = fs[3]
        self.t = 0.0; self.hist = []

    # ---------------------------------------------------------------- boundaries
    def _wallnormal_i(self, i, j):
        return self.Sx_i[i, j], self.Sy_i[i, j]

    def apply_bc(self):
        W, ni, nj = self.W, self.ni, self.nj
        I = slice(2, ni + 2); J = slice(2, nj + 2)
        # (ghost index, source interior index) for layers 1 and 2
        spec = {"w": [(1, 2), (0, 3)], "e": [(ni + 2, ni + 1), (ni + 3, ni)], "s": [(1, 2), (0, 3)], "n": [(nj + 2, nj + 1), (nj + 3, nj)]}
        for side, layers in spec.items():
            t = self.bc[side]
            for gidx, sidx in layers:
                if side in "we": gs, ss = (slice(None), gidx, J), (slice(None), sidx, J)
                else: gs, ss = (slice(None), I, gidx), (slice(None), I, sidx)
                if t == "in":
                    W[gs] = self.fs.reshape(4, 1)
                elif t == "out":
                    last = ni + 1 if side == "e" else (2 if side == "w" else (nj + 1 if side == "n" else 2))
                    W[gs] = W[(slice(None), last, J)] if side in "we" else W[(slice(None), I, last)]
                else:
                    if side == "w": nx, ny = self.Sx_i[0, :], self.Sy_i[0, :]
                    elif side == "e": nx, ny = self.Sx_i[ni, :], self.Sy_i[ni, :]
                    elif side == "s": nx, ny = self.Sx_j[:, 0], self.Sy_j[:, 0]
                    else: nx, ny = self.Sx_j[:, nj], self.Sy_j[:, nj]
                    m = np.sqrt(nx * nx + ny * ny); nx, ny = nx / m, ny / m
                    q = W[ss].copy(); un = q[1] * nx + q[2] * ny
                    q[1] -= 2 * un * nx; q[2] -= 2 * un * ny
                    W[gs] = q

    def interior(self):
        return self.W[:, 2:-2, 2:-2]

    # ---------------------------------------------------------------- time marching
    @staticmethod
    def _cons(W):
        r, u, v, p = W
        return np.array([r, r * u, r * v, p / (GAM - 1) + 0.5 * r * (u * u + v * v)])

    @staticmethod
    def _prim(U):
        r = U[0]; u = U[1] / r; v = U[2] / r; p = (GAM - 1) * (U[3] - 0.5 * r * (u * u + v * v))
        return np.array([r, u, v, np.maximum(p, 1e-8)])

    def _rhs(self):
        self.apply_bc()
        R = np.zeros((4, self.ni, self.nj)); lam = np.zeros((self.ni, self.nj))
        _residual(self.W, self.Sx_i, self.Sy_i, self.Sx_j, self.Sy_j, self.vol, self.ni, self.nj, GAM, self.order, R, lam)
        return R, lam

    def step(self, cfl, local=True, dt_fixed=None):
        W0 = self.interior().copy(); U0 = self._cons(W0)
        R, lam = self._rhs()
        dt = cfl * self.vol / lam * 2.0 if local else None            # lam holds sum(|s| * speed); dt = cfl * 2 V / lam
        if not local:
            dt = np.full_like(self.vol, dt_fixed if dt_fixed else cfl * (2.0 * self.vol / lam).min())
        U1 = U0 + dt * R; self.W[:, 2:-2, 2:-2] = self._prim(U1)
        R, _ = self._rhs(); U2 = 0.75 * U0 + 0.25 * (U1 + dt * R); self.W[:, 2:-2, 2:-2] = self._prim(U2)
        R, _ = self._rhs(); U3 = U0 / 3 + 2 / 3 * (U2 + dt * R); self.W[:, 2:-2, 2:-2] = self._prim(U3)
        res = np.sqrt(np.mean(((U3[0] - U0[0]) / dt) ** 2)) / self.fs[0]
        if not local: self.t += float(dt.flat[0])
        return res

    def solve_steady(self, iters=4000, cfl=0.8, tol=1e-6, verbose=False):
        r0 = None
        for n in range(iters):
            c = cfl * min(1.0, 0.2 + n / 200)
            r = self.step(c, True); r0 = r if r0 is None else r0
            self.hist.append(r)
            if verbose and n % 200 == 0: print(n, r)
            if r < tol * r0 and n > 200: break
        return self

    def run_unsteady(self, tend, cfl=0.5):
        while self.t < tend:
            lam = self._rhs()[1]; dt = min(cfl * (2.0 * self.vol / lam).min(), tend - self.t)
            self.step(0.0, False, dt_fixed=dt)
        return self

    # ---------------------------------------------------------------- utilities
    def wall_pressure(self, side="s"):
        """Pressure on the wall faces of the chosen side (cell-centre value of the adjacent cell) and face geometry."""
        if side == "s":
            p = self.W[3, 2:-2, 2]; sx, sy = self.Sx_j[:, 0], self.Sy_j[:, 0]; xf = 0.5 * (self.X[1:, 0] + self.X[:-1, 0])
        else:
            p = self.W[3, 2:-2, self.nj + 1]; sx, sy = self.Sx_j[:, self.nj], self.Sy_j[:, self.nj]; xf = 0.5 * (self.X[1:, -1] + self.X[:-1, -1])
        return xf, p, sx, sy


def tfi_grid(xb, yb, ytop, nj, stretch=1.0):
    """Transfinite grid between a bottom curve (xb, yb) and a flat top y = ytop; vertical lines; geometric stretching toward the wall."""
    s = np.linspace(0, 1, nj + 1)
    if stretch != 1.0: s = (np.exp(stretch * s) - 1) / (np.exp(stretch) - 1)
    X = np.repeat(xb[:, None], nj + 1, axis=1)
    Y = yb[:, None] + (ytop - yb[:, None]) * s[None, :]
    return X, Y
