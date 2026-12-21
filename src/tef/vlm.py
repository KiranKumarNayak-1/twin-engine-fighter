"""Vortex-lattice method (horseshoe vortices, flat wake) for multi-surface configurations."""
import numpy as np


def _seg(P, A, B):
    r1, r2 = P - A, P - B
    r0 = B - A
    cr = np.cross(r1, r2)
    n2 = np.sum(cr * cr, axis=-1)
    n1, n2n = np.linalg.norm(r1, axis=-1), np.linalg.norm(r2, axis=-1)
    dot = np.sum(r0 * (r1 / n1[..., None] - r2 / n2n[..., None]), axis=-1)
    k = np.where(n2 > 1e-10, dot / np.maximum(n2, 1e-10), 0.0)
    return cr * k[..., None] / (4 * np.pi)


def _semi(P, A, sign):
    """Semi-infinite leg from A along +x. sign=+1 flows out to infinity, -1 flows in from infinity."""
    u = np.array([1.0, 0, 0])
    r = P - A
    uxr = np.cross(u, r)
    n2 = np.sum(uxr * uxr, axis=-1)
    rn = np.linalg.norm(r, axis=-1)
    k = np.where(n2 > 1e-10, (1 + (r @ u) / rn) / np.maximum(n2, 1e-10), 0.0)
    return sign * uxr * k[..., None] / (4 * np.pi)


class Panels:
    def __init__(self):
        self.A = self.B = self.cp = self.n = self.c4 = None


def surface_grid(surf, nch, nsp, mirror_side=+1):
    """Corner grid (nsp+1, nch+1, 3) of one half of a surface, root to tip."""
    S = surf.secs
    s = S[0, 0] + (S[-1, 0] - S[0, 0]) * 0.5 * (1 - np.cos(np.linspace(0, np.pi / 2, nsp + 1) * 1.0)) ** 1.0
    s = np.linspace(S[0, 0], S[-1, 0], nsp + 1)
    s = S[0, 0] + (S[-1, 0] - S[0, 0]) * np.sin(np.linspace(0, np.pi / 2, nsp + 1)) ** 1.0
    xle = np.interp(s, S[:, 0], S[:, 1]); c = np.interp(s, S[:, 0], S[:, 2])
    xi = np.linspace(0, 1, nch + 1)
    G = np.zeros((nsp + 1, nch + 1, 3))
    sg = mirror_side
    d = surf.d * np.array([1, sg, 1])
    P0 = surf.P0 * np.array([1, sg, 1])
    for i in range(nsp + 1):
        G[i, :, 0] = P0[0] + xle[i] + xi * c[i]
        G[i, :, 1:] = P0[1:] + s[i] * d[1:]
    return G


def build(surfaces, nch=4, nsp=14):
    """Build panel arrays. Each surface contributes both halves; bound vortices run in +y."""
    A, B, CPs, N, W = [], [], [], [], []
    owner = []
    meta = []
    for si, surf in enumerate(surfaces):
        halves = []
        for sg in (+1, -1):
            G = surface_grid(surf, nch, nsp, sg)
            halves.append(G if sg == +1 else G[::-1])  # left half: reversed so y increases
        # left-half grid root->tip is y decreasing, reversed gives tip->root (y increasing)
        Gall = np.concatenate([halves[1], halves[0]], axis=0) if surf.mirror else halves[0]
        # drop duplicate root line
        if surf.mirror:
            Gall = np.concatenate([halves[1][:-1], halves[0]], axis=0)
        meta.append((len(A), Gall.shape[0] - 1, nch, Gall[:, 0, 1:3].copy()))
        for i in range(Gall.shape[0] - 1):
            for k in range(nch):
                a0, b0 = Gall[i, k], Gall[i + 1, k]
                d0, c0 = Gall[i, k + 1], Gall[i + 1, k + 1]
                Ab = a0 + 0.25 * (d0 - a0); Bb = b0 + 0.25 * (c0 - b0)
                cp = 0.5 * ((a0 + 0.75 * (d0 - a0)) + (b0 + 0.75 * (c0 - b0)))
                nv = np.cross(c0 - a0, b0 - d0)
                nv = nv / np.linalg.norm(nv)
                if nv[2] < 0:
                    nv = -nv
                A.append(Ab); B.append(Bb); CPs.append(cp); N.append(nv)
                W.append(0.5 * np.linalg.norm(np.cross(c0 - a0, b0 - d0)))
                owner.append(si)
    P = Panels()
    P.A, P.B, P.cp, P.n, P.area, P.owner = map(np.array, (A, B, CPs, N, W, owner))
    P.mid = 0.5 * (P.A + P.B)
    P.meta = meta
    return P


