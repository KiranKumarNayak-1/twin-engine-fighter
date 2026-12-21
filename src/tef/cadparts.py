"""Detailed part library for the three TEF fighters.

Every part is an independent CadQuery solid in assembled position (millimetres).
Parts that belong to a selectable option carry (slot, opt); everything else is fixed.
"""
from dataclasses import dataclass, field
import numpy as np
import cadquery as cq
from . import cadlib as C
from .cadlib import Panel, sup, secs_from_rows, rows_between

RHO = dict(AlLi=2700.0, Ti=4430.0, CFRP=1580.0, Steel=7800.0, Glass=1200.0, Radome=1900.0, Inc=8200.0, Alu=2800.0)

STAGES = ["Primary structure", "Propulsion", "Internal systems", "Skins and fairings", "Wing and control surfaces",
          "Empennage", "Landing gear", "Canopy and cockpit", "Stores and pylons"]

SLOTS = {
    "radome": ["ogive", "conical", "blunt"],
    "antenna": ["mech_dish", "aesa_flat", "none"],
    "canopy": ["bubble", "low_profile", "tandem"],
    "nozzle": ["axisym", "vector_2d", "serrated"],
    "inlet": ["ramp3", "ramp2", "pitot"],
    "wingtip": ["plain", "rail", "ecm_pod"],
    "fintip": ["plain", "ecm_pod", "warner"],
    "tailcone": ["flush", "stinger", "chute"],
    "wing_te": ["conventional", "full_span"],
    "gear": ["standard", "heavy"],
    "loadout": ["clean", "air_to_air", "strike", "ferry"],
}
SLOT_TITLES = dict(radome="Radome shape", antenna="Radar antenna", canopy="Canopy / cockpit", nozzle="Exhaust nozzle",
                   inlet="Inlet ramps", wingtip="Wingtip", fintip="Fin tip", tailcone="Tail cone", wing_te="Wing trailing edge",
                   gear="Landing gear", loadout="Weapon load-out")
OPT_TITLES = dict(ogive="Ogive", conical="Conical", blunt="Blunt / rounded", mech_dish="Mechanical-scan dish", aesa_flat="Flat array (AESA)",
                  none="None", bubble="Bubble, single seat", low_profile="Low-profile, single seat", tandem="Tandem, two seats",
                  axisym="Axisymmetric petals", vector_2d="2-D thrust-vectoring", serrated="Serrated (low-observable)",
                  ramp3="Three-ramp", ramp2="Two-ramp", pitot="Fixed pitot", plain="Plain cap", rail="Missile rail",
                  ecm_pod="ECM pod", warner="Warning-receiver blade", flush="Flush", stinger="Rear sensor stinger",
                  chute="Brake-chute housing", conventional="Flaperon + aileron", full_span="Full-span flaperon",
                  standard="Standard", heavy="Heavy-duty twin nose wheel", clean="Clean", air_to_air="Air-to-air",
                  strike="Strike", ferry="Ferry (drop tanks)")


@dataclass
class Part:
    name: str
    sys: str
    stage: int
    shape: object
    mat: str
    key: str
    desc: str = ""
    slot: str = None
    opt: str = None
    mass: float = None
    ex: tuple = (0.0, 0.0, 0.0)
    qty: int = 1
    fill: float = 1.0


def _interp(R, x, k):
    R = np.asarray(R, float)
    return float(np.interp(x, R[:, 0], R[:, k]))


