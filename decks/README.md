# Solver input decks (generated, NOT run in the target programs)

These files were generated from the repository's own models. The build environment has no ANSYS, Abaqus, MATLAB or OpenFOAM,
so **none of these decks has been executed in its target solver**. Treat each as a starting template and run the acceptance
check below first; if the numbers do not match, the deck (or its orientation convention) needs fixing before you use it for anything.

| Folder | Solver | What it contains | Acceptance check |
|---|---|---|---|
| `abaqus/` | Abaqus/Standard | Equivalent-beam wing (B31), frequency extraction | first modes = values below |
| `ansys/` | ANSYS Mechanical APDL | Same beam (BEAM188), modal solve | first modes = values below (swap Iy/Iz if bending and torsion are swapped) |
| `matlab/` | MATLAB | `wing_modal.m` (same FE as `src/tef/fem.py`), `plot_results.m`, CSV beam properties | `wing_modal` frequencies = values below |
| `openfoam/` | OpenFOAM | Inviscid (Euler) `rhoCentralFoam` case with `snappyHexMesh` on the full-body STL | forces within a few tens of percent of the VLM/Mach-cut model is plausible; it is a template, not a validated CFD result |

Python (verified) equivalent: `PYTHONPATH=src python3 scripts/fem_verify.py`.

## Acceptance frequencies from the Python FEM (Hz), AlLi equivalent beam, 20 elements
- TEF-A: 10.03, 21.14, 25.26, 32.47, 44.73, 49.19
- TEF-M: 11.78, 24.53, 29.74, 37.11, 50.27, 58.06
- TEF-S: 8.91, 15.3, 22.08, 23.98, 32.71, 43.17

The beam stiffness is from the sized wing box; mass, elastic axis and inertia are ASSUMED (see `src/tef/wingprops.py`). The Abaqus and
ANSYS beams carry mass per length through rho*A but not the exact torsional inertia or the elastic-axis offset, so their torsion-dominated
modes will differ from the Python/MATLAB values; the first flapwise bending mode should agree closely (in the Python FEM, dropping the mass coupling changes it by only +0.3 / +0.3 / +0.6 % for TEF-A / M / S).
