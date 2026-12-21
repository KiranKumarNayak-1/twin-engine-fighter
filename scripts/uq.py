#!/usr/bin/env python3
"""Epistemic-uncertainty study: Latin-hypercube Monte Carlo over the assumed model inputs.
Usage: PYTHONPATH=src python3 scripts/uq.py N [A M S]   -> data/uq_<code>.npz"""
import os, sys, time, warnings
import numpy as np
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src")); sys.path.insert(0, os.path.join(ROOT, "scripts"))
from scipy.stats import qmc
from run_all import build_variant

PARAMS = [("f_fric", 0.92, 1.08), ("f_wave", 0.85, 1.15), ("f_K", 0.88, 1.12), ("f_kv", 0.85, 1.15),
          ("f_T", 0.95, 1.05), ("f_W", 0.95, 1.05), ("f_st", 0.80, 1.20)]
METRICS = ["Mmax_11km", "n_sus_M09_5km", "turn_rate", "ps_SL_M09", "ceiling", "takeoff_ground", "supercruise_Mmax"]


def lhs(n, seed, d=len(PARAMS)):
    u = qmc.LatinHypercube(d=d, seed=seed).random(n)
    lo = np.array([p[1] for p in PARAMS]); hi = np.array([p[2] for p in PARAMS])
    return lo + u * (hi - lo)


class Perturbed:
    def __init__(self, X):
        self.X = X
        self.A, self.P, self.v = X["A"], X["P"], X["v"]
        self.orig = dict(fr=self.A.cd0_friction, w=self.A.cd_wave, thr=self.P.thrust, kv=self.v["vortex_kv"], Ks=self.A.K_sub)
        pf = self.A.pf
        self.Ksup = lambda M: max(pf["AR"] * np.sqrt(M * M - 1) / (4 * pf["AR"] * np.sqrt(M * M - 1) - 2) * np.cos(np.radians(pf["sweep_le"])),
                                  1.1 / (np.pi * pf["AR"]))

    def apply(self, f):
        A, P, v, o = self.A, self.P, self.v, self.orig
        st0 = v["stores_cd"]

        def cd0(M, h):
            stores = f["f_st"] * st0 * (1.0 if M < 0.95 else 1.35)
            base = 0.0008 + (0.0004 if M > 1 else 0)
            return 1.08 * (f["f_fric"] * o["fr"](M, h) + f["f_wave"] * o["w"](M)) + stores + base

        def k_ind(M):
            if M < 0.9:
                return f["f_K"] * o["Ks"]
            if M >= 1.2:
                return f["f_K"] * self.Ksup(M)
            t = (M - 0.9) / 0.3
            return f["f_K"] * ((1 - t) * o["Ks"] + t * self.Ksup(1.2))
        A.cd0, A.k_ind = cd0, k_ind
        P.thrust = lambda M, h, mode="ab": tuple(f["f_T"] * x for x in o["thr"](M, h, mode))
        v["vortex_kv"] = o["kv"] * f["f_kv"]

    def metrics(self, fW):
        P, W0 = self.P, self.X["siz"]["W0"]
        Wc = fW * 0.85 * W0
        n = P.n_sustained(Wc, 0.9, 5000.0)
        return [P.max_mach(Wc, 11000.0), n, P.turn_rate(n, 0.9, 5000.0), P.ps(Wc, 0.9, 0.0)[0], P.ceiling(Wc, ps_min=5.0),
                P.takeoff(fW * W0)["ground"], P.max_mach(Wc, 12000.0, "mil")]


def run(code, N, seed=7, tag=''):
    t0 = time.time()
    X = build_variant(code)
    pt = Perturbed(X)
    nominal = []
    pt.apply(dict(f_fric=1, f_wave=1, f_K=1, f_kv=1, f_T=1, f_W=1, f_st=1))
    nominal = pt.metrics(1.0)
    S = lhs(N, seed)          # same design for every variant: common-mode error
    Y = np.zeros((N, len(METRICS)))
    for i, row in enumerate(S):
        f = {p[0]: row[j] for j, p in enumerate(PARAMS)}
        pt.apply(f)
        Y[i] = pt.metrics(f["f_W"])
        if i % 25 == 0:
            print(code, i, round(time.time() - t0), "s", flush=True)
    np.savez(os.path.join(ROOT, "data", "uq_%s%s.npz" % (code, tag)), S=S, Y=Y, nominal=np.array(nominal), params=[p[0] for p in PARAMS], metrics=METRICS)
    print(code, "done", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    N = int(sys.argv[1]); codes = sys.argv[2:] or ["A", "M", "S"]
    for c in codes:
        run(c, N, 7, "")                                   # common-mode: identical draws for all variants
        run(c, N, 100 + ord(c), "_ind")                    # independent draws
