#!/usr/bin/env python3
"""Generate solver input decks from the models: Abaqus (.inp), ANSYS APDL (.mac), MATLAB (.m + CSV), OpenFOAM case.

STATUS: written from the repository's own models; the Abaqus, ANSYS, MATLAB and OpenFOAM files have NOT been run in those
programs (no licences / installs in the build environment). Each deck lists an acceptance number from the Python FEM
(tef.fem, verified against closed-form solutions) so a user can check the deck in the target solver."""
import json, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src")); sys.path.insert(0, os.path.join(ROOT, "scripts"))
from run_all import build_variant
from tef import wingprops, fem, materials
from tef.atmos import isa
OUT = os.path.join(ROOT, "decks")
NEL = 20


def sections(bp, mat):
    m = materials.MATERIALS[mat]; G = materials.shear_modulus(m)
    ye = np.linspace(0, bp["L"], NEL + 1); ym = 0.5 * (ye[1:] + ye[:-1])
    g = lambda k: np.interp(ym, bp["y"], bp[k])
    EI, GJ, mu, c = g("EI"), g("GJ"), g("mu"), g("chord")
    A = 0.45 * c * 0.06 * 0 + mu / m["rho"]            # equivalent area so that rho*A = mass per length
    I11 = EI / m["E"]; J = GJ / G
    I22 = 20.0 * I11                                   # chordwise inertia: stiff (ASSUMED), not part of the verified model
    return ye, ym, A, I11, I22, J, mu


def abaqus(code, bp, mat="AlLi"):
    m = materials.MATERIALS[mat]; G = materials.shear_modulus(m)
    ye, ym, A, I11, I22, J, mu = sections(bp, mat)
    L = ["** TEF-%s equivalent-beam wing, modal analysis. GENERATED, NOT RUN IN ABAQUS." % code,
         "** Straight cantilever along y, flapwise bending about the chordwise axis (n1 = x). Mass per length enforced via rho*A.",
         "** Acceptance: first four frequencies should match tef.fem (see decks/README.md).",
         "*HEADING", "TEF-%s wing beam modal" % code, "*NODE"]
    for i, y in enumerate(ye): L.append("%d, 0., %.6f, 0." % (i + 1, y))
    L.append("*ELEMENT, TYPE=B31, ELSET=WING")
    for e in range(NEL): L.append("%d, %d, %d" % (e + 1, e + 1, e + 2))
    for e in range(NEL):
        L += ["*ELSET, ELSET=E%d" % (e + 1), "%d" % (e + 1),
              "*MATERIAL, NAME=M%d" % (e + 1), "*ELASTIC", "%.6e, %.4f" % (m["E"], m["nu"]), "*DENSITY", "%.4f" % m["rho"],
              "*BEAM GENERAL SECTION, ELSET=E%d, SECTION=GENERAL, MATERIAL=M%d" % (e + 1, e + 1),
              "%.6e, %.6e, 0., %.6e, %.6e" % (A[e], I11[e], I22[e], J[e]), "1., 0., 0.", "%.6e, %.6e" % (m["E"], G)]
    L += ["*BOUNDARY", "1, 1, 6", "*STEP", "*FREQUENCY, EIGENSOLVER=LANCZOS", "6,", "*END STEP"]
    open(os.path.join(OUT, "abaqus", "TEF-%s_wing_modal.inp" % code), "w").write("\n".join(L) + "\n")


def ansys(code, bp, mat="AlLi"):
    m = materials.MATERIALS[mat]; G = materials.shear_modulus(m)
    ye, ym, A, I11, I22, J, mu = sections(bp, mat)
    L = ["! TEF-%s equivalent-beam wing, modal analysis (BEAM188). GENERATED, NOT RUN IN ANSYS." % code,
         "! Beam along y; orientation node along x. If the first mode is torsion rather than flapwise bending, swap Iy and Iz.",
         "/PREP7", "ET,1,BEAM188"]
    for e in range(NEL):
        L += ["MP,EX,%d,%.6e" % (e + 1, m["E"]), "MP,PRXY,%d,%.4f" % (e + 1, m["nu"]), "MP,DENS,%d,%.4f" % (e + 1, m["rho"]),
              "SECTYPE,%d,BEAM,ASEC" % (e + 1),
              "SECDATA,%.6e,%.6e,%.6e,0,0,%.6e,0,0,1,1,0,0" % (A[e], I11[e], I22[e], J[e])]
    for i, y in enumerate(ye): L.append("N,%d,0,%.6f,0" % (i + 1, y))
    L.append("N,%d,1,0,0" % (NEL + 2))
    for e in range(NEL):
        L += ["MAT,%d" % (e + 1), "SECNUM,%d" % (e + 1), "TYPE,1", "E,%d,%d,%d" % (e + 1, e + 2, NEL + 2)]
    L += ["D,1,ALL,0", "FINISH", "/SOLU", "ANTYPE,MODAL", "MODOPT,LANB,6", "MXPAND,6", "SOLVE", "FINISH", "/POST1", "SET,LIST"]
    open(os.path.join(OUT, "ansys", "TEF-%s_wing_modal.mac" % code), "w").write("\n".join(L) + "\n")


