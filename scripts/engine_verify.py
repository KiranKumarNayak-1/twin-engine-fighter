#!/usr/bin/env python3
"""Verification of the component-level turbofan. Writes data/engine_verification.json and figures/research/eng_*.png"""
import json, os, sys, warnings
import numpy as np
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src")); sys.path.insert(0, os.path.join(ROOT, "scripts"))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from run_all import build_variant
from tef.enginecomp import Engine, comp_map, surge_phi, HPR, ASSUME

plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25, "savefig.bbox": "tight"})
OUT = os.path.join(ROOT, "figures", "research"); R = {}


def main():
    X = build_variant("A"); s = X["eng"].s
    m0 = X["eng"].thrust(0.0, 0.0, "mil")["m0"]
    E = Engine(fpr=s["fpr"], opr=s["opr"], bpr=s["bpr"], t4=s["t4"], m0=m0)
    R["design_inputs"] = dict(fpr=s["fpr"], opr=s["opr"], bpr=s["bpr"], t4=s["t4"], m0=float(m0))
    o = E.steady(0.0, 0.0, s["t4"])
    R["design_closure"] = dict(max_residual=o["resid"], F_N=float(o["F"]), n1=o["n1"], n2=o["n2"], bpr=o["bpr"], sm_fan=float(o["sm_fan"]), sm_hpc=float(o["sm_hpc"]))
    # throttle sweep at SLS, plus energy checks
    T4s = np.arange(s["t4"], 1299, -50.0); sw = E.lapse(0.0, 0.0, list(T4s)); ok = [q for q in sw if q["ok"]]
    R["throttle"] = [dict(T4=q["T4"], F_kN=q["F"] / 1e3, n1=q["n1"], n2=q["n2"], bpr=q["bpr"], sm_fan=q["sm_fan"], sm_hpc=q["sm_hpc"], tsfc=q["mdot_fuel"] / q["F"] * 1e6) for q in ok]
    R["throttle_all_converged"] = bool(len(ok) == len(sw))
    eff = []
    for (M, h) in ((0.0, 0), (0.9, 5000), (1.4, 11000), (2.0, 12000)):
        q = E.steady(M, h, s["t4"], ok[0]["x"]); V0 = E.flight(M, h)[3]
        fuel_power = q["mdot_fuel"] * 0.99 * HPR
        eff.append(dict(M=M, h=h, ok=bool(q["ok"]), overall_eff=float(q["F"] * V0 / fuel_power) if V0 > 0 else 0.0, hp_balance=float(abs(q["P_hpt"] / q["P_hpc"] - 1)), lp_balance=float(abs(q["P_lpt"] / q["P_fan"] - 1))))
    R["energy_checks"] = eff
    # lapse versus the repository's parametric engine
    rows = []; F00 = None; G00 = None
    for (M, h) in ((0.0, 0), (0.6, 3000), (0.9, 5000), (1.2, 8000), (1.6, 11000), (2.0, 12000)):
        qc = E.steady(M, h, s["t4"], ok[0]["x"]); qp = X["eng"].thrust(M, h, "mil")["F"]
        if F00 is None: F00, G00 = qc["F"], qp
        rows.append(dict(M=M, h=h, comp_norm=float(qc["F"] / F00), param_norm=float(qp / G00), ratio=float((qc["F"] / F00) / (qp / G00)), ok=bool(qc["ok"])))
    R["lapse_vs_parametric"] = rows
    R["lapse_max_dev"] = float(max(abs(r["ratio"] - 1) for r in rows if r["ok"]))
    # transient: SLS idle to MIL, step and scheduled fuel
    idle = [q for q in ok if q["sm_hpc"] >= 0.05 and q["sm_fan"] >= 0.05][-1]; n1i, n2i, ui = idle["n1"], idle["n2"], idle["x"][:5]
    tr = {}; Fmil = ok[0]["F"]
    for name, rate in (("step", None), ("600 K/s", 600.0), ("300 K/s", 300.0), ("150 K/s", 150.0), ("75 K/s", 75.0), ("40 K/s", 40.0)):
        fn = (lambda t: s["t4"] if t > 0.2 else idle["T4"]) if rate is None else (lambda t, r=rate: idle["T4"] + min(max(t - 0.2, 0) * r, s["t4"] - idle["T4"]))
        H = E.transient(0.0, 0.0, fn, n1i, n2i, 14.0, 0.01, ui)
        surged = bool(H[-1, 0] < 13.98)
        hit = np.where(H[:, 4] > idle["F"] + 0.95 * (Fmil - idle["F"]))[0]
        tr[name] = dict(H=H, surged=surged, t_surge=float(H[-1, 0]) if surged else None, t95=float(H[hit[0], 0]) if len(hit) else None,
                        min_sm_fan=float(H[:, 5].min()), min_sm_hpc=float(H[:, 6].min()), F_end_kN=float(H[-1, 4] / 1e3))
    R["transient"] = {k: {kk: vv for kk, vv in v_.items() if kk != "H"} for k, v_ in tr.items()}
    R["transient_idle_F_kN"] = float(idle["F"] / 1e3); R["transient_idle_T4"] = idle["T4"]; R["transient_mil_F_kN"] = float(Fmil / 1e3)
    # figures
    fig, ax = plt.subplots(1, 3, figsize=(11, 3))
    for n in (0.6, 0.7, 0.8, 0.9, 1.0, 1.05):
        ph = np.linspace(0.55, 1.2, 60); pr = [comp_map(n, p, E.tau_cd, E.eta_cd, ASSUME["s1"], ASSUME["s2"]) for p in ph]
        ax[0].plot([x[3] for x in pr], [x[1] for x in pr], lw=.8, color="0.5")
    ps = surge_phi(ASSUME["s1"], ASSUME["s2"]); ns = np.linspace(0.5, 1.05, 30)
    sl = [comp_map(n, ps, E.tau_cd, E.eta_cd, ASSUME["s1"], ASSUME["s2"]) for n in ns]
    ax[0].plot([x[3] for x in sl], [x[1] for x in sl], "r--", label="surge line")
    ph_ok = [E.path(q["x"][:5], q["n1"], q["n2"], q["T4"], *E.flight(0, 0), )[1] for q in ok] if False else None
    ax[0].plot([q["x"][2] * q["n2"] for q in ok], [q["pic"] for q in ok], "ko-", ms=3, label="steady operating line"); ax[0].set_xlabel("relative corrected flow"); ax[0].set_ylabel("HPC pressure ratio"); ax[0].legend(fontsize=7); ax[0].set_title("HPC map (generic) and operating line")
    ax[1].plot([q["T4"] for q in ok], [q["sm_fan"] * 100 for q in ok], label="fan"); ax[1].plot([q["T4"] for q in ok], [q["sm_hpc"] * 100 for q in ok], label="HPC"); ax[1].set_xlabel("T4 [K]"); ax[1].set_ylabel("surge margin [%]"); ax[1].legend(); ax[1].set_title("Steady surge margin, SLS")
    for name, c in (("step", "C3"), ("300 K/s", "C1"), ("75 K/s", "C0")):
        H = tr[name]["H"]; ax[2].plot(H[:, 0], H[:, 4] / 1e3, color=c, label=name + (" (surge)" if tr[name]["surged"] else ""))
    ax[2].set_xlabel("t [s]"); ax[2].set_ylabel("net thrust [kN]"); ax[2].legend(); ax[2].set_title("Acceleration idle to military")
    fig.savefig(os.path.join(OUT, "eng_component.png"), dpi=200); plt.close(fig)
    json.dump(R, open(os.path.join(ROOT, "data", "engine_verification.json"), "w"), indent=1, default=float)
    print(json.dumps({k: R[k] for k in ("design_closure", "energy_checks", "lapse_vs_parametric", "lapse_max_dev", "transient", "transient_idle_F_kN", "transient_mil_F_kN")}, indent=1, default=float))


if __name__ == "__main__":
    main()
