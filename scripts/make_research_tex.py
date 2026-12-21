#!/usr/bin/env python3
"""Write paper/research_numbers.tex (macros + tables) from the result files so the text can never disagree with the data."""
import json, os
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = json.load(open(os.path.join(ROOT, "data", "results.json")))
V = json.load(open(os.path.join(ROOT, "data", "validation.json")))
U = json.load(open(os.path.join(ROOT, "data", "uq_summary.json")))
CS = json.load(open(os.path.join(ROOT, "data", "cad_summary_AMS.json")))
O = []
def m(name, val): O.append("\\newcommand{\\%s}{%s}" % (name, val))
pc = lambda x, d=1: ("%+." + str(d) + "f") % (100 * x)
sh = V["sears_haack"]["cases"]
for key, tag in (("production 0.08x0.10x0.03", "Prod"), ("0.05 iso", "Fine"), ("0.12 iso", "Coarse")):
    for M, t in (("1.0", "One"), ("1.4", "Mid"), ("2.0", "Two")):
        m("SH%s%s" % (tag, t), pc(sh[key]["err"][M]) + "\\%")
        m("SHleg%s%s" % (tag, t), pc(sh[key]["err_legacy"][M]) + "\\%")
ar = V["area_rule_invariance"]
m("ARone", "%.3f" % ar["ratio_ellipse_to_circle"][0]); m("ARtwoh", "%.3f" % ar["ratio_ellipse_to_circle"][-1])
ve = {int(r["AR"]): r for r in V["vlm_elliptic"]}
m("VLMclaFour", pc(ve[4]["err_cla"]) + "\\%"); m("VLMclaTwelve", pc(ve[12]["err_cla"]) + "\\%")
m("VLMeFour", "%.3f" % ve[4]["e_trefftz"]); m("VLMeTwelve", "%.3f" % ve[12]["e_trefftz"])
vc = V["vlm_convergence"]
m("VLMeCoarse", "%.3f" % vc[0]["e"]); m("VLMeFine", "%.3f" % vc[-1]["e"]); m("VLMpanFine", str(vc[-1]["panels"])); m("VLMpanCoarse", str(vc[0]["panels"]))
nn = V["shock"]["normal"]; ob = V["shock"]["oblique"]
m("ShockNormMax", "%.3f" % (100 * max(abs(x["err"]) for x in nn)) + "\\%"); m("ShockObMax", "%.3f" % max(abs(x["err_deg"]) for x in ob))
for g in V["cad_vs_analysis"]:
    m("CADvol" + g["code"], pc(g["vol_diff"], 2) + "\\%"); m("CADarea" + g["code"], "%.3f" % g["area_ratio"])
    m("CADvolabs" + g["code"], "%.1f" % g["vol_cad"])
ee = V["engine_energy"]; m("EtaLo", "%.2f" % ee["eta_range"][0]); m("EtaHi", "%.2f" % ee["eta_range"][1]); m("EngViol", str(ee["violations"]))
for c in "AMS":
    r = R[c]
    m("MTOW" + c, "%.1f" % (r["MTOW"] / 1e3)); m("Mmax" + c, "%.2f" % r["Mmax_11km"]); m("Sc" + c, "%.2f" % r["supercruise_Mmax"])
    m("Nus" + c, "%.1f" % r["n_sus"]["M09_5km"]); m("CADn" + c, str(CS[c]["n_default"])); m("CADN" + c, str(CS[c]["n_total"]))
m("Nsamp", str(U["n"]))
mets = U["metrics"]; sm = U["summary"]
names = dict(Mmax_11km="Max Mach, 11\\,km", n_sus_M09_5km="Sustained $n$, M0.9 / 5\\,km [g]", turn_rate="Sustained turn rate [deg/s]",
             ps_SL_M09="$P_s$, SL M0.9 [m/s]", ceiling="Ceiling ($P_s\\ge5$) [km]", takeoff_ground="Take-off ground roll [m]",
             supercruise_Mmax="Dry max Mach, 12\\,km")
fmt = dict(Mmax_11km="%.2f", n_sus_M09_5km="%.1f", turn_rate="%.1f", ps_SL_M09="%.0f", ceiling="%.1f", takeoff_ground="%.0f", supercruise_Mmax="%.2f")
rows = []
for k in mets:
    f = fmt[k]; sc = 1e-3 if k == "ceiling" else 1.0
    cells = []
    for c in "AMS":
        d = sm[k][c]
        cells.append((f + " (" + f + "--" + f + ")") % (d["nominal"] * sc, d["p05"] * sc, d["p95"] * sc))
    rows.append(names[k] + " & " + " & ".join(cells) + " \\\\")
open(os.path.join(ROOT, "paper", "table_uq.tex"), "w").write(("\n".join(rows)).rstrip().rstrip("\\").rstrip() + "\n")
pairs = ["S>A", "A>M", "S>M"]
rows = []
for k in mets:
    c = sm[k]["P_common"]; i = sm[k]["P_indep"]
    rows.append(names[k] + " & " + " & ".join("%.2f / %.2f" % (c[p], i[p]) for p in pairs) + " \\\\")
open(os.path.join(ROOT, "paper", "table_rank.tex"), "w").write(("\n".join(rows)).rstrip().rstrip("\\").rstrip() + "\n")
# nominal table
def row(lbl, fn): return lbl + " & " + " & ".join(fn(R[c]) for c in "AMS") + " \\\\"
T = [row("Length [m]", lambda r: "%.1f" % r["length"]), row("Span [m]", lambda r: "%.1f" % r["span"]), row("Wing area [m$^2$]", lambda r: "%.1f" % r["S"]),
     row("Aspect ratio", lambda r: "%.2f" % r["AR"]), row("Leading-edge sweep [deg]", lambda r: "%.0f" % r["sweep_le"]),
     row("Take-off mass [t]", lambda r: "%.1f" % (r["MTOW"] / 1e3)), row("Empty mass [t]", lambda r: "%.1f" % (r["empty"] / 1e3)),
     row("Internal fuel [t]", lambda r: "%.1f" % (r["fuel"] / 1e3)), row("Wing loading [kg/m$^2$]", lambda r: "%.0f" % (r["WS"] / 9.80665)),
     row("Thrust/weight (SLS, AB)", lambda r: "%.2f" % r["TW"]), row("Max Mach at 11\\,km", lambda r: "%.2f" % r["Mmax_11km"]),
     row("Ceiling ($P_s\\ge5$ m/s) [km]", lambda r: "%.1f" % (r["ceiling"] / 1e3)), row("Sustained $n$, M0.9 / 5\\,km [g]", lambda r: "%.1f" % r["n_sus"]["M09_5km"]),
     row("Take-off ground roll [m]", lambda r: "%.0f" % r["takeoff"]["ground"]), row("Static margin, M0.3 [\\%MAC]", lambda r: "%+.1f" % (100 * r["SM"]["0.3"])),
     row("Static margin, M1.5 [\\%MAC]", lambda r: "%+.1f" % (100 * r["SM"]["1.5"])), row("Wave drag $C_{D,w}$ at M1 (ref. $S$)", lambda r: "%.4f" % r["cdw"][0])]
open(os.path.join(ROOT, "paper", "table_nominal.tex"), "w").write(("\n".join(T)).rstrip().rstrip("\\").rstrip() + "\n")
open(os.path.join(ROOT, "paper", "research_numbers.tex"), "w").write("\n".join(O) + "\n")
print("ok", len(O), "macros")