class Lib:
    def __init__(self, v):
        self.v = v
        self.code = v["code"]
        self.L = v["length"]
        self.R = np.array(v["body"], float)
        self.N = np.array(v["nac"], float)
        self.parts = []
        self.oml = {}
        self.ground = -2.4

    # ---------------------------------------------------------------- helpers
    def add(self, name, sys, stage, shape, mat, key, desc="", slot=None, opt=None, mass=None, ex=(0, 0, 0), qty=1):
        self.parts.append(Part(name, sys, stage, shape, mat, key, desc, slot, opt, mass, ex, qty))

    def add_pair(self, name, sys, stage, shape, mat, key, desc="", slot=None, opt=None, mass=None, ex=(0, 0, 0)):
        r, l = C.both(shape)
        self.add(name + " RH", sys, stage, r, mat, key, desc, slot, opt, mass, ex)
        self.add(name + " LH", sys, stage, l, mat, key, desc, slot, opt, mass, (ex[0], -ex[1], ex[2]))

    # ---------------------------------------------------------------- build all
    def build(self):
        self.fuselage()
        self.nacelles()
        self.engines()
        self.internals()
        self.wing()
        self.tails()
        self.gear()
        self.options()
        fm = {"Wing leading edge": 0.10, "Wing root fairing": 0.10, "Leading-edge slat": 0.15, "Trailing edge, fixed": 0.15,
              "Flaperon": 0.15, "Aileron": 0.15, "Full-span flaperon": 0.15, "Rudder": 0.15, "Centre keel": 0.22,
              "Wingtip": 0.15, "Fin tip": 0.15, "Tail cone": 0.15, "Nose gear door": 0.2}
        for p in self.parts:
            for k, f in fm.items():
                if p.name.startswith(k):
                    p.fill = f
        return self.parts

    # ---------------------------------------------------------------- fuselage
    def fuselage(self):
        R, L = self.R, self.L
        sp = [R[2, 0], R[4, 0], R[6, 0]]
        self.split = sp
        edges = [0.0] + sp + [L]
        names = ["Forward fuselage (radome bay)", "Forward fuselage", "Centre fuselage", "Aft fuselage"]
        for i in range(1, 4):  # radome handled as an option
            rr = rows_between(R, edges[i], edges[i + 1])
            outer = secs_from_rows(rr)
            inner = secs_from_rows(rr, dt=0.003)
            shell = C.hollow(outer, inner)
            self.oml["fus%d" % i] = C.loft(outer)
            self.add(names[i], "Fuselage", 3, shell, "AlLi", "skin", "Skin panel, 3 mm Al-Li, superelliptic sections",
                     ex=(0, 0, 3.2), )
        # frames and keel
        xs = np.arange(edges[1] + 0.6, L - 1.2, 1.35)
        for k, x in enumerate(xs):
            yc, zc, a, b, n = [_interp(R, x, j) for j in range(1, 6)]
            o = sup(x, yc, zc, a - 0.014, b - 0.014, n)
            i = sup(x, yc, zc, a - 0.07, b - 0.07, n)
            fr = C.ring_extrude(o, i, (0.03, 0, 0))
            self.add("Frame F%02d" % (k + 1), "Fuselage", 0, fr, "AlLi", "struct", "Ring frame, 30 mm web, station x=%.1f m" % x,
                     ex=(0, 0, 0.0))
        x0, x1 = edges[1] + 0.6, L - 2.0
        keel = C.box(x0, x1, -0.12, 0.12, -0.5 * _interp(R, 0.5 * (x0 + x1), 4) - 0.02 + _interp(R, 0.5 * (x0 + x1), 2), -0.5 * _interp(R, 0.5 * (x0 + x1), 4) + 0.12 + _interp(R, 0.5 * (x0 + x1), 2))
        self.add("Centre keel beam", "Fuselage", 0, keel, "Ti", "struct", "Titanium keel beam carrying the engine and gear loads", ex=(0, 0, -1.2))

    # ---------------------------------------------------------------- nacelles
    def nacelles(self):
        N = self.N
        iA, iB, iC, iD = 0, 2, 4, 5
        xe = {"inlet": (N[0, 0], N[2, 0]), "mid": (N[2, 0], N[4, 0]), "aft": (N[4, 0], N[5, 0])}
        self.xn = N[5, 0]
        for nm, (xa, xb), ttl in [("inlet", xe["inlet"], "Inlet fairing"), ("mid", xe["mid"], "Engine bay fairing"), ("aft", xe["aft"], "Aft nacelle fairing")]:
            rr = rows_between(N, xa, xb)
            outer = secs_from_rows(rr)
            inner = secs_from_rows(rr, dt=0.003)
            sh = C.hollow(outer, inner)
            self.oml["nac_" + nm] = C.loft(outer)
            self.add_pair(ttl, "Nacelle", 3, sh, "AlLi", "skin", "Nacelle skin, 3 mm Al-Li", ex=(0, 3.4, -1.4))
        # intake duct liner (circular at engine face)
        xf = self.xf = self.xn - 0.2 - 4.5
        xs = np.linspace(N[0, 0] + 0.05, xf, 9)
        ye, ze = _interp(N, xf, 1), _interp(N, xf, 2)
        rf = float(np.sqrt(self.v["engine"]["area_in"] / np.pi))
        self.rf, self.ye, self.ze = rf, ye, ze
        so, si = [], []
        for x in xs:
            w = ((x - xs[0]) / (xs[-1] - xs[0])) ** 1.4
            yc, zc, a, b, n = [_interp(N, x, j) for j in range(1, 6)]
            yy = yc + (ye - yc) * w
            zz = zc + (ze - zc) * w
            aa = 0.9 * a + (rf * 1.06 - 0.9 * a) * w
            bb = 0.9 * b + (rf * 1.06 - 0.9 * b) * w
            nn = n + (2 - n) * w
            so.append(sup(x, yy, zz, aa, bb, nn))
            si.append(sup(x, yy, zz, aa - 0.004, bb - 0.004, nn))
        self.add_pair("Intake duct liner", "Propulsion", 1, C.hollow(so, si), "CFRP", "engine", "Composite duct liner, rectangular-to-round transition", ex=(0, 2.4, -0.8))
        self.add_pair("Engine mount frame", "Propulsion", 1,
                      C.ring_extrude(sup(xf + 1.4, ye, ze, 0.62, 0.62, 2), sup(xf + 1.4, ye, ze, 0.52, 0.52, 2), (0.05, 0, 0)),
                      "Ti", "struct", "Titanium engine mount ring", ex=(0, 2.0, 0.0))

    # ---------------------------------------------------------------- engines
    def engines(self):
        e = self.v["engine"]
        xn, xf, ye, ze, rf = self.xn, self.xf, self.ye, self.ze, self.rf
        m = e["mass"]
        segs = [("Fan module", 0.8, rf, rf * 0.97, 0.20), ("Compressor module", 1.1, rf * 0.95, rf * 0.74, 0.22),
                ("Combustor", 0.6, rf * 0.80, rf * 0.80, 0.08), ("Turbine module", 0.5, rf * 0.80, rf * 0.90, 0.14),
                ("Afterburner duct", 1.5, rf * 0.94, rf * 0.94, 0.14)]
        x = xf
        for k, (nm, ln, r1, r2, fr) in enumerate(segs):
            sh = C.tube((x, ye, ze), ln, r1, r1 - 0.012, r2, r2 - 0.012) if nm != "Fan module" and nm != "Compressor module" else C.cone((x, ye, ze), (1, 0, 0), ln, r1, r2)
            r, l = C.both(sh)
            self.add(nm + " RH", "Propulsion", 1, r, "Ti", "engine", "Afterburning low-bypass turbofan module", mass=m * fr, ex=(1.2 + 0.7 * k, 2.2, 0.0))
            self.add(nm + " LH", "Propulsion", 1, l, "Ti", "engine", "Afterburning low-bypass turbofan module", mass=m * fr, ex=(1.2 + 0.7 * k, -2.2, 0.0))
            x += ln
        self.x_nozzle = x - 0.2

    # ---------------------------------------------------------------- internal systems
    def internals(self):
        R, L, v = self.R, self.L, self.v
        # fuselage fuel tanks
        for nm, xa, xb in [("Forward fuselage tank", self.split[0] + 0.3, self.split[1] - 0.3),
                           ("Centre fuselage tank", self.split[1] + 0.3, self.split[2] - 0.3),
                           ("Aft fuselage tank", self.split[2] + 0.3, self.L - 3.2)]:
            rr = rows_between(R, xa, xb)
            t = C.loft(secs_from_rows(rr, scale=0.55))
            self.add(nm, "Fuel", 2, t, "AlLi", "systems", "Integral fuel tank (bladder), 55 % of local section", mass=90.0, ex=(0, 0, 1.6))
        # wing tanks
        self.wing_p = Panel((0, 0, v["wing_z"]), (0, 1, 0), v["wing"])
        w = self.wing_p
        sa, sb = max(w.s0, 2.0), w.s0 + 0.62 * (w.s1 - w.s0)
        self.add_pair("Wing fuel tank", "Fuel", 2, w.piece(sa, sb, 0.22, 0.60, 0.80), "AlLi", "systems", "Integral wing tank between spars", mass=70.0, ex=(0, 2.6, 0.8))
        # avionics bays
        x1 = self.split[0] + 0.1
        self.add("Avionics bay A", "Avionics", 2, C.box(x1, x1 + 0.9, -0.5, 0.5, -0.55, -0.05 + 0.1), "Alu", "systems", "Mission-computer and sensor racks", mass=220.0, ex=(0, 0, -1.6))
        self.add("Avionics bay B", "Avionics", 2, C.box(x1 + 5.2, x1 + 6.4, -0.55, 0.55, -0.5, 0.15), "Alu", "systems", "Flight-control and power electronics", mass=260.0, ex=(0, 0, -1.9))
        self.add("Environmental control unit", "Systems", 2, C.cyl((x1 + 6.7, 0.0, -0.1), (1, 0, 0), 0.9, 0.28), "Alu", "systems", "Air-cycle ECU", mass=90.0, ex=(0, 0, 2.0))
        if v["stores_cd"] > 0.0 or self.code != "S":
            self.add("Internal gun", "Weapons", 2, C.box(x1 + 2.5, x1 + 4.4, -1.0, -0.78, 0.0, 0.2), "Steel", "systems", "30 mm revolver cannon", mass=120.0, ex=(0, -2.4, 0.0))
        # apu/gearbox
        self.add("Airframe gearbox + APU", "Systems", 2, C.box(self.xf + 0.4, self.xf + 1.4, -0.3, 0.3, 0.45, 0.8), "Alu", "systems", "Engine-driven gearbox and APU", mass=110.0, ex=(0, 0, 2.2))
        # wing spars, ribs
        w = self.wing_p
        for nm, xi in [("Front spar", 0.18), ("Rear spar", 0.72)]:
            sp = w.piece(max(w.s0, 1.9), w.s1 - 0.4, xi, xi + 0.015, 0.96)
            self.add_pair("Wing " + nm.lower(), "Wing", 0, sp, "Ti", "struct", "Titanium spar web", ex=(0, 3.2, -0.6))
        sw = np.linspace(max(w.s0, 2.0) + 0.3, w.s1 - 0.6, 6)
        for k, s in enumerate(sw):
            rb = w.piece(s, s + 0.012, 0.18, 0.72, 0.96)
            self.add_pair("Wing rib %d" % (k + 1), "Wing", 0, rb, "Alu", "struct", "Machined rib, 12 mm", ex=(0, 3.0 + 0.2 * k, -0.8))

    # ---------------------------------------------------------------- wing
    def wing(self):
        w = self.wing_p
        s0, s1 = w.s0, w.s1
        se = s1 - 0.40
        sm = s0 + 0.60 * (s1 - s0)
        sf = max(2.0, s0)
        self.wing_se, self.wing_sf, self.wing_sm = se, sf, sm
        box_ = w.shell(s0, se, 0.15, 0.72, 0.004)
        self.oml["wing"] = w.piece(s0, s1, 0.0, 1.0)
        self.add_pair("Wing box skin", "Wing", 4, box_, "CFRP", "skin", "Torsion box, CFRP skins", ex=(0, 3.8, 0.4))
        self.add_pair("Wing leading edge, inboard", "Wing", 4, w.piece(s0, sm, 0.0, 0.15), "Ti", "skin", "Fixed LE, Ti", ex=(-1.0, 3.8, 0.4))
        self.add_pair("Leading-edge slat", "Wing", 4, w.piece(sm, se, 0.0, 0.15), "AlLi", "control", "Manoeuvre slat", ex=(-1.6, 3.8, 0.5))
        self.add_pair("Trailing edge, fixed inboard", "Wing", 4, w.piece(s0, sf, 0.72, 1.0), "CFRP", "skin", "Fixed trailing edge", ex=(1.0, 3.6, 0.4))
        self.add_pair("Wing root fairing", "Wing", 4, w.piece(s0, sf, 0.0, 0.15), "Ti", "skin", "Wing-root leading-edge fairing", ex=(-1.2, 3.6, 0.5))

    # ---------------------------------------------------------------- tails
    def tails(self):
        v = self.v
        xr, yr, zr = v["ht_root"]
        h = Panel((0, yr, zr), (0, 1, 0), v["ht"])
        self.oml["htail"] = h.piece(h.s0, h.s1, 0, 1)
        self.add_pair("Stabilator", "Empennage", 5, h.shell(h.s0, h.s1, 0.0, 1.0, 0.003), "CFRP", "skin", "All-moving horizontal tail", ex=(2.6, 3.2, 0.8))
        self.add_pair("Stabilator pivot", "Empennage", 5, C.cyl((h.at(0.3)[0] + 0.5 * h.at(0.3)[1], yr - 0.4, zr), (0, 1, 0), 0.9, 0.09), "Steel", "struct", "Pivot spindle", ex=(2.6, 3.2, 0.8))
        yv, zv = v["vt_root"]
        cant = np.radians(v["vt_cant"])
        f = Panel((0, yv, zv), (0, np.sin(cant), np.cos(cant)), v["vt"])
        self.fin = f
        self.oml["fin"] = f.piece(f.s0, f.s1, 0, 1)
        self.fin_se = f.s1 - 0.25
        self.add_pair("Fin box", "Empennage", 5, f.shell(f.s0, self.fin_se, 0.0, 0.70, 0.003), "CFRP", "skin", "Vertical fin torsion box", ex=(1.5, 1.6, 3.4))
        self.add_pair("Rudder", "Empennage", 5, f.piece(f.s0, self.fin_se, 0.70, 1.0), "CFRP", "control", "Rudder", ex=(3.0, 1.6, 3.4))
        if v["canard"]:
            cx, cy, cz = v["canard"]["root"]
            c = Panel((0, cy, cz), (0, 1, 0), v["canard"]["secs"])
            self.oml["canard"] = c.piece(c.s0, c.s1, 0, 1)
            self.add_pair("Canard", "Empennage", 5, c.shell(c.s0, c.s1, 0.0, 1.0, 0.003), "CFRP", "control", "All-moving foreplane", ex=(-2.6, 2.8, 0.8))

    # ---------------------------------------------------------------- gear
    def gear_parts(self, opt):
        out = []
        g = self.ground
        xn = self.split[0] + 1.0
        heavy = opt == "heavy"
        rn = 0.36 if heavy else 0.30
        rm = 0.56 if heavy else 0.50
        wn = 0.24 if heavy else 0.20
        ym = 1.55
        xm = self.split[1] + 3.2
        zb = -0.60
        zbn = _interp(self.R, xn, 2) - _interp(self.R, xn, 4) + 0.02
        for yoff in ([-0.16, 0.16] if heavy else [0.0]):
            out.append(("Nose wheel", "Landing gear", C.cyl((xn, yoff - wn / 2, g + rn), (0, 1, 0), wn, rn), "Steel", "gear", "Nose wheel and tyre", 18.0 if not heavy else 24.0, (0, yoff * 6, -1.2), False))
        out.append(("Nose strut", "Landing gear", C.cyl((xn - 0.05, 0, g + rn), (0.15, 0, 1), zbn - (g + rn), 0.07), "Steel", "gear", "Oleo-pneumatic nose strut", 70.0, (0, 0, -1.2), False))
        out.append(("Nose gear door", "Landing gear", C.box(xn - 0.3, xn + 0.5, -0.30, 0.30, zbn - 0.02, zbn + 0.0), "CFRP", "skin", "Nose gear door", 12.0, (0, 0, -1.4), False))
        out.append(("Main wheel", "Landing gear", C.cyl((xm, ym - 0.14, g + rm), (0, 1, 0), 0.28, rm), "Steel", "gear", "Main wheel, brake and tyre", 46.0 if not heavy else 60.0, (0, 2.4, -1.2), True))
        out.append(("Main strut", "Landing gear", C.cyl((xm, ym, g + rm), (0, 0, 1), zb - (g + rm), 0.085), "Steel", "gear", "Trailing-link main strut", 120.0, (0, 2.4, -1.2), True))
        out.append(("Main gear door", "Landing gear", C.box(xm - 0.5, xm + 0.5, ym - 0.35, ym + 0.35, zb - 0.02, zb + 0.0), "CFRP", "skin", "Main gear door", 15.0, (0, 2.8, -1.4), True))
        return out

    def gear(self):
        for nm, sy, sh, mat, key, desc, mass, ex, pair in self.gear_parts("standard"):
            if pair:
                self.add_pair(nm, sy, 6, sh, mat, key, desc, "gear", "standard", mass, ex)
            else:
                self.add(nm, sy, 6, sh, mat, key, desc, "gear", "standard", mass, ex)
        for nm, sy, sh, mat, key, desc, mass, ex, pair in self.gear_parts("heavy"):
            if pair:
                self.add_pair(nm, sy, 6, sh, mat, key, desc, "gear", "heavy", mass, ex)
            else:
                self.add(nm, sy, 6, sh, mat, key, desc, "gear", "heavy", mass, ex)

    # ---------------------------------------------------------------- options
    def options(self):
        self.opt_radome()
        self.opt_antenna()
        self.opt_canopy()
        self.opt_nozzle()
        self.opt_inlet()
        self.opt_wingtip()
        self.opt_fintip()
        self.opt_tailcone()
        self.opt_wing_te()
        self.opt_loadout()

    def opt_radome(self):
        R = self.R
        xs = self.split[0]
        yc, zc, a, b, n = [_interp(R, xs, j) for j in range(1, 6)]
        for opt in SLOTS["radome"]:
            if opt == "ogive":
                rr = rows_between(R, 0.0, xs)
                out, inn = secs_from_rows(rr), secs_from_rows(rr, dt=0.006)
                sh = C.hollow(out, inn)
            else:
                f = (lambda t: t) if opt == "conical" else (lambda t: np.sqrt(np.clip(t, 0, 1)) ** 1.0)
                rows = []
                for t in np.linspace(0, 1, 7):
                    x = xs * t
                    r0 = _interp(R, x, 2)
                    k = f(t) if opt == "conical" else (t ** 0.45)
                    rows.append((x, yc, zc * t + (1 - t) * 0.0, max(a * k, 0.02), max(b * k, 0.02), 2 + (n - 2) * t))
                rr = np.array(rows)
                out, inn = secs_from_rows(rr), secs_from_rows(rr, dt=0.006)
                sh = C.hollow(out, inn)
            self.oml["radome_" + opt] = C.loft(secs_from_rows(rr if opt != "ogive" else rows_between(R, 0.0, xs)))
            self.add("Radome", "Fuselage", 3, sh, "Radome", "radome", "Dielectric radome, 6 mm, %s shape" % OPT_TITLES[opt], "radome", opt, ex=(-3.0, 0, 0))

    def opt_antenna(self):
        R, xs = self.R, self.split[0]
        x = 0.62 * xs
        yc, zc, a, b, n = [_interp(R, x, j) for j in range(1, 6)]
        r = 0.62 * min(a, b)
        dish = C.cyl((x, 0, zc), (1, 0, 0), 0.05, r).fuse(C.cyl((x + 0.05, 0, zc), (1, 0, 0), 0.25, 0.05))
        dish = C.rot(dish, (x, 0, zc), (0, 1, 0), -8)
        flat = C.box(x, x + 0.08, -r * 0.95, r * 0.95, zc - r * 0.8, zc + r * 0.8)
        flat = C.rot(flat, (x, 0, zc), (0, 1, 0), -18)
        self.add("Radar antenna (dish)", "Avionics", 2, dish, "Alu", "systems", "Mechanically scanned slotted-array antenna", "antenna", "mech_dish", mass=95.0, ex=(-2.4, 0, 0.3))
        self.add("Radar antenna (flat array)", "Avionics", 2, flat, "Alu", "systems", "Fixed active electronically scanned array, tilted back", "antenna", "aesa_flat", mass=120.0, ex=(-2.4, 0, 0.3))
        self.add("Antenna blank", "Avionics", 2, C.box(x, x + 0.02, -0.01, 0.01, zc - 0.01, zc + 0.01), "Alu", "systems", "No antenna fitted", "antenna", "none", mass=0.0)

    def canopy_rows(self, opt):
        s = self.L / 21.0
        can = [(2.3 * s, 0, .78, .05, .05, 2), (3.1 * s, 0, .90, .36, .30, 2), (4.2 * s, 0, .98, .42, .36, 2), (5.4 * s, 0, .95, .40, .22, 2), (6.8 * s, 0, .88, .10, .05, 2)]
        can = np.array(can, float)
        if opt == "low_profile":
            can[:, 2] -= 0.06
            can[:, 4] *= 0.78
        if opt == "tandem":
            x0 = can[0, 0]
            can[:, 0] = x0 + (can[:, 0] - x0) * 1.38
            can[:, 3] *= 1.02
        return can

    def opt_canopy(self):
        for opt in SLOTS["canopy"]:
            rr = self.canopy_rows(opt)
            out, inn = secs_from_rows(rr), secs_from_rows(rr, dt=0.008)
            self.oml["canopy_" + opt] = C.loft(out)
            self.add("Canopy transparency", "Cockpit", 7, C.hollow(out, inn), "Glass", "glass", "Stretched acrylic canopy, 8 mm", "canopy", opt, ex=(0, 0, 3.6))
            # frame arches
            fr = []
            for xx in (rr[1, 0] + 0.1, rr[2, 0] + 0.1, rr[3, 0] - 0.1):
                yc, zc, a, b, n = [float(np.interp(xx, rr[:, 0], rr[:, j])) for j in range(1, 6)]
                fr.append(C.ring_extrude(sup(xx, yc, zc, a + 0.01, b + 0.01, n), sup(xx, yc, zc, a - 0.015, b - 0.015, n), (0.04, 0, 0)))
            self.add("Canopy frame", "Cockpit", 7, C.comp(fr), "Ti", "struct", "Canopy bow frames", "canopy", opt, mass=40.0, ex=(0, 0, 3.4))
            seats = [(rr[2, 0] - 0.1)]
            if opt == "tandem":
                seats = [rr[1, 0] + 0.55, rr[3, 0] - 0.25]
            for k, xs in enumerate(seats):
                pan = C.box(xs - 0.25, xs + 0.2, -0.22, 0.22, 0.20, 0.27)
                back = C.rot(C.box(xs + 0.2, xs + 0.28, -0.22, 0.22, 0.25, 0.78), (xs + 0.2, 0, 0.25), (0, 1, 0), -12)
                head = C.box(xs + 0.28, xs + 0.42, -0.14, 0.14, 0.75, 0.95)
                self.add("Ejection seat %d" % (k + 1), "Cockpit", 7, C.comp([pan, back, head]), "Steel", "systems", "Zero-zero ejection seat", "canopy", opt, mass=95.0, ex=(0, 0, 1.8 + 0.4 * k))
            xp = rr[1, 0] - 0.1
            self.add("Instrument panel and HUD", "Cockpit", 7,
                     C.comp([C.rot(C.box(xp, xp + 0.05, -0.38, 0.38, 0.45, 0.72), (xp, 0, 0.45), (0, 1, 0), 20),
                             C.box(xp + 0.15, xp + 0.3, -0.1, 0.1, 0.92, 1.1)]), "Alu", "systems", "Display suite and head-up display", "canopy", opt, mass=55.0, ex=(-1.2, 0, 2.0))

    def opt_nozzle(self):
        xn, ye, ze, rf = self.xn, self.ye, self.ze, self.rf
        x0 = self.x_nozzle
        r0 = rf * 0.94
        for opt in SLOTS["nozzle"]:
            if opt == "axisym":
                conv = C.tube((x0, ye, ze), 0.5, r0, r0 - 0.01, r0 * 0.78, r0 * 0.78 - 0.01)
                div = C.tube((x0 + 0.5, ye, ze), 0.8, r0 * 0.78, r0 * 0.78 - 0.01, r0 * 0.98, r0 * 0.98 - 0.01)
                parts = [("Convergent flaps", conv, 40.0), ("Divergent flaps", div, 45.0)]
            elif opt == "vector_2d":
                secs = [sup(x0, ye, ze, r0, r0, 2), sup(x0 + 0.6, ye, ze, r0 * 1.02, r0 * 0.62, 7), sup(x0 + 1.4, ye, ze, r0 * 1.10, r0 * 0.68, 9)]
                ins = [sup(x0, ye, ze, r0 - .01, r0 - .01, 2), sup(x0 + 0.6, ye, ze, r0 * 1.02 - .01, r0 * 0.62 - .01, 7), sup(x0 + 1.4, ye, ze, r0 * 1.10 - .01, r0 * 0.68 - .01, 9)]
                sh = C.hollow(secs, ins)
                fl = [C.rot(C.box(x0 + 1.4, x0 + 1.9, ye - r0 * 0.95, ye + r0 * 0.95, ze + r0 * 0.66, ze + r0 * 0.67), (x0 + 1.4, ye, ze + r0 * 0.66), (0, 1, 0), s) for s in (0,)]
                fl += [C.rot(C.box(x0 + 1.4, x0 + 1.9, ye - r0 * 0.95, ye + r0 * 0.95, ze - r0 * 0.67, ze - r0 * 0.66), (x0 + 1.4, ye, ze - r0 * 0.66), (0, 1, 0), 0)]
                parts = [("2-D vectoring duct", sh, 95.0), ("Vectoring flaps", C.comp(fl), 35.0)]
            else:
                conv = C.tube((x0, ye, ze), 0.5, r0, r0 - 0.01, r0 * 0.80, r0 * 0.80 - 0.01)
                div = C.tube((x0 + 0.5, ye, ze), 0.7, r0 * 0.80, r0 * 0.80 - 0.01, r0 * 0.95, r0 * 0.95 - 0.01)
                teeth = []
                xe_ = x0 + 1.2
                for k in range(20):
                    ang = 360.0 / 20 * k
                    tr = C.extrude([(xe_, ye, ze + r0 * 0.95 - 0.005), (xe_ + 0.3, ye, ze + r0 * 0.95 - 0.02), (xe_, ye + 0.17 * r0, ze + r0 * 0.95 - 0.005)], (0, 0, 0.012))
                    tr = C.rot(tr, (xe_, ye, ze), (1, 0, 0), ang)
                    teeth.append(tr)
                parts = [("Convergent flaps", conv, 42.0), ("Divergent flaps", div, 40.0), ("Serration teeth", C.comp(teeth), 12.0)]
            for nm, sh, ms in parts:
                r, l = C.both(sh)
                self.add(nm + " RH", "Propulsion", 3, r, "Inc", "engine", "%s nozzle part" % OPT_TITLES[opt], "nozzle", opt, mass=ms, ex=(3.0, 2.2, 0.0))
                self.add(nm + " LH", "Propulsion", 3, l, "Inc", "engine", "%s nozzle part" % OPT_TITLES[opt], "nozzle", opt, mass=ms, ex=(3.0, -2.2, 0.0))

    def opt_inlet(self):
        N = self.N
        x0 = N[0, 0] + 0.15
        yc, zc, a, b, n = N[0, 1:]
        top = zc + b * 0.92
        wid = a * 0.80
        angs = [7, 14, 21]
        lens = [0.9, 0.9, 1.1]
        # build wedge plates stacked along the upper inlet wall
        pl = []
        x, zt, depth = x0, top, 0.0
        prof = []
        for ang, ln in zip(angs, lens):
            depth_next = depth + ln * np.tan(np.radians(ang))
            prof.append((x, ln, depth, depth_next))
            x += ln
            depth = depth_next
        for opt, ramps in [("ramp3", 3), ("ramp2", 2), ("pitot", 0)]:
            sh = []
            for (xa, ln, d0, d1) in prof[:ramps]:
                sh.append(C.extrude([(xa, yc - wid, top), (xa + ln, yc - wid, top), (xa + ln, yc - wid, top - d1), (xa, yc - wid, top - d0)], (0, 2 * wid, 0)))
            if ramps:
                r, l = C.both(C.comp(sh))
                self.add("Inlet ramp plates RH", "Propulsion", 1, r, "Ti", "engine", "%s external-compression ramp" % OPT_TITLES[opt], "inlet", opt, mass=36.0 * ramps, ex=(-1.0, 2.0, 1.5))
                self.add("Inlet ramp plates LH", "Propulsion", 1, l, "Ti", "engine", "%s external-compression ramp" % OPT_TITLES[opt], "inlet", opt, mass=36.0 * ramps, ex=(-1.0, -2.0, 1.5))
            else:
                scr = C.ring_extrude(sup(x0, yc, zc, a * 0.97, b * 0.97, n), sup(x0, yc, zc, a * 0.9, b * 0.9, n), (0.03, 0, 0))
                r, l = C.both(scr)
                self.add("Pitot lip ring RH", "Propulsion", 1, r, "Ti", "engine", "Fixed pitot inlet lip", "inlet", opt, mass=14.0, ex=(-1.0, 2.0, 1.0))
                self.add("Pitot lip ring LH", "Propulsion", 1, l, "Ti", "engine", "Fixed pitot inlet lip", "inlet", opt, mass=14.0, ex=(-1.0, -2.0, 1.0))

    def opt_wingtip(self):
        w = self.wing_p
        se, s1 = self.wing_se, w.s1
        xle, c, tc = w.at(s1)
        zw = self.v["wing_z"]
        for opt in SLOTS["wingtip"]:
            if opt == "ecm_pod":
                xa = w.P0[0] + w.at(s1)[0] - 0.4
                pod = C.revolve_x([(xa, 0.02), (xa + 0.35, 0.10), (xa + 1.4, 0.115), (xa + 2.4, 0.08), (xa + 2.8, 0.02)], s1 + 0.0, zw)
                tip = w.piece(se, s1 - 0.02, 0.0, 1.0)
                sh = C.comp([tip, pod])
                self.add_pair("Wingtip with ECM pod", "Wing", 4, sh, "CFRP", "skin", "Wingtip with jammer pod", "wingtip", opt, mass=85.0, ex=(0, 4.2, 0.4))
            else:
                tip = w.piece(se, s1, 0.0, 1.0)
                if opt == "rail":
                    xa = w.P0[0] + w.at(s1)[0] + 0.4
                    rail = C.box(xa, xa + 2.0, s1 - 0.02, s1 + 0.04, zw - 0.06, zw + 0.06)
                    mis = self.missile("sr", (xa - 0.3, s1 + 0.0, zw))
                    sh = C.comp([tip, rail, mis])
                    ms = 130.0
                else:
                    sh, ms = tip, 12.0
                self.add_pair("Wingtip, " + OPT_TITLES[opt].lower(), "Wing", 4, sh, "CFRP", "skin", "Wingtip " + OPT_TITLES[opt].lower(), "wingtip", opt, mass=ms, ex=(0, 4.2, 0.4))

    def opt_fintip(self):
        f = self.fin
        se, s1 = self.fin_se, f.s1
        for opt in SLOTS["fintip"]:
            tip = f.piece(se, s1, 0.0, 1.0)
            xle, c, tc = f.at(s1)
            p = f.P0 + s1 * f.d
            xe = f.P0[0] + xle
            if opt == "ecm_pod":
                pod = C.revolve_x([(xe + 0.1, 0.02), (xe + 0.45, 0.10), (xe + 1.5, 0.11), (xe + 2.3, 0.02)], float(p[1]), float(p[2]) + 0.05)
                sh = C.comp([tip, pod])
            elif opt == "warner":
                bl = C.extrude([(xe + c * 0.55, p[1], p[2] + 0.0), (xe + c * 0.95, p[1], p[2] + 0.0), (xe + c * 0.9, p[1], p[2] + 0.45), (xe + c * 0.6, p[1], p[2] + 0.38)], (0.02, 0, 0)) if False else C.box(xe + c * 0.6, xe + c * 0.9, p[1] - 0.04, p[1] + 0.04, p[2], p[2] + 0.42)
                sh = C.comp([tip, bl])
            else:
                sh = tip
            self.add_pair("Fin tip, " + OPT_TITLES[opt].lower(), "Empennage", 5, sh, "CFRP", "skin", "Fin tip " + OPT_TITLES[opt].lower(), "fintip", opt, mass=18.0 if opt == "plain" else 55.0, ex=(1.5, 1.6, 4.4))

    def opt_tailcone(self):
        L = self.L
        x = L - 1.8
        z0 = _interp(self.R, L - 2, 2)
        sh = {"flush": None,
              "stinger": C.revolve_x([(x, 0.10), (x + 1.2, 0.10), (x + 2.6, 0.12), (x + 3.0, 0.02)], 0, z0),
              "chute": C.revolve_x([(x, 0.12), (x + 0.6, 0.22), (x + 1.8, 0.22), (x + 2.1, 0.12)], 0, z0)}
        for opt, s in sh.items():
            if s is None:
                s = C.revolve_x([(L - 1.0, 0.08), (L - 0.6, 0.10), (L - 0.02, 0.02)], 0, z0)
            self.add("Tail cone, " + OPT_TITLES[opt].lower(), "Fuselage", 3, s, "AlLi", "skin", "Tail cone " + OPT_TITLES[opt].lower(), "tailcone", opt, mass={"flush": 12.0, "stinger": 28.0, "chute": 45.0}[opt], ex=(3.4, 0, 0))

    def opt_wing_te(self):
        w = self.wing_p
        sf, sm, se = self.wing_sf, self.wing_sm, self.wing_se
        sa = 0.5 * (sf + se)
        self.add_pair("Flaperon", "Wing", 4, w.piece(sf, sa, 0.72, 1.0), "CFRP", "control", "Inboard flaperon", "wing_te", "conventional", ex=(2.2, 3.8, 0.4))
        self.add_pair("Aileron", "Wing", 4, w.piece(sa, se, 0.72, 1.0), "CFRP", "control", "Outboard aileron", "wing_te", "conventional", ex=(2.2, 4.0, 0.4))
        self.add_pair("Full-span flaperon", "Wing", 4, w.piece(sf, se, 0.72, 1.0), "CFRP", "control", "Full-span flaperon", "wing_te", "full_span", ex=(2.2, 3.8, 0.4))

    # ---------------------------------------------------------------- weapons
    def missile(self, kind, p):
        L_, d = {"mr": (3.7, 0.20), "sr": (2.9, 0.127)}[kind]
        r = d / 2
        rows = [(0, 0.01), (0.25 * L_ * 0.3, r * 0.65), (0.2 * L_, r), (0.92 * L_, r), (L_, r * 0.9)]
        body = C.revolve_x(rows)
        fins = []
        for k in range(4):
            fin = C.extrude([(0.62 * L_, 0.0, r), (0.78 * L_, 0.0, r), (0.82 * L_, 0.0, r + 0.22 * d * 2.2), (0.72 * L_, 0.0, r + 0.22 * d * 2.2)], (0, 0.004, 0))
            fins.append(C.rot(fin, (0, 0, 0), (1, 0, 0), 90 * k))
        cf = []
        for k in range(4):
            fin = C.extrude([(0.9 * L_, 0.0, r), (L_, 0.0, r), (L_, 0.0, r + 0.15 * d * 2), (0.96 * L_, 0.0, r + 0.15 * d * 2)], (0, 0.004, 0))
            cf.append(C.rot(fin, (0, 0, 0), (1, 0, 0), 45 + 90 * k))
        s = C.comp([body] + fins + cf)
        return C.mv(s, p)

    def bomb(self, p):
        rows = [(0, 0.02), (0.35, 0.16), (0.9, 0.2), (1.7, 0.2), (2.2, 0.10)]
        body = C.revolve_x(rows)
        fins = [C.rot(C.extrude([(1.9, 0, 0.18), (2.3, 0, 0.18), (2.35, 0, 0.38), (2.1, 0, 0.38)], (0, 0.006, 0)), (0, 0, 0), (1, 0, 0), 90 * k) for k in range(4)]
        return C.mv(C.comp([body] + fins), p)

    def tank(self, p):
        rows = [(0, 0.04), (0.5, 0.30), (1.4, 0.40), (3.4, 0.40), (4.0, 0.25), (4.4, 0.06)]
        body = C.revolve_x(rows)
        fins = [C.rot(C.extrude([(3.6, 0, 0.35), (4.3, 0, 0.35), (4.4, 0, 0.62), (3.9, 0, 0.62)], (0, 0.008, 0)), (0, 0, 0), (1, 0, 0), 90 * k) for k in range(4)]
        return C.mv(C.comp([body] + fins), p)

    def pylon(self, x, y, z0, ln=1.7, h=0.4):
        return C.extrude([(x, y - 0.05, z0), (x + ln, y - 0.05, z0), (x + ln * 0.8, y - 0.05, z0 - h), (x + ln * 0.15, y - 0.05, z0 - h)], (0, 0.1, 0))

    def stations(self):
        w, zw = self.wing_p, self.v["wing_z"]
        out = {}
        for nm, y in [("in", 2.9), ("mid", 4.5)]:
            xle, c, tc = w.at(y)
            zl = zw - naca_half(0.3) * tc * c
            out[nm] = (w.P0[0] + xle + 0.25 * c, y, zl)
        xc = self.split[1] + 2.4
        zb = _interp(self.R, xc, 2) - _interp(self.R, xc, 4) * 0.9
        out["belly"] = (xc, 0.0, zb)
        return out

    def opt_loadout(self):
        st = self.stations()
        def hang(kind, st_key, mirror=True):
            x, y, z = st[st_key]
            pyl = self.pylon(x - 0.2, y, z)
            zl = z - 0.4
            if kind == "mr":
                m = self.missile("mr", (x - 0.3, y, zl - 0.10))
                ms = 190.0
            elif kind == "sr":
                m = self.missile("sr", (x - 0.1, y, zl - 0.065))
                ms = 90.0
            elif kind == "bomb":
                m = self.bomb((x - 0.2, y, zl - 0.2))
                ms = 500.0
            else:
                m = self.tank((x - 1.0, y, zl - 0.4))
                ms = 1500.0 * 0.1 + 120.0
            return pyl, m, ms
        S = self.code == "S"
        cfg = {
            "clean": [],
            "air_to_air": [("mr", "in"), ("sr", "mid")] if not S else [],
            "strike": [("bomb", "in"), ("mr", "mid")] if not S else [],
            "ferry": [("tank", "in")],
        }
        names = dict(mr="Medium-range AAM", sr="Short-range AAM", bomb="Guided bomb", tank="Drop tank")
        for opt in SLOTS["loadout"]:
            items = cfg[opt]
            if opt == "clean":
                self.add("Clean (no external stores)", "Stores", 8, C.box(0, 0.01, 0, 0.01, 0, 0.01), "Steel", "weapon", "No stores", "loadout", opt, mass=0.0)
            for kind, key in items:
                pyl, m, ms = hang(kind, key)
                for (sh, nm, mass, mat, ky) in [(pyl, "Pylon", 45.0, "Ti", "struct"), (m, names[kind], ms, "Steel", "weapon")] if False else [(pyl, "Pylon", 45.0, "Ti", "struct"), (m, names[kind], ms, "Steel", "weapon")]:
                    r, l = C.both(sh)
                    self.add("%s %s RH" % (nm, key), "Stores", 8, r, mat, ky, "%s on station %s" % (nm, key), "loadout", opt, mass=mass, ex=(0, 3.4, -2.2))
                    self.add("%s %s LH" % (nm, key), "Stores", 8, l, mat, ky, "%s on station %s" % (nm, key), "loadout", opt, mass=mass, ex=(0, -3.4, -2.2))
            if S and opt in ("air_to_air", "strike"):
                # internal bay: doors + hidden stores
                x0 = self.split[1] + 0.2
                bay_z = _interp(self.R, x0 + 1.4, 2) - _interp(self.R, x0 + 1.4, 4) * 0.80
                door = C.box(x0, x0 + 3.0, -0.55, 0.55, bay_z - 0.01, bay_z + 0.01)
                self.add("Weapons-bay doors", "Stores", 8, door, "CFRP", "skin", "Flush bay doors (closed)", "loadout", opt, mass=60.0, ex=(0, 0, -2.4))
                ws = []
                for k, yy in enumerate((-0.28, 0.28)):
                    ws.append(self.missile("mr", (x0 + 0.1, yy, bay_z + 0.22)) if opt == "air_to_air" else self.bomb((x0 + 0.1, yy, bay_z + 0.3)))
                self.add("Internal stores (2)", "Stores", 8, C.comp(ws), "Steel", "weapon", "Stores carried inside the bay", "loadout", opt, mass=2 * (190.0 if opt == "air_to_air" else 500.0), ex=(0, 0, -1.8))
            if opt == "ferry":
                x, y, z = st["belly"]
                tk = C.mv(self.tank((x - 2.0, 0, z - 0.75)), (0, 0, 0))
                self.add("Centreline drop tank", "Stores", 8, tk, "AlLi", "weapon", "Centreline drop tank", "loadout", opt, mass=270.0, ex=(0, 0, -2.6))


def naca_half(xi):
    return float(C.naca_t(np.array([xi]))[0])