def matlab(code, bp):
    np.savetxt(os.path.join(OUT, "matlab", "beam_props_TEF-%s.csv" % code),
               np.c_[bp["y"], bp["chord"], bp["EI"], bp["GJ"], bp["mu"], bp["Ia"], bp["Sa"]], delimiter=",",
               header="y_m,chord_m,EI_Nm2,GJ_Nm2,mu_kgpm,Ia_kgm,Sa_kgm", comments="")


MATLAB_M = r"""% wing_modal.m  -  cantilever beam FE (bending + torsion with mass coupling), same formulation as src/tef/fem.py.
% GENERATED, NOT RUN IN MATLAB. Usage: wing_modal('beam_props_TEF-A.csv', 20)
% Acceptance: the first frequencies in Hz must match decks/README.md (computed by the Python model).
function f = wing_modal(csvfile, nel)
  T = readmatrix(csvfile);  y = T(:,1);  L = y(end);
  prop = @(col, yy) interp1(y, T(:,col), yy);
  ye = linspace(0, L, nel+1);  nd = 3*(nel+1);  K = zeros(nd);  M = zeros(nd);
  gp = [-sqrt(3/5) 0 sqrt(3/5)];  gw = [5/9 8/9 5/9];
  for e = 1:nel
    y0 = ye(e); y1 = ye(e+1); le = y1 - y0; ke = zeros(6); me = zeros(6);
    for g = 1:3
      xi = 0.5*(gp(g)+1); yy = y0 + xi*le; w = 0.5*gw(g)*le;
      N  = [1-3*xi^2+2*xi^3, le*(xi-2*xi^2+xi^3), 3*xi^2-2*xi^3, le*(-xi^2+xi^3)];
      d2 = [-6+12*xi, le*(-4+6*xi), 6-12*xi, le*(-2+6*xi)] / le^2;
      Nt = [1-xi, xi];  dNt = [-1 1]/le;
      EI = prop(3,yy); GJ = prop(4,yy); mu = prop(5,yy); Ia = prop(6,yy); Sa = prop(7,yy);
      iw = [1 2 4 5]; it = [3 6];
      ke(iw,iw) = ke(iw,iw) + w*EI*(d2'*d2);   ke(it,it) = ke(it,it) + w*GJ*(dNt'*dNt);
      me(iw,iw) = me(iw,iw) + w*mu*(N'*N);     me(it,it) = me(it,it) + w*Ia*(Nt'*Nt);
      C = -w*Sa*(N'*Nt);  me(iw,it) = me(iw,it) + C;  me(it,iw) = me(it,iw) + C';
    end
    s = 3*(e-1)+(1:6);  K(s,s) = K(s,s) + ke;  M(s,s) = M(s,s) + me;
  end
  free = 4:nd;  lam = sort(real(eig(K(free,free), M(free,free))));
  f = sqrt(lam(1:6)) / (2*pi);
end
"""

PLOT_M = r"""% plot_results.m - bar chart of nominal results for the three concepts from data/results.json. GENERATED, NOT RUN IN MATLAB.
R = jsondecode(fileread('../../data/results.json'));
codes = {'A','M','S'};
mm = cellfun(@(c) R.(c).Mmax_11km, codes);  mt = cellfun(@(c) R.(c).MTOW/1000, codes);
subplot(1,2,1); bar(mm); set(gca,'XTickLabel',codes); ylabel('Max Mach at 11 km'); grid on
subplot(1,2,2); bar(mt); set(gca,'XTickLabel',codes); ylabel('MTOW [t]'); grid on
"""


