#!/usr/bin/env python3
"""Surrogate + constrained Pareto search + full-model verification.  Usage: PYTHONPATH=src python3 scripts/mdo_analyze.py A"""
import sys, json, warnings
import numpy as np
warnings.filterwarnings("ignore")
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from sklearn.gaussian_process import GaussianProcessRegressor as GPR
from sklearn.gaussian_process.kernels import RBF, WhiteKernel, ConstantKernel as C
from sklearn.model_selection import cross_val_predict, KFold
from tef import mdo

code = sys.argv[1]
rows = [json.loads(l) for l in open(f"data/mdo_doe_{code}.jsonl")]
rows = [r for r in rows if r.get("ok")]
base = rows[0]; X = np.array([r["x"] for r in rows[1:]]); n = len(X)
U = (X - mdo.LO) / (mdo.HI - mdo.LO)
keys = ["MTOW", "n_sus", "Mmax_11km", "takeoff", "tip_defl_frac", "SM09", "ps_SL_M09"]
gp, cv = {}, {}
for k in keys:
    y = np.array([r[k] for r in rows[1:]]); mu, sd = y.mean(), y.std() + 1e-12; z = (y - mu) / sd
    ker = C(1.0) * RBF(np.ones(5), (0.05, 20.0)) + WhiteKernel(1e-3, (1e-8, 1e-1))
    g = GPR(ker, normalize_y=False, n_restarts_optimizer=3, random_state=0).fit(U, z)
    pred = cross_val_predict(GPR(g.kernel_, optimizer=None), U, z, cv=KFold(n, shuffle=True, random_state=1))   # kernel fixed, 10-fold style check
    pred = cross_val_predict(GPR(g.kernel_, optimizer=None), U, z, cv=KFold(10, shuffle=True, random_state=1))
    r2 = 1 - np.sum((pred - z) ** 2) / np.sum((z - z.mean()) ** 2)
    gp[k] = (g, mu, sd); cv[k] = dict(r2=float(r2), rmse_pct_of_range=float(100 * np.sqrt(np.mean((pred - z) ** 2)) * sd / (y.max() - y.min())))
def S(k, u):
    g, mu, sd = gp[k]; return g.predict(u) * sd + mu

# Constraints (the limits are ASSUMED screening limits, stated in the report)
lim = dict(Mmax=base["Mmax_11km"] - 0.05, takeoff=base["takeoff"] * 1.00, tip=0.15, SM=-0.06)
rng = np.random.default_rng(5); Us = rng.random((150000, 5))
Ms = S("MTOW", Us); Ns = S("n_sus", Us); Mx = S("Mmax_11km", Us); To = S("takeoff", Us); Tp = S("tip_defl_frac", Us); Sm = S("SM09", Us)
feas = (Mx >= lim["Mmax"]) & (To <= lim["takeoff"]) & (Tp <= lim["tip"]) & (Sm >= lim["SM"])
idx = np.where(feas)[0]
# Pareto: minimise MTOW, maximise n_sus
o = idx[np.argsort(Ms[idx])]; best = -1e9; par = []
for i in o:
    if Ns[i] > best: par.append(i); best = Ns[i]
par = np.array(par); sel = par[np.linspace(0, len(par) - 1, min(5, len(par))).astype(int)]
ver = []
for i in sel:
    x = mdo.LO + Us[i] * (mdo.HI - mdo.LO); t = mdo.evaluate(code, x)
    ver.append(dict(x=[float(a) for a in x], surrogate=dict(MTOW=float(Ms[i]), n_sus=float(Ns[i]), Mmax=float(Mx[i]), takeoff=float(To[i]), tip=float(Tp[i]), SM=float(Sm[i])), full=t))
res = dict(code=code, n_doe=int(n), names=mdo.NAMES, lo=mdo.LO.tolist(), hi=mdo.HI.tolist(), baseline=base, limits=lim, cv=cv,
           feasible_fraction=float(feas.mean()), n_pareto=int(len(par)), verified=ver)
json.dump(res, open(f"data/mdo_{code}.json", "w"), indent=1)

fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
ax[0].scatter(Ms[~feas][::40], Ns[~feas][::40], s=2, c="#cfd6df", label="surrogate, infeasible")
ax[0].scatter(Ms[idx][::20], Ns[idx][::20], s=2, c="#8fc9e0", label="surrogate, feasible")
ax[0].plot(Ms[par], Ns[par], c="#0b6e99", lw=1.6, label="Pareto front (surrogate)")
ax[0].scatter([v["full"]["MTOW"] for v in ver], [v["full"]["n_sus"] for v in ver], marker="s", c="k", s=26, label="re-run with full model", zorder=5)
ax[0].scatter([base["MTOW"]], [base["n_sus"]], marker="*", s=130, c="#d9480f", label="baseline", zorder=6)
ax[0].set_xlabel("MTOW (kg)"); ax[0].set_ylabel("sustained load factor, M0.9 / 5 km"); ax[0].legend(fontsize=7); ax[0].grid(alpha=.3)
for j, k in enumerate(["MTOW", "n_sus"]):
    y = np.array([r[k] for r in rows[1:]]); g, mu, sd = gp[k]
    p = cross_val_predict(GPR(g.kernel_, optimizer=None), U, (y - mu) / sd, cv=KFold(10, shuffle=True, random_state=1)) * sd + mu
    ax[1 + j].scatter(y, p, s=12, c="#0b6e99"); lo_, hi_ = y.min(), y.max(); ax[1 + j].plot([lo_, hi_], [lo_, hi_], "k--", lw=.8)
    ax[1 + j].set_title(f"{k}: cross-validated, R2 = {cv[k]['r2']:.3f}", fontsize=9); ax[1 + j].set_xlabel("full model"); ax[1 + j].set_ylabel("surrogate"); ax[1 + j].grid(alpha=.3)
plt.tight_layout(); plt.savefig(f"figures/research/mdo_{code}.png", dpi=140)
print(json.dumps(dict(cv=cv, feasible=res["feasible_fraction"], npar=len(par)), indent=1))
for v in ver: print({k: round(v["full"][k], 3) for k in ("MTOW", "n_sus", "Mmax_11km", "takeoff", "tip_defl_frac", "SM09")}, "| surrogate", {k: round(a, 3) for k, a in v["surrogate"].items()}, [round(a, 2) for a in v["x"]])
print("baseline", {k: round(base[k], 3) for k in ("MTOW", "n_sus", "Mmax_11km", "takeoff", "tip_defl_frac", "SM09")})
