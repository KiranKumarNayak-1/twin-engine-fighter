"""Weight build-up (Raymer-type statistical equations), mission sizing and constraint analysis."""
import numpy as np
from .atmos import isa, G0

LB, FT, FT2 = 0.45359237, 0.3048, 0.09290304


def weights(v, aero, W0, fuel_kg):
    pf = aero.pf
    nz = 1.5 * v["g_limit"]
    Wdg = W0 / LB
    S_ft = pf["S"] / FT2
    scsw = 0.2 * S_ft
    lam = np.radians(pf["sweep_c4"])
    Wwing = 0.0103 * (Wdg * nz) ** 0.5 * S_ft ** 0.622 * pf["AR"] ** 0.785 * pf["tc"] ** -0.4 * (1 + pf["taper"]) ** 0.05 \
        / np.cos(lam) * scsw ** 0.04 * LB
    Sht = sum(p.secs[-1, 0] * (p.secs[0, 2] + p.secs[-1, 2]) for p in aero.ac.parts if p.name == "htail")
    Svt = sum(p.secs[-1, 0] * (p.secs[0, 2] + p.secs[-1, 2]) for p in aero.ac.parts if p.name == "vtail")
    Scn = sum(p.secs[-1, 0] * (p.secs[0, 2] + p.secs[-1, 2]) for p in aero.ac.parts if p.name == "canard")
    Wht = 30.0 * Sht * 1.0
    Wvt = 27.0 * Svt
    Wcan = 26.0 * Scn
    L_ft = v["length"] / FT
    D_ft = 2 * max(b[4] for b in v["body"]) / FT * 1.15
    W_ft = 2 * max(b[3] for b in v["body"]) / FT
    Wfus = 0.80 * 0.499 * Wdg ** 0.35 * nz ** 0.25 * L_ft ** 0.5 * D_ft ** 0.849 * W_ft ** 0.685 * LB
    Wgear = 0.036 * W0
    eng = v["engine"]
    Weng = v["n_eng"] * eng["mass"] * 1.15
    Wnac = v["n_eng"] * (0.22 * eng["mass"]) + (180.0 * v["n_eng"] if v["tvc"] else 0.0)
    Wfuelsys = 0.025 * fuel_kg + 120.0
    Wctrl = 0.011 * W0 + 90.0
    Welec = 0.014 * W0
    Wmisc = 0.018 * W0
    Wcrew = (110.0 + 90.0) * v["crew"]
    Wav = v["avionics"]
    struct = (Wwing + Wht + Wvt + Wcan + Wfus + Wnac) * 0.92 + Wgear   # ~35 % composite skins
    if v["stealth"]:
        struct = struct * 1.04 + 260.0   # absorber coatings, weapon bay doors, edge treatment
    k = struct / (Wwing + Wht + Wvt + Wcan + Wfus + Wgear + Wnac)
    comps = dict(wing=Wwing * k, htail=Wht * k, vtail=Wvt * k, canard=Wcan * k, fuselage=Wfus * k, gear=Wgear * k, nacelles=Wnac * k, engines=Weng,
                 fuel_system=Wfuelsys, controls=Wctrl, electrical=Welec, misc=Wmisc, avionics=Wav)
    comps['margin'] = 0.03 * sum(comps.values())
    empty = sum(comps.values())
    return empty, comps, struct


def component_x(v, aero):
    """Longitudinal station [m] of each component's centre of mass."""
    pf = aero.pf
    L = v["length"]
    ht = [p for p in aero.ac.parts if p.name == "htail"][0]
    vt = [p for p in aero.ac.parts if p.name == "vtail"][0]
    eng_x = v["nac"][1][0] + 0.5 * (v["nac"][4][0] - v["nac"][1][0])
    return dict(wing=pf["xmac"] + 0.42 * pf["cbar"], htail=ht.secs[0, 1] + 0.6 * ht.secs[0, 2], vtail=vt.secs[0, 1] + 0.6 * vt.secs[0, 2],
                canard=v["canard"]["root"][0] + 0.8 if v["canard"] else 0.0, fuselage=0.47 * L, gear=0.52 * L, nacelles=0.55 * L,
                engines=eng_x, fuel_system=0.5 * L, controls=0.55 * L, electrical=0.45 * L, misc=0.5 * L, avionics=0.2 * L, margin=0.5 * L,
                crew=0.17 * L, payload=0.5 * L, fuel=0.5 * L)


def cg_envelope(v, aero, comps, fuel_kg, payload_kg, empty):
    xs = component_x(v, aero)
    m_e = sum(comps.values())
    x_e = sum(comps[k] * xs[k] for k in comps) / m_e
    crew = (110.0 + 90.0) * v["crew"]
    out = []
    # fuel cg shifts: wing tanks burn last (xwing), fuselage tanks first
    xf_full = 0.55 * (xs["fuel"]) + 0.45 * xs["wing"]
    for fr in (1.0, 0.75, 0.5, 0.25, 0.0):
        mf = fuel_kg * fr
        xf = xs["fuel"] if fr > 0.5 else (0.5 * xs["fuel"] + 0.5 * xs["wing"])
        xf = xf_full if fr == 1 else xf
        for pay in (payload_kg, 0.0):
            m = m_e + crew + pay + mf
            x = (m_e * x_e + crew * xs["crew"] + pay * xs["payload"] + mf * xf) / m
            out.append((fr, pay, m, x))
    return x_e, m_e, out


