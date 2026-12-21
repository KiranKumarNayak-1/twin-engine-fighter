#!/usr/bin/env python3
import json, os, sys
import numpy as np
from scipy.stats import spearmanr
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
plt.rcParams.update({"font.family": "serif", "font.size": 8.5, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .25, "figure.dpi": 150, "savefig.bbox": "tight"})
OUT = os.path.join(ROOT, "figures", "research"); os.makedirs(OUT, exist_ok=True)
COL = dict(A="#0a8fc2", M="#d98a00", S="#11a35f")
LAB = dict(Mmax_11km="Max Mach, 11 km", n_sus_M09_5km="Sustained load factor, M0.9 / 5 km [g]", turn_rate="Sustained turn rate [deg/s]",
           ps_SL_M09="Specific excess power, SL M0.9 [m/s]", ceiling="Service ceiling Ps>=5 [m]", takeoff_ground="Take-off ground roll [m]",
           supercruise_Mmax="Max dry Mach at 12 km (supercruise)")
PN = dict(f_fric="friction drag", f_wave="wave drag", f_K="induced drag", f_kv="vortex lift Kv", f_T="thrust", f_W="mass", f_st="stores drag")
D, I = {}, {}
for c in "AMS":
    d = np.load(os.path.join(ROOT, "data", "uq_%s.npz" % c)); D[c] = d
    I[c] = np.load(os.path.join(ROOT, "data", "uq_%s_ind.npz" % c))
mets = [str(m) for m in D["A"]["metrics"]]; pars = [str(p) for p in D["A"]["params"]]
S = {}
for j, m in enumerate(mets):
    S[m] = {}
    for c in "AMS":
        y = D[c]["Y"][:, j]
        S[m][c] = dict(nominal=float(D[c]["nominal"][j]), mean=float(y.mean()), sd=float(y.std()), p05=float(np.percentile(y, 5)), p95=float(np.percentile(y, 95)))
    for tag, DD in (("common", D), ("indep", I)):
        sg = -1.0 if m == "takeoff_ground" else 1.0      # shorter ground roll is better
        yA, yM, yS = (sg * DD[c]["Y"][:, j] for c in "AMS")
        S[m]["P_" + tag] = {"S>A": float(np.mean(yS > yA)), "A>M": float(np.mean(yA > yM)), "S>M": float(np.mean(yS > yM)),
                            "best": {c: float(np.mean((sg * DD[c]["Y"][:, j] >= np.maximum.reduce([sg * DD[k]["Y"][:, j] for k in "AMS"])))) for c in "AMS"}}
# Spearman sensitivities
sens = {c: np.array([[spearmanr(D[c]["S"][:, k], D[c]["Y"][:, j])[0] for k in range(len(pars))] for j in range(len(mets))]) for c in "AMS"}
json.dump(dict(summary=S, spearman={c: sens[c].tolist() for c in "AMS"}, params=pars, metrics=mets, n=int(D["A"]["Y"].shape[0])), open(os.path.join(ROOT, "data", "uq_summary.json"), "w"), indent=1)
# Fig 1 distributions
fig, axs = plt.subplots(2, 4, figsize=(9.2, 4.4)); axs = axs.ravel()
for j, m in enumerate(mets):
    ax = axs[j]
    for k, c in enumerate("AMS"):
        y = D[c]["Y"][:, j]
        vp = ax.violinplot([y], positions=[k], widths=.8, showextrema=False)
        for b in vp["bodies"]:
            b.set_facecolor(COL[c]); b.set_alpha(.55)
        ax.plot([k], [D[c]["nominal"][j]], "k_", ms=14)
    ax.set_xticks([0, 1, 2]); ax.set_xticklabels(["TEF-A", "TEF-M", "TEF-S"]); ax.set_title(LAB[m], fontsize=7.5)
axs[-1].axis("off")
axs[-1].text(0, .6, "Violins: 600-sample Latin-hypercube\ndistribution (common-mode draws).\nBlack tick: nominal value.", fontsize=7.5)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "uq_distributions.pdf")); fig.savefig(os.path.join(OUT, "uq_distributions.png"), dpi=200); plt.close(fig)
# Fig 2 sensitivity
fig, axs = plt.subplots(1, 3, figsize=(10.5, 3.9), sharey=True)
for ax, c in zip(axs, "AMS"):
    im = ax.imshow(sens[c], cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    ax.set_xticks(range(len(pars))); ax.set_xticklabels([PN[p] for p in pars], rotation=40, ha="right", fontsize=8)
    ax.set_title("TEF-" + c); ax.grid(False)
    for (i, k), v in np.ndenumerate(sens[c]):
        ax.text(k, i, "%.1f" % v, ha="center", va="center", fontsize=7.5, color="k" if abs(v) < .6 else "w")
axs[0].set_yticks(range(len(mets))); axs[0].set_yticklabels([LAB[m].split(" [")[0] for m in mets], fontsize=8)
fig.colorbar(im, ax=axs, shrink=.8, label="Spearman rank correlation")
fig.savefig(os.path.join(OUT, "uq_sensitivity.pdf")); fig.savefig(os.path.join(OUT, "uq_sensitivity.png"), dpi=200); plt.close(fig)
# Fig 3 pairwise probabilities
fig, ax = plt.subplots(figsize=(6.4, 3.0))
pairs = ["S>A", "A>M", "S>M"]
for k, tag in enumerate(("common", "indep")):
    for i, m in enumerate(mets):
        pass
w = .38
x = np.arange(len(mets))
for k, (pair, c) in enumerate(zip(pairs, ["#11a35f", "#0a8fc2", "#d98a00"])):
    pass
heat = np.array([[S[m]["P_common"][p] for p in pairs] for m in mets])
im = ax.imshow(heat, cmap="PuOr", vmin=0, vmax=1, aspect="auto")
ax.set_xticks(range(3)); ax.set_xticklabels(["P(S > A)", "P(A > M)", "P(S > M)"]); ax.set_yticks(range(len(mets))); ax.set_yticklabels([LAB[m].split(" [")[0] for m in mets], fontsize=7)
for (i, k), v in np.ndenumerate(heat):
    ax.text(k, i, "%.2f" % v, ha="center", va="center", fontsize=7)
ax.grid(False); ax.set_title("Probability that one configuration outperforms another (higher is better)", fontsize=8)
fig.colorbar(im, ax=ax, shrink=.8)
fig.savefig(os.path.join(OUT, "uq_ranking.pdf")); fig.savefig(os.path.join(OUT, "uq_ranking.png"), dpi=200); plt.close(fig)
for m in mets:
    print(m, {c: (round(S[m][c]["nominal"], 2), round(S[m][c]["p05"], 2), round(S[m][c]["p95"], 2)) for c in "AMS"}, {k: round(v, 2) for k, v in S[m]["P_common"].items() if k != "best"}, {k: round(v, 2) for k, v in S[m]["P_indep"].items() if k != "best"})
