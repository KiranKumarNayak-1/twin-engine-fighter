#!/usr/bin/env python3
"""Builds docs/learn.html: a learning hub (curriculum, interactive labs, fighter design concepts, tools map, self-check quiz)."""
import json, os
ROOT = os.path.join(os.path.dirname(__file__), "..")
CSS = open(os.path.join(ROOT, "docs", "index.html")).read().split("<style>")[1].split("</style>")[0]
CSS += """
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0}.tabs button{font:600 14px system-ui,sans-serif;padding:8px 14px;border:1px solid var(--line);background:#fff;border-radius:20px;cursor:pointer;color:var(--mut)}
.tabs button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.lab{border:1px solid var(--line);border-radius:10px;padding:16px 20px;margin:18px 0;background:#fff}.lab h3{margin:0 0 4px;font:600 1.05rem system-ui,sans-serif;color:var(--acc)}
.lab p.s{margin:0 0 10px;font:14px/1.5 system-ui,sans-serif;color:var(--mut)}
.ctl{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px 18px;font:13px system-ui,sans-serif}.ctl label{display:flex;flex-direction:column;gap:2px}.ctl output{font-weight:600;color:var(--ink)}
.ctl input[type=range]{width:100%}.out{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:12px 0;font:13px system-ui,sans-serif}
.out div{background:var(--soft);border-radius:6px;padding:8px 10px}.out b{display:block;font-size:1.15rem;color:var(--ink)}
canvas{width:100%;height:260px;border:1px solid var(--line);border-radius:6px;background:#fff;display:block}
.tag{display:inline-block;font:600 11px system-ui,sans-serif;padding:1px 7px;border-radius:10px;margin-right:4px;background:#e8eef9;color:var(--acc)}
.tag.m{background:#e6f4ea;color:#1e6b34}.tag.e{background:#fdeee0;color:#9a4a00}
.q{border:1px solid var(--line);border-radius:8px;padding:12px 16px;margin:12px 0;font:15px/1.5 system-ui,sans-serif}.q button{display:block;width:100%;text-align:left;margin:4px 0;padding:7px 10px;border:1px solid var(--line);background:#fff;border-radius:6px;cursor:pointer;font:inherit}
.q button.ok{background:#e6f4ea;border-color:#58a96f}.q button.bad{background:#fdeaea;border-color:#d46a6a}.q .ex{display:none;color:var(--mut);margin-top:6px}
td.l,th.l{text-align:left}.eq{font-family:'Cambria Math',Cambria,serif;background:var(--soft);padding:2px 8px;border-radius:4px;white-space:nowrap}
"""
MODS = [
 ("Atmosphere and flight conditions", "B", "Why Mach, dynamic pressure and equivalent airspeed describe a flight condition better than speed alone.", "q = ½ρV²;  a = √(γRT);  EAS = V√(ρ/ρ₀)", "lab-atm", "src/tef/atmos.py", "any"),
 ("Compressible flow and shock waves", "B", "Normal and oblique shocks, expansion fans, why total pressure is lost across a shock.", "tanθ = 2cotβ (M²sin²β−1)/(M²(γ+cos2β)+2)", "lab-shock", "src/tef/cfd2d.py, scripts/cfd_verify.py", "OpenFOAM, SU2, Ansys Fluent"),
 ("Wings, sweep and lift", "B", "Lift-curve slope, sweep, aspect ratio, vortex lift on slender wings.", "CLα = 2πAR / (2+√(4+AR²(1+tan²Λ−M²)/η²))", "lab-perf", "src/tef/vlm.py, aero.py", "OpenVSP, XFLR5, Ansys"),
 ("Supersonic wave drag and the area rule", "B", "Why a smooth cross-section area distribution reduces wave drag.", "D/q = 128V²/(πl⁴) (Sears–Haack minimum)", "lab-area", "src/tef/wavedrag.py", "OpenVSP, CFD"),
 ("Propulsion cycles and inlets", "M", "Turbojet and turbofan cycles, afterburning, inlet recovery, compressor surge margin.", "F/ṁ = a₀[(1+f)V₉/a₀ − M₀]", "lab-cycle", "src/tef/engine.py, enginecomp.py", "GasTurb, NPSS, MATLAB"),
 ("Manoeuvre performance", "B", "Specific excess power, sustained and instantaneous turn, energy-manoeuvrability.", "Ps = V(T−D)/W;  n = (q/WS)√((T/(qS)−CD0)/K)", "lab-perf", "src/tef/perf.py", "Python, MATLAB"),
 ("Range, weights and sizing", "B", "Breguet range, fuel fractions, the constraint diagram and weight growth.", "R = (V/c)(L/D) ln(W₀/W₁)", "lab-range", "src/tef/sizing.py", "Python, spreadsheets"),
 ("Stability, control and fly-by-wire", "M", "Static margin, relaxed stability, why unstable aircraft need feedback, LQR design.", "ẋ = Ax + Bu;  u = −Kx", "", "src/tef/stability.py", "MATLAB/Simulink, Python control"),
 ("Flight simulation (6-DOF)", "M", "Equations of motion, quaternions, trim, actuator limits and manoeuvre simulation.", "m(v̇ + ω×v) = F;  Iω̇ + ω×Iω = M", "", "src/tef/sixdof.py", "Simulink, JSBSim, Python"),
 ("Structures and materials", "B", "Wing box bending, material selection by specific stiffness and strength, fatigue.", "δ_tip = ∫∫ M/EI,  σ = My/I", "", "src/tef/structure.py, materials.py", "Abaqus, Ansys Mechanical, CalculiX"),
 ("Aeroelasticity: divergence and flutter", "E", "Coupling of bending, torsion and unsteady aerodynamics; p-k flutter method.", "(−ω²M + K − q·A(k))q̂ = 0", "", "src/tef/fem.py, flutter.py", "Nastran, Abaqus, MATLAB"),
 ("CFD and FEA practice: verification and validation", "E", "Grid convergence, exact-solution checks, observed order of accuracy, credibility.", "p = ln(e₁/e₂)/ln(r)", "", "scripts/cfd_verify.py, fem_verify.py", "OpenFOAM, Ansys, Abaqus"),
 ("Optimization and uncertainty", "E", "Design of experiments, surrogates, Pareto fronts, Monte Carlo propagation.", "ŷ(x) = GP(μ, k);  Pareto: no point better in all goals", "", "scripts/mdo_*.py, uq.py", "Dakota, Python (scikit-learn)"),
 ("Low observability (stealth) shaping", "E", "Why edge alignment and shaping reduce radar cross-section; physical optics basics.", "σ ≈ 4πA²/λ² (flat plate, normal incidence)", "", "src/tef/rcs.py", "CST, Ansys HFSS, Python"),
]
LV = {"B": ("B.Tech", ""), "M": ("M.Tech", "m"), "E": ("Practising engineer", "e")}
rows = ""
for i, (t, lv, idea, eq, lab, repo, tool) in enumerate(MODS, 1):
    lk = f'<a href="#{lab}">lab</a>' if lab else "&mdash;"
    rows += f'<tr data-lv="{lv}"><td class="l">{i}. <b>{t}</b><br><span style="color:var(--mut)">{idea}</span></td><td class="l"><span class="tag {LV[lv][1]}">{LV[lv][0]}</span></td><td class="l"><span class="eq">{eq}</span></td><td class="l">{lk}</td><td class="l"><code>{repo}</code></td><td class="l">{tool}</td></tr>'

