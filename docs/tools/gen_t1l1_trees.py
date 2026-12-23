#!/usr/bin/env python3
"""gen_t1l1_trees.py - real 3D trees for t1l1 (Spearhead night drop), from the air and from the ground.

WHY. Seen from the parachute every tree on the map was a card:
  * 298 tree_commontree static models: the stock leaf shaders fade the 3D leaves out past 1.5-2 k u
    (alphaGen distFade) and fade a flat autoSprite2 billboard in (oneMinusDistFade) - from the air, all of them
    are past that distance, so the whole map shows billboards;
  * 344 brush "pines" (textures/TAnatural/nospritetreesundown + _trunk): stacked horizontal crown cards on a
    trunk of crossed planes, on non-solid detail|translucent brushes (contents 0x28000000) - flat stars from above.

WHAT. A mod copy of maps/t1l1_sml.bsp (the file the coop t1l1 loads; byte-identical to the retail t1l1.bsp):
  * the commontree static models point at models/static/coop_t1l1/tree_commontree.tik: the stock mesh (rotated
    to z-up, tik scale baked) WITHOUT the sprite surface, on shaders without the distance fades - same spot,
    angles, scale and baked vertex light (the sprite's 4 colours dropped);
  * the brush pines' draw faces are switched to the map's own textures/common/nodraw entry (shader 12: the
    runtime nodraw shader, so no draw surface is built). Their brushes are untouched: contents, collision,
    bullet and sight behaviour are byte-identical (they never blocked anything - not solid);
  * each brush pine gets a stock 3D tree static model at its trunk, chosen and scaled to the card tree's own
    silhouette (slim -> juniper fitted to the height; broader -> commontree, height-fitted but never wider than the
    card crown x1.1 - a broad oak overgrew yards and vehicles in the first ground test), yaw from the spot, lit with the nearest original commontree's baked
    colours. Static models are render-only (no collision, no entity, no AI/sight effect).
Only lumps 2 (terrain lightmap texels past the hull, fill_terrain_lightmaps), 3 (surface shader numbers), 24 (static
model colours) and 25 (static model defs) change.

The same z-up meshes are exported (load_tree) for gen_t1l1_ring.py's countryside trees.

  python docs/tools/gen_t1l1_trees.py build <out.pk3>   (reads the retail paks under G:\\mohaa-gl2 read-only)
"""
import glob
import hashlib
import io
import math
import os
import re
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BASE = os.environ.get("TREES_BASE", r"G:\mohaa-gl2")
MAINMOD = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
# [t1l1seams 2026-12-20] the retail pak*.pk3 only: with the mod deployed under BASE the index used to resolve
# maps/t1l1_sml.bsp to the mod's OWN already-patched copy (zzzzzzzzzz_coop_t1l1trees.pk3) and patch it a second time
RETAIL_ONLY = os.environ.get("TREES_RETAIL_ONLY", "1") == "1"
sys.path.insert(0, os.path.join(MAINMOD, "_research", "nohat"))
STAMP = (2026, 12, 7, 0, 0, 0)
MAP = "t1l1_sml"
TREE_DIR = "models/static/coop_t1l1"
SHADER = "scripts/zz_coop_t1l1_trees.shader"
NODRAW_SHADER = 12              # textures/common/nodraw in t1l1_sml.bsp
# night tone of the 3D trees (multiplies their baked vertex light): the dense 3D crowns read yellow-bright from the
# air where the stock fading sprites read dark; cooler and darker sits them with the moonlit ground. Env TREES_SHADE="r,g,b".
TREE_SHADE = tuple(float(v) for v in os.environ.get("TREES_SHADE", "0.6,0.66,0.9").split(","))
PLANE_DROP = 4.0                # sky units: the retail groundPortal plane is lowered under every ring vertex
CARD_SHADERS = ("textures/TAnatural/nospritetreesundown", "textures/TAnatural/nospritetreesundown_trunk")
# stock trees: tik, crown height (model units incl. tik scale) used to fit a card tree's height
TREES = {"commontree": "models/static/tree_commontree.tik",
         "oak": "models/static/tree_oak.tik",
         "juniper": "models/static/tree_juniper.tik"}


# ---------------------------------------------------------------- pak access (read only)
_INDEX = {}


def _index():
    if not _INDEX:
        for d in ("main", "mainta", "maintt"):
            for p in sorted(glob.glob(os.path.join(BASE, d, "*.pk3")), key=lambda s: s.lower()):
                if RETAIL_ONLY and not os.path.basename(p).lower().startswith("pak"):
                    continue                                 # never the mod's own paks: the INPUT is the retail bsp
                try:
                    with zipfile.ZipFile(p) as z:
                        for n in z.namelist():
                            _INDEX[n.lower()] = (p, n)       # later paks win (search order)
                except zipfile.BadZipFile:
                    continue
    return _INDEX


def pak_read(path):
    p, n = _index()[path.lower()]
    with zipfile.ZipFile(p) as z:
        return z.read(n)


def pak_find(path):
    return _index().get(path.lower())


# ---------------------------------------------------------------- stock tree meshes
def _rot(v):
    # every stock tree bone carries the rot quaternion (.5 .5 .5 -.5): local (x, y, z) -> model (z, x, y), y up
    return (v[2], v[0], v[1])


def parse_tik(path):
    t = pak_read(path).decode("latin-1")
    t = re.sub(r"//[^\n]*", "", t)
    sc = re.search(r"^\s*scale\s+([\d.]+)", t, re.M)
    pth = re.search(r"^\s*path\s+(\S+)", t, re.M).group(1)
    skd = re.search(r"^\s*skelmodel\s+(\S+)", t, re.M).group(1)
    surf = dict(re.findall(r"^\s*surface\s+(\S+)\s+shader\s+(\S+)", t, re.M))
    return float(sc.group(1)) if sc else 1.0, pth + "/" + skd, surf


def read_skd(b):
    nsurf, nbones, obones, osurf, oend = struct.unpack_from("<5i", b, 72)
    out = []
    o = osurf
    for _ in range(nsurf):
        sname = b[o + 4:o + 68].split(b"\0")[0].decode()
        ntri, nvert, _x, otri, overt, ocol, oend_s, ocolidx = struct.unpack_from("<8i", b, o + 68)
        verts = []
        p = o + overt
        for _v in range(nvert):
            nx, ny, nz, u, t = struct.unpack_from("<5f", b, p)
            nw, nm = struct.unpack_from("<2i", b, p + 20)
            p += 28 + nm * 16
            xyz = None
            for _w in range(nw):
                bi, bw, ox, oy, oz = struct.unpack_from("<if3f", b, p)
                p += 20
                if xyz is None:
                    xyz = (ox, oy, oz)
            verts.append((xyz, (u, t), (nx, ny, nz)))
        tris = [struct.unpack_from("<3i", b, o + otri + 12 * k) for k in range(ntri)]
        out.append((sname, verts, tris))
        o += oend_s
    return out


_TREES = {}


def load_tree(kind):
    """-> list of (surface name, stock shader, [(xyz z-up, uv, normal)], tris), tik scale applied, sprites dropped,
    and the index list of the dropped sprite verts (for the baked colour arrays)."""
    if kind in _TREES:
        return _TREES[kind]
    sc, skd, smap = parse_tik(TREES[kind])
    surfs, dropped, base = [], [], 0
    for sname, verts, tris in read_skd(pak_read(skd)):
        sh = smap.get(sname, sname)
        if "sprite" in sname.lower() or "sprite" in sh.lower():
            dropped += list(range(base, base + len(verts)))
        else:
            vv = [(tuple(sc * c for c in _rot(x)), uv, _rot(n)) for x, uv, n in verts]
            surfs.append((sname, sh, vv, tris))
        base += len(verts)
    _TREES[kind] = (surfs, dropped, base)
    return _TREES[kind]


def tree_height(kind):
    surfs = load_tree(kind)[0]
    return max(v[0][2] for s in surfs for v in s[2])


# ---------------------------------------------------------------- shaders
def stock_shader_block(name):
    """the stock definition of a tree shader (Spearhead stack first: maintt, mainta, then main)"""
    for pre in ("maintt", "mainta", "main"):
        for p in sorted(glob.glob(os.path.join(BASE, pre, "*.pk3"))):
            if "co-op" in p or "zzz" in os.path.basename(p).lower():
                continue
            try:
                z = zipfile.ZipFile(p)
            except zipfile.BadZipFile:
                continue
            for n in z.namelist():
                if n.lower() == "scripts/trees.shader":
                    t = z.read(n).decode("latin-1")
                    m = re.search(r"^\s*%s\b[^\n]*\n\s*\{" % re.escape(name), t, re.M)
                    if m:
                        i, depth = t.index("{", m.start()), 0
                        for j in range(i, len(t)):
                            depth += {"{": 1, "}": -1}.get(t[j], 0)
                            if depth == 0:
                                return t[i:j + 1]
    raise KeyError(name)


def variant(block, rgbgen, deform):
    """the stock stage set without any distance fade (alphaGen distFade / oneMinusDistFade / TikiDistFade);
    rgbGen replaced unless None (statics keep the stock lighting); nomipmaps dropped for sky-room copies; deformVertexes kept only if `deform` (sky-room copies are 1/83 scale: a flap would be huge)"""
    out = []
    for ln in block.splitlines():
        s = re.sub(r"//.*", "", ln).strip()
        lo = s.lower()
        if not s or lo.startswith("qer_") or lo.startswith("alphagen"):
            continue
        if lo.startswith("deformvertexes") and not deform:
            continue
        if lo.startswith("rgbgen") and rgbgen:
            s = rgbgen
        if lo == "nomipmaps" and not deform:
            continue            # sky-room copies only: mipmapped, no sparkle from altitude (statics keep the stock look)
        out.append(s)
    # re-indent
    txt, depth = [], 0
    for s in out:
        if s == "}":
            depth -= 1
        txt.append("\t" * depth + s)
        if s == "{":
            depth += 1
    return "\n".join(txt)


def static_shader_name(stock):
    return "coop_t1l1_tree_" + stock


def shader_text_static():
    names = sorted({s[1] for k in TREES for s in load_tree(k)[0]})
    o = ["// GENERATED by docs/tools/gen_t1l1_trees.py - do not edit by hand. t1l1 3D trees (static models): the stock",
         "// tree shaders without the distance fades, so the 3D leaves stay drawn at any range and no sprite appears.", ""]
    for n in names:
        o += [static_shader_name(n), variant(stock_shader_block(n), None, True), ""]
    return ("\r\n".join(o) + "\r\n").encode("ascii")