def mission(v, perf, W0, fuel_cap=None):
    """Fuel burned [kg] and a breakdown. W0 in kg. Payload is expended at the target (strike/combat)."""
    m = v["mission"]
    segs = []
    W = W0
    # warm-up, taxi, take-off: 1.5 min at MIL + 0.5 min at AB equivalent
    f_to = (perf.thrust(0.0, 0.0, "mil")[1] * 90 + perf.thrust(0.1, 0.0, "ab")[1] * 20)
    segs.append(("Taxi, take-off", f_to)); W -= f_to
    fc, tc, dc = perf.climb(W, 0, m["cruise_h"], 0.9, mode="mil")
    segs.append(("Climb", fc)); W -= fc
    out_d = m["radius"] - dc
    if m["supercruise_M"]:
        sc = m["supercruise_km"] * 1e3
        fcr, _ = perf.cruise_fuel(W, m["cruise_M"], m["cruise_h"], out_d - sc * 0)
        segs.append(("Subsonic cruise out", fcr)); W -= fcr
        fsc, mode = perf.cruise_fuel(W, m["supercruise_M"], m["cruise_h"] + 1000, sc)
        segs.append(("Supercruise leg", fsc)); W -= fsc
    else:
        fcr, _ = perf.cruise_fuel(W, m["cruise_M"], m["cruise_h"], out_d)
        segs.append(("Cruise out", fcr)); W -= fcr
    # combat: afterburner turns at M0.9, 5 km, then drop payload
    Tab, mfab = perf.thrust(0.9, 5000.0, "ab")
    fcomb = mfab * m["combat_ab_s"]
    segs.append(("Combat (AB)", fcomb)); W -= fcomb
    pay = v["payload"] if v["role"].startswith(("Multirole", "Air")) else v["payload"]
    W -= pay * (0.9 if v["role"].startswith("Air") else 1.0)
    fret, _ = perf.cruise_fuel(W, m["cruise_M"], m["cruise_h"], m["radius"] - dc * 0.0)
    segs.append(("Cruise back", fret)); W -= fret
    floit = perf.endurance_fuel(W, 0.6, 3000.0, m["loiter_s"])
    segs.append(("Reserve loiter", floit)); W -= floit
    fland = perf.thrust(0.3, 0.0, 0.4)[1] * 180
    segs.append(("Approach, landing", fland)); W -= fland
    used = sum(s[1] for s in segs)
    return used * 1.03, segs      # 3 % unusable / trapped


def size(v, aero, perf, tol=5.0):
    W0 = v["mtow_guess"]
    for it in range(40):
        fuel, segs = mission(v, perf, W0)
        fuel_total = fuel
        empty, comps, struct = weights(v, aero, W0, fuel_total)
        crew = (110.0 + 90.0) * v["crew"]
        Wnew = empty + crew + v["payload"] + fuel_total
        if abs(Wnew - W0) < tol:
            W0 = Wnew
            break
        W0 = 0.5 * W0 + 0.5 * Wnew
    fuel, segs = mission(v, perf, W0)
    empty, comps, struct = weights(v, aero, W0, fuel)
    return dict(W0=W0, fuel=fuel, empty=empty, comps=comps, segs=segs, crew=(110.0 + 90.0) * v["crew"], iterations=it + 1)


def constraint_curves(v, aero, perf, eng, wsr):
    """Required sea-level T/W versus W/S [N/m2] (Mattingly master equation) for the main requirements."""
    g = G0
    cur = {}
    S = aero.S
    def tw(wsv, M, h, n, ps, beta, mode):
        T, p, rho, a, _ = isa(h); q = 0.5 * rho * (M * a) ** 2
        CL = n * beta * wsv / q
        cd = aero.cd(M, h, CL)
        # alpha(thrust lapse) from engine model at this point relative to SLS static
        Tref = eng.thrust(0.0, 0.0, "ab")["F"] * v["n_eng"]
        Tmode = eng.thrust(M, h, mode)["F"] * v["n_eng"]
        alpha = Tmode / Tref
        return (beta / alpha) * (q * cd / (beta * wsv) + ps / (M * a))
    beta_to = 0.97
    for name, (M, h, n, ps, beta, mode) in dict(
            sustained=(0.9, 5000.0, 4.5 if not v["stealth"] else 5.0, 0.0, 0.7, "ab"),
            dash=(2.0, 11000.0, 1.0, 0.0, 0.6, "ab"),
            climb=(0.9, 0.0, 1.0, 100.0, 0.85, "ab"),
            ceiling=(1.2, 15000.0, 1.0, 5.0, 0.6, "ab")).items():
        cur[name] = [tw(w, M, h, n, ps, beta, mode) for w in wsr]
    if v["mission"]["supercruise_M"]:
        cur["supercruise"] = [tw(w, 1.6, 12000.0, 1.0, 0.0, 0.7, "mil") for w in wsr]
    return cur
