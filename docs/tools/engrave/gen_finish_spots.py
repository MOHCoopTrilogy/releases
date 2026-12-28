"""gen_finish_spots.py - where the emblem that comes with a finish sits (bug-14037) -> scripts/hzm_finish_spots.txt

For every gun with finish variants: the largest flat place on its left and on its right side ('fin_l' / 'fin_r'), from the
gun's mesh in the game's own measured pose (engrave_2026-11-09/data/cams.json). Never on a scope, a hand, a magazine or a
moving part. Same 'spot' / 'face' lines as hzm_engrave_anchors.txt; the 'face' grid says which cells are flat, so the game
can move or shrink an emblem that would touch the player's own words or emblems.

    python gen_finish_spots.py [--check] [--report out.json]          HZM_MOD = the mod tree
"""
import json, math, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import gunmesh as G, gunclass as GC, vfs  # noqa: E402

MOD = os.environ.get("HZM_MOD")
if not MOD:
    sys.exit("set HZM_MOD to the mod tree to write to (no default: a forgotten one once wrote into the base checkout)")
CAMS = os.path.join(HERE, "..", "..", "proposals", "engrave_2026-11-09", "data", "cams.json")
OUT = os.path.join(MOD, "scripts", "hzm_finish_spots.txt")
_read = vfs.read
_own = lambda n: os.path.join(HERE, "..", "assets", "smallfix", n)


def read(n, which=-1):
    """a mesh of our small-fixes pak goes before the installed paks (repaired but not yet installed: garand_wrist.py)"""
    return open(_own(n), "rb").read() if n.endswith(".skd") and os.path.isfile(_own(n)) else _read(n, which)


vfs.read = read
CELL, TOL, REACH, ROUND, MAXTILT = 0.1, 0.045, 0.075, 0.13, 22.0    # units: raster, rms of a flat window, how far a cell may leave the plane
NU, NV = 48, 16
NOT_ON = {     # (x, z) of a point on a piece that is no place for an emblem
    "svt_rifle": [(11.3, 0.8)],       # the magazine: comes off, but has no bone or surface of its own
    "uk_w_piat": [(5.3, -5.0), (-17.5, -3.8)],       # the sight base, the cloth pad
    "panzerschreck": [(22.9, 1.8), (22.8, -1.5)],       # the shoulder rest: a seam is painted down its middle
    "uk_w_vickers": [(7.0, -8.2), (7.9, -11.2)],       # the magazine again
    "dp28": [(11.5, -2.0)],           # the barrel jacket: a row of holes runs through it
}
ONLY = {       # x0, x1, z0, z1: joints that are only painted on, not in the mesh
    "lugerp08": (-99, 99, 0.3, 99), "lugerp08silenced": (-99, 99, 0.3, 99),     # the grip, below the frame
    "colt45": (-99, 99, 0.6, 99), "colt_silenced": (-99, 99, 0.6, 99),          # the grip plate
    "coop_dbshotgun": (-99, -4, -99, 99),                                       # the stock, behind the joint at the wrist
    "uk_w_vickers": (-99, -17.0, -99, 99, "sides"),                             # clear of the sling fitting on the butt
    "thompson50": (-3.8, 99, -99, 99, "v"),                                     # clear of the bolt slot
}
WORLD = {      # fin_w = the place others see: the right side between the two hands of the third person poses. Only for the guns
    # whose big flat place (the magazine housing) is where the left hand holds them; the other guns use fin_v / fin_r / fin_l
    "mp40": (3.0, 9.0, -99, 99), "mp40silenced": (3.0, 9.0, -99, 99),
    "welrod": (4.0, 15.0, -99, 99),   # the grip is under the hand: the tube
    "greasegun": (3.0, 9.0, -99, 99), "greasegun_silenced": (3.0, 9.0, -99, 99),
}
MOVE = re.compile(r"bolt|slide|clip|mag|trig|hammer|lever|chamber|cham|rech|cock|cover|chandle|chg|tog|cyl(?!ind)|drum|belt|release|"
                  r"eject|catch|breech|shaft|barrels|scope|lens|weas|sight|pin|rocket|shell|wrap|safety", re.I)
