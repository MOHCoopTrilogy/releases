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


def fill_terrain_lightmaps(b):
    """lump 2 (lightmaps): the terrain past the skyportal hull keeps lightmap texels from the nearest lit hull texel.
    WHY: the terrain runs on 0-512 u past the hull walls (103 patches straddle the walls, 16 lie wholly outside) and the
    light compiler left those texels black (82 % < 8/255, hull mean 36). From the ground the walls hide it; from the
    parachute (terrain is drawn through the whole fall) it drew as black bands / wedges along every map edge, in front
    of the 3D countryside that continues at the same heights (gen_t1l1_ring.py). Fill: every terrain texel that lies
    outside the hull or within 2 hull cells of a wall, AND is darker than 0.6 x the nearest lit hull texel, takes that
    texel's colour (32 u world raster, nearest by distance transform). Render-only: collision, heights and every texel
    deeper inside the hull are untouched."""
    import numpy as np
    from scipy.ndimage import distance_transform_edt, binary_erosion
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
    nfill = 0
    for p, gi, gj, src in tex:
        if src:
            continue
        ref = mean[ii[gi, gj], jj[gi, gj]]
        if sum(lm[p:p + 3]) < 0.6 * ref.sum():
            lm[p:p + 3] = bytes(int(round(v)) for v in ref)
            nfill += 1
    print("terrain lightmap: %d texels past / at the hull filled from the nearest lit hull texel (of %d)" % (nfill, len(tex)))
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
#   * the dry pit west of the creek's embankment (terrain below the creek's water level, no water brush) is filled by a
#     flat static water sheet up to the outline, where the ring's river starts. The embankment itself stays dry (a
#     causeway): a sheet draped over a +130 u bank reads as water lying on a slope. TREES_CREEK_DRAPE raises the limit.
APRON = os.environ.get("TREES_APRON", "1") == "1"
APRON_PLAY = 1100.0             # keep-out round every info_pathnode
APRON_STEP = 360.0              # jittered lattice of candidate spots
APRON_KEEP = float(os.environ.get("TREES_APRON_KEEP", "0.8"))
APRON_LM_W = 900.0
CREEK_Z = -7096.0               # the creek's water brush top
CREEK_DRAPE = float(os.environ.get("TREES_CREEK_DRAPE", "48"))     # the sheet climbs ground up to this far above the water
CREEK_LINE = ((-7336.0, 6520.0, 300.0), (-7500.0, 6528.0, 300.0), (-7680.0, 6522.0, 250.0), (-7724.0, 6520.0, 250.0))
CREEK_TINT = (0.036, 0.092, 0.076)      # the filmed creek at night (10 24 20 of 255, less the fog)
CREEK_ORG = (-7500.0, 6520.0, CREEK_Z)
_EXTRA = []                     # pak members made by patch_bsp (the creek sheet's model)


