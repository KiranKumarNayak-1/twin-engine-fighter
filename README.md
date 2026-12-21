# Twin-Engine Fighter Family: conceptual design of three supersonic fighters

Three **original** twin-engine, Sukhoi-class concepts designed in one Python toolchain (not copies of any real aircraft, no manufacturer data):

| | TEF-A | TEF-M | TEF-S |
|---|---|---|---|
| Role | air superiority | multirole strike | stealth-shaped |
| MTOW | 23.5 t | 38.4 t | 28.6 t |
| Max Mach, 11 km | 2.22 | 1.80 (with stores) | 2.40 |
| T/W (SLS, AB) | 1.03 | 0.73 | 1.08 |
| Sustained turn M0.9, 5 km | 7.5 g | 4.8 g | 7.4 g |

Everything is generated from a 3-D description: lofted fuselage and nacelles, sectioned wing and tails.

## CAD, options and assembly animation
- `docs/cad/TEF-{A,M,S}/`: named, coloured **assembly STEP**, assembly **GLB/STL**, **full-body fused OML STEP/STL**, `BOM_default_configuration.csv`, `parts/` (every part as STEP + STL) and `options/<slot>/<option>/` (every alternative part set as STEP).
- 11 option slots per aircraft: radome, antenna, canopy/cockpit, nozzle, inlet ramps, wingtip, fin tip, tail cone, trailing-edge layout, landing gear, weapon load-out (plus a colour finish in the viewer).
- `docs/assembly.html`: 3-D studio with option selectors, parts tree, 9-stage assembly animation, exploded view, section cut, x-ray, click-for-part-data, configuration STL and BOM export.
- Rebuild: `PYTHONPATH=src python3 scripts/build_cad.py A M S` (about 3 min; needs `pip install cadquery trimesh`).

## What is computed
- **Aerodynamics**: vortex-lattice lift and Trefftz-plane induced drag; component friction and form drag; **area-rule wave drag by Mach cuts** (verified against the Sears-Haack body: +5.2 / +2.8 / +0.3 % at M 1.0 / 1.4 / 2.0 on the production grid); Polhamus vortex lift.
- **Propulsion**: mixed-flow afterburning turbofan cycle, inlet shock model (oblique shocks, MIL-E-5008B).
- **Sizing**: Raymer-type weights, mission and constraint analysis, centre of gravity and inertia.
- **Performance**: Ps envelopes, turn rate, V-n, take-off and landing.
- **Stability**: linear longitudinal and lateral modes, relaxed static margin, LQR fly-by-wire loop.
- **Structure**: wing-box bending and deflection from the VLM load.
- **Signature**: indicative physical-optics radar cross-section (no cavities, no occlusion).

## Run
```
pip install numpy scipy matplotlib
PYTHONPATH=src python3 scripts/run_all.py      # data/results.json + figures/
python3 scripts/make_macros.py                 # paper numbers
PYTHONPATH=src python3 scripts/build_web.py    # docs/analysis.html (3-D analysis view)
PYTHONPATH=src python3 -m pytest -q tests      # 37 tests
```
### Research study (V&V and UQ)
```
PYTHONPATH=src python3 scripts/validate.py          # data/validation.json, figures/research/val_*
PYTHONPATH=src python3 scripts/uq.py 600 A M S      # Latin-hypercube Monte Carlo (about 2 min per aircraft)
PYTHONPATH=src python3 scripts/uq_analyze.py        # data/uq_summary.json, figures/research/uq_*
PYTHONPATH=src python3 scripts/make_research_tex.py # paper/research_numbers.tex + tables
cd paper && pdflatex research.tex && pdflatex research.tex
python3 scripts/build_portal.py                     # docs/index.html (research portal)
```
Paper: `docs/paper.pdf` (source `paper/research.tex`). Research portal: `docs/index.html`; analysis view: `docs/analysis.html`; CAD studio: `docs/assembly.html` (GitHub Pages: branch `main`, folder `/docs`).
The older design report `paper/main.tex` predates the wave-drag fix and is superseded by the research paper.


### Dynamics, solvers, optimization and learning hub
```
PYTHONPATH=src python3 scripts/sixdof_verify.py     # 6-DOF flight simulation checks      -> data/sixdof.json
PYTHONPATH=src python3 scripts/fem_verify.py        # wing FEM, divergence and flutter    -> data/fem_verification.json
PYTHONPATH=src python3 scripts/export_decks.py      # Abaqus / ANSYS / MATLAB / OpenFOAM decks in decks/
PYTHONPATH=src python3 scripts/cfd_verify.py        # 2-D Euler CFD vs exact solutions (about 20 min; run in background)
PYTHONPATH=src python3 scripts/cfd_thickness.py     # CFD thickness scaling vs the design model's wave drag
PYTHONPATH=src python3 scripts/engine_verify.py     # component-level engine: design, lapse, transient
PYTHONPATH=src python3 scripts/mdo_doe.py A 60      # design of experiments (resumable); repeat for M
PYTHONPATH=src python3 scripts/mdo_analyze.py A     # surrogates, Pareto front, full-model verification
python3 scripts/build_parts_db.py                   # docs/parts.html (searchable parts database)
python3 scripts/build_learn.py                      # docs/learn.html (learning hub; maths in docs/learn_core.js)
```
New modules in `src/tef/`: `sixdof.py` (6-DOF), `fem.py` and `flutter.py` (wing FEM, p-k flutter), `cfd2d.py` (2-D Euler finite-volume solver, numba), `enginecomp.py` (component-level engine), `mdo.py` (shared-variable design study), `materials.py`, `wingprops.py`.
Pages in `docs/`: `learn.html` (learning hub with six interactive labs), `parts.html` (every part: name, function, material, mass), `assembly.html` (CAD studio with airfield scene, afterburner plume, cinematic assembly camera).
Needs `pip install numba scikit-learn` in addition to the packages above. The Abaqus, ANSYS, MATLAB and OpenFOAM decks have not been run in those programs.
CAD exports live in `docs/cad/` so GitHub Pages can serve them; `docs/downloads.html` lists every file with a download link. Regenerate with `scripts/build_cad.py`.

## Honesty
These are screening-level models with assumed inputs; see `docs/ASSUMPTIONS.md`. They compare configurations; they do not predict a real aircraft. The radar model in particular does not show that TEF-S is stealthy.

## Project assistant

`docs/assistant.html` is a chat-style helper that runs fully in the browser (no server, no AI model). It answers from the project's own files (`docs/assistant_kb.json`, built by `scripts/build_assistant.py`, and `docs/data/parts_db.json`) and runs the same tested calculators as the learning hub: atmosphere, normal and oblique shocks, expansion fans, diamond-airfoil wave drag, ideal turbojet, Sears-Haack, Breguet range, unit conversions and arithmetic. If it cannot find an answer it says so. Tests: `tests/test_assistant.py` (needs Node).
