"""[flguns] close-up rebuild of an AI-held Frontline gun mesh, on the PLAYER's PC at conversion time (flgerguns 2026-12-20).

Frontline never gives the player its Kar98k (and a few other German guns): the only mesh on the disc is the one its
soldiers hold - ~270 triangles on one 128 x 64 texture, drawn a few metres away. Fitted as a first-person gun as it is,
it reads as a blurry stack of boxes (user, 2026-11-29: "too blurry"). This stage rebuilds it for the eye distance and
keeps it the disc's gun: every part's outline, proportion and colour still comes from the disc mesh and texture.

  * every connected piece of the disc mesh is resliced along its own long axis and LOFTED: each cross-section is the
    convex outline the disc drew, its corners rounded (a recipe radius: a barrel becomes round, wood keeps its flats),
    the slices smoothed along the axis (no hard kinks at the wrist / comb), the ends filleted
  * an alpha-card part (the trigger guard, drawn as a picture on two triangles) becomes a real swept loop along the
    skeleton of its own drawn mask, as thick as the drawing
  * a NEW, uniform UV atlas (one texel ~0.3 mm at the eye): the colour of each texel is the disc texel the disc mesh put
    nearest that point (soft-blended across the disc's faces, so a rounded corner shows no seam), from the disc texture
    upscaled (the converter's ESRGAN when it has a GPU, bicubic otherwise); fine wood grain / steel finish detail, edge
    wear and contact shadow are added at the new resolution (seeded noise - the same disc gives the same pixels)
  * ADDED parts the low-poly mesh never had, listed as deviations by the recipe ("add"): e.g. the Kar98k's front post
    and hood, the tangent rear sight with its notch (the aim solve needs real sights to line up)

Nothing here is disc data: the recipes are boxes in the disc mesh's own metres, like flguns.MSH's bolt box.
numpy + PIL only (the converter bundle has no scipy). rebuild() -> {"parts", "tex"} in flguns.load()'s shape."""
import math
import os

import numpy as np
from PIL import Image, ImageFilter

TEXEL = 0.0003          # metres per atlas texel at the target (a 75 u first-person rifle ~ 1.06 m: ~3500 texels long)
ATLAS_W = 2048
ATLAS_MAX = 2048
PAD = 3


# ----------------------------------------------------------------------------------------------- small geometry
def weld(V, tol=1e-4):
    key, w = {}, np.zeros(len(V), int)
    for i, v in enumerate(np.round(np.asarray(V) / tol).astype(np.int64)):
        w[i] = key.setdefault(tuple(v), len(key))
    return w


def components(V, T):
    """-> label per triangle (pieces joined by shared welded positions)"""
    w = weld(V)
    par = list(range(w.max() + 1 if len(w) else 0))

    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for t in T:
        a = f(w[t[0]])
        for k in t[1:]:
            par[f(w[k])] = a
    return np.array([f(w[t[0]]) for t in T])


def hull2(P):
    """convex hull, CCW, of 2-D points (monotone chain)"""
    P = np.unique(np.round(np.asarray(P, float), 7), axis=0)
    if len(P) < 3:
        return P
    P = P[np.lexsort((P[:, 1], P[:, 0]))]

    def half(pts):
        h = []
        for p in pts:
            while len(h) >= 2 and np.cross(h[-1] - h[-2], p - h[-2]) <= 1e-12:
                h.pop()
            h.append(p)
        return h
    lo, hi = half(P), half(P[::-1])
    return np.array(lo[:-1] + hi[:-1])


def clip_half(poly, n, d):
    """Sutherland-Hodgman: keep the part of the convex polygon with p.n <= d"""
    out = []
    m = len(poly)
    for i in range(m):
        a, b = poly[i], poly[(i + 1) % m]
        da, db = a @ n - d, b @ n - d
        if da <= 0:
            out.append(a)
        if (da < 0) != (db < 0) and abs(da - db) > 1e-15:
            out.append(a + (b - a) * (da / (da - db)))
    return np.array(out) if out else np.zeros((0, 2))


def round_poly(poly, rho, nseg=6):
    """corners of a convex CCW polygon rounded with radius rho (inset by rho, then grown by rho): flats stay flat"""
    if rho <= 0 or len(poly) < 3:
        return poly
    ins = poly.copy()
    m = len(poly)
    for i in range(m):
        a, b = poly[i], poly[(i + 1) % m]
        e = b - a
        L = np.linalg.norm(e)
        if L < 1e-9:
            continue
        n = np.array([e[1], -e[0]]) / L            # outward for CCW
        ins = clip_half(ins, n, a @ n - rho)
        if len(ins) < 3:
            return poly
    out = []
    k = len(ins)
    for i in range(k):
        p, a, b = ins[i], ins[i - 1], ins[(i + 1) % k]
        e0, e1 = p - a, b - p
        n0 = np.array([e0[1], -e0[0]]) / max(1e-12, np.linalg.norm(e0))
        n1 = np.array([e1[1], -e1[0]]) / max(1e-12, np.linalg.norm(e1))
        t0, t1 = math.atan2(n0[1], n0[0]), math.atan2(n1[1], n1[0])
        if t1 < t0:
            t1 += 2 * math.pi
        for t in np.linspace(t0, t1, nseg):
            out.append(p + rho * np.array([math.cos(t), math.sin(t)]))
    return np.array(out)


def ray_r(poly, c, ang):
    """distance from c along each angle to the convex polygon boundary"""
    d = np.stack([np.cos(ang), np.sin(ang)], 1)
    a = poly - c
    b = np.roll(poly, -1, 0) - c
    e = b - a
    # solve c + t d = a + u e  ->  t d - u e = a
    den = d[:, None, 0] * (-e[None, :, 1]) - d[:, None, 1] * (-e[None, :, 0])
    den = np.where(np.abs(den) < 1e-15, 1e-15, den)
    t = (a[None, :, 0] * (-e[None, :, 1]) - a[None, :, 1] * (-e[None, :, 0])) / den
    u = (d[:, None, 0] * a[None, :, 1] - d[:, None, 1] * a[None, :, 0]) / den
    ok = (u >= -1e-9) & (u <= 1 + 1e-9) & (t > 0)
    return np.where(ok, t, np.inf).min(1)


def section(P, T, s):
    """the points where the plane a == s cuts the triangles (P in the local frame: column 0 = the axis)"""
    out = []
    A = P[T]                                  # (n, 3, 3)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        a, b = A[:, i], A[:, j]
        da, db = a[:, 0] - s, b[:, 0] - s
        m = (da * db < 0)
        if m.any():
            f = (da[m] / (da[m] - db[m]))[:, None]
            out.append(a[m, 1:] + (b[m, 1:] - a[m, 1:]) * f)
    return np.vstack(out) if out else np.zeros((0, 2))


def gauss1d(X, sig, axis=0):
    if sig <= 0:
        return X
    r = int(math.ceil(3 * sig))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2)
    k /= k.sum()
    Xp = np.concatenate([np.repeat(X[:1], r, 0), X, np.repeat(X[-1:], r, 0)], 0)
    return np.stack([np.tensordot(k, Xp[i:i + 2 * r + 1], (0, 0)) for i in range(len(X))], 0)


# ----------------------------------------------------------------------------------------------- the loft
class Patch:
    """one rebuilt surface: G (rings x cols x 3) world points, a grid chart; or a fan cap; plus its bake settings"""

    def __init__(self, name, mat, bone, src):
        self.name, self.mat, self.bone, self.src = name, mat, bone, src
        self.V = self.T = self.UVl = None     # UVl: chart-local texel coords
        self.size = (0, 0)


def frame_of(P, axis):
    """origin, rows (axis, e1, e2): axis 'y' = the disc gun frame (forward), 'pca' = the piece's own long axis"""
    o = (P.min(0) + P.max(0)) / 2
    if axis == "y":
        E = np.array([[0, 1.0, 0], [1.0, 0, 0], [0, 0, 1.0]])
    else:
        w, v = np.linalg.eigh(np.cov((P - o).T))
        ax = v[:, -1]
        if ax[np.argmax(np.abs(ax))] < 0:
            ax = -ax
        ref = np.array([0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0, 0])
        e1 = np.cross(ref, ax)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(ax, e1)
        E = np.vstack([ax, e1, e2])
    return o, E


def loft(name, Vw, T, rc, bone):
    """rc: dict(round=m | "circle", sig=m smoothing along the axis, cap=m end fillet, ds=m station step, n=cols,
    axis='y'|'pca', mat)"""
    o, E = frame_of(Vw[np.unique(T)], rc.get("axis", "y"))
    P = (Vw - o) @ E.T
    used = np.unique(T)
    a0, a1 = P[used, 0].min(), P[used, 0].max()
    L = a1 - a0
    if L < 1e-4:                 # [flgerguns] a card square to the loft axis (a cut sliver): along its own long axis
        if rc.get("axis", "y") != "pca":
            return loft(name, Vw, T, dict(rc, axis="pca"), bone)
        return []
    n = rc.get("n", 28)
    ang = np.linspace(-math.pi / 2, 1.5 * math.pi, n, endpoint=False)    # the seam (column 0) faces down
    cap = min(rc.get("cap", 0.0015), L * 0.2)
    ds = min(rc.get("ds", 0.003), L / 6)
    ns = max(3, int(math.ceil((L - 2 * cap) / ds)) + 1)
    S = np.linspace(a0 + max(cap, L * 1e-3), a1 - max(cap, L * 1e-3), ns)
    C, R, WA = [], [], []
    for s in S:
        Q = section(P, T, s)
        if len(Q) < 3:
            C.append(None)
            R.append(None)
            WA.append(None)
            continue
        h = hull2(Q)
        if len(h) < 3:
            C.append(None)
            R.append(None)
            WA.append(None)
            continue
        lo, hi = h.min(0), h.max(0)
        c = (lo + hi) / 2
        wa = ang
        if rc.get("round") == "circle":
            r = np.full(n, float(np.mean(ray_r(h, c, ang))))
        else:
            rho = min(float(rc.get("round", 0.001)), 0.45 * float(min(hi - lo)))
            # rays at even angles miss the narrow ends of a flat or tall section (a blade came out as a spindle):
            # space them evenly around the section's bbox ellipse instead (a circle keeps its even angles)
            hx, hy = (hi - lo) / 2
            wa = np.arctan2(hy * np.sin(ang), hx * np.cos(ang)) if rc.get("warp", True) else ang
            r = ray_r(round_poly(h, rho), c, wa)

        C.append(c)
        R.append(r)
        WA.append(wa)
    ok = [i for i in range(ns) if R[i] is not None and np.isfinite(R[i]).all()]
    if len(ok) < 2:
        return []
    for i in range(ns):          # gaps: the nearest good station
        if i not in ok:
            j = min(ok, key=lambda k: abs(k - i))
            C[i], R[i], WA[i] = C[j], R[j], WA[j]
    C, R, WA = np.array(C), np.array(R), np.unwrap(np.array(WA), axis=1)
    sig = rc.get("sig", 0.0) / max(1e-9, S[1] - S[0])
    C, R, WA = gauss1d(C, sig), gauss1d(R, sig), gauss1d(WA, sig)
    if rc.get("circle_c") is not None:
        pass
    # end fillets: rings pulled in on a quarter circle, then a fan to the axis
    rings_s, rings_C, rings_R = list(S), list(C), list(R)
    fil = []
    for end in (0, 1):
        idx = 0 if end == 0 else -1
        s_end = a0 if end == 0 else a1
        rr = min(cap, 0.45 * float(R[idx].min()))
        seq = []
        for phi in np.linspace(0, math.pi / 2, 4)[1:]:
            ds_ = S[idx] - s_end
            seq.append((s_end + ds_ * (1 - math.sin(phi)), R[idx] - rr * (1 - math.cos(phi))))
        fil.append(seq)
    s_all = [x for x, _ in fil[0][::-1]] + rings_s + [x for x, _ in fil[1]]
    r_all = [r for _, r in fil[0][::-1]] + rings_R + [r for _, r in fil[1]]
    c_all = [C[0]] * len(fil[0]) + rings_C + [C[-1]] * len(fil[1])
    w_all = [WA[0]] * len(fil[0]) + list(WA) + [WA[-1]] * len(fil[1])
    s_all, r_all, c_all, w_all = np.array(s_all), np.array(r_all), np.array(c_all), np.array(w_all)
    keep = decimate(s_all, r_all, c_all, rc.get("tol", 0.00008))
    s_all, r_all, c_all, w_all = s_all[keep], r_all[keep], c_all[keep], w_all[keep]
    loc = np.zeros((len(s_all), n + 1, 3))
    for k in range(len(s_all)):
        dirs = np.stack([np.cos(w_all[k]), np.sin(w_all[k])], 1)
        pts = c_all[k] + r_all[k][:, None] * dirs
        pts = np.vstack([pts, pts[:1]])
        loc[k, :, 0] = s_all[k]
        loc[k, :, 1:] = pts
    G = loc @ E + o
    # chart: u = arc length around (mean over rings), v = arc length along
    du = np.linalg.norm(np.diff(G, axis=1), axis=2).mean(0)
    u = np.concatenate([[0], np.cumsum(du)])
    dv = np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1)
    v = np.concatenate([[0], np.cumsum(dv)])
    p = Patch(name, rc.get("mat", "steel"), bone, rc.get("src"))
    p.kind, p.G, p.u, p.v = "grid", G, u, v
    # caps: the fan over the first / last ring (a planar chart in the ring's own plane)
    caps = []
    for k, sgn in ((0, -1), (-1, 1)):
        ring = G[k, :-1]
        cen = ring.mean(0)
        if np.linalg.norm(ring - cen, axis=1).max() < 1e-5:
            continue
        q = Patch(name + ("_c0" if k == 0 else "_c1"), p.mat, bone, p.src)
        q.kind = "fan"
        q.ring, q.cen = ring, cen
        q.e1, q.e2 = E[1], E[2]
        q.flip = sgn < 0
        caps.append(q)
    return split_grid(p, rc.get("chart_max", 0.25)) + caps