def _heights():
    """-> z(x, y) on the terrain (bilinear in the 64 u height grid) or None off it"""
    import gen_t1l1_ring as R
    pat = {(int(x), int(y)): h for x, y, h in R.terrain()}
    grid = {}
    for (px, py), h in pat.items():          # the patches' origins are not on one 512 u lattice: index the 64 u grid
        for j in range(9):
            for i in range(9):
                grid[(px + i * 64, py + j * 64)] = float(h[j, i])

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
    """128 u raster (gen_t1l1_ring's): cells of every terrain patch that reaches into the hull - what the map draws"""
    import numpy as np
    import gen_t1l1_ring as R
    hull = R.hull_mask()
    m = np.zeros_like(hull)
    for (px, py) in pat:
        r0, c0 = int((R.E - (py + 512)) // R.RES), int((px + R.E) // R.RES)
        if hull[r0:r0 + 4, c0:c0 + 4].any():
            m[r0:r0 + 4, c0:c0 + 4] = True
    return m, hull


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
            zz = z(px, py)
            if zz is None or zz < CREEK_Z + 24.0:
                continue
            zn = (z(px + 48, py), z(px, py + 48))
            if None in zn or max(abs(zn[0] - zz), abs(zn[1] - zz)) > 40.0:      # banks and cuts stay bare
                continue
            kind = "commontree" if u[1] < 0.5 else ("juniper" if u[1] < 0.8 else "oak")
            out.append((px, py, zz, kind, 0.8 + 0.4 * u[2], 360.0 * u[3]))
        y += APRON_STEP
    return out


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


def creek_fill():
    """the water sheet over the dry pit: -> (pak members, vertex count). Model space = world - CREEK_ORG."""
    import gen_coop_sea as SEA
    z, _pat = _heights()
    line = []
    for (a, bq) in zip(CREEK_LINE, CREEK_LINE[1:]):
        d = math.hypot(bq[0] - a[0], bq[1] - a[1])
        m = max(1, int(d // 32))
        for k in range(m):
            t = k / m
            line.append(tuple(a[q] + (bq[q] - a[q]) * t for q in range(3)))
    line.append(CREEK_LINE[-1])
    ACROSS = 9
    rows = []
    for k, (x, y, w) in enumerate(line):
        a, bq = line[max(0, k - 1)], line[min(len(line) - 1, k + 1)]
        d = math.hypot(bq[0] - a[0], bq[1] - a[1])
        nx, ny = -(bq[1] - a[1]) / d, (bq[0] - a[0]) / d
        row = []
        for q in range(ACROSS):
            f = (q / (ACROSS - 1) - 0.5) * w
            vx, vy = x + nx * f, y + ny * f
            g = z(vx, vy)
            ok = g is None or g - CREEK_Z <= CREEK_DRAPE
            vz = CREEK_Z + 2.0 if g is None else max(g + 6.0, CREEK_Z + 2.0)
            row.append((vx, vy, vz, ok))
        rows.append(row)
    verts, tris = [], []
    for k in range(len(rows) - 1):
        for q in range(ACROSS - 1):
            quad = [rows[k][q], rows[k + 1][q], rows[k + 1][q + 1], rows[k][q + 1]]
            if not all(v[3] for v in quad):
                continue
            base = len(verts)
            for v in quad:
                verts.append(((0.0, 0.0, 1.0), (v[0] / 512.0, v[1] / 512.0),
                              (v[0] - CREEK_ORG[0], v[1] - CREEK_ORG[1], v[2] - CREEK_ORG[2])))
            tris += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
    assert tris, "creek sheet empty"
    ref_skd = open(os.path.join(MAINMOD, "models", "coop_helmets", "us_helmetfit.skd"), "rb").read()
    ref_skc = open(os.path.join(MAINMOD, "models", "coop_helmets", "us_helmetfit.skc"), "rb").read()
    ft = SEA.selftest_skc_writer(ref_skc)
    tb = b"".join(struct.pack("<3i", *t) for t in tris)
    skd = SEA.build_skd("creekfill.skd", [("water", tb, verts)], ref_skd[148:264], tail_from_ref=True)
    pts = [v[2] for v in verts]
    bmin = tuple(min(q[i] for q in pts) - 1 for i in range(3))
    bmax = tuple(max(q[i] for q in pts) + 1 for i in range(3))
    rad = math.sqrt(sum(max(abs(a), abs(c)) ** 2 for a, c in zip(bmin, bmax)))
    skc = SEA.build_skc(ft, bmin, bmax, rad, SEA.CHANNELS, [(0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)])
    tik = ("TIKI\n// GENERATED by docs/tools/gen_t1l1_trees.py - do not hand-edit. t1l1: water sheet over the dry pit west\n"
           "// of the creek (render-only static model, seen from the fall).\nsetup\n{\n\tscale 1.0\n\tpath %s\n"
           "\tskelmodel creekfill.skd\n\tsurface water shader coop_t1l1_creekfill\n}\n\n"
           "animations\n{\n\tidle creekfill.skc\n}\n") % TREE_DIR
    sh = ("\n// the dry pit west of the creek, filled (gen_t1l1_trees.creek_fill)\ncoop_t1l1_creekfill\n{\n\tcull none\n"
          "\tpolygonOffset\n\t{\n\t\tmap $whiteimage\n\t\trgbGen constant %.3f %.3f %.3f\n\t}\n}\n" % CREEK_TINT)
    print("creek sheet: %d quads, %d verts" % (len(tris) // 2, len(verts)))
    return [("%s/creekfill.skd" % TREE_DIR, skd), ("%s/creekfill.skc" % TREE_DIR, skc),
            ("%s/creekfill.tik" % TREE_DIR, tik.encode("ascii"))], len(verts), sh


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
    if APRON and not for_ring:
        taken = [(e[1], e[2]) for e in ents] + [(sp[0], sp[1]) for sp in spots]
        med = sorted(e[7] for e in ents if b"tree_commontree" in e[0].lower())
        med = med[len(med) // 2]
        hc = tree_height("commontree") * med
        n_ap = {}
        for x, y, z0, kind, var, yaw in apron_spots(b, taken):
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
        mem, nv, sh = creek_fill()
        new_defs += struct.pack("<128s3f3ffii", b"static/coop_t1l1/creekfill.tik", *CREEK_ORG, 0.0, 0.0, 0.0, 1.0,
                                len(new_col), nv)
        new_col += bytes((255, 255, 255)) * nv
        _EXTRA.extend(mem + [("__shader__", sh)])
    repl = {3: bytes(surf), 24: bytes(new_col), 25: bytes(new_defs)}
    if TERRAIN_LM_FILL:
        repl[2] = fill_terrain_lightmaps(b)
        if APRON and not for_ring:
            repl[2] = apron_lightmap(b, repl[2])
    if AIRVIS:
        repl[15] = open_air_vis(b)
    out = write_bsp(b, repl)
    print("card faces hidden %d (shaders %s), commontree statics swapped %d, card trees -> 3D %d %s" % (
        len(face_ix), card_ix, n_swapped, len(spots), added))
    return out, spots


def main(out_pak):
    from collections import Counter
    b = pak_read("maps/%s.bsp" % MAP)
    nb, spots = patch_bsp(b)
    extra = [m for m in _EXTRA if m[0] != "__shader__"]
    sh_extra = "".join(m[1] for m in _EXTRA if m[0] == "__shader__")
    members = [("maps/%s.bsp" % MAP, nb), (SHADER, shader_text_static() + sh_extra.encode("ascii"))] + tree_tiki_members() + extra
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
