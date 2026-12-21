import numpy as np, pytest
from tef.fem import Wing, uniform_props
from tef.flutter import Flutter

EI, GJ, MU, IA, L = 9.77e6, 0.99e6, 35.71, 8.64, 6.096


def goland():
    c = 1.8288
    return Wing(L, uniform_props(EI, GJ, MU, IA, MU * 0.10 * c, c / 2, -0.34), 24)


def test_cantilever_frequencies_match_closed_form():
    W = Wing(L, uniform_props(EI, GJ, MU, IA, 0.0, 0.9, -0.3), 24); om, _ = W.modes(2)
    assert om[0] == pytest.approx(1.8751 ** 2 * np.sqrt(EI / (MU * L ** 4)), rel=1e-3)
    assert om[1] == pytest.approx(np.pi / 2 * np.sqrt(GJ / (IA * L ** 2)), rel=1e-3)


def test_tip_static_deflection_exact():
    W = Wing(L, uniform_props(EI, GJ, MU, IA, 0.0, 0.9, -0.3), 12)
    assert W.static_tip(1000.0) == pytest.approx(1000 * L ** 3 / (3 * EI), rel=1e-6)


def test_divergence_speed_matches_closed_form():
    b, a, rho = 0.9144, -0.34, 1.225
    ana = np.pi / (2 * L) * np.sqrt(GJ / (2 * np.pi * rho * b * b * (a + 0.5)))
    assert Flutter(goland(), rho, 6).divergence_speed() == pytest.approx(ana, rel=2e-3)


def test_goland_flutter_speed_in_published_range():
    """Goland-wing strip-theory flutter is commonly quoted near 137 m/s and 70 rad/s (primary source not retrieved in this build)."""
    r = Flutter(goland(), 1.225, 6).flutter_speed(40.0, 250.0, 2.0)
    assert 130 < r["V"] < 145 and 65 < r["omega"] < 75


def test_sixdof_freefall_and_trim():
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
    from run_all import build_variant
    from tef import sixdof
    from tef.atmos import G0
    X = build_variant("A"); S = sixdof.Sim(X)
    x, info = S.trim(0.9, 5000.0)
    assert info["ok"] and info["resid"] < 1e-6
    S.coefficients = lambda *a, **k: (0.0,) * 6
    S.thrust = lambda *a, **k: (0.0, 0.0)
    z = np.zeros(18); z[0] = 100.0; z[6] = 1.0; z[12] = 5000.0; z[13] = S.m0
    H = S.run(z, lambda t, x: (0, 0, 0, 0), 3.0, 0.01)
    assert H[-1, 13] == pytest.approx(5000.0 - 0.5 * G0 * 9.0, abs=1e-6)
