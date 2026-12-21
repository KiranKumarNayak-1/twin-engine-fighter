"""Typical handbook material properties used in the CAD bill of materials and the structural models.
Rounded textbook/handbook-level values for teaching and screening; they are NOT design allowables (no A/B-basis,
no temperature knock-down, no knockdown for joints or damage tolerance)."""

MATERIALS = {
    "AlLi":  dict(name="Al-Li 2099-T83", rho=2630.0, E=78e9, nu=0.33, sig_y=430e6, use="Fuselage skins, frames, wing skins (weight-critical airframe)"),
    "Alu":   dict(name="Al 7075-T6", rho=2810.0, E=71.7e9, nu=0.33, sig_y=503e6, use="Brackets, ribs, secondary structure, cost-driven parts"),
    "Ti":    dict(name="Ti-6Al-4V", rho=4430.0, E=114e9, nu=0.34, sig_y=830e6, use="Bulkheads, wing-carry-through, hot-zone skins, high-load fittings"),
    "CFRP":  dict(name="CFRP quasi-isotropic laminate", rho=1580.0, E=55e9, nu=0.30, sig_y=520e6, use="Wing and tail skins, doors, fairings (stiffness and fatigue)"),
    "Steel": dict(name="300M ultra-high-strength steel", rho=7830.0, E=205e9, nu=0.29, sig_y=1590e6, use="Landing-gear struts, actuators, weapon rails (highest strength)"),
    "Inc":   dict(name="Inconel 718", rho=8190.0, E=200e9, nu=0.29, sig_y=1030e6, use="Nozzle and hot-section parts, exhaust structure (temperature)"),
    "Glass": dict(name="Glass-fibre composite", rho=1900.0, E=25e9, nu=0.28, sig_y=300e6, use="Radome and antenna covers (radio-transparent)"),
}


def shear_modulus(m):
    return m["E"] / (2 * (1 + m["nu"]))
