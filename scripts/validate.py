#!/usr/bin/env python3
"""Verification and validation studies against analytic results and tabulated gas-dynamics values.
Writes data/validation.json and figures/research/val_*.pdf|png."""
import json, os, sys, time, warnings
import numpy as np
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from tef import wavedrag, vlm, engine
from tef.geometry import Surface

plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .25, "figure.dpi": 150, "savefig.bbox": "tight"})
OUT = os.path.join(ROOT, "figures", "research")
os.makedirs(OUT, exist_ok=True)
V = {}


def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".pdf")); fig.savefig(os.path.join(OUT, name + ".png"), dpi=200); plt.close(fig)


# ------------------------------------------------------------------ V1 Sears-Haack
def sh_points(L, rmax, dx, ell=1.0, dy=None, dz=None):
    """Voxel centres of a Sears-Haack body (optionally elliptical with axis ratio ell = a/b at equal area)."""
    dy = dy or dx; dz = dz or dx
    xs = np.arange(dx / 2, L, dx)
    ys = np.arange(-rmax * 1.5 * ell, rmax * 1.5 * ell, dy) + dy / 2
    zs = np.arange(-rmax * 1.5 / ell, rmax * 1.5 / ell, dz) + dz / 2
    pts = []
    for x in xs:
        xi = x / L
        r = rmax * (4 * xi * (1 - xi)) ** 0.75
        a, b = r * np.sqrt(ell), r / np.sqrt(ell)
        Y, Z = np.meshgrid(ys, zs, indexing="ij")
        m = (Y / max(a, 1e-9)) ** 2 + (Z / max(b, 1e-9)) ** 2 <= 1
        pts.append(np.c_[np.full(m.sum(), x), Y[m], Z[m]])
    return np.vstack(pts), dx * dy * dz


L, rmax = 12.0, 0.55
Vol = 3 * np.pi ** 2 * L * rmax ** 2 / 16
Dq_exact = 128 * Vol ** 2 / (np.pi * L ** 4)
def legacy_padded(pts, dv, M, nphi=12, ds=0.05, pad=0.5):
    """The earlier (biased) implementation: zero padding of 0.5 m around the slice-area distribution."""
    beta = np.sqrt(max(M * M - 1.0, 0.0)); out = []
    for phi in np.linspace(0, np.pi, nphi, endpoint=False) + np.pi / (2 * nphi):
        s_ = pts[:, 0] - beta * (pts[:, 1] * np.cos(phi) + pts[:, 2] * np.sin(phi))
        e = np.arange(s_.min() - pad, s_.max() + pad + ds, ds)
        h, _ = np.histogram(s_, bins=e)
        out.append(wavedrag.fourier_drag(0.5 * (e[1:] + e[:-1]), np.convolve(h * dv / ds, np.ones(5) / 5, mode="same")))
    return float(np.mean(out))


Ms_sh = (1.0, 1.4, 2.0)
res, grids = {}, {"0.12 iso": (0.12, 0.12, 0.12), "0.08 iso": (0.08, 0.08, 0.08), "0.05 iso": (0.05, 0.05, 0.05),
                  "production 0.08x0.10x0.03": (0.08, 0.10, 0.03)}
for name, (gx, gy, gz) in grids.items():
    pts, dv = sh_points(L, rmax, gx, 1.0, gy, gz)
    res[name] = dict(vol_err=len(pts) * dv / Vol - 1,
                     err={str(M): wavedrag.mach_cut_drag(pts, dv, M) / Dq_exact - 1 for M in Ms_sh},
                     err_legacy={str(M): legacy_padded(pts, dv, M) / Dq_exact - 1 for M in Ms_sh})
V["sears_haack"] = dict(L=L, rmax=rmax, volume=Vol, Dq_exact=Dq_exact, cases=res)
fig, ax = plt.subplots(figsize=(4.6, 2.9))
xs_ = np.arange(len(res))
for k, M in enumerate(Ms_sh):
    ax.bar(xs_ + 0.12 + 0.25 * k - 0.37, [100 * res[n]["err"][str(M)] for n in res], 0.11, label="corrected, M=%.1f" % M)
    ax.bar(xs_ + 0.12 + 0.25 * k - 0.25, [100 * res[n]["err_legacy"][str(M)] for n in res], 0.11, color="0.7", label="padded (earlier)" if k == 0 else None)
