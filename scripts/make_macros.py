#!/usr/bin/env python3
"""Write paper/results_macros.tex and paper/table_main.tex from data/results.json."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = json.load(open(os.path.join(ROOT, "data", "results.json")))
L = []
def m(name, val): L.append("\\newcommand{\\%s}{%s}" % (name, val))
for c in "AMS":
    r = R[c]
    m(c + "MTOW", f"{r['MTOW']/1e3:.1f}"); m(c + "Empty", f"{r['empty']/1e3:.1f}"); m(c + "Fuel", f"{r['fuel']/1e3:.1f}")
    m(c + "TW", f"{r['TW']:.2f}"); m(c + "WS", f"{r['WS']/9.80665:.0f}"); m(c + "Mmax", f"{r['Mmax_11km']:.2f}"); m(c + "Ceil", f"{r['ceiling']/1e3:.1f}")
    m(c + "Nsus", f"{r['n_sus']['M09_5km']:.1f}"); m(c + "Rate", f"{r['turn_rate_sus_M09_5km']:.1f}"); m(c + "SM", f"{100*r['SM']['0.3']:.1f}")
    m(c + "Cdw", f"{r['cdw'][0]:.4f}"); m(c + "Eeff", f"{r['e_eff']:.2f}"); m(c + "TO", f"{r['takeoff']['ground']:.0f}"); m(c + "LD", f"{r['landing']['ground']:.0f}")
    m(c + "Box", f"{r['wing_box']['mass_box']:.0f}"); m(c + "Defl", f"{100*r['wing_box']['tip_defl_frac']:.0f}")
    m(c + "RCSn", f"{r['rcs_nose_dbsm']:.0f}"); m(c + "RCSb", f"{r['rcs_beam_dbsm']:.0f}")
    m(c + "Area", f"{r['S']:.0f}"); m(c + "Span", f"{r['span']:.1f}"); m(c + "Len", f"{r['length']:.1f}"); m(c + "AR", f"{r['AR']:.2f}")
    m(c + "WeW", f"{r['We_W0']:.2f}"); m(c + "Super", f"{r['supercruise_Mmax']:.2f}"); m(c + "Vol", f"{r['volume']:.0f}"); m(c + "Wet", f"{r['swet']:.0f}")
open(os.path.join(ROOT, "paper", "results_macros.tex"), "w").write("\n".join(L) + "\n")
rows = [("Length [m]", "Len"), ("Span [m]", "Span"), ("Reference area [m$^2$]", "Area"), ("Aspect ratio", "AR"), ("MTOW [t]", "MTOW"), ("Empty mass [t]", "Empty"), ("Mission fuel [t]", "Fuel"),
        ("$W_e/W_0$", "WeW"), ("Wing loading [kg/m$^2$]", "WS"), ("$T/W$ (SLS, AB)", "TW"), ("Max Mach, 11 km", "Mmax"), ("Service ceiling [km]", "Ceil"),
        ("Sustained turn, M0.9/5 km [g]", "Nsus"), ("Take-off ground roll [m]", "TO"), ("Landing ground roll [m]", "LD"), ("Static margin, subsonic [\\% MAC]", "SM")]
t = ["\\begin{tabular}{lrrr}", "\\toprule", " & TEF-A & TEF-M & TEF-S \\\\", "\\midrule"]
for lab, k in rows:
    t.append(lab + " & " + " & ".join("\\" + c + k for c in "AMS") + " \\\\")
t += ["\\bottomrule", "\\end{tabular}"]
open(os.path.join(ROOT, "paper", "table_main.tex"), "w").write("\n".join(t) + "\n")
print("macros written")
