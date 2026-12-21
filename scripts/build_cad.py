"""Build the CAD library: STEP/STL/GLB/BOM for every variant plus the web payload.
Usage: PYTHONPATH=src python3 scripts/build_cad.py [A M S] [--quick]"""
import json, os, sys, time, warnings
warnings.filterwarnings("ignore")
from tef import config, cadparts, cadexport

args = [a for a in sys.argv[1:] if not a.startswith("--")] or ["A", "M", "S"]
quick = "--quick" in sys.argv
os.makedirs("docs/cad", exist_ok=True)
os.makedirs("docs/data", exist_ok=True)
summ = {}
for code in args:
    t = time.time()
    v = config.get(code)
    lib = cadparts.Lib(v)
    lib.build()
    s, cfg, infos = cadexport.export_variant(code, lib, "docs/cad", quick=quick)
    pay = cadexport.web_payload(code, lib, v, infos)
    with open("docs/data/TEF-%s.json" % code, "w") as f:
        json.dump(pay, f, separators=(",", ":"))
    summ[code] = s
    print(code, "done in %.0f s, payload %.1f MB" % (time.time() - t, os.path.getsize("docs/data/TEF-%s.json" % code) / 1e6), flush=True)
json.dump(summ, open("data/cad_summary_%s.json" % "".join(args), "w"), indent=1)
