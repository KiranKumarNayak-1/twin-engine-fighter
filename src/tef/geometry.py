"""Parametric 3-D geometry: lofted fuselage/nacelles and lifting surfaces.

Body axes: x aft from the nose tip, y to starboard, z up (metres).
Every part provides (a) a triangle mesh for rendering and (b) an exact inside test
used for the area-rule wave-drag calculation and wetted-area bookkeeping.
"""
import numpy as np


def _naca_t(xi):
    """NACA 00xx half-thickness per unit thickness ratio (t/c = 1), closed trailing edge."""
    xi = np.clip(xi, 0.0, 1.0)
    return 5.0 * (0.2969 * np.sqrt(xi) - 0.1260 * xi - 0.3516 * xi ** 2 + 0.2843 * xi ** 3 - 0.1036 * xi ** 4)


class Loft:
    """Body of superellipse cross-sections. rows: (x, yc, zc, a, b, n)."""

    def __init__(self, name, rows, mirror=False, group="fuselage", ring=36):
        self.name, self.group, self.mirror, self.ring = name, group, mirror, ring
        self.r = np.array(rows, float)

    def _interp(self, x):
        r = self.r
        return [np.interp(x, r[:, 0], r[:, k], left=np.nan, right=np.nan) for k in range(1, 6)]

    def inside(self, X, Y, Z):
        res = np.zeros(np.shape(X), bool)
        for sgn in ([1, -1] if self.mirror else [1]):
            yc, zc, a, b, n = self._interp(X)
            with np.errstate(invalid="ignore"):
                u = np.abs((Y - sgn * yc) / np.maximum(a, 1e-6)) ** n + np.abs((Z - zc) / np.maximum(b, 1e-6)) ** n
            res |= np.nan_to_num(u, nan=9.0) <= 1.0
        return res

    def mesh(self):
        out = []
        for sgn in ([1, -1] if self.mirror else [1]):
            t = np.linspace(0, 2 * np.pi, self.ring, endpoint=False)
            rings = []
            for x, yc, zc, a, b, n in self.r:
                c, s = np.cos(t), np.sin(t)
                y = sgn * yc + a * np.sign(c) * np.abs(c) ** (2 / n)
                z = zc + b * np.sign(s) * np.abs(s) ** (2 / n)
                rings.append(np.c_[np.full_like(y, x), y, z])
            V = np.vstack(rings)
            m = self.ring
            F = []
            for i in range(len(rings) - 1):
                for j in range(m):
                    j2 = (j + 1) % m
                    a0, a1, b0, b1 = i * m + j, i * m + j2, (i + 1) * m + j, (i + 1) * m + j2
                    F += [[a0, b0, a1], [a1, b0, b1]]
            for i in (0, len(rings) - 1):  # caps
                cidx = len(V)
                V = np.vstack([V, [self.r[i, 0], sgn * self.r[i, 1], self.r[i, 2]]])
                for j in range(m):
                    j2 = (j + 1) % m
                    F.append([cidx, i * m + j2, i * m + j] if i == 0 else [cidx, i * m + j, i * m + j2])
            out.append((V, np.array(F)))
        return _merge(out)


