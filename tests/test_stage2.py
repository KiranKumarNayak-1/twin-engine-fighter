import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from tef.cfd2d import Euler2D, tfi_grid
from tef.enginecomp import Engine
from run_all import build_variant
import cfd_verify as C


def test_oblique_shock_wedge():
    M, th = 2.0, np.radians(10.0); ni, nj = 120, 60
    xb = np.linspace(0, 4, ni + 1); yb = np.where(xb > 1.0, (xb - 1.0) * np.tan(th), 0.0)
    X, Y = tfi_grid(xb, yb, 2.5, nj)
    S = Euler2D(X, Y, dict(w="in", e="out", s="wall", n="out"), (1.4, M, 0.0, 1.0)).solve_steady(1800, 0.8, 1e-9)
    xf, pw, _, _ = S.wall_pressure("s"); pl = pw[(xf > 2.2) & (xf < 3.5)].mean()
    p2 = C.p_ratio_n(M * np.sin(C.weak_beta(M, th)))
    assert abs(pl / p2 - 1) < 0.01


def test_sod_exact_solver_self_consistent():
    x = np.linspace(0, 1, 11); r, u, p = C.sod_exact(x, 0.2)
    assert abs(p[5] - 0.30313) < 2e-3 and abs(u[5] - 0.92745) < 2e-3   # textbook Sod star state


def _eng():
    X = build_variant("A"); s = X["eng"].s; m0 = X["eng"].thrust(0, 0, "mil")["m0"]
    return Engine(fpr=s["fpr"], opr=s["opr"], bpr=s["bpr"], t4=s["t4"], m0=m0), s


def test_engine_design_closure_and_energy():
    E, s = _eng(); o = E.steady(0.0, 0.0, s["t4"])
    assert o["ok"] and o["resid"] < 1e-8 and abs(o["n1"] - 1) < 1e-6 and abs(o["n2"] - 1) < 1e-6
    assert abs(o["P_hpt"] / o["P_hpc"] - 1) < 1e-8 and abs(o["P_lpt"] / o["P_fan"] - 1) < 1e-8


def test_engine_transient_reaches_steady():
    E, s = _eng(); sw = [q for q in E.lapse(0.0, 0.0, [s["t4"], 1450.0]) if q["ok"]]
    idle = sw[-1]; Fm = sw[0]["F"]
    f = lambda t: idle["T4"] + min(max(t - 0.2, 0) * 150.0, s["t4"] - idle["T4"])
    H = E.transient(0.0, 0.0, f, idle["n1"], idle["n2"], 8.0, 0.02, idle["x"][:5])
    assert abs(H[-1, 4] / Fm - 1) < 0.01 and H[:, 5].min() > 0 and H[:, 6].min() > 0
