#!/usr/bin/env python3
"""Verification of the 2-D Euler solver against exact solutions. Writes data/cfd_verification.json and figures/research/cfd_*.png"""
import json, os, sys, time
import numpy as np
from scipy.optimize import brentq
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from tef.cfd2d import Euler2D, tfi_grid, GAM

plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25, "savefig.bbox": "tight"})
OUT = os.path.join(ROOT, "figures", "research"); R = {}
g = GAM


# ------------------------------------------------------------------ exact solutions
def theta_beta(beta, M): return np.arctan(2 / np.tan(beta) * (M * M * np.sin(beta) ** 2 - 1) / (M * M * (g + np.cos(2 * beta)) + 2))
def weak_beta(M, th): return brentq(lambda b: theta_beta(b, M) - th, np.arcsin(1 / M) + 1e-7, np.radians(65.0) if th < 0.3 else np.radians(89.0))
def p_ratio_n(Mn): return 1 + 2 * g / (g + 1) * (Mn * Mn - 1)
def M2_after(M, beta, th):
    Mn = M * np.sin(beta); M2n = np.sqrt((1 + 0.5 * (g - 1) * Mn * Mn) / (g * Mn * Mn - 0.5 * (g - 1)))
    return M2n / np.sin(beta - th)
def pm(M): return np.sqrt((g + 1) / (g - 1)) * np.arctan(np.sqrt((g - 1) / (g + 1) * (M * M - 1))) - np.arctan(np.sqrt(M * M - 1))
def pm_inv(nu): return brentq(lambda M: pm(M) - nu, 1.0 + 1e-9, 50.0)
def p_isen(M): return (1 + 0.5 * (g - 1) * M * M) ** (-g / (g - 1))


def diamond_exact(M, tau):
    d = np.arctan(tau); b = weak_beta(M, d); p2 = p_ratio_n(M * np.sin(b)); M2 = M2_after(M, b, d)
    M3 = pm_inv(pm(M2) + 2 * d); p3 = p2 * p_isen(M3) / p_isen(M2)
    q = 0.5 * g * M * M
    return (p2 - p3) * tau / q, p2, p3      # Cd = (p2 - p3) t / (q c) with p in units of p_inf


def sod_exact(x, t, left=(1.0, 0.0, 1.0), right=(0.125, 0.0, 0.1), x0=0.5):
    rl, ul, pl = left; rr, ur, pr = right; cl, cr = np.sqrt(g * pl / rl), np.sqrt(g * pr / rr)
    def f(p, r, pk, c):
        if p > pk: A = 2 / ((g + 1) * r); B = (g - 1) / (g + 1) * pk; return (p - pk) * np.sqrt(A / (p + B))
        return 2 * c / (g - 1) * ((p / pk) ** ((g - 1) / (2 * g)) - 1)
    ps = brentq(lambda p: f(p, rl, pl, cl) + f(p, rr, pr, cr) + ur - ul, 1e-6, 10); us = 0.5 * (ul + ur) + 0.5 * (f(ps, rr, pr, cr) - f(ps, rl, pl, cl))
    xi = (x - x0) / t; rho = np.empty_like(x); u = np.empty_like(x); p = np.empty_like(x)
    rsl = rl * (ps / pl) ** (1 / g); csl = cl * (ps / pl) ** ((g - 1) / (2 * g))
    rsr = rr * ((ps / pr + (g - 1) / (g + 1)) / ((g - 1) / (g + 1) * ps / pr + 1)); S = ur + cr * np.sqrt((g + 1) / (2 * g) * ps / pr + (g - 1) / (2 * g))
    for k, s in enumerate(xi):
        if s < ul - cl: rho[k], u[k], p[k] = rl, ul, pl
        elif s < us - csl:
            if s > ul - cl:
                u[k] = 2 / (g + 1) * (cl + (g - 1) / 2 * ul + s); c = 2 / (g + 1) * (cl + (g - 1) / 2 * (ul - s)); rho[k] = rl * (c / cl) ** (2 / (g - 1)); p[k] = pl * (c / cl) ** (2 * g / (g - 1))
        elif s < us: rho[k], u[k], p[k] = rsl, us, ps
        elif s < S: rho[k], u[k], p[k] = rsr, us, ps
        else: rho[k], u[k], p[k] = rr, ur, pr
    return rho, u, p