MSURF = re.compile(r"clip|pzfhead|mag|bolt|trigger|cock|drum|belt|rocket|shell|lever|scope|lens|weas|lid|sight", re.I)


def movers(tik):
    """bool per triangle: on a part that moves or comes off (its bone or its surface says so)"""
    tk = G.read_tik(tik)
    bones, S = G.read_skd(vfs.read(G._join(tk["path"], tk["skelmodel"])))
    cnt, dom = np.zeros(len(bones)), []
    for s in S:
        d = np.array([max(w[2], key=lambda x: x[1])[0] if w[2] else 0 for w in s["verts"]], int)
        dom.append(d)
        np.add.at(cnt, d, 1)
    main = int(cnt.argmax())
    mv = np.array([i != main and bool(MOVE.search(bones[i][0])) for i in range(len(bones))])
    return np.concatenate([mv[d[s["tris"]]].any(1) | bool(MSURF.search(s["name"])) for s, d in zip(S, dom) if len(s["tris"])])


def raster(P, T, cls, mv, side, key="", hip=False):
    """the gun seen from its side (left = from -y, right = from +y; up = -z): depth towards the viewer and what is unusable"""
    k = -1 if side == "l" else 1
    X, Z, D = P[:, 0] * k, -P[:, 2], P[:, 1] * k
    x0, z1 = X.min() - .2, Z.max() + .2
    nx, nz = int((X.max() + .2 - x0) / CELL) + 1, int((z1 - Z.min() + .2) / CELL) + 1
    dep, bad, part = np.full((nz, nx), -1e9), np.ones((nz, nx), bool), np.full((nz, nx), -1)
    pid = GC.components(P, T)
    fx, fz = (X - x0) / CELL, (z1 - Z) / CELL
    for t in range(len(T)):
        a, b, c = T[t]
        i0, i1 = math.ceil(min(fx[a], fx[b], fx[c])), math.floor(max(fx[a], fx[b], fx[c]))
        j0, j1 = math.ceil(min(fz[a], fz[b], fz[c])), math.floor(max(fz[a], fz[b], fz[c]))
        den = (fz[b] - fz[c]) * (fx[a] - fx[c]) + (fx[c] - fx[b]) * (fz[a] - fz[c])
        if i1 < i0 or j1 < j0 or abs(den) < 1e-9:
            continue
        ii, jj = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
        l1 = ((fz[b] - fz[c]) * (ii - fx[c]) + (fx[c] - fx[b]) * (jj - fz[c])) / den
        l2 = ((fz[c] - fz[a]) * (ii - fx[c]) + (fx[a] - fx[c]) * (jj - fz[c])) / den
        l3 = 1 - l1 - l2
        ins = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
        if not ins.any():
            continue
        J, I, d = jj[ins], ii[ins], (l1 * D[a] + l2 * D[b] + l3 * D[c])[ins]
        up = d > dep[J, I]
        dep[J[up], I[up]] = d[up]
        part[J[up], I[up]] = pid[t]
        bad[J[up], I[up]] = cls[t] in (GC.OPTIC, GC.HAND) or mv[t]
    if NOT_ON.get(key):
        for x, z in NOT_ON[key]:
            j, i = int(round((z1 + z) / CELL)), int(round((x * k - x0) / CELL))
            if part[j, i] >= 0:
                bad |= part == part[j, i]
    if key in ONLY and (len(ONLY[key]) == 4 or (ONLY[key][4] == "sides" and not hip)):
        bad |= outside(ONLY[key], dep.shape, x0, z1, k)
    return dep, bad | (dep < -1e8), part, x0, z1, k


def outside(b, shape, x0, z1, k):
    jj, ii = np.mgrid[0:shape[0], 0:shape[1]]
    X, Z = (x0 + ii * CELL) * k, -(z1 - jj * CELL)
    return (X < b[0]) | (X > b[1]) | (Z < b[2]) | (Z > b[3])