ax.axhline(0, c="k", lw=.6); ax.set_xticks(xs_); ax.set_xticklabels([n.replace("production ", "prod.\n") for n in res], fontsize=7)
ax.set_ylabel("error in D/q [%]"); ax.set_title("Sears-Haack body: numerical vs analytic wave drag"); ax.legend(frameon=False, fontsize=6.5, ncol=2)
save(fig, "val_searshaack")

# ------------------------------------------------------------------ V2 area-rule invariance
Ms = np.array([1.0, 1.1, 1.2, 1.4, 1.6, 2.0, 2.5])
pc, dvc = sh_points(L, rmax, 0.06, 1.0)
pe, dve = sh_points(L, rmax, 0.06, 2.0)
rat = [wavedrag.mach_cut_drag(pe, dve, M) / wavedrag.mach_cut_drag(pc, dvc, M) for M in Ms]
V["area_rule_invariance"] = dict(M=Ms.tolist(), ratio_ellipse_to_circle=[float(r) for r in rat],
                                 volume_ratio=len(pe) * dve / (len(pc) * dvc))
fig, ax = plt.subplots(figsize=(4.2, 2.8))
ax.plot(Ms, rat, "o-"); ax.axhline(1, c="k", lw=.6)
ax.set_xlabel("Mach number"); ax.set_ylabel("D(ellipse, a/b = 2) / D(circle)")
ax.set_title("Equal area distribution, different cross-section")
save(fig, "val_arearule")

# ------------------------------------------------------------------ V3 VLM vs lifting line
def ellip(AR, ns=15):
    b = 12.0; S = b * b / AR; c0 = 4 * S / (np.pi * b); sb = b / 2
    s = np.linspace(0, sb * 0.9995, ns)
    c = c0 * np.sqrt(1 - (s / sb) ** 2)
    c = np.maximum(c, 0.02)
    return Surface("e", (0, 0, 0), (0, 1, 0), [(si, 0.25 * c0 - 0.25 * ci, ci, .06) for si, ci in zip(s, c)]), S, c0, b


out = {}
rows = []
for AR in (4.0, 6.0, 8.0, 12.0):
    w, S, c0, b = ellip(AR)
    P = vlm.build([w], nch=4, nsp=24)
    r1, r2 = vlm.solve(P, 2, S, c0, 0.25 * c0), vlm.solve(P, 4, S, c0, 0.25 * c0)
    cla = (r2["CL"] - r1["CL"]) / np.radians(2)
    ll = 2 * np.pi / (1 + 2 / AR)  # lifting-line theory, elliptic loading, a0 = 2 pi
    e = r2["CL"] ** 2 / (np.pi * AR * r2["CDi"])
    rows.append((AR, cla, ll, e))
V["vlm_elliptic"] = [dict(AR=a, cla_vlm=c, cla_lifting_line=l, err_cla=c / l - 1, e_trefftz=e) for a, c, l, e in rows]
# grid convergence on AR = 6
w, S, c0, b = ellip(6.0, 21)
conv = []
for nch, nsp in ((2, 8), (3, 12), (4, 16), (4, 24), (6, 32)):
    P = vlm.build([w], nch=nch, nsp=nsp)
    r1, r2 = vlm.solve(P, 2, S, c0, 0.25 * c0), vlm.solve(P, 4, S, c0, 0.25 * c0)
    conv.append((nch * nsp * 2, (r2["CL"] - r1["CL"]) / np.radians(2), r2["CL"] ** 2 / (np.pi * 6 * r2["CDi"])))
V["vlm_convergence"] = [dict(panels=int(n), cla=float(c), e=float(e)) for n, c, e in conv]
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.8))
ax[0].plot([r[0] for r in rows], [r[1] for r in rows], "o-", label="VLM"); ax[0].plot([r[0] for r in rows], [r[2] for r in rows], "k--", label="lifting line")
ax[0].set_xlabel("aspect ratio"); ax[0].set_ylabel(r"$C_{L\alpha}$ [1/rad]"); ax[0].legend(frameon=False); ax[0].set_title("Elliptic wing: lift slope")
ax[1].semilogx([c[0] for c in conv], [c[2] for c in conv], "s-"); ax[1].axhline(1, c="k", lw=.6)
ax[1].set_xticks([30, 100, 300]); ax[1].set_xticklabels(["30", "100", "300"]); ax[1].minorticks_off(); ax[1].set_xlabel("number of panels"); ax[1].set_ylabel("Oswald factor from Trefftz plane"); ax[1].set_title("Grid convergence, AR = 6 (exact e = 1)")
save(fig, "val_vlm")

