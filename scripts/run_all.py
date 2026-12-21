#!/usr/bin/env python3
"""Run the full analysis for the three variants; write data/results.json and all figures."""
import json, os, sys, time
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from tef import config, aero as AE, engine, perf as PF, sizing, stability as ST, structure as STR, rcs as RCS, wavedrag, plots
from tef.atmos import isa, G0


def build_variant(code):
    v = config.get(code); ac = config.build(v)
    surfs = [p for p in ac.parts if p.group in ("wing", "tail", "canard")]
    A = AE.Aero(v, ac, surfs).calibrate()
    eng = engine.Engine(v["engine"]); P = PF.Perf(v, A, eng)
    siz = sizing.size(v, A, P)
    stab = ST.Stability(v, A, siz)
    return dict(v=v, ac=ac, A=A, eng=eng, P=P, siz=siz, stab=stab)


def analyse(code, X):
    v, ac, A, eng, P, siz, stab = (X[k] for k in ("v", "ac", "A", "eng", "P", "siz", "stab"))
    W0 = siz["W0"]; Wc = 0.85 * W0
    r = dict(code=code, name=v["name"], role=v["role"], length=v["length"], span=A.pf["b"], S=A.S, AR=A.pf["AR"],
             sweep_le=A.pf["sweep_le"], tc=A.pf["tc"], swet=A.swet, volume=A.volume,
             MTOW=W0, empty=siz["empty"], fuel=siz["fuel"], payload=v["payload"], crew=siz["crew"],
             We_W0=siz["empty"] / W0, Wfuel_W0=siz["fuel"] / W0, WS=W0 * G0 / A.S,
             TW=v["n_eng"] * eng.thrust(0, 0, "ab")["F"] / (W0 * G0), TW_mil=v["n_eng"] * eng.thrust(0, 0, "mil")["F"] / (W0 * G0),
             comps=siz["comps"], mission=[(a, float(b)) for a, b in siz["segs"]], cdw=[float(x) for x in A.wd], cla0=float(A.cla0),
             K_sub=float(A.K_sub), e_eff=float(1 / (np.pi * A.pf["AR"] * A.K_sub)))
    # performance
    r["Mmax_11km"] = P.max_mach(Wc, 11000.0); r["Mmax_SL"] = P.max_mach(Wc, 0.0); r["ceiling"] = P.ceiling(Wc, ps_min=5.0)
    r["n_sus"] = dict(M09_5km=P.n_sustained(Wc, 0.9, 5000.0), M09_SL=P.n_sustained(Wc, 0.9, 0.0), M12_5km=P.n_sustained(Wc, 1.2, 5000.0))
    r["turn_rate_sus_M09_5km"] = P.turn_rate(r["n_sus"]["M09_5km"], 0.9, 5000.0)
    r["corner_M"] = P.corner_speed(Wc, 5000.0)
    r["takeoff"] = P.takeoff(W0); r["landing"] = P.landing(0.7 * W0)
    r["ps_SL_M09"] = P.ps(Wc, 0.9, 0.0)[0]
    r["clmax"] = {str(M): A.cl_max(M) for M in (0.3, 0.6, 0.9)}
    r["supercruise_Mmax"] = P.max_mach(Wc, 12000.0, "mil")
    # stability
    r["SM"] = {str(M): stab.static_margin(M) for M in (0.3, 0.9, 1.5, 2.0)}
    L = stab.derivs(0.9, 5000.0)
    r["stab"] = {k: float(L[k]) for k in ("CLa", "Cma", "Cmq", "Cmde", "Cnb", "Clb", "Clp", "Cnr", "Cnb_dyn", "Iyy", "Ixx", "Izz", "xcg")}
    As, Bs = stab.long_ss(L); Al = stab.lat_ss(L)
    r["modes_long"] = Stability_modes(stab, As); r["modes_lat"] = Stability_modes(stab, Al)
    fb = stab.fbw(L)
    r["fbw"] = dict(open=[complex(x) for x in fb["open"]], closed=[complex(x) for x in fb["closed"]], gain=[float(x) for x in fb["K"][0]])
    r["fbw"] = {k: ([[float(z.real), float(z.imag)] for z in vv] if k != "gain" else vv) for k, vv in r["fbw"].items()}
    # structure
    st = STR.wing_bending(v, A, W0, 0.25 * siz["fuel"], 1.5 * v["g_limit"], w_wing=siz["comps"]["wing"])
    r["wing_box"] = {k: (float(st[k]) if not hasattr(st[k], "__len__") and not isinstance(st[k], str) else st[k]) for k in ("mass_box", "root_moment", "tip_defl", "tip_defl_frac")}
    X["wing"] = st
    return r


def Stability_modes(stab, A):
    out = []
    for m in stab.modes(A):
        out.append({k: (float(x) if not isinstance(x, str) else x) for k, x in m.items()})
    return out


def main():
    t0 = time.time()
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True); os.makedirs(os.path.join(ROOT, "figures"), exist_ok=True)
    X, R = {}, {}
    for c in "AMS":
        X[c] = build_variant(c); R[c] = analyse(c, X[c]); print(c, "done", round(time.time() - t0), "s", flush=True)
    # radar cross-section (indicative)
    for c in "AMS":
        az, sg = RCS.rcs_azimuth(X[c]["ac"]); X[c]["rcs"] = (az, sg)
        R[c]["rcs_nose_dbsm"] = RCS.sector_mean_dbsm(az, sg, 0, 30); R[c]["rcs_beam_dbsm"] = RCS.sector_mean_dbsm(az, sg, 60, 120)
    json.dump(R, open(os.path.join(ROOT, "data", "results.json"), "w"), indent=1, default=float)
    plots.make_all(X, R, os.path.join(ROOT, "figures"))
    print("figures done", round(time.time() - t0), "s")
    return X, R


if __name__ == "__main__":
    main()
