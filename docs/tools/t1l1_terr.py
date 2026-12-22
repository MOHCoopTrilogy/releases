"""t1l1 terrain, decoded the way the engine reads it (cTerraPatch_t, 388 bytes, heightmap at 304) with its HOLES.

holes: varTree node flags bits 12/13 remove single triangles (renderer R_AllocateTri check / cm_terrain.c
CM_PickTerrainSquareMode). Port of CM_CalculateTerrainIndices.

  T = Terr(bsp_bytes)
  T.H[(x, y)]            height at a 64 u grid point
  T.mode[(x, y)]         collision mode of the 64 u square whose min corner is (x, y): 0 = no ground (hole),
                         3..6 = one triangle only, 1/2 = whole
  T.z(x, y)              bilinear height or None
"""
import struct

MODE_TABLE = [2, 2, 5, 6, 4, 3, 0, 0]


def _vni():
    g = [[[[None, None] for _j in range(8)] for _i in range(8)] for _d in range(2)]

    def calc(w1, diag, tree):
        wn = [None] * 64
        wn[1] = w1
        for i in range(31):
            i0, j0, i1, j1, i2, j2 = wn[i + 1]
            mi, mj = (i0 + i1) >> 1, (j0 + j1) >> 1
            wn[i * 2 + 2] = (i1, j1, i2, j2, mi, mj)
            wn[i * 2 + 3] = (i2, j2, i0, j0, mi, mj)
        for i in range(32, 64):
            i0, j0, i1, j1, _i2, _j2 = wn[i]
            a, c = (i0 + i1) >> 1, (j0 + j1) >> 1
            if i0 == i1:
                if j0 <= j1:
                    g[diag][a][c][1] = (i - 1, tree, 0x2000)
                    g[diag][a][c - 1][0] = (i - 1, tree, 0x1000)
                else:
                    g[diag][a - 1][c][1] = (i - 1, tree, 0x1000)
                    g[diag][a - 1][c - 1][0] = (i - 1, tree, 0x2000)
            else:
                if i0 <= i1:
                    g[diag][a][c - 1][0] = (i - 1, tree, 0x2000)
                    g[diag][a - 1][c - 1][0] = (i - 1, tree, 0x1000)
                else:
                    g[diag][a][c][1] = (i - 1, tree, 0x1000)
                    g[diag][a - 1][c][1] = (i - 1, tree, 0x2000)

    calc((8, 8, 0, 0, 0, 8), 0, 0)
    calc((0, 0, 8, 8, 8, 0), 0, 1)
    calc((8, 0, 0, 8, 8, 8), 1, 0)
    calc((0, 8, 8, 0, 0, 0), 1, 1)
    return g


class Terr:
    def __init__(self, b, off=304):
        n = struct.unpack_from("<4sI", b, 0)
        lumps = [struct.unpack_from("<2I", b, 12 + 8 * i) for i in range(28)]
        o0, ln = lumps[22]
        g = _vni()
        self.H, self.mode, self.patch = {}, {}, {}
        for p in range(ln // 388):
            o = o0 + p * 388
            fl = b[o]
            x, y = struct.unpack_from("<2b", b, o + 36)
            base = struct.unpack_from("<h", b, o + 38)[0]
            x0, y0 = x * 64, y * 64
            self.patch[(x0, y0)] = p
            vt = struct.unpack_from("<126H", b, o + 52)
            for j in range(9):
                for k in range(9):
                    self.H[(x0 + k * 64, y0 + j * 64)] = base + 2 * b[o + off + j * 9 + k]
            d = 1 if fl & 0x80 else 0
            for i in range(8):
                for j in range(8):
                    v0, v1 = g[d][i][j]
                    f0 = 2 if (vt[v0[1] * 63 + v0[0]] & v0[2]) else 0
                    f1 = 4 if (vt[v1[1] * 63 + v1[0]] & v1[2]) else 0
                    self.mode[(x0 + i * 64, y0 + j * 64)] = MODE_TABLE[((i + j) & 1) | f0 | f1]

    def z(self, x, y):
        gx, gy = int(x // 64) * 64, int(y // 64) * 64
        q = [self.H.get((gx + a, gy + c)) for c in (0, 64) for a in (0, 64)]
        if None in q:
            return None
        tx, ty = (x - gx) / 64.0, (y - gy) / 64.0
        return q[0] * (1 - tx) * (1 - ty) + q[1] * tx * (1 - ty) + q[2] * (1 - tx) * ty + q[3] * tx * ty