# ------------------------------------------------------------------ V4 shocks vs exact tables
def exact_normal_pt(M):
    g = 1.4
    return ((g + 1) * M * M / ((g - 1) * M * M + 2)) ** (g / (g - 1)) * ((g + 1) / (2 * g * M * M - (g - 1))) ** (1 / (g - 1))


tab = {1.5: 0.9298, 2.0: 0.7209, 3.0: 0.3283}   # NACA Report 1135 / standard normal-shock tables
sh = []
for M, ref in tab.items():
    Mn1 = M
    pr = ((2.4 * Mn1 ** 2) / (0.4 * Mn1 ** 2 + 2)) ** 3.5 * (2.4 / (2.8 * Mn1 ** 2 - 0.4)) ** 2.5
    sh.append(dict(M=M, table=ref, code=float(pr), err=float(pr / ref - 1)))
obl = []
for M, th, beta_ref in ((2.0, 10.0, 39.31), (3.0, 20.0, 37.76), (2.0, 15.0, 45.34)):
    _, pr, b = engine.oblique(M, np.radians(th))
    obl.append(dict(M=M, theta=th, beta_table=beta_ref, beta_code=float(np.degrees(b)), err_deg=float(np.degrees(b) - beta_ref)))
V["shock"] = dict(normal=sh, oblique=obl)

# ------------------------------------------------------------------ V5 cross-geometry check (analysis voxels vs CAD kernel)
try:
    import cadquery as cq
    R = json.load(open(os.path.join(ROOT, "data", "results.json")))
    g = []
    for c in "AMS":
        p = os.path.join(ROOT, "docs", "cad", "TEF-" + c, "TEF-%s_full_body_OML.step" % c)
        s = cq.importers.importStep(p).val()
        vol = s.Volume() * 1e-9; area = s.Area() * 1e-6
        g.append(dict(code=c, vol_cad=vol, vol_voxel=R[c]["volume"], vol_diff=vol / R[c]["volume"] - 1, area_cad=area, swet_analysis=R[c]["swet"],
                      area_ratio=R[c]["swet"] / area, valid=bool(s.isValid())))
    V["cad_vs_analysis"] = g
except Exception as e:
    V["cad_vs_analysis"] = "skipped: %s" % e

# ------------------------------------------------------------------ V6 engine energy-balance sanity
LHV = 43.0e6
eng = engine.Engine(dict(thrust_ab=122e3, bpr=0.57, opr=23.0, fpr=3.6, t4=1800.0, t7=2050.0, mass=1520.0, area_in=0.82))
bad, rows = 0, []
for h in (0, 5000, 11000):
    for M in (0.3, 0.9, 1.5, 2.0):
        for mode in ("mil", "ab"):
            r = eng.thrust(M, h, mode)
            from tef.atmos import isa
            a = isa(h)[3]
            eta = r["F"] * M * a / (r["mdot_fuel"] * LHV)
            tsfc = r["mdot_fuel"] / r["F"] * 3600.0
            rows.append(dict(h=h, M=M, mode=mode, eta_overall=float(eta), tsfc_kg_per_Ns_h=float(tsfc)))
            if not (0.0 <= eta <= 0.5):
                bad += 1
V["engine_energy"] = dict(n=len(rows), violations=bad, eta_range=[min(r["eta_overall"] for r in rows), max(r["eta_overall"] for r in rows)],
                          tsfc_dry=[min(r["tsfc_kg_per_Ns_h"] for r in rows if r["mode"] == "mil"), max(r["tsfc_kg_per_Ns_h"] for r in rows if r["mode"] == "mil")],
                          tsfc_ab=[min(r["tsfc_kg_per_Ns_h"] for r in rows if r["mode"] == "ab"), max(r["tsfc_kg_per_Ns_h"] for r in rows if r["mode"] == "ab")])
json.dump(V, open(os.path.join(ROOT, "data", "validation.json"), "w"), indent=1, default=float)
print(json.dumps(V, indent=1, default=float)[:6000])
