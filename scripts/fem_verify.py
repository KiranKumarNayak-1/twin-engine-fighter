#!/usr/bin/env python3
"""Verification of the beam FEM and Theodorsen p-k flutter solver. Writes data/fem_verification.json and figures/research/fem_*.png"""
import json, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import scipy.linalg as sl
from tef.fem import Wing, uniform_props
from tef.flutter import Flutter, theodorsen

plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25, "savefig.bbox": "tight"})
OUT = os.path.join(ROOT, "figures", "research")
R = {}


def goland(n_el=24):
    c = 1.8288
    return Wing(6.096, uniform_props(EI=9.77e6, GJ=0.99e6, mu=35.71, Ia=8.64, Sa=35.71 * 0.10 * c, b=c / 2, a=-0.34), n_el)


def kmethod(F, ks, bref):
    """Independent flutter solution: V-g (k) method on the same modal operator (uniform-chord wings)."""
    out = []
    for k in ks:
        A2 = F.Mh - F.nc2; Z = 0
        w_ = 1.0
        Abar1 = -F.nc1_V.astype(complex); A0bar = 0
        # build Z(k) = (k/b)^2 A2 - i (k/b) Abar1 + Abar0 with Abar1 = nc1_V + sum w C c1 ; Abar0 = sum w C c0
        Ab1 = F.nc1_V.astype(complex); Ab0 = np.zeros_like(Ab1)
        for (w1, b, c1), (w0, _, c0) in zip(F.circ1, F.circ0):
            C = theodorsen(k * b / bref)
            Ab1 = Ab1 + w1 * C * c1; Ab0 = Ab0 + w0 * C * c0
        Z = (k / bref) ** 2 * A2 + 1j * (k / bref) * Ab1 + Ab0
        mu = sl.eigvals(Z, F.Kh)
        for m in mu:
            if abs(m.real) > 1e-14:
                V = 1 / np.sqrt(abs(m.real)) if m.real > 0 else np.nan
                out.append((k, V, m.imag / m.real))
    return np.array(out)


def main():
    # 1 cantilever frequencies (analytic Euler-Bernoulli / St-Venant)
    EI, GJ, mu, Ia, L = 9.77e6, 0.99e6, 35.71, 8.64, 6.096
    W = Wing(L, uniform_props(EI, GJ, mu, Ia, 0.0, 0.9, -0.3), 24); om, _ = W.modes(6)
    ana_b = [(1.8751 ** 2) * np.sqrt(EI / (mu * L ** 4)), (4.6941 ** 2) * np.sqrt(EI / (mu * L ** 4)), (7.8548 ** 2) * np.sqrt(EI / (mu * L ** 4)), (10.9955 ** 2) * np.sqrt(EI / (mu * L ** 4))]
    ana_t = [(np.pi / 2) * np.sqrt(GJ / (Ia * L ** 2)), (3 * np.pi / 2) * np.sqrt(GJ / (Ia * L ** 2)), (5 * np.pi / 2) * np.sqrt(GJ / (Ia * L ** 2))]
    allana = sorted(ana_b + ana_t)
    R["cantilever"] = dict(fem=[float(x) for x in om[:5]], analytic=[float(x) for x in allana[:5]], rel_err=[float(a / b - 1) for a, b in zip(om[:5], allana[:5])])
    R["tip_static"] = float(W.static_tip(1000.0) / (1000 * L ** 3 / (3 * EI)) - 1)
    # 2 divergence speed against the closed-form solution
    rho = 1.225; b = 0.9144; a = -0.34; e = b * (a + 0.5)
    Vd_ana = np.pi / (2 * L) * np.sqrt(GJ / (2 * np.pi * rho * b * e))
    W2 = goland(); F2 = Flutter(W2, rho, 6)
    Vd = F2.divergence_speed()
    R["divergence"] = dict(analytic=float(Vd_ana), fem=float(Vd), rel_err=float(Vd / Vd_ana - 1))
    # 3 flutter: p-k versus independent k-method, and residual of the characteristic equation
    fl = F2.flutter_speed(40.0, 250.0, 1.0)
    R["goland_pk"] = dict(V_flutter=fl["V"], omega=fl["omega"], branch=fl["branch"], rho=rho)
    if fl["V"]:
        kf = fl["omega"] * b / fl["V"]
        T = kmethod(F2, [kf], b)
        j = np.argmin(np.abs(T[:, 1] - fl["V"]))
        R["goland_kmethod_at_kf"] = dict(k=float(kf), V=float(T[j, 1]), g=float(T[j, 2]), V_rel_diff=float(T[j, 1] / fl["V"] - 1))
        p = 1j * fl["omega"]; A2, A1, A0 = F2.matrices(fl["V"], p, 1.0)
        sv = np.linalg.svd(p * p * A2 + p * A1 + A0, compute_uv=False)
        R["goland_residual"] = float(sv[-1] / sv[0])
    # figure: V-g and V-omega
    P = fl["P"]; Vs = fl["Vs"]
    fig, ax = plt.subplots(1, 2, figsize=(9, 3))
    for j in range(4):
        ax[0].plot(Vs, P[:, j].imag, label=f"branch {j+1}"); ax[1].plot(Vs, P[:, j].real)
    ax[0].set_xlabel("V [m/s]"); ax[0].set_ylabel("frequency [rad/s]"); ax[0].legend(fontsize=7)
    ax[1].set_xlabel("V [m/s]"); ax[1].set_ylabel("damping rate Re(p) [1/s]"); ax[1].axhline(0, color="k", lw=.7); ax[1].set_ylim(-60, 30)
    fig.suptitle("Goland wing, strip-theory p-k (rho = 1.225)", fontsize=9)
    fig.savefig(os.path.join(OUT, "fem_goland_pk.png"), dpi=200); plt.close(fig)
    json.dump(R, open(os.path.join(ROOT, "data", "fem_verification.json"), "w"), indent=1)
    print(json.dumps(R, indent=1))


if __name__ == "__main__":
    main()