ROLES = [
 ("Air superiority", "High T/W, low wing loading, high sustained g, long-range sensors", "Manoeuvrability against fuel and weight", "TEF-A"),
 ("Multirole / strike", "Weapon load, range, take-off performance, survivability", "Payload and range against agility", "TEF-M"),
 ("Low-observable (stealth)", "Shaping, internal weapons bay, buried engines, edge alignment", "Radar signature against drag, weight and cost", "TEF-S"),
 ("Interceptor", "Top speed, climb rate, powerful radar", "Speed against endurance and agility", "&mdash;"),
 ("Carrier-capable", "Low approach speed, strong gear, folding wings, corrosion resistance", "Landing and launch robustness against weight", "&mdash;"),
 ("Short take-off / vertical landing", "Lift system, thrust vectoring, hot-gas management", "Basing flexibility against payload and complexity", "&mdash;"),
 ("Advanced trainer / light fighter", "Low cost, good handling, modern avionics", "Cost against combat capability", "&mdash;"),
]
rrows = "".join(f'<tr><td class="l"><b>{a}</b></td><td class="l">{b}</td><td class="l">{c}</td><td class="l">{d}</td></tr>' for a, b, c, d in ROLES)
GENS = [
 ("Early jets", "Straight wing, centrifugal then axial turbojet, guns", "Compressibility drag showed the need for sweep"),
 ("Swept-wing, supersonic", "Sweep, afterburning, area rule, radar-guided missiles", "Wave drag and pitch-up became design drivers"),
 ("Multirole, variable geometry", "Variable sweep, turbofans, head-up display, improved radar", "Range and field performance against weight"),
 ("Fly-by-wire, high agility", "Relaxed stability, digital control, look-down radar, high-g cockpits", "Instability is bought back by feedback and redundancy"),
 ("Low observable, sensor fusion", "Shaping and materials for low RCS, internal bays, integrated avionics, supercruise", "Signature against aerodynamic and structural compromise"),
 ("Emerging concepts", "Adaptive-cycle engines, collaborative uncrewed teaming, open mission systems, advanced thermal management", "Power and cooling for sensors and energy weapons")]
