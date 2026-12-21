"""Wing-box bending: spanwise load from the VLM, shear/moment, skin sizing, tip deflection, V-n diagram."""
import numpy as np
from .atmos import isa, G0
from . import vlm

MATERIALS = {"Al-Li 2099": dict(rho=2630.0, E=78e9, sig=430e6), "Ti-6Al-4V": dict(rho=4430.0, E=114e9, sig=830e6), "CFRP quasi-iso": dict(rho=1580.0, E=55e9, sig=520e6)}


def spanload(aero, alpha_deg=6.0):
    P = aero.P
    r = vlm.solve(P, alpha_deg, aero.S, aero.cbar, aero.xref0)
    G = r["gamma"]
    l = r["l"]
    own = P.owner
    a = np.radians(alpha_deg)
    # lift per panel / (rho V^2) = G*l_y ; wing is surface 0
    y = P.mid[:, 1]; dL = G * l[:, 1]
    sel = own == 0
    return y[sel], dL[sel], r["CL"], r


def wing_bending(v, aero, W0, fuel_wing_kg, n_ult, mat="Al-Li 2099", w_wing=None):
    y, dL, CLtot, r = spanload(aero)
    b2 = aero.pf["b"] / 2
    # distribute total aircraft lift n*W on the wing in proportion to VLM lift
    Lw = n_ult * W0 * G0
    dLn = dL / dL.sum() * Lw * (1 - 0.14)       # ~14 % of lift carried by body/tails
    ys = np.linspace(0, b2, 120)
    sec = np.array(v["wing"]); 
    chord = np.interp(ys, np.concatenate([[0], sec[:, 0]]), np.concatenate([[sec[0, 2]], sec[:, 2]]))
    tc = np.interp(ys, np.concatenate([[0], sec[:, 0]]), np.concatenate([[sec[0, 3]], sec[:, 3]]))
    # relief: wing structure + wing fuel along span proportional to chord^2
    wgt = (w_wing + fuel_wing_kg) * G0 * n_ult
    shape = chord ** 2; shape /= np.trapezoid(shape, ys) * 2
    yy = np.abs(y)
    shear = np.zeros_like(ys); mom = np.zeros_like(ys)
    for i, s in enumerate(ys):
        mask = yy >= s
        Lout = dLn[mask].sum() / 2
        Wout = wgt * np.trapezoid(shape[ys >= s], ys[ys >= s])
        shear[i] = Lout - Wout
        arm = (yy[mask] - s)
        mom[i] = (dLn[mask] * arm).sum() / 2 - wgt * np.trapezoid(shape[ys >= s] * (ys[ys >= s] - s), ys[ys >= s])
    m = MATERIALS[mat]
    h = 0.84 * tc * chord
    w = 0.45 * chord
    ts = np.maximum(mom / (m["sig"] * w * h), 1.0e-3)           # two skins in bending
    I = 2 * w * ts * (h / 2) ** 2 + 2 * (0.5 * ts * 1.0) * h ** 3 / 12
    mass_box = 2 * m["rho"] * np.trapezoid(2 * w * ts, ys) * 1.0 * 1.0
    mass_box *= 1.55                                             # webs, ribs, stringers, fasteners, joints
    # deflection from limit load (n_ult/1.5)
    kappa = (mom / 1.5) / (m["E"] * I)
    theta = np.concatenate([[0], np.cumsum(0.5 * (kappa[1:] + kappa[:-1]) * np.diff(ys))])
    defl = np.concatenate([[0], np.cumsum(0.5 * (theta[1:] + theta[:-1]) * np.diff(ys))])
    return dict(y=ys, shear=shear, moment=mom, ts=ts, chord=chord, height=h, deflection=defl, mass_box=float(mass_box), mat=mat,
                root_moment=float(mom[0]), tip_defl=float(defl[-1]), tip_defl_frac=float(defl[-1] / b2))


def vn_diagram(v, aero, W, h=0.0):
    T, p, rho, a, _ = isa(h)
    S, c = aero.S, aero.cbar
    nmax = v["g_limit"]; nmin = -0.4 * nmax
    Vs = np.linspace(20, 600, 300)
    cl = aero.cl_max(0.6)
    npos = np.minimum(0.5 * rho * Vs ** 2 * S * cl / (W * G0), nmax)
    nneg = np.maximum(-0.5 * rho * Vs ** 2 * S * 0.8 * cl / (W * G0), nmin)
    mu = 2 * (W / S) / (rho * c * aero.cla(0.6) * G0)
    Kg = 0.88 * mu / (5.3 + mu)
    gust = lambda Ue: 1 + rho * Kg * Ue * Vs * aero.cla(0.6) / (2 * W * G0 / S) * 1.0
    return dict(V=Vs, npos=npos, nneg=nneg, gust_up=gust(15.2), gust_dn=2 - gust(15.2), Va=float(Vs[np.argmax(npos >= nmax - 1e-6)]), Kg=float(Kg))
