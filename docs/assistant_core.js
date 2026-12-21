/* Project assistant engine (runs in the browser, no server, no AI model): rule-based calculators + parts lookup + keyword search over the
   project's own result files. Pure functions so it can be tested in Node. Depends on learn_core.js (TEFL). */
(function (root) {
  const L = root.TEFL || (typeof require !== 'undefined' ? require('./learn_core.js') : null);
  const STOP = new Set('a an the of is are was were do does did what which who how why when where to in on for and or with by at it its this that be can you me my i about tell please give show are there'.split(' '));
  const stem = w => (w.length > 4 ? w.replace(/(ing|ed|es|s)$/, '') : w);
  const tok = s => (String(s).toLowerCase().match(/[a-z0-9]+/g) || []).filter(w => !STOP.has(w)).map(stem);
  const f = (x, d = 3) => Number(x).toLocaleString('en-US', { maximumFractionDigits: d });
  const num = (q, re) => { const m = q.match(re); return m ? parseFloat(m[1]) : null; };

  // ---------- safe arithmetic (no eval)
  function arith(src) {
    const s = src.replace(/\s+/g, '').replace(/×/g, '*').replace(/÷/g, '/').replace(/\*\*/g, '^'); let i = 0;
    const FN = { sqrt: Math.sqrt, sin: x => Math.sin(x * Math.PI / 180), cos: x => Math.cos(x * Math.PI / 180), tan: x => Math.tan(x * Math.PI / 180), ln: Math.log, log: Math.log10, exp: Math.exp, abs: Math.abs };
    function expr() { let v = term(); while (s[i] === '+' || s[i] === '-') { const o = s[i++]; const r = term(); v = o === '+' ? v + r : v - r } return v }
    function term() { let v = pow(); while (s[i] === '*' || s[i] === '/') { const o = s[i++]; const r = pow(); v = o === '*' ? v * r : v / r } return v }
    function pow() { let b = unary(); if (s[i] === '^') { i++; const e = pow(); return Math.pow(b, e) } return b }
    function unary() { if (s[i] === '-') { i++; return -unary() } if (s[i] === '+') { i++; return unary() } return atom() }
    function atom() {
      if (s[i] === '(') { i++; const v = expr(); if (s[i] !== ')') throw 0; i++; return v }
      let m = /^[a-z]+/.exec(s.slice(i)); if (m) { const n = m[0]; i += n.length; if (n === 'pi') return Math.PI; if (n === 'e') return Math.E; if (!FN[n] || s[i] !== '(') throw 0; i++; const v = expr(); if (s[i] !== ')') throw 0; i++; return FN[n](v) }
      m = /^[0-9]*\.?[0-9]+(e[+-]?[0-9]+)?/.exec(s.slice(i)); if (!m) throw 0; i += m[0].length; return parseFloat(m[0]);
    }
    const v = expr(); if (i !== s.length || !isFinite(v)) throw 0; return v;
  }

  // ---------- parameter extraction
  const mach = q => num(q, /mach\s*(?:number)?\s*(?:of|=|at|is)?\s*([0-9]*\.?[0-9]+)/i) ?? num(q, /\bm\s*=\s*([0-9]*\.?[0-9]+)/i);
  function altitude(q) {
    let m = q.match(/([0-9]*\.?[0-9]+)\s*(km|kilometres?|kilometers?)\b/i); if (m) return parseFloat(m[1]) * 1000;
    m = q.match(/([0-9]*\.?[0-9]+)\s*(ft|feet|foot)\b/i); if (m) return parseFloat(m[1]) * 0.3048;
    m = q.match(/(?:altitude|at|height)\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)\s*m\b/i); if (m) return parseFloat(m[1]);
    if (/sea.?level/i.test(q)) return 0; return null;
  }
  const deg = q => num(q, /([0-9]*\.?[0-9]+)\s*(?:deg|degrees?|°)/i);

  const UNITS = { // to SI base
    m: ['len', 1], km: ['len', 1000], ft: ['len', 0.3048], feet: ['len', 0.3048], nmi: ['len', 1852], mi: ['len', 1609.344], in: ['len', 0.0254], mm: ['len', 0.001], cm: ['len', 0.01],
    'm/s': ['spd', 1], 'km/h': ['spd', 1 / 3.6], kmh: ['spd', 1 / 3.6], kt: ['spd', 0.514444], kts: ['spd', 0.514444], knots: ['spd', 0.514444], mph: ['spd', 0.44704], 'ft/s': ['spd', 0.3048],
    kg: ['mas', 1], lb: ['mas', 0.45359237], lbs: ['mas', 0.45359237], t: ['mas', 1000], tonnes: ['mas', 1000],
    n: ['frc', 1], kn: ['frc', 1000], lbf: ['frc', 4.448222], kpa: ['prs', 1000], pa: ['prs', 1], psi: ['prs', 6894.757], bar: ['prs', 1e5], atm: ['prs', 101325], mpa: ['prs', 1e6],
    kw: ['pwr', 1000], w: ['pwr', 1], hp: ['pwr', 745.7], 'm2': ['are', 1], 'ft2': ['are', 0.09290304], 'sqft': ['are', 0.09290304]
  };
  function convert(q) {
    const m = q.match(/(?:convert\s*)?(-?[0-9]*\.?[0-9]+)\s*([a-z/0-9]+)\s*(?:to|in|into)\s*([a-z/0-9]+)/i); if (!m) return null;
    const a = UNITS[m[2].toLowerCase()], b = UNITS[m[3].toLowerCase()];
    if (!a || !b || a[0] !== b[0]) return null; const v = parseFloat(m[1]) * a[1] / b[1];
    return { text: `${f(m[1], 6)} ${m[2]} = ${f(v, 6)} ${m[3]}` };
  }

  // ---------- calculators
  function calc(q) {
    const ql = q.toLowerCase(), M = mach(q), h = altitude(q), th = deg(q);
    // plain arithmetic
    let m = ql.match(/^(?:calc(?:ulate)?|compute|evaluate|what is|what's|=)?\s*([0-9(\-+.][0-9+\-*/^().\s×÷e]*|[a-z0-9+\-*/^().\s]*(?:sqrt|sin|cos|tan|ln|log|exp|abs|pi)[a-z0-9+\-*/^().\s]*)\??$/);
    if (m && /[0-9]/.test(m[1]) && /[-+*/^×÷(]|sqrt|sin|cos|tan|ln|log|exp|abs/.test(m[1])) { try { const v = arith(m[1]); return { text: `${m[1].trim()} = ${f(v, 8)}` } } catch (e) { } }
    const cv = convert(ql); if (cv && !/mach/.test(ql)) return cv;
    if (/normal shock/.test(ql) && M) {
      if (M <= 1) return { text: 'A normal shock needs Mach number above 1.' };
      const n = L.normalShock(M); return { text: `Normal shock at Mach ${f(M)}:\nMach after shock M2 = ${f(n.M2, 4)}\nPressure ratio p2/p1 = ${f(n.p, 4)}\nDensity ratio = ${f(n.rho, 4)}\nTemperature ratio = ${f(n.T, 4)}\nTotal pressure ratio p02/p01 = ${f(n.p0, 4)}`, steps: 'Rankine-Hugoniot relations, gamma = 1.4.' };
    }
    if (/(prandtl|expansion)/.test(ql) && M && th !== null) { const e = L.expansion(M, th); return { text: `Prandtl-Meyer expansion, Mach ${f(M)} turned ${f(th)} deg:\nM2 = ${f(e.M2, 4)}\np2/p1 = ${f(e.p, 4)}`, steps: 'Isentropic expansion; nu(M) = Prandtl-Meyer function.' } }
    if (/(oblique|wedge|ramp|shock)/.test(ql) && M && th !== null) {
      const o = L.oblique(M, th); if (!o) return { text: `A wedge of ${f(th)} deg at Mach ${f(M)} exceeds the maximum attached turning angle; the shock detaches (bow shock).` };
      return { text: `Oblique shock (weak solution), Mach ${f(M)}, turning angle ${f(th)} deg:\nShock angle beta = ${f(o.beta, 3)} deg\nMach after shock M2 = ${f(o.M2, 4)}\nPressure ratio p2/p1 = ${f(o.p, 4)}\nTemperature ratio = ${f(o.T, 4)}\nTotal pressure ratio p02/p01 = ${f(o.p0, 4)}\nMaximum attached angle at this Mach = ${f(o.thetaMax, 2)} deg`, steps: 'Solves the theta-beta-Mach relation for the weak shock.' };
    }
    if (/(diamond|biconvex)/.test(ql) && M) {
      const tau = num(q, /(?:t\/c|thickness(?: ratio)?|tau)\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)/i) ?? 0.06; const r = L.diamondWaveDrag(M, tau);
      return r ? { text: `Diamond airfoil, Mach ${f(M)}, t/c = ${f(tau)}:\nWave drag coefficient (on chord) Cd = ${f(r.cd, 5)}\nPressure ratios: forward face ${f(r.p2, 4)}, aft face ${f(r.p3, 4)}`, steps: 'Exact shock-expansion theory (the same solution used to verify the CFD code).' } : { text: 'Shock detaches for those inputs.' };
    }
    if (/(turbojet|specific thrust|tsfc|ideal cycle|cycle)/.test(ql) && !/(\bbpr\b|turbofan)/.test(ql)) {
      const mm = M ?? 0, hh = h ?? 0, pi = num(q, /(?:pressure ratio|opr|pi|compressor ratio)\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)/i) ?? 10, T4 = num(q, /(?:t4|turbine inlet temperature|tit)\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)/i) ?? 1400;
      const r = L.turbojet(mm, hh, pi, T4); if (!r) return { text: 'No net thrust for those inputs (turbine inlet temperature too low for that pressure ratio and Mach).' };
      return { text: `Ideal turbojet: Mach ${f(mm)}, altitude ${f(hh / 1000, 2)} km, compressor pressure ratio ${f(pi)}, T4 = ${f(T4, 0)} K:\nSpecific thrust = ${f(r.Fm, 1)} N s/kg\nTSFC = ${f(r.tsfc, 4)} kg/N/h\nFuel-air ratio = ${f(r.f, 5)}\nOverall efficiency = ${f(r.eta_o * 100, 1)} %`, steps: 'Ideal cycle (no component losses), gamma = 1.4, fuel heating value 42.8 MJ/kg. Defaults used when an input is missing: Mach 0, sea level, pressure ratio 10, T4 1400 K.' };
    }
    if (/(sears|haack|area rule)/.test(ql)) {
      const vol = num(q, /volume\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)/i), len = num(q, /length\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)/i);
      if (vol && len) { const D = L.sears(vol, len); return { text: `Sears-Haack minimum wave drag, volume ${f(vol)} m3, length ${f(len)} m:\nD/q = ${f(D, 5)} m2\nMax cross-section area = ${f(vol * 16 / (3 * Math.PI * len), 4)} m2`, steps: 'D/q = 128 V^2 / (pi l^4).' } }
      return { text: 'Give a volume and a length, for example: "Sears-Haack drag for volume 14 m3 and length 18 m".' };
    }
    if (/(breguet|range)/.test(ql) && /(l\/d|lift.to.drag|tsfc)/.test(ql)) {
      const ld = num(q, /l\/d\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)/i), c = num(q, /tsfc\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)/i), ff = num(q, /fuel fraction\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)\s*%?/i);
      if (ld && c && ff && M) { const hh = h ?? 11000, fl = L.flight(M, hh), fr = ff > 1 ? ff / 100 : ff, R = L.breguet(fl.V, c, ld, 1, 1 - fr); return { text: `Breguet range, Mach ${f(M)}, altitude ${f(hh / 1000, 1)} km, L/D ${f(ld)}, TSFC ${f(c)} kg/N/h, fuel fraction ${f(fr * 100, 1)} %:\nRange = ${f(R / 1000, 0)} km (${f(R / 1852, 0)} nautical miles)`, steps: 'R = (V/c)(L/D) ln(W0/W1), cruise at constant speed and L/D.' } }
      return { text: 'For a range estimate I need Mach, L/D, TSFC (kg/N/h) and fuel fraction, for example: "Breguet range at Mach 0.85, 11 km, L/D 11, TSFC 0.08, fuel fraction 25%".' };
    }
    if (/(isa|atmosphere|speed of sound|dynamic pressure|true airspeed|equivalent airspeed|air density|static temperature|static pressure|stagnation|total temperature)/.test(ql) && (h !== null || M !== null)) {
      const hh = h ?? 0, fl = L.flight(M ?? 0, hh);
      let t = `Standard atmosphere at ${f(hh / 1000, 2)} km:\nTemperature = ${f(fl.T, 2)} K\nPressure = ${f(fl.p / 1000, 3)} kPa\nDensity = ${f(fl.rho, 4)} kg/m3\nSpeed of sound = ${f(fl.a, 2)} m/s`;
      if (M !== null) t += `\nAt Mach ${f(M)}: true airspeed = ${f(fl.V, 1)} m/s (${f(fl.V * 3.6, 0)} km/h), dynamic pressure = ${f(fl.q / 1000, 3)} kPa, equivalent airspeed = ${f(fl.EAS, 1)} m/s, total temperature = ${f(fl.T0, 1)} K`;
      return { text: t, steps: 'ISA to 20 km.' };
    }
    if (/(sustained|turn rate|load factor|specific excess)/.test(ql) && /w\/s|wing loading/.test(ql)) {
      const WS = num(q, /(?:w\/s|wing loading)\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)/i), TW = num(q, /t\/w\s*(?:of|=)?\s*([0-9]*\.?[0-9]+)/i) ?? 1.0;
      if (WS) { const r = L.perf({ WS: WS < 200 ? WS * 100 : WS, TW, CD0: num(q, /cd0\s*(?:=|of)?\s*([0-9.]+)/i) ?? 0.02, K: num(q, /\bk\s*=\s*([0-9.]+)/i) ?? 0.12, CLmax: num(q, /cl\s*max\s*(?:=|of)?\s*([0-9.]+)/i) ?? 1.6, M: M ?? 0.9, h: h ?? 5000 });
        return { text: `Teaching-model manoeuvre performance (Mach ${f(M ?? 0.9)}, ${f((h ?? 5000) / 1000, 1)} km, T/W ${f(TW)}):\nSustained load factor = ${f(r.n, 2)} g (${r.limit}-limited)\nSpecific excess power at 1 g = ${f(r.Ps, 0)} m/s\nSustained turn rate = ${f(r.turnRate, 1)} deg/s\nTurn radius = ${isFinite(r.radius) ? f(r.radius, 0) + ' m' : 'n/a'}`, steps: 'Simplified: parabolic drag polar (CD0 0.02, K 0.12, CLmax 1.6 unless given), thrust lapse density^0.7. The project analysis uses tabulated data instead.' } }
    }
    return null;
  }

  // ---------- parts lookup
  const VAR_RE = [[/tef[- ]?a\b|air[- ]?superiority/i, 'A'], [/tef[- ]?m\b|multirole|multi-role|strike/i, 'M'], [/tef[- ]?s\b|stealth|low[- ]observable/i, 'S']];
  const variants = q => { const v = VAR_RE.filter(([re]) => re.test(q)).map(x => x[1]); return v.length ? v : null };
  const FILL = new Set('material mass weight heavy heaviest lightest part parts many total made function purpose describ tef number list system main largest smallest density'.split(' '));
  function partMatch(q, db, code) {
    const qt = new Set(tok(q)); let best = null;
    db.variants[code].parts.forEach(p => {
      const pt = tok(p.name).filter(w => !FILL.has(w)); if (!pt.length) return;
      const hit = pt.filter(w => qt.has(w)).length, sc = hit / pt.length; if (sc < 0.99) return;
      const rank = sc * 10 + (p.default ? 2 : 0) - pt.length * 0.01 + (pt.length > 1 ? 1 : 0);
      if (!best || rank > best.rank) best = { p, rank };
    });
    return best && best.p;
  }
  function parts(q, db) {
    const ql = q.toLowerCase(), vs = variants(q) || ['A', 'M', 'S'], mat = k => (db.materials[k] ? db.materials[k].name : k);
    if (!/(part|material|mass|weight|heav|light|made|function|purpose|describe|what does|what is the)/.test(ql)) return null;
    const lines = [];
    if (/how many (parts|components)/.test(ql)) { vs.forEach(c => { const P = db.variants[c].parts; lines.push(`TEF-${c}: ${P.filter(p => p.default).length} parts in the default configuration (${P.length} including all option variants)`) }); return { text: lines.join('\n') } }
    if (/(heaviest|lightest|largest|smallest)/.test(ql) && /part/.test(ql)) {
      const n = Math.min(10, num(ql, /(?:top|first)?\s*([0-9]+)\s*(?:heaviest|lightest|parts)/) ?? 5), asc = /(lightest|smallest)/.test(ql);
      vs.forEach(c => { const P = db.variants[c].parts.filter(p => p.default).sort((a, b) => asc ? a.mass - b.mass : b.mass - a.mass).slice(0, n); lines.push(`TEF-${c} ${asc ? 'lightest' : 'heaviest'} parts:`); P.forEach((p, i) => lines.push(`  ${i + 1}. ${p.name}: ${f(p.mass, 1)} kg, ${mat(p.material)}, ${p.system}`)) }); return { text: lines.join('\n') };
    }
    if (/(total|sum).*(mass|weight)|(mass|weight).*(total|all parts)/.test(ql) && /(part|cad|assembly)/.test(ql)) { vs.forEach(c => lines.push(`TEF-${c}: default-configuration part masses sum to ${f(db.variants[c].parts.filter(p => p.default).reduce((s, p) => s + p.mass, 0), 0)} kg (presentation CAD model, not the sizing take-off mass)`)); return { text: lines.join('\n') } }
    const m = ql.match(/parts? (?:in|of) (?:the )?([a-z ]+?) system/) || ql.match(/(?:list|show).*?\b(wing|fuselage|cockpit|avionics|empennage|fuel|propulsion|nacelle|landing gear|weapons|stores|systems)\b/);
    if (m && /(list|show|parts)/.test(ql)) { const key = m[1].trim().toLowerCase(); vs.slice(0, 1).forEach(c => { const P = db.variants[c].parts.filter(p => p.default && p.system.toLowerCase() === key); if (P.length) { lines.push(`TEF-${c} ${key} system (${P.length} parts):`); P.forEach(p => lines.push(`  ${p.name}: ${f(p.mass, 1)} kg, ${mat(p.material)}`)) } }); if (lines.length) return { text: lines.join('\n') } }
    let found = false;
    vs.forEach(c => { const p = partMatch(q, db, c); if (!p) return; found = true;
      const base = `TEF-${c} ${p.name}`;
      if (/(material|made of|made from)/.test(ql)) lines.push(`${base}: ${mat(p.material)} (${p.material})`);
      else if (/(mass|weight)/.test(ql)) lines.push(`${base}: ${f(p.mass, 2)} kg`);
      else lines.push(`${base}: ${p.desc}. System: ${p.system}; assembly stage: ${p.stage}; material: ${mat(p.material)}; mass ${f(p.mass, 2)} kg; size ${p.size.map(x => f(x, 2)).join(' x ')} m.`);
    });
    return found ? { text: lines.join('\n') } : null;
  }

  // ---------- project metrics
  const METRICS = [
    ['Mmax', /(max(imum)?|top)\s*(mach|speed)|mach (max|limit)/, 'Maximum Mach at 11 km', v => f(v, 2)], ['MmaxSL', /(sea.?level).*(mach|speed)/, 'Maximum Mach at sea level', v => f(v, 2)], ['supercruise', /supercruise/, 'Maximum supercruise Mach (dry)', v => f(v, 2)],
    ['ceiling', /ceiling|service altitude/, 'Service ceiling (m)', v => f(v, 0)], ['turn', /(sustained )?turn rate|turn performance/, 'Sustained turn rate at Mach 0.9, 5 km (deg/s)', v => f(v, 1)], ['corner', /corner (speed|mach)/, 'Corner Mach', v => f(v, 2)],
    ['ps', /specific excess power|\bps\b/, 'Specific excess power, sea level Mach 0.9 (m/s)', v => f(v, 0)], ['takeoff', /take.?off (ground )?(run|distance)|ground run/, 'Take-off ground run (m)', v => f(v, 0)], ['vlof', /lift.?off speed/, 'Lift-off speed (m/s)', v => f(v, 1)],
    ['MTOW', /(mtow|take.?off (mass|weight)|gross (mass|weight)|max(imum)? (take.?off )?(mass|weight))/, 'Take-off mass (kg)', v => f(v, 0)], ['empty', /empty (mass|weight)/, 'Empty mass (kg)', v => f(v, 0)], ['fuel', /fuel (mass|weight|load|capacity)|internal fuel/, 'Fuel mass (kg)', v => f(v, 0)],
    ['span', /wing ?span|\bspan\b/, 'Wing span (m)', v => f(v, 1)], ['length', /\blength\b/, 'Length (m)', v => f(v, 1)], ['S', /wing area|reference area/, 'Wing area (m2)', v => f(v, 1)], ['AR', /aspect ratio/, 'Aspect ratio', v => f(v, 2)], ['sweep', /sweep/, 'Leading-edge sweep (deg)', v => f(v, 1)],
    ['TW', /thrust.to.weight|t\/w/, 'Thrust-to-weight (afterburner, take-off)', v => f(v, 2)], ['WS', /wing loading|\bw\/s\b/, 'Wing loading (N/m2)', v => f(v, 0)], ['rcsnose', /(rcs|radar cross).*(nose)|nose.*(rcs|radar)/, 'Nose-on RCS (dBsm, 10 GHz physical optics)', v => f(v, 1)], ['rcsbeam', /(rcs|radar cross).*(beam|side)/, 'Beam RCS (dBsm)', v => f(v, 1)],
    ['SM09', /static margin|stability margin/, 'Static margin at Mach 0.9 (fraction of mean chord; negative = unstable)', v => f(v, 3)]
  ];
  function metric(q, kb) {
    const ql = q.toLowerCase(); const mt = METRICS.find(m => m[1].test(ql)); if (!mt) return null;
    const vs = variants(q) || ['A', 'M', 'S']; const lines = [mt[2] + ':'];
    vs.forEach(c => lines.push(`  TEF-${c} (${kb.aircraft[c].role}): ${mt[3](kb.aircraft[c][mt[0]])}`));
    return { text: lines.join('\n'), source: 'analysis.html' };
  }

  // ---------- keyword search (BM25-style)
  function index(kb) {
    const docs = kb.entries.map(e => { const t = tok(e.title + ' ' + e.title + ' ' + e.title + ' ' + e.tags + ' ' + e.tags + ' ' + e.text); return { e, t, len: t.length, tf: t.reduce((m, w) => (m[w] = (m[w] || 0) + 1, m), {}) } });
    const N = docs.length, df = {}; docs.forEach(d => Object.keys(d.tf).forEach(w => df[w] = (df[w] || 0) + 1));
    return { docs, df, N, avg: docs.reduce((s, d) => s + d.len, 0) / N };
  }
  function search(ix, q, k = 3) {
    const qt = [...new Set(tok(q))]; if (!qt.length) return [];
    return ix.docs.map(d => { let s = 0; qt.forEach(w => { const tf = d.tf[w] || 0; if (!tf) return; const idf = Math.log(1 + (ix.N - ix.df[w] + .5) / (ix.df[w] + .5)); s += idf * tf * 2.4 / (tf + 1.4 * (0.25 + 0.75 * d.len / ix.avg)) }); return { e: d.e, s, hits: qt.filter(w => d.tf[w]).length } })
      .filter(r => r.s > 0).sort((a, b) => b.s - a.s).slice(0, k);
  }

  function answer(q, ctx) {
    q = String(q || '').trim(); if (!q) return { type: 'empty', text: 'Ask a question or give a calculation.' };
    try { const c = calc(q); if (c) return Object.assign({ type: 'calc' }, c); } catch (e) { }
    const pm = ctx.parts ? parts(q, ctx.parts) : null; if (pm) return Object.assign({ type: 'parts', source: 'parts.html' }, pm);
    const mm = metric(q, ctx.kb); if (mm) return Object.assign({ type: 'fact' }, mm);
    const r = search(ctx.ix, q, 3), minHits = Math.min(2, new Set(tok(q)).size);
    if (r.length && r[0].hits >= minHits && r[0].s > 1.2) return { type: 'kb', text: r[0].e.text, title: r[0].e.title, source: r[0].e.link, related: r.slice(1).filter(x => x.s > 0.6 * r[0].s).map(x => ({ title: x.e.title, link: x.e.link })) };
    return { type: 'none', text: 'I could not find that in the project files, and I do not guess. I can answer questions about this study (methods, results, limits, parts, how to run it), look up parts (material, mass, function), compare the three aircraft, and calculate atmosphere, shocks, expansion fans, diamond-airfoil wave drag, ideal turbojet cycles, Sears-Haack drag, Breguet range, unit conversions and arithmetic.' };
  }
  root.TEFA = { answer, calc, parts, metric, index, search, arith, tok };
  if (typeof module !== 'undefined') module.exports = root.TEFA;
})(typeof window !== 'undefined' ? window : globalThis);