# ---------------------------------------------------------------- tiki writing (z-up mesh, identity bone)
def tree_tiki_members():
    import gen_coop_sea as SEA
    ref_skd = open(os.path.join(MAINMOD, "models", "coop_helmets", "us_helmetfit.skd"), "rb").read()
    ref_skc = open(os.path.join(MAINMOD, "models", "coop_helmets", "us_helmetfit.skc"), "rb").read()
    bone = ref_skd[148:264]
    ft = SEA.selftest_skc_writer(ref_skc)
    members = []
    for kind in sorted(TREES):
        surfs = load_tree(kind)[0]
        named = []
        for sname, sh, vv, tris in surfs:
            tb = b"".join(struct.pack("<3i", *t) for t in tris)
            named.append((sname, sh, tb, [(n, uv, x) for x, uv, n in vv]))
        skd = SEA.build_skd("%s.skd" % kind, [(n, t, v) for (n, _, t, v) in named], bone, tail_from_ref=True)
        pts = [v[2] for s in named for v in s[3]]
        bmin = tuple(min(p[i] for p in pts) - 1 for i in range(3))
        bmax = tuple(max(p[i] for p in pts) + 1 for i in range(3))
        rad = math.sqrt(sum(max(abs(a), abs(b)) ** 2 for a, b in zip(bmin, bmax)))
        skc = SEA.build_skc(ft, bmin, bmax, rad, SEA.CHANNELS, [(0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)])
        lines = "\n".join("\tsurface %s shader %s" % (n, static_shader_name(sh)) for (n, sh, _, _) in named)
        tik = ("TIKI\n// GENERATED by docs/tools/gen_t1l1_trees.py - do not hand-edit. Stock %s, z-up, sprite dropped,\n"
               "// no distance fades (t1l1 3D trees).\nsetup\n{\n\tscale 1.0\n\tpath %s\n\tskelmodel %s.skd\n%s\n}\n\n"
               "animations\n{\n\tidle %s.skc\n}\n") % (kind, TREE_DIR, kind, lines, kind)
        members += [("%s/%s.skd" % (TREE_DIR, kind), skd), ("%s/%s.skc" % (TREE_DIR, kind), skc),
                    ("%s/tree_%s.tik" % (TREE_DIR, kind), tik.encode("ascii"))]
    return members


# ---------------------------------------------------------------- BSP patch
def lumps_of(b):
    n = (struct.unpack_from("<i", b, 12)[0] - 12) // 8
    return [struct.unpack_from("<ii", b, 12 + 8 * i) for i in range(n)]


def write_bsp(b, repl):
    """rewrite with lumps replaced (dict index -> bytes), every lump re-laid in its original order, 4-aligned"""
    L = lumps_of(b)
    head = bytearray(b[:12 + 8 * len(L)])
    body = bytearray()
    pos = len(head)
    order = sorted(range(len(L)), key=lambda i: (L[i][0] == 0, L[i][0]))
    for i in order:
        data = repl.get(i, b[L[i][0]:L[i][0] + L[i][1]] if L[i][1] else b"")
        if not data:
            struct.pack_into("<ii", head, 12 + 8 * i, 0, 0)
            continue
        struct.pack_into("<ii", head, 12 + 8 * i, pos, len(data))
        body += data
        pos += len(data)
        pad = (-pos) % 4
        body += b"\0" * pad
        pos += pad
    return bytes(head + body)


