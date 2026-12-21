"""Node-based tests for the project assistant engine (docs/assistant_core.js)."""
import json, os, subprocess, shutil, pytest
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

def ask(*qs):
    js = ("const fs=require('fs');const A=require(%r);const kb=JSON.parse(fs.readFileSync(%r));const parts=JSON.parse(fs.readFileSync(%r));"
          "const ctx={kb,parts,ix:A.index(kb)};console.log(JSON.stringify(process.argv.slice(1).map(q=>A.answer(q,ctx))))") % (
        R + "/docs/assistant_core.js", R + "/docs/assistant_kb.json", R + "/docs/data/parts_db.json")
    out = subprocess.run(["node", "-e", js, "--", *qs], capture_output=True, text=True, check=True).stdout
    return json.loads(out)

def test_calculators():
    r = ask("oblique shock mach 2 wedge 10 degrees", "isa at 11 km", "calculate 2*(3+4)^2", "convert 500 kt to m/s", "normal shock mach 2")
    assert "39.31" in r[0]["text"]
    assert "216.65" in r[1]["text"]
    assert r[2]["text"].endswith("= 98")
    assert "257.222" in r[3]["text"]
    assert "0.5774" in r[4]["text"] and "4.5" in r[4]["text"]  # M2 and p2/p1 = 4.5

def test_no_code_execution():
    r = ask("calculate process.exit(1)", "calculate 1/0")
    assert all(x["type"] != "calc" for x in r)

def test_parts_and_metrics():
    db = json.load(open(R + "/docs/data/parts_db.json"))
    r = ask("material of forward fuselage in TEF-A", "heaviest parts of TEF-S", "max mach of tef-m", "how many parts in TEF-M")
    assert "Al-Li" in r[0]["text"]
    assert r[1]["text"].count("\n") == 5
    assert "TEF-M" in r[2]["text"] and "TEF-A" not in r[2]["text"]
    assert str(sum(1 for p in db["variants"]["M"]["parts"] if p["default"])) in r[3]["text"]

def test_knowledge_and_honest_fallback():
    r = ask("why was the wave drag low", "what is the weather in delhi", "how do I upload to github")
    assert r[0]["type"] == "kb" and "padd" in r[0]["text"].lower()
    assert r[1]["type"] == "none"
    assert r[2]["type"] == "kb" and "git" in r[2]["text"]
