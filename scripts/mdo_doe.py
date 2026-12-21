#!/usr/bin/env python3
"""Design of experiments for the MDO study.  Usage: PYTHONPATH=src python3 scripts/mdo_doe.py A 60  -> data/mdo_doe_A.jsonl (resumable)"""
import sys, os, json, warnings
import numpy as np
warnings.filterwarnings("ignore")
from scipy.stats import qmc
from tef import mdo
code, n = sys.argv[1], int(sys.argv[2])
out = f"data/mdo_doe_{code}.jsonl"
done = sum(1 for _ in open(out)) if os.path.exists(out) else 0
U = qmc.LatinHypercube(d=5, seed=11, optimization="random-cd").random(n)
X = np.vstack([mdo.LO + U * (mdo.HI - mdo.LO)])
X = np.vstack([[1, 1, 0, 1, 1], X])               # row 0 = baseline
for i in range(done, len(X)):
    try:
        r = mdo.evaluate(code, X[i]); r["ok"] = True
    except Exception as e:
        r = dict(ok=False, err=str(e)[:80])
    r["x"] = [float(t) for t in X[i]]
    open(out, "a").write(json.dumps(r) + "\n")
