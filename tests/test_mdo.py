import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from tef import mdo
from run_all import build_variant


def test_mdo_baseline_matches_main_chain():
    r = mdo.evaluate("A", [1, 1, 0, 1, 1]); X = build_variant("A")
    assert abs(r["MTOW"] / X["siz"]["W0"] - 1) < 1e-9 and abs(r["S"] - X["A"].S) < 1e-9


def test_mdo_trends_are_physical():
    b = mdo.evaluate("A", [1, 1, 0, 1, 1]); big = mdo.evaluate("A", [1, 1.15, 0, 1, 1]); th = mdo.evaluate("A", [1, 1, 0, 1, 1.15])
    assert big["S"] > b["S"] and big["MTOW"] > b["MTOW"]          # more wing area -> heavier
    assert th["ps_SL_M09"] > b["ps_SL_M09"]                       # more thrust -> more specific excess power


def test_mdo_saved_surrogates_are_accurate():
    for c in "AM":
        d = json.load(open(os.path.join(os.path.dirname(__file__), "..", "data", f"mdo_{c}.json")))
        assert all(d["cv"][k]["r2"] > 0.98 for k in ("MTOW", "n_sus", "Mmax_11km", "takeoff"))
        for v in d["verified"]:
            assert abs(v["surrogate"]["MTOW"] / v["full"]["MTOW"] - 1) < 0.01