def influence(P, pts, trailing_only=False):
    """Induced velocity (npts, npan, 3) per unit circulation."""
    Q = pts[:, None, :]
    Aa, Bb = P.A[None], P.B[None]
    v = _semi(Q, Bb, +1) + _semi(Q, Aa, -1)
    if not trailing_only:
        v = v + _seg(Q, Aa, Bb)
    return v


def solve(P, alpha_deg, Sref, cbar, xref, beta_pg=1.0):
    a = np.radians(alpha_deg)
    V = np.array([np.cos(a), 0, np.sin(a)])
    Inf = influence(P, P.cp)
    Amat = np.einsum("ijk,ik->ij", Inf, P.n)
    rhs = -(P.n @ V)
    G = np.linalg.solve(Amat, rhs)
    l = P.B - P.A
    F = G[:, None] * np.cross(V[None, :], l)           # force / (rho V^2)
    Iw = influence(P, P.mid, trailing_only=True)
    vind = np.einsum("ijk,j->ik", Iw, G)
    Fi = G[:, None] * np.cross(vind, l)
    CDi_t = trefftz(P, G) / Sref
    Lh = np.array([-np.sin(a), 0, np.cos(a)]); Dh = np.array([np.cos(a), 0, np.sin(a)])
    q = 0.5
    CL = F.sum(0) @ Lh / (q * Sref)
    CDi = CDi_t
    r = P.mid - np.array([xref, 0, 0])
    Fv = F + Fi
    My = np.sum(-(r[:, 0]) * Fv[:, 2] + r[:, 2] * Fv[:, 0])
    Cm = My / (q * Sref * cbar)
    return dict(CL=float(CL), CDi=float(CDi), Cm=float(Cm), gamma=G, owner=P.owner, mid=P.mid, l=l,
                cl_loc=2 * G * l[:, 1] / np.maximum(P.area / np.maximum(np.abs(l[:, 1]), 1e-9), 1e-9) / np.maximum(np.abs(l[:, 1]), 1e-9))


def trefftz(P, G):
    """Induced drag/(0.5 rho V^2) from the far-wake (Trefftz plane) vortex legs."""
    legs, segs = [], []
    for (start, ns, nch, nodes) in P.meta:
        Gs = G[start:start + ns * nch].reshape(ns, nch).sum(1)
        gam = np.zeros(ns + 1)
        gam[1:] = Gs; gam[:-1] -= Gs
        # leg strength at node i = Gs[i-1] - Gs[i]
        gam = np.concatenate([[-Gs[0]], Gs[:-1] - Gs[1:], [Gs[-1]]])
        for i in range(ns + 1):
            legs.append((nodes[i, 0], nodes[i, 1], gam[i]))
        for j in range(ns):
            segs.append((nodes[j], nodes[j + 1], Gs[j]))
    L = np.array(legs)
    tot = 0.0
    for p0, p1, g in segs:
        mid = 0.5 * (p0 + p1); d = p1 - p0; ell = np.linalg.norm(d)
        if ell < 1e-9:
            continue
        dy, dz = mid[0] - L[:, 0], mid[1] - L[:, 1]
        r2 = dy * dy + dz * dz + 1e-6
        vy = np.sum(L[:, 2] / (2 * np.pi * r2) * (-dz)); vz = np.sum(L[:, 2] / (2 * np.pi * r2) * dy)
        n = np.array([-d[1], d[0]]) / ell
        tot += -g * (vy * n[0] + vz * n[1]) * ell
    return tot
