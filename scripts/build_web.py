#!/usr/bin/env python3
"""Build docs/analysis.html: interactive 3-D view of the three variants with embedded analysis tables."""
import json, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src")); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_all import build_variant
from tef import sizing
from tef.atmos import isa, G0
from tef.geometry import Aircraft


def r(x, n=3):
    return [round(float(v), n) for v in np.ravel(x)]


def variant_payload(code, R):
    X = build_variant(code)
    v, ac, A, eng, P, stab = X["v"], X["ac"], X["A"], X["eng"], X["P"], X["stab"]
    W = 0.85 * R["MTOW"]
    meshes = []
    for p in ac.parts:
        V, F = p.mesh()
        meshes.append(dict(name=p.name, group=p.group, v=r(V, 3), f=[int(i) for i in F.ravel()]))
    nz = v["nac"][-2]
    nozzle = dict(x=nz[0], y=nz[1], z=nz[2], r=nz[3])
    Ms = np.round(np.arange(0.2, 2.41, 0.1), 2); hs = np.arange(0, 20001, 2000.0)
    tabs = {k: [] for k in ("Fab", "Fmil", "mfab", "D", "ps", "Tt3", "T4", "V9", "pd", "Tt2", "Pt2")}
    for h in hs:
        row = {k: [] for k in tabs}
        for M in Ms:
            a = eng.thrust(M, h, "ab"); m = eng.thrust(M, h, "mil")
            D, CL = P.drag(W, M, h)
            row["Fab"].append(a["F"]); row["Fmil"].append(m["F"]); row["mfab"].append(a["mdot_fuel"]); row["D"].append(D)
            row["ps"].append(M * float(isa(h)[3]) * (2 * a["F"] - D) / (W * G0)); row["Tt3"].append(a["Tt3"]); row["T4"].append(a["T4"])
            row["V9"].append(a["V9"]); row["pd"].append(a["pd"]); row["Tt2"].append(a["Tt2"]); row["Pt2"].append(a["Pt2"])
        for k in tabs:
            tabs[k].append([round(float(x), 2) for x in row[k]])
    ws = np.linspace(2000, 8000, 25)
    cons = sizing.constraint_curves(v, A, P, eng, ws)
    Mt = np.linspace(0.3, 1.6, 27)
    ni, ns, ri, rs = P.turn_map(W, Mt, 5000.0)
    Msm = np.linspace(0.3, 2.2, 39)
    CL = np.linspace(0, 1.5, 31)
    # equivalent body radius from fuselage+nacelle area distribution
    body = Aircraft([p for p in ac.parts if p.name in ("fuselage", "nacelle")])
    pts, dv = body.occupancy(dx=0.2, dy=0.1, dz=0.05)
    xs = np.arange(0, v["length"] + 0.01, 0.5)
    h_, e_ = np.histogram(pts[:, 0], bins=np.append(xs, xs[-1] + 0.5) - 0.25)
    rb = np.sqrt(np.maximum(h_ * dv / 0.5, 0) / np.pi)
    return dict(code=code, meshes=meshes, nozzle=nozzle, L=v["length"], res=R,
                tab=dict(M=r(Ms, 2), h=r(hs, 0), **tabs),
                ch=dict(ws=r(ws, 0), cons={k: r(x, 3) for k, x in cons.items()}, Mt=r(Mt, 3), ni=r(ni, 2), ns=r(ns, 2), ri=r(ri, 2), rs=r(rs, 2),
                        Msm=r(Msm, 3), sm=r([100 * stab.static_margin(M) for M in Msm], 2),
                        CL=r(CL, 3), cd09=r([A.cd(0.9, 8000.0, x) for x in CL], 4), cd16=r([A.cd(1.6, 8000.0, x) for x in CL], 4),
                        Mcd=r(np.linspace(0.3, 2.4, 43), 3), cd0=r([A.cd0(M, 11000.0) for M in np.linspace(0.3, 2.4, 43)], 4)),
                body=dict(x=r(xs, 2), r=r(rb[:len(xs)], 3)), zc=0.1, wing=[list(map(float, w)) for w in v['wing']], eng=v['engine'], canard=bool(v['canard']), tvc=bool(v['tvc']))


def main():
    R = json.load(open(os.path.join(ROOT, "data", "results.json")))
    drop = ("modes_long", "modes_lat", "fbw", "mission", "comps")
    payload = {}
    for c in "AMS":
        rr = {k: x for k, x in R[c].items() if k not in drop}
        rr["comps"] = {k: round(x) for k, x in R[c]["comps"].items()}
        rr["mission"] = [[a, round(b)] for a, b in R[c]["mission"]]
        payload[c] = variant_payload(c, rr)
        print(c, "payload ok", flush=True)
    tpl = open(os.path.join(ROOT, "web", "template.html")).read()
    html = tpl.replace("__DATA__", json.dumps(payload, separators=(",", ":")))
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    open(os.path.join(ROOT, "docs", "analysis.html"), "w").write(html)
    print("docs/analysis.html", round(len(html) / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