def openfoam(code, X, M=0.9, h=5000.0):
    T, p, rho, a, _ = isa(h); V = M * float(a); T = float(T); p = float(p)
    d = os.path.join(OUT, "openfoam", "TEF-%s_M%s_euler" % (code, str(M).replace(".", "p")))
    for s in ("0", "constant", "system"): os.makedirs(os.path.join(d, s), exist_ok=True)
    W = lambda path, txt: open(os.path.join(d, path), "w").write(txt)
    hdr = lambda cls, obj, loc="": 'FoamFile\n{\n    version 2.0;\n    format ascii;\n    class %s;\n%s    object %s;\n}\n\n' % (cls, ('    location "%s";\n' % loc) if loc else "", obj)
    L = X["v"]["length"]; span = X["A"].pf["b"]
    xmin, xmax, ymax, zmax = -2 * L, 4 * L, 3 * span, 3 * span
    W("system/blockMeshDict", hdr("dictionary", "blockMeshDict") + """scale 1;
vertices ( (%g %g %g) (%g %g %g) (%g %g %g) (%g %g %g) (%g %g %g) (%g %g %g) (%g %g %g) (%g %g %g) );
blocks ( hex (0 1 2 3 4 5 6 7) (60 30 30) simpleGrading (1 1 1) );
edges ();
boundary
(
    inlet  { type patch; faces ((0 4 7 3)); }
    outlet { type patch; faces ((1 2 6 5)); }
    farfield { type patch; faces ((0 1 5 4) (3 7 6 2) (0 3 2 1) (4 5 6 7)); }
);
""" % (xmin, -ymax, -zmax, xmax, -ymax, -zmax, xmax, ymax, -zmax, xmin, ymax, -zmax, xmin, -ymax, zmax, xmax, -ymax, zmax, xmax, ymax, zmax, xmin, ymax, zmax))
    W("system/controlDict", hdr("dictionary", "controlDict") + """application rhoCentralFoam;
startFrom startTime; startTime 0; stopAt endTime; endTime 0.05;
deltaT 1e-6; writeControl adjustableRunTime; writeInterval 0.005;
adjustTimeStep yes; maxCo 0.2; maxDeltaT 1;
writeFormat ascii; timeFormat general; timePrecision 6;
functions
{
    forces
    {
        type forces; libs (forces); patches (aircraft); rho rhoInf; rhoInf %.4f; CofR (%g 0 0);
        writeControl timeStep; writeInterval 20;
    }
}
""" % (float(rho), 0.5 * L))
    W("system/fvSchemes", hdr("dictionary", "fvSchemes") + """fluxScheme Kurganov;
ddtSchemes { default Euler; }
gradSchemes { default Gauss linear; limited cellLimited Gauss linear 1; }
divSchemes { default none; div(tauMC) Gauss linear; }
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; reconstruct(rho) vanLeer; reconstruct(U) vanLeerV; reconstruct(T) vanLeer; }
snGradSchemes { default corrected; }
""")
    W("system/fvSolution", hdr("dictionary", "fvSolution") + """solvers
{
    "(rho|rhoU|rhoE)" { solver diagonal; }
    U { solver smoothSolver; smoother GaussSeidel; nSweeps 2; tolerance 1e-09; relTol 0.01; }
    "(e|h)" { $U; tolerance 1e-10; relTol 0; }
}
PIMPLE { nOuterCorrectors 1; }
""")
    W("system/snappyHexMeshDict", hdr("dictionary", "snappyHexMeshDict") + """castellatedMesh true; snap true; addLayers false;
geometry { aircraft.stl { type triSurfaceMesh; name aircraft; } }
castellatedMeshControls
{
    maxLocalCells 4000000; maxGlobalCells 8000000; minRefinementCells 10; nCellsBetweenLevels 3;
    features ();
    refinementSurfaces { aircraft { level (3 4); patchInfo { type wall; } } }
    resolveFeatureAngle 30;
    refinementRegions {}
    locationInMesh (%g %g %g);
    allowFreeStandingZoneFaces true;
}
snapControls { nSmoothPatch 3; tolerance 2.0; nSolveIter 30; nRelaxIter 5; }
addLayersControls { layers {} relativeSizes true; expansionRatio 1.2; finalLayerThickness 0.3; minThickness 0.1; }
meshQualityControls { maxNonOrtho 65; maxBoundarySkewness 20; maxInternalSkewness 4; maxConcave 80; minVol 1e-13; minTetQuality 1e-15; minArea -1; minTwist 0.02; minDeterminant 0.001; minFaceWeight 0.05; minVolRatio 0.01; minTriangleTwist -1; nSmoothScale 4; errorReduction 0.75; }
mergeTolerance 1e-6;
""" % (xmin * 0.9, 0.0, zmax * 0.9))
    W("constant/thermophysicalProperties", hdr("dictionary", "thermophysicalProperties") + """thermoType { type hePsiThermo; mixture pureMixture; transport const; thermo eConst; equationOfState perfectGas; specie specie; energy sensibleInternalEnergy; }
mixture { specie { molWeight 28.96; } thermodynamics { Cv 718; Hf 0; } transport { mu 0; Pr 1; } }
""")
    W("constant/momentumTransport", hdr("dictionary", "momentumTransport") + "simulationType laminar;\n")
    W("0/U", hdr("volVectorField", "U") + "dimensions [0 1 -1 0 0 0 0];\ninternalField uniform (%.3f 0 0);\nboundaryField\n{\n    inlet { type fixedValue; value uniform (%.3f 0 0); }\n    outlet { type zeroGradient; }\n    farfield { type zeroGradient; }\n    aircraft { type slip; }\n}\n" % (V, V))
    W("0/p", hdr("volScalarField", "p") + "dimensions [1 -1 -2 0 0 0 0];\ninternalField uniform %.2f;\nboundaryField\n{\n    inlet { type fixedValue; value uniform %.2f; }\n    outlet { type zeroGradient; }\n    farfield { type zeroGradient; }\n    aircraft { type zeroGradient; }\n}\n" % (p, p))
    W("0/T", hdr("volScalarField", "T") + "dimensions [0 0 0 1 0 0 0];\ninternalField uniform %.3f;\nboundaryField\n{\n    inlet { type fixedValue; value uniform %.3f; }\n    outlet { type zeroGradient; }\n    farfield { type zeroGradient; }\n    aircraft { type zeroGradient; }\n}\n" % (T, T))
    W("Allrun", """#!/bin/sh
# TEF-%s external-flow Euler case (rhoCentralFoam). GENERATED, NOT RUN. Needs OpenFOAM (v2306+ or .org v10+).
# The aircraft STL is in millimetres with x aft; place it in constant/triSurface/aircraft.stl in metres:
#   surfaceTransformPoints -scale '(0.001 0.001 0.001)' docs/cad/TEF-%s/TEF-%s_full_body_OML.stl constant/triSurface/aircraft.stl
# Free stream: M = %.2f at %.0f km  (V = %.1f m/s, T = %.2f K, p = %.0f Pa).  Flow along +x (nose at x = 0).
# For angle of attack, rotate the STL (surfaceTransformPoints -rollPitchYaw) rather than the free stream.
blockMesh && snappyHexMesh -overwrite && rhoCentralFoam
""" % (code, code, code, M, h / 1000, V, T, p))
    os.chmod(os.path.join(d, "Allrun"), 0o755)


