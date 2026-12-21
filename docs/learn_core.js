/* Calculation library for the learning hub. Pure functions, SI units, gamma = 1.4 unless stated.
   Tested against independent Python implementations (tests/test_learn.py). Educational, simplified models. */
(function (root) {
  const g = 1.4, R = 287.05, G0 = 9.80665;
  function isa(h) {                       // geometric = geopotential altitude here (error < 0.2 % below 20 km)
    let T, p;
    if (h <= 11000) { T = 288.15 - 0.0065 * h; p = 101325 * Math.pow(T / 288.15, G0 / (0.0065 * R)); }
    else { T = 216.65; p = 22632.06 * Math.exp(-G0 * (Math.min(h, 20000) - 11000) / (R * 216.65)); }
    const rho = p / (R * T), a = Math.sqrt(g * R * T); return { T, p, rho, a };
  }
  const flight = (M, h) => { const s = isa(h), V = M * s.a, q = 0.5 * s.rho * V * V; return Object.assign({ M, V, q, EAS: V * Math.sqrt(s.rho / 1.225), T0: s.T * (1 + 0.2 * M * M), p0: s.p * Math.pow(1 + 0.2 * M * M, 3.5) }, s); };
  const pRatioNormal = M => 1 + 2 * g / (g + 1) * (M * M - 1);
  function normalShock(M1) {
    const M2 = Math.sqrt((1 + 0.2 * M1 * M1) / (1.4 * M1 * M1 - 0.2)), p = pRatioNormal(M1);
    const r = (g + 1) * M1 * M1 / ((g - 1) * M1 * M1 + 2), T = p / r;
    const p0 = Math.pow(r, g / (g - 1)) * Math.pow(1 / p, 1 / (g - 1));        // p02/p01
    return { M2, p, rho: r, T, p0 };
  }
  const thetaOf = (M, b) => Math.atan(2 / Math.tan(b) * (M * M * Math.sin(b) ** 2 - 1) / (M * M * (g + Math.cos(2 * b)) + 2));
  function oblique(M1, thetaDeg) {         // weak solution; null if detached
    const th = thetaDeg * Math.PI / 180; if (M1 <= 1) return null;
    let lo = Math.asin(1 / M1), hi = Math.PI / 2, best = lo, bt = 0;
    for (let i = 0; i <= 4000; i++) { const b = lo + (hi - lo) * i / 4000, t = thetaOf(M1, b); if (t > bt) { bt = t; best = b } }
    if (th > bt) return null;
    let a = lo, c = best; for (let i = 0; i < 80; i++) { const m = 0.5 * (a + c); if (thetaOf(M1, m) < th) a = m; else c = m }
    const b = 0.5 * (a + c), Mn1 = M1 * Math.sin(b), n = normalShock(Mn1);
    return { beta: b * 180 / Math.PI, M2: n.M2 / Math.sin(b - th), p: n.p, rho: n.rho, T: n.T, p0: n.p0, thetaMax: bt * 180 / Math.PI };
  }
  const nu = M => { if (M < 1) return 0; const k = Math.sqrt((g + 1) / (g - 1)), s = Math.sqrt(M * M - 1); return k * Math.atan(Math.sqrt(1 / k / k * (M * M - 1))) - Math.atan(s) };
  function nuInv(v) { let a = 1, c = 60; for (let i = 0; i < 100; i++) { const m = 0.5 * (a + c); if (nu(m) < v) a = m; else c = m } return 0.5 * (a + c) }
  function expansion(M1, thetaDeg) { const M2 = nuInv(nu(M1) + thetaDeg * Math.PI / 180), f = M => Math.pow(1 + 0.2 * M * M, 3.5); return { M2, p: f(M1) / f(M2), nu1: nu(M1) * 180 / Math.PI, nu2: nu(M2) * 180 / Math.PI } }
  function diamondWaveDrag(M, tau) {       // shock-expansion theory, Cd based on chord, both surfaces
    const d = Math.atan(tau) * 180 / Math.PI, s = oblique(M, d); if (!s) return null;
    const e = expansion(s.M2, 2 * d), q = 0.5 * g * M * M; return { cd: (s.p - s.p * e.p) * tau / q, p2: s.p, p3: s.p * e.p };
  }
  // ---- manoeuvre performance (parabolic polar, thrust lapse ~ density^0.7: a teaching simplification)
  function perf(o) {   // o: WS (N/m2), TW (sea-level T/W), CD0, K, CLmax, M, h
    const f = flight(o.M, o.h), sigma = Math.pow(f.rho / 1.225, 0.7), T_W = o.TW * sigma, qWS = f.q / o.WS;
    const nS = qWS * Math.sqrt(Math.max(0, (T_W / qWS - o.CD0) / o.K)), nL = qWS * o.CLmax, n = Math.min(nS, nL);
    const D1 = (f.q * o.CD0 + o.K * o.WS * o.WS / f.q) / o.WS;                         // D/W at n = 1
    const Ps = f.V * (T_W - D1), w = n > 1 ? G0 * Math.sqrt(n * n - 1) / f.V : 0;
    return { n, nSustained: nS, nLift: nL, Ps, turnRate: w * 180 / Math.PI, radius: w > 0 ? f.V / w : Infinity, V: f.V, q: f.q, limit: nL < nS ? 'lift' : 'thrust' };
  }
  const breguet = (V, tsfc_kg_N_h, LD, W0, W1) => V / (tsfc_kg_N_h * G0 / 3600) * LD * Math.log(W0 / W1);   // metres
  const sears = (Vol, l) => 128 * Vol * Vol / (Math.PI * Math.pow(l, 4));                              // D/q (m2)
  const searsA = (Amax, l) => 4.5 * Math.PI * Amax * Amax / (l * l);
  function turbojet(M0, h, pic, T4) {      // ideal single-spool turbojet (Mattingly-style ideal cycle), gamma = 1.4, hPR = 42.8 MJ/kg
    const s = isa(h), cp = 1004.5, hPR = 42.8e6, tr = 1 + 0.2 * M0 * M0, tc = Math.pow(pic, 0.4 / 1.4), tl = T4 / s.T;
    const tt = 1 - tr * (tc - 1) / tl; if (tl <= tr * tc) return null;
    const v9a = Math.sqrt(2 / 0.4 * tl / (tr * tc) * (tr * tc * tt - 1)), f = cp * s.T * (tl - tr * tc) / hPR;
    const Fm = s.a * ((1 + f) * v9a - M0), S = f / Fm;
    return { Fm, tsfc: S * 3600, f, eta_o: M0 * s.a * Fm / (f * hPR) };
  }
  root.TEFL = { isa, flight, normalShock, oblique, expansion, nu, nuInv, diamondWaveDrag, perf, breguet, sears, searsA, turbojet, g, G0 };
  if (typeof module !== 'undefined') module.exports = root.TEFL;
})(typeof window !== 'undefined' ? window : globalThis);