grows = "".join(f'<tr><td class="l"><b>{a}</b></td><td class="l">{b}</td><td class="l">{c}</td></tr>' for a, b, c in GENS)
TOOLS = [
 ("OpenFOAM", "CFD (finite volume), free and open source", "https://www.openfoam.org", "decks/openfoam: rhoCentralFoam Euler case from this study"),
 ("SU2", "CFD and adjoint shape optimization, open source", "https://su2code.github.io", "Not used here; natural next step for adjoint design"),
 ("Ansys Fluent / Mechanical / APDL", "CFD and FEA, commercial (academic licences exist)", "https://www.ansys.com", "decks/ansys: BEAM188 wing model (APDL)"),
 ("Abaqus (Simulia)", "Nonlinear FEA, commercial", "https://www.3ds.com/products-services/simulia/products/abaqus/", "decks/abaqus: B31 beam wing model (.inp)"),
 ("MATLAB and Simulink", "Numerics, control design, simulation, commercial", "https://www.mathworks.com", "decks/matlab: matrices and CSV of the wing model"),
 ("Python (NumPy, SciPy, scikit-learn)", "Everything in this study, free", "https://www.python.org", "src/tef and scripts: all models, solvers, studies"),
 ("CadQuery / FreeCAD", "Parametric CAD in code / GUI, free", "https://cadquery.readthedocs.io", "src/tef/cadlib.py builds the 100+ part models and STEP files"),
 ("OpenVSP", "NASA parametric aircraft geometry and quick aerodynamics, free", "https://openvsp.org", "Good tool to rebuild the three concepts and cross-check"),
 ("XFOIL", "Subsonic airfoil design and analysis (MIT, Drela)", "https://web.mit.edu/drela/Public/web/xfoil/", "Not used here"),
 ("NASA Technical Reports Server", "Free primary literature (reports on wave drag, flutter, supersonic design)", "https://ntrs.nasa.gov", "Where the primary sources for the methods here can be read"),
]
trows = "".join(f'<tr><td class="l"><b>{a}</b></td><td class="l">{b}</td><td class="l"><a href="{c}">{c.split("//")[1].split("/")[0]}</a></td><td class="l">{d}</td></tr>' for a, b, c, d in TOOLS)
QUIZ = [
 ("A fighter flies at Mach 0.9 at 11 km. Compared with sea level at the same Mach, the dynamic pressure is…", ["about the same", "roughly one third as large", "about three times larger", "zero"], 1, "q = ½γpM². At 11 km p is about 0.22 of sea-level pressure, so q is about 0.22 of its sea-level value at equal Mach: roughly one third or less."),
 ("Across a normal shock, which quantity is conserved?", ["Static pressure", "Mach number", "Total enthalpy (total temperature)", "Total pressure"], 2, "Total temperature stays constant for adiabatic flow; total pressure drops, static pressure and temperature rise, Mach falls below 1."),
 ("Why does a two-shock or multi-shock supersonic inlet recover more pressure than one normal shock?", ["Shocks are weaker, so less entropy is generated", "Shocks create thrust", "It reduces weight", "It removes boundary layers"], 0, "Several weak oblique shocks lose less total pressure than a single strong normal shock at the same Mach."),
 ("The Sears–Haack body gives the minimum wave drag for…", ["given length and volume", "given span and lift", "given wetted area", "given thrust"], 0, "It minimises supersonic wave drag for a slender body of fixed length and fixed volume; the minimum is D/q = 128V²/(πl⁴)."),
 ("Sustained load factor at a given Mach and altitude is set by…", ["thrust minus drag balance and the lift limit", "only the maximum lift coefficient", "only the wing area", "only engine mass"], 0, "n_sustained is where thrust equals drag at that n; the aircraft cannot exceed the lift limit n = q·CLmax/(W/S) either."),
 ("A statically unstable fighter is flyable because…", ["a feedback control system stabilises it", "the pilot is trained", "its tail is large", "unstable aircraft cannot fly"], 0, "The pitching moment slope is positive; the resulting unstable pole must be controlled by fast, redundant feedback."),
 ("In a grid-convergence study, an observed order of accuracy of about 1 for a shock-dominated problem means…", ["the scheme is working as expected (limiters reduce the order at discontinuities)", "the code is wrong", "the grid is too fine", "the result is exact"], 0, "Shock-capturing schemes degrade to first order at discontinuities. Observed order near 1 on shocks is normal; order 2 is expected in smooth regions."),
 ("Why is a thicker supersonic wing penalised so strongly in drag?", ["wave drag grows roughly with the square of thickness ratio", "friction grows with thickness cubed", "lift decreases linearly", "it has no effect"], 0, "Linearised theory and shock-expansion theory both give wave drag proportional to (t/c)²; this study's CFD reproduced that ratio exactly."),
 ("Flutter differs from divergence because flutter…", ["is dynamic: coupled oscillation extracting energy from the airflow", "is a static twist instability", "occurs only at supersonic speed", "only affects the tail"], 0, "Divergence is static (no oscillation). Flutter is an oscillatory instability where bending and torsion couple with unsteady aerodynamic loads."),
 ("A surrogate model for optimization is trustworthy when…", ["it is validated on points it was not trained on, including re-runs with the full model", "it fits the training points perfectly", "it is a neural network", "it runs fast"], 0, "A perfect fit to training data says nothing about prediction; cross-validation and full-model re-runs are the test."),
]