def windows(dep, bad, part):
    d = np.where(bad, 0, dep)
    _, part = np.unique(part, return_inverse=True)
    part = part.reshape(dep.shape)
    jj, ii = np.mgrid[0:d.shape[0], 0:d.shape[1]] * CELL
    integ = lambda a: np.pad(a.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    I = {n: integ(v) for n, v in dict(b=bad * 1.0, d=d, x=ii * 1.0, z=jj * 1.0, xx=ii * ii, zz=jj * jj, xz=ii * jj, xd=ii * d, zd=jj * d, dd=d * d, p=part * 1.0, pp=part * part * 1.0).items()}

    def fit(w, h):
        W, H = max(3, int(round(w / CELL))), max(3, int(round(h / CELL)))
        if d.shape[0] <= H or d.shape[1] <= W:
            return None
        B, N = {n: a[H:, W:] - a[:-H, W:] - a[H:, :-W] + a[:-H, :-W] for n, a in I.items()}, W * H
        c = lambda p, q, r: B[p] - B[q] * B[r] / N
        Sxx, Szz, Sxz, Sxd, Szd, Sdd = c("xx", "x", "x"), c("zz", "z", "z"), c("xz", "x", "z"), c("xd", "x", "d"), c("zd", "z", "d"), c("dd", "d", "d")
        det = np.maximum(Sxx * Szz - Sxz ** 2, 1e-12)
        a, b = (Sxd * Szz - Szd * Sxz) / det, (Szd * Sxx - Sxd * Sxz) / det
        rms = np.sqrt(np.maximum(Sdd - a * Sxd - b * Szd, 0) / N)
        tilt = np.degrees(np.arctan(np.hypot(a, b)))
        return dict(ok=(B["b"] < .5) & (c("pp", "p", "p") < .5) & (rms < TOL) & (tilt < MAXTILT), rms=rms, tilt=tilt, W=W, H=H)
    return fit


def square(bits, cu, cv):
    """side of the largest square of set cells round any point, in units"""
    best = 0.0
    I = np.pad(bits.astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    for h in range(1, NV + 1):
        w = max(1, int(round(h * cv / cu)))
        if w <= NU and ((I[h:, w:] - I[:-h, w:] - I[h:, :-w] + I[:-h, :-w]) == w * h).any():
            best = h * cv
    return best


def place(dep, bad, part, x0, z1, k):
    """a grip is slightly round: only when the flat place is too small for a readable emblem may the cells leave the plane more"""
    p = place1(dep, bad, part, x0, z1, k, REACH)
    if p is None or p["sq"] < 1.3:
        q = place1(dep, bad, part, x0, z1, k, ROUND)
        if q and (p is None or q["sq"] > p["sq"] + 0.1):
            return q
    return p


def place1(dep, bad, part, x0, z1, k, reach):
    """the biggest flat square window -> spot frame + face grid"""
    fit = windows(dep, bad, part)
    for L in np.arange(4.0, 0.55, -0.1):
        F = fit(L, L)
        if F is not None and F["ok"].any():
            break
    else:
        return None
    cand = np.argwhere(F["ok"])
    j, i = cand[int(np.argmin([F["rms"][a, b] + 0.002 * F["tilt"][a, b] for a, b in cand]))]
    W, H = F["W"], F["H"]
    jj, ii = np.mgrid[j:j + H, i:i + W]
    c = np.linalg.lstsq(np.c_[ii.ravel() * CELL, jj.ravel() * CELL, np.ones(W * H)], dep[j:j + H, i:i + W].ravel(), rcond=None)[0]
    ci, cj = i + (W - 1) / 2, j + (H - 1) / 2
    # frame in (view x, view up, depth): u along the gun, v up the gun, both in the plane
    n = np.array([-c[0], c[1], 1.0]); n /= np.linalg.norm(n)
    u = np.array([1.0, 0, 0]); u -= n * (u @ n); u /= np.linalg.norm(u)
    v = np.cross(n, u)
    o = np.array([x0 + ci * CELL, z1 - cj * CELL, c @ [ci * CELL, cj * CELL, 1]])
    # flat cells: near the plane; joined to the middle; a hair away from every edge
    J, I = np.mgrid[0:dep.shape[0], 0:dep.shape[1]]
    flat = ~bad & (part == part[int(round(cj)), int(round(ci))]) & (np.abs(dep - (c[0] * I * CELL + c[1] * J * CELL + c[2])) < reach)
    e = flat.copy()
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            e &= np.roll(np.roll(flat, a, 0), b, 1)
    seen = np.zeros_like(e); q = [(int(round(cj)), int(round(ci)))]
    while q:
        a, b = q.pop()
        if 0 <= a < e.shape[0] and 0 <= b < e.shape[1] and e[a, b] and not seen[a, b]:
            seen[a, b] = True
            q += [(a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)]
    if not seen.any():
        return None
    # the grid: 48 x 16 cells round the middle, a cell is set when all of it is flat
    A = np.argwhere(seen)
    du, dv = (A[:, 1] - ci) * CELL, (cj - A[:, 0]) * CELL
    u0, u1, v0, v1 = max(du.min(), -7), min(du.max(), 7), max(dv.min(), -3), min(dv.max(), 3)
    cu, cv = (u1 - u0) / NU, (v1 - v0) / NV
    bits = np.zeros((NV, NU), bool)
    for b in range(NV):
        for a in range(NU):
            su, sv = u0 + (np.arange(4) + .5) / 4 * cu + a * cu, v0 + (np.arange(4) + .5) / 4 * cv + b * cv
            jx, ix = np.clip(np.rint(cj - sv / CELL).astype(int), 0, seen.shape[0] - 1), np.clip(np.rint(ci + su / CELL).astype(int), 0, seen.shape[1] - 1)
            bits[b, a] = seen[np.ix_(jx, ix)].all()
    # above the highest bump under the emblem, so that no metal shows through it
    bump = float(np.percentile((dep - (c[0] * I * CELL + c[1] * J * CELL + c[2]))[seen], 99)) * n[2]
    ent = lambda w: np.array([w[0] * k, w[2] * k, -w[1]])
    hexs = "".join("%02x" % x for x in np.packbits(bits.reshape(-1)))
    return dict(L=float(L), sq=square(bits, cu, cv), bump=bump, o=ent(o + n * (max(bump, 0.0) + 0.01)), u=ent(u), v=ent(v), u0=u0, v0=v0, cu=cu, cv=cv, hex=hexs, rms=float(F["rms"][j, i]), tilt=float(F["tilt"][j, i]))


def one(key):
    tik = "models/weapons/%s.tik" % key
    cam = json.load(open(CAMS)).get(tik) or {}
    eb = {n: (np.array(o), np.array(a)) for n, (o, a) in cam.get("bones", {}).items()}
    C = GC.classify(tik, G.load(tik, engine_bones=eb or None))
    mv = movers(tik)
    R = {s: raster(C["P"], C["T"], C["cls"], mv, s, key) for s in "lr"}
    out = {s: place(*R[s]) for s in "lr"}
    dep, bad, part, x0, z1, k = raster(C["P"], C["T"], C["cls"], mv, "l", key, True) if key in ONLY else R["l"]
    hip = seen_from_hip(key, dep.shape, x0, z1, k)
    if key in ONLY and ONLY[key][4:] == ("v",):
        hip &= ~outside(ONLY[key], dep.shape, x0, z1, k)
    out["v"] = place(dep, bad | ~hip, part, x0, z1, k)
    if key in WORLD:
        dep, bad, part, x0, z1, k = R["r"]
        out["w"] = place(dep, bad | outside(WORLD[key], dep.shape, x0, z1, k), part, x0, z1, k)
    return key, out


ANCHORS = {}


def seen_from_hip(key, shape, x0, z1, k):
    """the cells of the left side that hzm_engrave_anchors.txt knows as in sight from the hip (receiver_l, stock_l, grip)"""
    if not ANCHORS:
        for l in open(os.path.join(MOD, "scripts", "hzm_engrave_anchors.txt")):
            w = l.split()
            if w and w[0] in ("spot", "face") and w[2] in ("receiver_l", "stock_l", "grip"):
                ANCHORS.setdefault((w[1], w[2]), {})[w[0]] = w[3:]
    jj, ii = np.mgrid[0:shape[0], 0:shape[1]]
    X, Z, m = (x0 + ii * CELL) * k, -(z1 - jj * CELL), np.zeros(shape, bool)
    for g in ("receiver_l", "stock_l", "grip"):
        a = ANCHORS.get((key, g), {})
        if "spot" not in a or "face" not in a:
            continue
        o, u, v = (np.array([float(x) for x in a["spot"][i:i + 3]]) for i in (0, 3, 6))
        n = np.cross(u, v)
        if n[1] > -0.8:
            continue
        u0, v0, cu, cv = (float(x) for x in a["face"][:4])
        nu, nv = int(a["face"][4]), int(a["face"][5])
        h = a["face"][6]
        bits = np.unpackbits(np.frombuffer(bytes.fromhex(h + "0" * (len(h) % 2)), np.uint8))[:nu * nv].reshape(nv, nu)
        y = o[1] - ((X - o[0]) * n[0] + (Z - o[2]) * n[2]) / n[1]
        d = np.stack([X - o[0], y - o[1], Z - o[2]], -1)
        a1, b1 = np.floor((d @ u - u0) / cu).astype(int), np.floor((d @ v - v0) / cv).astype(int)
        ok = (a1 >= 0) & (a1 < nu) & (b1 >= 0) & (b1 < nv)
        m |= ok & (bits[np.clip(b1, 0, nv - 1), np.clip(a1, 0, nu - 1)] > 0)
    return m


def main():
    from concurrent.futures import ProcessPoolExecutor
    t = open(os.path.join(MOD, "scripts", "hzm_engrave_anchors.txt")).read()
    keys = sorted({m.group(1) for m in re.finditer(r"(?m)^use \S+_fs2_airborne\.tik (\S+)", t)})
    with ProcessPoolExecutor(5) as ex:
        R = list(ex.map(one, keys))
    L = ["// GENERATED by docs/tools/engrave/gen_finish_spots.py - where the emblem that comes with a finish sits",
         "// (the player's own spots are in hzm_engrave_anchors.txt): the largest flat place on the gun's left (fin_l) and right side (fin_r).",
         "// fin_v = the same on the part of the left side that is in sight from the hip in first person.",
         "// fin_w = the place on a comrade's gun, clear of his left hand."]
    for key, r in R:
        for s in "vrlw":
            p = r.get(s)
            if not p:
                continue
            f = lambda w, n: " ".join("%.*f" % (n, x + 0.0) for x in w)
            L.append("spot %s fin_%s %s %s %s %.3f wood 1 %.3f 0 0 0 0" % (key, s, f(p["o"], 3), f(p["u"], 4), f(p["v"], 4), p["L"], p["L"]))
            L.append("face %s fin_%s %.3f %.3f %.4f %.4f %d %d %s" % (key, s, p["u0"], p["v0"], p["cu"], p["cv"], NU, NV, p["hex"]))
    out = ("\n".join(L) + "\n").encode()
    if "--report" in sys.argv:
        json.dump({k: {s: (p and {n: (x.tolist() if hasattr(x, "tolist") else x) for n, x in p.items()}) for s, p in r.items()} for k, r in R}, open(sys.argv[sys.argv.index("--report") + 1], "w"), indent=1)
    if "--check" in sys.argv:
        same = os.path.exists(OUT) and open(OUT, "rb").read().replace(b"\r", b"") == out
        print("hzm_finish_spots.txt", "ok" if same else "STALE")
        sys.exit(0 if same else 1)
    open(OUT, "wb").write(out)
    print(len(R), "guns,", sum(bool(p) for _, r in R for p in r.values()), "places ->", OUT, len(out), "bytes")


if __name__ == "__main__":
    main()
