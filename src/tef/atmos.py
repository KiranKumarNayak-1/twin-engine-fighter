"""International Standard Atmosphere (troposphere + lower stratosphere to 20 km)."""
import numpy as np

G0, R_AIR, GAMMA = 9.80665, 287.053, 1.4


def isa(h, dT=0.0):
    """Return T [K], p [Pa], rho [kg/m3], a [m/s], mu [Pa s] at geometric altitude h [m]."""
    h = np.asarray(h, dtype=float)
    T = np.where(h <= 11000.0, 288.15 - 0.0065 * h, 216.65) + dT
    p = np.where(h <= 11000.0,
                 101325.0 * ((288.15 - 0.0065 * np.minimum(h, 11000.0)) / 288.15) ** 5.25588,
                 22632.06 * np.exp(-G0 * (h - 11000.0) / (R_AIR * 216.65)))
    rho = p / (R_AIR * T)
    a = np.sqrt(GAMMA * R_AIR * T)
    mu = 1.458e-6 * T ** 1.5 / (T + 110.4)
    return T, p, rho, a, mu
