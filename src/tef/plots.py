"""Publication-style figures (white background)."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from .atmos import isa, G0
from . import engine as ENG, structure as STR, vlm
from .aero import MS

COL = {"A": "#0a8fc2", "M": "#d98a00", "S": "#11a35f"}
plt.rcParams.update({"figure.facecolor": "white", "axes.facecolor": "white", "axes.grid": True, "grid.color": "#e8edf3", "axes.edgecolor": "#9aa7b8",
                     "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold", "legend.frameon": False, "savefig.dpi": 160, "savefig.bbox": "tight"})
LAB = {"A": "TEF-A air superiority", "M": "TEF-M multirole", "S": "TEF-S stealth-shaped"}


def _save(fig, d, name):
    fig.savefig(f"{d}/{name}.png"); plt.close(fig)


def fig_layout(X, R, d):
    fig, ax = plt.subplots(3, 3, figsize=(13, 9.2), gridspec_kw=dict(width_ratios=[1.35, 1.35, .8]))
    for i, c in enumerate("AMS"):
        ac = X[c]["ac"]
        parts = [p.mesh() for p in ac.parts]
        for j, (ix, iy, flipy) in enumerate([(0, 1, True), (0, 2, False), (1, 2, False)]):
            a = ax[i, j]; polys, dep, shade = [], [], []
            for V, F in parts:
                tri = V[F]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
                third = [2, 1, 0][j] if j < 2 else 0
                depth = tri[:, :, third].mean(1) if j != 0 else tri[:, :, 2].mean(1)
                polys += list(tri[:, :, [ix, iy]]); dep += list(depth)
                light = np.abs(n @ np.array([0.3, 0.4, 0.85])); shade += list(0.55 + 0.4 * light)
            order = np.argsort(dep)
            P = np.array(polys)[order]; Sh = np.array(shade)[order]
            if j == 0:
                P = P * np.array([1, -1])
            pc = PolyCollection(P, facecolors=[(s * .86, s * .90, s * .96) for s in Sh], edgecolors="none", linewidths=0)
            a.add_collection(pc); a.set_aspect("equal"); a.autoscale_view(); a.grid(False)
            if j == 0: a.invert_xaxis() if False else None
            a.set_xticks([]); a.set_yticks([])
            if j == 2: a.invert_xaxis() if False else None
            a.set_title({0: "Plan", 1: "Side", 2: "Front"}[j] + f" - {R[c]['name']}", loc="left")
        ax[i, 0].text(0.01, 0.03, f"L {R[c]['length']:.1f} m · b {R[c]['span']:.1f} m · S {R[c]['S']:.0f} m²", transform=ax[i, 0].transAxes, fontsize=8, color="#586579")
    fig.suptitle("Three-view layouts of the fighter family (original configurations)", fontweight="bold")
    _save(fig, d, "fig01_layout")


def fig_wave(X, R, d):
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    for c in "AMS":
        A = X[c]["A"]
        ax[0].plot(MS, np.array(A.wd), "o-", color=COL[c], label=LAB[c], ms=3)
    ax[0].set_xlabel("Mach"); ax[0].set_ylabel("C_D,wave (area-rule, volume)"); ax[0].set_title("Volume wave drag by Mach-cut method"); ax[0].legend()
    for c in "AMS":
        pts, dv = X[c]["A"].pts, X[c]["A"].dv
        s = pts[:, 0]; h, e = np.histogram(s, bins=np.arange(0, s.max() + .5, .24)); xc = .5 * (e[1:] + e[:-1])
        ax[1].plot(xc, h * dv / 0.24, color=COL[c], label=LAB[c])
    ax[1].set_xlabel("x [m]"); ax[1].set_ylabel("cross-section area [m²]"); ax[1].set_title("Area distribution at M = 1 (x-cuts)")
    from .wavedrag import sears_haack_area
    for c in "A":
        pts, dv = X[c]["A"].pts, X[c]["A"].dv; L = X[c]["v"]["length"]; V = len(pts) * dv
        x, S = sears_haack_area(L, V); ax[1].plot(x, S, "--", color="#667388", label="Sears-Haack, same volume (A)")
    ax[1].legend(fontsize=7)
    Ms = np.linspace(0.3, 2.4, 60)
    for c in "AMS":
        A = X[c]["A"]; ax[2].plot(Ms, [A.cd0(M, 11000.0) for M in Ms], color=COL[c], label=LAB[c])
    ax[2].set_xlabel("Mach"); ax[2].set_ylabel("C_D0 (11 km)"); ax[2].set_title("Zero-lift drag, friction + wave + stores"); ax[2].set_ylim(0, None)
    fig.tight_layout(); _save(fig, d, "fig02_wave_drag")


def fig_polar(X, R, d):
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    Ms = np.linspace(0.4, 2.2, 50)
    for c in "AMS":
        A, P = X[c]["A"], X[c]["P"]; W = 0.85 * R[c]["MTOW"]
        ld = []
        for M in Ms:
            h = 11000.0; D, CL = P.drag(W, M, h); ld.append(W * G0 / D if True else 0)
        ax[0].plot(Ms, ld, color=COL[c], label=LAB[c])
    ax[0].set_xlabel("Mach"); ax[0].set_ylabel("L/D at 1 g (11 km, 0.85 MTOW)"); ax[0].set_title("Lift-to-drag ratio"); ax[0].legend()
    for c in "AMS":
        A = X[c]["A"]
        for M, ls in ((0.9, "-"), (1.6, "--")):
            CL = np.linspace(0, 1.5, 40); ax[1].plot([A.cd(M, 8000.0, x) for x in CL], CL, ls, color=COL[c], label=f"{c} M{M}")
    ax[1].set_xlabel("C_D"); ax[1].set_ylabel("C_L"); ax[1].set_title("Drag polars"); ax[1].legend(ncol=2, fontsize=7)
    A = X["A"]["A"]; tot = A.cd0_friction(0.9, 8000.0); parts = A.swet_parts
    labs = ["Friction+form (M0.9)", "Wave (M1.2)", "Stores/base"]
    vals = [A.cd0_friction(0.9, 8000.0), A.cd0(1.2, 8000.0) - A.cd0_friction(1.2, 8000.0) - X["A"]["v"]["stores_cd"], X["A"]["v"]["stores_cd"] + 0.0008]
    names = ["fuselage", "nacelle", "wing", "htail", "vtail"]
    sw = [parts.get(n, 0) for n in names]
    ax[2].bar(names, sw, color="#9ec9de"); ax[2].set_ylabel("wetted area [m²]"); ax[2].set_title("Wetted area by component (TEF-A)")
    fig.tight_layout(); _save(fig, d, "fig03_drag")


def fig_lift(X, R, d):
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    al = np.linspace(0, 30, 61)
    for c in "AMS":
        A = X[c]["A"]
        for M, ls in ((0.3, "-"), (0.9, "--"), (1.6, ":")):
            ax[0].plot(al, A.cl_alpha_curve(M, al), ls, color=COL[c], label=f"{c}, M{M}" if M == 0.3 or c == "A" else None)
    ax[0].set_xlabel("angle of attack [deg]"); ax[0].set_ylabel("C_L"); ax[0].set_title("Lift curve with vortex lift (Polhamus)"); ax[0].legend(fontsize=7, ncol=2)
    from .structure import spanload
    for c in "AMS":
        y, dL, CL, r = spanload(X[c]["A"], 6.0)
        o = np.argsort(y); ax[1].plot(y[o], (dL[o]), color=COL[c], lw=.6, alpha=.0)
        # strip circulation of wing along span
        P = X[c]["A"].P; sel = P.owner == 0; yy = P.mid[sel, 1]; g = r["gamma"][sel]
        ys = np.unique(np.round(yy, 4)); gs = np.array([g[np.isclose(yy, v)].sum() for v in ys])
        ax[1].plot(ys / (R[c]["span"] / 2), gs / max(abs(gs).max(), 1e-9), color=COL[c], label=LAB[c])
    ax[1].set_xlabel("2y/b"); ax[1].set_ylabel("circulation (normalised)"); ax[1].set_title("VLM spanwise loading at α = 6°"); ax[1].legend(fontsize=7)
    Ms = np.linspace(0.2, 2.4, 60)
    for c in "AMS":
        A = X[c]["A"]; ax[2].plot(Ms, [A.cla(M) for M in Ms], color=COL[c], label=LAB[c])
    ax[2].set_xlabel("Mach"); ax[2].set_ylabel("C_Lα [1/rad]"); ax[2].set_title("Lift-curve slope vs Mach"); ax[2].legend(fontsize=7)
    fig.tight_layout(); _save(fig, d, "fig04_lift")


def fig_engine(X, R, d):
    fig, ax = plt.subplots(1, 4, figsize=(15, 3.6))
    e = X["A"]["eng"]; Ms = np.linspace(0, 2.4, 49)
    for h, ls in ((0.0, "-"), (11000.0, "--")):
        ax[0].plot(Ms, [e.thrust(M, h, "ab")["F"] / 1e3 for M in Ms], ls, color="#0a8fc2", label=f"AB, {h/1e3:.0f} km")
        ax[0].plot(Ms, [e.thrust(M, h, "mil")["F"] / 1e3 for M in Ms], ls, color="#d98a00", label=f"dry, {h/1e3:.0f} km")
    ax[0].set_xlabel("Mach"); ax[0].set_ylabel("net thrust per engine [kN]"); ax[0].set_title("Thrust (TEF-A engine)"); ax[0].legend(fontsize=7)
    for h, ls in ((0.0, "-"), (11000.0, "--")):
        ax[1].plot(Ms, [e.thrust(M, h, "ab")["tsfc"] * 1e6 for M in Ms], ls, color="#0a8fc2"); ax[1].plot(Ms, [e.thrust(M, h, "mil")["tsfc"] * 1e6 for M in Ms], ls, color="#d98a00")
    ax[1].set_xlabel("Mach"); ax[1].set_ylabel("TSFC [mg/(N s)]"); ax[1].set_title("Fuel consumption")
    Mi = np.linspace(1.0, 2.5, 40)
    ax[2].plot(Mi, ENG.ram_recovery(Mi), color="#667388", label="MIL-E-5008B")
    for ramps, ls in (((6, 6, 7), "-"), ((5, 5, 5), "--")):
        ax[2].plot(Mi, [ENG.ramp_inlet(M, ramps) for M in Mi], ls, color="#0a8fc2", label=f"3-ramp {ramps}")
    ax[2].set_xlabel("Mach"); ax[2].set_ylabel("total-pressure recovery"); ax[2].set_title("Inlet shock system"); ax[2].legend(fontsize=7)
    for c in "AMS":
        ee = X[c]["eng"]; ax[3].plot(Ms, [ee.thrust(M, 11000.0, "ab")["F"] / ee.thrust(0, 0, "ab")["F"] for M in Ms], color=COL[c], label=LAB[c])
    ax[3].set_xlabel("Mach"); ax[3].set_ylabel("F(11 km) / F(SLS static)"); ax[3].set_title("AB thrust lapse"); ax[3].legend(fontsize=7)
    fig.tight_layout(); _save(fig, d, "fig05_engine")


def fig_constraints(X, R, d):
    from .sizing import constraint_curves
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.9), sharey=True)
    ws = np.linspace(2000, 8000, 25)
    for a, c in zip(ax, "AMS"):
        cur = constraint_curves(X[c]["v"], X[c]["A"], X[c]["P"], X[c]["eng"], ws)
        lab = dict(sustained="sustained turn", dash="M2.0 dash", climb="Ps = 100 m/s", ceiling="ceiling", supercruise="supercruise M1.6")
        for k, v in cur.items():
            a.plot(ws, v, label=lab[k])
        a.plot(R[c]["WS"], R[c]["TW"], "k*", ms=12, label="design point")
        a.set_xlabel("W/S [N/m²]"); a.set_title(LAB[c]); a.set_ylim(0, 2.0); a.legend(fontsize=7)
    ax[0].set_ylabel("required T/W (SLS)")
    fig.tight_layout(); _save(fig, d, "fig06_constraints")


def fig_envelope(X, R, d):
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.9), sharey=True)
    Ms = np.linspace(0.2, 2.5, 47); hs = np.linspace(0, 20000, 21)
    for a, c in zip(ax, "AMS"):
        P = X[c]["P"]; W = 0.85 * R[c]["MTOW"]
        ps = P.ps_map(W, Ms, hs)
        cs = a.contourf(Ms, hs / 1e3, ps, levels=[-400, -100, -50, 0, 25, 50, 100, 200, 300, 500], cmap="RdYlBu", extend="both")
        a.contour(Ms, hs / 1e3, ps, levels=[0], colors="k", linewidths=1.5)
        a.set_xlabel("Mach"); a.set_title(LAB[c]); a.grid(False)
    ax[0].set_ylabel("altitude [km]")
    cb = fig.colorbar(cs, ax=ax, fraction=0.02); cb.set_label("specific excess power Ps [m/s]  (1 g, AB, 85 % MTOW)")
    _save(fig, d, "fig07_envelope")


def fig_turn(X, R, d):
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    Ms = np.linspace(0.3, 1.6, 27)
    for c in "AMS":
        P = X[c]["P"]; W = 0.85 * R[c]["MTOW"]
        ni, ns, ri, rs = P.turn_map(W, Ms, 5000.0)
        ax[0].plot(Ms, ni, "--", color=COL[c]); ax[0].plot(Ms, ns, color=COL[c], label=LAB[c])
        ax[1].plot(Ms, ri, "--", color=COL[c]); ax[1].plot(Ms, rs, color=COL[c], label=LAB[c])
    ax[0].set_xlabel("Mach"); ax[0].set_ylabel("load factor n [g]"); ax[0].set_title("Turn load factor at 5 km (solid sustained, dashed instantaneous)"); ax[0].legend(fontsize=7)
    ax[1].set_xlabel("Mach"); ax[1].set_ylabel("turn rate [deg/s]"); ax[1].set_title("Turn rate at 5 km")
    for c in "AMS":
        vn = STR.vn_diagram(X[c]["v"], X[c]["A"], 0.85 * R[c]["MTOW"], 0.0)
        ax[2].plot(vn["V"], vn["npos"], color=COL[c], label=LAB[c]); ax[2].plot(vn["V"], vn["nneg"], color=COL[c]); ax[2].plot(vn["V"], vn["gust_up"], ":", color=COL[c]); ax[2].plot(vn["V"], vn["gust_dn"], ":", color=COL[c])
    ax[2].set_xlabel("equivalent airspeed [m/s]"); ax[2].set_ylabel("n [g]"); ax[2].set_title("V-n diagram (sea level; dotted = 15 m/s gust)"); ax[2].set_ylim(-5, 11); ax[2].legend(fontsize=7)
    fig.tight_layout(); _save(fig, d, "fig08_turn_vn")


def fig_weights(X, R, d):
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.2))
    keys = ["wing", "fuselage", "htail", "vtail", "canard", "gear", "nacelles", "engines", "fuel_system", "controls", "electrical", "misc", "avionics", "margin"]
    cm = plt.get_cmap("tab20")
    bottom = np.zeros(3)
    for i, k in enumerate(keys):
        vals = np.array([R[c]["comps"][k] for c in "AMS"]) / 1e3
        ax[0].bar([R[c]["name"] for c in "AMS"], vals, bottom=bottom, color=cm(i), label=k, width=0.6); bottom += vals
    ax[0].set_ylabel("mass [t]"); ax[0].set_title("Empty-weight build-up"); ax[0].legend(fontsize=6, ncol=2, loc="upper left")
    segs = [s for s, _ in R["S"]["mission"]]
    x = np.arange(len(segs)); w = .27
    for i, c in enumerate("AMS"):
        dct = dict(R[c]["mission"]); ax[1].bar(x + (i - 1) * w, [dct.get(s, 0) / 1e3 for s in segs], w, color=COL[c], label=LAB[c])
    ax[1].set_xticks(x); ax[1].set_xticklabels(segs, rotation=25, ha="right", fontsize=7); ax[1].set_ylabel("fuel [t]"); ax[1].set_title("Mission fuel by segment"); ax[1].legend(fontsize=7)
    fig.tight_layout(); _save(fig, d, "fig09_weights_mission")


def fig_stability(X, R, d):
    from .stability import departure
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    Ms = np.linspace(0.3, 2.2, 40)
    for c in "AMS":
        st = X[c]["stab"]; ax[0].plot(Ms, [100 * st.static_margin(M) for M in Ms], color=COL[c], label=LAB[c])
    ax[0].axhline(0, color="k", lw=.8); ax[0].set_xlabel("Mach"); ax[0].set_ylabel("static margin [% MAC]"); ax[0].set_title("Relaxed static stability (subsonic) and aft shift (supersonic)"); ax[0].legend(fontsize=7)
    from . import sizing
    for c in "AMS":
        st = X[c]["stab"]; _, _, env = sizing.cg_envelope(X[c]["v"], X[c]["A"], st.comps, st.siz["fuel"], X[c]["v"]["payload"], st.siz["empty"])
        xs = [100 * (e[3] - X[c]["A"].pf["xmac"]) / X[c]["A"].cbar for e in env]; ms = [e[2] / 1e3 for e in env]
        ax[1].scatter(xs, ms, color=COL[c], s=16, label=LAB[c])
    ax[1].set_xlabel("c.g. [% MAC from MAC leading edge]"); ax[1].set_ylabel("mass [t]"); ax[1].set_title("Centre-of-gravity envelope"); ax[1].legend(fontsize=7)
    for c in "AMS":
        dep = departure(X[c]["stab"], 0.6, 5000.0); ax[2].plot(dep[:, 0], dep[:, 1], color=COL[c], label=LAB[c])
    ax[2].axhline(0, color="k", lw=.8); ax[2].set_xlabel("angle of attack [deg]"); ax[2].set_ylabel("Cnβ,dyn"); ax[2].set_title("Directional departure parameter (M 0.6)"); ax[2].legend(fontsize=7)
    fig.tight_layout(); _save(fig, d, "fig10_stability")


def fig_fbw(X, R, d):
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    for c in "AMS":
        L = X[c]["stab"].derivs(0.9, 5000.0); fb = X[c]["stab"].fbw(L)
        ax[0].scatter(fb["open"].real, fb["open"].imag, marker="x", color=COL[c], s=45, label=f"{c} open loop")
        ax[0].scatter(fb["closed"].real, fb["closed"].imag, marker="o", facecolors="none", edgecolors=COL[c], s=45)
        t = np.linspace(0, 1.5, 600); y = X[c]["stab"].step(fb, t, np.radians(5.0)); ax[1].plot(t, np.degrees(y[:, 0]), color=COL[c], label=LAB[c]); ax[2].plot(t, np.degrees(y[:, 2]), color=COL[c])
    ax[0].axvline(0, color="k", lw=.8); ax[0].set_xlabel("real part [1/s]"); ax[0].set_ylabel("imag part [rad/s]"); ax[0].set_title("Short-period poles: open (x) and LQR closed (o)"); ax[0].set_xlim(-45, 8); ax[0].legend(fontsize=7)
    ax[1].set_xlabel("time [s]"); ax[1].set_ylabel("α response to 5° command [deg]"); ax[1].set_title("Closed-loop α step (5° command)"); ax[1].legend(fontsize=7)
    ax[2].set_xlabel("time [s]"); ax[2].set_ylabel("stabilator deflection [deg]"); ax[2].set_title("Control surface demand")
    fig.tight_layout(); _save(fig, d, "fig11_fbw")


def fig_wing(X, R, d):
    fig, ax = plt.subplots(1, 4, figsize=(15, 3.6))
    for c in "AMS":
        st = X[c]["wing"]
        ax[0].plot(st["y"], st["shear"] / 1e3, color=COL[c], label=LAB[c]); ax[1].plot(st["y"], st["moment"] / 1e6, color=COL[c])
        ax[2].plot(st["y"], st["ts"] * 1e3, color=COL[c]); ax[3].plot(st["y"], st["deflection"], color=COL[c])
    ax[0].set_ylabel("shear [kN]"); ax[1].set_ylabel("bending moment [MN m]"); ax[2].set_ylabel("skin thickness [mm]"); ax[3].set_ylabel("deflection at limit load [m]")
    for a, t in zip(ax, ["Shear at ultimate load", "Bending moment", "Required skin (Al-Li)", "Tip deflection"]):
        a.set_xlabel("span station y [m]"); a.set_title(t)
    ax[0].legend(fontsize=7); fig.tight_layout(); _save(fig, d, "fig12_wing_box")


def fig_rcs(X, R, d):
    fig = plt.figure(figsize=(13, 4.2)); a0 = fig.add_subplot(1, 2, 1, projection="polar"); a1 = fig.add_subplot(1, 2, 2)
    for c in "AMS":
        az, sg = X[c]["rcs"]; db = 10 * np.log10(np.maximum(sg, 1e-6))
        k = np.ones(7) / 7; dbs = 10 * np.log10(np.convolve(np.maximum(sg, 1e-6), k, mode="same"))
        a0.plot(np.radians(az), np.clip(dbs, -10, 50), color=COL[c], label=LAB[c]); a1.plot(az, dbs, color=COL[c], label=LAB[c])
    a0.set_theta_zero_location("N"); a0.set_theta_direction(-1); a0.set_thetamin(0); a0.set_thetamax(180); a0.set_title("Indicative RCS, 10 GHz, azimuth cut (0° = nose)"); a0.legend(fontsize=7, loc="lower left")
    a1.set_xlabel("azimuth from nose [deg]"); a1.set_ylabel("RCS [dBsm, 7° smoothed]"); a1.set_title("Physical-optics facet sum (no cavities, no occlusion)")
    fig.tight_layout(); _save(fig, d, "fig13_rcs")


def make_all(X, R, d):
    for f in (fig_layout, fig_wave, fig_polar, fig_lift, fig_engine, fig_constraints, fig_envelope, fig_turn, fig_weights, fig_stability, fig_fbw, fig_wing, fig_rcs):
        try:
            f(X, R, d); print("  ", f.__name__, "ok", flush=True)
        except Exception as ex:
            import traceback; traceback.print_exc(); print("  ", f.__name__, "FAILED", ex, flush=True)
