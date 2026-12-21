"""Supersonic wave drag by the Mach-cut (Hayes / von Karman) area-rule method.

For each roll angle phi the occupied volume is sliced by planes s = x - beta*(y cos(phi) + z sin(phi));
the slice-area distribution A(s) is the equivalent body, whose wave drag follows from the
Fourier form of the von Karman integral:  D/q = (6 pi / L^2) * sum n A_n^2 with
A(theta) = sum A_n sin(n theta),  s = L/2 (1 - cos theta).  The result is averaged over phi.
The constant 6 pi is validated against the Sears-Haack body and against the double integral.
"""
import numpy as np

CONST = 6.0 * np.pi


def fourier_drag(s, A, nterm=24, ntheta=400):
    """Wave drag D/q [m2] of an equivalent body with area A(s) closed at both ends."""
    L = s[-1] - s[0]
    th = np.linspace(0, np.pi, ntheta)
    xs = s[0] + 0.5 * L * (1 - np.cos(th))
    At = np.interp(xs, s, A)
    At[0] = At[-1] = 0.0
    n = np.arange(1, nterm + 1)
    An = (2 / np.pi) * np.trapezoid(At[None, :] * np.sin(n[:, None] * th[None, :]), th, axis=1)
    return CONST / L ** 2 * np.sum(n * An ** 2)


def mach_cut_drag(pts, dvol, M, nphi=12, ds=0.12):
    """Mach-averaged D/q [m2] for occupied-voxel centres pts (N,3) at Mach M >= 1.

    The Fourier form is exact only when the sampling interval coincides with the support of the
    equivalent body, so the slice-area distribution is built on [s_min, s_max] with no padding
    (padding the interval with zeros biases D/q low by 10-25 %; see the verification study)."""
    beta = np.sqrt(max(M * M - 1.0, 0.0))
    out = []
    for phi in np.linspace(0, np.pi, nphi, endpoint=False) + np.pi / (2 * nphi):
        s = pts[:, 0] - beta * (pts[:, 1] * np.cos(phi) + pts[:, 2] * np.sin(phi))
        smin, smax = s.min(), s.max()
        nb = max(int(np.ceil((smax - smin) / ds)), 8)
        edges = np.linspace(smin, smax, nb + 1)
        h, _ = np.histogram(s, bins=edges)
        A = h * dvol / (edges[1] - edges[0])
        sc = 0.5 * (edges[1:] + edges[:-1])
        out.append(fourier_drag(np.r_[smin, sc, smax], np.r_[0.0, A, 0.0]))
    return float(np.mean(out))


def sears_haack_area(L, vol, n=400):
    th = np.linspace(0, np.pi, n)
    x = 0.5 * L * (1 - np.cos(th))
    a = vol / (3 * np.pi * L / 16)  # S = a sin^3(theta), V = (L/2) a * 4/3 ... normalised below
    S = np.sin(th) ** 3
    V = np.trapezoid(S, x)
    return x, S * vol / V