def card_trees(b, shaders):
    """card pines: trunk-face clusters (48 u) and the crown faces over them -> (x, y, z_foot, height)"""
    L = lumps_of(b)
    so, sl = L[3]
    vo = L[4][0]
    card_ix = [i for i, s in enumerate(shaders) if s[0] in CARD_SHADERS]
    faces = []
    for i in range(sl // 108):
        shn, fog, typ, fv, nv = struct.unpack_from("<5i", b, so + i * 108)
        if shn in card_ix:
            ps = [struct.unpack_from("<3f", b, vo + k * 44) for k in range(fv, fv + nv)]
            faces.append((i, shaders[shn][0], ps))
    trunks = []
    for i, sh, ps in faces:
        if not sh.endswith("_trunk"):
            continue
        cx = sum(p[0] for p in ps) / len(ps)
        cy = sum(p[1] for p in ps) / len(ps)
        for t in trunks:
            if math.hypot(t[0] - cx, t[1] - cy) < 64.0:
                t[2].append(ps)
                break
        else:
            trunks.append([cx, cy, [ps]])
    out = []
    for cx, cy, pss in trunks:
        zlo = min(p[2] for ps in pss for p in ps)
        zhi = max(p[2] for ps in pss for p in ps)
        w = 0.0
        for i, sh, ps in faces:       # crowns over this trunk raise the top
            if not sh.endswith("_trunk"):
                mx = sum(p[0] for p in ps) / len(ps)
                my = sum(p[1] for p in ps) / len(ps)
                if math.hypot(mx - cx, my - cy) < 64.0:
                    zhi = max(zhi, max(p[2] for p in ps))
                    w = max(w, max(p[0] for p in ps) - min(p[0] for p in ps), max(p[1] for p in ps) - min(p[1] for p in ps))
        out.append((cx, cy, zlo, zhi - zlo, w or 200.0))
    return [f[0] for f in faces], card_ix, out


def tree_width(kind):
    surfs = load_tree(kind)[0]
    return 2.0 * max(math.hypot(v[0][0], v[0][1]) for s in surfs for v in s[2]) * 0.85


def pick(x, y, h, w):
    """the stock tree whose silhouette fits the card tree: slim cards (crown narrower than ~0.45 x height) -> juniper
    fitted to the height; broader -> commontree fitted to the height but never wider than the card crown x1.1"""
    hh = int(hashlib.md5(("%d,%d" % (round(x), round(y))).encode()).hexdigest()[:8], 16)
    var = 0.95 + 0.10 * ((hh >> 8) % 100) / 100.0
    if w < 0.45 * h:
        kind = "juniper"
        sc = h / tree_height(kind)
    else:
        kind = "commontree"
        sc = min(h / tree_height(kind), 1.1 * w / tree_width(kind))
    return kind, max(0.4, sc) * var, float((hh >> 16) % 360)


TERRAIN_LM_FILL = os.environ.get("TREES_TERRAIN_LM", "1") == "1"


def fill_terrain_lightmaps(b, smooth=False):
    """lump 2 (lightmaps): the terrain past the skyportal hull keeps lightmap texels from the nearest lit hull texel.
    WHY: the terrain runs on 0-512 u past the hull walls (103 patches straddle the walls, 16 lie wholly outside) and the
    light compiler left those texels black (82 % < 8/255, hull mean 36). From the ground the walls hide it; from the
    parachute (terrain is drawn through the whole fall) it drew as black bands / wedges along every map edge, in front
    of the 3D countryside that continues at the same heights (gen_t1l1_ring.py). Fill: every terrain texel that lies
    outside the hull or within 2 hull cells of a wall, AND is darker than 0.6 x the nearest lit hull texel, takes that
    texel's colour (32 u world raster, nearest by distance transform). Render-only: collision, heights and every texel
    deeper inside the hull are untouched.
    smooth (TREES_APRON): the same texels take a SMOOTH continuation of the hull's light instead - the nearest lit
    texel on the hull itself, running into a wide average of the lit texels by 160..760 u out. The nearest-texel fill
    drew every light / shadow texel of the hull rim outward as a straight streak or a fan (plan view), which from the
    fall read as stripes across the terrain's edge."""
    import numpy as np
    from scipy.ndimage import distance_transform_edt, binary_erosion, gaussian_filter
    import gen_t1l1_ring as R
    L = lumps_of(b)
    hull = R.hull_mask()
    core = binary_erosion(hull, iterations=2)
    lmo = L[2][0]
    tro, trl = L[22]
    lm = bytearray(b[lmo:lmo + L[2][1]])
    G, X0, Y0, N = 32.0, -9000.0, -9000.0, 640       # raster over the terrain (x/y -8.2k..10.2k)
    acc = np.zeros((N, N, 3)), np.zeros((N, N))
    tex = []
    for i in range(trl // 388):
        o = tro + i * 388
        _f, sc, s, t = struct.unpack_from("<4B", b, o)
        x, y = struct.unpack_from("<2b", b, o + 36)
        page = struct.unpack_from("<H", b, o + 42)[0]
        n, step = sc * 8 + 1, 64.0 / sc
        for j in range(n):
            for k in range(n):
                wx, wy = x * 64 + k * step, y * 64 + j * step
                p = page * 128 * 128 * 3 + ((t + j) * 128 + (s + k)) * 3
                hi, hj = int((R.E - wy) // R.RES), int((wx + R.E) // R.RES)
                gi, gj = int((wy - Y0) // G), int((wx - X0) // G)
                tex.append((p, gi, gj, bool(core[hi, hj])))
                if core[hi, hj]:
                    acc[0][gi, gj] += lm[p:p + 3]
                    acc[1][gi, gj] += 1
    have = acc[1] > 0
    mean = np.zeros((N, N, 3))
    mean[have] = acc[0][have] / acc[1][have][:, None]
    _d, (ii, jj) = distance_transform_edt(~have, return_indices=True)
    if smooth:
        def nc(sig):
            wsum = gaussian_filter(have.astype(np.float64), sig)
            out = np.stack([gaussian_filter(mean[..., q], sig) for q in range(3)], -1) / np.maximum(wsum, 1e-9)[..., None]
            return out, wsum > 1e-3
        near = mean[ii, jj]
        a1, ok1 = nc(5.0)
        a2, ok2 = nc(16.0)
        a2 = np.where(ok2[..., None], a2, near)
        a1 = np.where(ok1[..., None], a1, a2)
        dw = _d * G
        w1 = np.clip(dw / 160.0, 0, 1)
        w1 = (w1 * w1 * (3 - 2 * w1))[..., None]
        w2 = np.clip((dw - 160.0) / 600.0, 0, 1)
        w2 = (w2 * w2 * (3 - 2 * w2))[..., None]
        soft = near * (1 - w1) + (a1 * (1 - w2) + a2 * w2) * w1
    nfill = 0
    for p, gi, gj, src in tex:
        if src:
            continue
        ref = mean[ii[gi, gj], jj[gi, gj]]
        if smooth and sum(lm[p:p + 3]) < 0.6 * ref.sum():
            lm[p:p + 3] = bytes(int(round(v)) for v in soft[gi, gj])
            nfill += 1
            continue
        if sum(lm[p:p + 3]) < 0.6 * ref.sum():
            lm[p:p + 3] = bytes(int(round(v)) for v in ref)
            nfill += 1
    print("terrain lightmap: %d texels past / at the hull filled from the nearest lit hull texel (of %d)" % (nfill, len(tex)))
    return bytes(lm)


# [t1l1seams 2026-12-21, QA of the r6 film: "a paler patch with a straight diagonal edge just inside the outline"]
# TREES_LMSOFT 1 (default): the retail lightmap lights the terrain patch by patch out here - the outermost column
# west of x -7168 is a flat 36 (of 255), the next a flat 24, a x1.5 step on a straight patch edge 512 u inside the
# outline (and the same along other edges). With the ring matched to the outer level that step is the last straight
# line left from the fall. On the outer terrain only (further than APRON_PLAY from every pathnode, weight rising over
# 500 u) the lightmap is a 224 u Gaussian of itself: a step becomes a ramp ~575 u wide. (Keeping the fine detail by a
# ratio of two blurs was tried first: it keeps the step too, one texel wide.) Shadows finer than that go soft out
# there; the apron trees get their own (apron_detail_lightmap). The ring reads the same lightmap (for_ring), so its
# shade follows. 0 = the lightmap's own levels
LMSOFT = os.environ.get("TREES_LMSOFT", "1") == "1"


def soften_apron_lightmap(b, lm):
    import numpy as np
    from scipy.ndimage import gaussian_filter
    from scipy.spatial import cKDTree
    L = lumps_of(b)
    tro, trl = L[22]
    G, X0, Y0 = 32.0, -7680.0, -6784.0
    W, H = int((3584.0 - X0) / G) + 1, int((8064.0 - Y0) / G) + 1
    acc = np.zeros((H, W, 3))
    cnt = np.zeros((H, W))
    tex = []
    for i in range(trl // 388):
        o = tro + i * 388
        _f, sc, s0, t0 = struct.unpack_from("<4B", b, o)
        x, y = struct.unpack_from("<2b", b, o + 36)
        page = struct.unpack_from("<H", b, o + 42)[0]
        n, step = sc * 8 + 1, 64.0 / sc
        for j in range(n):
            for k in range(n):
                q = page * 128 * 128 * 3 + ((t0 + j) * 128 + (s0 + k)) * 3
                r, c = int(round((y * 64 + j * step - Y0) / G)), int(round((x * 64 + k * step - X0) / G))
                tex.append((q, r, c))
                acc[r, c] += (lm[q], lm[q + 1], lm[q + 2])
                cnt[r, c] += 1
    ok = cnt > 0
    mean = np.zeros_like(acc)
    mean[ok] = acc[ok] / cnt[ok][:, None]

    def blur(sig):
        wsum = np.maximum(gaussian_filter(ok.astype(np.float64), sig), 1e-6)
        return np.stack([gaussian_filter(mean[..., q], sig) for q in range(3)], -1) / wsum[..., None]
    bw = blur(7.0)
    yy, xx = np.nonzero(ok)
    dn = np.zeros((H, W))
    dn[yy, xx] = cKDTree(np.array(_pathnodes(b))).query(np.column_stack([X0 + xx * G, Y0 + yy * G]))[0]
    w = np.clip((dn - APRON_PLAY) / 500.0, 0, 1)
    w = (w * w * (3 - 2 * w))[..., None]
    new = np.clip(mean + w * (bw - mean), 0, 255)
    lm = bytearray(lm)
    n_ch = 0
    for q, r, c in tex:
        v = bytes(int(round(u)) for u in new[r, c])
        if w[r, c, 0] > 0.0 and v != bytes(lm[q:q + 3]):
            lm[q:q + 3] = v
            n_ch += 1
    print("apron lightmap softened: %d terrain texels (further than %.0f u from the play area)" % (n_ch, APRON_PLAY))
    return bytes(lm)


# [t1l1seams 2026-12-20] AIR VIS. The retail vis data was compiled for a fall that never drew the map (terrain off, fog
# closed to 2-4 k): along the fall line the PVS changes with the leaf the eye is in - the thin leaves at 760-1190 u
# above the landing see 153 of 458 terrain patches / 147 of 393 static models where the leaves above and below see
# 342 / 329, so half the map blinks out for about a second on the final approach, and the cabin leaf sees 16 patches.
# With the map drawn through the whole fall (gags/t1l1_falling.scr change_lod) those are visible pops. Every cluster
# whose leaves all start above AIRVIS_Z (the layered air leaves over the map - nobody walks there) now sees the UNION
# of what any of them sees, plus the clusters listed in AIRVIS_ALSO (the fall's last leaf, down into the barn roof).
# Render / snapshot culling only: no collision, no AI sight change (AI use traces, not the PVS, above the ground).
AIRVIS = os.environ.get("TREES_AIRVIS", "1") == "1"
AIRVIS_Z = int(os.environ.get("TREES_AIRVIS_Z", "-6100"))     # leaf floor: the ground slab's leaves start at -6716..-6400
# clusters with a leaf floor at or above this keep their stock rows: the plane ride and the breakup cabin (z ~6650) look
# out at the drop from there with the map fogged out - nothing down there is to draw from the cabin
AIRVIS_TOP = int(os.environ.get("TREES_AIRVIS_TOP", "6350"))
AIRVIS_ALSO = [tuple(float(v) for v in q.split(",")) for q in
               os.environ.get("TREES_AIRVIS_ALSO", "-3822,5051,-6300").split(";") if q.strip()]


def open_air_vis(b):
    """lump 15 with the air clusters' rows replaced by their union"""
    L = lumps_of(b)
    lo, ll = L[8]
    vo, vl = L[15]
    ncl, cb = struct.unpack_from("<ii", b, vo)
    assert vl == 8 + ncl * cb, (vl, ncl, cb)
    floor = {}
    for i in range(ll // 64):
        cl = struct.unpack_from("<i", b, lo + 64 * i)[0]
        z = struct.unpack_from("<i", b, lo + 64 * i + 16)[0]          # mins[2]
        if cl >= 0:
            floor[cl] = min(floor.get(cl, 1 << 30), z)
    top = {}
    for i in range(ll // 64):
        cl = struct.unpack_from("<i", b, lo + 64 * i)[0]
        if cl >= 0:
            top[cl] = max(top.get(cl, -(1 << 30)), struct.unpack_from("<i", b, lo + 64 * i + 16)[0])
    air = sorted(c for c, z in floor.items() if z >= AIRVIS_Z and top[c] < AIRVIS_TOP)
    po, pl = L[1]
    no, _nl = L[9]

    def cluster_at(p):
        n = 0
        while n >= 0:
            pi, c0, c1 = struct.unpack_from("<3i", b, no + 36 * n)
            nx, ny, nz, d = struct.unpack_from("<4f", b, po + 16 * pi)
            n = c0 if nx * p[0] + ny * p[1] + nz * p[2] - d >= 0 else c1
        return struct.unpack_from("<i", b, lo + 64 * (-(n + 1)))[0]
    also = sorted({cluster_at(p) for p in AIRVIS_ALSO} - {-1} - set(air))
    vis = bytearray(b[vo:vo + vl])
    union = 0
    for c in air + also:
        union |= int.from_bytes(vis[8 + c * cb:8 + (c + 1) * cb], "little")
    for c in air + also:
        union |= 1 << c
    row = union.to_bytes(cb, "little")
    for c in air + also:
        vis[8 + c * cb:8 + (c + 1) * cb] = row
    print("air vis: %d air clusters (leaf floors >= %d) + %d listed now see %d of %d clusters" % (
        len(air), AIRVIS_Z, len(also), bin(union).count("1"), ncl))
    return bytes(vis)


# [t1l1seams 2026-12-21, bug-13603] APRON. The sky-room ring cannot cover the map's edge: the sky portal is a nested view
# drawn BEFORE the main view, which clears depth (tr_backend.c RB_BeginDrawingView) - world surfaces always draw over
# it. So what has to cross the terrain's stair-stepped outline is put on the REAL map's side, all render-only and all
# further than APRON_PLAY from every info_pathnode (the playable middle; the outer terrain is seen from the fall only):
#   * scattered static trees on the bare outer terrain (no collision, no entity - like the card-tree replacements);
#   * the outer APRON_LM_W u of the terrain lightmap carry the same broad blotch noise (gen_t1l1_ring.apron_noise) the
#     ring's shade carries outside, so light and dark patches run ACROSS the outline;
#   * the creek's end. The creek is a trench of HOLES in the terrain (variance-node flags, _terr_holes) over a water
#     brush, with its banks in the script object $creek. West of the last hole (x -7104) the terrain itself carries on
#     as a basin below the water level (x -7424..-7104, y 6400..6720, 100 u deep) that the water brush does not reach
#     (it ends on the line (-7157 6352)-(-6981 6562)): a dry dark pit, then a rim 16..64 u above the water to the
#     outline at x -7680. User ruling 2026-12-21 "the river should connect": TREES_CREEK_CUT 1 (default) cuts a
#     channel through that rim in the terrain HEIGHTS (lump 22, 2 patches, bed 36 u under the water, their LOD
#     variance raised so the cut holds at any distance), and a level static water sheet (creek_fill, 2 u over the
#     brush's level) lies from the brush's end over the basin and the channel to 24 u past the outline, where the
#     ring's river starts on the same axis at the same width. Heights are collision too: the cut lies 2.2 k from the
#     nearest info_pathnode, on terrain no path reaches. 0 = heights untouched: the sheet fills the basin only.
#     The EAST end the same way: the trench turns north-east at x 3100 and its holes run on past the water brush
#     (which ends on x 3196 / y 6612) into a shallow basin that falls to the outline (x 3584, y 6656..6848, 0..-6 u
#     there): a second sheet (creekfill_e) and a bed cut into the basin's outlet; 4.2 k from the nearest pathnode.
APRON = os.environ.get("TREES_APRON", "1") == "1"
APRON_PLAY = 1100.0             # keep-out round every info_pathnode
# [t1l1seams 2026-12-21, film of r9 / t9] TREES_FULLFOOT 1 (default, with RING_EDGEWOOD): the map draws EVERY terrain
# patch in the fall, the 22 of the north row (y 7552..8064) and the others that lie wholly outside the hull too - the
# film showed that row as a bare pale strip with ruler edges between the map's north wood and the ring's (overlay of
# the patch lines on the frame, tools/overlay.py), and the ring's trees that stood on it cut off at the ground. The
# 'drawn' mask is now the whole footprint: the outer rows get real trees, the ring plants none there. Past the hull
# wall (nobody walks there) the play area's keep-out is APRON_PLAY_OUT. 0 = the hull-reaching patches only (r9)
FULLFOOT = os.environ.get("TREES_FULLFOOT", "1") == "1"
APRON_PLAY_OUT = 450.0
OUT_FILL = 0.85                 # past the hull: at least this share of the neighbouring wood's density, see apron_spots
OUT_DMAX = 28.0                 # ... of at most this many trees / M u^2
OUT_ROW_W = 700.0               # "outer rows" = past the hull and no further than this inside the terrain's outline
APRON_STEP = 360.0              # jittered lattice of candidate spots
APRON_KEEP = float(os.environ.get("TREES_APRON_KEEP", "0.8"))
APRON_LM_W = 900.0
CREEK_Z = -7096.0               # the creek's water brush top
CREEK_CUT = os.environ.get("TREES_CREEK_CUT", "1") == "1"
# channels: (start inside the basin, end past the outline). West: through the 16..64 u rim. East: the basin already
# falls to the outline (0..-6 u there), the cut only gives it a bed
CUTS = (((-7300.0, 6560.0), (-7720.0, 6560.0)), ((3290.0, 6752.0), (3640.0, 6752.0)))
CUT_HALF, CUT_BANK, CUT_DEPTH = 105.0, 110.0, 36.0     # level bed half width, bank run, bed below the water
SHEET_LAP = 24.0                # the sheets reach this far in under the water brush's end, and past the terrain's outline
WEST_X, EAST_X = -7680.0, 3584.0                        # the terrain's outline (asserted in creek_fill)


def _hp_tip(a, b):
    """half plane beyond the edge a-b of the water brush, seen from the brush (a -> b with the brush on the right)"""
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
    return (nx, ny, -(nx * a[0] + ny * a[1]) + SHEET_LAP)


# level water sheets: (model name, origin x y, 64 u lattice box looked at, pieces); a piece = half planes
# (nx, ny, c: kept where nx x + ny y + c >= 0), the sheet is the union of the pieces
SHEETS = (
    # west: beyond the brush's end edge (-7157 6352)-(-6981 6562) (surface 12938), to SHEET_LAP past the outline
    ("creekfill", (-7300.0, 6560.0), (-7744, 6336, -6912, 6976 if os.environ.get("RING_CREEK_CURVE", "1") == "1" else 6784),
     ((_hp_tip((-7157.0, 6352.0), (-6981.0, 6562.0)), (1.0, 0.0, -(WEST_X - SHEET_LAP))),)),
    # east: the brush (surface 12935) ends on x 3196 (y 6254..6612) and on y 6612 (x 2837..3196); the trench's holes
    # run on north of it, the basin east of it
    ("creekfill_e", (3400.0, 6720.0), (2816, 6528, 3648, 6976),
     (((1.0, 0.0, -(3196.0 - SHEET_LAP)), (-1.0, 0.0, EAST_X + SHEET_LAP)),
      ((-1.0, 0.0, 3196.0 - SHEET_LAP), (0.0, 1.0, -(6612.0 - SHEET_LAP))))),
)


# the curved west channel (gen_t1l1_ring.CURVE / CREEK_PATH_W): level bed to CH_BED from the centreline, the water's
# edge at CH_EDGE (280 u of water, the creek's own width at its end), a bank rising over CH_BANK to the old ground or
# to CH_TOP over the water, whichever is higher - so the end basin beside the channel becomes bank (it was a pond
# 320 u wide: the river changed width there). Fades in over the first 220 u from the creek's end; no vertex of a
# terrain square the map leaves open (the creek's trench) is moved.
CH_BED, CH_EDGE, CH_BANK, CH_TOP, CH_FILL_R = 100.0, 140.0, 90.0, 20.0, 560.0


def _sm(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def _path_ds(x, y):
    """(distance from the west channel's centreline, way along it from the creek's end; < 0 = behind the end)"""
    import gen_t1l1_ring as R
    best, bs, acc = 1e9, 0.0, 0.0
    P = R.CREEK_PATH_W
    for k, (a, b) in enumerate(zip(P, P[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy)
        s = ((x - a[0]) * dx + (y - a[1]) * dy) / ln
        sc = s if k == 0 and s < 0 else max(0.0, min(ln, s))
        d = math.hypot(x - a[0] - max(0.0, min(ln, s)) * dx / ln, y - a[1] - max(0.0, min(ln, s)) * dy / ln)
        if d < best:
            best, bs = d, acc + sc
        acc += ln
    return best, bs


def _chan_z(x, y, z0):
    if not (-7780.0 < x < -6800.0 and 5800.0 < y < 7300.0):
        return z0
    d, s = _path_ds(x, y)
    w = _sm((s - 40.0) / 180.0)
    if w <= 0.0 or d >= CH_FILL_R:
        return z0
    top = max(z0, CREEK_Z + CH_TOP)
    if d <= CH_BED:
        zp = min(z0, CREEK_Z - CUT_DEPTH)
    elif d <= CH_EDGE:
        zp = min(z0, CREEK_Z - CUT_DEPTH * (1.0 - _sm((d - CH_BED) / (CH_EDGE - CH_BED))))
    elif d <= CH_EDGE + CH_BANK:
        zp = CREEK_Z + (top - CREEK_Z) * _sm((d - CH_EDGE) / CH_BANK)
    else:
        zp = z0 + (top - z0) * _sm((CH_FILL_R - d) / 120.0)
    return z0 + (zp - z0) * w


# the gullies (gen_t1l1_ring.GULLY): water half width hw(s) (R.GULLY_HW), the ground under the water to hw + G_GAP
# (so no terrain triangle can stand over the water inside the strip's edge, whatever the 64 u grid does with the
# curve), a wall rising over G_WALL to the bank top, the top carried on and handed back to the old ground over
# G_BLEND; any hollow within G_FLOOR_R (the dry end basins) is filled to 40 u over the water
G_GAP, G_WALL, G_BLEND, G_FLOOR_R = 28.0, 56.0, 260.0, 450.0
GULLY_LM = (9, 9, 17)           # terrain lightmap on the banks: the grass under it reads like the bank model's rock
_SHEET_POLYS = {}               # QA: the water sheets' polygons of this build, world x/y


def _gpath(x, y, P):
    """(distance from a path, way along it); the first and last segments run on as straight lines"""
    best, bs, acc = 1e9, 0.0, 0.0
    n = len(P) - 1
    for k, (a, b) in enumerate(zip(P, P[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy)
        s = ((x - a[0]) * dx + (y - a[1]) * dy) / ln
        sc = max(-1e9 if k == 0 else 0.0, min(1e9 if k == n - 1 else ln, s))
        d = math.hypot(x - a[0] - sc * dx / ln, y - a[1] - sc * dy / ln)
        if d < best:
            best, bs = d, acc + sc
        acc += ln
    return best, bs


def _gully_ends():
    """(path, box x0 x1 y0 y1, terrain vertices moved where, bank top at the creek's end, bank top 350 u on, water
    half widths, lightmap toned where). West of x -7104 / east of x 3200 only: the columns nearer the creek hold
    corners of its open squares or lie under the bank model"""
    import gen_t1l1_ring as R
    return ((R.CREEK_PATH_W, (-7800.0, -6900.0, 5700.0, 7700.0), lambda x: x <= -7168.0, 100.0, 72.0, R.GULLY_HW[0],
             lambda x: x <= -7090.0),
            (R.CREEK_PATH_E, (3000.0, 3700.0, 6000.0, 7800.0), lambda x: x >= 3264.0, 100.0, 50.0, R.GULLY_HW[1],
             lambda x: x >= 3196.0))


def _gully_hw(hw, s):
    return hw[0] + (hw[1] - hw[0]) * _sm(s / 350.0)


def _gully_at(x, y):
    """the nearer channel: (distance from its centreline, way along it, its row of _gully_ends) or None"""
    out = None
    for e in _gully_ends():
        if e[1][0] < x < e[1][1] and e[1][2] < y < e[1][3]:
            d, s = _gpath(x, y, e[0])
            if out is None or d < out[0]:
                out = (d, s, e)
    return out


def _gully_z(x, y, z0):
    g = _gully_at(x, y)
    if g is None or not g[2][2](x):
        return z0
    d, s, e = g
    top = CREEK_Z + e[3] + (e[4] - e[3]) * _sm(s / 350.0)
    bed = _gully_hw(e[5], s) + G_GAP
    zb = CREEK_Z - CUT_DEPTH
    if d <= bed:
        return min(z0, zb)
    if d <= bed + G_WALL:
        return zb + (top - zb) * _sm((d - bed) / G_WALL)
    z = z0 + (top - z0) * (1.0 - _sm((d - bed - G_WALL) / G_BLEND))
    if d < G_FLOOR_R + 150.0:
        z = max(z, CREEK_Z + 40.0 - 160.0 * _sm((d - G_FLOOR_R) / 150.0))
    return z


def _strip(P, hw, back):
    """a smooth strip along a path: quads [(x, y) x 4], from `back` u behind its start to its end"""
    a, b = P[0], P[1]
    ln = math.hypot(b[0] - a[0], b[1] - a[1])
    line = [(a[0] - (b[0] - a[0]) / ln * back * k / 6.0, a[1] - (b[1] - a[1]) / ln * back * k / 6.0) for k in range(6, 0, -1)] + list(P)
    acc = [0.0]
    for p, q in zip(line, line[1:]):
        acc.append(acc[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    lr = []
    for k, p in enumerate(line):
        p0, p1 = line[max(0, k - 1)], line[min(len(line) - 1, k + 1)]
        tl = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        nx, ny = -(p1[1] - p0[1]) / tl, (p1[0] - p0[0]) / tl
        h = _gully_hw(hw, acc[k] - back)
        lr.append(((p[0] + nx * h, p[1] + ny * h), (p[0] - nx * h, p[1] - ny * h)))
    return [[lr[k][0], lr[k][1], lr[k + 1][1], lr[k + 1][0]] for k in range(len(lr) - 1)]


def _cut_dist(x, y):
    """distance from the nearest channel's centreline; 1e9 behind a channel's start (its butt end in the basin)"""
    import gen_t1l1_ring as R
    if R.GULLY:
        g = _gully_at(x, y)
        return 1e9 if g is None else g[0]
    best = 1e9
    if R.CURVE and -7900.0 < x < -6700.0 and 5700.0 < y < 7500.0:
        d, s = _path_ds(x, y)
        if s > 0.0:
            best = d
    for (ax, ay), (bx, by) in (CUTS[1:] if R.CURVE else CUTS):
        dx, dy = bx - ax, by - ay
        ln = math.hypot(dx, dy)
        s = ((x - ax) * dx + (y - ay) * dy) / ln
        if s < -10.0:
            continue
        s = max(0.0, min(ln, s))
        best = min(best, math.hypot(x - ax - s * dx / ln, y - ay - s * dy / ln))
    return best


def _cut_z(x, y, z0):
    """the terrain height with the channels: level bed, banks rising to the old ground over CUT_BANK"""
    import gen_t1l1_ring as R
    if R.GULLY:
        return _gully_z(x, y, z0)
    if R.CURVE and x < 0.0:
        return _chan_z(x, y, z0)
    d = _cut_dist(x, y)
    if d >= CUT_HALF + CUT_BANK:
        return z0
    bed = CREEK_Z - CUT_DEPTH
    if d <= CUT_HALF:
        return min(z0, bed)
    t = (d - CUT_HALF) / CUT_BANK
    return min(z0, bed + (z0 - bed) * t * t * (3 - 2 * t))


def creek_cut_lump(tr, quiet=False):
    """lump 22 with the channel: heights of the touched patches rewritten (base kept, the 9x9 bytes at 304), their
    variance nodes >= 160. A vertex shared by two patches gets the same height in both (even z, like the bases)."""
    import gen_t1l1_ring as R
    prot = set()
    if R.CURVE:
        for hx, hy in _terr_holes(None, bytes(tr)):
            prot.update(((hx, hy), (hx + 64, hy), (hx, hy + 64), (hx + 64, hy + 64)))
    tr = bytearray(tr)
    n_p = n_v = 0
    for i in range(len(tr) // 388):
        o = i * 388
        x, y = struct.unpack_from("<2b", tr, o + 36)
        base = struct.unpack_from("<h", tr, o + 38)[0]
        ch = False
        if R.GULLY:
            zn = [base + 2.0 * tr[o + 304 + q] for q in range(81)]
            for j in range(9):
                for k in range(9):
                    if (x * 64 + k * 64, y * 64 + j * 64) in prot:
                        continue
                    z1 = _cut_z(x * 64 + k * 64.0, y * 64 + j * 64.0, zn[j * 9 + k])
                    if abs(z1 - zn[j * 9 + k]) > 0.5:
                        zn[j * 9 + k] = 2.0 * round(z1 / 2.0)
                        ch = True
                        n_v += 1
            if ch:
                nb = min(base, int(min(zn)))
                nb -= nb % 2
                assert max(zn) - nb <= 510, (x, y, nb, max(zn))
                struct.pack_into("<h", tr, o + 38, nb)
                for q in range(81):
                    tr[o + 304 + q] = int(round((zn[q] - nb) / 2.0))
                n_p += 1
                for q in range(126):
                    v = struct.unpack_from("<H", tr, o + 52 + 2 * q)[0]
                    struct.pack_into("<H", tr, o + 52 + 2 * q, (v & 0xF800) | max(v & 0x7FF, 160))
            continue
        for j in range(9):
            for k in range(9):
                if (x * 64 + k * 64, y * 64 + j * 64) in prot:
                    continue
                z0 = base + 2.0 * tr[o + 304 + j * 9 + k]
                z1 = _cut_z(x * 64 + k * 64.0, y * 64 + j * 64.0, z0)
                if z1 < z0 - 0.5 or (R.CURVE and z1 > z0 + 0.5):
                    assert base % 2 == 0, (x, y, base)
                    h = int(round(z1 / 2.0)) - base // 2
                    assert 0 <= h <= 255, (x, y, base, z1)
                    if h != tr[o + 304 + j * 9 + k]:
                        tr[o + 304 + j * 9 + k] = h
                        ch = True
                        n_v += 1
        if ch:
            n_p += 1
            for q in range(126):
                v = struct.unpack_from("<H", tr, o + 52 + 2 * q)[0]
                struct.pack_into("<H", tr, o + 52 + 2 * q, (v & 0xF800) | max(v & 0x7FF, 160))
    if not quiet:
        print("creek cut: %d height samples %s in %d terrain patches" % (n_v, "moved" if R.CURVE else "lowered", n_p))
    return bytes(tr)


def creek_cut(b):
    L = lumps_of(b)
    return creek_cut_lump(b[L[22][0]:L[22][0] + L[22][1]])


def _terr_holes(b, lump=None):
    """-> {(x, y)}: min corners of the 64 u terrain squares the map does not draw whole (a hole, or one triangle of
    the two). The engine drops a triangle when its variance node carries flag bit 12 / 13 (renderer R_AllocateTri's
    check, cm_terrain.c CM_PickTerrainSquareMode); this is CM_CalculateTerrainIndices."""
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
    if lump is None:
        L = lumps_of(b)
        lump = b[L[22][0]:L[22][0] + L[22][1]]
    b = lump
    out = set()
    for p in range(len(b) // 388):
        o = p * 388
        x, y = struct.unpack_from("<2b", b, o + 36)
        vt = struct.unpack_from("<126H", b, o + 52)
        d = 1 if b[o] & 0x80 else 0
        for i in range(8):
            for j in range(8):
                v0, v1 = g[d][i][j]
                if (vt[v0[1] * 63 + v0[0]] & v0[2]) or (vt[v1[1] * 63 + v1[0]] & v1[2]):
                    out.add((x * 64 + i * 64, y * 64 + j * 64))
    assert len(out) > 1500, len(out)
    return out


CREEK_TINT = (0.002, 0.050, 0.047)      # lands on the creek's brush as filmed (5 21 21 of 255): see gen_t1l1_ring.RIVER_TINT
_EXTRA = []                     # pak members made by patch_bsp (the creek sheet's model)


def _heights():
    """-> z(x, y) on the terrain (bilinear in the 64 u height grid, the creek cut applied) or None off it"""
    import gen_t1l1_ring as R
    pat = {(int(x), int(y)): h for x, y, h in R.terrain()}
    grid = {}
    for (px, py), h in pat.items():          # the patches' origins are not on one 512 u lattice: index the 64 u grid
        for j in range(9):
            for i in range(9):
                grid[(px + i * 64, py + j * 64)] = float(h[j, i])
    assert R.HMFIX, "TREES_APRON needs the ring generator's true heights (RING_HMFIX 1)"

    def z(x, y):
        gx, gy = int(x // 64) * 64, int(y // 64) * 64
        q = [grid.get((gx + a, gy + c)) for c in (0, 64) for a in (0, 64)]
        if None in q:
            return None
        tx, ty = (x - gx) / 64.0, (y - gy) / 64.0
        return q[0] * (1 - tx) * (1 - ty) + q[1] * tx * (1 - ty) + q[2] * (1 - tx) * ty + q[3] * tx * ty
    return z, pat


def _pathnodes(b):
    L = lumps_of(b)
    ent = b[L[14][0]:L[14][0] + L[14][1]].decode("latin-1")
    out = []
    for blk in re.findall(r"\{[^{}]*\}", ent):
        if '"info_pathnode"' in blk:
            o = re.search(r'"origin"\s+"([-\d. ]+)"', blk)
            if o:
                v = [float(q) for q in o.group(1).split()]
                out.append((v[0], v[1]))
    assert len(out) > 500, len(out)
    return out


def _drawn_mask(pat):
    """128 u raster (gen_t1l1_ring's): cells of every terrain patch the map draws - all of them (FULLFOOT); before,
    only the patches that reach into the hull"""
    import numpy as np
    import gen_t1l1_ring as R
    hull = R.hull_mask()
    m = np.zeros_like(hull)
    full = FULLFOOT and R.EDGEWOOD
    for (px, py) in pat:
        r0, c0 = int((R.E - (py + 512)) // R.RES), int((px + R.E) // R.RES)
        if full or hull[r0:r0 + 4, c0:c0 + 4].any():
            m[r0:r0 + 4, c0:c0 + 4] = True
    return m, hull


# [t1l1seams 2026-12-21, QA of the r6 film] EDGE WOOD (gen_t1l1_ring.EDGEWOOD): see there. The field both generators
# plant from: the map's own trees (the 298 commontree statics + the 348 3D trees that replace the card pines) as a
# density (trees / M u^2, 384 u Gaussian on the ring's 128 u raster), spread EDGE_REACH over the bare ground beside
# them, and past the outline the value of the nearest drawn cell
EDGE_REACH = 1400.0             # a wood this near carries on over the bare outer terrain
EDGE_DMAX = 16.0                # trees / M u^2 at most
EDGE_GATE = (3.0, 7.0)          # below 3 / M (a lone row far off) nothing is planted, full from 7 / M
EDGE_IN = 1300.0                # inside the outline: only this outer belt of the terrain is planted
EDGE_W = 2000.0                 # outside: the map's density hands over to the countryside's own over this distance
EDGE_STEP = 150.0               # jittered lattice of candidate spots
EDGE_GAP = 130.0                # two trees never nearer
_EDGE = None
_TREE_XY = []                   # the map's own trees of this build (patch_bsp)


def edge_wood(tree_xy=None):
    """-> (Da, De, drawn, dout) on the ring's raster: target density on the drawn terrain, the same carried past the
    outline, the drawn mask, distance from it. Da[...] is 0 where no wood is near"""
    global _EDGE
    if _EDGE is None:
        import numpy as np
        from scipy.ndimage import distance_transform_edt, gaussian_filter, maximum_filter
        import gen_t1l1_ring as R
        xy = tree_xy if tree_xy is not None else _TREE_XY
        assert len(xy) > 500, len(xy)
        _z, pat = _heights()
        drawn, _hull = _drawn_mask(pat)
        cnt = np.zeros(drawn.shape, np.float64)
        for x, y in xy:
            x, y = struct.unpack("<2f", struct.pack("<2f", x, y))          # as the bsp stores them (both generators)
            cnt[int((R.E - y) // R.RES), int((x + R.E) // R.RES)] += 1.0
        cell = R.RES * R.RES / 1e6
        den = gaussian_filter(drawn.astype(np.float64), 3.0)
        D = np.where(drawn, gaussian_filter(cnt, 3.0) / cell / np.maximum(den, 0.35), 0.0)
        k = int(EDGE_REACH / R.RES)
        yy, xx = np.ogrid[-k:k + 1, -k:k + 1]
        Dm = gaussian_filter(maximum_filter(D, footprint=xx * xx + yy * yy <= k * k), 2.0)
        g = np.clip((Dm - EDGE_GATE[0]) / (EDGE_GATE[1] - EDGE_GATE[0]), 0, 1)
        Da = np.where(drawn, np.clip(Dm, 0, EDGE_DMAX) * g * g * (3 - 2 * g), 0.0)
        dd, (ii, jj) = distance_transform_edt(~drawn, return_indices=True)
        De = gaussian_filter(Da[ii, jj], 1.5)
        # how far out the wood reaches, as lobes (0.4 .. 1.9 x EDGE_W over ~1.5 k): a belt of one depth all round
        # would draw the map's outline again, one step further out
        nz = gaussian_filter(np.random.default_rng(1950).standard_normal(drawn.shape), 6.0)
        K = np.clip(1.0 + 0.75 * nz / nz.std(), 0.4, 1.9)
        _EDGE = (Da, De, drawn, dd * R.RES, D, K, Dm)
    return _EDGE[:4]


def edge_out(all_xy):
    """the ring's side: the density the terrain's outer belt really carries (the map's own trees + the apron's, which
    the play area's keep-out thins in places), read at the nearest drawn cell; nothing below 2 / M"""
    import numpy as np
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    import gen_t1l1_ring as R
    _da, _de, drawn, _dout = edge_wood()
    cnt = np.zeros(drawn.shape, np.float64)
    for x, y in all_xy:
        cnt[int((R.E - y) // R.RES), int((x + R.E) // R.RES)] += 1.0
    den = gaussian_filter(drawn.astype(np.float64), 3.0)
    D2 = np.where(drawn, gaussian_filter(cnt, 3.0) / (R.RES * R.RES / 1e6) / np.maximum(den, 0.35), 0.0)
    _dd, (ii, jj) = distance_transform_edt(~drawn, return_indices=True)
    De = gaussian_filter(D2[ii, jj], 1.5)
    g = np.clip((De - 2.0) / 3.0, 0, 1)
    return np.clip(1.25 * De, 0, EDGE_DMAX) * g * g * (3 - 2 * g)      # x 1.25: the bare 70 u each side of the outline


def apron_spots(b, taken):
    """scattered trees on the bare outer terrain: (x, y, z, kind, scale, yaw). `taken` = spots that already hold a tree
    or a prop (300 u clear)."""
    import numpy as np
    from scipy.ndimage import binary_erosion
    from scipy.spatial import cKDTree
    import gen_t1l1_ring as R
    z, pat = _heights()
    drawn, hull = _drawn_mask(pat)
    core = binary_erosion(hull & drawn, iterations=1)
    play = cKDTree(np.array(_pathnodes(b)))
    have = cKDTree(np.array(taken))
    holes = cKDTree(np.array([(hx + 32.0, hy + 32.0) for hx, hy in _terr_holes(b)]))
    rng = np.random.default_rng(1947)
    xs = [k[0] for k in pat]
    ys = [k[1] for k in pat]
    out = []
    y = min(ys)
    while y < max(ys) + 512:
        x = min(xs)
        while x < max(xs) + 512:
            px, py = x + rng.random() * APRON_STEP, y + rng.random() * APRON_STEP
            u = rng.random(4)
            x += APRON_STEP
            r, c = int((R.E - py) // R.RES), int((px + R.E) // R.RES)
            if u[0] > APRON_KEEP or not core[r, c]:
                continue
            if play.query((px, py))[0] < APRON_PLAY or have.query((px, py))[0] < 300.0:
                continue
            if holes.query((px, py))[0] < 200.0:       # the creek's trench: no ground there, whatever the heights say
                continue
            zz = z(px, py)
            if zz is None or zz < CREEK_Z + 24.0 or (CREEK_CUT and _cut_dist(px, py) < CUT_HALF + CUT_BANK + 60.0):
                continue
            zn = (z(px + 48, py), z(px, py + 48))
            if None in zn or max(abs(zn[0] - zz), abs(zn[1] - zz)) > 40.0:      # banks and cuts stay bare
                continue
            kind = "commontree" if u[1] < 0.85 else "juniper"      # the map's own species (no oak stands on the real map)
            out.append((px, py, zz, kind, 0.8 + 0.4 * u[2], 360.0 * u[3]))
        y += APRON_STEP
    if R.EDGEWOOD:
        from scipy.ndimage import distance_transform_edt
        Da, _de, _dr, _do = edge_wood()
        Dloc = _EDGE[4]
        din = distance_transform_edt(drawn) * R.RES
        rng2 = np.random.default_rng(1949)
        cells = {}
        for q in out:
            cells.setdefault((int(q[0] // EDGE_GAP), int(q[1] // EDGE_GAP)), []).append((q[0], q[1]))
        n0 = len(out)
        y = min(ys)
        while y < max(ys) + 512:
            x = min(xs)
            while x < max(xs) + 512:
                px, py = x + rng2.random() * EDGE_STEP, y + rng2.random() * EDGE_STEP
                u = rng2.random(4)
                x += EDGE_STEP
                r, c = int((R.E - py) // R.RES), int((px + R.E) // R.RES)
                if not all(drawn[int((R.E - py - b_) // R.RES), int((px + a_ + R.E) // R.RES)]
                           for a_, b_ in ((0, 0), (60, 0), (-60, 0), (0, 60), (0, -60))):
                    continue                             # a trunk's clearance from the terrain's own edge
                want = Da[r, c] * _sm((EDGE_IN - din[r, c]) / 400.0) - Dloc[r, c]
                lim = APRON_PLAY
                if FULLFOOT and din[r, c] <= OUT_ROW_W and not any(
                        hull[int((R.E - py - b_) // R.RES), int((px + a_ + R.E) // R.RES)]
                        for a_, b_ in ((0, 0), (60, 0), (-60, 0), (0, 60), (0, -60))):
                    lim = APRON_PLAY_OUT                 # past the hull wall, on the terrain's outer rows
                    gate = Da[r, c] / max(1e-6, min(float(_EDGE[6][r, c]), EDGE_DMAX))
                    want = max(want, OUT_FILL * min(float(_EDGE[6][r, c]), OUT_DMAX) * gate)
                if u[0] > want * EDGE_STEP * EDGE_STEP / 1e6:
                    continue
                if play.query((px, py))[0] < lim or have.query((px, py))[0] < EDGE_GAP or holes.query((px, py))[0] < 200.0:
                    continue
                zz = z(px, py)
                low = CREEK_Z + 24.0 if (lim == APRON_PLAY or py < 7300.0) else -1e9
                if zz is None or zz < low or (CREEK_CUT and _cut_dist(px, py) < CUT_HALF + CUT_BANK + 60.0):
                    continue
                zn = (z(px + 48, py), z(px, py + 48))
                if None in zn or max(abs(zn[0] - zz), abs(zn[1] - zz)) > 40.0:
                    continue
                ck = (int(px // EDGE_GAP), int(py // EDGE_GAP))
                if any(math.hypot(px - qx, py - qy) < EDGE_GAP for a_ in (-1, 0, 1) for b_ in (-1, 0, 1)
                       for qx, qy in cells.get((ck[0] + a_, ck[1] + b_), ())):
                    continue
                cells.setdefault(ck, []).append((px, py))
                out.append((px, py, zz, "commontree" if u[1] < 0.85 else "juniper", 0.8 + 0.4 * u[2], 360.0 * u[3]))
            y += EDGE_STEP
        print("edge wood: %d more trees on the outer %.0f u of the terrain, beside the map's own woods" % (len(out) - n0, EDGE_IN))
    return out


def apron_detail_lightmap(b, lm, spots):
    """terrain lightmap: a soft dark patch under every apron tree (the map's own card pines bake to 0.90 under the
    tree and 0.94 along a 400 u streak east of it - measured), and the dark tone of the creek's banks carried along
    the channels to the outline"""
    import numpy as np
    from scipy.spatial import cKDTree
    import gen_t1l1_ring as R
    L = lumps_of(b)
    tro, trl = L[22]
    pos, off = [], []
    for i in range(trl // 388):
        o = tro + i * 388
        _f, sc, s0, t0 = struct.unpack_from("<4B", b, o)
        x, y = struct.unpack_from("<2b", b, o + 36)
        page = struct.unpack_from("<H", b, o + 42)[0]
        n, step = sc * 8 + 1, 64.0 / sc
        for j in range(n):
            for k in range(n):
                pos.append((x * 64 + k * step, y * 64 + j * step))
                off.append(page * 128 * 128 * 3 + ((t0 + j) * 128 + (s0 + k)) * 3)
    pos = np.array(pos)
    f = np.ones(len(pos))
    kd = cKDTree(pos)
    for sp in spots:
        ix = kd.query_ball_point((sp[0] + 150.0, sp[1]), 320.0)
        if not ix:
            continue
        dx, dy = pos[ix, 0] - sp[0], pos[ix, 1] - sp[1]
        blob = 0.12 * np.exp(-(dx * dx + dy * dy) / (2 * 75.0 ** 2))
        streak = 0.06 * np.exp(-dy * dy / (2 * 50.0 ** 2)) * np.clip(dx / 60.0, 0, 1) * np.clip((420.0 - dx) / 120.0, 0, 1)
        f[ix] *= 1.0 - blob - streak
    n_b = 0
    tone = {}
    if CREEK_CUT:
        for q in range(len(pos)):
            x, y = pos[q]
            if R.GULLY:
                g = _gully_at(x, y)
                if g is not None and g[2][6](x):
                    d2 = g[0] - _gully_hw(g[2][5], g[1])
                    a = _sm((d2 + 30.0) / 18.0) * (1.0 - _sm((d2 - 40.0) / 30.0))
                    if a > 0.01:
                        tone[q] = a
                        n_b += 1
                continue
            if R.CURVE and x < 0.0:
                if not (-7760.0 < x < -6900.0 and 6200.0 < y < 7100.0):
                    continue
                d, s = _path_ds(x, y)
                a = 0.40 * _sm((s - 40.0) / 180.0) * np.exp(-((d - CH_EDGE - 45.0) / 60.0) ** 2)
            else:
                if not (3200.0 < x < 3700.0 and 6300.0 < y < 7200.0):
                    continue
                a = R.BANK_A * np.exp(-((_cut_dist(x, y) - CUT_HALF - CUT_BANK / 2.0) / 60.0) ** 2) if R.CURVE else 0.0
            if a > 0.01:
                f[q] *= 1.0 - a
                n_b += 1
    lm = bytearray(lm)
    for q in np.nonzero(f < 0.995)[0]:
        o = off[q]
        lm[o:o + 3] = bytes(int(round(v * f[q])) for v in lm[o:o + 3])
    for q, a in tone.items():
        o = off[q]
        lm[o:o + 3] = bytes(int(round(v * (1.0 - a) + c * a)) for v, c in zip(lm[o:o + 3], GULLY_LM))
    print("apron lightmap detail: %d texels under %d apron trees, %d along the channels' banks" % (
        int((f < 0.995).sum()) - (0 if tone else n_b), len(spots), n_b))
    return bytes(lm)


def apron_lightmap(b, lm):
    """the outer APRON_LM_W u of the drawn terrain: lightmap texels x (1 + A * noise * w), w 1 at the outline -> 0"""
    import numpy as np
    from scipy.ndimage import distance_transform_edt
    from scipy.spatial import cKDTree
    import gen_t1l1_ring as R
    L = lumps_of(b)
    _z, pat = _heights()
    drawn, _hull = _drawn_mask(pat)
    din = distance_transform_edt(drawn) * R.RES
    play = cKDTree(np.array(_pathnodes(b)))
    lm = bytearray(lm)
    tro, trl = L[22]
    n_tex = 0
    for i in range(trl // 388):
        o = tro + i * 388
        _f, sc, s0, t0 = struct.unpack_from("<4B", b, o)
        x, y = struct.unpack_from("<2b", b, o + 36)
        page = struct.unpack_from("<H", b, o + 42)[0]
        n, step = sc * 8 + 1, 64.0 / sc
        for j in range(n):
            for k in range(n):
                wx, wy = x * 64 + k * step, y * 64 + j * step
                r, c = int((R.E - min(wy, y * 64 + 511.0)) // R.RES), int((min(wx, x * 64 + 511.0) + R.E) // R.RES)
                w = 1.0 - (din[r, c] - 0.5 * R.RES) / APRON_LM_W
                if w <= 0.0 or play.query((wx, wy))[0] < APRON_PLAY:
                    continue
                w = min(1.0, w)
                g = 1.0 + R.APRON_NOISE_A * R.apron_noise_at(wx, wy) * w * w * (3 - 2 * w)
                q = page * 128 * 128 * 3 + ((t0 + j) * 128 + (s0 + k)) * 3
                lm[q:q + 3] = bytes(max(0, min(255, int(round(v * g)))) for v in lm[q:q + 3])
                n_tex += 1
    print("apron lightmap: %d terrain texels within %.0f u of the outline carry the shared blotch noise" % (n_tex, APRON_LM_W))
    return bytes(lm)


def _clip(poly, nx, ny, c):
    """the part of a convex polygon with nx * x + ny * y + c >= 0"""
    out = []
    for k in range(len(poly)):
        p, q = poly[k], poly[(k + 1) % len(poly)]
        dp, dq = nx * p[0] + ny * p[1] + c, nx * q[0] + ny * q[1] + c
        if dp >= 0:
            out.append(p)
        if (dp >= 0) != (dq >= 0):
            f = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f))
    return out


def creek_fill(b):
    """the level water sheets from the water brush's two ends over the end basins and channels to just past the
    outline: -> ([(pak members, vertex count, origin)], shader text). Model space = world - origin."""
    import gen_coop_sea as SEA
    z, _pat = _heights()
    assert min(k[0] for k in _pat) == WEST_X and max(k[0] for k in _pat) + 512 == EAST_X
    holes = _terr_holes(b)
    ref_skd = open(os.path.join(MAINMOD, "models", "coop_helmets", "us_helmetfit.skd"), "rb").read()
    ref_skc = open(os.path.join(MAINMOD, "models", "coop_helmets", "us_helmetfit.skc"), "rb").read()
    ft = SEA.selftest_skc_writer(ref_skc)
    out = []
    import gen_t1l1_ring as R
    sheets = SHEETS
    strips = {}
    if R.GULLY:
        # inside the bank model (its bed runs on dry past the water brush's end, to the plane that cuts the model
        # off): the lattice as before, the model's own walls are the shore. From there on: the strip
        sheets = (("creekfill", (-7300.0, 6560.0), (-7232, 6272, -6912, 6784),
                   ((_hp_tip((-7157.0, 6352.0), (-6981.0, 6562.0)), (1.0, 0.0, 7104.0)),)),
                  ("creekfill_e", (3400.0, 6720.0), (2816, 6528, 3264, 7040),
                   (((1.0, 0.0, -(3196.0 - SHEET_LAP)), (-1.0, 0.0, 3224.0)),
                    ((-1.0, 0.0, 3196.0 - SHEET_LAP), (0.0, 1.0, -(6612.0 - SHEET_LAP))))))
        ge = _gully_ends()
        strips = {"creekfill": _strip(ge[0][0], ge[0][5], 130.0), "creekfill_e": _strip(ge[1][0], ge[1][5], 160.0)}
    _SHEET_POLYS.clear()
    for name, org, (x0, y0, x1, y1), pieces in sheets:
        wet = set()
        for cx in range(x0, x1, 64):
            for cy in range(y0, y1, 64):
                q = [z(cx + a, cy + c) for c in (0, 64) for a in (0, 64)]
                if (cx, cy) in holes or (None not in q and min(q) < CREEK_Z + 20.0):
                    wet.add((cx, cy))
        keep = {(cx + a, cy + c) for (cx, cy) in wet for a in (-64, 0, 64) for c in (-64, 0, 64)}     # edges under ground
        keep = {k for k in keep if y0 <= k[1] < y1 and x0 <= k[0] < x1}
        verts, tris = [], []
        for (cx, cy) in sorted(keep):
            for piece in pieces:
                poly = [(cx, cy), (cx + 64.0, cy), (cx + 64.0, cy + 64.0), (cx, cy + 64.0)]
                for hp in piece:
                    poly = _clip(poly, *hp) if poly else poly
                if len(poly) < 3:
                    continue
                base = len(verts)
                for v in poly:
                    verts.append(((0.0, 0.0, 1.0), (v[0] / 512.0, v[1] / 512.0), (v[0] - org[0], v[1] - org[1], 2.0)))
                tris += [(base, base + k, base + k + 1) for k in range(1, len(poly) - 1)]
                _SHEET_POLYS.setdefault(name, []).append(poly)
        for poly in strips.get(name, ()):
            base = len(verts)
            for v in poly:
                verts.append(((0.0, 0.0, 1.0), (v[0] / 512.0, v[1] / 512.0), (v[0] - org[0], v[1] - org[1], 2.0)))
            tris += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
            _SHEET_POLYS.setdefault(name, []).append(poly)
        assert tris, "creek sheet empty: " + name
        tb = b"".join(struct.pack("<3i", *t) for t in tris)
        skd = SEA.build_skd(name + ".skd", [("water", tb, verts)], ref_skd[148:264], tail_from_ref=True)
        pts = [v[2] for v in verts]
        bmin = tuple(min(q[i] for q in pts) - 1 for i in range(3))
        bmax = tuple(max(q[i] for q in pts) + 1 for i in range(3))
        rad = math.sqrt(sum(max(abs(a), abs(c)) ** 2 for a, c in zip(bmin, bmax)))
        skc = SEA.build_skc(ft, bmin, bmax, rad, SEA.CHANNELS, [(0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)])
        tik = ("TIKI\n// GENERATED by docs/tools/gen_t1l1_trees.py - do not hand-edit. t1l1: level water sheet from one end of\n"
               "// the creek to the map's outline (render-only static model, seen from the fall).\nsetup\n{\n\tscale 1.0\n\tpath %s\n"
               "\tskelmodel %s.skd\n\tsurface water shader coop_t1l1_creekfill\n}\n\n"
               "animations\n{\n\tidle %s.skc\n}\n") % (TREE_DIR, name, name)
        print("creek sheet %s: %d cells, %d tris, %d verts" % (name, len(keep), len(tris), len(verts)))
        out.append(([("%s/%s.skd" % (TREE_DIR, name), skd), ("%s/%s.skc" % (TREE_DIR, name), skc),
                     ("%s/%s.tik" % (TREE_DIR, name), tik.encode("ascii"))], len(verts), org, name))
    sh = ("\n// the creek carried on to the map's outline at both ends (gen_t1l1_trees.creek_fill)\ncoop_t1l1_creekfill\n{\n\tcull none\n"
          "\tpolygonOffset\n\t{\n\t\tmap $whiteimage\n\t\trgbGen constant %.3f %.3f %.3f\n\t}\n}\n" % (R.GULLY_TINT if R.GULLY else CREEK_TINT))
    return out, sh


def patch_bsp(b, for_ring=False):
    sh_l = lumps_of(b)[0]
    shaders = []
    for i in range(sh_l[1] // 140):
        o = sh_l[0] + i * 140
        shaders.append((b[o:o + 64].split(b"\0")[0].decode("latin-1"),) + struct.unpack_from("<ii", b, o + 64))
    assert shaders[NODRAW_SHADER][0] == "textures/common/nodraw", shaders[NODRAW_SHADER]
    face_ix, card_ix, spots = card_trees(b, shaders)
    L = lumps_of(b)
    # lump 3: card faces -> nodraw
    surf = bytearray(b[L[3][0]:L[3][0] + L[3][1]])
    for i in face_ix:
        struct.pack_into("<i", surf, i * 108, NODRAW_SHADER)
    # lumps 24/25: static models
    col = b[L[24][0]:L[24][0] + L[24][1]]
    defs = b[L[25][0]:L[25][0] + L[25][1]]
    ents = [list(struct.unpack_from("<128s3f3ffii", defs, i * 164)) for i in range(len(defs) // 164)]
    new_defs, new_col = bytearray(), bytearray()
    def shade(c):
        return bytes(min(255, int(round(v * TREE_SHADE[k % 3]))) for k, v in enumerate(c))

    cdrop = set(load_tree("commontree")[1])
    ctrees = []
    n_swapped = 0
    for e in ents:
        name = e[0].split(b"\0")[0].decode()
        c = col[e[8]:e[8] + 3 * e[9]]
        if re.sub(r"/+", "/", name).lower() == "static/tree_commontree.tik":
            assert e[9] == load_tree("commontree")[2], (name, e[9])
            c = b"".join(c[3 * k:3 * k + 3] for k in range(e[9]) if k not in cdrop)
            name = "static/coop_t1l1/tree_commontree.tik"
            ctrees.append((e[1], e[2], c))
            c = shade(c)
            n_swapped += 1
        if re.sub(r"/+", "/", name).lower() == "static/groundportal_1_1.tik":
            e[3] -= PLANE_DROP     # the retail sky-room plane under the 3D ring, out of the ring's way (gen_t1l1_ring.py)
        nv = len(c) // 3
        new_defs += struct.pack("<128s3f3ffii", name.encode(), *e[1:7], e[7], len(new_col), nv)
        new_col += c
    added = {}
    for x, y, z0, h, w in spots:
        kind, sc, yaw = pick(x, y, h, w)
        near = min(ctrees, key=lambda t: (t[0] - x) ** 2 + (t[1] - y) ** 2)[2]
        nv = len(load_tree(kind)[0]) and sum(len(s[2]) for s in load_tree(kind)[0])
        if kind == "commontree":
            c = near
        else:
            m = [sum(near[k::3]) // (len(near) // 3) for k in range(3)]
            c = bytes(m) * nv
        c = shade(c)
        assert len(c) == 3 * nv
        new_defs += struct.pack("<128s3f3ffii", ("static/coop_t1l1/tree_%s.tik" % kind).encode(), x, y, z0 - 4.0,
                                0.0, yaw, 0.0, sc, len(new_col), nv)
        new_col += c
        added[kind] = added.get(kind, 0) + 1
    del _EXTRA[:]
    ap_spots = []
    n_ap0 = 1 << 30
    _TREE_XY[:] = [(t_[0], t_[1]) for t_ in ctrees] + [(sp[0], sp[1]) for sp in spots]
    if APRON and not for_ring:
        taken = [(e[1], e[2]) for e in ents] + [(sp[0], sp[1]) for sp in spots]
        med = sorted(e[7] for e in ents if b"tree_commontree" in e[0].lower())
        med = med[len(med) // 2]
        hc = tree_height("commontree") * med
        n_ap = {}
        ap_spots = apron_spots(b, taken)
        n_ap0 = len(new_defs) // 164
        for x, y, z0, kind, var, yaw in ap_spots:
            sc = med * var if kind == "commontree" else hc * var * (1.0 if kind == "juniper" else 0.85) / tree_height(kind)
            near = min(ctrees, key=lambda t: (t[0] - x) ** 2 + (t[1] - y) ** 2)[2]
            nv = sum(len(s[2]) for s in load_tree(kind)[0])
            if kind == "commontree":
                c = near
            else:
                m = [sum(near[k::3]) // (len(near) // 3) for k in range(3)]
                c = bytes(m) * nv
            c = shade(c)
            assert len(c) == 3 * nv
            new_defs += struct.pack("<128s3f3ffii", ("static/coop_t1l1/tree_%s.tik" % kind).encode(), x, y, z0 - 4.0,
                                    0.0, yaw, 0.0, sc, len(new_col), nv)
            new_col += c
            n_ap[kind] = n_ap.get(kind, 0) + 1
        print("apron trees %d %s (commontree scale %.2f)" % (sum(n_ap.values()), n_ap, med))
        sheets, sh = creek_fill(b)
        for mem, nv, org, name in sheets:
            new_defs += struct.pack("<128s3f3ffii", ("static/coop_t1l1/%s.tik" % name).encode(), org[0], org[1], CREEK_Z,
                                    0.0, 0.0, 0.0, 1.0, len(new_col), nv)
            new_col += bytes((255, 255, 255)) * nv
            _EXTRA.extend(mem)
        _EXTRA.append(("__shader__", sh))
    repl = {3: bytes(surf), 24: bytes(new_col), 25: bytes(new_defs)}
    if FALLTREES and not for_ring:
        repl[25], repl[14] = fall_trees(b, bytes(new_defs), n_ap0)
    if TERRAIN_LM_FILL:
        import gen_t1l1_ring as R
        repl[2] = fill_terrain_lightmaps(b, smooth=APRON and R.HMFIX)
        if APRON and R.HMFIX and LMSOFT:
            repl[2] = soften_apron_lightmap(b, repl[2])
        if APRON and not for_ring:
            repl[2] = apron_lightmap(b, repl[2])
            if R.EDGEWOOD or R.CURVE:
                repl[2] = apron_detail_lightmap(b, repl[2], [q for q in ap_spots if not (FALLTREES and _inside(q[0], q[1], HOUSE_VIEW))] if R.EDGEWOOD else [])
    if APRON and CREEK_CUT and not for_ring:
        repl[22] = creek_cut(b)
    if AIRVIS:
        repl[15] = open_air_vis(b)
    out = write_bsp(b, repl)
    print("card faces hidden %d (shaders %s), commontree statics swapped %d, card trees -> 3D %d %s" % (
        len(face_ix), card_ix, n_swapped, len(spots), added))
    return out, spots


# ---------------------------------------------------------------- trees that fall (.111, bug-13800 / bug-13809)
# The map's 45 pines that can be felled (script-less DamageModels, animate/1_1_omniTree1/2) stood inside a baked 3D copy
# since .106, so a felled one left its twin standing. FALLTREES: the baked copy goes, the entity itself is drawn with the
# leaves of the 3D trees (no distance sprite) at the copy's height. The trees that a set piece cuts through (offline:
# H:/hzm_work/t1l1seams/tools/contact.py) become such entities too, named for gags/coop_t1l1_treefall.scr, facing the way
# they fall, spawnflags 1 (FALLEN_NOT_SOLID: kills nobody, blocks nobody).
FALLTREES = os.environ.get("TREES_FALL", "1") == "1"
FALL_H = {1: 357.0, 2: 364.0}      # drawn height of 1_1_omniTree1 / 2 at scale 1, idle pose (280 drew them 1.28 x too tall, bug-13913)
FALL_TIK = "coop_t1l1/falltree%d.tik"
# the ones a set piece fells are the SECOND pine: it snaps 45 u up and its trunk ends flat on the ground, toward its own LEFT
# (+y). The first one snaps 111 u up and its crown stays hanging on the stump: seen from behind that read as a crown sliding
# down a trunk that still stands (bug-13910; poses read with tools of docs/proposals/use_pickup_2026-10-05/tools/skc14.py)
FALL_K, FALL_YAW = 2, -90
# (x, y, name, yaw): every baked tree within 45 u goes, the tallest gives the height
FALL_NEW = [
    (-3896.0, 2092.0, "coop_tf_horsa", 285), (-4278.0, 2318.0, "coop_tf_horsa", 262),
    (-3068.0, -792.0, "coop_tf_house", 192), (-3252.0, -768.0, "coop_tf_house", 176), (-3184.0, -460.0, "coop_tf_house", 165),
    (-3610.0, -822.0, "coop_tf_house", 196), (-3511.0, -539.0, "coop_tf_house", 170), (-3756.0, -551.0, "coop_tf_house", 178),
    (-3895.0, -755.0, "coop_tf_house", 190), (-6416.0, -1612.0, "coop_tf_house", 150),
    (-5390.0, -1627.0, "coop_tf_house", 172), (-5186.0, -1207.0, "coop_tf_house", 186), (-5607.0, -1311.0, "coop_tf_house", 160)]
# the map's own pines a glider meets: (x, y, name, yaw)
FALL_OMNI = [
    (-1344.2, 4707.8, "coop_tf_waco", 150), (-1681.0, 4545.0, "coop_tf_waco", 122), (-1997.0, 4860.0, "coop_tf_waco", 132),
    (-3500.0, 4102.0, "coop_tf_horsa", 276), (-3533.0, 3835.0, "coop_tf_horsa", 266), (-3485.0, 3627.0, "coop_tf_horsa", 281),
    (-3530.0, 3495.0, "coop_tf_horsa", 262), (-3541.0, 3329.0, "coop_tf_horsa", 274), (-3475.0, 3164.0, "coop_tf_horsa", 284)]
# the C-47's wing passes over these: their tops stay under it (x, y, height of the wing over their ground)
FALL_CLIP = [(-1658.0, -851.0, 611), (-2007.0, -822.0, 540), (-2255.0, -940.0, 480), (-2185.0, -735.0, 498), (-2485.0, -727.0, 419),
             (-2760.0, -872.0, 355), (-2538.0, -495.0, 443), (-2685.0, -625.0, 396), (-2937.0, -547.0, 380), (-5885.0, -1581.0, 0)]
# from the windmill's field to the farmhouse and the C-47's last stretch: none of the .110 rows' trees in between
HOUSE_VIEW = [(-1800, -2500), (-5000, -1300), (-6350, -1200), (-6350, -2950), (-4200, -3800), (-2200, -4000)]


def _inside(x, y, P):
    c = False
    for (ax, ay), (bx, by) in zip(P, P[1:] + P[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            c = not c
    return c


def fall_trees(b, defs, n_ap0):
    """defs = the new static model lump, entries from n_ap0 on = the .110 rows -> (defs, entity lump)"""
    L = lumps_of(b)
    ent = b[L[14][0]:L[14][0] + L[14][1]].split(b"\0")[0].decode("latin-1")
    D = [list(struct.unpack_from("<128s3f3ffii", defs, i * 164)) for i in range(len(defs) // 164)]
    kind = [e[0].split(b"\0")[0].decode().split("tree_")[-1][:-4] if b"tree_" in e[0] else None for e in D]
    gone = set()

    def take(x, y, r):
        ix = [i for i, e in enumerate(D) if kind[i] and i not in gone and math.hypot(e[1] - x, e[2] - y) < r]
        gone.update(ix)
        return max([D[i][7] * tree_height(kind[i]) for i in ix], default=0.0)
    n_om = 0

    def omni(m):
        nonlocal n_om
        t = m.group(0)
        q = re.search(r'"model"\s+"animate/1_1_omniTree([12])\.tik"', t, re.I)
        if not q:
            return t
        x, y, z = map(float, re.search(r'"origin"\s+"([^"]+)"', t).group(1).split())
        h = take(x, y, 25.0)
        n_om += 1
        sp = [f for f in FALL_OMNI if math.hypot(f[0] - x, f[1] - y) < 3.0]
        k = FALL_K if sp else int(q.group(1))
        t = t.replace(q.group(0), '"model" "%s"' % (FALL_TIK % k))
        if h:
            t = re.sub(r'"scale"\s+"[^"]*"', '"scale" "%.3f"' % (h / FALL_H[k]), t)
        if sp:
            t = re.sub(r'"angles?"\s+"[^"]*"\s*', "", t)
            t = t[:t.rindex("}")] + '"angle" "%d"\n"spawnflags" "1"\n"$targetname" "%s"\n}' % ((sp[0][3] + FALL_YAW) % 360, sp[0][2])
        return t
    ent = re.sub(r"\{[^{}]*\}", omni, ent)
    new = []
    for x, y, name, yaw in FALL_NEW:
        z = min(e[3] for i, e in enumerate(D) if kind[i] and math.hypot(e[1] - x, e[2] - y) < 45.0)
        gzs = max(e[3] for i, e in enumerate(D) if kind[i] and math.hypot(e[1] - x, e[2] - y) < 45.0)
        h = take(x, y, 45.0)
        g = _heights()[0](x, y)
        z = g if g is not None else gzs
        new.append('{\n"classname" "addon_animate_natural_fallingtrees_tree07_orientedfalling"\n"model" "%s"\n"origin" "%.0f %.0f %.0f"\n'
                   '"scale" "%.3f"\n"angle" "%d"\n"spawnflags" "1"\n"$targetname" "%s"\n}\n' % (FALL_TIK % FALL_K, x, y, z, h / FALL_H[FALL_K], (yaw + FALL_YAW) % 360, name))
    n_clip = n_view = 0
    for i, e in enumerate(D):
        if not kind[i] or i in gone:
            continue
        for x, y, up in FALL_CLIP:
            if math.hypot(e[1] - x, e[2] - y) < 40.0 and D[i][7] * tree_height(kind[i]) > up - 45.0 and up:
                D[i][7] = (up - 45.0) / tree_height(kind[i])
                n_clip += 1
        if i >= n_ap0 and _inside(e[1], e[2], HOUSE_VIEW):
            gone.add(i)
            n_view += 1
    print("trees that fall: %d pines drawn as themselves, %d new, %d baked trees gone (%d of them in the house's view), %d kept under the wing"
          % (n_om, len(new), len(gone), n_view, n_clip))
    ent = ent.rstrip() + "\n" + "".join(new)
    out = b"".join(struct.pack("<128s3f3ffii", *e) for i, e in enumerate(D) if i not in gone)
    return out, ent.encode("latin-1") + b"\0"


def fall_tiki_members():
    out = []
    for k, box, fall in ((1, '"-8 -8 -6" "8 8 216"', 'last  killtrace "0 0 50" "0 0 0" 16 166\n\t\t\tlast orientedbbox "-8 -8 0" "166 8 108" 0'),
                         (2, '"-8 -8 0" "8 8 200"', 'last  killtrace "0 0 25" "0 0 0" 16 200\n\t\t\tlast orientedbbox "-8 -8 0" "192 8 50" 90')):
        sf = "\n".join("\tsurface static_tree1_%d shader %s" % (i, static_shader_name("static_tree1_%d" % i)) for i in range(1, 6))
        t = ("TIKI\n// GENERATED by docs/tools/gen_t1l1_trees.py - do not hand-edit. The stock falling pine animate/1_1_omniTree%d.tik with the\n"
             "// leaves of the t1l1 3D trees (no distance fade, no sprite).\nsetup\n{\n\tscale 0.52\n\tpath models/animate/1_1_omniTree%d\n"
             "\tskelmodel 1_1_omniTree%d.skd\n%s\n\tsurface static_tree1sprite shader coop_t1l1_tree_nosprite\n}\n\ninit\n{\n\tserver\n\t{\n"
             "\t\tclassname DamageModel\n\t\tsetsize %s\n\t\thealth 180\n\t}\n}\n\nanimations\n{\n\tidle\t\t1_1_omnitree%d_idle.skc\n"
             "\tpain_small\t1_1_omnitree%d_idle.skc\n\tpain_medium\t1_1_omnitree%d_medium_shudder.skc\n\tpain_large\t1_1_omnitree%d_heavy_shudder.skc\n"
             "\tdeath\t\t1_1_omnitree%d_fall.skc\n\t{\n\t\tclient\n\t\t{\n\t\t\t0\tsound\ttree_fall_start\n\t\t\t29\tsound\ttree_fall_end\n\t\t}\n"
             "\t\tserver\n\t\t{\n\t\t\t%s\n\t\t}\n\t}\n}\n") % (k, k, k, sf, box, k, k, k, k, k, fall)
        out.append(("models/" + FALL_TIK % k, t.encode("ascii")))
    return out


FALL_SHADER = "\r\ncoop_t1l1_tree_nosprite\r\n{\r\n\tsurfaceparm nodraw\r\n\tsurfaceparm nolightmap\r\n}\r\n"


def main(out_pak):
    from collections import Counter
    b = pak_read("maps/%s.bsp" % MAP)
    nb, spots = patch_bsp(b)
    extra = [m for m in _EXTRA if m[0] != "__shader__"]
    sh_extra = "".join(m[1] for m in _EXTRA if m[0] == "__shader__")
    members = [("maps/%s.bsp" % MAP, nb), (SHADER, shader_text_static() + (FALL_SHADER if FALLTREES else "").encode("ascii") + sh_extra.encode("ascii"))] + tree_tiki_members() + (fall_tiki_members() if FALLTREES else []) + extra
    if os.environ.get("TREES_FURROW", "1") == "1":      # the ground's grass-to-plough blends on today's grass (bug-13796 / 13808)
        import gen_t1l1_furrow
        members += gen_t1l1_furrow.members(BASE)
    tmp = out_pak + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as zf:
        for name, data in sorted(members):
            zi = zipfile.ZipInfo(name, STAMP)
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, data)
    os.replace(tmp, out_pak)
    print("wrote", out_pak, "bsp", len(nb), "trees", {k: sum(len(s[2]) for s in load_tree(k)[0]) for k in TREES},
          "heights", {k: round(tree_height(k)) for k in TREES}, "card tree h med",
          sorted(s[3] for s in spots)[len(spots) // 2], Counter())


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "build":
        raise SystemExit(__doc__)
    main(sys.argv[2])
