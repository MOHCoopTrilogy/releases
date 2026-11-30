"""flshot - [shotdrawn 2026-11-30] the disc's bullet rule on converted Frontline collision (fl_levels "shot_rule").

The disc stops a shot on every collision triangle except bit-0 materials and volumes (flconvert SHOTRULE_). Two of our
own collision passes disagree with that, and this module finds both:
  drawn_noshot  flsheets gives DRAWN geometry collision of its own where a dropped wrap sheet stood (rails, railings,
                cards, posts). On the disc a shot passes them unless a bullet-solid triangle of its own lies there:
                such a drawn triangle is retagged (player + monster clip only).
  lost          route carving, headroom and clip_cut remove collision so MOHAA's bigger box gets through. Where the
                removed piece was bullet-solid on the disc, it comes back as WEAPON clip (bullets only), so a shot still
                stops on the wall the player sees.
Pure geometry, no disc reads; numpy only (the converter ships it).
"""
import numpy as np

NEAR = 4.0      # a drawn triangle counts as covered when every sample point lies within this of a disc solid triangle
CELL = 128.0


def _tri_dist(p, T):
    """distance from p to the nearest of triangles T (n, 3, 3) (Ericson's closest point, vectorised)"""
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp, cp = p - b, p - c
    d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    den = va + vb + vc
    den = np.where(den == 0, 1e-12, den)
    q = a + ab * (vb / den)[:, None] + ac * (vc / den)[:, None]

    def sd(x):
        return np.where(x == 0, 1e-12, x)
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    q[m] = (a + ab * (d1 / sd(d1 - d3))[:, None])[m]
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    q[m] = (a + ac * (d2 / sd(d2 - d6))[:, None])[m]
    m = (va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0)
    q[m] = (b + (c - b) * ((d4 - d3) / sd((d4 - d3) + (d5 - d6)))[:, None])[m]
    m = (d1 <= 0) & (d2 <= 0)
    q[m] = a[m]
    m = (d3 >= 0) & (d4 <= d3)
    q[m] = b[m]
    m = (d6 >= 0) & (d5 <= d6)
    q[m] = c[m]
    return float(np.linalg.norm(q - p, axis=1).min())


class _Grid:
    def __init__(self, tris):
        self.T = np.asarray(tris, np.float64).reshape(-1, 3, 3)
        self.lo, self.hi = self.T.min(1), self.T.max(1)
        self.cells = {}
        for i, (l, h) in enumerate(zip(self.lo, self.hi)):
            for cx in range(int(l[0] // CELL), int(h[0] // CELL) + 1):
                for cy in range(int(l[1] // CELL), int(h[1] // CELL) + 1):
                    self.cells.setdefault((cx, cy), []).append(i)

    def dist(self, p, r):
        p = np.asarray(p, np.float64)
        k = set()
        for cx in range(int((p[0] - r) // CELL), int((p[0] + r) // CELL) + 1):
            for cy in range(int((p[1] - r) // CELL), int((p[1] + r) // CELL) + 1):
                k.update(self.cells.get((cx, cy), ()))
        if not k:
            return 1e9
        k = np.fromiter(k, np.int64)
        k = k[np.all((self.lo[k] <= p + r) & (self.hi[k] >= p - r), 1)]
        return _tri_dist(p, self.T[k]) if len(k) else 1e9


def _samples(t, step=32.0):
    """the centre, the half-way points to the corners, and (a big triangle) a barycentric grid about every `step` units,
    pulled 1u in from the edges - a carved doorway in a long wall is found, not only the wall's middle"""
    a, b, c = (np.asarray(v, np.float64) for v in t)
    g = (a + b + c) / 3.0
    out = [g, (a + g) / 2, (b + g) / 2, (c + g) / 2]
    n = int(max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b)) // step)
    if n >= 2:
        n = min(n, 64)
        for i in range(n + 1):
            for j in range(n + 1 - i):
                p = a + (b - a) * (i / n) + (c - a) * (j / n)
                out.append(p + (g - p) * min(1.0, 1.0 / max(np.linalg.norm(g - p), 1.0)))
    return out


def drawn_noshot(wound, wtags, solid_tris, tag_drawn, tag_noshot):
    """-> (new tags, n): every tag_drawn triangle with a sample point farther than NEAR from the disc's bullet-solid
    collision becomes tag_noshot"""
    if not solid_tris:
        return wtags, 0
    G = _Grid(solid_tris)
    out, n = list(wtags), 0
    for i, (t, f) in enumerate(zip(wound, wtags)):
        if f != tag_drawn:
            continue
        if any(G.dist(p, NEAR) > NEAR for p in _samples(t, 1e9)):
            out[i] = tag_noshot
            n += 1
    return out, n


def lost(shot_src, wound, drawn=None):
    """the disc's bullet-solid triangles (shot_src: [(tri, tag)]) that the final collision no longer covers: a sample
    point farther than NEAR from every final triangle -> [(tri, tag)]. drawn: only those lying on DRAWN geometry (every
    4-point sample within 2 * NEAR of a drawn triangle) - an invisible disc blocker our passes removed stays removed
    (the absence gate's rule: no bullet stops in thin air; 1_1: 6 such pieces, 18 shotaudit rays)"""
    if not shot_src:
        return []
    final = set(wound)
    cand = [(t, f) for t, f in shot_src if t not in final]
    if not cand:
        return []
    G = _Grid(list(wound))
    out = [(t, f) for t, f in cand if any(G.dist(p, NEAR) > NEAR for p in _samples(t))]
    if drawn:
        R = _Grid(list(drawn))
        out = [(t, f) for t, f in out if all(R.dist(p, 2 * NEAR) <= 2 * NEAR for p in _samples(t, 1e9))]
    return out