def split_grid(p, vmax):
    """a long grid chart cut into pieces at most vmax metres along (they share the cut ring: the texels on both sides
    are baked from the same 3-D points, so the cut does not show) - one stock chart would not fit the atlas"""
    if p.v[-1] <= vmax:
        return [p]
    k = int(math.ceil(p.v[-1] / vmax))
    cuts = [0]
    for j in range(1, k):
        cuts.append(int(np.argmin(np.abs(p.v - p.v[-1] * j / k))))
    cuts.append(len(p.v) - 1)
    out = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b <= a:
            continue
        q = Patch("%s_%d" % (p.name, a), p.mat, p.bone, p.src)
        q.kind, q.G, q.u, q.v = "grid", p.G[a:b + 1], p.u, p.v[a:b + 1] - p.v[a]
        out.append(q)
    return out


def decimate(s, r, c, tol):
    """drop stations a straight interpolation of their neighbours reproduces within tol (m)"""
    keep = list(range(len(s)))
    changed = True
    while changed:
        changed = False
        i = 1
        while i < len(keep) - 1:
            a, b, m = keep[i - 1], keep[i + 1], keep[i]
            f = (s[m] - s[a]) / max(1e-12, s[b] - s[a])
            er = np.abs(r[a] + (r[b] - r[a]) * f - r[m]).max()
            ec = np.abs(c[a] + (c[b] - c[a]) * f - c[m]).max()
            if max(er, ec) < tol and s[b] - s[a] < 0.06:
                keep.pop(i)
                changed = True
            else:
                i += 1
    return np.array(keep)


# ----------------------------------------------------------------------------------------------- swept card parts
def thin(M):
    """Zhang-Suen thinning of a bool mask"""
    M = M.copy().astype(np.uint8)
    while True:
        changed = False
        for step in (0, 1):
            P = np.pad(M, 1)
            n = [P[:-2, 1:-1], P[:-2, 2:], P[1:-1, 2:], P[2:, 2:], P[2:, 1:-1], P[2:, :-2], P[1:-1, :-2], P[:-2, :-2]]
            B = sum(n)
            A = sum(((n[i] == 0) & (n[(i + 1) % 8] == 1)).astype(int) for i in range(8))
            if step == 0:
                c = (n[0] * n[2] * n[4] == 0) & (n[2] * n[4] * n[6] == 0)
            else:
                c = (n[0] * n[2] * n[6] == 0) & (n[0] * n[4] * n[6] == 0)
            rm = (M == 1) & (B >= 2) & (B <= 6) & (A == 1) & c
            if rm.any():
                M[rm] = 0
                changed = True
        if not changed:
            return M.astype(bool)


def morph(M, r):
    """binary closing with a (2r+1) square: bridges the gaps a noisy 64 px drawing leaves in a thin loop"""
    if r <= 0:
        return M

    def grow(X, k, op):
        Y = X.copy()
        for _ in range(k):
            P = np.pad(Y, 1, constant_values=(op == "and"))
            Z = [P[1:-1, 1:-1], P[:-2, 1:-1], P[2:, 1:-1], P[1:-1, :-2], P[1:-1, 2:], P[:-2, :-2], P[2:, 2:], P[:-2, 2:], P[2:, :-2]]
            Y = np.logical_or.reduce(Z) if op == "or" else np.logical_and.reduce(Z)
        return Y
    return grow(grow(M, r, "or"), r, "and")


def end_caps(X, rad, k=4):
    """round tube ends: rings stepping out along the tangent on a quarter circle"""
    if len(X) < 2:
        return X, rad
    out_x, out_r = [X], [rad]
    for end in (0, -1):
        t = X[end] - X[1 if end == 0 else -2]
        t /= max(1e-12, np.linalg.norm(t))
        r0 = rad[end]
        phi = np.linspace(0, math.pi / 2, k + 1)[1:]
        cx = X[end] + t[None] * (r0 * np.sin(phi))[:, None]
        cr = np.maximum(r0 * np.cos(phi), r0 * 0.05)
        if end == 0:
            out_x.insert(0, cx[::-1])
            out_r.insert(0, cr[::-1])
        else:
            out_x.append(cx)
            out_r.append(cr)
    return np.vstack(out_x), np.concatenate(out_r)


def keep_big(M, frac):
    """drop the connected pieces of a mask smaller than frac of the biggest"""
    lab = np.zeros(M.shape, int)
    n = 0
    sizes = []
    for y, x in np.argwhere(M):
        if lab[y, x]:
            continue
        n += 1
        st, cnt = [(y, x)], 0
        lab[y, x] = n
        while st:
            a, b = st.pop()
            cnt += 1
            for c, d in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if 0 <= c < M.shape[0] and 0 <= d < M.shape[1] and M[c, d] and not lab[c, d]:
                    lab[c, d] = n
                    st.append((c, d))
        sizes.append(cnt)
    if not sizes:
        return M
    big = max(sizes)
    keep = np.array([0] + [s >= frac * big for s in sizes], bool)
    return keep[lab]


def prune(S, spur):
    """remove skeleton branches shorter than spur pixels that end in a free end (thinning whiskers)"""
    S = S.copy()
    for _ in range(3):
        pts = set(map(tuple, np.argwhere(S)))
        nb = lambda p: [(p[0] + a, p[1] + b) for a in (-1, 0, 1) for b in (-1, 0, 1)
                        if (a or b) and (p[0] + a, p[1] + b) in pts]
        ends = [p for p in pts if len(nb(p)) == 1]
        cut = False
        for e in ends:
            path, prev, cur = [e], None, e
            while True:
                n_ = [q for q in nb(cur) if q != prev and q not in path]
                if len(n_) != 1 or len(nb(n_[0])) > 2:
                    break
                prev, cur = cur, n_[0]
                path.append(cur)
                if len(path) > spur:
                    break
            if len(path) <= spur:
                for q in path:
                    S[q] = False
                cut = True
        if not cut:
            break
    return S


def dist_in(M):
    """chessboard-ish distance to the mask edge (repeated erosion), in pixels"""
    D = np.zeros(M.shape, float)
    cur = M.copy()
    k = 0
    while cur.any():
        k += 1
        D[cur] = k
        P = np.pad(cur, 1)
        cur = cur & P[:-2, 1:-1] & P[2:, 1:-1] & P[1:-1, :-2] & P[1:-1, 2:]
    return D


def skel_paths(S):
    """the skeleton pixels as polylines (junctions split them; short spurs dropped by the caller)"""
    pts = set(map(tuple, np.argwhere(S)))
    nb = lambda p: [(p[0] + a, p[1] + b) for a in (-1, 0, 1) for b in (-1, 0, 1) if (a or b) and (p[0] + a, p[1] + b) in pts]
    deg = {p: len(nb(p)) for p in pts}
    seen_e, paths = set(), []
    starts = [p for p in pts if deg[p] != 2] or ([next(iter(pts))] if pts else [])
    for s in starts:
        for q in nb(s):
            if (s, q) in seen_e:
                continue
            path = [s, q]
            seen_e |= {(s, q), (q, s)}
            while deg[path[-1]] == 2 and path[-1] != s:
                nxt = [r for r in nb(path[-1]) if (path[-1], r) not in seen_e]
                if not nxt:
                    break
                seen_e |= {(path[-1], nxt[0]), (nxt[0], path[-1])}
                path.append(nxt[0])
            paths.append(path)
    return paths


def fill_holes(M):
    """M plus every pixel not reachable from the border through ~M"""
    out = np.zeros(M.shape, bool)
    st = [(y, x) for y in (0, M.shape[0] - 1) for x in range(M.shape[1]) if not M[y, x]]
    st += [(y, x) for x in (0, M.shape[1] - 1) for y in range(M.shape[0]) if not M[y, x]]
    for p in st:
        out[p] = True
    while st:
        a, b = st.pop()
        for c, d in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
            if 0 <= c < M.shape[0] and 0 <= d < M.shape[1] and not M[c, d] and not out[c, d]:
                out[c, d] = True
                st.append((c, d))
    return ~out


def card_sweep(name, V, UV, T, rgba, rc, bone):
    """an alpha card drawing a trigger guard (a loop + the trigger inside it, the FL Kar98) -> two real parts: the bow
    swept along the drawing's own outline (inset by half its drawn width, a flat rounded strip rc["width"] wide across
    the card) and the trigger swept along the skeleton of what the drawing has inside the loop"""
    h, w = rgba.shape[:2]
    up = rc.get("up", 4)
    al = Image.fromarray(rgba[:, :, 3]).filter(ImageFilter.GaussianBlur(rc.get("blur", 0.8)))
    A = np.asarray(al.resize((w * up, h * up), Image.BILINEAR)) >= rc.get("thr", 110)
    t = T[0]
    P3, U2 = V[t], UV[t]
    Minv = np.linalg.inv(np.array([U2[1] - U2[0], U2[2] - U2[0]]).T)

    def to3(uv):
        ab = (uv - U2[0]) @ Minv.T
        return P3[0] + ab[:, :1] * (P3[1] - P3[0]) + ab[:, 1:] * (P3[2] - P3[0])

    def px3(yx):
        yx = np.asarray(yx, float)
        return to3(np.stack([(yx[:, 1] + 0.5) / (w * up), (yx[:, 0] + 0.5) / (h * up)], 1))
    nrm = np.cross(P3[1] - P3[0], P3[2] - P3[0])
    nrm /= np.linalg.norm(nrm)
    px = float(np.linalg.norm(px3([[0, 1]]) - px3([[0, 0]])))
    A = keep_big(morph(A, rc.get("close", 3)), rc.get("minarea", 0.08))
    D = dist_in(A)
    thick = 2 * float(np.median(D[A])) * px                # the drawn bow width (in the card plane)
    # the bow's outer edge = the convex outline of the drawing (a 64 px drawing leaves gaps in the loop itself)
    Hh = hull2(np.argwhere(A).astype(float))
    c = Hh.mean(0)
    n = rc.get("ring", 64)
    ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
    r_out = ray_r(Hh[:, ::-1], c[::-1], ang)            # (x, y) order: angle 0 = +x (the card's u)
    loopxy = lambda r: np.stack([c[0] + r * np.sin(ang), c[1] + r * np.cos(ang)], 1)
    rk = gauss1d(np.concatenate([r_out[-8:], r_out, r_out[:8]])[:, None], 1.2)[8:-8, 0] - 0.5 * thick / px
    loop = loopxy(rk)
    loop = np.vstack([loop, loop[:1]])
    out = []
    q = Patch(name + "_bow", rc.get("mat", "steel"), bone, rc.get("src"))
    q.kind = "tube"
    q.X = px3(loop)
    q.rn = np.full(len(loop), rc.get("width", 0.0045) / 2)           # across the card
    q.rp = np.full(len(loop), thick / 2)                               # in the card plane
    q.nrm, q.sq = nrm, rc.get("square", 3.0)
    out.append(q)
    # the trigger: what the drawing holds well inside the bow
    yy, xx = np.mgrid[0:A.shape[0], 0:A.shape[1]]
    rr = np.hypot(yy - c[0], xx - c[1])
    th = np.arctan2(yy - c[0], xx - c[1]) % (2 * math.pi)
    rin = np.interp(th.ravel(), np.concatenate([[ang[-1] - 2 * math.pi], ang, [2 * math.pi]]),
                    np.concatenate([[rk[-1]], rk, [rk[0]]])).reshape(A.shape)
    keep = A & (rr < rin - 0.9 * thick / px)
    keep = keep_big(keep, 0.3)
    if keep.sum() > 20:
        S = prune(thin(keep), int(0.1 * max(A.shape)))
        paths = sorted(skel_paths(S), key=len)
        if paths:
            pp = np.array(paths[-1], float)
            st = rc.get("step", 6)
            pp = np.vstack([pp[:-1][::st], pp[-1:]])
            X = px3(pp)
            rad = np.array([D[int(a), int(b)] for a, b in pp]) * px
            X, rad = gauss1d(X, 0.7), np.maximum(gauss1d(rad[:, None], 1.0)[:, 0], px)
            # the drawn blade stops short of the stock: its upper end goes on to the bow's top line (the stock floor)
            i0 = 0 if np.linalg.norm(X[0] - px3([c - [rk.max(), 0]])[0]) < np.linalg.norm(X[-1] - px3([c - [rk.max(), 0]])[0]) else -1
            tgt = px3([[c[0] - r_out[np.argmin(np.abs(ang - 1.5 * math.pi))], pp[i0][1]]])[0]
            ext = np.linspace(X[i0], tgt, 4)[1:]
            if i0 == 0:
                X, rad = np.vstack([ext[::-1], X]), np.concatenate([np.full(3, rad[0]), rad])
            else:
                X, rad = np.vstack([X, ext]), np.concatenate([rad, np.full(3, rad[-1])])
            X, rad = end_caps(X, rad)
            tq = Patch(name + "_trig", rc.get("mat", "steel"), bone, rc.get("src"))
            tq.kind = "tube"
            tq.X, tq.rp, tq.rn = X, rad, rad * 0 + rc.get("trig_w", 0.0025) / 2 * (rad / rad.max())
            tq.nrm, tq.sq = nrm, rc.get("square", 3.0)
            out.append(tq)
    return out