class Surface:
    """Lifting surface. secs: (s, xle, chord, t/c) with s the distance along the span
    direction d (unit vector in the y-z plane). Root point P0. Mirrored about y=0."""

    def __init__(self, name, P0, d, secs, group="wing", mirror=True):
        self.name, self.group, self.mirror = name, group, mirror
        self.P0 = np.array(P0, float)
        d = np.array(d, float)
        self.d = d / np.linalg.norm(d)
        self.xh = np.array([1.0, 0, 0])
        nrm = np.cross(self.xh, self.d)
        self.nrm = nrm / np.linalg.norm(nrm)
        self.secs = np.array(secs, float)

    def _local(self, sgn):
        d = self.d * np.array([1, sgn, 1])
        nrm = np.cross(self.xh, d)
        return self.P0 * np.array([1, sgn, 1]), d, nrm / np.linalg.norm(nrm)

    def inside(self, X, Y, Z):
        res = np.zeros(np.shape(X), bool)
        S = self.secs
        for sgn in ([1, -1] if self.mirror else [1]):
            P0, d, nrm = self._local(sgn)
            rx, ry, rz = X - P0[0], Y - P0[1], Z - P0[2]
            s = ry * d[1] + rz * d[2]
            ok = (s >= S[0, 0]) & (s <= S[-1, 0])
            xle = np.interp(s, S[:, 0], S[:, 1])
            c = np.interp(s, S[:, 0], S[:, 2])
            tc = np.interp(s, S[:, 0], S[:, 3])
            xi = (rx - xle) / np.maximum(c, 1e-6)
            th = rx * 0 + (ry * nrm[1] + rz * nrm[2])
            ok &= (xi >= 0) & (xi <= 1)
            ok &= np.abs(th) <= _naca_t(xi) * tc * c
            res |= ok
        return res

    def mesh(self, nxi=24, nseg=6):
        out = []
        S = self.secs
        sv = np.concatenate([np.linspace(S[i, 0], S[i + 1, 0], nseg, endpoint=False) for i in range(len(S) - 1)] + [[S[-1, 0]]])
        xi = 0.5 * (1 - np.cos(np.linspace(0, np.pi, nxi)))
        for sgn in ([1, -1] if self.mirror else [1]):
            P0, d, nrm = self._local(sgn)
            xle = np.interp(sv, S[:, 0], S[:, 1]); c = np.interp(sv, S[:, 0], S[:, 2]); tc = np.interp(sv, S[:, 0], S[:, 3])
            V, idx = [], {}
            for side in (+1, -1):
                for i, s in enumerate(sv):
                    x = xle[i] + xi * c[i]
                    t = side * _naca_t(xi) * tc[i] * c[i]
                    pts = P0[None, :] + s * d[None, :] + t[:, None] * nrm[None, :]
                    pts[:, 0] = P0[0] + x
                    idx[(side, i)] = len(V)
                    V.extend(pts.tolist())
            F = []
            for side in (+1, -1):
                for i in range(len(sv) - 1):
                    for k in range(nxi - 1):
                        a0, a1 = idx[(side, i)] + k, idx[(side, i)] + k + 1
                        b0, b1 = idx[(side, i + 1)] + k, idx[(side, i + 1)] + k + 1
                        tri = [[a0, b0, a1], [a1, b0, b1]]
                        if side < 0:
                            tri = [[t[0], t[2], t[1]] for t in tri]
                        F += tri
            for i in (0, len(sv) - 1):
                for k in range(nxi - 1):
                    a0, a1 = idx[(1, i)] + k, idx[(1, i)] + k + 1
                    b0, b1 = idx[(-1, i)] + k, idx[(-1, i)] + k + 1
                    F += [[a0, a1, b0], [a1, b1, b0]]
            out.append((np.array(V), np.array(F)))
        return _merge(out)


def _merge(parts):
    V, F, off = [], [], 0
    for v, f in parts:
        V.append(v); F.append(f + off); off += len(v)
    return np.vstack(V), np.vstack(F)


def tri_area(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    return 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)


class Aircraft:
    def __init__(self, parts):
        self.parts = parts

    def occupancy(self, dx=0.08, dy=0.1, dz=0.03, box=((0, 27), (-8.5, 8.5), (-2.5, 5.0))):
        """Boolean occupancy grid; returns coordinates of occupied voxel centres and voxel volume."""
        xs = np.arange(box[0][0] + dx / 2, box[0][1], dx)
        ys = np.arange(box[1][0] + dy / 2, box[1][1], dy)
        zs = np.arange(box[2][0] + dz / 2, box[2][1], dz)
        pts = []
        for zi in np.array_split(zs, max(1, len(zs) // 24)):
            X, Y, Z = np.meshgrid(xs, ys, zi, indexing="ij")
            occ = np.zeros(X.shape, bool)
            for p in self.parts:
                occ |= p.inside(X, Y, Z)
            pts.append(np.c_[X[occ], Y[occ], Z[occ]])
        return np.vstack(pts), dx * dy * dz

    def wetted_area(self):
        total, per = 0.0, {}
        for p in self.parts:
            V, F = p.mesh()
            cen = V[F].mean(axis=1)
            a = tri_area(V, F)
            hidden = np.zeros(len(F), bool)
            for q in self.parts:
                if q is p or (p.group in ("fuselage", "nacelle") and q.group in ("wing", "tail", "fin")):
                    continue
                if q.group in ("wing", "tail", "fin", "canard") and p.group in ("wing", "tail", "fin", "canard"):
                    continue
                hidden |= q.inside(cen[:, 0], cen[:, 1], cen[:, 2])
            # surfaces buried in a body do not wet; inner faces of a closed shell are not counted
            per[p.name] = float(a[~hidden].sum())
            total += per[p.name]
        return total, per

    def meshes(self):
        return {p.name: (p.group,) + p.mesh() for p in self.parts}