JS = r"""
const L=TEFL,$=id=>document.getElementById(id);
function bind(id,fn){const el=$(id);el.querySelectorAll('input[type=range]').forEach(r=>{const o=r.parentElement.querySelector('output');const u=()=>{o.textContent=(+r.value).toLocaleString(undefined,{maximumFractionDigits:3});};r.addEventListener('input',()=>{u();fn()});u()});fn()}
const v=(id,k)=>+$(id).querySelector('[name='+k+']').value, put=(id,k,t)=>{$(id).querySelector('[data-o='+k+']').innerHTML=t};
function plot(cv,series,xl,yl,opt){opt=opt||{};const dpr=devicePixelRatio||1,W=cv.clientWidth,H=cv.clientHeight;cv.width=W*dpr;cv.height=H*dpr;const c=cv.getContext('2d');c.scale(dpr,dpr);c.clearRect(0,0,W,H);
 const m={l:52,r:14,t:12,b:36};let xs=[],ys=[];series.forEach(s=>s.pts.forEach(p=>{if(isFinite(p[1])){xs.push(p[0]);ys.push(p[1])}}));
 if(!xs.length){c.fillStyle='#666';c.font='13px system-ui';c.fillText('no valid points for these inputs',60,40);return}
 let x0=Math.min(...xs),x1=Math.max(...xs),y0=opt.y0!==undefined?opt.y0:Math.min(...ys),y1=Math.max(...ys);if(y1===y0){y1=y0+1}
 const X=x=>m.l+(x-x0)/(x1-x0)*(W-m.l-m.r),Y=y=>H-m.b-(y-y0)/(y1-y0)*(H-m.t-m.b);
 c.strokeStyle='#e5e8ec';c.fillStyle='#5a6470';c.font='11px system-ui';c.lineWidth=1;
 for(let i=0;i<=5;i++){const y=y0+(y1-y0)*i/5;c.beginPath();c.moveTo(m.l,Y(y));c.lineTo(W-m.r,Y(y));c.stroke();c.textAlign='right';c.fillText(y.toPrecision(3),m.l-5,Y(y)+4)}
 for(let i=0;i<=5;i++){const x=x0+(x1-x0)*i/5;c.textAlign='center';c.fillText(x.toPrecision(3),X(x),H-m.b+15)}
 c.fillText(xl,(W+m.l)/2,H-4);c.save();c.translate(12,(H-m.b)/2);c.rotate(-Math.PI/2);c.fillText(yl,0,0);c.restore();
 series.forEach(s=>{c.strokeStyle=s.col;c.lineWidth=2;c.beginPath();let st=false;s.pts.forEach(p=>{if(!isFinite(p[1])){st=false;return}st?c.lineTo(X(p[0]),Y(p[1])):c.moveTo(X(p[0]),Y(p[1]));st=true});c.stroke();
  if(s.dot){c.fillStyle=s.col;c.beginPath();c.arc(X(s.dot[0]),Y(s.dot[1]),4,0,7);c.fill()}});
 let lx=m.l+8;c.textAlign='left';series.forEach(s=>{if(!s.name)return;c.fillStyle=s.col;c.fillRect(lx,m.t+4,12,3);c.fillStyle='#333';c.fillText(s.name,lx+16,m.t+10);lx+=c.measureText(s.name).width+34})}
const rng=(a,b,n)=>Array.from({length:n+1},(_,i)=>a+(b-a)*i/n);
// ---- atmosphere
bind('lab-atm',()=>{const M=v('lab-atm','M'),h=v('lab-atm','h')*1000,f=L.flight(M,h);
 put('lab-atm','T',f.T.toFixed(1)+' K');put('lab-atm','p',(f.p/1000).toFixed(2)+' kPa');put('lab-atm','rho',f.rho.toFixed(4)+' kg/m³');put('lab-atm','a',f.a.toFixed(1)+' m/s');put('lab-atm','V',f.V.toFixed(0)+' m/s ('+(f.V*3.6).toFixed(0)+' km/h)');put('lab-atm','q',(f.q/1000).toFixed(1)+' kPa');put('lab-atm','EAS',f.EAS.toFixed(0)+' m/s');put('lab-atm','T0',f.T0.toFixed(0)+' K');
 plot($('cv-atm'),[{name:'speed of sound (m/s)',col:'#0b3d91',pts:rng(0,20,40).map(k=>[k,L.isa(k*1000).a]),dot:[h/1000,f.a]},{name:'temperature (K)',col:'#d9480f',pts:rng(0,20,40).map(k=>[k,L.isa(k*1000).T])}],'altitude (km)','value')});
// ---- shock
bind('lab-shock',()=>{const M=v('lab-shock','M'),th=v('lab-shock','th'),o=L.oblique(M,th),n=L.normalShock(M),e=L.expansion(M,th);
 if(!o){['beta','M2','p','p0','Tr'].forEach(k=>put('lab-shock',k,'detached'));put('lab-shock','thmax','&mdash;')}else{put('lab-shock','beta',o.beta.toFixed(2)+'°');put('lab-shock','M2',o.M2.toFixed(3));put('lab-shock','p',o.p.toFixed(3));put('lab-shock','p0',o.p0.toFixed(4));put('lab-shock','Tr',o.T.toFixed(3));put('lab-shock','thmax',o.thetaMax.toFixed(1)+'°')}
 put('lab-shock','nM2',n.M2.toFixed(3));put('lab-shock','np0',n.p0.toFixed(4));put('lab-shock','ex','M₂ = '+e.M2.toFixed(3)+', p₂/p₁ = '+e.p.toFixed(3));
 const cv=$('cv-shock'),dpr=devicePixelRatio||1,W=cv.clientWidth,H=cv.clientHeight;cv.width=W*dpr;cv.height=H*dpr;const c=cv.getContext('2d');c.scale(dpr,dpr);c.clearRect(0,0,W,H);
 const x0=60,y0=H-50,len=W-140,t=th*Math.PI/180;c.strokeStyle='#1b1f24';c.lineWidth=2.5;c.beginPath();c.moveTo(20,y0);c.lineTo(x0+len*.25,y0);c.lineTo(x0+len*.25+len*.6,y0-Math.tan(t)*len*.6);c.stroke();
 c.strokeStyle='#999';c.lineWidth=1;for(let i=0;i<5;i++){const y=y0-30-i*38;c.beginPath();c.moveTo(20,y);c.lineTo(x0+len*.2,y);c.stroke()}c.fillStyle='#555';c.font='12px system-ui';c.fillText('M₁ = '+M.toFixed(2),24,y0-8);
 if(o){const b=o.beta*Math.PI/180,sx=x0+len*.25,L2=Math.min(len*.6,(y0-30)/Math.tan(b));c.strokeStyle='#d9480f';c.lineWidth=2;c.beginPath();c.moveTo(sx,y0);c.lineTo(sx+L2,y0-Math.tan(b)*L2);c.stroke();c.fillStyle='#d9480f';c.fillText('oblique shock β = '+o.beta.toFixed(1)+'°',sx+L2*.45,y0-Math.tan(b)*L2*.8-6);c.fillStyle='#555';c.fillText('M₂ = '+o.M2.toFixed(2),sx+L2*.5,y0-8)}else{c.fillStyle='#d9480f';c.fillText('θ exceeds the maximum: shock detaches (bow shock)',x0,40)}});
// ---- performance
const pc=()=>({WS:v('lab-perf','ws')*100,TW:v('lab-perf','tw'),CD0:v('lab-perf','cd0'),K:v('lab-perf','k'),CLmax:v('lab-perf','clm')});
bind('lab-perf',()=>{const base=pc(),h=v('lab-perf','h')*1000,M=v('lab-perf','M'),r=L.perf(Object.assign({M,h},base));
 put('lab-perf','n',r.n.toFixed(2)+' g ('+r.limit+'-limited)');put('lab-perf','ps',r.Ps.toFixed(0)+' m/s');put('lab-perf','w',r.turnRate.toFixed(1)+' °/s');put('lab-perf','rad',isFinite(r.radius)?r.radius.toFixed(0)+' m':'&mdash;');
 const Ms=rng(0.3,2.0,70);plot($('cv-perf'),[{name:'sustained n (g)',col:'#0b3d91',pts:Ms.map(m=>[m,L.perf(Object.assign({M:m,h},base)).n]),dot:[M,r.n]},{name:'turn rate (°/s ÷ 3)',col:'#d9480f',pts:Ms.map(m=>[m,L.perf(Object.assign({M:m,h},base)).turnRate/3])}],'Mach number','g  |  °/s ÷ 3',{y0:0})});
// ---- area rule
bind('lab-area',()=>{const Vol=v('lab-area','vol'),l=v('lab-area','len'),Amax=Vol*16/(3*Math.PI*l),q=0.5*1.4*101325*0.0+1,D=L.sears(Vol,l);
 put('lab-area','amax',Amax.toFixed(2)+' m²');put('lab-area','dq',D.toFixed(3)+' m²');put('lab-area','cd',(D/Amax).toFixed(4));
 const bad=v('lab-area','bump');const pts=rng(0,1,80).map(x=>[x*l,Amax*Math.pow(4*x*(1-x),1.5)]),pts2=pts.map(p=>[p[0],p[1]*(1+bad*Math.exp(-Math.pow((p[0]/l-.62)/.05,2)))]);
 const vol2=pts2.reduce((s,p,i)=>i?s+(p[1]+pts2[i-1][1])/2*(p[0]-pts2[i-1][0]):0,0);put('lab-area','vol2',vol2.toFixed(2)+' m³ (bump adds '+((vol2/Vol-1)*100).toFixed(1)+'%)');
 plot($('cv-area'),[{name:'Sears–Haack',col:'#0b3d91',pts},{name:'with local bulge',col:'#d9480f',pts:pts2}],'x (m)','cross-section area (m²)',{y0:0})});
// ---- cycle
bind('lab-cycle',()=>{const h=v('lab-cycle','h')*1000,pi=v('lab-cycle','pi'),T4=v('lab-cycle','t4'),M=v('lab-cycle','M'),r=L.turbojet(M,h,pi,T4);
 if(r){put('lab-cycle','F',r.Fm.toFixed(0)+' N·s/kg');put('lab-cycle','S',r.tsfc.toFixed(3)+' kg/N/h');put('lab-cycle','f',r.f.toFixed(4));put('lab-cycle','eta',(r.eta_o*100).toFixed(1)+' %')}else{['F','S','f','eta'].forEach(k=>put('lab-cycle',k,'no net thrust'))}
 const Ms=rng(0,2.5,50);plot($('cv-cycle'),[{name:'specific thrust (N·s/kg ÷ 10)',col:'#0b3d91',pts:Ms.map(m=>{const q=L.turbojet(m,h,pi,T4);return [m,q?q.Fm/10:NaN]}),dot:r?[M,r.Fm/10]:null},{name:'TSFC (kg/N/h × 1000)',col:'#d9480f',pts:Ms.map(m=>{const q=L.turbojet(m,h,pi,T4);return [m,q?q.tsfc*1000:NaN]})}],'flight Mach number','value',{y0:0})});
// ---- range
bind('lab-range',()=>{const M=v('lab-range','M'),h=v('lab-range','h')*1000,ld=v('lab-range','ld'),c=v('lab-range','c'),W0=v('lab-range','w0'),ff=v('lab-range','ff'),f=L.flight(M,h);
 const R=L.breguet(f.V,c,ld,W0,W0*(1-ff));put('lab-range','R',(R/1000).toFixed(0)+' km');put('lab-range','nm',(R/1852).toFixed(0)+' nautical miles');put('lab-range','t',(R/f.V/3600).toFixed(2)+' h');
 plot($('cv-range'),[{name:'range (km) vs fuel fraction',col:'#0b3d91',pts:rng(.05,.45,40).map(x=>[x*100,L.breguet(f.V,c,ld,W0,W0*(1-x))/1000]),dot:[ff*100,R/1000]}],'usable fuel, % of take-off mass','range (km)',{y0:0})});
// ---- quiz
document.querySelectorAll('.q').forEach(q=>{const ans=+q.dataset.a;q.querySelectorAll('button').forEach((b,i)=>b.addEventListener('click',()=>{q.querySelectorAll('button').forEach((x,j)=>{x.disabled=true;if(j===ans)x.classList.add('ok')});if(i!==ans)b.classList.add('bad');q.querySelector('.ex').style.display='block';score()}))});
function score(){const n=document.querySelectorAll('.q').length,ok=document.querySelectorAll('.q button.ok:not([disabled])').length;const done=[...document.querySelectorAll('.q')].filter(q=>q.querySelector('.ex').style.display==='block').length,right=[...document.querySelectorAll('.q')].filter(q=>q.querySelector('.ex').style.display==='block'&&!q.querySelector('.bad')).length;$('score').textContent=done+' of '+n+' answered, '+right+' correct'}
// ---- level filter
document.querySelectorAll('.tabs button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.tabs button').forEach(x=>x.classList.remove('on'));b.classList.add('on');const lv=b.dataset.lv;document.querySelectorAll('#curr tbody tr').forEach(r=>{r.style.display=(lv==='all'||r.dataset.lv===lv||(lv==='E'&&true)||(lv==='M'&&r.dataset.lv==='B'&&false))?'':'none';if(lv==='B')r.style.display=r.dataset.lv==='B'?'':'none';if(lv==='M')r.style.display=(r.dataset.lv==='M')?'':'none';if(lv==='E')r.style.display=(r.dataset.lv==='E')?'':'none'})}));
"""
def sl(name, label, lo, hi, val, step):
    return f'<label>{label}<input type="range" name="{name}" min="{lo}" max="{hi}" step="{step}" value="{val}"><output></output></label>'