def tube_grid(q, n=12):
    """rings of a rounded-rectangle profile (superellipse exponent q.sq) swept along q.X: half extent q.rn along the
    card normal, q.rp in the card plane"""
    X = q.X
    tan = np.gradient(X, axis=0)
    if len(X) > 3 and np.linalg.norm(X[0] - X[-1]) < 1e-9:     # a closed loop (the peep ring): no seam kink
        tan = np.roll(X[:-1], -1, axis=0) - np.roll(X[:-1], 1, axis=0)
        tan = np.vstack([tan, tan[:1]])
    tan /= np.maximum(1e-12, np.linalg.norm(tan, axis=1, keepdims=True))
    G = np.zeros((len(X), n + 1, 3))
    ang = np.linspace(0, 2 * math.pi, n + 1)
    e = 2.0 / q.sq
    ca, sa = np.cos(ang), np.sin(ang)
    sc, ss = np.sign(ca) * np.abs(ca) ** e, np.sign(sa) * np.abs(sa) ** e
    for i in range(len(X)):
        a = q.nrm - (q.nrm @ tan[i]) * tan[i]
        a /= max(1e-12, np.linalg.norm(a))
        b = np.cross(tan[i], a)
        G[i] = X[i] + (sc * q.rn[i])[:, None] * a + (ss * q.rp[i])[:, None] * b
    return G


def add_part(spec, ref):
    """spec: {"kind": "box" | "notch" | "hood", "c": [x, y, z], "size": [sx, sy, sz], ...} -> [(V, T)] in the disc frame
    (lofted like a disc piece by the caller). A coordinate is a number, a measured name ("muzzle", "bore_x",
    "barrel_top", ... see measure()) or [name, offset]."""
    def val(v):
        if isinstance(v, str):
            return ref[v]
        if isinstance(v, (list, tuple)):
            return ref[v[0]] + v[1]
        return v
    c = np.array([val(v) for v in spec["c"]], float)
    sx, sy, sz = spec["size"]
    out = []

    def box(c, sx, sy, sz):
        x0, x1, y0, y1, z0, z1 = c[0] - sx / 2, c[0] + sx / 2, c[1] - sy / 2, c[1] + sy / 2, c[2] - sz / 2, c[2] + sz / 2
        V = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1],
                      [x0, y1, z1]])
        T = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7],
                      [2, 7, 6], [3, 0, 4], [3, 4, 7]])
        return V, T
    if spec["kind"] == "box":
        out.append(box(c, sx, sy, sz))
    elif spec["kind"] == "notch":       # a leaf with a notch: two posts either side of the gap on a bar below it
        g, below = spec["gap"], spec["below"]
        side = (sx - g) / 2
        top = sz - below
        out.append(box(c + [-(g + side) / 2, 0, below / 2], side, sy, top))
        out.append(box(c + [(g + side) / 2, 0, below / 2], side, sy, top))
        out.append(box(c + [0, 0, -sz / 2 + below / 2], sx, sy, below))
    elif spec["kind"] == "hood":        # an open-bottom hood: two walls and a roof
        t = spec["wall"]
        out.append(box(c + [-(sx - t) / 2, 0, 0], t, sy, sz))
        out.append(box(c + [(sx - t) / 2, 0, 0], t, sy, sz))
        out.append(box(c + [0, 0, (sz - t) / 2], sx - 2 * t + 0.0004, sy, t))
    return out


# ----------------------------------------------------------------------------------------------- meshing + charts
def mesh_patch(p):
    """-> (V, T, chart uv in metres)"""
    if p.kind in ("grid", "tube"):
        G = p.G if p.kind == "grid" else tube_grid(p)
        nr, nc = G.shape[:2]
        if p.kind == "tube":
            du = np.linalg.norm(np.diff(G, axis=1), axis=2).mean(0)
            u = np.concatenate([[0], np.cumsum(du)])
            dv = np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1)
            v = np.concatenate([[0], np.cumsum(dv)])
            p.G, p.u, p.v = G, u, v
        V = G.reshape(-1, 3)
        U = np.stack(np.meshgrid(p.u, p.v), -1).reshape(-1, 2)
        T = []
        for i in range(nr - 1):
            for j in range(nc - 1):
                a, b, c, d = i * nc + j, i * nc + j + 1, (i + 1) * nc + j + 1, (i + 1) * nc + j
                T += [(a, b, c), (a, c, d)]
        T = np.array(T)
        return V, T, U
    ring, cen = p.ring, p.cen
    V = np.vstack([cen, ring])
    U = np.stack([(V - cen) @ p.e1, (V - cen) @ p.e2], 1)
    U = U - U.min(0)
    m = len(ring)
    T = np.array([(0, 1 + i, 1 + (i + 1) % m) for i in range(m)])
    return V, T, U


def orient(V, T, outward_ref):
    """flip triangles whose normal faces the piece's own centre (lofts are built CCW, but a frame can mirror)"""
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    c = V[T].mean(1)
    bad = ((c - outward_ref(c)) * n).sum(1) < 0
    T = T.copy()
    T[bad] = T[bad][:, ::-1]
    return T


def pack(sizes, W):
    """shelf packing: -> [(x, y)], height"""
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1])
    pos = [None] * len(sizes)
    x = y = sh = 0
    for i in order:
        w, h = sizes[i]
        if x + w + PAD > W:
            x, y, sh = 0, y + sh + PAD, 0
        pos[i] = (x, y)
        x += w + PAD
        sh = max(sh, h)
    return pos, y + sh


# ----------------------------------------------------------------------------------------------- bake
def closest_on_tris(Pq, A, B, C):
    """closest points of the query points on every triangle: -> (dist (q, t), bary (q, t, 3)) - Ericson 5.1.5,
    vectorised"""
    p = Pq[:, None, :]
    ab, ac, ap = B - A, C - A, p - A
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp = p - B
    d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    cp = p - C
    d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    den = np.where(np.abs(va + vb + vc) < 1e-30, 1e-30, va + vb + vc)
    v = vb / den
    w = vc / den
    u = 1 - v - w
    bary = np.stack([u, v, w], -1)
    # region cases (vertex / edge) by clamping: project onto edges when outside
    out = (u < 0) | (v < 0) | (w < 0)
    if out.any():
        best_d = np.full(out.shape, np.inf)
        best_b = np.zeros(out.shape + (3,))
        for (P0, P1, i0, i1) in ((A, B, 0, 1), (B, C, 1, 2), (C, A, 2, 0)):
            e = P1 - P0
            t = np.clip(((p - P0) * e).sum(-1) / np.maximum(1e-30, (e * e).sum(-1)), 0, 1)
            q = P0 + t[..., None] * e
            d = np.linalg.norm(p - q, axis=-1)
            bb = np.zeros(out.shape + (3,))
            bb[..., i0] = 1 - t
            bb[..., i1] = t
            m = d < best_d
            best_d = np.where(m, d, best_d)
            best_b = np.where(m[..., None], bb, best_b)
        bary = np.where(out[..., None], best_b, bary)
    Q = bary[..., :1] * A + bary[..., 1:2] * B + bary[..., 2:] * C
    return np.linalg.norm(p - Q, axis=-1), bary


def sample(img, uv):
    """bilinear, wrapped; img float (h, w, c); uv (n, 2) with v down (the disc's convention)"""
    h, w = img.shape[:2]
    x = uv[:, 0] * w - 0.5
    y = uv[:, 1] * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    g = lambda yy, xx: img[yy % h, xx % w]
    return (g(y0, x0) * (1 - fx) * (1 - fy) + g(y0, x0 + 1) * fx * (1 - fy) + g(y0 + 1, x0) * (1 - fx) * fy
            + g(y0 + 1, x0 + 1) * fx * fy)


def _hash3(i, j, k, seed):
    h = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def vnoise(P, seed):
    """trilinear value noise of 3-D points (lattice 1)"""
    f = np.floor(P).astype(np.int64)
    t = P - f
    t = t * t * (3 - 2 * t)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                wgt = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                out = out + wgt * _hash3(f[:, 0] + dx, f[:, 1] + dy, f[:, 2] + dz, seed)
    return out


def fbm(P, seed, oct=4):
    s, a, tot = 0.0, 1.0, 0.0
    for o in range(oct):
        s = s + a * vnoise(P * (2 ** o), seed + o)
        tot += a
        a *= 0.5
    return s / tot


def detail(mat, P, N, wear, seed):
    """the fine finish at the new resolution: a luminance factor (and a tint for bare steel). P metres, N normals."""
    if mat == "wood":
        # grain runs along the stock (y); growth rings around an axis offset below the gun; pores = stretched specks
        q = P * np.array([1.0, 0.07, 1.0])
        warp = fbm(q * np.array([180.0, 180.0, 180.0]), seed, 3) * 0.004
        rr = np.sqrt((P[:, 0] + 0.03) ** 2 + (P[:, 2] + 0.09) ** 2) + warp
        rings = 0.5 + 0.5 * np.sin(rr * 2 * math.pi * 260.0)
        rings = rings ** 3
        streak = fbm(P * np.array([2600.0, 90.0, 2600.0]), seed + 7, 3)
        pores = (vnoise(P * np.array([5200.0, 260.0, 5200.0]), seed + 11) > 0.83).astype(float)
        f = 1.0 - 0.16 * rings + 0.10 * (streak - 0.5) - 0.10 * pores
        f = f - 0.10 * wear              # handling wear darkens the oil finish at edges? no: lightens bare wood
        return f[:, None] * np.array([1.0, 1.0, 1.0]) + (0.14 * wear)[:, None] * np.array([0.55, 0.40, 0.22])
    # steel: a fine anisotropic machining / bluing variation, pitting, bright bare metal worn through at the edges
    brush = fbm(P * np.array([9000.0, 300.0, 9000.0]), seed + 3, 2)
    blot = fbm(P * 90.0, seed + 5, 3)
    pit = (vnoise(P * 7000.0, seed + 9) > 0.9).astype(float)
    f = 1.0 + 0.07 * (brush - 0.5) + 0.10 * (blot - 0.5) - 0.12 * pit
    return f[:, None] * np.ones(3) + (0.55 * wear)[:, None] * np.array([0.32, 0.33, 0.35])


