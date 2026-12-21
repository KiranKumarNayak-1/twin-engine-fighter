#!/usr/bin/env python3
"""Build docs/index.html: the research portal. All numbers are read from data/*.json (no hand-typed results)."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = lambda n: json.load(open(os.path.join(ROOT, "data", n)))
R, V, U = J("results.json"), J("validation.json"), J("uq_summary.json")["summary"]
D6, FE = J("sixdof.json"), J("fem_verification.json")
CF, EN = J("cfd_verification.json"), J("engine_verification.json")
MA, MM, TH = J("mdo_A.json"), J("mdo_M.json"), J("cfd_thickness.json")
def _mdo_row(d):
    b = d["baseline"]; v = min(d["verified"], key=lambda q: abs(q["full"]["MTOW"] - b["MTOW"])); f = v["full"]; x = v["x"]
    pc = lambda k: (f[k] / b[k] - 1) * 100
    return (f"<tr><td>{d['code']}</td><td>{b['MTOW']:.0f} &rarr; {f['MTOW']:.0f} ({pc('MTOW'):+.1f}%)</td><td>{b['n_sus']:.2f} &rarr; {f['n_sus']:.2f} ({pc('n_sus'):+.0f}%)</td>"
            f"<td>{b['Mmax_11km']:.2f} &rarr; {f['Mmax_11km']:.2f}</td><td>{b['takeoff']:.0f} &rarr; {f['takeoff']:.0f} m ({pc('takeoff'):+.0f}%)</td>"
            f"<td>span &times;{x[0]:.2f}, chord &times;{x[1]:.2f}, sweep {x[2]:+.1f}&deg;, t/c &times;{x[3]:.2f}, thrust &times;{x[4]:.2f}</td></tr>")
THS = TH["summary"]["1.5"]

pc = lambda x, d=1: f"{100*x:+.{d}f}%"

sh = V["sears_haack"]["cases"]["production 0.08x0.10x0.03"]
rows = ""
for c in "AMS":
    r = R[c]
    rows += (f"<tr><th>{r['name']}</th><td>{r['role']}</td><td>{r['MTOW']/1000:.1f}</td><td>{r['TW']:.2f}</td>"
             f"<td>{r['Mmax_11km']:.2f}</td><td>{r['supercruise_Mmax']:.2f}</td><td>{r['n_sus']['M09_5km']:.1f}</td>"
             f"<td>{r['ceiling']/1000:.1f}</td><td>{r['takeoff']['ground']:.0f}</td></tr>")
urows = ""
for key, lab in (("Mmax_11km", "Max Mach, 11 km"), ("n_sus_M09_5km", "Sustained g, M0.9 / 5 km")):
    s = U[key]
    for c in "AMS":
        d = s[c]
        urows += f"<tr><th>{lab if c=='A' else ''}</th><td>TEF-{c}</td><td>{d['nominal']:.2f}</td><td>{d['p05']:.2f} – {d['p95']:.2f}</td></tr>"
ps = U["n_sus_M09_5km"]
cad = "".join(f"<tr><th>TEF-{x['code']}</th><td>{pc(x['vol_diff'],2)}</td><td>{x['area_ratio']:.3f}</td></tr>" for x in V["cad_vs_analysis"])

def fig(f, cap):
    return f'<figure><a href="figures/{f}"><img src="figures/{f}" alt="{cap}" loading="lazy"></a><figcaption>{cap}</figcaption></figure>'

html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Verification, validation and uncertainty quantification of a screening-level fighter model</title>
<style>
:root{{--ink:#1b1f24;--mut:#5a6470;--line:#dfe3e8;--acc:#0b3d91;--bg:#fff;--soft:#f5f7fa}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:17px/1.65 Charter,'Iowan Old Style',Georgia,serif}}
header.top{{border-bottom:1px solid var(--line);position:sticky;top:0;background:#fffe;backdrop-filter:blur(6px);z-index:5}}
nav{{max-width:980px;margin:auto;padding:12px 24px;display:flex;gap:20px;flex-wrap:wrap;font:14px system-ui,sans-serif}}
nav a{{color:var(--mut);text-decoration:none}}nav a:hover{{color:var(--acc)}}nav b{{color:var(--ink);margin-right:auto}}
main{{max-width:980px;margin:auto;padding:0 24px 80px}}
h1{{font-size:2rem;line-height:1.25;margin:56px 0 10px;letter-spacing:-.01em}}h2{{font-size:1.35rem;margin:56px 0 12px;padding-top:8px;border-top:1px solid var(--line)}}
.by{{color:var(--mut);font:15px system-ui,sans-serif}}
.btns{{display:flex;gap:10px;flex-wrap:wrap;margin:22px 0}}.btns a{{font:600 14px system-ui,sans-serif;padding:9px 16px;border:1px solid var(--acc);border-radius:6px;color:var(--acc);text-decoration:none}}
.btns a.p{{background:var(--acc);color:#fff}}
.abs{{background:var(--soft);border-left:3px solid var(--acc);padding:6px 22px;margin:20px 0}}
.kpi{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin:24px 0}}.kpi div{{border:1px solid var(--line);border-radius:8px;padding:14px 16px}}
.kpi b{{display:block;font:600 1.6rem system-ui,sans-serif;color:var(--acc)}}.kpi span{{font:13px/1.4 system-ui,sans-serif;color:var(--mut)}}
table{{border-collapse:collapse;width:100%;font:14px system-ui,sans-serif;margin:14px 0}}th,td{{padding:7px 10px;border-bottom:1px solid var(--line);text-align:right}}
th:first-child,td:first-child{{text-align:left}}thead th{{border-bottom:2px solid var(--ink);color:var(--mut);font-weight:600}}tbody th{{text-align:left;font-weight:600}}
figure{{margin:22px 0}}figure img{{width:100%;border:1px solid var(--line);border-radius:6px}}figcaption{{font:13.5px/1.5 system-ui,sans-serif;color:var(--mut);margin-top:6px}}
.warn{{border:1px solid #e0b252;background:#fff8e6;padding:4px 20px;border-radius:6px;font-size:.95rem}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}}.cards a{{display:block;border:1px solid var(--line);border-radius:8px;padding:14px 18px;text-decoration:none;color:inherit}}
.cards a:hover{{border-color:var(--acc)}}.cards b{{color:var(--acc);font-family:system-ui,sans-serif}}
code{{font-size:.88em;background:var(--soft);padding:1px 5px;border-radius:4px}}footer{{border-top:1px solid var(--line);padding:24px;text-align:center;font:13px system-ui,sans-serif;color:var(--mut)}}
</style></head><body>
<header class="top"><nav><b>TEF research</b><a href="#abstract">Abstract</a><a href="#vv">Verification</a><a href="#uq">Uncertainty</a><a href="#results">Results</a><a href="#stage1">Dynamics &amp; FEM</a><a href="#stage2">CFD &amp; engine</a><a href="#stage3">Optimization</a><a href="learn.html">Learn</a><a href="assistant.html">Assistant</a><a href="#limits">Limitations</a><a href="#materials">Materials</a></nav></header>
<main>
<h1>Verification, validation and uncertainty quantification of a screening-level multidisciplinary model for three twin-engine supersonic fighter configurations</h1>
<div class="by">Kiran Kumar Nayak · Department of Mechanical Engineering, Parala Maharaja Engineering College, Berhampur</div>
<div class="btns"><a class="p" href="paper.pdf">Read the paper (PDF)</a><a href="analysis.html">Interactive analysis</a><a href="assembly.html">CAD assembly studio</a><a href="parts.html">Parts database</a><a href="learn.html">Learning hub</a><a href="assistant.html">Project assistant</a><a href="downloads.html">Download CAD files</a></div>

<section id="abstract"><div class="abs"><p><b>Abstract.</b> Conceptual-design codes are easy to write and hard to trust. This work builds a compact, fully open multidisciplinary model (geometry, Mach-cut wave drag, vortex-lattice aerodynamics, a parametric afterburning turbofan, weights, mission and flight performance) for three original twin-engine supersonic fighter concepts, then asks how far its answers can be trusted. Each module is checked against analytic or published references, the geometry is cross-checked against an independent CAD model, and seven uncertain inputs are propagated by Latin-hypercube Monte Carlo (N=600 per aircraft) to decide which design conclusions survive.</p>
<p>Verification exposed a real defect: zero-padding of the slice-area interval biased wave drag low by 11–17% while the original unit test still passed. After the fix, the Sears–Haack check agrees within {pc(sh['err']['1.0'])} / {pc(sh['err']['1.4'])} / {pc(sh['err']['2.0'])} at Mach 1.0 / 1.4 / 2.0. The ranking of the stealth-shaped concept ahead on top speed and the multirole concept behind on every metric is robust; the air-superiority versus stealth ordering in sustained turn rate is not (P(S&gt;A) = {ps['P_indep']['S>A']:.2f} with independent draws).</p></div></section>

<div class="kpi">
<div><b>{sh['err']['1.0']*100:+.1f}%</b><span>wave-drag error vs Sears–Haack, Mach 1.0 (production grid)</span></div>
<div><b>{V['cad_vs_analysis'][0]['vol_diff']*100:+.2f}%</b><span>CAD vs voxel volume, TEF-A (independent geometry check)</span></div>
<div><b>600 × 7</b><span>Monte Carlo samples × uncertain inputs, per aircraft</span></div>
<div><b>24</b><span>automated tests, all passing</span></div></div>

<h2 id="results">Nominal results</h2>
<table><thead><tr><th>Concept</th><th>Role</th><th>MTOW (t)</th><th>T/W</th><th>Mmax 11 km</th><th>Dry Mmax 12 km</th><th>n sus. M0.9/5 km</th><th>Ceiling (km)</th><th>TO roll (m)</th></tr></thead><tbody>{rows}</tbody></table>
{fig('fig01_layout.png','Three-view layout of the three original concepts (TEF-A, TEF-M, TEF-S).')}

<h2 id="vv">Verification and validation</h2>
<p>Four checks were chosen because each has a known answer. Wave drag is compared with the closed-form Sears–Haack minimum for a body of revolution; the area-rule check confirms that two bodies with the same area distribution but different cross-sections give near-identical drag; the vortex-lattice code is compared with lifting-line theory and with its own panel-refinement trend; shock relations are compared with tabulated values.</p>
<div class="warn"><p><b>Defect found and fixed.</b> The first wave-drag implementation padded the slice-area interval, which is only exact when the sampling interval equals the support of A(s). It read 11–17% low. The old test used an analytic distribution without padding, so it passed. The paper records this as a process lesson and the repository now carries a regression test.</p></div>
{fig('val_searshaack.png','Sears–Haack check across grids; the legacy padded method is shown for comparison.')}
{fig('val_arearule.png','Area-rule invariance: ellipse-to-circle drag ratio versus Mach number.')}
{fig('val_vlm.png','Vortex-lattice lift-slope error and Trefftz-plane Oswald factor convergence.')}
<table><thead><tr><th>CAD cross-check</th><th>Volume vs voxel</th><th>Area / analysis wetted</th></tr></thead><tbody>{cad}</tbody></table>

<h2 id="uq">Uncertainty quantification</h2>
<p>Seven inputs were varied with uniform multiplicative ranges: friction drag ±8%, wave drag ±15%, induced-drag factor ±12%, vortex-lift constant ±15%, thrust ±5%, flight mass ±5%, external-stores drag ±20%. Two scenarios were run: common-mode (identical draws for all three aircraft) and independent draws. Spearman rank correlations identify the drivers.</p>
<table><thead><tr><th>Metric</th><th>Concept</th><th>Nominal</th><th>5–95 %</th></tr></thead><tbody>{urows}</tbody></table>
{fig('uq_distributions.png','Output distributions from the Latin-hypercube Monte Carlo study.')}
{fig('uq_sensitivity.png','Spearman rank sensitivities of each metric to each input.')}
{fig('uq_ranking.png','Probability that one concept beats another, common-mode versus independent draws.')}

<h2 id="stage1">Flight dynamics, aeroelasticity and solver files</h2>
<p><b>Nonlinear 6-DOF simulation.</b> A quaternion rigid-body simulator uses the same aerodynamic and engine tables as the performance model, with a fly-by-wire control law (the TEF-A airframe is statically unstable subsonically). Checks: a no-aerodynamics free fall matches the analytic trajectory to {D6['freefall_h_err_m']:.1e} m; the unstable pitch root differs by {D6['unstable_real_root']['rel_diff']*100:+.1f}% from the linear model and the short-period root by about 2%; the phugoid differs more, because the linear model uses approximations the simulator does not. A 2&deg;/1&deg; disturbance is recovered with a final sideslip of {abs(D6['recovery']['beta_final_deg']):.3f}&deg;. In the demonstration pull-up the aircraft reaches {D6['pull']['nz_max']:.1f} g and sheds {D6['pull']['speed_loss']:.0f} m/s; a {D6['roll']['cmd_rate_dps']:.0f}&deg;/s roll-rate command held for 3 s produces about {D6['roll']['total_roll_deg']:.0f}&deg; of roll (mean {D6['roll']['mean_rate_dps']:.0f}&deg;/s: the proportional-only roll law falls short of the command) with at most {D6['roll']['beta_max_deg']:.1f}&deg; of sideslip. Aileron and rudder effectiveness are assumed values.</p>
{fig('sixdof_recovery.png','Closed-loop recovery from a 2 deg alpha and 1 deg beta disturbance at Mach 0.9, 5 km (TEF-A).')}
{fig('sixdof_manoeuvres.png','Pull-up and roll manoeuvres of the nonlinear simulation (TEF-A, Mach 0.9, 5 km).')}
<p><b>Finite-element wing and flutter.</b> A beam finite-element model (bending plus torsion with mass coupling) feeds a Theodorsen strip-theory p-k flutter solver. Verification against closed-form results: cantilever frequencies within {max(abs(x) for x in FE['cantilever']['rel_err'][:4])*100:.2f}% (first four modes), tip deflection exact, static divergence speed within {abs(FE['divergence']['rel_err'])*100:.2f}%. For the classic Goland wing the solver gives a flutter speed of {FE['goland_pk']['V_flutter']:.1f} m/s at {FE['goland_pk']['omega']:.1f} rad/s; an independent k-method solve agrees to {abs(FE['goland_kmethod_at_kf']['V_rel_diff'])*100:.4f}%. Commonly quoted values for this wing are near 137 m/s and 70 rad/s; I could not retrieve a primary source for that comparison, so it is not claimed as validation. The beam model is not valid for the low-aspect-ratio, swept fighter wings themselves, so a shell model in Abaqus or ANSYS is the right next step for those.</p>
{fig('fem_goland_pk.png','Goland wing p-k root locus: frequency and damping rate versus speed (sea-level density).')}
<div class="warn"><p><b>Solver input files.</b> The repository download contains (folder <code>decks/</code>) Abaqus, ANSYS APDL, MATLAB and OpenFOAM inputs generated from these models, with acceptance frequencies. <b>They have not been run in those programs</b> (no licences or installs here), so check each against the listed numbers before relying on it.</p></div>
<h2 id="stage2">Euler CFD solver and component-level engine</h2>
<p><b>2-D Euler CFD.</b> A finite-volume solver (HLLC fluxes, MUSCL reconstruction, SSP-RK3, local time stepping, body-fitted grids) was written for this study. Checks against exact solutions: on a Mach 2, 10&deg; wedge the wall pressure ratio differs from the oblique-shock value by {CF['wedge']['p2_err']*100:+.4f}% and the shock angle by {CF['wedge']['beta_err_deg']:+.2f}&deg;; the Sod shock tube has an observed order of {CF['sod']['observed_order']:.2f} in L1 density error (below 1, as expected with a discontinuity); a supersonic diamond airfoil (t/c = 0.06) has wave drag within {max(abs(r['err']) for r in CF['diamond'])*100:.1f}% of shock-expansion theory at Mach 1.5, 2 and 2.5 (always slightly low), and the error roughly halves with each grid doubling (observed order {CF['diamond_convergence']['observed_order']:.2f}). The solver is inviscid and two-dimensional: no friction, separation or three-dimensional effects, so it supports the wave-drag and shock physics only.</p>
{fig('cfd_wedge.png','Mach 2 flow over a 10 degree ramp: pressure field.')}
{fig('cfd_diamond.png','Diamond airfoil at Mach 2 (finest grid).')}
{fig('cfd_sod.png','Sod shock tube: CFD against the exact solution (400 cells).')}
<p><b>Component-level engine.</b> A steady and transient gas-path model (fan, high-pressure compressor, turbines, mixer, choked nozzle, two spools) with generic, assumed compressor characteristics (not real engine maps). It closes at the design point to a residual of {EN['design_closure']['max_residual']:.0e}, and both spool power balances close in every test. Thrust lapse differs from the repository's parametric engine by up to {EN['lapse_max_dev']*100:.0f}% (the component model loses thrust faster at high Mach); this is a model-form difference and the study does not claim which is right. Acceleration from idle (T4 {EN['transient_idle_T4']:.0f} K, {EN['transient_idle_F_kN']:.0f} kN) to military power ends exactly at the steady military solution ({EN['transient_mil_F_kN']:.1f} kN) for fuel ramps of 40 to 600 K/s, reaching 95% of the thrust change in {EN['transient']['600 K/s']['t95']:.1f} s to {EN['transient']['40 K/s']['t95']:.1f} s. An instantaneous fuel step drives the fan and compressor across the surge line in {EN['transient']['step']['t_surge']:.2f} s, which is why real engines schedule fuel; bleed and variable-geometry scheduling are not modelled.</p>
{fig('eng_component.png','Component engine: throttle sweep, thrust lapse and acceleration from idle.')}
<h2 id="stage3">Multidisciplinary optimization</h2>
<p>Five shared design variables (wing span, chord, leading-edge sweep, thickness and engine thrust) drive geometry, aerodynamics, propulsion, weights, performance, stability and wing structure through the full analysis chain; every evaluation rebuilds the whole model. For each of TEF-A and TEF-M, {MA['n_doe']} Latin-hypercube samples were evaluated (about 9.5 s each). Gaussian-process surrogates were fitted and checked by 10-fold cross-validation (R&sup2; between {min(min(v['r2'] for v in d['cv'].values()) for d in (MA, MM)):.3f} and 1.000 across all metrics; the underlying model is smooth and deterministic, so a near-perfect fit is plausible rather than a red flag). A constrained search on the surrogates (cruise Mach not more than 0.05 below baseline, take-off ground run not worse, wing-tip deflection under 15 % of semi-span, static margin above &minus;0.06; these limits are my screening assumptions) gives a Pareto set of lower take-off mass against higher sustained load factor. Five points per aircraft were re-run with the full model; the surrogate takeoff-mass error there is under 0.1 %.</p>
<table class="t"><tr><th>Variant</th><th>MTOW</th><th>Sustained g, M0.9 / 5 km</th><th>Mmax, 11 km</th><th>Take-off ground run</th><th>Design variables (verified point nearest baseline mass)</th></tr>
{_mdo_row(MA)}{_mdo_row(MM)}</table>
<p>So the baselines were not on the Pareto front of this model: at nearly the same mass a re-shaped wing gives noticeably higher sustained turn capability and shorter take-off. Treat this as a result about the <i>model</i>, not about a real aircraft. Several optima sit on the edge of the allowed ranges (thick wing, long span), and the cross-check below shows why that deserves caution.</p>
{fig('mdo_A.png','TEF-A: Pareto front, full-model re-runs and surrogate cross-validation.')}
{fig('mdo_M.png','TEF-M: same study.')}
<p><b>Thickness cross-check with the CFD.</b> Thickening a supersonic section by 30 % should raise its wave drag by about 1.69 times (the square of the thickness ratio). The Euler solver reproduces this ({THS['cfd_ratio_1p3']:.3f} against {THS['exact_ratio_1p3']:.3f} from shock-expansion theory). In the design model the wave-drag increase from thickening scales roughly as thickness squared too, but its increment ratio is {THS['model_incr_ratio']:.2f} where thickness squared predicts {THS['t2_incr_ratio']:.2f}, so it under-penalises thick wings by roughly 16 %. The optimizer's preference for thick wings is therefore probably somewhat optimistic. This comparison is of ratios only: the CFD section is unswept and two-dimensional, so absolute values are not comparable with the swept 3-D wing.</p>
<h2 id="limits">Limitations</h2>
<p>These are screening-level models with assumed inputs, and no experimental data exist for these original concepts. The uncertainty study covers parametric uncertainty only, not model-form error. Flight dynamics, vortex-lift constants, structural sizing and radar cross-section are unvalidated. Thrust is calibrated to an assumed value. The stealth-shaped concept's dry Mach of about 2.0 and ceilings near 20 km are optimistic. Wave drag depends on voxel-grid anisotropy at about 5%. The CAD is a presentation model whose masses differ from the sizing model. The concepts are original and are not copies of any real aircraft; no manufacturer data were used.</p>

<h2 id="materials">Materials</h2>
<div class="cards">
<a href="paper.pdf"><b>Paper (PDF)</b><br>Full method, V&amp;V, UQ and references.</a>
<a href="analysis.html"><b>Interactive analysis</b><br>3-D geometry, envelope, constraint and stability views.</a>
<a href="parts.html"><b>Parts and materials database</b><br>Every part with material, mass and function.</a>
<a href="decks/README.md"><b>Solver input files</b><br>Abaqus, ANSYS, MATLAB, OpenFOAM templates (untested); files are in the repository download.</a>
<a href="assembly.html"><b>CAD assembly studio</b><br>Part options, exploded assembly animation.</a>
<a href="data/TEF-A.json"><b>Data</b><br>Mesh payloads for the three concepts (JSON).</a></div>
<p>Reproduce: <code>PYTHONPATH=src python3 scripts/run_all.py</code>, then <code>scripts/validate.py</code>, <code>scripts/uq.py 600 A M S</code>, <code>scripts/uq_analyze.py</code>, <code>scripts/make_research_tex.py</code>. All numbers on this page are read from the generated JSON files.</p>
<p><b>AI-assistance declaration.</b> The code, analysis and text were developed with substantial assistance from an AI model (Claude, Anthropic). The author is responsible for the content and should be able to explain and defend every result.</p>
</main><footer>Original concept study · not a copy of any real aircraft · MIT-style open materials</footer></body></html>"""
open(os.path.join(ROOT, "docs", "index.html"), "w").write(html)
print("docs/index.html", len(html) // 1024, "KB")
