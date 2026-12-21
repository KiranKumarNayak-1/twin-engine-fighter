"""Indicative monostatic radar cross-section: physical optics over mesh facets with exact facet phase integral.

sigma = (k^2/pi) |sum_i (khat . n_i) I_i|^2,  I_i = integral over triangle i of exp(j 2k khat.r) dS (closed form).
Not modelled: shadowing/occlusion, edge diffraction, cavities (inlets, engine faces), antennas, coatings.
Only the relative shaping trends between variants carry meaning; absolute levels are not credible.
"""
import numpy as np


def facets(ac):
    T = []
    for p in ac.parts:
        V, F = p.mesh()
        tri = V[F]
        if p.group in ("fuselage", "nacelle", "canopy"):     # drop the flat end caps (inlet faces and nozzle exits are cavities)
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
            flat = (np.ptp(tri[:, :, 0], axis=1) < 1e-6) & (np.abs(n[:, 0]) > 0.99)
            tri = tri[~flat]
        T.append(tri)
    return np.vstack(T)


def rcs_azimuth(ac, freq=10e9, az=np.arange(0, 181, 1.0), el=0.0, sub=3):
    tri = facets(ac)
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    cr = np.cross(b - a, c - a); area = 0.5 * np.linalg.norm(cr, axis=1); n = cr / np.maximum(2 * area, 1e-12)[:, None]
    k = 2 * np.pi * freq / 3e8
    out = []
    for A in az:
        acc = 0.0
        for s in range(sub):
            ang = np.radians(A + (s - sub // 2) * 0.15); e = np.radians(el)
            kh = np.array([-np.cos(ang) * np.cos(e), np.sin(ang) * np.cos(e), np.sin(e)])
            ct = n @ kh
            ill = ct > 0
            ph = 2 * k * np.stack([tri[ill, i] @ kh for i in range(3)], axis=1)
            ph = ph + np.array([0.0, 1e-3, 2.3e-3])          # avoid exactly equal phases
            z = 1j * ph
            I = np.zeros(ph.shape[0], complex)
            for i in range(3):
                j, l = [(1, 2), (0, 2), (0, 1)][i]
                I += np.exp(z[:, i]) / ((z[:, i] - z[:, j]) * (z[:, i] - z[:, l]))
            I *= 2 * area[ill]
            acc += np.abs(np.sum(ct[ill] * I)) ** 2 * k * k / np.pi
        out.append(acc / sub)
    return az, np.array(out)


def sector_mean_dbsm(az, sig, lo, hi):
    m = (az >= lo) & (az <= hi)
    return 10 * np.log10(np.mean(sig[m]))