def grain_frame(P, mat, fin):
    """[flgerguns] recipe finish "grain": wood whose grain runs along another axis than the gun's (the C96 grip): the
    points in the box are turned so that axis maps onto y before the wood detail (rings would cross the grip as stripes)"""
    if mat != "wood" or not fin:
        return P
    P = P.copy()
    for g in fin.get("grain", ()):
        m = _inbox_many(P, g["box"])
        if not m.any():
            continue
        a = np.asarray(g["axis"], float)
        a /= np.linalg.norm(a)
        e1 = np.cross(a, [0.0, 0.0, 1.0]) if abs(a[2]) < 0.9 else np.cross(a, [1.0, 0.0, 0.0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(e1, a)
        c = np.asarray(g.get("at", P[m].mean(0)), float)
        Q = P[m] - c
        P[m] = np.stack([Q @ e1, Q @ a, Q @ e2], 1)
    return P


def finish(f, mat, P, wear, fin, seed):
    """[flgerguns 2026-12-20] recipe "finish" on top of detail(): extra edge wear (bright worn steel / wood), seams
    (a dark joint line, or a weld bead with a rippled bright crown) on planes n.P = at inside a box, and grooves (the C96
    grip's horizontal ribs: a periodic dark band along an axis). f = the (k, 3) luminance factor; returns it changed."""
    if not fin:
        return f
    for g in fin.get("grain", ()):
        if mat == "wood" and g.get("soft") is not None:
            m = _inbox_many(P, g["box"])
            f[m] = 1.0 + (f[m] - 1.0) * g["soft"]
    if fin.get("wear"):
        tint = np.array([0.32, 0.33, 0.35]) if mat != "wood" else np.array([0.30, 0.22, 0.12])
        f = f + (fin["wear"] * wear)[:, None] * tint
    for sm in fin.get("seams", ()):
        m = _inbox_many(P, sm["box"])
        if not m.any():
            continue
        d = np.abs(P[m] @ np.asarray(sm["n"], float) - sm["at"])
        g = np.exp(-(d / sm["w"]) ** 2)
        if sm.get("bead"):
            rip = 0.5 + 0.5 * np.sin(P[m] @ np.asarray(sm.get("along", [0, 1, 0]), float) * 2 * math.pi / 0.0016)
            f[m] = f[m] * (1 - 0.35 * g * (1 - rip))[:, None] + (sm["bead"] * g * rip)[:, None] * 0.3
        f[m] = f[m] * (1 - sm.get("dark", 0.5) * np.exp(-(d / (sm["w"] * 0.45)) ** 2) * (0 if sm.get("bead") else 1))[:, None]
    for gr in fin.get("grooves", ()):
        if gr.get("mat") and gr["mat"] != mat:
            continue
        m = _inbox_many(P, gr["box"])
        if not m.any():
            continue
        t = P[m] @ np.asarray(gr["axis"], float)
        ph = (t / gr["pitch"]) % 1.0
        band = np.clip(1 - np.abs(ph - 0.5) / gr.get("width", 0.18), 0, 1)
        f[m] = f[m] * (1 - gr.get("depth", 0.45) * band)[:, None] + (gr.get("rim", 0.10) * np.exp(-((ph - 0.5 - gr.get("width", 0.18)) / 0.06) ** 2))[:, None]
    return f


def _inbox_many(P, b):
    return ((P[:, 0] >= b[0]) & (P[:, 0] <= b[1]) & (P[:, 1] >= b[2]) & (P[:, 1] <= b[3]) &
            (P[:, 2] >= b[4]) & (P[:, 2] <= b[5]))


# [flgerguns 2026-12-21] painted shape, as the stock skins carry it: the stock gun skins hold their own shading (texel
# luminance p95/p5 7-17, the converted FL Thompson 26) and the first rebuilds did not (Enfield 3.2, R713 1.8, Kar98 2.4),
# so wherever the entity light is flat (r_fastentlight 1, the engine default; a menu preview; deep shade) they read as
# a silhouette next to the stock Garand (bug-13678). Under the live r_fastentlight 0 the sphere light adds its own N.L on
# top, exactly as it does on the stock skins. A key from above and a little left / ahead, a fill, a tight highlight on
# steel; the per-material tone match below hands the disc's mean back, so only the spread changes.
PAINT = {"dir": [-0.35, 0.2, 1.0], "amb": 0.32, "key": 1.0, "spec": {"steel": 0.22, "wood": 0.06}, "pow": 18.0}


def painted_light(Ns, mat, pt):
    if not pt:
        return np.ones(len(Ns)), np.zeros(len(Ns))
    d = np.asarray(pt["dir"], float)
    d /= np.linalg.norm(d)
    ndl = Ns @ d
    sh = pt["amb"] + pt["key"] * np.clip(ndl, 0, 1) + 0.25 * pt["amb"] * np.clip(-ndl, 0, 1)
    # a highlight where the surface turns toward the key, seen from behind and above the gun (the first-person eye)
    v = np.array([0.0, -1.0, 0.45])
    hv = d + v / np.linalg.norm(v)
    hv /= np.linalg.norm(hv)
    spec = pt.get("spec", {}).get(mat, 0.0) * np.clip(Ns @ hv, 0, 1) ** pt.get("pow", 18.0)
    return sh, spec


def bake(patches, src, texel, seed=1, noao=False, palette=None, fin=None):
    """patches -> (atlas RGBA, [(V, T, chart metres)], texel). Every texel of a chart is a point on its patch
    (grid charts: bilinear in the ring / column grid; fans: barycentric); colour = disc colour x finish detail x AO."""
    meshes = [list(mesh_patch(p)) for p in patches]

    def sizes_for(tx):
        return [(max(2, int(math.ceil(m[2][:, 0].max() / tx)) + 2), max(2, int(math.ceil(m[2][:, 1].max() / tx)) + 2))
                for m in meshes]
    sizes = sizes_for(texel)
    pos, H = pack(sizes, ATLAS_W)
    while H > ATLAS_MAX:          # too much surface for the atlas: coarser texels
        texel *= math.sqrt(H / ATLAS_MAX) * 1.02
        sizes = sizes_for(texel)
        pos, H = pack(sizes, ATLAS_W)
    Hp = 1 << int(math.ceil(math.log2(max(H, 2))))
    W = ATLAS_W
    ao = vertex_ao(meshes)
    if noao:
        ao[:] = 1.0
    elif (fin or {}).get("ao") is not None:
        # [flgerguns] the disc-to-point AO has no visibility test: on a long flat-sided shell (the Enfield fore-end) the
        # opposite wall's faces print as cloudy blotches. A recipe can weaken it
        ao = 1.0 - fin["ao"] * (1.0 - ao)
    col = np.zeros((Hp, W, 3), np.float32)
    have = np.zeros((Hp, W), bool)
    tone = {}
    gmed = {}
    for mat in (fin or {}).get("clamp", {}):
        # one median per material over the whole gun (per part, neighbouring parts met at a visible tone step)
        pts = [disc_colour(mesh_patch(p_)[0], src[p_.src]) for p_ in patches if p_.mat == mat and p_.src in src]
        if pts:
            cc = np.vstack(pts)
            gmed[mat] = (np.median(cc, 0), float(np.median(cc.mean(1))))
    o = 0
    for pi, (p, (V, T, U), (x0, y0)) in enumerate(zip(patches, meshes, pos)):
        a_v = ao[o:o + len(V)]
        o += len(V)
        UVt = U / texel + 1.0 + np.array([x0, y0])
        p.uv = UVt / np.array([W, Hp])
        xy, idx, wts = texels_of(p, V, T, U, texel, x0, y0)
        if not len(xy):
            continue
        N = vertex_normals(V, T)
        P3 = (wts[..., None] * V[idx]).sum(1)
        Ns = (wts[..., None] * N[idx]).sum(1)
        Ns /= np.maximum(1e-12, np.linalg.norm(Ns, axis=1, keepdims=True))
        wear = (wts * vertex_wear(V, T, N, p)[idx]).sum(1)
        occ = (wts * a_v[idx]).sum(1)
        if palette and p.mat in palette:
            # [flgerguns] a recipe palette: the disc paint does not follow this mesh's UVs (the R713), so the colour is
            # a material's (the stock gun's blued steel / wood), the shading all from the finish detail and the AO
            c = np.tile(np.asarray(palette[p.mat], np.float32) / 255.0, (len(P3), 1))
        else:
            c = disc_colour_blocks(P3, xy, src[p.src], 3)
            cl = (fin or {}).get("clamp", {}).get(p.mat)
            if cl:
                # [flgerguns] the disc paints marks on the wood it cannot model (the Enfield's black wrist line, the grey
                # band of its middle barrel band): luminance held within [lo, hi] x this patch's median, hue kept
                lum = np.maximum(c.mean(1), 1e-4)
                mrgb, med = gmed.get(p.mat) or (np.median(c, 0), float(np.median(lum)))
                # the hue of a mark goes too (a grey band clamped to wood brightness still read grey): the part's median
                # colour carries the disc's luminance variation only
                c = mrgb[None, :] * (np.clip(lum, cl[0] * med, cl[1] * med) / med)[:, None]
            k = (fin or {}).get("contrast", {}).get(p.mat)
            if k:
                # [flgerguns] a flat-painted disc part (the Sten's grey steel): its painted shading pushed apart round the
                # part's median, so the welds / holes / highlights the disc drew read at the eye's distance
                mrgb = np.median(c, 0)
                c = np.clip(mrgb[None, :] + (c - mrgb[None, :]) * k, 0, 1)
        f = finish(detail(p.mat, grain_frame(P3, p.mat, fin), Ns, wear, seed), p.mat, P3, wear, fin, seed)
        if os.environ.get("FL_LOFT_DEBUG"):
            lc, lf = c.mean(1), f.mean(1)
            print("bake", p.name, p.mat, "c %.3f..%.3f med %.3f" % (lc.min(), lc.max(), np.median(lc)),
                  "f %.2f..%.2f" % (lf.min(), lf.max()), "occ %.2f..%.2f" % (occ.min(), occ.max()))
        sh, spec = painted_light(Ns, p.mat, (fin or {}).get("paint", PAINT))
        col[xy[:, 1], xy[:, 0]] = np.clip(c * f * (occ * sh)[:, None] + spec[:, None], 0, 1)
        have[xy[:, 1], xy[:, 0]] = True
        g = tone.setdefault(p.mat, [0.0, 0.0, []])
        g[0] += float(c.sum())
        g[1] += float(col[xy[:, 1], xy[:, 0]].sum())
        g[2].append(xy)
    # the finish detail and the contact shadow multiply the disc colour down: hand the mean tone back per material, so the
    # rebuild reads as bright as the disc texture it came from (the variation stays, the overall shade is the disc's)
    for mat, (sc_, sb_, xys) in tone.items():
        if sb_ > 0:
            xy = np.vstack(xys)
            col[xy[:, 1], xy[:, 0]] = np.clip(col[xy[:, 1], xy[:, 0]] * min(2.6 if (fin or {}).get("paint", PAINT) else 1.8, sc_ / sb_) *
                                              (fin or {}).get("lift", {}).get(mat, 1.0), 0, 1)
    col = dilate(col, have, 6)
    A = np.dstack([np.clip(col * 255 + 0.5, 0, 255).astype(np.uint8), np.full((Hp, W), 255, np.uint8)])
    return A, meshes, texel


def texels_of(p, V, T, U, texel, x0, y0):
    """the atlas texels a patch's chart covers -> (xy (k, 2), vertex index (k, m), weights (k, m))"""
    if p.kind in ("grid", "tube"):
        nr, nc = p.G.shape[:2]
        w_ = int(math.ceil(p.u[-1] / texel)) + 1
        h_ = int(math.ceil(p.v[-1] / texel)) + 1
        xs, ys = np.meshgrid(np.arange(w_), np.arange(h_))
        xs, ys = xs.ravel(), ys.ravel()
        u = np.clip((xs + 0.5 - 1.0) * texel, 0, p.u[-1])
        v = np.clip((ys + 0.5 - 1.0) * texel, 0, p.v[-1])
        j = np.clip(np.searchsorted(p.u, u, "right") - 1, 0, nc - 2)
        i = np.clip(np.searchsorted(p.v, v, "right") - 1, 0, nr - 2)
        fu = ((u - p.u[j]) / np.maximum(1e-12, p.u[j + 1] - p.u[j]))[:, None]
        fv = ((v - p.v[i]) / np.maximum(1e-12, p.v[i + 1] - p.v[i]))[:, None]
        idx = np.stack([i * nc + j, i * nc + j + 1, (i + 1) * nc + j, (i + 1) * nc + j + 1], 1)
        wts = np.hstack([(1 - fu) * (1 - fv), fu * (1 - fv), (1 - fu) * fv, fu * fv])
        return np.stack([xs + x0, ys + y0], 1), idx, wts
    UVt = U / texel + 1.0
    out_xy, out_i, out_w = [], [], []
    for t in T:
        a, b, c = UVt[t]
        lo = np.floor(np.minimum(np.minimum(a, b), c)).astype(int)
        hi = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
        xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        q = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
        M = np.array([b - a, c - a]).T
        if abs(np.linalg.det(M)) < 1e-12:
            continue
        l = (q - a) @ np.linalg.inv(M).T
        m = (l[:, 0] >= -0.02) & (l[:, 1] >= -0.02) & (l.sum(1) <= 1.02)
        if not m.any():
            continue
        l = np.clip(l[m], 0, 1)
        out_w.append(np.stack([np.clip(1 - l.sum(1), 0, 1), l[:, 0], l[:, 1]], 1))
        out_i.append(np.repeat(t[None], m.sum(), 0))
        out_xy.append(np.floor(q[m]).astype(int) + np.array([x0, y0]))
    if not out_xy:
        return np.zeros((0, 2), int), None, None
    xy = np.vstack(out_xy)
    _, k = np.unique(xy[:, 0] * 100000 + xy[:, 1], return_index=True)
    return xy[k], np.vstack(out_i)[k], np.vstack(out_w)[k]


def vertex_normals(V, T):
    N = np.zeros_like(V)
    f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for i in range(3):
        np.add.at(N, T[:, i], f)
    w = weld(V, 1e-6)                     # the seam column and the ring it closes share one normal
    S = np.zeros((w.max() + 1, 3))
    np.add.at(S, w, N)
    N = S[w]
    return N / np.maximum(1e-12, np.linalg.norm(N, axis=1, keepdims=True))


def vertex_wear(V, T, N, p):
    """edge wear: where the normal turns fast around the section (the rounded corners)"""
    if p.kind != "grid":
        return np.zeros(len(V))
    nr, nc = p.G.shape[:2]
    Ng = N.reshape(nr, nc, 3)[:, :-1]
    G = p.G[:, :-1]
    d = np.linalg.norm(np.roll(Ng, -1, 1) - np.roll(Ng, 1, 1), axis=2) / np.maximum(
        1e-9, np.linalg.norm(np.roll(G, -1, 1) - np.roll(G, 1, 1), axis=2))
    d = np.hstack([d, d[:, :1]])
    return np.clip((d - 300.0) / 900.0, 0, 1).ravel()


def disc_colour_blocks(P3, xy, s, blk):
    """disc_colour evaluated once per blk x blk texel block (at the mean point of the block's texels: the disc texture
    is ~10x coarser than the atlas), then bilinear between the block centres (a missing neighbour = this block)"""
    bx, by = xy[:, 0] // blk, xy[:, 1] // blk
    key = bx * 100000 + by
    uk, inv = np.unique(key, return_inverse=True)
    cnt = np.bincount(inv)
    Pm = np.stack([np.bincount(inv, P3[:, k]) for k in range(3)], 1) / cnt[:, None]
    c = disc_colour(Pm, s)
    lut = dict(zip(uk.tolist(), range(len(uk))))
    fx = (xy[:, 0] + 0.5) / blk - 0.5
    fy = (xy[:, 1] + 0.5) / blk - 0.5
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = (fx - x0)[:, None], (fy - y0)[:, None]
    own = c[inv]

    def get(xx, yy):
        k = np.array([lut.get(int(a * 100000 + b), -1) for a, b in zip(xx, yy)])
        out = own.copy()
        m = k >= 0
        out[m] = c[k[m]]
        return out
    return (get(x0, y0) * (1 - tx) * (1 - ty) + get(x0 + 1, y0) * tx * (1 - ty) + get(x0, y0 + 1) * (1 - tx) * ty
            + get(x0 + 1, y0 + 1) * tx * ty)


def disc_colour(P3, s, soft=0.0012):
    """the disc texture at the disc mesh's nearest faces, distance-weighted (a rounded corner blends its two faces)"""
    A, B, C = s["V"][s["T"][:, 0]], s["V"][s["T"][:, 1]], s["V"][s["T"][:, 2]]
    UA, UB, UC = s["UV"][s["T"][:, 0]], s["UV"][s["T"][:, 1]], s["UV"][s["T"][:, 2]]
    out = np.zeros((len(P3), 3))
    step = max(1, 2000000 // max(1, len(A)))
    for i in range(0, len(P3), step):
        q = P3[i:i + step]
        d, b = closest_on_tris(q, A, B, C)
        dm = d.min(1, keepdims=True)
        wgt = np.exp(-(d - dm) / soft) * (d - dm < 4 * soft)
        b = b * 0.85 + 0.05                  # 15 % toward the face centre: never the texels outside its UV island
        uv = b[..., :1] * UA + b[..., 1:2] * UB + b[..., 2:] * UC
        cs = sample(s["img"], uv.reshape(-1, 2)).reshape(len(q), len(A), -1)
        if cs.shape[-1] == 4:    # texels the disc keys out (alpha) do not vote
            wgt = wgt * (cs[..., 3] > 0.5)
            cs = cs[..., :3]
        out[i:i + step] = (wgt[..., None] * cs).sum(1) / np.maximum(1e-9, wgt.sum(1))[:, None]
    return out


def vertex_ao(meshes):
    """contact shadow at every vertex from every surface (disc-to-point occlusion, Bunnell 2005)"""
    allV, allT, offs = [], [], 0
    for V, T, U in meshes:
        allV.append(V)
        allT.append(T + offs)
        offs += len(V)
    V = np.vstack(allV)
    T = np.vstack(allT)
    N = np.vstack([vertex_normals(m[0], m[1]) for m in meshes])
    cen = V[T].mean(1)
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    area = np.linalg.norm(fn, axis=1) / 2
    fn = fn / np.maximum(1e-12, 2 * area)[:, None]
    occ = np.zeros(len(V))
    for i in range(0, len(V), 400):
        p = V[i:i + 400] + N[i:i + 400] * 0.0003
        d = cen[None] - p[:, None]
        r2 = (d * d).sum(-1) + 2.0 * area[None]      # an emitter is a disc, not a point: no speckle from near faces
        dn = d / np.sqrt(r2)[..., None]
        cr = np.clip((dn * N[i:i + 400, None]).sum(-1), 0, 1)
        ce = np.clip(-(dn * fn[None]).sum(-1), 0, 1)
        occ[i:i + 400] = (area[None] * cr * ce / (math.pi * r2 + area[None])).sum(1)
    ao = np.clip(1.0 - 0.8 * occ, 0.5, 1.0)
    # smooth over each grid patch (3 x 3 over the ring / column grid): the vertex AO is a contact shadow, not detail
    o = 0
    for V_, T_, U_ in meshes:
        n_ = len(V_)
        nc = int(round(U_[:, 0].size / max(1, len(np.unique(U_[:, 1])))))
        if nc * len(np.unique(U_[:, 1])) == n_ and nc > 2:
            g = ao[o:o + n_].reshape(-1, nc)
            for _ in range(2):
                gp = np.pad(g, 1, mode="edge")
                g = sum(gp[1 + a:1 + a + g.shape[0], 1 + b:1 + b + g.shape[1]] for a in (-1, 0, 1) for b in (-1, 0, 1)) / 9
            ao[o:o + n_] = g.ravel()
        o += n_
    return ao


def dilate(col, have, n):
    """grow every chart by n texels (mip bleed)"""
    c, h = col.copy(), have.copy()
    for _ in range(n):
        acc = np.zeros_like(c)
        cnt = np.zeros(h.shape)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            hs = np.roll(h, (dy, dx), (0, 1))
            acc += np.roll(c, (dy, dx), (0, 1)) * hs[..., None]
            cnt += hs
        g = (~h) & (cnt > 0)
        c[g] = acc[g] / cnt[g][:, None]
        h = h | g
    return c


# ----------------------------------------------------------------------------------------------- driver
def rebuild(disc, recipe, upscale=None, progress=lambda **kv: None):
    """disc = flguns.load_msh() result ({"parts", "tex"}); recipe = MSH[key]["hq"]:
        pieces: [dict(box=[x0, x1, y0, y1, z0, z1], <loft rc> | card=dict(...), bone)] - the FIRST box a disc piece's
                bbox centre falls in decides its recipe; a piece in no box keeps the default loft
        default: <loft rc>
        add: [add_part specs]
        upscale(img uint8 RGBA) -> uint8 RGBA (4x): the converter's ESRGAN; None = bicubic
    -> {"parts", "tex", "report"}"""
    src, pieces = {}, []
    texs = {}
    for pi, part in enumerate(disc["parts"]):
        w, h, rgba = disc["tex"][part["tex"]]
        img = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)
        if part["tex"] not in texs:
            up = None
            if upscale is not None:
                try:
                    up = upscale(img)
                except Exception:
                    up = None
            if up is None:
                up = np.asarray(Image.fromarray(img).resize((w * 4, h * 4), Image.BICUBIC))
            if recipe.get("disc_blur"):     # the disc is the TONE layer: its texel staircase must not print at 0.5 mm
                up = np.asarray(Image.fromarray(up).filter(ImageFilter.GaussianBlur(recipe["disc_blur"] * 4)))
            texs[part["tex"]] = up.astype(np.float32) / 255.0
        V, T, UV = np.asarray(part["V"], float), np.asarray(part["T"], int), np.asarray(part["UV"], float)
        lab = components(V, T)
        bone = np.asarray(part["bone"])
        for c in sorted(set(lab)):
            # [flgerguns] "cuts": a one-piece AI body (the MG42's jacket + receiver + grip + stock is ONE shell) is split by
            # triangle centroid into the boxes given, so each part gets its own loft (a section hull across the whole
            # body would web the grip to the receiver and fill the stock's step)
            groups = [T[lab == c]]
            for cb in recipe.get("cuts", ()):
                nxt = []
                for G in groups:
                    ce = V[G].mean(1)
                    inn = ((ce[:, 0] >= cb[0]) & (ce[:, 0] <= cb[1]) & (ce[:, 1] >= cb[2]) & (ce[:, 1] <= cb[3]) &
                           (ce[:, 2] >= cb[4]) & (ce[:, 2] <= cb[5]))
                    nxt += [G[inn], G[~inn]] if inn.any() and (~inn).any() else [G]
                groups = nxt
            for Tc in groups:
                nm = "p%d_%d" % (pi, len(pieces))
                src[nm] = dict(V=V, T=Tc, UV=UV, img=texs[part["tex"]], rgba=img)
                pieces.append((nm, V, Tc, UV, img, "bolt" if (bone[np.unique(Tc)] == "bolt").all() else "weapon"))
    patches, rep = [], {"pieces": len(pieces)}
    for nm, V, Tc, UV, img, bone in pieces:
        bb = V[np.unique(Tc)]
        cc = (bb.min(0) + bb.max(0)) / 2
        rc = dict(recipe.get("default", {}))
        for pc in recipe.get("pieces", []):
            x0, x1, y0, y1, z0, z1 = pc["box"]
            if x0 <= cc[0] <= x1 and y0 <= cc[1] <= y1 and z0 <= cc[2] <= z1:
                rc = dict(rc, **{k: v for k, v in pc.items() if k != "box"})
                break
        rc["src"] = nm
        bone = rc.get("bone", bone)
        if os.environ.get("FL_LOFT_DEBUG"):
            print("piece", nm, "tris", len(Tc), "min", bb.min(0).round(4).tolist(), "max", bb.max(0).round(4).tolist(),
                  "mat", rc.get("mat"), "round", rc.get("round"), "drop" if rc.get("drop") else "")
        if rc.get("drop"):
            continue
        if rc.get("scale"):          # [flgerguns] a piece drawn too fat on the disc (the R713 magazine): scaled about its centre
            ix = np.unique(Tc)
            n0 = len(V)
            ce = V[ix].mean(0)
            add = ce + (V[ix] - ce) * np.asarray(rc["scale"], float)
            V = np.vstack([V, add])
            mp = np.full(n0, -1)
            mp[ix] = n0 + np.arange(len(ix))
            Tc = mp[Tc]
            UV = np.vstack([UV, UV[ix]])
            src[nm] = dict(src[nm], V=V, T=Tc, UV=UV)
        if rc.get("thick"):          # [flgerguns] a flat card (a trigger, a swivel): given a thickness across x to loft
            ix = np.unique(Tc)
            if np.ptp(V[ix, 0]) < rc["thick"]:
                n0 = len(V)
                add = V[ix].copy()
                add[:, 0] += rc["thick"]
                V = np.vstack([V, add])
                mp = np.full(n0, -1)
                mp[ix] = n0 + np.arange(len(ix))
                Tc = np.vstack([Tc, mp[Tc][:, ::-1]])
                V = V.copy()
                V[ix, 0] -= rc["thick"] / 2
                V[n0:, 0] -= rc["thick"] / 2
                src[nm] = dict(src[nm], V=V, T=Tc, UV=np.vstack([UV, UV[ix]]))
        if rc.get("card"):
            patches += card_sweep(nm, V, UV, Tc, img, dict(rc, **rc["card"]), bone)
        else:
            patches += loft(nm, V, Tc, rc, bone)
    if recipe.get("sights"):
        for k, item in enumerate(sights(recipe["sights"], patches)):
            nm = "sight%d" % k
            if isinstance(item, Patch):          # a part built directly (the hood hoop): only its colour source
                Va = item.X
            else:
                Va, Ta, rca = item
            # the blades are blued steel: their colour comes from the barrel's disc piece (the nearest piece to the rear
            # leaf is the wood, which painted it brown), and no section smoothing (it rounds a blade into a peak)
            bx = recipe["sights"]["barrel"]
            pool = [s_ for s_ in src if not s_.startswith(("sight", "add")) and
                    _inbox(src[s_]["V"][np.unique(src[s_]["T"])].mean(0), bx)] or list(src)
            near = min(pool, key=lambda s_: np.linalg.norm(src[s_]["V"][np.unique(src[s_]["T"])] - Va.mean(0), axis=1).min())
            src[nm] = src[near]
            if isinstance(item, Patch):
                item.name, item.src = nm, nm
                patches.append(item)
                continue
            rc = dict(recipe.get("default", {}), sig=0.0, **rca)
            rc["n"] = max(rc.get("n", 12), 40)       # radial sampling of a thin tall blade: 12 rays cut it to a peak
            rc["src"] = nm
            patches += loft(nm, Va, Ta, rc, "weapon")
    ref = measure(disc, recipe)
    for k, ad in enumerate(recipe.get("add", [])):
        for j, (Va, Ta) in enumerate(add_part(ad, ref)):
            nm = "add%d_%d" % (k, j)
            # an added part takes its colour from the disc piece nearest it (the barrel's steel for the sights)
            near = min(src, key=lambda s_: np.linalg.norm(src[s_]["V"][np.unique(src[s_]["T"])] - Va.mean(0), axis=1).min())
            src[nm] = src[near]
            rc = dict(recipe.get("default", {}), **{k_: v for k_, v in ad.items() if k_ in ("round", "cap", "ds", "n", "mat", "sig", "axis")})
            rc["src"] = nm
            patches += loft(nm, Va, Ta, rc, ad.get("bone", "weapon"))
    progress(step="guns_hq", patches=len(patches))
    A, meshes, texel = bake(patches, src, recipe.get("texel", TEXEL), recipe.get("seed", 1), recipe.get("noao", False),
                            recipe.get("palette"), recipe.get("finish"))
    tn = recipe.get("tex", "hq")
    out = {"parts": [], "tex": {tn: (A.shape[1], A.shape[0], A.tobytes())}}
    # one part per bone (flgunfit makes a surface per part and chunk; a model may carry 32 surfaces in all)
    acc = {}
    for p, (V, T, U) in zip(patches, meshes):
        ctr = V.mean(0)
        T = orient(V, T, lambda c, ctr=ctr, p=p: _inner(c, p, ctr))
        a = acc.setdefault(p.bone, {"V": [], "UV": [], "T": [], "N": [], "n": 0})
        a["V"].append(V)
        a["UV"].append(p.uv)
        a["N"].append(vertex_normals(V, T))
        a["T"].append(T + a["n"])
        a["n"] += len(V)
    for bone, a in sorted(acc.items()):
        V = np.vstack(a["V"])
        out["parts"].append({"tex": tn, "V": V, "UV": np.vstack(a["UV"]), "T": np.vstack(a["T"]), "N": np.vstack(a["N"]),
                             "bone": [bone] * len(V)})
    rep.update(patches=len(patches), tris=int(sum(len(m[1]) for m in meshes)), verts=int(sum(len(m[0]) for m in meshes)),
               atlas=A.shape[:2], texel_mm=round(texel * 1000, 3))
    if recipe.get("sights"):        # the added blades' aim points (disc frame) for flgunsight's "given" feature
        out["sights"] = {"F": list(sights.last["F"]), "R": list(sights.last["R"])}
    out["report"] = rep
    return out


def _inner(c, p, ctr):
    """the point a face should face away from: the loft axis (grid / caps) or the tube's spine"""
    if p.kind == "grid":
        G = p.G
        ax = G.mean(1)                                  # ring centres
        k = np.argmin(((c[:, None] - ax[None]) ** 2).sum(-1), 1)
        return ax[k]
    if p.kind == "tube":
        k = np.argmin(((c[:, None] - p.X[None]) ** 2).sum(-1), 1)
        return p.X[k]
    # a cap faces out along the axis: away from the patch it closes
    return ctr - (p.cen - ctr) - (np.cross(p.e1, p.e2) * (1 if not p.flip else -1)) * 1.0


def _inbox(P, b):
    return (b[0] <= P[0] <= b[1]) and (b[2] <= P[1] <= b[3]) and (b[4] <= P[2] <= b[5])


def _boxmesh(c, ex, ey, ez, sx, sy, sz):
    """a box centred on c with edge axes ex (lateral), ey (along the bore), ez (up)"""
    o = []
    for z in (-1, 1):
        for y in (-1, 1):
            for x in (-1, 1):
                o.append(c + ex * x * sx / 2 + ey * y * sy / 2 + ez * z * sz / 2)
    V = np.array(o)[[0, 1, 3, 2, 4, 5, 7, 6]]
    T = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7],
                  [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    return V, T


def sights(sp, patches):
    """[deviation: the AI mesh has no sights] a front post under a hood near the muzzle and a rear leaf with a notch,
    placed on the rebuilt barrel's own axis (ring centres of the barrel loft, line fit), the notch bottom on the line
    through the post top parallel to the bore. sp: {"barrel": box, "rear_on": box, "front": {...}, "rear": {...}}
    (metres; the box picks the patch by its source piece centre) -> [(V, T, loft rc)]"""
    inb = lambda P, b: (b[0] <= P[0] <= b[1]) and (b[2] <= P[1] <= b[3]) and (b[4] <= P[2] <= b[5])
    bar = [p for p in patches if p.kind == "grid" and inb(p.G.reshape(-1, 3).mean(0), sp["barrel"])]
    C = np.vstack([p.G.mean(1) for p in bar])
    C = C[np.argsort(C[:, 1])]
    m = C.mean(0)
    u = np.linalg.svd(C - m)[2][0]
    u = u if u[1] > 0 else -u
    if sp.get("level"):     # [flgerguns] the AI mesh's barrel is modelled rising (the R713: 2.9 deg): sight on the mesh axis
        u = np.array([0.0, 1.0, 0.0])
    r = float(np.mean([np.linalg.norm(p.G[:, :-1] - p.G.mean(1)[:, None], axis=2).mean() for p in bar]))
    muz = m + u * ((C[:, 1].max() - m[1]) / u[1])
    ex = np.array([1.0, 0, 0])
    ez = np.cross(ex, u)
    ez /= np.linalg.norm(ez)
    if ez[2] < 0:
        ez = -ez
    out = []
    f = dict(sp["front"])
    pc = muz - u * f.get("back", 0.0)
    # the AI mesh's handguard stands higher over the bore than a real Kar98k's: the front sight base grows until the post
    # top clears the front half of the gun (else the line through the notch would run through the wood)
    Pall = np.vstack([p.G.reshape(-1, 3) for p in patches if p.kind == "grid"])
    lat = np.abs((Pall - m) @ ex)
    axm = (muz - Pall) @ u                       # distance back from the muzzle
    hz = (Pall - m) @ ez
    if f.get("top") is not None:
        # [flgerguns] the mesh has its own front sight (the MG42's post): aim at its top, build no front parts. "top" =
        # a point, or {"box": [...]}: the highest rebuilt vertex in that box
        if isinstance(f["top"], dict):
            Pb = Pall[[_inbox(P, f["top"]["box"]) for P in Pall]]
            ftop = Pb[np.argmax((Pb - m) @ ez)]
            f["top"] = ftop
        ftop = np.asarray(f["top"], float)
        post_top = float((ftop - m) @ ez)
        f.setdefault("back", float((muz - ftop) @ u))
        f.setdefault("base_l", 0.0)
    else:
        k = (lat < f.get("strip", 0.004)) & (axm > f["back"] + f["base_l"] / 2) & (axm < f.get("span", 0.5))
        if k.any():
            f["base_h"] = max(f["base_h"], float(hz[k].max()) + f.get("clear", 0.002) - r - f["post_h"])
        # the ramp the post stands on, the post, the hood (two walls and a roof)
        out.append(_boxmesh(pc + ez * (r + f["base_h"] / 2 - 0.0005), ex, u, ez, f["base_w"], f["base_l"], f["base_h"] + 0.001) +
                   ({"round": 0.0008, "n": 16},))
        post_top = r + f["base_h"] + f["post_h"]
        out.append(_boxmesh(pc + ez * (r + f["base_h"] + f["post_h"] / 2 - 0.0003), ex, u, ez, f["post_w"], f["post_l"],
                            f["post_h"] + 0.0006) + ({"round": 0.0003, "n": 12, "axis": "pca"},))
        for sx in (-1, 1) if f.get("wings") else ():     # [flgerguns] the No. 4's front protectors: two plates
            out.append(_boxmesh(pc + ex * sx * f["wings"] + ez * (r + (f["base_h"] + f["post_h"] + 0.001) / 2), ex, u, ez,
                                f.get("hood_t", 0.0012), f["base_l"], f["base_h"] + f["post_h"] + 0.001) +
                       ({"round": 0.0004, "n": 12},))
        if f.get("hood", True):      # [flgerguns] the MG42 post stands bare
            hw, hh, ht = f["hood_w"], f["hood_h"], f["hood_t"]
            hb = r + f["base_h"]
            # the hood: ONE sheet-steel hoop (a strap swept over the post: straight legs, a half-round top of even wall
            # thickness), not three boxes - lofted boxes met in a collapsed vertex at the roof (coordinator QA 2026-12-20)
            rm = hw / 2 - ht / 2                                   # the strap's mid-line radius
            zc = hb + hh - hw / 2                                  # the arch centre height above the bore
            # the legs stand on the barrel (sunk 0.5 mm into it), not in the air either side of the narrower base
            legs = np.linspace(min(hb, math.sqrt(max(r * r - rm * rm, 0.0))) - 0.0005, zc, 5)
            ph = np.linspace(0.0, math.pi, f.get("hood_seg", 12) + 1)
            spine = ([pc + ex * rm + ez * z for z in legs] +
                     [pc + ex * (rm * math.cos(a)) + ez * (zc + rm * math.sin(a)) for a in ph[1:-1]] +
                     [pc - ex * rm + ez * z for z in legs[::-1]])
            q = Patch("hood", "steel", "weapon", None)
            q.kind = "tube"
            q.X = np.array(spine)
            q.rn = np.full(len(spine), f["hood_l"] / 2)            # along the bore
            q.rp = np.full(len(spine), ht / 2)                     # the wall
            q.nrm, q.sq = u.copy(), 4.0
            out.append(q)
    q = sp["rear"]
    pr = m + u * ((q["y"] - m[1]) / u[1])
    d = float((muz - pr) @ u)
    notch_h = post_top - d * q.get("converge", 0.0)                       # height above the bore at the leaf
    # the sight line must clear the gun: the AI mesh's handguard and receiver stand higher than its barrel, so a notch at
    # the post's height would sight THROUGH the wood. Raise the notch until the line post top -> notch bottom, and its
    # extension back to the butt (where the eye is), clears every rebuilt vertex in the strip under it by "clear" metres
    ax = (Pall - pr) @ u
    lat = np.abs((Pall - pr) @ ex)
    hz = (Pall - m) @ ez
    sel = (lat < q.get("strip", 0.004)) & (ax > q["len"]) & (ax < d - f["back"] - f["base_l"] / 2) | \
          (lat < q.get("strip", 0.004)) & (ax < -q["len"])
    if sel.any():
        a = ax[sel] / d
        need = (hz[sel] + q.get("clear", 0.0006) - post_top * a) / (1 - a)
        notch_h = max(notch_h, float(need.max()))
    base = [p for p in patches if p.kind == "grid" and inb(p.G.reshape(-1, 3).mean(0), sp["rear_on"])]
    P = np.vstack([p.G.reshape(-1, 3) for p in base]) if base else C
    near = P[np.abs((P - pr) @ u) < q["len"]]
    floor = float(((near - pr) @ ez).max()) if len(near) else r
    # the aim line runs across the SHOULDERS (the ear tops) so the whole post shows in the notch: ears up to notch_h,
    # the notch bottom notch_d below them
    if q.get("kind") == "peep":
        # [flgerguns] an aperture (the Sten's and the No. 4 Lee-Enfield's peep): a ring of even wall around the aim line on
        # a stem from the receiver; the aim point is the ring centre
        hole, wall = q["hole"], q["wall"]
        c = pr + ez * notch_h
        rm = hole / 2 + wall / 2
        ph = np.linspace(0.0, 2 * math.pi, q.get("seg", 16) + 1)
        ring = Patch("peep", "steel", "weapon", None)
        ring.kind = "tube"
        ring.X = np.array([c + ex * (rm * math.cos(a)) + ez * (rm * math.sin(a)) for a in ph])
        ring.rn = np.full(len(ring.X), q["len"] / 2)
        ring.rp = np.full(len(ring.X), wall / 2)
        ring.nrm, ring.sq = u.copy(), 4.0
        out.append(ring)
        top = notch_h - hole / 2 - wall * 0.5
        out.append(_boxmesh(pr + ez * ((floor + top) / 2 - 0.0003), ex, u, ez, q.get("stem_w", 0.004), q["len"],
                            top - floor + 0.0006) + ({"round": 0.0004, "n": 12},))
        for sx in (-1, 1) if q.get("wings") else ():       # side protectors (the No. 4's), as tall as the ring
            out.append(_boxmesh(pr + ex * sx * q["wings"] + ez * ((floor + notch_h + rm) / 2), ex, u, ez, wall, q["len"] * 1.6,
                                notch_h + rm - floor) + ({"round": 0.0004, "n": 12},))
        F = ftop if f.get("top") is not None else muz - u * f["back"] + ez * post_top
        sights.last = dict(F=np.asarray(F).tolist(), R=c.tolist(), bore_r=r)
        return out
    side = (q["w"] - q["gap"]) / 2
    for sx in (-1, 1):
        Ve, Te = _boxmesh(pr + ex * sx * (q["gap"] + side) / 2 + ez * ((floor + notch_h) / 2 - 0.0003), ex, u, ez, side,
                          q["len"], notch_h - floor + 0.0006)
        # sloped shoulders like the Kar98k leaf (and the stock gun's): the outer top edge drops, so the ears block
        # less of the picture than two square slabs
        Ve = Ve.copy()
        Ve[[5, 6] if sx > 0 else [4, 7]] -= ez * min(side * q.get("shoulder", 0.0), 0.6 * (notch_h - floor))
        out.append((Ve, Te, {"round": 0.0004, "n": 12}))
    nb = notch_h - q["notch_d"]
    out.append(_boxmesh(pr + ez * ((floor + nb) / 2 - 0.0003), ex, u, ez, q["w"], q["len"],
                        nb - floor + 0.0006) + ({"round": 0.0004, "n": 12},))
    F = ftop if f.get("top") is not None else muz - u * f["back"] + ez * post_top
    sights.last = dict(F=np.asarray(F).tolist(), R=(pr + ez * notch_h).tolist(), bore_r=r)
    return out


def measure(disc, recipe):
    """named reference values a recipe can place added parts by: muzzle (max y), bore_x, barrel_top (the max z of the
    barrel box at the muzzle)"""
    V = np.vstack([np.asarray(p["V"], float) for p in disc["parts"]])
    ref = {"muzzle": float(V[:, 1].max()), "butt": float(V[:, 1].min())}
    bx = recipe.get("barrel_box")
    if bx:
        m = (V[:, 0] >= bx[0]) & (V[:, 0] <= bx[1]) & (V[:, 1] >= bx[2]) & (V[:, 1] <= bx[3]) & (V[:, 2] >= bx[4]) & (V[:, 2] <= bx[5])
        B = V[m]
        ref.update(bore_x=float((B[:, 0].min() + B[:, 0].max()) / 2), barrel_top=float(B[:, 2].max()),
                   bore_z=float((B[:, 2].min() + B[:, 2].max()) / 2), barrel_r=float((B[:, 2].max() - B[:, 2].min()) / 2))
    return ref


# ----------------------------------------------------------------------------------------------- recipes
# key (flguns.MSH key) -> rebuild recipe. Boxes are the disc mesh's own metres (x right, y forward, z up), matched against
# each disc piece's bbox centre in order; bone "bolt" = the handle (flgunfit bolt_knob moves it onto the base knob),
# "boltbody" = the parts that ride the base bolt bone unshifted (bolt body, shroud, cocking piece)
RECIPES = {
    # [flgerguns 2026-12-20] the portable MG42 from the mounted gun's AI mesh (mg42gun.msh, flipped to +y = muzzle, bipod
    # folded by flguns MSH): the one-shell body is cut into flash hider / jacket / receiver / grip / stock; the disc's own
    # tall front post is kept and aimed at; its folded-flat rear leaf is replaced by a raised notched leaf
    "mg42": {
        "tex": "mg42_hq", "seed": 42, "disc_blur": 0.7,
        # [bug-13678] disc steel median 21 read black in hand beside the stock Garand (37): lifted x1.3, a listed deviation
        "finish": {"lift": {"steel": 1.3}},
        "default": {"mat": "steel", "round": 0.0015, "cap": 0.001, "ds": 0.004, "n": 20, "tol": 0.0003, "sig": 0.004},
        "cuts": [[-1, 1, 0.115, 1, -1, 1],                 # flash hider + muzzle
                 [-1, 1, -0.44, 0.115, 0.262, 1],          # jacket
                 [-1, 1, -0.80, -0.44, 0.272, 1],          # receiver + feed cover
                 [-1, 1, -0.80, -0.50, -1, 0.272],         # pistol grip + trigger housing
                 [-1, 1, -2, -0.80, -1, 1]],               # stock
        "pieces": [
            {"box": [-0.05, 0.05, -0.41, -0.30, 0.315, 0.36], "drop": True},     # the folded-flat rear leaf (replaced)
            {"box": [-0.015, 0.015, -0.002, 0.10, 0.33, 0.40], "drop": True},    # the 9 mm thick front post (replaced)
            {"box": [-0.05, 0.05, 0.115, 0.4, 0.2, 0.4], "round": "circle", "n": 24, "cap": 0.002},   # flash hider
            {"box": [-0.05, 0.05, -0.44, 0.115, 0.262, 0.4], "round": "circle", "n": 28},             # jacket
            {"box": [-0.06, 0.06, -2, -0.80, -1, 1], "round": 0.004, "sig": 0.006, "n": 28},          # stock
        ],
        "sights": {"barrel": [-0.05, 0.05, -0.44, 0.115, 0.262, 0.4], "rear_on": [-0.05, 0.05, -0.44, 0.115, 0.262, 0.4],
                   "front": {"back": 0.06, "base_w": 0.006, "base_l": 0.016, "base_h": 0.01, "post_w": 0.0025,
                             "post_l": 0.004, "post_h": 0.02, "hood": False, "span": 0.3,
                             "clear": 0.03},   # the MG42 post stands well clear of the jacket (the disc post: 4.4 cm)
                   "rear": {"y": -0.36, "w": 0.016, "gap": 0.003, "notch_d": 0.003, "shoulder": 0.35, "len": 0.006}},
    },
    # [flgerguns 2026-12-20] the Mauser Schnellfeuer (EnemyMauserR713.msh, 5_3): all blued steel on the disc (its paint
    # does not follow its UVs: the bake takes a heavily blurred tone). The frame shell is cut into grip / trigger guard /
    # frame so the guard keeps its opening; the disc's tangent leaf (no notch modelled) is replaced by a notched leaf,
    # its front blade (its top level with the receiver: hidden from the eye) by a blade on a raised base
    "r713": {
        "tex": "r713_hq", "seed": 713, "disc_blur": 2.0,
        # [coordinator QA 2026-12-20] the disc paint does not follow this mesh's UVs (UVs -1.1..2.8 over a 128 x 64
        # side-view sheet, no affine fit), so the colour is the STOCK C96's: blued steel + an oiled walnut grip with its
        # ribs - a listed deviation. The palette is the stock C96 texture's measured means, not disc data
        "palette": {"steel": [45, 46, 50], "wood": [59, 38, 22]},
        "finish": {"wear": 0.45,
                   "seams": [{"box": [-1, 1, -0.07, 0.085, 0.092, 0.108], "n": [0, 0, 1], "at": 0.0995, "w": 0.0006,
                              "dark": 0.55}],                                           # frame / receiver joint
                   "grain": [{"box": [-1, 1, -0.13, -0.028, -0.03, 0.08], "axis": [0, 0.68, 0.73],
                              "at": [0.0, -0.07, 0.035], "soft": 0.35}],
                   "grooves": [{"box": [-1, 1, -0.13, -0.028, -0.03, 0.08], "axis": [0, 0.68, 0.73], "mat": "wood",
                                "pitch": 0.0042, "depth": 0.55, "width": 0.24}]},          # the grip's ribs
        "default": {"mat": "steel", "round": 0.0008, "cap": 0.0006, "ds": 0.0015, "n": 20, "tol": 0.00015, "sig": 0.002},
        "cuts": [[-1, 1, 0.072, 1, 0.09, 1],               # barrel (one shell with the receiver on the disc)
                 [-1, 1, 0.072, 0.10, 0.09, 1],            # its tapered breech end (kept out of the bore line fit)
                 [-1, 1, -0.03, -0.016, -1, 0.0695],       # trigger guard loop: rear arm,
                 [-1, 1, -0.016, 0.009, -1, 0.0695],       # bottom bar,
                 [-1, 1, 0.009, 0.016, -1, 0.0695],        # front arm (one loft across the loop webs its opening)
                 [-1, 1, -1, -0.03, -1, 0.075]],           # grip
        "pieces": [
            {"box": [-0.02, 0.02, -0.065, -0.03, 0.105, 0.14], "drop": True},      # the tangent leaf (replaced)
            {"box": [-0.02, 0.02, 0.10, 0.25, 0.09, 0.14], "round": "circle", "n": 20, "cap": 0.0008},   # barrel
            {"box": [-0.02, 0.02, 0.19, 0.21, 0.12, 0.14], "drop": True},           # the front blade (too low: replaced)
            {"box": [-0.02, 0.02, -0.12, -0.03, -0.02, 0.075], "mat": "wood", "round": 0.004, "sig": 0.005, "n": 28,
             "axis": "pca"},                                                                               # grip (slanted)
            {"box": [-0.02, 0.02, 0.016, 0.06, -0.02, 0.05], "bone": "magazine", "round": 0.0035, "scale": [0.8, 0.8, 1.0]},  # box magazine: slimmer
            {"box": [-0.004, 0.0, -0.02, -0.01, 0.055, 0.078], "thick": 0.003, "round": 0.0008},         # trigger (a card)
            {"box": [-0.02, 0.02, -0.03, 0.02, 0.045, 0.065], "round": 0.0008},                          # guard rear arm / bar
            {"box": [-0.02, 0.02, 0.005, 0.02, 0.065, 0.078], "round": 0.0008},                          # guard front arm
            {"box": [-0.02, 0.02, -0.08, 0.065, 0.04, 0.102], "round": 0.007, "sig": 0.006, "n": 32},   # frame + magazine housing
            {"box": [-0.02, 0.02, -0.06, 0.085, 0.098, 0.134], "round": 0.003, "sig": 0.003, "n": 24},  # receiver
        ],
        "sights": {"level": True, "barrel": [-0.02, 0.02, 0.10, 0.25, 0.09, 0.14], "rear_on": [-0.02, 0.02, -0.07, 0.072, 0.09, 0.14],
                   "front": {"back": 0.008, "base_w": 0.004, "base_l": 0.010, "base_h": 0.002, "post_w": 0.0016,
                             "post_l": 0.004, "post_h": 0.004, "hood": False, "span": 0.26, "strip": 0.003,
                             "clear": 0.0028},
                   "rear": {"y": -0.047, "w": 0.014, "gap": 0.002, "notch_d": 0.002, "shoulder": 0.3, "len": 0.004,
                            "clear": 0.0008, "strip": 0.003}},
    },
    # [flgerguns 2026-12-20] the Sten (enemysten.msh, 3_3): tube receiver, skeleton stock (its filled triangle card
    # dropped - the real stock is open), magazine out to the left. No front sight on the mesh, its rear is a plain block:
    # a blade at the tube's front and a peep aperture (the real Mk II's) replace them
    "sten": {
        "tex": "sten_hq", "seed": 17, "disc_blur": 1.2,
        # [coordinator QA 2026-12-20] the disc's grey steel stays the tone; the Kar98-style finish on top: worn bright
        # edges, weld beads where the trigger housing and the magazine housing meet the tube, the end cap and barrel nut
        # joints as dark seams
        # [QA round 2] the disc's flat grey (42) rendered at 37 under MOHAA light, below the stock Sten's 48 and read as
        # untextured: lifted x1.25 (a listed deviation), painted shading x2.2, brighter weld crowns
        "finish": {"wear": 0.9, "contrast": {"steel": 2.2}, "lift": {"steel": 1.25},
                   "seams": [{"box": [-0.03, 0.03, 0.02, 0.232, 0.033, 0.045], "n": [0, 0, 1], "at": 0.0387, "w": 0.002,
                              "bead": 1.6, "along": [0, 1, 0]},                       # trigger housing to tube weld
                             {"box": [-0.03, -0.008, 0.28, 0.335, 0.03, 0.082], "n": [1, 0, 0], "at": -0.0185,
                              "w": 0.002, "bead": 1.6, "along": [0, 0.6, 0.8]},      # magazine housing weld
                             {"box": [-0.03, 0.03, 0.02, 0.032, 0.03, 0.082], "n": [0, 1, 0], "at": 0.0255,
                              "w": 0.0005, "dark": 0.6},                              # end cap joint
                             {"box": [-0.03, 0.03, 0.42, 0.44, 0.03, 0.082], "n": [0, 1, 0], "at": 0.4294,
                              "w": 0.0005, "dark": 0.6}]},                            # barrel nut joint
        "default": {"mat": "steel", "round": 0.0012, "cap": 0.0008, "ds": 0.003, "n": 20, "tol": 0.0002, "sig": 0.003},
        "cuts": [[-1, 1, -0.2, -0.033, -0.07, 0.0],        # the stock strut, rear leg
                 [-1, 1, 0.022, 0.030, -0.06, -0.003],     # trigger guard: rear arm,
                 [-1, 1, 0.030, 0.075, -0.06, -0.003],     # bottom bar,
                 [-1, 1, 0.075, 0.085, -0.06, -0.003]],    # front arm
        "pieces": [
            {"box": [0.0, 0.002, -0.03, -0.02, -0.015, -0.005], "drop": True},     # the filled stock triangle (a card)
            {"box": [-0.03, 0.03, 0.337, 0.340, 0.03, 0.08], "drop": True},        # the flat tube end discs
            {"box": [-0.03, 0.03, 0.428, 0.431, 0.03, 0.08], "drop": True},
            {"box": [-0.01, 0.01, 0.015, 0.03, 0.065, 0.095], "drop": True},        # the rear sight block (replaced)
            {"box": [-0.03, 0.03, 0.15, 0.30, 0.03, 0.08], "round": "circle", "n": 28, "cap": 0.0015},   # receiver tube
            {"box": [-0.01, 0.01, 0.40, 0.55, 0.04, 0.07], "round": "circle", "n": 18, "cap": 0.0008},   # barrel
            {"box": [-0.01, 0.01, -0.2, 0.0, -0.06, 0.03], "round": "circle", "n": 14, "axis": "pca"},   # stock tube / strut
            {"box": [-0.03, 0.03, 0.0, 0.03, 0.02, 0.08], "round": "circle", "n": 24},                   # end cap
            {"box": [-0.21, -0.04, 0.28, 0.34, 0.03, 0.08], "bone": "magazine", "axis": "pca", "round": 0.0015},
            {"box": [-0.06, -0.005, 0.28, 0.34, 0.03, 0.08], "round": 0.0015},                         # magazine housing
            {"box": [0.01, 0.05, 0.25, 0.27, 0.04, 0.06], "bone": "bolt", "round": 0.001},              # cocking handle
            {"box": [0.0, 0.002, 0.03, 0.045, -0.025, -0.01], "thick": 0.003, "round": 0.0008},          # trigger (a card)
        ],
        "sights": {"level": True, "barrel": [-0.03, 0.03, 0.03, 0.43, 0.03, 0.08],
                   "rear_on": [-0.03, 0.03, 0.0, 0.43, 0.03, 0.08],
                   "front": {"back": 0.006, "base_w": 0.006, "base_l": 0.008, "base_h": 0.002, "post_w": 0.002,
                             "post_l": 0.003, "post_h": 0.006, "hood": False, "span": 0.42, "strip": 0.004,
                             "clear": 0.003},
                   "rear": {"kind": "peep", "y": 0.022, "hole": 0.0032, "wall": 0.0018, "len": 0.003, "stem_w": 0.005,
                            "w": 0.008, "gap": 0.0, "notch_d": 0.0, "clear": 0.001, "strip": 0.004}},
    },
    # [flgerguns 2026-12-20] the Lee-Enfield (enemyleeenfield.msh, 3_3, a No. 4): stock, action and fore-end are ONE shell
    # on the disc (cut apart here); no bolt handle is modelled (the base gun's own bolt surface rides in, flgunfit
    # keep_base); its box-frame rear sight and flat front-protector cards are replaced by a winged aperture and a winged
    # post; flat cards (trigger, swivel, bayonet lug) get a thickness
    "enfield": {
        "tex": "enfield_hq", "seed": 12, "disc_blur": 0.9,
        # [coordinator QA 2026-12-20] the disc's tan wood is the tone (Frontline paints the whole action as wood too);
        # its painted marks (the black wrist line, the grey middle-band stripe) printed as blotches even clamped to
        # +-8 %: each wood part takes its disc median colour, the grain all from the finish detail; the contact shadow
        # (no visibility test) clouded the flat fore-end walls, so it is weakened
        "finish": {"wear": 0.35, "clamp": {"wood": [1.0, 1.0]}, "ao": 0.6},
        "default": {"mat": "steel", "round": 0.0012, "cap": 0.0008, "ds": 0.003, "n": 20, "tol": 0.00025, "sig": 0.004},
        "cuts": [[-1, 1, -1, -0.30, -1, 1],                # butt
                 [-1, 1, -0.285, -0.21, 0.040, 1],         # the box-frame rear sight (replaced)
                 [-1, 1, -0.30, -0.13, -1, 1],             # the action (one piece: split at z it lofted a twisted top)
                 [-1, 1, -0.2923, -0.285, -1, 1],          # trigger guard: rear arm,
                 [-1, 1, -0.285, -0.258, -1, 1],           # bottom bar,
                 [-1, 1, -0.258, -0.2519, -1, 1]],         # front arm
        "pieces": [
            {"box": [-0.02, 0.02, -0.285, -0.21, 0.040, 0.08], "drop": True},      # the rear sight frame
            {"box": [-0.01, 0.01, 0.33, 0.36, 0.02, 0.04], "drop": True},           # the front protector cards
            {"box": [-0.002, 0.002, -0.29, -0.26, -0.06, -0.02], "thick": 0.003, "round": 0.0008},        # trigger
            {"box": [-0.002, 0.002, 0.07, 0.12, -0.04, -0.01], "thick": 0.003, "round": 0.0008},          # sling swivel
            {"box": [-0.002, 0.002, 0.30, 0.32, -0.03, -0.01], "thick": 0.004, "round": 0.0008},          # bayonet lug
            {"box": [-0.01, 0.01, 0.355, 0.40, -0.01, 0.02], "round": "circle", "n": 18, "cap": 0.0008},  # barrel
            {"box": [-0.02, 0.02, -1, -0.30, -0.2, 0.1], "mat": "wood", "round": 0.004, "sig": 0.006, "n": 30,
             "ds": 0.005, "tol": 0.0003},                                                                 # butt
            {"box": [-0.02, 0.02, -0.30, -0.13, -0.02, 0.1], "mat": "wood", "round": 0.003, "sig": 0.02, "n": 28},  # action
            {"box": [-0.02, 0.02, -0.13, 0.29, -0.1, 0.1], "mat": "wood", "round": 0.004, "sig": 0.03, "n": 28,
             "ds": 0.005, "tol": 0.0003},                                                                 # fore-end
        ],
        "sights": {"level": True, "barrel": [-0.01, 0.01, 0.355, 0.40, -0.01, 0.02],
                   "rear_on": [-0.02, 0.02, -0.30, -0.13, -0.2, 0.1],
                   "front": {"back": 0.048, "base_w": 0.005, "base_l": 0.012, "base_h": 0.004, "post_w": 0.002,
                             "post_l": 0.003, "post_h": 0.007, "hood": False, "wings": 0.0065, "span": 0.62,
                             "strip": 0.004, "clear": 0.002},
                   "rear": {"kind": "peep", "y": -0.25, "hole": 0.0035, "wall": 0.002, "len": 0.004, "stem_w": 0.006,
                            "wings": 0.009, "w": 0.01, "gap": 0.0, "notch_d": 0.0, "clear": 0.0012, "strip": 0.004}},
    },
    "kar98": {
        "tex": "kar98_hq", "seed": 98, "disc_blur": 0.7,
        "default": {"mat": "steel", "round": 0.0012, "cap": 0.0008, "ds": 0.003, "n": 20, "tol": 0.00025, "sig": 0.004},
        "pieces": [
            {"box": [-0.02, 0.02, -0.195, -0.183, 0.02, 0.04], "bone": "boltbody", "round": "circle", "n": 18},   # cocking piece
            {"box": [-0.02, 0.02, -0.183, -0.170, 0.02, 0.04], "bone": "boltbody", "round": 0.0015},              # shroud
            {"box": [-0.02, 0.02, -0.170, -0.155, 0.02, 0.045], "round": 0.0015},                                 # rear bridge
            {"box": [0.015, 0.04, -0.16, -0.14, -0.02, 0.02], "bone": "bolt", "round": "circle", "axis": "pca",
             "cap": 0.006, "n": 18},                                                                             # handle knob
            {"box": [0.0, 0.015, -0.16, -0.14, 0.0, 0.04], "bone": "bolt", "round": "circle", "axis": "pca", "n": 14},  # stem
            {"box": [-0.02, 0.02, -0.12, -0.06, 0.02, 0.05], "bone": "boltbody", "round": "circle", "n": 18},     # bolt body
            {"box": [-0.02, 0.02, 0.3, 0.6, 0.03, 0.07], "round": "circle", "n": 28, "cap": 0.0015},              # barrel
            {"box": [-0.01, 0.01, 0.43, 0.49, 0.02, 0.06], "round": 0.002},                                       # nose cap
            {"box": [-0.01, 0.01, 0.45, 0.55, 0.025, 0.045], "round": "circle", "n": 12},                         # cleaning rod
            {"box": [-0.01, 0.01, 0.56, 0.57, 0.04, 0.07], "drop": True},           # the muzzle face card (the barrel has its own)
            {"box": [-0.01, 0.01, -0.2, -0.13, -0.05, -0.01], "card": {"up": 6, "thr": 90, "blur": 1.2, "close": 3, "step": 10,
                                                                      "width": 0.0055, "trig_w": 0.003, "square": 3.0}},
            {"box": [-0.02, 0.02, -0.5, 0.45, -0.06, -0.01], "mat": "wood", "round": 0.0045, "sig": 0.006, "cap": 0.003,
             "ds": 0.005, "n": 30, "tol": 0.0003},                                                                # stock
        ],
        # [deviation: the AI mesh has no sights] hooded front post on a ramp, rear leaf with a notch on the receiver top
        "sights": {"barrel": [-0.02, 0.02, 0.3, 0.6, 0.03, 0.07], "rear_on": [-0.02, 0.02, -0.15, 0.16, 0.015, 0.06],
                   "front": {"back": 0.016, "base_w": 0.009, "base_l": 0.022, "base_h": 0.0035, "post_w": 0.0022,
                             "post_l": 0.0035, "post_h": 0.0075, "hood_w": 0.017, "hood_h": 0.0135, "hood_t": 0.0012,
                             "hood_l": 0.017},
                   # [bug-13741] the tangent leaf sits on the barrel ahead of the receiver ring (y 0.07, sight row R x 11.96 u,
                   # the stock kar98 row 12.05 u). At y -0.07 (on the receiver) the eye sat 10 u further back and the whole
                   # receiver and wrist filled the bottom third of the aimed picture
                   "rear": {"y": 0.07, "w": 0.016, "gap": 0.0026, "notch_d": 0.0028, "shoulder": 0.35, "len": 0.005}},
        # [bug-13730] the HQ skin came out darker than the disc's own Kar98 (median luminance 24 vs 31): x1.3 holds the disc's
        "finish": {"lift": {"steel": 1.3, "wood": 1.3}},
    },
}
