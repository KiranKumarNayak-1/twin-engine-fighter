"""Small CadQuery helper layer. All inputs in metres (body axes: x aft, y starboard, z up);
shapes are created in millimetres, the usual unit for STEP files."""
import numpy as np
import cadquery as cq

K = 1000.0


def vec(p):
    return cq.Vector(p[0] * K, p[1] * K, p[2] * K)


def wire(pts):
    return cq.Wire.makePolygon([vec(p) for p in pts], close=True)


def loft(sections, ruled=False):
    return cq.Solid.makeLoft([wire(s) for s in sections], ruled)


def hollow(outer, inner, ruled=False):
    return loft(outer, ruled).cut(loft(inner, ruled))


def extrude(pts, v):
    return cq.Solid.extrudeLinear(cq.Face.makeFromWires(wire(pts)), vec(v))


def ring_extrude(outer, inner, v):
    return cq.Solid.extrudeLinear(cq.Face.makeFromWires(wire(outer), [wire(inner)]), vec(v))


def box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox((x1 - x0) * K, (y1 - y0) * K, (z1 - z0) * K, pnt=vec((x0, y0, z0)))


def cyl(p, d, length, r):
    return cq.Solid.makeCylinder(r * K, length * K, vec(p), cq.Vector(*d))


def cone(p, d, length, r1, r2):
    if abs(r1 - r2) < 1e-6:
        return cyl(p, d, length, r1)
    return cq.Solid.makeCone(r1 * K, max(r2, 1e-4) * K, length * K, vec(p), cq.Vector(*d))


def tube(p, length, r_out, r_in, r_out2=None, r_in2=None):
    """Hollow cone frustum along +x."""
    r_out2 = r_out if r_out2 is None else r_out2
    r_in2 = r_in if r_in2 is None else r_in2
    return cone(p, (1, 0, 0), length, r_out, r_out2).cut(cone(p, (1, 0, 0), length, r_in, r_in2))


def sup(x, yc, zc, a, b, n, m=40, sgn=1.0):
    t = np.linspace(0, 2 * np.pi, m, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    y = sgn * yc + a * np.sign(c) * np.abs(c) ** (2 / n)
    z = zc + b * np.sign(s) * np.abs(s) ** (2 / n)
    return np.c_[np.full(m, x), y, z]


def revolve_x(rows, yc=0.0, zc=0.0, m=28):
    """Body of revolution about a line parallel to x. rows: (x, r)."""
    return loft([sup(x, yc, zc, max(r, 0.004), max(r, 0.004), 2, m) for x, r in rows])


def rows_between(R, x0, x1):
    R = np.asarray(R, float)
    xs = [x0] + [x for x in R[:, 0] if x0 < x < x1] + [x1]
    return np.array([[x] + [np.interp(x, R[:, 0], R[:, k]) for k in range(1, 6)] for x in xs])


def secs_from_rows(R, scale=1.0, dt=0.0, m=40, sgn=1.0):
    out = []
    for x, yc, zc, a, b, n in R:
        a2 = max(a * scale - dt, 0.004)
        b2 = max(b * scale - dt, 0.004)
        out.append(sup(x, sgn * yc, zc, a2, b2, n, m))
    return out


def rot(shape, p, d, ang):
    p = np.asarray(p, float)
    return shape.rotate(vec(p), vec(p + np.asarray(d, float) / np.linalg.norm(d)), ang)


def mv(shape, d):
    return shape.translate(vec(d))


def both(shape):
    return [shape, shape.mirror((0, 1, 0))]


def comp(shapes):
    return cq.Compound.makeCompound(list(shapes))


def naca_t(xi):
    xi = np.clip(xi, 0, 1)
    return 5.0 * (0.2969 * np.sqrt(xi) - 0.1260 * xi - 0.3516 * xi ** 2 + 0.2843 * xi ** 3 - 0.1036 * xi ** 4)


class Panel:
    """Right-hand lifting surface built from (s, xle, chord, t/c) sections; builds chordwise/spanwise pieces."""

    def __init__(self, P0, d, secs):
        self.P0 = np.array(P0, float)
        d = np.array(d, float)
        self.d = d / np.linalg.norm(d)
        n = np.cross([1.0, 0, 0], self.d)
        self.n = n / np.linalg.norm(n)
        self.S = np.array(secs, float)

    @property
    def s0(self):
        return self.S[0, 0]

    @property
    def s1(self):
        return self.S[-1, 0]

    def at(self, s):
        return [np.interp(s, self.S[:, 0], self.S[:, k]) for k in (1, 2, 3)]

    def le_point(self, s, xi=0.0):
        xle, c, tc = self.at(s)
        return self.P0 + s * self.d + np.array([xle + xi * c, 0, 0]) - np.array([self.P0[0], 0, 0]) * 0

    def section(self, s, xi0, xi1, ts=1.0, nxi=12):
        xle, c, tc = self.at(s)
        g = 0.5 * (1 - np.cos(np.linspace(0, np.pi, nxi)))
        xi = xi0 + (xi1 - xi0) * g
        t = naca_t(xi) * tc * c * ts
        up = [self._pt(s, x, xle, c, tt) for x, tt in zip(xi, t)]
        lo = [self._pt(s, x, xle, c, -tt) for x, tt in zip(xi[::-1], t[::-1])]
        lo = lo[1:] if t[-1] < 1e-9 else lo
        if t[0] < 1e-9:
            lo = lo[:-1]
        return np.array(up + lo)

    def _pt(self, s, xi, xle, c, th):
        p = self.P0 + s * self.d + th * self.n
        p = p.copy()
        p[0] = self.P0[0] + xle + xi * c
        return p

    def piece(self, s0, s1, xi0, xi1, ts=1.0, nxi=12):
        br = [s0] + [s for s in self.S[:, 0] if s0 + 1e-6 < s < s1 - 1e-6] + [s1]
        return loft([self.section(s, xi0, xi1, ts, nxi) for s in br], ruled=True)

    def shell(self, s0, s1, xi0, xi1, wall=0.004, nxi=12):
        """Hollow piece: inner void is the same piece shrunk about its mid-chord."""
        outer = self.piece(s0, s1, xi0, xi1, 1.0, nxi)
        br = [s0] + [s for s in self.S[:, 0] if s0 + 1e-6 < s < s1 - 1e-6] + [s1]
        secs = []
        for s in br:
            sec = self.section(s, xi0, xi1, 1.0, nxi)
            xle, c, tc = self.at(s)
            ctr = sec.mean(axis=0)
            k = 1 - 2 * wall / max(tc * c * 0.9, 0.02)
            kx = 1 - 2 * wall / max((xi1 - xi0) * c, 0.05)
            q = sec - ctr
            q[:, 0] *= kx
            q = q * np.array([1, 1, 1])
            nn = self.n
            q = q - np.outer(q @ nn, nn) * (1 - max(k, 0.2))
            secs.append(q + ctr)
        inner = loft(secs, ruled=True)
        try:
            return outer.cut(inner)
        except Exception:
            return outer
