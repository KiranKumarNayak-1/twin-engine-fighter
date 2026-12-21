"""Equivalent-beam properties of the wing box for the FEM / flutter models (screening level, ASSUMED where noted).

Stiffness from the sized wing box (structure.wing_bending): bending EI from skin thickness and box height, torsion GJ from the
closed single-cell Bredt-Batho formula with webs at half the skin thickness (ASSUMED). Mass per length follows chord^2 (ASSUMED).
Elastic axis at 45 % chord, centre of gravity 5 % chord aft of it, radius of gyration 0.28 chord about the elastic axis (ASSUMED).
The wing is straight-beam equivalent: sweep and low-aspect-ratio plate behaviour are not represented."""
import numpy as np
from . import structure as STR
from .materials import MATERIALS, shear_modulus


def beam_props(X, mat_code="AlLi"):
    v, A, siz = X["v"], X["A"], X["siz"]
    st = STR.wing_bending(v, A, siz["W0"], 0.25 * siz["fuel"], 1.5 * v["g_limit"], w_wing=siz["comps"]["wing"])
    m = MATERIALS[mat_code]; G = shear_modulus(m)
    y, c, h, ts = st["y"], st["chord"], st["height"], st["ts"]
    w = 0.45 * c
    I = 2 * w * ts * (h / 2) ** 2 + 2 * (0.5 * ts * 1.0) * h ** 3 / 12
    EI = m["E"] * I
    area = w * h; tw = 0.5 * ts
    GJ = 4 * area ** 2 * G / (2 * w / ts + 2 * h / tw)
    shape = c ** 2; shape = shape / np.trapezoid(shape, y)
    mu = 0.5 * siz["comps"]["wing"] * shape
    r2 = (0.28 * c) ** 2
    return dict(y=y, chord=c, EI=EI, GJ=GJ, mu=mu, Ia=mu * r2, Sa=mu * 0.05 * c, b=c / 2 * np.cos(np.radians(0.0)), a=np.full_like(y, -0.1),
                L=float(y[-1]), mass_semispan=float(np.trapezoid(mu, y)))


def as_wing_props(bp):
    f = lambda k: (lambda yy: float(np.interp(yy, bp["y"], bp[k])))
    return {k: f(k) for k in ("EI", "GJ", "mu", "Ia", "Sa", "b", "a")}