README = """# Solver input decks (generated, NOT run in the target programs)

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
%s

The beam stiffness is from the sized wing box; mass, elastic axis and inertia are ASSUMED (see `src/tef/wingprops.py`). The Abaqus and
ANSYS beams carry mass per length through rho*A but not the exact torsional inertia or the elastic-axis offset, so their torsion-dominated
modes will differ from the Python/MATLAB values; the first flapwise bending mode should agree closely (in the Python FEM, dropping the mass coupling changes it by only +0.3 / +0.3 / +0.6 % for TEF-A / M / S).
"""


def main():
    for s in ("abaqus", "ansys", "matlab", "openfoam"): os.makedirs(os.path.join(OUT, s), exist_ok=True)
    freqs = {}
    for c in "AMS":
        X = build_variant(c); bp = wingprops.beam_props(X)
        W = fem.Wing(bp["L"], wingprops.as_wing_props(bp), NEL); om, _ = W.modes(6)
        freqs[c] = [round(float(x) / 2 / np.pi, 2) for x in om]
        abaqus(c, bp); ansys(c, bp); matlab(c, bp); openfoam(c, X)
    open(os.path.join(OUT, "matlab", "wing_modal.m"), "w").write(MATLAB_M)
    open(os.path.join(OUT, "matlab", "plot_results.m"), "w").write(PLOT_M)
    tab = "\n".join("- TEF-%s: %s" % (c, ", ".join(str(x) for x in f)) for c, f in freqs.items())
    open(os.path.join(OUT, "README.md"), "w").write(README % tab)
    json.dump(freqs, open(os.path.join(ROOT, "data", "deck_acceptance_freqs.json"), "w"), indent=1)
    print(freqs)


if __name__ == "__main__":
    main()
