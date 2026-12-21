# Assumptions and limits
- Geometry: original parametric shapes; masses, thrust classes and loadings follow public class ranges only.
- Drag: friction and form drag from Raymer factors, x1.08 trim/installation, x1.05 leakage; K = 1.25 max(K_VLM, 1/(0.95 pi A)); subsonic wave drag by Korn scaled to the Mach-cut value at M = 1; stores increments constant (A 0.0035, M 0.016, S 0).
- Vortex lift Kv = 2.8 / 2.6 / 2.2 with a 35 % separation reduction after 12 deg.
- Engine: textbook component efficiencies (fan 0.88, compressor 0.87, turbine 0.90), T3 limit 880 K, corrected-flow scaling, installation 0.97 minus 5 % per Mach above 1; engines calibrated to 122 / 142 / 155 kN; no component maps.
- Weights: Raymer fighter wing and fuselage equations (fuselage x0.8, 35 % composite factor 0.92), tail area densities 30 / 27 / 26 kg/m2, gear 3.6 % MTOW, engines x1.15, 3 % margin.
- Mission: 900 km radius all variants; combat 120 / 60 / 90 s AB at M0.9, 5 km; 20 min reserve; fuel volume not checked.
- Stability: derivatives semi-empirical; aft aerodynamic-centre shift of 0.2 MAC between M0.9 and 1.6 assumed; actuator lag 40 ms; LQR weights hand-chosen.
- Structure: single-cell box, 430 MPa Al-Li, 1.55 secondary-structure factor, no aeroelasticity.
- RCS: physical optics, 10 GHz, no cavities, no shadowing, no edges, no coatings.

## CAD model
- Presentation/packaging model: skins are hollow shells (3 mm fuselage and nacelle, 4 mm wing box, 3 mm tails, 6 mm radome, 8 mm canopy); wing control surfaces, leading/trailing edges, keel and tips are solid placeholders with a mass fill factor (0.10-0.22).
- CAD masses = volume x density (Al-Li 2700, Ti 4430, CFRP 1580, steel 7800, Inconel 8200 kg/m3) or fixed values (engine modules from the cycle engine mass, avionics, systems, tanks, stores, wheels). They exclude fasteners, wiring, hydraulics, coatings, fuel and are not used in the sizing results.
- Engines, nozzles, ducts, gear and stores are indicative shapes; the engine face and nozzle protrude beyond the analysis-model length at the tail.
- Weapons are generic shapes (not any real missile or bomb).

- Wave drag: Mach-cut (Hayes) on a voxel slice-area distribution, no padding or smoothing. Verified to a few percent against Sears-Haack; a residual of about 5 % depends on voxel anisotropy. An earlier padded version read 11-17 % low and was fixed (see paper).
- Uncertainty: parametric only (7 multiplicative inputs, uniform ranges). Model-form error is not quantified. Flight dynamics, vortex-lift constants, structure and RCS are unvalidated.
- 6-DOF simulation: aileron/rudder effectiveness (Clda 0.10, Cnda -0.008, Cydr = -0.8 Cyb), actuator limits and 0.04 s lag are ASSUMED; roll law is proportional only. Coefficients are scheduled in Mach at 5 km and mid fuel.
- Wing FEM/flutter: straight-beam equivalent, strip theory (no sweep, 3-D or compressibility effects); elastic axis 45 % chord, cg 5 % chord aft, radius of gyration 0.28 chord, web thickness half the skin: all ASSUMED. Not valid for the real low-aspect-ratio swept wings.
- Solver decks (decks/): generated, not run in Abaqus, ANSYS, MATLAB or OpenFOAM.

## Multidisciplinary optimization (MDO) and thickness check
- Design variables: span scale 0.90-1.12 (root station fixed), chord scale 0.88-1.15, leading-edge sweep change -6 to +8 deg, thickness scale 0.85-1.30, thrust scale 0.85-1.20. Engine mass is assumed to scale linearly with thrust. Tail, fuselage and centre-of-gravity fraction are held fixed.
- Constraint limits are screening assumptions, not requirements: cruise Mach not more than 0.05 below baseline, take-off ground run not worse than baseline, wing-tip deflection under 15 % of semi-span, static margin at Mach 0.9 above -0.06.
- Surrogates are Gaussian processes on 60 samples; accuracy is stated by cross-validation and by re-running five chosen designs with the full model. Optima are only as valid as the underlying model, and several lie on the variable bounds.
- Thickness check: the 2-D Euler CFD reproduces t-squared wave-drag scaling on an unswept diamond section; the design model's increment from thickening is about 16 % below the t-squared expectation, so it under-penalises thick wings. Only ratios are compared (the CFD section is unswept and two-dimensional).