# ------------------------------------------------------------------ cases
def case_wedge():
    M, th = 2.0, np.radians(10.0); ni, nj, L = 240, 120, 4.0
    xb = np.linspace(0, L, ni + 1); yb = np.where(xb > 1.0, (xb - 1.0) * np.tan(th), 0.0)
    X, Y = tfi_grid(xb, yb, 2.5, nj)
    S = Euler2D(X, Y, dict(w="in", e="out", s="wall", n="out"), (g, M, 0.0, 1.0)).solve_steady(3500, 0.8, 1e-9)
    xf, pw, _, _ = S.wall_pressure("s"); pl = pw[(xf > 2.0) & (xf < 3.5)].mean()
    beta = weak_beta(M, th); p2 = p_ratio_n(M * np.sin(beta))
    # shock angle: locate p crossing midway between p1 and p2 on several vertical lines
    pr = S.W[3, 2:-2, 2:-2]; pts = []
    for ic in range(int(0.45 * ni), int(0.9 * ni), 8):
        col = pr[ic]; k = np.argmax(col < 0.5 * (1 + p2))
        if 2 < k < nj - 2: pts.append((S.xc[ic, k], S.yc[ic, k]))
    pts = np.array(pts); ang = np.degrees(np.arctan(np.polyfit(pts[:, 0], pts[:, 1], 1)[0]))
    p_last = S.wall_pressure("s")[1]
    R["wedge"] = dict(M=M, theta_deg=10.0, p2_cfd=float(pl), p2_exact=float(p2), p2_err=float(pl / p2 - 1), beta_cfd_deg=float(ang), beta_exact_deg=float(np.degrees(beta)), beta_err_deg=float(ang - np.degrees(beta)), iters=len(S.hist))
    fig, ax = plt.subplots(figsize=(6.5, 2.6)); cs = ax.contourf(S.xc, S.yc, pr, 24, cmap="viridis"); plt.colorbar(cs, label="p / p$_\\infty$")
    ax.plot(S.X[:, 0], S.Y[:, 0], "k", lw=1); ax.set_aspect("equal"); ax.set_title("Mach 2, 10 deg ramp: pressure field"); fig.savefig(os.path.join(OUT, "cfd_wedge.png"), dpi=200); plt.close(fig)


def case_sod():
    out = {}
    fig, ax = plt.subplots(1, 3, figsize=(9, 2.6))
    for n in (100, 200, 400):
        xb = np.linspace(0, 1, n + 1); X = np.repeat(xb[:, None], 4, 1); Y = np.repeat(np.linspace(0, 0.1, 4)[None, :], n + 1, 0)
        S = Euler2D(X, Y, dict(w="out", e="out", s="wall", n="wall"), (1, 0, 0, 1))
        S.W[0, 2:-2, 2:-2] = np.where(S.xc < 0.5, 1.0, 0.125)[None] if False else np.where(S.xc < 0.5, 1.0, 0.125); S.W[3, 2:-2, 2:-2] = np.where(S.xc < 0.5, 1.0, 0.1)
        S.W[1] = 0; S.W[2] = 0
        S.run_unsteady(0.2, 0.5)
        rho = S.W[0, 2:-2, 3]; xc = S.xc[:, 1]; re, ue, pe = sod_exact(xc, 0.2)
        out[n] = float(np.mean(np.abs(rho - re)))
        if n == 400:
            ax[0].plot(xc, rho, ".", ms=2, label="CFD"); ax[0].plot(xc, re, "k", lw=.8, label="exact"); ax[0].set_title("density"); ax[0].legend()
            ax[1].plot(xc, S.W[1, 2:-2, 3], ".", ms=2); ax[1].plot(xc, ue, "k", lw=.8); ax[1].set_title("velocity")
            ax[2].plot(xc, S.W[3, 2:-2, 3], ".", ms=2); ax[2].plot(xc, pe, "k", lw=.8); ax[2].set_title("pressure")
    ns = sorted(out); R["sod"] = dict(L1_density={str(n): out[n] for n in ns}, observed_order=float(np.log(out[100] / out[400]) / np.log(4)))
    fig.savefig(os.path.join(OUT, "cfd_sod.png"), dpi=200); plt.close(fig)


