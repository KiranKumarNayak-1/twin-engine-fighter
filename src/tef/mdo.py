"""Multidisciplinary design study: five shared design variables drive geometry, aerodynamics, propulsion, weights,
performance, stability and wing structure through the full analysis chain (every evaluation rebuilds the model).
x = [span scale, chord scale, LE-sweep change (deg), thickness scale, thrust scale]."""
import copy
import numpy as np
from . import config, aero as AE, engine, perf as PF, sizing, stability as ST, structure as STR
from .atmos import G0

NAMES = ["span_scale", "chord_scale", "d_sweep_deg", "tc_scale", "thrust_scale"]
LO = np.array([0.90, 0.88, -6.0, 0.85, 0.85]); HI = np.array([1.12, 1.15, 8.0, 1.30, 1.20])
METRICS = ["MTOW", "empty", "S", "AR", "Mmax_11km", "n_sus", "ps_SL_M09", "takeoff", "tip_defl_frac", "SM09", "SM15", "wing_box"]


def make_variant(code, x):
    sp, ch, dsw, tcs, th = [float(t) for t in x]
    v = copy.deepcopy(config.get(code))
    w = np.array(v["wing"], float)
    s0, x0 = w[0, 0], w[0, 1]
    t = np.tan(np.radians(dsw))
    sec = []
    for s, xle, c, tc in w:
        sn = s0 + (s - s0) * sp                       # root station fixed, span stretched
        xn = x0 + (xle - x0) * sp + (sn - s0) * t     # same sweep, then add the sweep change
        sec.append((sn, xn, c * ch, tc * tcs))
    v["wing"] = sec
    v["engine"]["thrust_ab"] *= th; v["engine"]["mass"] *= th      # assumption: engine mass scales linearly with thrust
    return v


def evaluate(code, x):
    v = make_variant(code, x)
    ac = config.build(v)
    surfs = [p for p in ac.parts if p.group in ("wing", "tail", "canard")]
    A = AE.Aero(v, ac, surfs).calibrate()
    eng = engine.Engine(v["engine"]); P = PF.Perf(v, A, eng)
    siz = sizing.size(v, A, P); stab = ST.Stability(v, A, siz)
    W0 = siz["W0"]; Wc = 0.85 * W0
    st = STR.wing_bending(v, A, W0, 0.25 * siz["fuel"], 1.5 * v["g_limit"], w_wing=siz["comps"]["wing"])
    return dict(MTOW=float(W0), empty=float(siz["empty"]), S=float(A.S), AR=float(A.pf["AR"]),
                Mmax_11km=float(P.max_mach(Wc, 11000.0)), n_sus=float(P.n_sustained(Wc, 0.9, 5000.0)),
                ps_SL_M09=float(P.ps(Wc, 0.9, 0.0)[0]), takeoff=float(P.takeoff(W0)["ground"] if isinstance(P.takeoff(W0), dict) else P.takeoff(W0)),
                tip_defl_frac=float(st["tip_defl_frac"]), SM09=float(stab.static_margin(0.9)), SM15=float(stab.static_margin(1.5)),
                wing_box=float(st["mass_box"]))