def out(items):
    return '<div class="out">' + "".join(f'<div>{t}<b data-o="{k}">&mdash;</b></div>' for k, t in items) + '</div>'
def lab(id_, title, sub, ctl, outs, cv, note):
    return f'<div class="lab" id="{id_}"><h3>{title}</h3><p class="s">{sub}</p><div class="ctl">{ctl}</div>{out(outs)}<canvas id="{cv}" aria-label="{title} plot"></canvas><p class="s" style="margin-top:8px">{note}</p></div>'

labs = "".join([
 lab("lab-atm", "Lab 1. Atmosphere and flight condition", "International Standard Atmosphere to 20 km; Mach number, altitude to speed, dynamic pressure and equivalent airspeed.",
     sl("M", "Mach number", 0.2, 2.5, 0.9, 0.05) + sl("h", "Altitude (km)", 0, 20, 5, 0.5),
     [("T", "Static temperature"), ("p", "Static pressure"), ("rho", "Density"), ("a", "Speed of sound"), ("V", "True airspeed"), ("q", "Dynamic pressure"), ("EAS", "Equivalent airspeed"), ("T0", "Total temperature")], "cv-atm",
     "Worked check: at Mach 0.9 and 11 km, a = 295 m/s and V ≈ 266 m/s. Total temperature follows T₀ = T(1 + 0.2M²), so at Mach 2 the air at a stagnation point is 80 % hotter than the static air (in kelvin); this sets the heating limit at high Mach."),
 lab("lab-shock", "Lab 2. Oblique shock, expansion and normal shock", "Wedge flow: set the freestream Mach number and the flow turning angle; compare with a normal shock.",
     sl("M", "Freestream Mach", 1.1, 5, 2.0, 0.05) + sl("th", "Turning angle θ (°)", 1, 40, 10, 0.5),
     [("beta", "Shock angle β"), ("M2", "Mach after shock"), ("p", "p₂/p₁"), ("Tr", "T₂/T₁"), ("p0", "p₀₂/p₀₁"), ("thmax", "Max attached θ"), ("nM2", "Normal shock M₂"), ("np0", "Normal shock p₀₂/p₀₁")], "cv-shock",
     "Expansion round a corner of the same angle: <span data-o=\"ex\"></span>. This solver is the same theory as the exact solutions used to verify the CFD code in this study: Mach 2 and 10° gives β = 39.31° and p₂/p₁ = 1.7066. Try it, then compare with the 'CFD and engine' section of the research portal."),
 lab("lab-perf", "Lab 3. Manoeuvre performance (energy-manoeuvrability)", "Sustained load factor, specific excess power and turn rate from wing loading and thrust-to-weight, using a parabolic drag polar.",
     sl("ws", "Wing loading W/S (daN/m² ≈ 100 N/m²)", 20, 80, 36, 1) + sl("tw", "Sea-level T/W", 0.6, 1.4, 1.0, 0.02) + sl("cd0", "CD0 (zero-lift drag)", 0.012, 0.04, 0.02, 0.001) + sl("k", "Induced drag factor K", 0.05, 0.25, 0.12, 0.005) + sl("clm", "CL max", 1.0, 2.2, 1.6, 0.05) + sl("M", "Mach number", 0.3, 2.0, 0.9, 0.05) + sl("h", "Altitude (km)", 0, 15, 5, 0.5),
     [("n", "Sustained load factor"), ("ps", "Specific excess power at 1 g"), ("w", "Sustained turn rate"), ("rad", "Turn radius")], "cv-perf",
     "Teaching model: thrust falls as density to the 0.7 power, constant CD0 (no transonic drag rise), no Mach dependence in K. Real design needs the tabulated aerodynamics and engine decks used in the repository (<code>src/tef/perf.py</code>)."),
 lab("lab-area", "Lab 4. Area rule: minimum wave drag body", "Sears–Haack body of given length and volume, and the effect of a local cross-section bulge near the wing and tail.",
     sl("vol", "Volume (m³)", 4, 40, 14, 0.5) + sl("len", "Length (m)", 10, 25, 18, 0.5) + sl("bump", "Local bulge (fraction of local area)", 0, 0.6, 0.25, 0.01),
     [("amax", "Max cross-section area"), ("dq", "Minimum wave drag D/q"), ("cd", "Wave drag coefficient (on A_max)"), ("vol2", "Volume with bulge")], "cv-area",
     "D/q = 128V²/(πl⁴), equivalently (9π/2)(A_max/l)². A longer body of the same volume has far less wave drag (it goes with 1/l⁴), which is why fighters are slender and why the design study's fuselage length matters. This is the ideal minimum for a smooth body, not a real aircraft; the repository computes wave drag from the real cross-section distribution by Mach cuts."),
 lab("lab-cycle", "Lab 5. Ideal turbojet cycle", "Specific thrust and fuel consumption of an ideal single-spool turbojet (no component losses).",
     sl("M", "Flight Mach", 0, 2.5, 0.9, 0.05) + sl("h", "Altitude (km)", 0, 15, 5, 0.5) + sl("pi", "Compressor pressure ratio", 3, 40, 12, 0.5) + sl("t4", "Turbine inlet temperature T4 (K)", 1000, 2000, 1600, 10),
     [("F", "Specific thrust F/ṁ"), ("S", "TSFC"), ("f", "Fuel-air ratio"), ("eta", "Overall efficiency")], "cv-cycle",
     "Hand check at sea level, M₀ = 0, π = 10, T4 = 1400 K: τc = 1.931, τλ = 4.861, τt = 0.8085, V₉/a₀ = 2.658, F/ṁ ≈ 904 N·s/kg, TSFC ≈ 0.079 kg/N/h. Real engines have losses (lower thrust, higher TSFC), bypass, and afterburning; see the component-level model in <code>src/tef/enginecomp.py</code>."),
 lab("lab-range", "Lab 6. Breguet range", "Cruise range from speed, lift-to-drag ratio, fuel consumption and fuel fraction.",
     sl("M", "Cruise Mach", 0.5, 2.0, 0.85, 0.05) + sl("h", "Altitude (km)", 0, 15, 11, 0.5) + sl("ld", "L/D", 4, 20, 11, 0.5) + sl("c", "TSFC (kg/N/h)", 0.05, 0.12, 0.08, 0.005) + sl("w0", "Take-off mass (t, display only)", 10, 50, 23, 1) + sl("ff", "Usable fuel fraction", 0.05, 0.45, 0.25, 0.01),
     [("R", "Range"), ("nm", "Range"), ("t", "Cruise time")], "cv-range",
     "R = (V/c)(L/D) ln(W₀/W₁). Range grows with L/D and falls with TSFC; fuel fraction has diminishing returns because of the logarithm. Supersonic fighters have much lower L/D than subsonic ones, so range is the price of speed.")])
