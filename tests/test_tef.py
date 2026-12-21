import os, sys
import numpy as np
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from tef import atmos, wavedrag, vlm, engine, rcs, config
from tef.geometry import Surface, Loft, Aircraft

@pytest.fixture(scope="module")
def A():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
    from run_all import build_variant
    return build_variant("A")


def test_isa():
    T, p, rho, a, mu = atmos.isa(0.0); assert abs(T - 288.15) < 1e-6 and abs(rho - 1.225) < 2e-3 and abs(a - 340.3) < 0.2
    T, p, rho, a, mu = atmos.isa(11000.0); assert abs(T - 216.65) < 1e-6 and abs(p - 22632) < 30


def test_sears_haack_wave_drag():
    L, V = 10.0, 3.0
    x, S = wavedrag.sears_haack_area(L, V)
    assert abs(wavedrag.fourier_drag(x, S) - 128 * V ** 2 / (np.pi * L ** 4)) / (128 * V ** 2 / (np.pi * L ** 4)) < 0.02


def test_vlm_rectangular_wing():
    w = Surface("w", (0, 0, 0), (0, 1, 0), [(0, 0, 1, .1), (4, 0, 1, .1)])
    P = vlm.build([w], nch=6, nsp=20)
    r1, r2 = vlm.solve(P, 2, 8.0, 1, 0.25), vlm.solve(P, 4, 8.0, 1, 0.25)
    cla = (r2["CL"] - r1["CL"]) / np.radians(2)
    assert abs(cla - 2 * np.pi * 8 / (2 + np.sqrt(4 + 64))) / cla < 0.08
    e = r2["CL"] ** 2 / (np.pi * 8 * r2["CDi"]); assert 0.9 < e < 1.03


def test_oblique_shock_and_inlet():
    M2, pr, b = engine.oblique(2.0, np.radians(10.0))
    assert abs(pr - 0.9846) < 1e-3 and abs(np.degrees(b) - 39.3) < 0.2
    assert engine.ramp_inlet(2.0) > float(engine.ram_recovery(2.0))


def test_engine(A):
    e = A["eng"]
    assert abs(e.thrust(0, 0, "ab")["F"] / e.inst - A["v"]["engine"]["thrust_ab"]) / A["v"]["engine"]["thrust_ab"] < 0.01
    f = [e.thrust(0.6, 5000.0, t)["F"] for t in (0.2, 0.5, 0.8, 1.0)]
    assert all(np.diff(f) > 0)
    assert e.thrust(0.9, 0, "ab")["F"] > e.thrust(0.9, 0, "mil")["F"]


def test_po_rcs_sphere():
    rows = [(1 - np.cos(t), 0, 0, max(np.sin(t), 1e-3), max(np.sin(t), 1e-3), 2) for t in np.linspace(0, np.pi, 80)]
    ac = Aircraft([Loft("s", rows, ring=64)])
    az, s = rcs.rcs_azimuth(ac, freq=3e9, az=np.array([0.0, 60.0]))
    assert np.all(np.abs(s - np.pi) < 0.35)


def test_geometry(A):
    assert A["A"].volume > 40 and 200 < A["A"].swet < 500


def test_sizing(A):
    s = A["siz"]
    assert 0.4 < s["empty"] / s["W0"] < 0.65 and s["iterations"] < 40 and 18e3 < s["W0"] < 32e3


def test_performance(A):
    P, W = A["P"], 0.85 * A["siz"]["W0"]
    assert 1.8 < P.max_mach(W, 11000.0) < 2.6
    assert 4.0 < P.n_sustained(W, 0.9, 5000.0) < 9.0


def test_stability(A):
    st = A["stab"]; L = st.derivs(0.9, 5000.0)
    fb = st.fbw(L)
    assert np.any(fb["open"].real > 0) and np.all(fb["closed"].real < 0)
    assert st.static_margin(0.9) < 0 < st.static_margin(2.0)
    ev = np.linalg.eigvals(st.lat_ss(L)); assert np.sum(ev.real > 0.5) == 0


def _sears_haack_voxels(L=12.0, rmax=0.55, dx=0.1):
    xs = np.arange(dx / 2, L, dx); ys = np.arange(-1.5 * rmax, 1.5 * rmax, dx) + dx / 2
    Y, Z = np.meshgrid(ys, ys, indexing="ij"); pts = []
    for x in xs:
        r = rmax * (4 * (x / L) * (1 - x / L)) ** 0.75
        m = Y ** 2 + Z ** 2 <= r * r
        pts.append(np.c_[np.full(m.sum(), x), Y[m], Z[m]])
    return np.vstack(pts), dx ** 3, 3 * np.pi ** 2 * L * rmax ** 2 / 16


@pytest.mark.parametrize("M,tol", [(1.0, 0.08), (1.4, 0.06), (2.0, 0.06)])
def test_voxel_wave_drag_matches_sears_haack(M, tol):
    """Regression guard: slice-area zero-padding once biased wave drag 11-17 % low (see paper, Sec. V&V)."""
    L = 12.0
    pts, dv, V = _sears_haack_voxels(L=L)
    exact = 128 * V ** 2 / (np.pi * L ** 4)
    err = wavedrag.mach_cut_drag(pts, dv, M) / exact - 1
    assert abs(err) < tol, err


def test_wave_drag_area_rule_invariance():
    """Equal-area elliptic and circular bodies must give nearly the same wave drag."""
    L, rmax, dx = 12.0, 0.55, 0.1
    pc, dv, _ = _sears_haack_voxels(L, rmax, dx)
    xs = np.arange(dx / 2, L, dx); ys = np.arange(-2.5 * rmax, 2.5 * rmax, dx) + dx / 2
    Y, Z = np.meshgrid(ys, ys, indexing="ij"); pe = []
    for x in xs:
        r = rmax * (4 * (x / L) * (1 - x / L)) ** 0.75
        a, b = r * 1.5, r / 1.5
        m = (Y / max(a, 1e-9)) ** 2 + (Z / max(b, 1e-9)) ** 2 <= 1
        pe.append(np.c_[np.full(m.sum(), x), Y[m], Z[m]])
    pe = np.vstack(pe)
    assert abs(wavedrag.mach_cut_drag(pe, dv, 1.4) / wavedrag.mach_cut_drag(pc, dv, 1.4) - 1) < 0.03
