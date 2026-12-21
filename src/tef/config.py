"""Three original twin-engine supersonic fighter variants (Sukhoi-class, not copies)."""
import copy
import numpy as np
from .geometry import Loft, Surface, Aircraft

BASE = dict(
    code="A", name="TEF-A", role="Air-superiority fighter",
    length=21.0,
    body=[(0, 0, 0.0, .02, .02, 2), (1.0, 0, .05, .30, .30, 2), (3.0, 0, .15, .62, .70, 2.3), (5.5, 0, .18, 1.05, .85, 2.4),
          (8.5, 0, .12, 1.45, .80, 2.6), (12, 0, .10, 1.55, .72, 2.6), (15, 0, .08, 1.35, .60, 2.6),
          (17.5, 0, .05, .95, .50, 2.4), (19.5, 0, .05, .50, .40, 2.2), (21.0, 0, .05, .10, .10, 2)],
    nac=[(6.5, 1.20, -.45, .60, .42, 4), (8.5, 1.22, -.30, .62, .58, 3), (11, 1.24, -.10, .66, .66, 2.2),
         (16, 1.26, .05, .66, .66, 2), (19.2, 1.28, .05, .60, .60, 2), (20.6, 1.28, .05, .66, .66, 2), (20.9, 1.28, .05, .20, .20, 2)],
    wing=[(1.2, 6.0, 7.6, .045), (3.0, 9.0, 4.6, .045), (7.0, 12.4, 1.3, .040)], wing_z=0.0,
    ht=[(0, 17.0, 3.2, .04), (2.6, 18.6, 1.2, .035)], ht_root=(17.0, 1.9, .15),
    vt=[(0, 16.4, 3.6, .04), (3.3, 19.3, 1.5, .035)], vt_root=(1.45, .70), vt_cant=0.0,
    canard=None,
    engine=dict(thrust_ab=122e3, bpr=0.57, opr=23.0, fpr=3.6, t4=1800.0, t7=2050.0, mass=1520.0, area_in=0.82),
    n_eng=2, mtow_guess=24000.0, payload=1500.0, crew=1, avionics=1000.0, g_limit=9.0, stores_cd=0.0035,
    fuel_internal_frac=None, tvc=False, stealth=False, vortex_kv=2.8, alpha_max=30.0,
    mission=dict(radius=900e3, cruise_M=0.85, cruise_h=11000, combat_ab_s=120, loiter_s=1200, supercruise_M=None, supercruise_km=0),
    xcg_frac=0.56, static_margin=-0.03, name_long="Air-superiority variant",
)