quiz = "".join(f'<div class="q" data-a="{a}"><b>{i}. {q}</b>' + "".join(f"<button>{o}</button>" for o in opts) + f'<div class="ex">{ex}</div></div>' for i, (q, opts, a, ex) in enumerate(QUIZ, 1))

HTML = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Fighter Aircraft Engineering: Learning Hub</title><style>{CSS}</style></head><body>
<header class="top"><nav><b>Learning hub</b><a href="#path">Learning path</a><a href="#labs">Interactive labs</a><a href="#concepts">Fighter concepts</a><a href="#tools">Tools</a><a href="#quiz">Self-check</a><a href="downloads.html">CAD downloads</a><a href="assistant.html">Assistant</a><a href="index.html">Research portal</a></nav></header><main>
<h1>Fighter aircraft engineering: a hands-on learning hub</h1>
<div class="by">For B.Tech and M.Tech students and practising engineers · built on the models, solvers and verification studies in this repository</div>
<div class="abs"><p>The hub follows one idea: learn each concept, try it in an interactive calculator, then open the matching code, solver deck or verified result in the research portal. The three twin-engine concepts (TEF-A, TEF-M, TEF-S) are original designs created for this study and serve as worked examples. <b>The calculators are deliberately simplified teaching models</b> and are not suitable for designing a real aircraft.</p></div>
<h2 id="path">Learning path: 14 modules</h2>
<p>Pick your level. B.Tech modules build the core; M.Tech modules add control, propulsion and simulation; the practitioner modules cover verification, aeroelasticity, optimization and signature shaping.</p>
<div class="tabs"><button class="on" data-lv="all">All modules</button><button data-lv="B">B.Tech</button><button data-lv="M">M.Tech</button><button data-lv="E">Practising engineer</button></div>
<table id="curr"><thead><tr><th class="l">Module</th><th class="l">Level</th><th class="l">Key equation</th><th class="l">Try it</th><th class="l">Code in this repository</th><th class="l">Industry tools</th></tr></thead><tbody>{rows}</tbody></table>
<h2 id="labs">Interactive labs</h2>
<p>Everything below runs in your browser; the formulas are the same ones tested against exact solutions and an independent Python implementation (<code>tests/test_learn.py</code>).</p>
{labs}
<h2 id="concepts">Fighter roles and design concepts</h2>
<p>A fighter is a compromise between competing requirements. The table shows the main roles, what each one emphasises, and the trade it forces. The three concepts of this study represent the first three roles.</p>
<table><thead><tr><th class="l">Role</th><th class="l">Design emphasis</th><th class="l">Main trade-off</th><th class="l">Example here</th></tr></thead><tbody>{rrows}</tbody></table>
<p>How the technology evolved, in conceptual terms (no specific aircraft data is given; use primary sources such as NASA reports or manufacturer and agency publications for real aircraft):</p>
<table><thead><tr><th class="l">Era</th><th class="l">Technology milestones</th><th class="l">Design consequence</th></tr></thead><tbody>{grows}</tbody></table>
<div class="cards"><a href="analysis.html"><b>TEF analysis</b><br>Performance, stability and weights for the three concepts.</a><a href="assembly.html"><b>CAD assembly studio</b><br>Every part, staged assembly animation, section cuts.</a><a href="parts.html"><b>Parts database</b><br>Name, function, material and mass of every part.</a><a href="paper.pdf"><b>Research paper</b><br>Methods, verification, uncertainty.</a></div>
<h2 id="tools">Industry tools and how this repository maps to them</h2>
<table><thead><tr><th class="l">Tool</th><th class="l">Used for</th><th class="l">Site</th><th class="l">In this repository</th></tr></thead><tbody>{trows}</tbody></table>
<div class="warn"><p><b>Honest status of the solver decks.</b> The Abaqus, ANSYS, MATLAB and OpenFOAM input files were generated from the repository's own models but have not been run in those programs here. Run the acceptance check in <code>decks/README.md</code> (first bending frequencies within a stated tolerance) before relying on them. Commercial tools need their own licence; free academic or student editions exist for several.</p></div>
<h2 id="quiz">Self-check quiz</h2>
<p id="score" class="by">0 of {len(QUIZ)} answered, 0 correct</p>
{quiz}
<footer>Educational material. Simplified models, original concept designs, no real manufacturer data. Source code, tests and the full research study are in the repository.</footer></main>
<script src="learn_core.js"></script><script>{JS}</script></body></html>"""
open(os.path.join(ROOT, "docs", "learn.html"), "w").write(HTML)
print("docs/learn.html", len(HTML) // 1024, "KB")
