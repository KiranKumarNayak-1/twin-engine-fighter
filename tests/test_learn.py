import os, sys, json, subprocess
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import cfd_verify as C
ROOT = os.path.join(os.path.dirname(__file__), "..")


def js(expr):
    code = f"const L=require('{ROOT}/docs/learn_core.js');console.log(JSON.stringify({expr}))"
    return json.loads(subprocess.check_output(["node", "-e", code]))


def test_isa_standard_points():
    a = js("[L.isa(0),L.isa(11000),L.isa(15000)]")
    assert abs(a[0]["p"] - 101325) < 1 and abs(a[1]["T"] - 216.65) < 1e-9
    assert abs(a[1]["p"] / 22632 - 1) < 2e-3 and abs(a[2]["p"] / 12045 - 1) < 3e-3     # standard-atmosphere tables


def test_oblique_matches_verified_python_solver():
    for M, th in ((2.0, 10.0), (1.5, 8.0), (3.0, 15.0)):
        r = js(f"L.oblique({M},{th})"); b = C.weak_beta(M, np.radians(th))
        assert abs(r["beta"] - np.degrees(b)) < 1e-3 and abs(r["p"] / C.p_ratio_n(M * np.sin(b)) - 1) < 1e-6


def test_normal_shock_textbook():
    r = js("L.normalShock(2)")              # M1 = 2: M2 = 0.5774, p2/p1 = 4.5, rho2/rho1 = 2.667, p02/p01 = 0.7209
    assert abs(r["M2"] - 0.57735) < 1e-4 and abs(r["p"] - 4.5) < 1e-9 and abs(r["rho"] - 8 / 3) < 1e-9 and abs(r["p0"] - 0.72087) < 1e-4


def test_diamond_matches_python_exact():
    for M in (1.5, 2.0, 2.5):
        r = js(f"L.diamondWaveDrag({M},0.06)"); ex = C.diamond_exact(M, 0.06)[0]
        assert abs(r["cd"] / ex - 1) < 1e-6


def test_sears_haack_two_forms_agree():
    V, l = 12.0, 18.0; Amax = V * 16 / (3 * np.pi * l)           # V = 3 pi Amax l / 16
    r = js(f"[L.sears({V},{l}),L.searsA({Amax},{l})]"); assert abs(r[0] / r[1] - 1) < 1e-12


def test_turbojet_ideal_hand_check_and_perf_energy():
    r = js("L.turbojet(0,0,10,1400)")          # hand calculation in the page text: about 900 N s/kg, TSFC about 0.08 kg/N/h
    assert 880 < r["Fm"] < 960 and 0.07 < r["tsfc"] < 0.09
    p = js("L.perf({WS:3500,TW:1.0,CD0:0.02,K:0.12,CLmax:1.6,M:0.9,h:5000})")
    assert p["Ps"] != 0 and p["nSustained"] > 1 and p["radius"] > 0