def _variant(code):
    v = copy.deepcopy(BASE)
    if code == "M":
        v.update(code="M", name="TEF-M", role="Multirole strike fighter", length=22.3,
                 body=[(0, 0, 0, .02, .02, 2), (1.2, 0, .05, .32, .32, 2), (3.4, 0, .15, .66, .72, 2.3), (6.0, 0, .15, 1.15, .90, 2.5),
                       (9.0, 0, .10, 1.55, .85, 2.7), (13, 0, .08, 1.65, .78, 2.7), (16, 0, .05, 1.45, .66, 2.6),
                       (18.5, 0, .05, 1.0, .55, 2.4), (20.7, 0, .05, .55, .42, 2.2), (22.3, 0, .05, .10, .10, 2)],
                 nac=[(7.0, 1.25, -.48, .64, .44, 4), (9.0, 1.27, -.32, .64, .60, 3), (11.5, 1.29, -.10, .68, .68, 2.2),
                      (17, 1.30, .05, .68, .68, 2), (20.3, 1.32, .05, .62, .62, 2), (21.9, 1.32, .05, .68, .68, 2), (22.2, 1.32, .05, .22, .22, 2)],
                 wing=[(1.3, 6.6, 8.0, .050), (3.2, 9.6, 5.0, .050), (7.4, 13.0, 1.5, .045)],
                 ht=[(0, 18.0, 3.4, .04), (2.7, 19.7, 1.3, .035)], ht_root=(18.0, 2.0, .15),
                 vt=[(0, 17.4, 3.9, .04), (3.5, 20.4, 1.6, .035)], vt_root=(1.55, .72),
                 canard=dict(secs=[(0, 7.2, 2.2, .04), (2.2, 8.4, 0.9, .035)], root=(7.2, 1.0, .35)),
                 engine=dict(thrust_ab=142e3, bpr=0.57, opr=24.0, fpr=3.7, t4=1850.0, t7=2050.0, mass=1650.0, area_in=0.88),
                 mtow_guess=36000.0, payload=6500.0, crew=2, avionics=1300.0, g_limit=8.0, stores_cd=0.0160,
                 tvc=True, vortex_kv=2.6, xcg_frac=0.545, static_margin=-0.015,
                 mission=dict(radius=900e3, cruise_M=0.85, cruise_h=9000, combat_ab_s=60, loiter_s=1200, supercruise_M=None, supercruise_km=0))
    if code == "S":
        v.update(code="S", name="TEF-S", role="Stealth-shaped fighter", length=20.4, stealth=True,
                 body=[(0, 0, 0, .02, .02, 2), (1.2, 0, .05, .45, .28, 3), (3.4, 0, .12, .85, .62, 3.2), (6.0, 0, .10, 1.45, .72, 3.6),
                       (9.0, 0, .05, 1.75, .70, 4.0), (12.5, 0, .05, 1.85, .68, 4.0), (15.5, 0, .05, 1.45, .55, 3.4),
                       (18, 0, .05, .95, .45, 2.8), (20.4, 0, .05, .10, .10, 2)],
                 nac=[(7.2, 1.25, -.32, .70, .45, 3), (9.5, 1.20, -.15, .70, .56, 2.6), (12, 1.18, .00, .66, .62, 2.2),
                      (16, 1.20, .05, .64, .64, 2), (18.8, 1.22, .05, .62, .62, 2), (20.0, 1.22, .05, .62, .62, 2), (20.3, 1.22, .05, .20, .20, 2)],
                 wing=[(1.5, 5.4, 9.4, .040), (3.0, 8.6, 6.4, .040), (7.2, 13.2, 2.0, .035)],
                 ht=[(0, 16.6, 3.6, .035), (2.8, 19.0, 1.4, .030)], ht_root=(16.6, 1.8, .10),
                 vt=[(0, 15.6, 4.2, .035), (3.0, 18.4, 1.8, .030)], vt_root=(1.9, .75), vt_cant=26.0,
                 engine=dict(duct_pr=0.955, thrust_ab=155e3, bpr=0.30, opr=26.0, fpr=3.4, t4=1950.0, t7=2100.0, mass=1700.0, area_in=0.92),
                 mtow_guess=30000.0, payload=1100.0, crew=1, avionics=1500.0, g_limit=9.0, stores_cd=0.0, vortex_kv=2.2,
                 xcg_frac=0.57, static_margin=-0.02,
                 mission=dict(radius=900e3, cruise_M=0.9, cruise_h=12000, combat_ab_s=90, loiter_s=1200, supercruise_M=1.6, supercruise_km=250))
    return v


WING_DX = {"A": 0.25, "M": 0.2, "S": 0.0}


def get(code):
    v = _variant(code)
    dx = WING_DX[code]
    v["wing"] = [(s, x + dx, c, t) for s, x, c, t in v["wing"]]
    return v


def build(v):
    """Return Aircraft geometry for a variant dict."""
    L = v["length"] / 21.0
    can = [(2.3 * L, 0, .78, .05, .05, 2), (3.1 * L, 0, .90, .36, .30, 2), (4.2 * L, 0, .98, .42, .36, 2), (5.4 * L, 0, .95, .40, .22, 2), (6.8 * L, 0, .88, .10, .05, 2)]
    parts = [Loft("fuselage", v["body"], group="fuselage", ring=36), Loft("canopy", can, group="canopy", ring=24),
             Loft("nacelle", v["nac"], mirror=True, group="nacelle", ring=28)]
    w = np.array(v["wing"], float)
    secs = [(s, xle, c, tc) for s, xle, c, tc in w]
    zw = v["wing_z"]
    parts.append(Surface("wing", (0, 0, zw), (0, 1, 0), secs, group="wing"))
    xr, yr, zr = v["ht_root"]
    parts.append(Surface("htail", (0, yr, zr), (0, 1, 0), [(s, x - xr, c, tc) for s, x, c, tc in v["ht"]], group="tail"))
    # fix: Surface secs xle are absolute x; P0.x must be zero so offsets are absolute
    parts[-1] = Surface("htail", (0, yr, zr), (0, 1, 0), [(s, x, c, tc) for s, x, c, tc in v["ht"]], group="tail")
    yv, zv = v["vt_root"]
    cant = np.radians(v["vt_cant"])
    parts.append(Surface("vtail", (0, yv, zv), (0, np.sin(cant), np.cos(cant)), [(s, x, c, tc) for s, x, c, tc in v["vt"]], group="fin"))
    if v["canard"]:
        cx, cy, cz = v["canard"]["root"]
        parts.append(Surface("canard", (0, cy, cz), (0, 1, 0), v["canard"]["secs"], group="canard"))
    return Aircraft(parts)