def diamond(M, tau, ni, nj):
    c = 1.0; xb = np.concatenate([np.linspace(-1.5, 0, ni // 4, endpoint=False), np.linspace(0, c, ni // 2, endpoint=False), np.linspace(c, 3.0, ni // 4 + 1)])
    half = tau * c / 2.0                                  # half thickness at midchord = t/2
    yb = np.where((xb >= 0) & (xb <= c), half * (1 - np.abs(2 * xb / c - 1)), 0.0)
    X, Y = tfi_grid(xb, yb, 2.5, nj, 1.2)
    S = Euler2D(X, Y, dict(w="in", e="out", s="wall", n="out"), (g, M, 0.0, 1.0)).solve_steady(5000, 0.8, 1e-9)
    xf, pw, sx, sy = S.wall_pressure("s"); m = (xf > 0) & (xf < c)
    D = float(np.sum(pw[m] * sx[m]))                       # streamwise force on the body = -p*Sx_j with Sx_j = -dy -> sum p*(-Sx)... see sign test below
    D = -D                                                  # Sx_j = -dy on the lower grid boundary, so drag = -sum(p*Sx_j)
    return 2 * D / (0.5 * g * M * M * c), S


def case_diamond():
    rows = []
    for M in (1.5, 2.0, 2.5):
        ex, p2, p3 = diamond_exact(M, 0.06)
        cd, _ = diamond(M, 0.06, 360, 120)
        rows.append(dict(M=M, tau=0.06, Cd_cfd=float(cd), Cd_exact=float(ex), err=float(cd / ex - 1)))
    R["diamond"] = rows
    conv = []
    ex, _, _ = diamond_exact(2.0, 0.06)
    for ni, nj in ((120, 40), (240, 80), (480, 160)):
        cd, S = diamond(2.0, 0.06, ni, nj); conv.append(dict(ni=ni, nj=nj, Cd=float(cd), err=float(cd / ex - 1)))
    e = [abs(c["err"]) for c in conv]
    R["diamond_convergence"] = dict(levels=conv, observed_order=float(np.log(e[0] / e[2]) / np.log(4)) if e[2] > 0 else None)
    fig, ax = plt.subplots(figsize=(6.5, 2.8)); cs = ax.contourf(S.xc, S.yc, S.W[3, 2:-2, 2:-2], 30, cmap="viridis"); plt.colorbar(cs, label="p / p$_\\infty$")
    ax.set_xlim(-0.5, 2.0); ax.set_ylim(0, 1.0); ax.set_aspect("equal"); ax.set_title("Diamond airfoil t/c = 0.06, Mach 2 (finest grid)")
    fig.savefig(os.path.join(OUT, "cfd_diamond.png"), dpi=200); plt.close(fig)


if __name__ == "__main__":
    t = time.time(); case_wedge(); print("wedge", time.time() - t, R["wedge"])
    case_sod(); print("sod", R["sod"])
    case_diamond(); print(json.dumps(R["diamond"], indent=1), R["diamond_convergence"])
    json.dump(R, open(os.path.join(ROOT, "data", "cfd_verification.json"), "w"), indent=1)
