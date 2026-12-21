#!/usr/bin/env python3
"""Does the design model's thickness trend in supersonic wave drag agree with Euler CFD on a section?  -> data/cfd_thickness.json
Compares ratios Cd(tau)/Cd(tau_ref) for: exact shock-expansion, 2-D Euler CFD (diamond section), and the model's Mach-cut wave drag for the full TEF-A wing."""
import sys, json, os
import numpy as np
sys.path.insert(0, "scripts"); sys.path.insert(0, "src")
import cfd_verify as C
from tef import mdo, config, aero as AE
SC = [0.85, 1.0, 1.3]; TAU0 = 0.045; MS = [1.5, 2.0]
out = dict(scales=SC, tau0=TAU0, M=MS, cfd={}, exact={}, model={})
for M in MS:
    cd = [float(C.diamond(M, TAU0 * s, 240, 80)[0]) for s in SC]
    ex = [float(C.diamond_exact(M, TAU0 * s)[0]) for s in SC]
    out["cfd"][str(M)] = cd; out["exact"][str(M)] = ex
for s in SC:
    v = mdo.make_variant("A", [1, 1, 0, s, 1]); ac = config.build(v)
    A = AE.Aero(v, ac, [p for p in ac.parts if p.group in ("wing", "tail", "canard")]).calibrate()
    out["model"][str(s)] = {str(M): float(A.cd_wave(M)) for M in MS}
json.dump(out, open("data/cfd_thickness.json", "w"), indent=1); print(json.dumps(out, indent=1))
