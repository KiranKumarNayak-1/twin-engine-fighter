#!/usr/bin/env python3
"""Verification of the 6-DOF simulator and demonstration manoeuvres. Writes data/sixdof.json and figures/research/sixdof_*.png"""
import json, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src")); sys.path.insert(0, os.path.join(ROOT, "scripts"))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from run_all import build_variant
from tef import sixdof
from tef.atmos import G0

plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25, "savefig.bbox": "tight"})
OUT = os.path.join(ROOT, "figures", "research"); os.makedirs(OUT, exist_ok=True)
R = {}


def freefall(S):
    """Zero aerodynamics and thrust: must follow h = h0 - g t^2 / 2 exactly."""
    S.coefficients = lambda *a, **k: (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    S.thrust = lambda *a, **k: (0.0, 0.0)
    x = np.zeros(18); x[0] = 100.0; x[6] = 1.0; x[12] = 5000.0; x[13] = S.m0
    H = S.run(x, lambda t, x: (0, 0, 0, 0), 5.0, 0.01)
    h_end = H[-1, 1 + 12]; ex = 5000.0 - 0.5 * G0 * 25.0
    return abs(h_end - ex)


def linearise(S, x, info):
    """Open-loop longitudinal Jacobian [u, w, q, theta] by central differences, controls frozen at trim."""
    cmd = (info["de"], 0.0, 0.0, info["thr"])
    def f(z):
        xx = x.copy(); u, w, q, th = z
        xx[0], xx[2], xx[4] = u, w, q; xx[6:10] = sixdof.euler_to_quat(0.0, th, 0.0)
        d = S.deriv(xx, cmd)
        e = 1e-6; xe = xx + e * d; xe[6:10] /= np.linalg.norm(xe[6:10])
        thd = (sixdof.quat_to_euler(xe[6:10])[1] - th) / e
        return np.array([d[0], d[2], d[4], thd])
    th0 = sixdof.quat_to_euler(x[6:10])[1]
    z0 = np.array([x[0], x[2], x[4], th0]); J = np.zeros((4, 4))
    for i in range(4):
        h = 1e-4 * max(abs(z0[i]), 1.0) if i < 2 else 1e-5
        zp, zm = z0.copy(), z0.copy(); zp[i] += h; zm[i] -= h
        J[:, i] = (f(zp) - f(zm)) / (2 * h)
    return np.linalg.eigvals(J)


def main():
    X = build_variant("A"); S = sixdof.Sim(X)
    R["freefall_h_err_m"] = freefall(sixdof.Sim(X))
    M, h = 0.9, 5000.0
    x, info = S.trim(M, h)
    R["trim"] = dict(M=M, h=h, alpha_deg=float(np.degrees(info["alpha"])), de_deg=float(np.degrees(info["de"])), thr=float(info["thr"]), resid=info["resid"], ok=bool(info["ok"]))
    # linear-model consistency
    ev_sim = np.sort_complex(linearise(S, x, info))
    L = X["stab"].derivs(M, h, fuel_frac=S.fuel_frac)
    ev_lin = np.sort_complex(np.linalg.eigvals(X["stab"].long_ss(L)[0]))
    R["eig_sim"] = [[float(z.real), float(z.imag)] for z in ev_sim]; R["eig_lin"] = [[float(z.real), float(z.imag)] for z in ev_lin]
    uns_s = max(ev_sim.real); uns_l = max(ev_lin.real)
    R["unstable_real_root"] = dict(sim=float(uns_s), linear=float(uns_l), rel_diff=float((uns_s - uns_l) / uns_l))
    # closed-loop disturbance recovery
    C = sixdof.FlightControl(S, x, info, M, h)
    x1 = x.copy(); x1[2] += x[0] * np.radians(2); x1[1] += x[0] * np.radians(1)
    H = S.run(x1, C, 20, 0.01); O = S.outputs(H, S)
    R["recovery"] = dict(alpha_final_deg=float(O[-1, 3]), beta_final_deg=float(O[-1, 4]), quat_norm_err=float(abs(np.linalg.norm(H[-1, 7:11]) - 1)), speed_change=float(O[-1, 1] - O[0, 1]))
    fig, ax = plt.subplots(1, 3, figsize=(10, 2.8))
    ax[0].plot(O[:, 0], O[:, 3], label=r"$\alpha$"); ax[0].plot(O[:, 0], O[:, 4], label=r"$\beta$"); ax[0].set_ylabel("deg"); ax[0].legend(); ax[0].set_title("2 deg alpha, 1 deg beta disturbance")
    ax[1].plot(O[:, 0], O[:, 5]); ax[1].set_ylabel("bank [deg]"); ax[1].set_title("Roll attitude")
    ax[2].plot(O[:, 0], O[:, 9]); ax[2].set_ylabel("$n_z$ [g]"); ax[2].set_title("Load factor")
    for a in ax: a.set_xlabel("t [s]")
    fig.savefig(os.path.join(OUT, "sixdof_recovery.png"), dpi=200); plt.close(fig)
    # manoeuvres
    def man(name, cmdfn, T):
        C2 = sixdof.FlightControl(S, x, info, M, h)
        def ctrl(t, xx):
            cmdfn(C2, t); return C2(t, xx)
        Hm = S.run(x, ctrl, T, 0.01); Om = S.outputs(Hm, S)
        return Om
    def pull(C2, t): C2.cmd_alpha = np.radians(9.0) if t > 1 else 0.0
    def roll(C2, t): C2.cmd_p = np.radians(120.0) if 1 < t < 4.0 else 0.0
    Op = man("pull", pull, 12); Or = man("roll", roll, 8)
    R["pull"] = dict(nz_max=float(Op[:, 9].max()), alpha_max_deg=float(Op[:, 3].max()), speed_loss=float(Op[0, 1] - Op[:, 1].min()))
    R["roll"] = dict(total_roll_deg=float(np.degrees(np.unwrap(np.radians(Or[:, 5])))[-1]), mean_rate_dps=float(np.degrees(np.unwrap(np.radians(Or[:, 5])))[-1] / 3.0), cmd_rate_dps=120.0, bank_max_deg=float(np.abs(Or[:, 5]).max()), beta_max_deg=float(np.abs(Or[:, 4]).max()))
    fig, ax = plt.subplots(1, 4, figsize=(11, 2.8))
    ax[0].plot(Op[:, 0], Op[:, 9]); ax[0].set_title("Pull-up: load factor"); ax[0].set_ylabel("$n_z$ [g]")
    ax[1].plot(Op[:, 0], Op[:, 1]); ax[1].set_title("Pull-up: speed"); ax[1].set_ylabel("m/s")
    ax[2].plot(Or[:, 0], Or[:, 5]); ax[2].set_title("Roll command: bank"); ax[2].set_ylabel("deg")
    ax[3].plot(Or[:, 0], Or[:, 4]); ax[3].set_title("Roll: sideslip"); ax[3].set_ylabel("deg")
    for a in ax: a.set_xlabel("t [s]")
    fig.savefig(os.path.join(OUT, "sixdof_manoeuvres.png"), dpi=200); plt.close(fig)
    json.dump(R, open(os.path.join(ROOT, "data", "sixdof.json"), "w"), indent=1)
    print(json.dumps(R, indent=1))


if __name__ == "__main__":
    main()
