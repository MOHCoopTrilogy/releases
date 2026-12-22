#!/usr/bin/env python3
"""BYO converter: one Frontline (Xbox) level -> a MOHAA pk3 (BSP + textures +
shaders), generated on the player's own PC from their own disc. Our own code.

usage: flconvert.py <image.iso> <level e.g. 1_1> <out.pk3> [--scale 48]
                    [--mirror] [--flip-render] [--flip-collision] [--report r.json]

Nothing from the disc is ever written anywhere except <out.pk3>.
Determinism: sorted iteration everywhere, fixed zip timestamps, fixed TGA
encoding, so two runs on the same disc give the same sha256.
"""
import argparse
import glob
import hashlib
import io
import json
import math
import os
import struct
import sys
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flcore  # noqa: E402
import flbsp   # noqa: E402
import flpack  # noqa: E402
import flseam  # noqa: E402
import flgeom  # noqa: E402
import flclear
import flshaderchk  # noqa: E402
import flsheets  # noqa: E402
import flglass  # noqa: E402
import flroutes  # noqa: E402
import flscene  # noqa: E402
import flpit  # noqa: E402
import flfit  # noqa: E402
import flcliff  # noqa: E402

CONVERTER_VERSION = "0.6.0"
FL_STEP = 38                  # Frontline step height at 48 u/m: its characters walk the original routes over 35-37u lips (route audit 2026-11-10); 34 left 28 of them blocked

# Frontline .cdb collision flag word (flcore.collision, decoded 2026-11-10 against the level's own AI nav graph):
#   bits 0-10 surface material, bit 23 special surface, bit 22 VOLUME. Material 14 + bit 22 = 450u-tall boxes standing
#   on trigger spots (the crawl hole into the town, the interrogation room): the original's AI navpoint links run
#   straight through them, so they never blocked a character. Converted as solid they were the invisible walls of the
#   user's playtest ("a lot of invisible walls everywhere, blocking progression"). Material 15 + bit 22 is the
#   river's surface and stays.
COLL_VOLUME = 1 << 22
COLL_MAT_VOLUME = (14, 15)   # 14 trigger volumes; 15 the river's WATER volume (its surface was walkable)
COLL_SPECIAL = 1 << 23
TAG_CLIFF = 0x7FFFF001        # [flpolish] collision added by us: edge-of-world clip (flcliff) / lip ramps (flclear)
TAG_RAMP = 0x7FFFF002
# [flfix2] open water (canal, river) is drawn with the MOD'S water: a stock shader name the gl2 water pass allowlists
# (hzm_waterwet.h HARBOUR preset) and whose stock script is the gl1 look. Nothing disc-derived is used for it. The
# name is the one the user accepted on screen (2026-11-11); pond / water_nodraw read as small drifting tiles or a flat
# blue sheet. FL_WATER_SHADER= (empty) is a debug switch only (the old blended vertex-alpha surface), never a default.
WATER_SHADER = os.environ.get("FL_WATER_SHADER", "textures/choppywater/tehao_indoorwater")
# [flfix2] the stock shader's own stages are drawn with the surface's
# texcoords: Frontline's (made for its small water tile) turned them into small drifting tiles. World-space instead,
# one tile per FL_WATER_TILE units (a stock pond brush face at its usual scale).
WATER_TILE = float(os.environ.get("FL_WATER_TILE", "512"))
CONTENTS_WATER = 0x20
CONTENTS_TRANSLUCENT = 0x20000000   # engine surfaceflags.h
SURF_PUDDLE = 0x200000             # engine surfaceflags.h: puddle impact effects / sounds
TAG_RIVERBED = 0x7FFFF005    # [flpolish] the bed under the canal's water volume (a player who falls in lands and drowns)
TAG_DRAWN = 0x7FFFF004       # [flpolish] collision on drawn geometry that a dropped player-clip sheet stood in front of
TAG_DRAWN_NOSHOT = 0x7FFFF007  # [shotdrawn] TAG_DRAWN collision where the disc has no bullet-solid triangle (shot_rule)
TAG_DRAWN_SOFT = 0x7FFFF006  # [flfix2] the same on a see-through card (fl_levels "seethru_nocoll"): removed after the edge pass


def coll_is_volume(f):
    return bool(f & COLL_VOLUME) and (f & 0x7FF) in COLL_MAT_VOLUME
MERGE_CELL = 1536.0
# reskinned hedge blocks: a face counts as standing up to this normal z. 0.5 dropped the three leaning skirt
# faces of 1_1 (normal z 0.51 to 0.59; draws 153, 491, 1231), which left the foot of the start lane's west
# hedge open to the fogged far ground: a bright wedge. The disc has no flat hedge tops. [flfix2 bug-11059]
RESKIN_NZ = 0.7
ZIP_TIME = (2002, 5, 28, 0, 0, 0)   # fixed timestamp for deterministic zips


def sky_faces(src_dir, prefix, flip_y):
    """[flfix2 bug-11058] The original's sky is a 6-face box centred on the eye (emulator trace TRACE_sky_fog.md):
    <prefix>_px/nx/py/ny/pz/nz.png, uv 0,0 = top-left texel, face corners as traced. Re-cut texel for texel into the
    engine's six sky images (rt bk lf ft up dn). flip_y: a mirrored build (map y = -original y).
    -> {suffix: (w, h, rgba bytes)} or None when the folder or a face is missing (the level then keeps its stock sky)."""
    try:
        from PIL import Image
    except ImportError:
        return None
    F = {"py": ((-1, 1, 1), (1, 1, 1), (-1, 1, -1)), "px": ((1, 1, 1), (1, -1, 1), (1, 1, -1)),
         "ny": ((1, -1, 1), (-1, -1, 1), (1, -1, -1)), "nx": ((-1, -1, 1), (-1, 1, 1), (-1, -1, -1)),
         "pz": ((-1, -1, 1), (1, -1, 1), (-1, 1, 1)), "nz": ((-1, 1, -1), (1, 1, -1), (-1, -1, -1))}   # uv 00, 10, 01
    img = {}
    for k in F:
        fp = os.path.join(src_dir, f"{prefix}_{k}.png")
        if not os.path.isfile(fp):
            return None
        img[k] = Image.open(fp).convert("RGB")
    # engine sky faces (tr_sky.c MakeSkyVec): direction for image coordinate (s, t), s right, t up, both -1..1
    E = {"rt": lambda a, b: (1.0, -a, b), "lf": lambda a, b: (-1.0, a, b), "bk": lambda a, b: (a, 1.0, b),
         "ft": lambda a, b: (-a, -1.0, b), "up": lambda a, b: (-b, -a, 1.0), "dn": lambda a, b: (b, -a, -1.0)}
    # [look 2026-11-13, user: the disc skies look low quality] 512 px faces sampled bilinearly from the captured faces
    # (they were re-cut texel for texel at 128 px, so the engine magnified 128 px blocks). Nothing is invented: the
    # captures are only interpolated, as the original's own filtering did. Each texel's direction picks the source face
    # exactly as before; at a face border the neighbour face continues the sky, so the twelve edges stay continuous.
    import numpy as np
    N = int(os.environ.get("FL_SKY_SIZE", "512"))
    arr = {k: np.asarray(im, np.float32) for k, im in img.items()}
    out = {}
    c = (np.arange(N, dtype=np.float64) + 0.5) / N
    A = (c * 2 - 1)[None, :].repeat(N, 0)
    Bv = (1 - c * 2)[:, None].repeat(N, 1)
    for suf, vec in E.items():
        d = np.stack(np.broadcast_arrays(*vec(A, Bv)), -1).astype(np.float64)
        if flip_y:
            d[..., 1] = -d[..., 1]
        ax = np.abs(d).argmax(-1)
        col = np.zeros((N, N, 3), np.float32)
        for k in F:
            axis = "xyz".index(k[1])
            sel = (ax == axis) & ((d[..., axis] > 0) if k[0] == "p" else (d[..., axis] <= 0))
            if not sel.any():
                continue
            q = d[sel] / np.abs(d[sel][:, axis:axis + 1])
            v0, v1, v3 = (np.array(t, np.float64) for t in F[k])
            u = ((q - v0) * (v1 - v0)).sum(-1) / 4.0
            v = ((q - v0) * (v3 - v0)).sum(-1) / 4.0
            a = arr[k]
            h, w = a.shape[:2]
            x = np.clip(u * w - 0.5, 0, w - 1)
            y = np.clip(v * h - 0.5, 0, h - 1)
            x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
            x1 = np.minimum(x0 + 1, w - 1); y1 = np.minimum(y0 + 1, h - 1)
            fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
            col[sel] = (a[y0, x0] * (1 - fx) + a[y0, x1] * fx) * (1 - fy) + (a[y1, x0] * (1 - fx) + a[y1, x1] * fx) * fy
        rgba = np.empty((N, N, 4), np.uint8)
        rgba[..., :3] = np.clip(col + 0.5, 0, 255).astype(np.uint8)
        rgba[..., 3] = 255
        out[suf] = (N, N, rgba.tobytes())
    return out


def _cross3(a, b, c):
    u = [b[k] - a[k] for k in range(3)]
    v = [c[k] - a[k] for k in range(3)]
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


def tga_bytes(w, h, rgba):
    """Uncompressed 32-bit TGA, bottom-up rows (origin lower-left)."""
    hdr = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 8)
    rows = []
    for y in range(h - 1, -1, -1):
        row = rgba[y * w * 4:(y + 1) * w * 4]
        b = bytearray(row)
        b[0::4], b[2::4] = row[2::4], row[0::4]   # RGBA -> BGRA
        rows.append(bytes(b))
    return hdr + b"".join(rows)


class Xform:
    def __init__(self, scale, mirror, offset):
        self.s, self.m, self.o = scale, (-1.0 if mirror else 1.0), offset

    def __call__(self, p):
        return ((p[0] - self.o[0]) * self.s, (p[1] - self.o[1]) * self.s * self.m, (p[2] - self.o[2]) * self.s)


def face_normal(a, b, c):
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    l = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
    return (n[0] / l, n[1] / l, n[2] / l) if l > 1e-12 else None


def floor_vote(tris_xyz):
    """+1 if near-horizontal faces mostly point up with this winding."""
    up = down = 0
    for a, b, c in tris_xyz:
        n = face_normal(a, b, c)
        if n is None or abs(n[2]) < 0.9:
            continue
        if n[2] > 0:
            up += 1
        else:
            down += 1
    return up, down


# [crate wall 2026-11-30 bug-11930] coop_crates overlap check: a crate is an oriented box (its local box lo / hi, map
# origin, yaw about z); a world triangle or another box intersects it if no separating axis exists. tol shrinks the
# crate box, so faces that only touch (a crate on the floor, a crate on a crate, neighbours flush) count as clean.
def _crate_local(p, org, yaw):
    c_, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    dx, dy = p[0] - org[0], p[1] - org[1]
    return (dx * c_ + dy * s_, -dx * s_ + dy * c_, p[2] - org[2])


def crate_hits_tri(lo, hi, org, yaw, tri, tol=0.25):
    """True if triangle tri (3 map points) cuts into the crate box (local lo / hi at org, yaw) deeper than tol."""
    ctr = [(lo[q] + hi[q]) / 2.0 for q in range(3)]
    ext = [(hi[q] - lo[q]) / 2.0 - tol for q in range(3)]
    v = [[a - b for a, b in zip(_crate_local(p, org, yaw), ctr)] for p in tri]
    for q in range(3):
        if min(p[q] for p in v) > ext[q] or max(p[q] for p in v) < -ext[q]:
            return False
    e = [[v[(i + 1) % 3][q] - v[i][q] for q in range(3)] for i in range(3)]
    axes = [_cross3((0, 0, 0), e[0], [-x for x in e[1]])]
    for k in range(3):
        u = [0.0, 0.0, 0.0]
        u[k] = 1.0
        for ei in e:
            axes.append((u[1] * ei[2] - u[2] * ei[1], u[2] * ei[0] - u[0] * ei[2], u[0] * ei[1] - u[1] * ei[0]))
    for a in axes:
        if abs(a[0]) + abs(a[1]) + abs(a[2]) < 1e-9:
            continue
        pr = [p[0] * a[0] + p[1] * a[1] + p[2] * a[2] for p in v]
        r = ext[0] * abs(a[0]) + ext[1] * abs(a[1]) + ext[2] * abs(a[2])
        if min(pr) > r or max(pr) < -r:
            return False
    return True


def crate_hits_box(lo, hi, org, yaw, lo2, hi2, org2, yaw2, tol=0.25):
    """True if two yaw-only boxes interpenetrate deeper than tol (z interval, then the 2-D separating axes)."""
    if org[2] + lo[2] + tol >= org2[2] + hi2[2] or org2[2] + lo2[2] + tol >= org[2] + hi[2]:
        return False

    def corners(l_, h_, o_, y_):
        c_, s_ = math.cos(math.radians(y_)), math.sin(math.radians(y_))
        return [(o_[0] + x * c_ - y * s_, o_[1] + x * s_ + y * c_) for x in (l_[0], h_[0]) for y in (l_[1], h_[1])]
    A, Bc = corners(lo, hi, org, yaw), corners(lo2, hi2, org2, yaw2)
    for y_ in (yaw, yaw2):
        for ax in ((math.cos(math.radians(y_)), math.sin(math.radians(y_))), (-math.sin(math.radians(y_)), math.cos(math.radians(y_)))):
            pa = [p[0] * ax[0] + p[1] * ax[1] for p in A]
            pb = [p[0] * ax[0] + p[1] * ax[1] for p in Bc]
            if min(pa) + tol >= max(pb) or min(pb) + tol >= max(pa):
                return False
    return True


def _rig_ambient(sp, B):
    """[nij31 9k NB49] fl_levels "model_light" "ambient_from_rig": the worldspawn ambientlight that makes a character's
    base light equal the disc's folded rig (flglass.fold) where no lighting volume applies. The engine's sphere ambient
    is (ambientlight + 0.18 x grid) x overbrightMult x r_entlight_scale (gl2 tr_sphere_shade.cpp
    RB_Sphere_ResetPointColors), clamped at 255 = texture x1; overbrightMult = 2^(r_mapOverBrightBits 2) x
    r_mapOverBrightScale 0.71 = 2.84 and r_entlight_scale 1.3 (both shipped defaults). With the old 40 40 40 that sum
    was ~270-317 -> clamped white: every disc character read as texture x1, neutral. The disc's own sniper A reads
    tex x the folded rig (xemu seeA: 47 52 58 vs bt04 69 61 53 x 0.72 0.88 1.0)."""
    ml = sp.get("model_light") or {}
    if not ml.get("ambient_from_rig") or not getattr(B, "light_grid", None):
        return None
    k = 2.84 * 1.3
    g = B.light_grid["default"]
    return " ".join("%.1f" % max(0.0, g[j] / k - 0.18 * g[j]) for j in range(3))


def _split_rig(sp, B, X):
    """[nij31 9w NB57] fl_levels "model_light" "split_rig": the disc lights a character per vertex with its rig's ambient plus
    max(N.L, 0) x each directional (gpu_s31 vertex program 3: oD0 = c[88] + max(N.c[82], 0) x c[83]); folding the directional
    into one flat colour (dir_fold) loses the shading and clamps the blue. Split it: the sphere ambient
    (ambientlight + 0.18 x grid) x 2.84 x r_entlight_scale 1.3 (gl2 RB_Sphere_ResetPointColors) is solved to the rig's
    AMBIENT lights in the default region and to each volume's fold inside its box (one ambientlight per channel, grid values
    per cell), and the directional goes to the engine's character-only sun (fl-linear-eng hzm_charsun_*: colour x 2.84 x 1.3
    on use, direction = angles whose forward points toward the light, applied only where the grid shows the default colour).
    Sets B.light_grid in place; returns (ambientlight string, extra worldspawn pairs, report) or None."""
    ml = sp.get("model_light") or {}
    if not ml.get("split_rig") or not getattr(B, "light_grid", None):
        return None
    k = 2.84 * 1.3
    rig = ml.get("default_rig", [])
    amb = [sum(li["rgb"][j] * li["scale"] for li in rig if int(li["type"]) == 1) * 255.0 for j in range(3)]
    dl = [li for li in rig if int(li["type"]) == 2 and li.get("dir")]
    if len(dl) != 1:
        return None                      # one directional is what the engine's character sun carries
    d = dl[0]
    v = (d["dir"][0], d["dir"][1] * X.m, d["dir"][2])
    n = math.sqrt(sum(c * c for c in v))
    v = tuple(c / n for c in v)
    pitch = -math.degrees(math.asin(max(-1.0, min(1.0, v[2]))))
    yaw = math.degrees(math.atan2(v[1], v[0])) % 360.0
    col = [d["rgb"][j] * d["scale"] * 255.0 / k for j in range(3)]
    G = B.light_grid
    targets = [amb] + [list(b[2]) for b in G["boxes"]]
    a = []
    for j in range(3):
        lo = max(t[j] / k for t in targets) - 255.0 * 0.18
        hi = min(t[j] / k for t in targets) - 1.0 * 0.18
        a.append(max(0.0, lo) if max(0.0, lo) <= hi else max(0.0, hi))
    g = lambda t: tuple(max(1.0, min(255.0, (t[j] / k - a[j]) / 0.18)) for j in range(3))
    G["default"] = g(amb)
    G["boxes"] = [(lo_, hi_, g(c)) for lo_, hi_, c in G["boxes"]]
    gi = tuple(int(max(1, min(255, round(c)))) for c in G["default"])
    err = max(abs((a[j] + 0.18 * gi[j]) * k - min(255.0, amb[j])) for j in range(3))
    pairs = [("hzm_charsun_color", "%.3f %.3f %.3f" % tuple(col)), ("hzm_charsun_dir", "%.3f %.3f 0" % (pitch, yaw)),
             ("hzm_charsun_grid", "%d %d %d" % gi)]
    rep = {"ambient_level": [round(c, 1) for c in amb], "ambientlight": [round(c, 2) for c in a], "grid_default": list(gi),
           "sun_color": [round(c, 2) for c in col], "sun_angles": [round(pitch, 2), round(yaw, 2)], "default_level_err": round(err, 2)}
    return " ".join("%.2f" % c for c in a), pairs, rep


class _AnyKey:
    """FL_UNLIT_WHITE=all: a set that holds every key (the general pure-white rule)."""
    def __contains__(self, _k):
        return True


def convert(img, level, out_pk3, scale=48.0, mirror=False, flip_render=None, flip_coll=None, report=None,
            sky_shader=None, vgm=None, mohaa_base=None):
    t0 = time.time()
    L = flcore.Level(flcore.Disc(img), level)
    # coop_fl_*: the engine loads scripted anims per map by NAME PREFIX (new_generic_human.tik "includes ...
    # coop" block); real coop maps use the same prefix, and isCoopEnabledMap accepts it
    mapname = "coop_fl_" + level
    tdir = f"textures/fl/{level}/"

    coll = list(L.collision())
    allc = [v for _, vs, _ in coll for v in vs]
    lo = [min(v[k] for v in allc) for k in range(3)]
    hi = [max(v[k] for v in allc) for k in range(3)]
    offset = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0.0)
    X = Xform(scale, mirror, offset)
    half = max(hi[0] - lo[0], hi[1] - lo[1]) * scale / 2
    if half > 16000:
        raise SystemExit(f"level too big for MAX_WORLD_COORD at scale {scale}: half-extent {half:.0f}")

    # mirroring reverses every winding
    def wind(a, b, c, flip):
        return (a, c, b) if flip != mirror else (a, b, c)

    # ---- winding votes (decided from the data, recorded in the report) ----
    up, down = floor_vote([(vs[a], vs[b], vs[c]) for _, vs, ts in coll for a, b, c, _ in ts])
    if flip_coll is None:
        flip_coll = down > up
    meshes = list(L.meshes())
    rup, rdown = floor_vote([(m["verts"][a], m["verts"][b], m["verts"][c]) for m in meshes for a, b, c in m["tris"]])
    if flip_render is None:
        # the vote makes floors counter-clockwise seen from above; id Tech 3 front faces are clockwise
        # (verified in-engine 2026-11-08: unflipped, the streets were back-face culled)
        flip_render = not (rdown > rup)

    B = flbsp.BSP()
    # [flfix2 bug-11057] the disc's vertex colour is a plain 1x modulate of the texture. The gl2 renderer multiplies
    # BSP vertex colours at load by 2^(r_mapOverBrightBits - r_overBrightBits) * r_mapOverBrightScale. The mod ships
    # r_mapOverBrightBits 2, r_overBrightBits 0 (coop_defaults.cfg) and r_mapOverBrightScale 0.71 = 2.84, which
    # saturated the disc's colours (about 200 of 255) to white: flat bright daylight. Cancelled here, in the
    # converted map only (no engine cvar is touched). Engine-derived constant, not a look choice.
    B.light_gain = float(os.environ.get("FL_LIGHT_GAIN") or flpack.spec(level).get("light_gain", 1.0 / (4.0 * 0.71)))
    B.vis_cell = 1024.0
    B.vis_radius = float(flpack.spec(level).get("vis_radius", 0))
    files = {}
    shader_lines = []
    tex_names = {}
    stats = {"tris": 0, "tris_textured": 0, "textures": 0, "alpha_textures": 0}
    # [r100 glass_r100] model light grid (flglass.light_grid): the disc's 17 lighting volumes (<level>_P.bpd section 6) and
    # its default rig (fl_levels.json "model_light", read from RAM) -> BSP light grid; absent = no grid (flat 150, as before)
    B.light_grid = flglass.light_grid(L, X, flpack.spec(level).get("model_light"))
    if B.light_grid:
        _sr = _split_rig(flpack.spec(level), B, X)
        B.hzm_charsun = _sr
        if _sr:
            stats["char_sun"] = _sr[2]
        stats["model_light"] = {"default": [round(c) for c in B.light_grid["default"]], "volumes": B.light_grid["volumes"],
                                "boxes": sorted({tuple(round(c) for c in b[2]) for b in B.light_grid["boxes"]})}

    texmap = {}
    tmp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fl_texmap.json")
    if os.path.exists(tmp) and not os.environ.get("FL_NO_TEXMAP"):
        with open(tmp) as f:
            texmap = json.load(f).get(level, {})

    _HD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hd")

    _eng_img = {}

    def _engine_image(path):
        """bytes of the image the renderer loads for <path> on the player's install: <stem>.dds from the last pak that
        has one (r_ext_compressed_textures, on by default), else the path itself from the last pak; None if neither"""
        if path in _eng_img:
            return _eng_img[path]
        stem = os.path.splitext(path)[0].lower()
        best = {}
        for game in ("main", "mainta", "maintt"):        # load order: the last one found wins
            for pk in sorted(glob.glob(os.path.join(mohaa_base or "", game, "*.pk3")), key=str.lower):
                try:
                    z = zipfile.ZipFile(pk)
                except Exception:
                    continue
                for n in z.namelist():
                    nl_ = n.lower()
                    if nl_ == stem + ".dds":
                        best["dds"] = (pk, n)
                    elif nl_ == path.lower():
                        best["own"] = (pk, n)
        data = None
        for kind in ("dds", "own"):
            if kind in best:
                try:
                    data = zipfile.ZipFile(best[kind][0]).read(best[kind][1])
                    from PIL import Image as _I
                    import io as _io2
                    _I.open(_io2.BytesIO(data)).load()        # a DDS PIL cannot decode falls through to the tga
                    break
                except Exception:
                    data = None
        _eng_img[path] = data
        return data

    def recolour_card(key, up):
        """[flfix2 round 19d] TGA bytes of the card image the engine draws for up["path"], luminance kept and recoloured to the disc card hue so its
        solid texels' mean equals the disc card's (gain 0.25..6), at most 512 px; None when either image is missing"""
        try:
            import io as _io
            import numpy as _np
            from PIL import Image
            t = L.texture(key)
            data = _engine_image(up["path"])
            if not (t and t["rgba"]) or data is None:
                return None
            d = _np.frombuffer(t["rgba"], _np.uint8).reshape(t["h"], t["w"], 4).astype(_np.float32)
            fl = d[d[..., 3] >= 128][:, :3].mean(0)
            im = Image.open(_io.BytesIO(data)).convert("RGBA")
            if max(im.size) > 512:
                im = im.resize((min(512, im.size[0]), min(512, im.size[1])), Image.LANCZOS)
            a = _np.asarray(im).astype(_np.float32)
            sol = a[..., 3] >= 128
            if not sol.any():
                return None
            # luminance from the drawn image, hue from the disc card: a per-channel gain (blue x9 on tree1_5) blew the
            # bark's blue noise into bright blue streaks (round 19d QA)
            lw = _np.array([0.299, 0.587, 0.114], _np.float32)
            lum = (a[..., :3] * lw).sum(-1)
            fl_l = float((fl * lw).sum())
            k = fl_l / max(1.0, float(lum[sol].mean()))
            a[..., :3] = _np.clip((lum * k)[..., None] * (fl / max(1.0, fl_l))[None, None, :], 0, 255)
            a[..., 3] = _np.where(a[..., 3] >= 128, 255, 0)
            o = a.astype(_np.uint8)
            return tga_bytes(o.shape[1], o.shape[0], o.tobytes())
        except Exception:
            return None

    def _local(up):
        """[look 2026-11-13] a texture shipped next to the converter (hd/<file>, CC0, credited in hd/CREDITS.txt): its
        bytes, or None. It is written into the converted pak under textures/hd/<file>."""
        if not up.get("local"):
            return None
        fp = os.path.join(_HD_DIR, up["local"])
        if not os.path.isfile(fp):
            return None
        up.setdefault("path", "textures/hd/" + up["local"])
        return open(fp, "rb").read()

    def upgrade_ok(up):
        """only when the player's own install carries the pak that holds the texture (or the converter ships it)"""
        if up.get("local"):
            data = _local(up)
            if data is None:
                return False
            files.setdefault(up["path"], data)
            return True
        if not mohaa_base:
            return False
        for game in ("maintt", "mainta", "main"):
            pk = os.path.join(mohaa_base, game, up["pak"])
            if os.path.exists(pk):
                try:
                    if up["path"] in zipfile.ZipFile(pk).namelist():
                        return True
                except Exception:
                    pass
        return False

    # share of each texture's triangles that are NOT vertical (foliage cards vs wall decals)
    _tf = {}
    for m in meshes:
        if not m["tex"]:
            continue
        for a, b, c in m["tris"]:
            n = face_normal(m["verts"][a], m["verts"][b], m["verts"][c])
            if n is None:
                continue
            t_ = _tf.setdefault(m["tex"], [0, 0])
            t_[0] += 1
            t_[1] += abs(n[2]) >= 0.3
    tex_flat = {k: v[1] / v[0] for k, v in _tf.items() if v[0]}
    # textures whose meshes carry real vertex alpha (Frontline's water: 203)
    vtx_alpha = {m["tex"] for m in meshes if m["tex"] and m["tris"] and min(c[3] for c in m["cols"]) < 250}
    _lv = sorted(c[0] + c[1] + c[2] for m in meshes for c in m["cols"] if not (c[0] == c[1] == c[2] == 255))
    _mv = _lv[len(_lv) // 2] // 3 if _lv else 128
    med_light = (_mv, _mv, _mv)
    grade = {}     # upgraded texture key -> per-channel gain toward Frontline's own texture colour

    def grade_for(key, up):
        """deterministic grade: scale the vertex colours so the HD texture's mean colour lands on Frontline's"""
        import io as _io
        from statistics import fmean
        t = L.texture(key)
        if not (t and t["rgba"]):
            return None
        # [look 2026-11-13] a cut-out card is graded on its solid texels only (the clear ones hold no colour)
        cut = bool(up.get("alpha"))
        if cut:
            sol = [i for i in range(0, len(t["rgba"]), 4) if t["rgba"][i + 3] >= 128]
            if not sol:
                return None
            fl = [fmean(t["rgba"][i + c] for i in sol) for c in range(3)]
        else:
            fl = [fmean(t["rgba"][c::4]) for c in range(3)]
        data = _local(up)
        if data is None:
            # [flfix2 round 19d] grade against the image the ENGINE draws: R_LoadImage tries <name>.dds first (the HD
            # DDS override paks), then the last pak in load order. The stock tree card 1dd980 was graded on Pak2's
            # 256 px tga (mean blue 25) while the dds drawn has mean blue 3: the lane's branch cards came out yellow.
            data = _engine_image(up["path"]) if up.get("path") else None
        if data is None:
            for game in ("maintt", "mainta", "main"):
                pk = os.path.join(mohaa_base, game, up["pak"]) if up.get("pak") else None
                if pk and os.path.exists(pk):
                    try:
                        data = zipfile.ZipFile(pk).read(up["path"])
                        break
                    except Exception:
                        continue
        if data is None:
            return None
        try:
            from PIL import Image
            im = Image.open(_io.BytesIO(data)).convert("RGBA").resize((64, 64))
            px = im.tobytes()
            idx = [i for i in range(0, len(px), 4) if px[i + 3] >= 128] if cut else list(range(0, len(px), 4))
            if not idx:
                return None
            hd = [fmean(px[i + c] for i in idx) for c in range(3)]
        except Exception:
            return None
        return tuple(max(0.3, min(1.2, round(f / max(1.0, h), 3))) for f, h in zip(fl, hd))

    debug_ids = {}

    # [flwire 2026-12-16] fl_levels "water_shader": a per-level water shader (it must be on the gl2 water allow list,
    # hzm_waterwet.h). 1_3: textures/water/subpen_opaque - user 2026-12-16 "dark opaque" for the U-Boat Base canal (the
    # canal bed showed through; an approved user request, not a disc fact). FL_WATER_SHADER in the environment still wins
    water_sh = WATER_SHADER if "FL_WATER_SHADER" in os.environ else (flpack.spec(level).get("water_shader") or WATER_SHADER)
    water_keys = set()
    # [nij31 2026-12-05] fl_levels "water_tex": texture keys that ARE open water but are drawn opaque (no vertex alpha),
    # so the test below misses them - 3_1's river is a flat 8x8 dark sheet under the bridge (811 tris, all facing up)
    WATER_TEX_ = set(flpack.spec(level).get("water_tex") or [])
    WATER_TEX_ZMAX_ = flpack.spec(level).get("water_tex_zmax")
    water_flat = []     # [flplay98] the flat drawn water triangles (world), for fl_levels "water_drawn_volume"

    def tex_shader(key):
        if key in tex_names:
            return tex_names[key]
        if WATER_SHADER and not os.environ.get("FL_DEBUGCOLOR") and (key in WATER_TEX_ or (
                key in vtx_alpha and tex_flat.get(key, 0) >= 0.9
                and (L.texture(key) or {}).get("rgba") and min(L.texture(key)["rgba"][3::4]) >= 250)):
            # [flfix2] Frontline's water (flat meshes with real vertex alpha and an OPAQUE texture; the soft shadow and
            # scorch decals also carry vertex alpha, but their texture has an alpha channel) -> the mod's water shader
            stats["water_shader"] = water_sh
            water_keys.add(key)
            stats["water_textures"] = stats.get("water_textures", 0) + 1
            tex_names[key] = B.shader(water_sh, 0, 0)
            return tex_names[key]
        if key is None:
            name = tdir + "untextured"
            if name not in files:
                # [flpolish] white: Frontline draws these untextured (1974 tris on 1_1) in their vertex colour alone;
                # the old blue-grey (40,70,90) stand-in tinted every one of them
                # [anvil] fl_levels "untextured_grey" (default 255 = white, 1_1 unchanged): 1_3 at night - white x vertex
                # colour reads ~3x brighter than the textured surfaces beside it (pale crane beams, U-boat wires, QA
                # 2026-11-16); a mid grey keeps them in the world's range [PROV until the trace shows the original]
                _ug = int(flpack.spec(level).get("untextured_grey", 255))
                files[name + ".tga"] = tga_bytes(4, 4, bytes((_ug, _ug, _ug, 255)) * 16)
                shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tcull none\n\t{{\n\t\tmap {name}.tga\n\t\trgbGen vertex\n\t}}\n}}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        t = L.texture(key)
        short = key.replace(f"{level}_ART", "").replace(".cpt", "").replace("@", "_").strip("_")
        # [flfix2 bug-11034] no dot in a shader name: the engine strips a shader name at its last dot
        # (COM_StripExtension), so every texture of one object mesh ("Vehicle_Jeep_Body.msh_11a00", "..msh_13b00")
        # resolved to the same shader and the whole jeep wore its grille texture
        name = tdir + short.replace(".", "_")
        up = texmap.get(short)
        if up and upgrade_ok(up):
            # upgrade to a texture the mod already ships (fl_texmap.json); Frontline's vertex light stays on top
            sc = up.get("tc_scale", 1.0)
            tcm = ("\t\ttcMod scale %g %g\n" % (sc, sc)) if sc != 1.0 else ""
            # [look 2026-11-13] "alpha": a cut-out card (tree, bush) keeps its hard alpha edge and writes depth
            acut = "\t\talphaFunc GE128\n\t\tdepthWrite\n" if up.get("alpha") else ""
            # stock card recipe (scripts/trees.shader, TAnatural.shader): nomipmaps, or thin twigs dissolve into dashes
            # under GE128 at distance
            nomip = "\tnomipmaps\n" if up.get("alpha") else ""
            mpath = up["path"]
            rec_ = recolour_card(key, up) if up.get("alpha") and up.get("recolour", True) else None
            if rec_:
                # [flfix2 round 19d] the stock card the engine draws (the HD DDS override) has another hue than the disc
                # card (tree1_5: mean blue 2 against the disc's 18 - the lane's branch cards read yellow) and a vertex
                # grade cannot move hue past its clamp: the drawn image is written into this pak per-channel matched to
                # the disc card's solid texels, and mapped instead (player's own install data, private pak)
                mpath = name + "_hd.tga"
                files[mpath] = rec_
                stats.setdefault("recoloured_cards", []).append(short)
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n" + nomip + "\tcull none\n\t{\n\t\tmap " + mpath + "\n"
                                + tcm + acut + "\t\trgbGen vertex\n\t}\n}\n")
            stats["upgraded"] = stats.get("upgraded", 0) + 1
            if up.get("grade", True) and not rec_:
                g = grade_for(key, up)
                if g:
                    grade[key] = g
                    stats.setdefault("grades", {})[short] = g
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        rgba = t["rgba"] if t and t["rgba"] else bytes((255, 0, 255, 255)) * 16
        w, h = (t["w"], t["h"]) if t and t["rgba"] else (4, 4)
        if os.environ.get("FL_DEBUGLIGHT"):
            # [nij31 9v] QA aid: white texture on the normal shader path -> a screenshot shows the vertex light alone
            # FL_DEBUGLIGHT=<2..255> = a flat grey of that byte instead of white, so a light over 1 is not clipped
            _g = int(os.environ["FL_DEBUGLIGHT"]) if os.environ["FL_DEBUGLIGHT"].isdigit() and int(os.environ["FL_DEBUGLIGHT"]) > 1 else 255
            rgba, w, h = bytes((_g, _g, _g, 255)) * 16, 4, 4
        files[name + ".tga"] = tga_bytes(w, h, rgba)
        stats["textures"] += 1
        if os.environ.get("FL_DEBUGCOLOR"):
            # QA aid: every texture becomes one flat, fullbright ID colour -> a screenshot pixel names the shader
            i = len(tex_names) + 1
            col = ((i * 37) % 251, (i * 91) % 241, (i * 173) % 239)
            debug_ids[col] = short
            files[name + ".tga"] = tga_bytes(4, 4, bytes(col + (255,)) * 16)
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n\tcull none\n\t{\n\t\tmap " + name
                                + ".tga\n\t\trgbGen identity\n\t}\n}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        has_alpha = any(a < 250 for a in rgba[3::4])
        n_px = max(1, len(rgba) // 4)
        part = sum(1 for a in rgba[3::4] if 0 < a < 250) / n_px
        soft = part > 0.10
        # [flpolish] FOLIAGE is cut out, not blended: the tree canopies near the drop (1e1a80 flat cards, 1e5c00 tilted
        # cards) have antialiased leaf edges (10-17% partial alpha) and were drawn as blended surfaces - no depth write,
        # unsorted, so the leaves behind showed through the leaves in front: the user's "tree billboards near the
        # beginning are broken: open or see-through". A mostly-clear texture (>= 40% fully transparent) with few soft
        # pixels (< 25%) used mainly on non-vertical cards is foliage -> alpha test with depth write.
        if soft and part < 0.25 and sum(1 for a in rgba[3::4] if a == 0) / n_px >= 0.40 and tex_flat.get(key, 0) >= 0.5:
            soft = False
            stats["foliage_cutout"] = stats.get("foliage_cutout", 0) + 1
        # [fl-pass 2026-12-14] the disc's own blend bit decides (flcore.tex_blend; FIDELITY AN218). Not set = never blended:
        # every texel above alpha 0 is drawn solid. Set on a card / railing / rope (no vertex alpha, drawn as a cut-out so
        # far) = its edge is blended: the solid texels keep the cut-out pass with depth, a second pass lays the soft edge
        dblend = getattr(L, "tex_blend", {}).get(key)
        if dblend is False and soft and key not in vtx_alpha:
            stats["disc_solid"] = stats.get("disc_solid", 0) + 1
            shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tcull none\n\t{{\n\t\tmap {name}.tga\n"
                                f"\t\talphaFunc GT0\n\t\trgbGen vertex\n\t\tdepthWrite\n\t}}\n}}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        if dblend and has_alpha and not soft and key not in vtx_alpha:
            stats["soft_edge_cards"] = stats.get("soft_edge_cards", 0) + 1
            shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tcull none\n\t{{\n\t\tmap {name}.tga\n"
                                f"\t\talphaFunc GE128\n\t\trgbGen vertex\n\t\tdepthWrite\n\t}}\n"
                                f"\t{{\n\t\tmap {name}.tga\n\t\tblendFunc blend\n\t\trgbGen vertex\n\t}}\n}}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        if key in vtx_alpha or soft:
            # translucent: Frontline's water carries its opacity in the vertex alpha (203); soft-edged decals
            # (grass fringes along hedges) carry it in the texture - alpha-TEST turned their pale fringe opaque
            ag = "\t\talphaGen vertex\n" if key in vtx_alpha else ""
            stats["blended"] = stats.get("blended", 0) + 1
            # [flfix2] soft ground decals (blob shadows under the MG nests and crates, scorch and stain patches) lie
            # 0.5-3u over the cobbles: without a depth offset they z-fight into hard black patches at range
            po = "\tpolygonOffset\n" if soft and tex_flat.get(key, 0) >= 0.9 else ""
            if po:
                stats["ground_decals"] = stats.get("ground_decals", 0) + 1
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n" + po + "\tcull none\n\t{\n\t\tmap "
                                + name + ".tga\n\t\tblendFunc blend\n\t\trgbGen vertex\n" + ag + "\t}\n}\n")
        elif has_alpha:
            stats["alpha_textures"] += 1
            shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tcull none\n\t{{\n\t\tmap {name}.tga\n"
                                f"\t\talphaFunc GE128\n\t\trgbGen vertex\n\t\tdepthWrite\n\t}}\n}}\n")
        else:
            # two-sided: Frontline mixes windings inside one mesh (terrain skirts, facades)
            shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tcull none\n\t{{\n\t\tmap {name}.tga\n"
                                f"\t\trgbGen vertex\n\t}}\n}}\n")
        tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
        return tex_names[key]

    # render-only reskins from fl_modelmap.json (MOHAA art from the player's install, nothing shipped)
    _mm = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fl_modelmap.json")
    reskin = json.load(open(_mm)).get(level, {}).get("reskin", {}) if os.path.exists(_mm) else {}
    hidden = {(h["cell"], int(h["draw"])) for h in (json.load(open(_mm)).get(level, {}).get("hide", []) if os.path.exists(_mm) else [])}
    # [flfix2 round 19c] "foot": the disc's own texture is kept, but each standing face of it gets a skirt of that many
    # units below its lowest edge (same texture, its bottom row stretched), so where the ground falls away from a hedge
    # the player does not look under the box into the void (user 2026-11-13: the disc's own hedge boxes, see-through fixed)
    footmap = json.load(open(_mm)).get(level, {}).get("foot", {}) if os.path.exists(_mm) else {}

    def short_key(key):
        return str(key).replace(f"{level}_ART", "").replace(".cpt", "").replace("@", "_").strip("_")

    def reskin_shader(rk, core=False):
        # [flfix2 round 19, bug-11162] the card wears polygonOffset so it wins over its own opaque core (below), which
        # lies in the same plane; the core is the same image's leaf body (no alpha there) and has no offset
        name = tdir + rk["shader"] + ("_core" if core else "")
        if name not in tex_names:
            po = "" if core or not rk.get("core") else "\tpolygonOffset\n"
            shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tcull none\n{po}\tnopicmip\n\t{{\n\t\tmap {rk['image']}\n"
                                f"\t\talphaFunc GE128\n\t\trgbGen vertex\n\t\tdepthWrite\n\t}}\n}}\n")
            tex_names[name] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
        return tex_names[name]

    _rkgrade = {}

    def reskin_grade(key, rk):
        """per-channel vertex-colour gain so the MOHAA image's OPAQUE mean lands on Frontline's own texture mean
        (grade_for's rule; the hedgerow's transparent sky band must not pull the mean)"""
        if key in _rkgrade:
            return _rkgrade[key]
        g = (1.0, 1.0, 1.0)
        try:
            import io as _io
            from PIL import Image
            from statistics import fmean
            t = L.texture(key)
            fl = [fmean(t["rgba"][c::4]) for c in range(3)] if t and t["rgba"] else None
            data = None
            for game in ("main", "mainta", "maintt"):        # last in load order wins
                for pk in sorted(glob.glob(os.path.join(mohaa_base, game, "*.pk3")), key=str.lower):
                    try:
                        z = zipfile.ZipFile(pk)
                        nm = {n.lower(): n for n in z.namelist()}.get(rk["image"].lower())
                        if nm:
                            data = z.read(nm)
                    except Exception:
                        pass
            if fl and data:
                im = Image.open(_io.BytesIO(data)).convert("RGBA").resize((128, 128))
                px = [q for q in im.getdata() if q[3] >= 128]
                hd = [fmean(q[c] for q in px) for c in range(3)]
                g = tuple(max(0.3, min(1.2, round(f / max(1.0, h), 3))) for f, h in zip(fl, hd))
        except Exception:
            pass
        _rkgrade[key] = g
        stats.setdefault("reskin_grade", {})[short_key(key)] = list(g)
        return g

    _cols = {}

    def reskin_columns(k):
        """(x, y) -> (bottom, top) of the reskinned texture's geometry within 40u: one hedge wall = one column"""
        if k not in _cols:
            g = {}
            for mm in meshes:
                if mm["tris"] and mm["tex"] and short_key(mm["tex"]) == k:
                    for v in mm["verts"]:
                        q = X(v)
                        g.setdefault((int(q[0] // 40), int(q[1] // 40)), []).append(q[2])
            _cols[k] = g

        def f(x, y):
            zs = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    zs += _cols[k].get((int(x // 40) + dx, int(y // 40) + dy), [])
            return (min(zs), max(zs)) if zs else (0.0, 0.0)
        return f

    # [flfix2 bug-11064] A texture axis the level never tiles (every UV of that texture within 0..1) is sampled right
    # on its edge rows; the mod's renderer wraps and filters, so the opposite edge row bleeds in as a thin line (the
    # pale line down the middle of the start lane, where the road texture is mirrored at v = 0, and the white streaks
    # at the edges of branch cards against the sky). Those axes are pulled in by half a texel: 0 and 1 land on the
    # centres of the edge rows. Axes that tile are left alone.
    uv_rng = {}
    for m in meshes:
        if m["tris"] and m["uvs"]:
            r_ = uv_rng.setdefault(m["tex"], [9.0, -9.0, 9.0, -9.0])
            us_ = [q[0] for q in m["uvs"]]
            vs_ = [q[1] for q in m["uvs"]]
            r_[0] = min(r_[0], min(us_)); r_[1] = max(r_[1], max(us_))
            r_[2] = min(r_[2], min(vs_)); r_[3] = max(r_[3], max(vs_))
    uv_inset = {}
    for k_, r_ in uv_rng.items():
        t_ = L.texture(k_) if k_ is not None else None
        if not t_ or not t_.get("w") or not t_.get("h"):
            continue
        iu_ = t_["w"] if (r_[0] >= -0.002 and r_[1] <= 1.002) else 0
        iv_ = t_["h"] if (r_[2] >= -0.002 and r_[3] <= 1.002) else 0
        if iu_ or iv_:
            uv_inset[k_] = (iu_, iv_)
    stats["uv_inset_textures"] = len(uv_inset)
    # [flfix2 round 19, bug-11163] some of the disc's big out-of-bounds ground triangles carry UVs shared by pairs of
    # vertices (c6 draws 358 / 535 / 741 / 1242 on 1_1: zero UV area), so the texture is smeared along one line - the
    # dark streaked ground the user saw from a window by the wall objective. Such a ground triangle (|n.z| >= 0.4,
    # >= 10000 u^2) of a TILING texture gets planar world UVs at that texture's own median floor density (the units
    # per repeat of its well-mapped floor triangles). Nothing else is touched.
    floor_rep = {}
    for m in meshes:
        if not m["tris"] or not m["tex"] or m["tex"] in uv_inset:
            continue
        P_ = [X(v) for v in m["verts"]]
        U_ = m["uvs"]
        for a, b, c in m["tris"]:
            e1 = [P_[b][i] - P_[a][i] for i in range(3)]
            e2 = [P_[c][i] - P_[a][i] for i in range(3)]
            nn = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
            ar2 = math.sqrt(sum(x * x for x in nn))
            uva2 = abs((U_[b][0] - U_[a][0]) * (U_[c][1] - U_[a][1]) - (U_[c][0] - U_[a][0]) * (U_[b][1] - U_[a][1]))
            if ar2 > 1.0 and abs(nn[2]) >= 0.9 * ar2 and uva2 > 1e-9:
                floor_rep.setdefault(m["tex"], []).append(math.sqrt(ar2 / uva2))   # world units per UV unit
    floor_rep = {k_: sorted(v_)[len(v_) // 2] for k_, v_ in floor_rep.items() if len(v_) >= 8}
    _uw = os.environ.get("FL_UNLIT_WHITE", "")
    if os.environ.get("FL_UNLIT_MEDIAN") == "1":
        white_keep, white_lv = set(), set()
    elif _uw == "all":
        white_keep, white_lv = _AnyKey(), _AnyKey()
    else:
        white_keep, white_lv = {"120600", "1a5c00"}, {"1_3"}
    batches = {}
    for m in meshes:
        if not m["tris"]:
            continue
        sh = tex_shader(m["tex"])
    for m in meshes:
        if not m["tris"]:
            continue
        if (m["cell"], m["draw"]) in hidden:          # fl_modelmap.json "hide": render-only removal (reason per entry)
            stats["hidden_draws"] = stats.get("hidden_draws", 0) + 1
            continue
        sh = tex_shader(m["tex"])
        P = [X(v) for v in m["verts"]]
        tris = [wind(a, b, c, flip_render) for a, b, c in m["tris"]]
        if m["tex"] in WATER_TEX_ and WATER_TEX_ZMAX_ is not None and m["tex"] in water_keys:
            # [nij31 2026-12-05] fl_levels "water_tex_zmax" (disc units): a water_tex triangle reaching above it is part of a
            # second sheet stacked over the river (3_1: 11 tris 62u above it round the piers, every one over the main
            # sheet); drawn as the mod's translucent water it shows as a pale slab with hard edges, so it is dropped
            n0_ = len(tris)
            tris = [t_ for t_ in tris if max(m["verts"][i_][2] for i_ in t_) <= WATER_TEX_ZMAX_]
            stats["water_tex_dropped"] = stats.get("water_tex_dropped", 0) + n0_ - len(tris)
            if not tris:
                continue
        if m["tex"] in water_keys:
            for a, b, c in tris:
                n_ = face_normal(P[a], P[b], P[c])
                if n_ and abs(n_[2]) >= 0.9:          # not the vertical sheets on the pen walls (bug-12035)
                    water_flat.append((P[a], P[b], P[c]))
        # vertex normals
        acc = [[0.0, 0.0, 0.0] for _ in P]
        for a, b, c in tris:
            n = face_normal(P[a], P[b], P[c])
            if n:
                for i in (a, b, c):
                    acc[i][0] += n[0]; acc[i][1] += n[1]; acc[i][2] += n[2]
        verts = []
        for i, p in enumerate(P):
            l = math.sqrt(sum(x * x for x in acc[i])) or 1.0
            r, g, b, va = m["cols"][i]
            if r == g == b == 255 and not (str(m["tex"]).rsplit("@", 1)[-1] in white_keep and level in white_lv):
                # [flwire 2026-12-18, flwire-47] .107: pure white stays white ONLY on the 1_3 lamp bulbs (120600) and
                # their flare cards (1a5c00), coordinator ruling; every other draw keeps the median rule until disc frames
                # of w3657 (1_1 rubble) / w4347 (1_3 pillar) settle the general rule (.108). FL_UNLIT_WHITE=all = the
                # general .107.4 rule (every pure-white draw stays white); FL_UNLIT_MEDIAN=1 = median everywhere.
                # [flwire 2026-12-18, flwire-39] OFF by default: under the disc-linear path (efc6d4fc) white x texture
                # = texture x1, the disc's own combiner (xlamp13: tex0 x diffuse, no output scale; GPU vertex colour =
                # file colour on 16,726 matched verts). The median drew the 1_3 lamp bulbs (120600) and their flare
                # cards (1a5c00, alpha 45) at 23/255 - the missing gantry lamps. FL_UNLIT_MEDIAN=1: the old rule
                # Frontline marks some draws "unlit" with pure-white vertex colour; under id Tech 3's vertex
                # overbright that blows out (the white strip along the hedge alley) -> the level's median light
                r, g, b = med_light
            gr = grade.get(m["tex"])
            if gr:
                r, g, b = (min(255, int(round(c * k))) for c, k in zip((r, g, b), gr))
            u, v = m["uvs"][i]
            ins_ = uv_inset.get(m["tex"])
            if ins_:
                if ins_[0]:
                    u = (0.5 + min(1.0, max(0.0, u)) * (ins_[0] - 1)) / ins_[0]
                if ins_[1]:
                    v = (0.5 + min(1.0, max(0.0, v)) * (ins_[1] - 1)) / ins_[1]
            if m["tex"] in water_keys:
                u, v = p[0] / WATER_TILE, p[1] / WATER_TILE
            # [eawire 2026-12-17, bug-NNN] the disc's own normal stream where the draw has one (m["nrms"], filled by the
            # Frontline reader), else the face average REVERSED: the face average of the render-wound triangles is the
            # opposite of the disc's normals (3_1: 153,849 matched verts below -0.9; walkable floor tris faced DOWN).
            # HZM_NORMALS_OLD=fl = the old face average (ea/flconvert.py normals_fixed: the same rule, the same switch).
            if "fl" in os.environ.get("HZM_NORMALS_OLD", "").split(","):
                nrm = tuple(x / l for x in acc[i])
            elif m.get("nrms") and len(m["nrms"]) == len(P) and m["nrms"][i]:
                _d = m["nrms"][i]; _q = (_d[0], _d[1] * X.m, _d[2]); _ql = math.sqrt(sum(x * x for x in _q)) or 1.0
                nrm = tuple(x / _ql for x in _q)
                stats["normals_disc"] = stats.get("normals_disc", 0) + 1
            else:
                nrm = tuple(-x / l for x in acc[i])
                stats["normals_face_reversed"] = stats.get("normals_face_reversed", 0) + 1
            if m["tex"] in water_keys:
                # the water pass draws only where the vertex normal points up (hzmwater_fp.glsl: var_NormalZ >= 0.7, a stock
                # brush face's own normal); Frontline winds its water sheet the other way, so the summed face normals
                # point DOWN and the pass discarded every pixel: the canal showed the stock stages alone
                nrm = (0.0, 0.0, 1.0)
            verts.append((p, (u, v), nrm, (r, g, b, va if m["tex"] in vtx_alpha else 255)))
        rep_ = floor_rep.get(m["tex"]) if m["tex"] not in water_keys else None
        if rep_:
            # [flfix2 round 19, bug-11163] zero-UV-area floor triangles -> planar world UVs (see floor_rep above)
            nt_ = []
            for a, b, c in tris:
                A_, B_, C_ = verts[a], verts[b], verts[c]
                uva2 = abs((B_[1][0] - A_[1][0]) * (C_[1][1] - A_[1][1]) - (C_[1][0] - A_[1][0]) * (B_[1][1] - A_[1][1]))
                n_ = face_normal(A_[0], B_[0], C_[0])
                if uva2 > 1e-9 or n_ is None or abs(n_[2]) < 0.4:      # embankment slopes too (c6 240: n.z 0.67)
                    nt_.append((a, b, c))
                    continue
                e1 = [B_[0][i] - A_[0][i] for i in range(3)]
                e2 = [C_[0][i] - A_[0][i] for i in range(3)]
                if math.sqrt(sum(x * x for x in (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2],
                                                 e1[0] * e2[1] - e1[1] * e2[0]))) / 2 < 10000.0:
                    nt_.append((a, b, c))
                    continue
                k0 = len(verts)
                for q in (A_, B_, C_):
                    verts.append((q[0], (q[0][0] / rep_, -q[0][1] / rep_), q[2], q[3]))
                nt_.append((k0, k0 + 1, k0 + 2))
                stats["uv_planar_tris"] = stats.get("uv_planar_tris", 0) + 1
            tris = nt_
        ft_ = footmap.get(short_key(m["tex"])) if m["tex"] else None
        if ft_:
            # [flfix2 round 19c] foot skirt (see footmap): per plane of standing faces, every edge on the plane's lowest
            # height gets a quad down to that height - skirt, with the edge's own UVs and colours
            sk_ = float(ft_.get("skirt", 96))
            pl_ = {}
            for a, b, c in tris:
                n = face_normal(verts[a][0], verts[b][0], verts[c][0])
                if not n or abs(n[2]) > RESKIN_NZ:
                    continue
                hl = math.hypot(n[0], n[1]) or 1.0
                hx, hy = n[0] / hl, n[1] / hl
                if hx < -1e-6 or (abs(hx) < 1e-6 and hy < 0):
                    hx, hy = -hx, -hy
                k_ = (round(math.degrees(math.atan2(hy, hx)) / 3), round((hx * verts[a][0][0] + hy * verts[a][0][1]) / 6))
                pl_.setdefault(k_, []).append((a, b, c))
            add_ = []
            for k_, ts_ in pl_.items():
                # [round 19d] the hedge's foot is bumpy: skirt every BOUNDARY edge of the plane's faces that has its own
                # triangle above it (was: only edges at the plane's lowest height - the pale void sliver in hedgeFar)
                pk3_ = lambda v: (round(v[0][0], 1), round(v[0][1], 1), round(v[0][2], 1))     # noqa: E731
                ecount_ = {}
                for t_ in ts_:
                    for i, j in ((t_[0], t_[1]), (t_[1], t_[2]), (t_[2], t_[0])):
                        ek_ = tuple(sorted((pk3_(verts[i]), pk3_(verts[j]))))
                        ecount_[ek_] = ecount_.get(ek_, 0) + 1
                for t_ in ts_:
                    for i, j, k in ((t_[0], t_[1], t_[2]), (t_[1], t_[2], t_[0]), (t_[2], t_[0], t_[1])):
                        if ecount_[tuple(sorted((pk3_(verts[i]), pk3_(verts[j]))))] != 1:
                            continue
                        if verts[k][0][2] - max(verts[i][0][2], verts[j][0][2]) < 8.0:
                            continue          # a side or top edge, not a foot
                        # the texture CONTINUES down the skirt (its UV gradient along -z on this triangle), not one
                        # stretched row (that read as a striped band under the hedges)
                        P0, P1, P2 = verts[i][0], verts[j][0], verts[k][0]
                        e1 = [P1[q] - P0[q] for q in range(3)]
                        e2 = [P2[q] - P0[q] for q in range(3)]
                        g11 = sum(x * x for x in e1); g22 = sum(x * x for x in e2); g12 = sum(x * y for x, y in zip(e1, e2))
                        det_ = g11 * g22 - g12 * g12
                        duv_ = (0.0, 0.0)
                        if abs(det_) > 1e-6:
                            r1, r2 = -sk_ * e1[2], -sk_ * e2[2]               # d . e1, d . e2 with d = (0, 0, -skirt)
                            ca, cb = (r1 * g22 - r2 * g12) / det_, (r2 * g11 - r1 * g12) / det_
                            U0, U1, U2 = verts[i][1], verts[j][1], verts[k][1]
                            duv_ = (ca * (U1[0] - U0[0]) + cb * (U2[0] - U0[0]), ca * (U1[1] - U0[1]) + cb * (U2[1] - U0[1]))
                        b_ = len(verts)
                        for q in (verts[i], verts[j]):
                            verts.append(q)
                        for q in (verts[j], verts[i]):
                            verts.append(((q[0][0], q[0][1], q[0][2] - sk_), (q[1][0] + duv_[0], q[1][1] + duv_[1]), q[2], q[3]))
                        add_ += [(b_, b_ + 1, b_ + 2), (b_, b_ + 2, b_ + 3)]
            tris = list(tris) + add_
            stats["foot_tris"] = stats.get("foot_tris", 0) + len(add_)
        rk = reskin.get(short_key(m["tex"])) if m["tex"] else None
        if rk:
            # fl_modelmap.json "reskin": render-only swap to MOHAA art from the player's own install (e.g. Frontline's
            # opaque hedge boxes -> the MOHAA bocage hedgerow card). Each vertical face is re-mapped as a facade:
            # u along the face (rk.tile units per repeat), v bottom -> top over the whole image, and the top raised by
            # rk.overshoot of the face height so the image's alpha crown rises above the old flat top. Collision is
            # built from Frontline's .cdb separately and is not touched.
            sh = reskin_shader(rk)
            gk = reskin_grade(m["tex"], rk)
            # one wall = the triangles of this draw that share a plane (stacked quads map as one face, and a
            # neighbouring taller hedge can no longer stretch it - that put the image's transparent band mid-wall)
            planes_ = {}
            for a, b, c in tris:
                n = face_normal(verts[a][0], verts[b][0], verts[c][0])
                if not n or abs(n[2]) > RESKIN_NZ:
                    continue
                hl = math.hypot(n[0], n[1]) or 1.0
                hx, hy = n[0] / hl, n[1] / hl
                if hx < -1e-6 or (abs(hx) < 1e-6 and hy < 0):
                    hx, hy = -hx, -hy
                pk_ = (round(math.degrees(math.atan2(hy, hx)) / 3), round((hx * verts[a][0][0] + hy * verts[a][0][1]) / 6))
                zz = planes_.setdefault(pk_, [1e9, -1e9])
                for i in (a, b, c):
                    zz[0] = min(zz[0], verts[i][0][2])
                    zz[1] = max(zz[1], verts[i][0][2])
                planes_.setdefault(("t", a, b, c), pk_)
            nv, nt = [], []
            cv_, ct_ = [], []
            for a, b, c in tris:
                T = [verts[a], verts[b], verts[c]]
                n = face_normal(T[0][0], T[1][0], T[2][0])
                if not n or abs(n[2]) > RESKIN_NZ:
                    continue                          # only the standing faces of the block
                z0, z1 = planes_[planes_[("t", a, b, c)]]
                if z1 - z0 < 4:
                    continue
                hl = math.hypot(n[0], n[1]) or 1.0
                tx, ty = -n[1] / hl, n[0] / hl
                # [flfix2 round 19b] uneven crown: the overshoot varies per hedge face (a fixed hash of its plane) by
                # +-overshoot_jitter, so neighbouring segments do not share one straight top line
                pk2_ = planes_[("t", a, b, c)]
                jit_ = ((pk2_[0] * 7919 + pk2_[1] * 104729) % 1000) / 999.0 * 2.0 - 1.0     # deterministic, -1..1
                ztop = z0 + (z1 - z0) * (1.0 + float(rk.get("overshoot", 0.25)) + float(rk.get("overshoot_jitter", 0.0)) * jit_)
                base = len(nv)
                for q in T:
                    p = q[0]
                    # the wall's top-quarter vertices rise by the crown FROM THEIR OWN HEIGHT: Frontline's bumpy hedge
                    # profile is kept and the image's alpha crown sits on it (v1/v2 flattened the tops)
                    pz = p[2] + (ztop - z1) if p[2] >= z0 + (z1 - z0) * 0.75 else p[2]
                    uu = (p[0] * tx + p[1] * ty) / float(rk.get("tile", 128))
                    # [flfix2 round 19b] v_range: the image rows the card uses, top -> bottom (skips the empty top band
                    # so the leaf body reaches higher, and the bottom rows next to the wrap seam: the orange line)
                    vr0_, vr1_ = rk.get("v_range", (0.0, 1.0))
                    vv = vr0_ + (vr1_ - vr0_) * (ztop - pz) / max(1.0, ztop - z0)
                    cr, cg, cb = (min(255, int(round(q[3][k] * gk[k]))) for k in range(3))
                    nv.append(((p[0], p[1], pz), (uu, vv), q[2], (cr, cg, cb, 255)))
                nt.append((base, base + 1, base + 2))
                if rk.get("core"):
                    # [flfix2 round 19, bug-11162] the opaque CORE: the original's own hedge face, unraised, in the image's
                    # leaf body (v core[0]..core[1] top -> bottom, no alpha there), darker (the inside of the hedge). The
                    # card's gappy crown band covers the top third of the original's opaque box; through its gaps the
                    # player saw through the hedge, at the level's edge into the void ("into nothingness"). The core
                    # fills them with leaves where the original was solid; above the old top the crown stays open.
                    v0_, v1_ = rk["core"]
                    kd_ = float(rk.get("core_shade", 0.75))
                    cb_ = len(cv_)
                    sk_ = float(rk.get("core_skirt", 0))
                    for q in T:
                        p = q[0]
                        uu = (p[0] * tx + p[1] * ty) / float(rk.get("tile", 128))
                        vv = v1_ - (v1_ - v0_) * (p[2] - z0) / max(1.0, z1 - z0)
                        if sk_ and p[2] <= z0 + 0.25 * (z1 - z0):
                            # the foot goes core_skirt further down: where the ground falls away from a hedge the
                            # original showed the void under the box (the light band under the hedgerows)
                            p = (p[0], p[1], p[2] - sk_)
                        cr, cg, cb = (min(255, int(round(q[3][k] * gk[k] * kd_))) for k in range(3))
                        cv_.append(((p[0], p[1], p[2]), (uu, vv), q[2], (cr, cg, cb, 255)))
                    ct_.append((cb_, cb_ + 1, cb_ + 2))
            if ct_:
                ccx = sum(v[0][0] for v in cv_) / len(cv_)
                ccy = sum(v[0][1] for v in cv_) / len(cv_)
                batches.setdefault((reskin_shader(rk, core=True), int(ccx // MERGE_CELL), int(ccy // MERGE_CELL)),
                                   []).append((cv_, ct_))
                stats["reskin_core_tris"] = stats.get("reskin_core_tris", 0) + len(ct_)
            stats["reskinned_tris"] = stats.get("reskinned_tris", 0) + len(nt)
            if not nt:
                continue
            verts, tris = nv, nt
        cx = sum(v[0][0] for v in verts) / len(verts)
        cy = sum(v[0][1] for v in verts) / len(verts)
        batches.setdefault((sh, int(cx // MERGE_CELL), int(cy // MERGE_CELL)), []).append((verts, tris))
        stats["tris"] += len(tris)
        if m["tex"]:
            stats["tris_textured"] += len(tris)

    # seam bridges: close Frontline's hairline floor gaps that would show the sky (flseam.py has the rules)
    # collision grid: seam bridges only close gaps in WALKABLE floors; flpack places actors with it
    grid = flgeom.TriGrid([(X(vs[a]), X(vs[b]), X(vs[c])) for _, vs, ts in coll for a, b, c, _f in ts
                          if not coll_is_volume(_f)])
    if not os.environ.get("FL_NO_SEAMS"):
        draws = [(key[0], verts, tris) for key in sorted(batches) for verts, tris in batches[key]]
        def on_floor(x, y, z):
            # beside a walkable floor: Frontline's collision often has the same seam as its render mesh
            return any(grid.ground(x + dx, y + dy, z + 24, z - 24) is not None
                       for dx, dy in ((0, 0), (24, 0), (-24, 0), (0, 24), (0, -24)))
        br = flseam.bridges(draws, on_floor)
        br += flseam.bridges(draws + br, on_floor)     # pass 2: the corner gaps between neighbouring bridges
        for sh_, verts, tris in br:
            cx = sum(v[0][0] for v in verts) / len(verts)
            cy = sum(v[0][1] for v in verts) / len(verts)
            batches.setdefault((sh_, int(cx // MERGE_CELL), int(cy // MERGE_CELL)), []).append((verts, tris))
        stats["seam_bridges"] = len(br)
        # hand-located corner holes no edge pair spans (fl_levels.json "patches": polygon + texture + reason)
        pq = flseam.patches(draws + br, flpack.spec_xy(level, X, "patches"), lambda i: B.shaders[i][0])
        for sh_, verts, tris in pq:
            cx = sum(v[0][0] for v in verts) / len(verts)
            cy = sum(v[0][1] for v in verts) / len(verts)
            batches.setdefault((sh_, int(cx // MERGE_CELL), int(cy // MERGE_CELL)), []).append((verts, tris))
        stats["seam_patches"] = len(pq)

    # Merge the ~8.5k tiny Frontline draws into few big surfaces (same shader, same 1536u cell, <= the engine's
    # SHADER_MAX_VERTEXES 2048 per surface): the draw-call count, not the triangle count, sank GL2 to ~36 fps.
    nmerged = 0
    for key in sorted(batches):
        cv, ci = [], []
        for verts, tris in batches[key]:
            if len(cv) + len(verts) > 2000 or len(ci) + 3 * len(tris) > 12000:
                B.add_soup(key[0], cv, ci)
                nmerged += 1
                cv, ci = [], []
            base = len(cv)
            cv.extend(verts)
            ci.extend(base + i for t in tris for i in t)
        if cv:
            B.add_soup(key[0], cv, ci)
            nmerged += 1
    stats["surfaces"] = nmerged

    # sky box (quads around the world, both windings) so the void renders as a MOHAA sky
    # [flfix2 bug-11058] the original's own sky box when its six faces are at hand (FL_SKY_DIR + the level's
    # "sky_faces" prefix; private captures, never shipped); otherwise the stock sky named in the level table
    _sf = None
    if not sky_shader and os.environ.get("FL_SKY_DIR") and flpack.spec(level).get("sky_faces"):
        _sf = sky_faces(os.environ["FL_SKY_DIR"], flpack.spec(level)["sky_faces"], mirror)
    # [anvil] fl_levels "sky_xsh": the level's own six sky textures in its level.viv (<prefix>_RT/LF/BK/FR/UP/DN.xsh),
    # decoded from the player's disc. Face mapping calibrated on 1_1, whose level1test_*.xsh are texel-identical to the
    # emulator-captured faces (RT=+x, LF=-x, BK=+y, FR=-y, UP=+z, DN=-z, no rotation). 1_1 has no key: unchanged
    if not sky_shader and not _sf and flpack.spec(level).get("sky_xsh"):
        import shpx
        import tempfile
        from PIL import Image
        _px_ = flpack.spec(level)["sky_xsh"]
        _td = tempfile.mkdtemp(prefix="flsky_")
        _ok = True
        for _f, _k in (("RT", "px"), ("LF", "nx"), ("BK", "py"), ("FR", "ny"), ("UP", "pz"), ("DN", "nz")):
            _b = L.files.get("%s_%s.xsh" % (_px_, _f))
            _t = list(shpx.decode(_b))[0] if _b else None
            if not _t or _t.get("rgba") is None:
                _ok = False
                break
            Image.frombytes("RGBA", (_t["w"], _t["h"]), bytes(_t["rgba"])).convert("RGB").save(os.path.join(_td, "s_%s.png" % _k))
        if _ok:
            _sf = sky_faces(_td, "s", mirror)
    if _sf:
        sky_shader = f"textures/fl/{level}/sky"
        for _suf, (_w, _h, _px) in _sf.items():
            files[f"env/fl_{level}_sky_{_suf}.tga"] = tga_bytes(_w, _h, _px)
        shader_lines.append(f"{sky_shader}\n{{\n\tsurfaceparm sky\n\tsurfaceparm noimpact\n\tsurfaceparm nolightmap\n"
                            f"\tskyParms env/fl_{level}_sky 512 -\n"
                            # the original's sky is never fogged: nofog is a stage word, so a stage that draws nothing carries it
                            f"\t{{\n\t\tmap $whiteimage\n\t\tblendFunc GL_ZERO GL_ONE\n\t\tnofog\n\t}}\n}}\n")
    stats["sky"] = sky_shader or flpack.spec(level).get("sky", "textures/sky/mohday1")
    sky = B.shader(sky_shader or flpack.spec(level).get("sky", "textures/sky/mohday1"), 0x4 | flbsp.SURF_NOLIGHTMAP, 0)
    blo = [max(min(s["bounds"][0][k] for s in B.surfaces) - 1024, -16300) for k in range(3)]
    bhi = [min(max(s["bounds"][1][k] for s in B.surfaces) + 1024 + 4096 * (k == 2), 16300) for k in range(3)]
    corners = [(x, y, z) for z in (blo[2], bhi[2]) for y in (blo[1], bhi[1]) for x in (blo[0], bhi[0])]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        vs = [(corners[i], (0.0, 0.0), (0.0, 0.0, 1.0), (255, 255, 255, 255)) for i in q]
        if _sf:
            # planar faces, normal toward the level, as stock maps carry their sky
            _c = [sum(corners[i][k] for i in q) / 4.0 for k in range(3)]
            _m = [(blo[k] + bhi[k]) / 2.0 for k in range(3)]
            _ax = max(range(3), key=lambda k: abs(_m[k] - _c[k]))
            _n = [0.0, 0.0, 0.0]
            _n[_ax] = 1.0 if _m[_ax] > _c[_ax] else -1.0
            B.add_face(sky, vs, [0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2], _n)
            continue
        B.add_soup(sky, vs, [0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2])

    clip = B.shader("textures/common/fl_collision", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP, flbsp.CONTENTS_SOLID)
    nb = rejected = 0
    wound = []
    wtags = []
    volumes = 0
    idmap = {}                    # [flpolish] wound triangle -> (disc chunk, triangle index), for flsheets' keep list
    # [anvil] fl_levels "volume_mats": more volume-flagged materials that are not solid (1_3: material 18 = a
    # volume sheet across the health-135 alcove that the original's AI routes pass through; 1_1: none -> unchanged)
    XVOL_ = tuple(flpack.spec(level).get("volume_mats", ()))
    # [nij31 2026-12-07] fl_levels "river_mat": the collision material whose volume is the river (a bed 160u under it +
    # the water slab). Default 15 = 1_1 unchanged; null = the level has no such river volume. 3_1's material 15 is 24
    # bit-0 volume sheets standing up the bridge's end trusses: their "bed" was 835 standing walls (z 697..1363) and a
    # water volume around the stair towers - the invisible walls of the 2026-12-07 playtest
    RIVER_MAT_ = flpack.spec(level).get("river_mat", 15)
    riverbed = []
    for name, vs, ts in coll:
        if os.environ.get("FL_COLL_ONLY") and os.environ["FL_COLL_ONLY"] not in name:
            continue
        P = [X(v) for v in vs]
        for ti_, (a, b, c, f) in enumerate(ts):
            if coll_is_volume(f) or ((f & COLL_VOLUME) and (f & 0x7FF) in XVOL_):
                volumes += 1
                if RIVER_MAT_ is not None and (f & 0x7FF) == RIVER_MAT_:
                    # [flpolish] the river: no walkable surface, but a bed 160u under it so a player who falls in
                    # lands (the mission script drowns him there, fl_water) instead of falling out of the world
                    a2, b2, c2 = wind(a, b, c, flip_coll)
                    riverbed.append(tuple((q[0], q[1], q[2] - 160.0) for q in (P[a2], P[b2], P[c2])))
                continue
            a2, b2, c2 = wind(a, b, c, flip_coll)
            wound.append((P[a2], P[b2], P[c2]))
            wtags.append(f)
            idmap[wound[-1]] = (name, ti_)
    stats["coll_volumes_dropped"] = volumes
    # [shotdrawn 2026-11-30] fl_levels "shot_rule": "disc" - bullets pass / stop exactly where the disc's do. The disc
    # rule (XBE world-hit handler 0x6f6e0, docs/tools/byoaudit/drawnshot.py): a shot stops on every collision triangle
    # EXCEPT those whose material record (<l>_C.cdb, 12 bytes) has flags bit 0 (accessor 0xa9a30: the wrap, the window
    # panes, a few special sheets) and the volumes; drawn geometry has no collision of its own on the disc. Absent =
    # unchanged (EA; a level not yet audited by drawnshot)
    SHOTRULE_ = flpack.spec(level).get("shot_rule") == "disc" and not os.environ.get("FL_NO_SHOTRULE")   # env: dev baseline only
    SHOT_BIT0_ = set()
    SHOT_MARK_ = set()
    shot_src_ = []
    if SHOTRULE_:
        cdb_ = L.files.get(f"{level}_C.cdb") or b""
        if len(cdb_) >= 0x38:
            nm_, om_ = struct.unpack_from("<I", cdb_, 32)[0], struct.unpack_from("<I", cdb_, 52)[0]
            SHOT_BIT0_ = {i_ for i_ in range(nm_) if om_ + 12 * i_ < len(cdb_) and cdb_[om_ + 12 * i_] & 1}
            # [shotdrawn2 2026-11-30, FIDELITY K4] fl_levels "shot_marks": a bit-0 material whose record carries an impact
            # class (+2 s16 != -1) still gets the disc's impact decal as the shot passes (hit handler 0x6fa64 / 0x45500,
            # before the bit-0 carry-on). Emitted as player + monster clip | CONTENTS_SHOOTONLY with SURF_HINT: the
            # server's bullet mask (MASK_SHOT_TRIG) has no SHOOTONLY, so the round passes at full damage; the client's
            # tracer mask (MASK_SHOT_FLUID) has it and CG_MakeBulletTracerInternal records an impact on a SURF_HINT face
            # and carries on - the stock engine's own mark-and-continue path, no engine change
            if flpack.spec(level).get("shot_marks"):
                SHOT_MARK_ = {i_ for i_ in SHOT_BIT0_
                              if struct.unpack_from("<h", cdb_, om_ + 12 * i_ + 2)[0] != -1}
                stats["shot_marks"] = sorted(SHOT_MARK_)
        shot_src_ = [(t_, f_) for t_, f_ in zip(wound, wtags)
                     if not (f_ & COLL_VOLUME) and (f_ & 0x7FF) not in SHOT_BIT0_]
        stats["shot_rule"] = {"bit0_materials": sorted(SHOT_BIT0_), "disc_shot_tris": len(shot_src_)}
    wound += riverbed
    wtags += [TAG_RIVERBED] * len(riverbed)
    stats["riverbed_tris"] = len(riverbed)
    # invisible blocker columns (trees, posts) shrunk to what is drawn inside them (flfit.py)
    colboxes = []
    rtris = [(X(m["verts"][a]), X(m["verts"][b]), X(m["verts"][c])) for m in meshes if m["tris"]
             and (m["cell"], m["draw"]) not in hidden for a, b, c in m["tris"]]
    # [anvil] the player-only wrap material: 3 on 1_1, 1 on 1_3 (1012 tris of material 1 + special; its m3 has no
    # special bit). fl_levels "wrap_mat", default 3 = 1_1 unchanged; flfit's column pass reads the same material
    WRAP_MAT = int(os.environ.get("FL_WRAP_MAT") or flpack.spec(level).get("wrap_mat", 3))   # env: dev baseline only
    flfit.MAT_SPECIAL = WRAP_MAT
    if not os.environ.get("FL_NO_FIT"):
        # the floor under a column, measured WITHOUT the special-surface boxes themselves (their inner faces read as
        # floors and floated the fitted box ~50u up: a crawl-height slab under the tree)
        g_nm = flgeom.TriGrid([t for t, f in zip(wound, wtags) if (f & 0x7FF) != flfit.MAT_SPECIAL])
        wound, wtags, colboxes, stats["columns"] = flfit.fit_columns(
            wound, wtags, rtris, lambda x, y, zt, zb: g_nm.ground(x, y, zt - 4, zb))
    # [flpolish] blocked only by what you can see (flsheets.py): Frontline's floating player-clip sheets are dropped
    # (all but the reviewed level-boundary ones, fl_levels.json "clip_keep") and the drawn geometry they stood in front
    # of gets collision of its own
    # [flfix2] see-through cards listed in fl_levels "seethru_nocoll" (texture short names): the drawn-geometry collision
    # flsheets gives them is tagged TAG_DRAWN_SOFT and taken out after the edge-of-world pass below (on 1_1 the bush and
    # hedge cards became 225u invisible slabs the original's player walks through, walk s7)
    soft_ = set()
    nocoll_ = set(flpack.spec(level).get("seethru_nocoll", []))
    if nocoll_:
        def _short(k_):
            return k_.replace(f"{level}_ART", "").replace(".cpt", "").replace("@", "_").strip("_") if k_ else ""
        soft_ = {(X(m["verts"][a]), X(m["verts"][b]), X(m["verts"][c])) for m in meshes if m["tris"]
                 and (m["cell"], m["draw"]) not in hidden and _short(m["tex"]) in nocoll_ for a, b, c in m["tris"]}
    if not os.environ.get("FL_NO_SHEETS"):
        wound, wtags, drawn_coll, stats["sheets"] = flsheets.replace(
            wound, wtags, [idmap.get(t) for t in wound], lambda f: (f & 0x7FF) == WRAP_MAT and bool(f & COLL_SPECIAL),
            rtris, keep=flpack.spec(level).get("clip_keep", []))
        # the original's AI routes stay open (flroutes.py): no drawn-geometry collision across them, and the gaps the
        # original's narrower body walks through are cut wide enough for MOHAA's box (collision only)
        route_segs = flroutes.routes([X(n_["pos"]) for n_ in L.navpoints()], flgeom.TriGrid(wound))
        drawn_coll, stats["sheets"]["drawn_kept_off_routes"] = flroutes.keep_drawn(drawn_coll, route_segs)
        wound += drawn_coll
        wtags += [TAG_DRAWN_SOFT if t_ in soft_ else TAG_DRAWN for t_ in drawn_coll]
        wound, wtags, stats["routes"] = flroutes.carve(
            wound, wtags, route_segs, keep=lambda f: (f & 0x7FF) == WRAP_MAT and bool(f & COLL_SPECIAL) and f < TAG_CLIFF,
            dense=flpack.spec_xy(level, X, "route_widen"))
        # ...and the sheets that stay (the level's boundaries where nothing is drawn) get a VISIBLE edge: a barbed-wire
        # fence along their foot (MOHAA's own textures/mohcommon/barbwire from the player's install)
        gk_ = flgeom.TriGrid([t for t, f in zip(wound, wtags) if f != TAG_RIVERBED])   # fences stand on land, not the canal bed
        wire = B.shader("textures/mohcommon/barbwire", 0, 0)
        nfe = 0
        # user 2026-11-11: invisible walls are fine where the original had them; no fence the original did not draw
        kept_ = stats["sheets"].pop("kept_tris")
        for (x0, y0, z0), (x1, y1, z1) in (flsheets.edges(kept_, gk_.ground, drawn=flgeom.TriGrid(rtris, cell=128.0))
                                           if flpack.spec(level).get("boundary_wire") else []):
            L_ = math.hypot(x1 - x0, y1 - y0)
            q = [((x0, y0, z0), (0.0, 1.0)), ((x1, y1, z1), (L_ / 64.0, 1.0)),
                 ((x1, y1, z1 + 64.0), (L_ / 64.0, 0.0)), ((x0, y0, z0 + 64.0), (0.0, 0.0))]
            B.add_soup(wire, [(pp, st, (0.0, 0.0, 1.0), med_light + (255,)) for pp, st in q], [0, 1, 2, 0, 2, 3])
            nfe += 1
        stats["sheets"]["visible_edges"] = nfe
    # [flfix2] window glass (flglass.py): Frontline draws its intact panes itself from material-13 collision; without them
    # every window showed through to the room behind. Each pane is one cell of the level's intact window texture
    # ("pane_tex", st rect "pane_st"), the way the level's own broken-pane cards (1c0900) map one cell of the broken one.
    # fl_levels.json "glass" per level (absent / enabled false = unchanged). Static: the original's panes do not break.
    gl_ = flpack.spec(level).get("glass") or {}
    if gl_.get("enabled") and gl_.get("source") == "art":
        # [r100 glass_r100] the disc's own pane objects (cell art header words 11/12): each pane's quad, uvs, vertex
        # colours and frame textures; one script_object per pane so the map can step it on a blast (flglass.emit)
        stats["glass"] = flglass.emit(L, B, X, tdir, files, shader_lines, tga_bytes, flbsp.SURF_NOLIGHTMAP, gl_)
    elif gl_.get("enabled"):
        cov_ = set(gl_.get("cover_tex", []))
        cards_ = [(X(m["verts"][a]), X(m["verts"][b]), X(m["verts"][c])) for m in meshes
                  if m["tex"] and m["tex"].split("@")[-1] in cov_ and m["tris"] and (m["cell"], m["draw"]) not in hidden
                  for a, b, c in m["tris"]]
        # [anvil data13] "mat": the pane material (1_1: 13; 1_3's panes are material 12 + the special bit - the
        # emulator's GPU frame at the 1_3 start drew its window quads exactly on those collision vertices). Absent = 13
        gp_, stats["glass"] = flglass.panes(coll, X, cards_, mat=int(gl_.get("mat", 13)))
        gname_ = tdir + "hzm_glass"
        if gl_.get("pane_tex"):
            gimg_ = tdir + gl_["pane_tex"] + ".tga"
        else:
            gimg_ = gname_ + ".tga"
            files[gimg_] = tga_bytes(4, 4, bytes(tuple(gl_.get("placeholder", [40, 46, 52, 128]))) * 16)
        shader_lines.append(gname_ + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n\tpolygonOffset\n\tcull none\n"
                            "\t{\n\t\tmap " + gimg_ + "\n\t\tblendFunc blend\n\t\trgbGen vertex\n\t}\n}\n")
        gsh_ = B.shader(gname_, flbsp.SURF_NOLIGHTMAP, 0)
        s0_, t0_, s1_, t1_ = gl_.get("pane_st", [0.0, 0.0, 1.0, 1.0])
        for tris_ in gp_:
            v_, i_ = flglass.surface(tris_, med_light)
            if gl_.get("pane_tile_m"):
                # [anvil data13] 1_3: the game maps its window texture once per pane_tile_m of pane width (a 1.5 m pane
                # took half the texture in s, a 3.1 m pane all of it; t always 0..1 over the pane height - GPU frame
                # trace\gpu_fl13g, 28 pane quads). Which half a narrow pane takes is not decoded: the left one
                pw_ = math.hypot(max(p_[0] for p_, _s, _n, _c in v_) - min(p_[0] for p_, _s, _n, _c in v_),
                                 max(p_[1] for p_, _s, _n, _c in v_) - min(p_[1] for p_, _s, _n, _c in v_))
                sp_ = max(0.5, round(2.0 * pw_ / (float(gl_["pane_tile_m"]) * scale)) / 2.0)
                s1_ = s0_ + sp_
            v_ = [(p_, (s0_ + st_[0] * (s1_ - s0_), t0_ + st_[1] * (t1_ - t0_)), n_, c_) for p_, st_, n_, c_ in v_]
            B.add_soup(gsh_, v_, i_)
    # headroom: crawl holes / doorways sized for Frontline's smaller player get MOHAA crouch / stand clearance
    # (flclear.py; collision only, the drawn walls are untouched)
    caps = []
    if not os.environ.get("FL_NO_CLEAR"):
        wound, caps, hr = flclear.normalise(wound, flpack.spec(level).get("headroom"), wtags, rtris)
        wtags = hr.pop("tags")
        stats["headroom"] = hr
    # lips 19-34u high get walkable clip ramps (flclear.ledge_ramps): Frontline steps over them, MOHAA (18) did not
    # OFF by default (fl_levels.json "ramps": true opts in): measured on 1_1 they let the walk audit climb onto wall tops
    # and out of the world (void falls 7 -> 239) while removing 5 of 146 route blocks
    if flpack.spec(level).get("ramps") and not os.environ.get("FL_NO_RAMPS"):
        rp, stats["ramps"] = flclear.ledge_ramps(wound, flpack.spec(level).get("headroom"))
        wound += rp
        wtags += [TAG_RAMP] * len(rp)
    # [anvil] fl_levels "clip_boxes": [[lo xyz], [hi xyz], reason] in map units - a reviewed stand-in for an original
    # player-only sheet that has to be moved (1_3: the beam's north guard, shortened so the walk onto the beam stays open).
    # Built as the 12 faces of the box, tagged as our edge clip (nodraw, player + AI). 1_1: none -> unchanged
    for lo_, hi_, *_r in flpack.spec(level).get("clip_boxes", []):
        cs_ = [(x_, y_, z_) for z_ in (lo_[2], hi_[2]) for y_ in (lo_[1], hi_[1]) for x_ in (lo_[0], hi_[0])]
        for q_ in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            wound += [(cs_[q_[0]], cs_[q_[1]], cs_[q_[2]]), (cs_[q_[0]], cs_[q_[2]], cs_[q_[3]])]
            wtags += [TAG_CLIFF, TAG_CLIFF]
    # the edges of the world: a clip wall wherever a walkable floor ends over nothing (flcliff.py)
    if not os.environ.get("FL_NO_CLIFF"):
        # against the collision AS BUILT (skins dropped, headroom carved), not the disc's: a dropped player-clip sheet
        # still read as 'a wall already stands here' and the edge got no clip (walk audit: void falls 7 -> 25)
        # the canal bed does not count as ground past an edge: the quays keep their edge (Frontline's player never
        # entered the water either); the bed only catches someone who gets in anyway
        cw, stats["cliffs"] = flcliff.walls(wound, flgeom.TriGrid([t for t, f in zip(wound, wtags) if f != TAG_RIVERBED]))
        wound += cw
        wtags += [TAG_CLIFF] * len(cw)
        pw, stats["parapets"] = flcliff.parapets(wound, flgeom.TriGrid([t for t, f in zip(wound, wtags) if f != TAG_RIVERBED]))
        wound += pw
        wtags += [TAG_CLIFF] * len(pw)
        if soft_:
            n_ = len(wound)
            kept_ = [(t_, f_) for t_, f_ in zip(wound, wtags) if f_ != TAG_DRAWN_SOFT]
            wound, wtags = [t_ for t_, _f in kept_], [f_ for _t, f_ in kept_]
            stats["seethru_drawn_removed"] = n_ - len(wound)
        # [flpolish] ...and a DRAWN skirt under the same edge: the floor's own texture and light carried 512u straight
        # down, so a player at the edge sees a quay wall / bank instead of the white void under the level (visaudit:
        # 287 rays into the void along the town's west edge; user: "floors open and expose the underside of the map")
        rt_sh = []
        for m in meshes:
            if not m["tris"] or (m["cell"], m["draw"]) in hidden or not m["tex"]:
                continue
            P_ = [X(v) for v in m["verts"]]
            for a, b, c in m["tris"]:
                n_ = face_normal(P_[a], P_[b], P_[c])
                if n_ is None or abs(n_[2]) < 0.7:
                    continue
                col = tuple(sum(m["cols"][i][k] for i in (a, b, c)) // 3 for k in range(3))
                rt_sh.append((((P_[a][0] + P_[b][0] + P_[c][0]) / 3, (P_[a][1] + P_[b][1] + P_[c][1]) / 3,
                               (P_[a][2] + P_[b][2] + P_[c][2]) / 3), m["tex"], col))
        rgrid = {}
        for cen, tex, col in rt_sh:
            rgrid.setdefault((int(cen[0] // 64), int(cen[1] // 64)), []).append((cen, tex, col))
        nsk = 0
        for k_ in range(0, len(cw), 2):
            a_, b_ = cw[k_][0], cw[k_][1]           # the wall's bottom edge = the floor edge (minus 8)
            mx, my, mz = (a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2, (a_[2] + b_[2]) / 2 + 8
            best = None
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for cen, tex, col in rgrid.get((int(mx // 64) + dx, int(my // 64) + dy), ()):
                        d2 = (cen[0] - mx) ** 2 + (cen[1] - my) ** 2 + 4 * (cen[2] - mz) ** 2
                        if d2 < 96 * 96 and (best is None or d2 < best[0]):
                            best = (d2, tex, col)
            if best is None:
                continue
            # [flfix2 skirt_ground] no skirt where a drawn floor lies under the edge (upper-storey slabs inside house
            # shells: their skirt filled the ground-floor door and window openings with a stretched plaster picture)
            under_ = False
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for cen, _tex, _col in rgrid.get((int(mx // 64) + dx, int(my // 64) + dy), ()):
                        if (cen[0] - mx) ** 2 + (cen[1] - my) ** 2 < 64 * 64 and mz - 500 < cen[2] < mz - 40:
                            under_ = True
            if under_:
                stats["skirts_over_ground_skipped"] = stats.get("skirts_over_ground_skipped", 0) + 1
                continue
            sh_ = tex_shader(best[1])
            L_ = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
            top_a, top_b = a_[2] + 7, b_[2] + 7
            vs_ = [((a_[0], a_[1], top_a), (0.0, 0.0), (0.0, 0.0, 1.0), best[2] + (255,)),
                   ((b_[0], b_[1], top_b), (L_ / 128.0, 0.0), (0.0, 0.0, 1.0), best[2] + (255,)),
                   ((b_[0], b_[1], top_b - 512), (L_ / 128.0, 4.0), (0.0, 0.0, 1.0), best[2] + (255,)),
                   ((a_[0], a_[1], top_a - 512), (0.0, 4.0), (0.0, 0.0, 1.0), best[2] + (255,))]
            B.add_soup(sh_, vs_, [0, 1, 2, 0, 2, 3])
            nsk += 1
        stats["skirts"] = nsk
        # ...and a drawn GROUND under the whole level, 512u under its lowest floor, in the level's most used floor
        # texture at the level's median light: a look over the edge of the world, or through a gap in a floor, lands
        # on ground instead of the white void (Frontline draws nothing there; its own player never stood at those edges)
        if rt_sh:
            cnt = {}
            for _cen, tex, _col in rt_sh:
                cnt[tex] = cnt.get(tex, 0) + 1
            gtex = max(sorted(cnt), key=lambda t: cnt[t])
            gz = min(c[2] for c, _t, _c in rt_sh) - 512.0
            gx0, gy0 = [min(c[k] for c, _t, _c in rt_sh) - 4096 for k in (0, 1)]
            gx1, gy1 = [max(c[k] for c, _t, _c in rt_sh) + 4096 for k in (0, 1)]
            gx0, gy0, gx1, gy1 = max(gx0, -15800), max(gy0, -15800), min(gx1, 15800), min(gy1, 15800)
            gcol = tuple(int(v * 0.7) for v in med_light) + (255,)
            gsh = tex_shader(gtex)
            T = 2048.0
            ng = 0
            yy = gy0
            while yy < gy1:
                xx = gx0
                while xx < gx1:
                    x2, y2 = min(xx + T, gx1), min(yy + T, gy1)
                    q = [((xx, yy, gz), (xx / 128.0, yy / 128.0)), ((x2, yy, gz), (x2 / 128.0, yy / 128.0)),
                         ((x2, y2, gz), (x2 / 128.0, y2 / 128.0)), ((xx, y2, gz), (xx / 128.0, y2 / 128.0))]
                    B.add_soup(gsh, [(pp, st, (0.0, 0.0, 1.0), gcol) for pp, st in q], [0, 1, 2, 0, 2, 3])
                    ng += 1
                    xx += T
                yy += T
            stats["under_ground_tiles"] = ng
        # [flfix2 bug-11115] floorless pockets (Frontline houses are shells with no ground floor): through a window the
        # original shows its sky box there, one flat dark colour below the horizon; our skirt + under-ground fill
        # read as "under the map" (user, the window by the jeep road). A render-only lid in that colour closes each
        # pocket that drawn walls cut off from the outside (flpit.py); the level's edges keep their skirt and ground.
        pl_ = flpack.spec(level).get("pit_lid")
        if pl_ and not os.environ.get("FL_NO_PITLID"):
            ptris = []
            for m in meshes:
                if not m["tris"] or (m["cell"], m["draw"]) in hidden:
                    continue
                P_ = [X(v) for v in m["verts"]]
                ptris += [(P_[a], P_[b], P_[c]) for a, b, c in m["tris"]]
            rects_, stats["pit_lids"] = flpit.lids(ptris)
            lname = tdir + "pit_lid"
            shader_lines.append(lname + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm nomarks\n\tcull none\n\t{\n\t\tmap $whiteimage\n"
                                "\t\trgbGen vertex\n\t}\n}\n")
            lsh = B.shader(lname, flbsp.SURF_NOLIGHTMAP, 0)
            lcol = tuple(int(v) for v in pl_["rgb"]) + (255,)
            for zl, ax, ay, bx, by in rects_:
                q = [((ax, ay, zl), (0.0, 0.0)), ((bx, ay, zl), (1.0, 0.0)), ((bx, by, zl), (1.0, 1.0)), ((ax, by, zl), (0.0, 1.0))]
                B.add_soup(lsh, [(pp, st, (0.0, 0.0, 1.0), lcol) for pp, st in q], [0, 1, 2, 0, 2, 3])
    # [flpolish] each collision brush carries its SOURCE in its (nodraw) shader name, so the walk audit can tell an
    # original player-clip boundary from a wall, a fitted column, a headroom cap or our edge-of-world clip
    NOSHOT_ = flpack.spec(level).get("clip_noshot")
    NOSHOT_ = NOSHOT_ if NOSHOT_ == "all" else bool(NOSHOT_)
    # [sogate 2026-11-24] fl_levels "clip_noshot_cols" (socoll, 79eef7e5): the fitted column boxes (flfit: Frontline's
    # player-only wrap columns refitted) and the headroom caps (ours) are player + monster clip, so they stop players
    # and AI but not bullets, as the original's wrap does (shotaudit 1_1: 10 brushes, 235 rays). Absent = solid
    # (1_3 sets it too: anvil coll13 gate)
    NOSHOT_COLS_ = 0x30000 if flpack.spec(level).get("clip_noshot_cols") else flbsp.CONTENTS_SOLID
    # [anvil data13 gate] fl_levels "clip_noshot_floors": the floor-like wrap sheets too (the original's wrap is player-only
    # everywhere: shotaudit found railing caps / pen-edge sheets among them). Absent = floors stay solid (1_1)
    NOSHOT_FLOORS_ = bool(flpack.spec(level).get("clip_noshot_floors"))
    # [anvil coll13 gate] fl_levels "clip_noshot_mats": [material, ...] - collision materials whose <lvl>_C.cdb record has
    # flags bit 0 (accessor 0xa9a30: the non-solid / clip class; the engine's ray test at 0x95a5a..0x95a7c treats a hit on
    # one as clear) become player + monster clip, so they stop players and AI but not bullets. Absent = none (1_1)
    NOSHOT_MATS_ = set(int(m_) for m_ in (flpack.spec(level).get("clip_noshot_mats") or []))
    # [flplay98 2026-12-03] fl_levels "water_mats": collision materials that ARE the water surface (1_3: material 2, impact
    # template SmallSplash, the volume-flagged sheet 2u over the pens' drawn water that keeps players out). Its brushes
    # stay solid as before and also get CONTENTS_WATER + the puddle surface, so a bullet that lands on it makes the mod's
    # stock water splash and sound (cgame CG_MakeBulletHole: contents & CONTENTS_WATER) instead of a dry default puff
    WATER_MATS_ = set(int(m_) for m_ in (flpack.spec(level).get("water_mats") or []))
    # [nij31 2026-12-07] fl_levels "volume_clip_mats": volume-flagged materials that stay in the player's way but are
    # player + monster clip, so bullets pass - the disc's shot rule passes every volume (drawnshot). 3_1: material 8, 13
    # sheets floating at z 86..109 over the river (440u above the drawn water) that stopped every shot at the E-boats.
    # Absent = none (1_1 / 1_3 unchanged)
    VCLIP_MATS_ = set(int(m_) for m_ in (flpack.spec(level).get("volume_clip_mats") or []))
    # [audio13 7b] "glass" (SURF_GLASS, surfaceflags.h): 1_3's window panes (material 12, ImpBnk surface 3), so a bullet
    # on them plays the disc's glass impact through snd_bh_glass (fl_levels "impacts").
    # [flsnd 2026-12-05, FIDELITY SX1] every material whose <l>_C.cdb surface (+4) is a glass class: 2 (GlassPointShatter),
    # 3 (GlassPlaneShatter), 4 (RainingGlass) - 1_1 m10 / m13, 1_3 m5 / m14 / m12 / m19 / m16. The bullet sample is
    # ImpBnk set 0x63a index 0 / 3 / 5 (table 0x143a); steps on surfaces 2 / 3 / 4 are class 1, the "glass" family's
    STEPS_ = {int(k_): {"rock": 0x10000, "gravel": 0x800000, "metal": 0x8000, "wood": 0x4000, "dirt": 0x20000,
                        "glass": 0x400000, "sand": 0x1000000}[v_]
              for k_, v_ in (flpack.spec(level).get("footsteps") or {}).items()}
    def clip_for(tag, floor=False, aipass=False, noshot=False, wclip=False):
        if tag == TAG_CLIFF:
            nm = "cliff"
        elif tag == TAG_RAMP:
            nm = "ramp"
        elif tag in (TAG_DRAWN, TAG_DRAWN_NOSHOT):
            nm = "drawn"
        elif tag == TAG_RIVERBED:
            nm = "riverbed"
        else:
            nm = "m%d%s%s" % (tag & 0x7FF, "s" if tag & COLL_SPECIAL else "", "v" if tag & COLL_VOLUME else "")
        # [flfix2 round 19, bug-11164] the canal bed is a puddle surface: a round that goes through the water lands on
        # it and the cgame picked its impact by surface type - none = the stone puff and chips (seen through the water)
        sf_ = SURF_PUDDLE if tag == TAG_RIVERBED else 0
        # [flfix2 2026-11-16] the disc's footstep class of this collision material (fl_levels "footsteps", decoded from
        # the XBE: material record +4 -> 11MovBnk class): the player's footstep trace reads the brush side's surface parm
        if STEPS_ and (tag & 0x7FFFF000) != 0x7FFFF000 and not (tag & COLL_VOLUME):
            sf_ |= STEPS_.get(tag & 0x7FF, 0)
        # [flfix2 2026-11-16] fl_levels "clip_noshot": the invisible clips (kept wrap sheets: Frontline's player-only
        # material; our edge-of-world walls) stop players and AI but not bullets (0x10000 player clip | 0x20000 monster clip)
        # [anvil data13 hotfix] "clip_noshot": "all" - also the wrap sheets whose flag word has its top byte set (1_3: 347
        # of 1359, e.g. 0xc2bff800, which `tag < TAG_CLIFF` read as one of our own tags and left solid). true = as before
        _ours = (tag & 0x7FFFF000) == 0x7FFFF000 if NOSHOT_ == "all" else tag >= TAG_CLIFF
        # "all" leaves floor-like wrap sheets (|nz| > 0.7: 241 of 1359 on 1_3) solid, so traces, dropped items and grenades
        # still land on them; only walls / railings / slopes become bullet-through clips
        if NOSHOT_ == "all" and floor and tag != TAG_CLIFF and not NOSHOT_FLOORS_:
            _ours = True
        # [sogate4 2026-11-29] a clip_ramps "noshot" ramp: player + monster clip (bullet-through), and the floor collision
        # clip_cut removed under it comes back as weapon clip only (wclip), so a bullet stops on the original's own treads
        if noshot:
            return B.shader("textures/common/fl_coll_" + nm + "_clip", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | sf_, 0x30000)
        if wclip:
            return B.shader("textures/common/fl_coll_" + nm + "_wclip", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | sf_, 0x40000)
        if aipass:
            # [sogate3] nav_ai_pass: never AI / path solid. A bullet-through clip (wrap sheet, edge wall, noshot material)
            # stays bullet-through (player clip only); a solid one keeps stopping bullets (player clip + weapon clip)
            ns_ = bool(NOSHOT_ and (tag == TAG_CLIFF or ((tag & 0x7FF) == WRAP_MAT and (tag & COLL_SPECIAL) and not _ours))) \
                or bool(NOSHOT_MATS_ and (tag & 0x7FFFF000) != 0x7FFFF000 and not (tag & COLL_VOLUME)
                        and (tag & 0x7FF) in NOSHOT_MATS_)                 or bool(SHOTRULE_ and (tag == TAG_DRAWN_NOSHOT or ((tag & 0x7FFFF000) != 0x7FFFF000 and not (
                    tag & COLL_VOLUME) and (tag & 0x7FF) in SHOT_BIT0_ and (tag & 0x7FF) != WRAP_MAT)))
            return B.shader("textures/common/fl_coll_" + nm + ("_clip_aipass" if ns_ else "_aipass"),
                            flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | sf_, 0x10000 if ns_ else 0x50000)
        if VCLIP_MATS_ and (tag & 0x7FFFF000) != 0x7FFFF000 and (tag & COLL_VOLUME) and (tag & 0x7FF) in VCLIP_MATS_:
            return B.shader("textures/common/fl_coll_" + nm + "_clip", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | sf_, 0x30000)
        if NOSHOT_ and (tag == TAG_CLIFF or ((tag & 0x7FF) == WRAP_MAT and (tag & COLL_SPECIAL) and not _ours)):
            return B.shader("textures/common/fl_coll_" + nm + "_clip", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | sf_, 0x30000)
        # [shotdrawn] shot_rule "disc": every bit-0 material is bullet-through (1_3 adds the window panes m12: the disc's
        # shot passes an intact pane, FIDELITY C79), and drawn-geometry collision (flsheets) where the disc has no
        # bullet-solid triangle (railings, rails, cards behind a dropped wrap sheet) stops players and AI only
        if SHOTRULE_ and tag == TAG_DRAWN_NOSHOT:
            return B.shader("textures/common/fl_coll_drawn_clip", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | sf_, 0x30000)
        if SHOT_MARK_ and (tag & 0x7FFFF000) != 0x7FFFF000 and not (tag & COLL_VOLUME) and (tag & 0x7FF) in SHOT_MARK_ \
                and (tag & 0x7FF) != WRAP_MAT:
            # [collide6, FIDELITY K4] the shader name fl_coll_m<m>[s]_mark is the key of flprops' byofx "markshader"
            # line (fl_levels "shot_mark_decal"): the material's own disc decal; its surface stays its family's
            return B.shader("textures/common/fl_coll_" + nm + "_mark",
                            flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | 0x40000000 | sf_, 0x30000 | 0x100000)
        if SHOTRULE_ and (tag & 0x7FFFF000) != 0x7FFFF000 and not (tag & COLL_VOLUME) and (tag & 0x7FF) in SHOT_BIT0_                 and (tag & 0x7FF) != WRAP_MAT:
            return B.shader("textures/common/fl_coll_" + nm + "_clip", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | sf_, 0x30000)
        if NOSHOT_MATS_ and (tag & 0x7FFFF000) != 0x7FFFF000 and not (tag & COLL_VOLUME) and (tag & 0x7FF) in NOSHOT_MATS_:
            return B.shader("textures/common/fl_coll_" + nm + "_clip", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | sf_, 0x30000)
        if WATER_MATS_ and (tag & 0x7FFFF000) != 0x7FFFF000 and (tag & 0x7FF) in WATER_MATS_:
            return B.shader("textures/common/fl_coll_" + nm + "_water", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | SURF_PUDDLE
                            | sf_, flbsp.CONTENTS_SOLID | CONTENTS_WATER)
        return B.shader("textures/common/fl_coll_" + nm, flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | sf_, flbsp.CONTENTS_SOLID)
    # [anvil data13 hotfix] fl_levels "clip_cut": [[lo, hi], ...] map-unit boxes in which ALL collision is removed (floors
    # too, unlike headroom carve_extra). 1_3: the stacked fire-escape flights to the cache roof - each landing's edge
    # hangs 94u over the first steps of the flight below, so MOHAA's 94u standing box (+ its step lift) could not climb
    # them standing ("have to crouch", v1.10.91 playtest); Frontline's ~86u player fitted. Collision only, absent = none.
    CUT_ = [(tuple(lo_), tuple(hi_)) for lo_, hi_ in (flpack.spec(level).get("clip_cut") or [])]
    if CUT_:
        nw_, nt_, ncut_ = [], [], 0
        cut_src_ = []
        for (a2, b2, c2), tg in zip(wound, wtags):
            lo_ = [min(a2[k], b2[k], c2[k]) for k in range(3)]
            hi_ = [max(a2[k], b2[k], c2[k]) for k in range(3)]
            hit_ = [bx for bx in CUT_ if all(lo_[k] < bx[1][k] and hi_[k] > bx[0][k] for k in range(3))]
            if not hit_:
                nw_.append((a2, b2, c2)); nt_.append(tg)
                continue
            ncut_ += 1
            cut_src_.append(((a2, b2, c2), tg))
            polys_ = [[tuple(a2), tuple(b2), tuple(c2)]]
            for blo_, bhi_ in hit_:
                polys_ = [q_ for p_ in polys_ for q_ in flclear.subtract_box(p_, blo_, bhi_)]
            for p_ in polys_:
                if flclear._area(p_) < 0.5:
                    continue
                for i_ in range(1, len(p_) - 1):
                    nw_.append((p_[0], p_[i_], p_[i_ + 1])); nt_.append(tg)
        wound, wtags = nw_, nt_
        stats["clip_cut"] = ncut_
    # [anvil data13 hotfix] fl_levels "clip_ramps": [[x0, y0, z0, x1, y1, z1], ...] a collision ramp rising along x from
    # (x0, z0) to (x1, z1) across y0..y1 (map units; solid, nodraw, tag "ramp"). 1_3: each fire-escape flight's steps
    # (cut by clip_cut) become one slope - the flights are stacked ~119u apart, and their saw-tooth step collision left
    # less than MOHAA's 94u stand box + its step lift (the engine sim stalled standing even with the capsule rule)
    ramp_one_ = []
    for r6_ in (flpack.spec(level).get("clip_ramps") or []):
        # [anvil coll13] an optional 7th element "y": the ramp rises along y (z0 at y0, z1 at y1) instead of x
        x0_, y0_, z0_, x1_, y1_, z1_ = r6_[:6]
        ry_ = "y" in r6_[6:]
        # [anvil 2026-11-24] option "one": ONE convex brush (no internal diagonal seam for MOHAA's box to catch on)
        one_ = "one" in r6_[6:]
        # [sogate4 2026-11-29] option "noshot" (with "one"): the ramp is bullet-through where it floats over a lower drawn
        # roof (1_3 2136..2182: up to 21u over it, shotaudit clip_top); the cut treads under it stop the bullets instead
        ns_r_ = "noshot" in r6_[6:]
        # [anvil data13 gate] the ramp takes the flag word of the floor collision clip_cut removed under it (the most
        # common upward-facing cut triangle in its xy box), so footsteps / impacts keep the original's surface (1_3:
        # the fire-escape treads). TAG_RAMP only when nothing was cut there
        rtag_ = TAG_RAMP
        if CUT_:
            from collections import Counter as _Ctr
            cnt_ = _Ctr()
            lx_, hx_, ly_, hy_ = min(x0_, x1_), max(x0_, x1_), min(y0_, y1_), max(y0_, y1_)
            for (pa_, pb_, pc_), tg_ in cut_src_:
                cx_ = (pa_[0] + pb_[0] + pc_[0]) / 3.0; cy_ = (pa_[1] + pb_[1] + pc_[1]) / 3.0
                n_ = _cross3(pa_, pb_, pc_); l_ = math.sqrt(sum(x * x for x in n_)) or 1.0
                if lx_ <= cx_ <= hx_ and ly_ <= cy_ <= hy_ and abs(n_[2]) / l_ > 0.7 and (tg_ & 0x7FFFF000) != 0x7FFFF000:
                    cnt_[tg_] += 1
            if cnt_:
                rtag_ = cnt_.most_common(1)[0][0]
        if ry_:
            q4_ = [(x0_, y0_, z0_), (x1_, y0_, z0_), (x1_, y1_, z1_), (x0_, y1_, z1_)]
        else:
            q4_ = [(x0_, y0_, z0_), (x1_, y0_, z1_), (x1_, y1_, z1_), (x0_, y1_, z0_)]
        if one_:
            ramp_one_.append((q4_, rtag_, ns_r_))
            if ns_r_:
                lx_, hx_, ly_, hy_ = min(x0_, x1_), max(x0_, x1_), min(y0_, y1_), max(y0_, y1_)
                for (pa_, pb_, pc_), tg_ in (cut_src_ if CUT_ else []):
                    cx_ = (pa_[0] + pb_[0] + pc_[0]) / 3.0; cy_ = (pa_[1] + pb_[1] + pc_[1]) / 3.0
                    # only what the original's ray test stops on: not its player-only wrap (wrap material + special
                    # bit), not a bullet-through material (clip_noshot_mats), not a volume
                    if lx_ <= cx_ <= hx_ and ly_ <= cy_ <= hy_ and (tg_ & 0x7FFFF000) != 0x7FFFF000 and not (
                            (tg_ & 0x7FF) == WRAP_MAT and (tg_ & COLL_SPECIAL)) and not (tg_ & COLL_VOLUME) \
                            and (tg_ & 0x7FF) not in NOSHOT_MATS_:
                        if B.add_prism(clip_for(tg_, wclip=True), pa_, pb_, pc_, thickness=4.0, centered=True) is not None:
                            nb += 1
                            stats["ramp_wclip_tris"] = stats.get("ramp_wclip_tris", 0) + 1
        else:
            wound += [(q4_[0], q4_[1], q4_[2]), (q4_[0], q4_[2], q4_[3])]
            wtags += [rtag_, rtag_]
        stats.setdefault("clip_ramp_tags", []).append(hex(rtag_))
    for q4_, rtag_, ns_r_ in ramp_one_:
        # the quad's plane (z rises linearly along one axis, so the four corners are coplanar), upward normal; the brush
        # straddles it +-2u like the prisms (top = ramp + 2)
        u_ = [q4_[1][k] - q4_[0][k] for k in range(3)]
        v_ = [q4_[3][k] - q4_[0][k] for k in range(3)]
        n_ = _cross3((0.0, 0.0, 0.0), tuple(u_), tuple(v_))
        ln_ = math.sqrt(sum(x * x for x in n_)) or 1.0
        n_ = [x / ln_ for x in n_]
        if n_[2] < 0:
            n_ = [-x for x in n_]
        d_ = sum(n_[k] * q4_[0][k] for k in range(3))
        lo_ = [min(q[k] for q in q4_) for k in range(3)]
        hi_ = [max(q[k] for q in q4_) for k in range(3)]
        lo_[2] -= 2.0 / max(n_[2], 0.2)
        hi_[2] += 2.0 / max(n_[2], 0.2)
        B.add_brush_planes(clip_for(rtag_, True, noshot=ns_r_), [(tuple(n_), d_ + 2.0), (tuple(-x for x in n_), -(d_ - 2.0))], lo_, hi_)
        nb += 1
    # [sogate3 2026-11-29] fl_levels "nav_ai_pass": the wall triangles, fitted columns and headroom caps an AI box hits on
    # one of the disc's own navpoint links (flnavlink.ai_pass) stop the player (and, the triangles, his bullets) but not
    # the AI or the engine's path graph - the original's soldiers walk every link. Absent = unchanged (1_3, EA)
    aip_t_, aip_b_ = set(), set()
    if flpack.spec(level).get("nav_ai_pass") and not os.environ.get("FL_NO_AIPASS"):
        import flnavlink
        aip_t_, aip_b_, nl_ = flnavlink.ai_pass([X(n_["pos"]) for n_ in L.navpoints()], L.nav_edges(), wound,
                                                list(caps) + list(colboxes))
        stats["nav_ai_pass"] = {"links": nl_, "tris": len(aip_t_), "boxes": len(aip_b_)}
        print("nav ai pass: %d links, %d wall tris, %d boxes" % (nl_, len(aip_t_), len(aip_b_)))

    if SHOTRULE_ and shot_src_:
        import flshot
        wtags, nd_ = flshot.drawn_noshot(wound, wtags, [t_ for t_, _f in shot_src_], TAG_DRAWN, TAG_DRAWN_NOSHOT)
        # covered only by what still stops a bullet in ours (a wrap sheet / edge clip / noshot material over the cut
        # place does not count)
        def _stops(i_, t_, f_):
            _fl = False
            if NOSHOT_ == "all":
                _n = _cross3(*t_)
                _fl = abs(_n[2]) / (math.sqrt(sum(x * x for x in _n)) or 1.0) > 0.7
            return B.shaders[clip_for(f_, _fl, i_ in aip_t_)][2] & (flbsp.CONTENTS_SOLID | 0x40000)
        lost_ = flshot.lost(shot_src_, [t_ for i_, (t_, f_) in enumerate(zip(wound, wtags)) if _stops(i_, t_, f_)],
                            drawn=rtris)
        nw_ = 0
        for (pa_, pb_, pc_), tg_ in lost_:
            if B.add_prism(clip_for(tg_, wclip=True), pa_, pb_, pc_, thickness=4.0, centered=True) is not None:
                nb += 1
                nw_ += 1
        stats["shot_rule"].update({"drawn_noshot_tris": nd_, "cut_rewclip_tris": nw_})
        print("shot rule: %d drawn tris bullet-through, %d cut disc tris back as weapon clip" % (nd_, nw_))
    for i_w, ((a2, b2, c2), tg) in enumerate(zip(wound, wtags)):
        _fl = False
        if NOSHOT_ == "all":
            _n = _cross3(a2, b2, c2)
            _ln = math.sqrt(sum(x * x for x in _n)) or 1.0
            _fl = abs(_n[2]) / _ln > 0.7
        sh_w = clip_for(tg, _fl, i_w in aip_t_)
        # [fidsmall 2026-11-30, bug-11905] a shot-mark sheet (fl_coll_m<m>[s]_mark, FIDELITY K4) is 1u thick, not 4: the
        # cgame tracer carries on 2u past the mark (CG_MakeBulletTracerInternal, endpos + 2 x dir), which inside a 4u slab
        # started the next trace in solid - the wall behind the shed window then got no hole and no puff (BYOHIT
        # skip-startsolid), where the disc draws its decal there too. Head-on to 60 deg off the normal now clears it
        th_w = 1.0 if B.shaders[sh_w][0].endswith("_mark") else float(os.environ.get("FL_THICK", "4"))
        if B.add_prism(sh_w, a2, b2, c2, thickness=th_w, centered=True) is None:
            rejected += 1
        else:
            nb += 1
    # [flfix2] the water itself: a CONTENTS_WATER volume from the river's surface (material 15) down to its bed, so
    # the engine knows a player is in water (splash, wading, the underwater view) before the script drowns him
    nwv = 0
    if WATER_SHADER:
        # [flfix2 round 19, bug-11164] as stock water (surfaceparm water + trans): CONTENTS_WATER | CONTENTS_TRANSLUCENT,
        # and the puddle surface type on its sides, so every impact the engine resolves on it is the water splash/sound
        wsh = B.shader("textures/common/fl_water_vol", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | SURF_PUDDLE,
                       CONTENTS_WATER | CONTENTS_TRANSLUCENT)
        for (a2, b2, c2), tg in zip(wound, wtags):
            if tg != TAG_RIVERBED:
                continue
            a3, b3, c3 = [(q[0], q[1], q[2] + 160.0) for q in (a2, b2, c2)]
            ux, uy = b3[0] - a3[0], b3[1] - a3[1]
            vx, vy = c3[0] - a3[0], c3[1] - a3[1]
            if ux * vy - uy * vx < 0:
                b3, c3 = c3, b3                       # normal up: the slab lies under the surface
            if B.add_prism(wsh, a3, b3, c3, thickness=157.0, centered=False) is not None:
                nwv += 1
    stats["water_volume_brushes"] = nwv
    # [flplay98 2026-12-03, user: "no water effects when i shoot the water by the sub"] fl_levels "water_drawn_volume": a
    # level whose water has no material-15 volume (1_3's sub pens: only a material-2 SmallSplash sheet that shots pass,
    # with nothing under it) gets the same water slab under every flat DRAWN water triangle, top on the surface, the
    # spec's depth down. A bullet crossing the surface then hits CONTENTS_WATER in the cgame tracer (MASK_SHOT_FLUID): the
    # mod's stock water splash, sound and bubble trail, as on stock maps. Absent = none (1_1 unchanged)
    wdv_ = float(flpack.spec(level).get("water_drawn_volume") or 0)
    nwd = 0
    if WATER_SHADER and wdv_ > 0:
        wsh = B.shader("textures/common/fl_water_vol", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | SURF_PUDDLE,
                       CONTENTS_WATER | CONTENTS_TRANSLUCENT)
        for a3, b3, c3 in water_flat:
            ux, uy = b3[0] - a3[0], b3[1] - a3[1]
            vx, vy = c3[0] - a3[0], c3[1] - a3[1]
            if ux * vy - uy * vx < 0:
                b3, c3 = c3, b3                       # normal up: the slab lies under the surface
            if B.add_prism(wsh, a3, b3, c3, thickness=wdv_, centered=False) is not None:
                nwd += 1
        stats["water_drawn_volume_brushes"] = nwd
        stats["water_drawn_tris"] = len(water_flat)
    # [sogate3] a cap / column an AI box hits on a disc link (nav_ai_pass) is player clip only: bullets pass it as before
    for k_b, (lo_, hi_) in enumerate(list(caps) + list(colboxes)):
        nm_b = "cap" if k_b < len(caps) else "column"
        if k_b in aip_b_:
            B.add_brush_planes(B.shader("textures/common/fl_coll_" + nm_b + "_aipass", flbsp.SURF_NODRAW |
                                        flbsp.SURF_NOLIGHTMAP, 0x10000), [], lo_, hi_)
        else:
            B.add_brush_planes(B.shader("textures/common/fl_coll_" + nm_b, flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP,
                                        NOSHOT_COLS_), [], lo_, hi_)
        nb += 1
    if os.environ.get("FL_DEBUGCOLL"):
        # QA aid (never shipped): draw every collision triangle, tinted by its Frontline material, so screenshots show
        # where collision is and what kind it is (red = material 3 / special, cyan = caps excluded)
        pal = {3: (255, 40, 40), 13: (255, 255, 0), 15: (0, 120, 255), 2047: (255, 140, 0)}
        dbg = {}
        for t, f in zip(wound, wtags):
            m = f & 0x7FF
            col = pal.get(m, (60, 255, 60))
            nm = tdir + "dbgcoll_%d" % m
            if nm not in tex_names:
                files[nm + ".tga"] = tga_bytes(4, 4, bytes(col + (255,)) * 16)
                shader_lines.append(nm + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n\tcull none\n\t{\n\t\tmap " + nm
                                    + ".tga\n\t\tblendFunc add\n\t\trgbGen identity\n\t}\n}\n")
                tex_names[nm] = B.shader(nm, flbsp.SURF_NOLIGHTMAP, 0)
            key_ = (tex_names[nm], int(t[0][0] // MERGE_CELL), int(t[0][1] // MERGE_CELL))
            bk = dbg.setdefault(key_, [])
            if len(bk) >= 1998:
                B.add_soup(key_[0], list(bk), list(range(len(bk))))
                bk.clear()
            bk.extend((p, (0.0, 0.0), (0.0, 0.0, 1.0), (255, 255, 255, 255)) for p in t)
        for key_, bk in sorted(dbg.items()):
            if bk:
                B.add_soup(key_[0], list(bk), list(range(len(bk))))

    # [flpolish] Frontline's own OBJECT MESHES (.msh: the door, the falling house chunks, the jeep's wheels, the
    # planes, bombs, rockets, the U-boat) as inline brush models, each in its own local frame, so the mission script
    # moves them by origin/angles (script_object $fl_om<k>). Which mesh goes where is fl_levels.json ("set_pieces"
    # entries with "mesh", and "object_meshes" for the ones that stand on a record); converted on the player's PC.
    om_ents = []
    om_static_ = []   # [bug-13771] the object meshes standing from the load (not a record's "object": trucks, the fuel
                      # trucks on their path - the map hides or drives those, the engine's path build never sees them)
    cover_obst = []
    placed_ = []        # [crate wall bug-11930] (tag, origin, angles, local lo, local hi) of every object mesh placed in the map
    # local frame mirrored in y like the world; flscene.raw_angles conjugates the rotations to match
    Xr = lambda q: (q[0] * X.s, q[1] * X.s * X.m, q[2] * X.s)          # noqa: E731 - local frame: no recentre
    recs_ = {e.get("i"): e for e in L.entities()}
    om_specs = []
    for k_, spc in enumerate(flpack.spec(level).get("set_pieces", []), 1):
        if spc.get("mesh"):
            om_specs.append(("sp%d" % k_, spc, None))
    for spc in flpack.spec(level).get("object_meshes", []):
        if spc.get("class"):
            # one per record of that class, numbered in record order (the order of the script's level.fl_list)
            n_ = 0
            for e_ in L.entities():
                if spc["class"] in e_["strs"]:
                    n_ += 1
                    om_specs.append(("%s%d" % (spc["name"], n_), spc, e_))
            continue
        om_specs.append((spc["name"], spc, recs_.get(spc.get("object"))))
    # [nij31 pass 3] every listed spawner record's own mesh, named by its attr 5 (flpack.attr5_meshes): fl_om_r<rec>,
    # and a .mpk pack's wreck (#1) as fl_om_r<rec>x on the same spot
    for rec_i_, tag_a_, mesh_a_, sol_a_, wreck_a_ in flpack.attr5_meshes(L, level):
        om_specs.append((tag_a_, {"mesh": mesh_a_, "solid": 1 if sol_a_ else 0}, recs_.get(rec_i_)))
        if wreck_a_:
            om_specs.append((tag_a_ + "x", {"mesh": wreck_a_}, recs_.get(rec_i_)))
    # [trigrec5 2026-11-30] USER-APPROVED COOP ADDITION (not on the disc): fl_levels "coop_crates" = stacks of the level's
    # own crate mesh at map positions (1_3: the crate pocket hiding the coop spawns in the worker yard's north-west corner, FIDELITY TR15)
    cc_ = flpack.spec(level).get("coop_crates") or {}
    coop_boxes_ = []
    clone_ = None
    if cc_.get("clone_box"):
        # the template: one of the level's own WORLD crates (its drawn triangles inside clone_box, map units), moved to
        # local coordinates (box centre x / y, box bottom z); colours pre-divided by MESH_LIGHT below (world colour range)
        cb0_, cb1_ = cc_["clone_box"]
        cx_, cy_, cz_ = (cb0_[0] + cb1_[0]) / 2.0, (cb0_[1] + cb1_[1]) / 2.0, cb0_[2]
        clone_ = []
        for m in meshes:
            if not m["tris"]:
                continue
            Pw_ = [X(v) for v in m["verts"]]
            sel_ = [t for t in m["tris"] if all(cb0_[q] <= Pw_[i][q] <= cb1_[q] for i in t for q in range(3))]
            if sel_:
                # [crate wall bug-11930] only the vertices the crate's triangles use: a cell draw holds the whole pile
                # (1_3 '45 224': 137 verts over -237..84 x -250..53 u), and the solid box below is the bounds of the
                # draw's vertices - every clone carried an invisible clip box over the strip, the spawns included
                rm_ = {}
                for t_ in sel_:
                    for i_ in t_:
                        rm_.setdefault(i_, len(rm_))
                ord_ = sorted(rm_, key=rm_.get)
                clone_.append({"tex": m["tex"], "tris": [tuple(rm_[i_] for i_ in t_) for t_ in sel_],
                               "uvs": [m["uvs"][i_] for i_ in ord_], "cols": [m["cols"][i_] for i_ in ord_],
                               "verts": [(Pw_[i_][0] - cx_, Pw_[i_][1] - cy_, Pw_[i_][2] - cz_) for i_ in ord_], "local": True})
        print("coop crates: template %d triangles from %d world meshes" % (sum(len(c["tris"]) for c in clone_), len(clone_)))
    # [trigrec5 2026-11-30] optional "hand_stacked" look (default OFF = the perfect row the user approved): each crate
    # gets a small seeded offset and yaw so a stack reads as piled by hand. fl_levels coop_crates "hand_stacked":
    # {"xy": max offset u, "yaw": max degrees, "seed": n}; FL_CRATE_HANDSTACK=1 forces it on (stills), =0 off
    hs_ = cc_.get("hand_stacked") or {}
    if os.environ.get("FL_CRATE_HANDSTACK") == "1" and not hs_:
        hs_ = {"xy": 4, "yaw": 7, "seed": 1}
    elif os.environ.get("FL_CRATE_HANDSTACK") == "0":
        hs_ = {}
    rng_ = __import__("random").Random(int(hs_.get("seed", 1)))
    # [crate wall 2026-11-30 bug-11930] every crate is checked against the world before it is placed: the level's drawn
    # and collision triangles, the other crates and the coop spawns (placed object meshes are checked after the object
    # mesh pass below). The perfect row must be clean as written (a hit fails the conversion); a hand-stacked crate
    # re-draws its seeded offset / yaw, smaller each time, until it is clean (so neighbours never cut into each other)
    crates_ = []
    clo_ = chi_ = None
    if cc_.get("stacks"):
        tdr_ = clone_ if clone_ else (L.mesh(cc_["mesh"]) if cc_.get("mesh") else [])
        tp_ = [(m["verts"][i_] if m.get("local") else Xr(m["verts"][i_])) for m in (tdr_ or []) for t_ in m["tris"] for i_ in t_]
        if not tp_:
            raise SystemExit("coop_crates: no crate template (clone_box selects no triangles / mesh not found)")
        clo_ = tuple(min(p_[q] for p_ in tp_) for q in range(3))
        chi_ = tuple(max(p_[q] for p_ in tp_) for q in range(3))
        sx_ = [float(st_[0]) for st_ in cc_["stacks"]]
        sy_ = [float(st_[1]) for st_ in cc_["stacks"]]
        rlo_ = (min(sx_) - 160, min(sy_) - 160, float(cc_["z"]) - 32)
        rhi_ = (max(sx_) + 160, max(sy_) + 160, float(cc_["z"]) + int(cc_.get("high", 1)) * float(cc_.get("step", 57)) + 96)
        wt_ = []
        for m in meshes:
            Pw_ = [X(v) for v in m["verts"]]
            for t_ in m["tris"]:
                tw_ = [Pw_[i_] for i_ in t_]
                if all(min(p_[q] for p_ in tw_) <= rhi_[q] and max(p_[q] for p_ in tw_) >= rlo_[q] for q in range(3)):
                    wt_.append(("drawn triangle (texture %s)" % (m["tex"],), tw_))
        for _c, vs_, ts_ in coll:
            for a_, b_, c_, _f in ts_:
                tw_ = [X(vs_[a_]), X(vs_[b_]), X(vs_[c_])]
                if all(min(p_[q] for p_ in tw_) <= rhi_[q] and max(p_[q] for p_ in tw_) >= rlo_[q] for q in range(3)):
                    wt_.append(("collision triangle", tw_))
        spb_ = [((float(s_[0]), float(s_[1]), float(s_[2])), "coop spawn %d" % k_) for k_, s_ in enumerate(cc_.get("spawns", []), 1)]

        # every crate's base spot (the perfect row): a hand-stacked crate also keeps out of the spots of the crates
        # still to come, so each of them can always fall back to its own clean base spot
        base_ = [("coopcrt%d_%d" % (j_, h_ + 1), (float(st_[0]), float(st_[1]), float(cc_["z"]) + h_ * float(cc_.get("step", 57))), float(st_[2]))
                 for j_, st_ in enumerate(cc_["stacks"], 1) for h_ in range(int(cc_.get("high", 1)))]

        def crate_hit_(org_, yaw_):
            for nm_, tw_ in wt_:
                if crate_hits_tri(clo_, chi_, org_, yaw_, tw_):
                    return "%s %s" % (nm_, " ".join("(%.0f %.0f %.0f)" % tuple(p_) for p_ in tw_))
            for tg_, o2_, y2_ in crates_ + (base_[len(crates_) + 1:] if hs_ else []):
                if crate_hits_box(clo_, chi_, org_, yaw_, clo_, chi_, o2_, y2_):
                    return "crate " + tg_
            for o2_, nm_ in spb_:
                if crate_hits_box(clo_, chi_, org_, yaw_, (-16, -16, -64), (16, 16, 64), o2_, 0.0):
                    return nm_ + " (player box)"
            return None
        for j_, st_ in enumerate(cc_["stacks"], 1):
            for h_ in range(int(cc_.get("high", 1))):
                tg_ = "coopcrt%d_%d" % (j_, h_ + 1)
                b_ = (float(st_[0]), float(st_[1]), float(cc_["z"]) + h_ * float(cc_.get("step", 57)))
                org_, yaw_ = b_, float(st_[2])
                if hs_:
                    for k_ in (1, 1, 1, 1, .75, .75, .75, .5, .5, .5, .25, .25, 0):
                        dx_, dy_ = (rng_.uniform(-1.0, 1.0) * float(hs_.get("xy", 4)) * k_ for _ in range(2))
                        dyaw_ = rng_.uniform(-1.0, 1.0) * float(hs_.get("yaw", 7)) * k_
                        org_, yaw_ = (b_[0] + dx_, b_[1] + dy_, b_[2]), float(st_[2]) + dyaw_
                        if crate_hit_(org_, yaw_) is None:
                            break
                why_ = crate_hit_(org_, yaw_)
                if why_:
                    raise SystemExit("coop_crates (fl_levels.json, level %s): crate %s at (%.1f %.1f %.1f) yaw %.1f intersects %s - "
                                     "move or drop that stack" % (level, tg_, org_[0], org_[1], org_[2], yaw_, why_))
                crates_.append((tg_, org_, yaw_))
                om_specs.append((tg_, {"mesh": cc_.get("mesh", "clone"), "solid": 1, "map_yaw": yaw_, "clone": clone_, "map_pos": org_}, None))
            coop_boxes_.append((float(st_[0]), float(st_[1])))
        print("coop crates: %d crates clean against %d world triangles, %d spawns%s" % (len(crates_), len(wt_), len(spb_), " (hand-stacked)" if hs_ else ""))
    nom = 0
    MESH_LIGHT_ = float(flpack.spec(level).get("mesh_light", 2.0))
    # [anvil data13 round 7c] fl_levels "model_lit_meshes": object meshes the original draws with its LIT model program
    # (vertex program slot 21: oD0.rgb = ambient + directional x max(N.L, 0), the vertex colour's rgb unused) instead of
    # the world program (oD0 = vertex colour). Emulator GPU frames ref_xemu trace/gpu_d13case0, 1 (the 1_3 case on the
    # roof): the case lid / open / empty draws run slot 21 with c10 = the lfc ambient x 0.77 and c7 = the directional x
    # 0.88 (the lid's own colours are all 0xff000000, so ours drew it black). Baked here from "model_light" default_rig
    # at the rest pose (the original relights the lid as it swings). Absent = unchanged (1_1).
    LIT_MESHES_ = set(flpack.spec(level).get("model_lit_meshes", []))
    LIT_AMB_, LIT_DIRC_, LIT_DIR_ = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0)
    for li_ in (flpack.spec(level).get("model_light") or {}).get("default_rig", []):
        if int(li_["type"]) == 1:
            LIT_AMB_ = tuple(c_ * float(li_["scale"]) for c_ in li_["rgb"])
        elif int(li_["type"]) == 2:
            LIT_DIRC_ = tuple(c_ * float(li_["scale"]) for c_ in li_["rgb"])
            dl_ = math.sqrt(sum(x * x for x in li_.get("dir", [0, 0, 1]))) or 1.0
            LIT_DIR_ = tuple(x / dl_ for x in li_.get("dir", [0, 0, 1]))
    for tag_, spc, rec_ in om_specs:
        draws = spc["clone"] if spc.get("clone") else L.mesh(spc["mesh"])
        if not draws:
            continue
        surf_ids = []
        ctris_ = []
        lo_ = [1e9] * 3
        hi_ = [-1e9] * 3
        for m in draws:
            if not m["tris"]:
                continue
            P = list(m["verts"]) if m.get("local") else [Xr(v) for v in m["verts"]]
            tris = [wind(a, b, c, flip_render) for a, b, c in m["tris"]]
            if spc.get("clip_tris"):
                ctris_ += [(P[a], P[b], P[c]) for a, b, c in tris]
            acc = [[0.0, 0.0, 0.0] for _ in P]
            for a, b, c in tris:
                n = face_normal(P[a], P[b], P[c])
                if n:
                    for i in (a, b, c):
                        acc[i][0] += n[0]; acc[i][1] += n[1]; acc[i][2] += n[2]
            verts = []
            lit_ = spc["mesh"] in LIT_MESHES_
            sg_ = 1.0
            if lit_:
                # outward normals: flip the accumulated ones when they point into the mesh on the whole
                ctr_ = [sum(q_[k] for q_ in P) / len(P) for k in range(3)]
                out_ = sum(sum(acc[i][k] * (P[i][k] - ctr_[k]) for k in range(3)) for i in range(len(P)))
                sg_ = -1.0 if out_ < 0 else 1.0
            for i, p_ in enumerate(P):
                l_ = math.sqrt(sum(x * x for x in acc[i])) or 1.0
                r_, g_, b_, a_ = m["cols"][i]
                if lit_:
                    nd_ = max(0.0, sg_ * sum(acc[i][k] * LIT_DIR_[k] for k in range(3)) / l_)
                    r_, g_, b_ = (min(255, int(255.0 * (LIT_AMB_[k] + LIT_DIRC_[k] * nd_) / MESH_LIGHT_ + 0.5)) for k in range(3))
                # object meshes carry PS2-range vertex colour (0x80 = full): doubled, or they render near black
                # [anvil] fl_levels "mesh_light" (default 2.0 = the doubling above, 1_1 unchanged). 1_3 at night: raw
                # object colours average about the raw world's (cargo 97 vs world 77), so doubled they read 2-2.5x brighter
                # than the world around them: pale, near-unlit crane cargo and U-boat wires (coordinator QA 2026-11-16) [PROV]
                if not m.get("local"):      # [trigrec5] a cloned world crate keeps the world's own colour range
                    r_, g_, b_ = (min(255, int(MESH_LIGHT_ * c_)) for c_ in (r_, g_, b_))
                # [flwire 2026-12-17, flwire-28] object meshes: the same rule as the world (eawire 52277942): the disc's own
                # normal (flcore.disc_normal, m["nrms"]) through the Xform's y mirror, else the face average REVERSED; a
                # cloned world crate ("local": verts already in its own frame) takes the reversed face average.
                # HZM_NORMALS_OLD=fl = the old face average
                if "fl" in os.environ.get("HZM_NORMALS_OLD", "").split(","):
                    onrm_ = tuple(x / l_ for x in acc[i])
                elif not m.get("local") and m.get("nrms") and len(m["nrms"]) == len(P) and m["nrms"][i]:
                    _d = m["nrms"][i]; _q = (_d[0], _d[1] * X.m, _d[2]); _ql = math.sqrt(sum(x * x for x in _q)) or 1.0
                    onrm_ = tuple(x / _ql for x in _q)
                    stats["normals_disc"] = stats.get("normals_disc", 0) + 1
                else:
                    onrm_ = tuple(-x / l_ for x in acc[i])
                    stats["normals_face_reversed"] = stats.get("normals_face_reversed", 0) + 1
                verts.append((p_, m["uvs"][i], onrm_, (r_, g_, b_, 255)))
                for q in range(3):
                    lo_[q] = min(lo_[q], p_[q])
                    hi_[q] = max(hi_[q], p_[q])
            # [anvil bug-11271] one object-mesh draw can exceed the engine's SHADER_MAX_VERTEXES 2048 (1_3's U-boat: 3058):
            # the client drops ("RB_CheckOverflow: verts > MAX") as soon as it is drawn. Split as the world batches are
            # (<= 2000 verts per surface); a draw under the limit is written exactly as before (1_1 unchanged)
            if len(verts) <= 2000:
                surf_ids.append(B.add_soup(tex_shader(m["tex"]), verts, [i for t in tris for i in t]))
            else:
                cv_, ci_, mp_ = [], [], {}
                for t_ in tris:
                    if len(cv_) + 3 > 2000:
                        surf_ids.append(B.add_soup(tex_shader(m["tex"]), cv_, ci_))
                        cv_, ci_, mp_ = [], [], {}
                    for i_ in t_:
                        if i_ not in mp_:
                            mp_[i_] = len(cv_)
                            cv_.append(verts[i_])
                        ci_.append(mp_[i_])
                if cv_:
                    surf_ids.append(B.add_soup(tex_shader(m["tex"]), cv_, ci_))
        if not surf_ids:
            continue
        brushes_ = []
        if spc.get("solid"):
            # the door blocks while it is shut: one box on its own bounds (moves with it)
            brushes_.append(B.add_brush_planes(clip, [], lo_, hi_))
        for b0_, b1_ in spc.get("boxes", []):
            # explicit clip boxes in the mesh's own frame, disc metres (the standing ends of the breached wall)
            c0_, c1_ = Xr(b0_), Xr(b1_)
            brushes_.append(B.add_brush_planes(clip, [], [min(c0_[q], c1_[q]) for q in range(3)],
                                               [max(c0_[q], c1_[q]) for q in range(3)]))
        for a3_, b3_, c3_ in ctris_:
            # [anvil] the falling walkway (1_3 ramp): Frontline's own triangles as thin slabs, in the mesh's frame [PROV]
            bi_ = B.add_prism(clip, a3_, b3_, c3_, thickness=4.0, centered=True)
            if bi_ is not None:
                brushes_.append(bi_)
        B.models.append({"surfaces": surf_ids, "brushes": brushes_})
        nom += 1
        kv = [("classname", "script_object"), ("model", "*%d" % len(B.models)), ("targetname", "fl_om_" + tag_)]
        if rec_ is not None:
            o_ = X(rec_["pos"])
            a_ = flscene.raw_angles(struct.unpack("<4f", struct.pack("<4I", *flscene.words(rec_)[7:11])), X.m < 0)
            kv += [("origin", "%.1f %.1f %.1f" % o_), ("angles", "%.1f %.1f %.1f" % a_)]
        elif spc.get("map_pos"):
            o_, a_ = tuple(spc["map_pos"]), (0.0, spc.get("map_yaw", 0.0), 0.0)
            kv += [("origin", "%.1f %.1f %.1f" % o_), ("angles", "%.1f %.1f %.1f" % a_)]
        om_ents.append(kv)
        if not spc.get("object"):
            om_static_.append(kv)
        if (rec_ is not None or spc.get("map_pos")) and not tag_.startswith("coopcrt"):
            placed_.append((tag_, o_, a_, lo_, hi_))
        if (rec_ is not None or spc.get("map_pos")) and spc.get("solid"):
            # [flfix2 round 21] a solid prop on a record (the crates): flcover keeps the cover nodes out of its box
            cover_obst.append({"name": tag_, "pos": o_, "yaw": a_[1], "lo": lo_, "hi": hi_,
                               "tag": (flscene.words(rec_)[14] if len(flscene.words(rec_)) > 14 else 0) if rec_ is not None else 0})
    stats["object_meshes"] = nom
    # [crate wall 2026-11-30 bug-11930] the coop crates against every object mesh placed in the map (its box turned by
    # its angles, as a world box: conservative); a hit fails the conversion like a world hit above
    for tg_, org_, yaw_ in crates_:
        for tg2_, o2_, a2_, lo2_, hi2_ in placed_:
            p_, y_, r_ = (math.radians(a2_[k]) for k in range(3))
            fw_ = (math.cos(p_) * math.cos(y_), math.cos(p_) * math.sin(y_), -math.sin(p_))
            rt_ = (-math.sin(r_) * math.sin(p_) * math.cos(y_) + math.cos(r_) * math.sin(y_),
                   -math.sin(r_) * math.sin(p_) * math.sin(y_) - math.cos(r_) * math.cos(y_), -math.sin(r_) * math.cos(p_))
            up_ = (math.cos(r_) * math.sin(p_) * math.cos(y_) + math.sin(r_) * math.sin(y_),
                   math.cos(r_) * math.sin(p_) * math.sin(y_) - math.sin(r_) * math.cos(y_), math.cos(r_) * math.cos(p_))
            cw_ = [tuple(x_ * fw_[q] - yy_ * rt_[q] + z_ * up_[q] for q in range(3))
                   for x_ in (lo2_[0], hi2_[0]) for yy_ in (lo2_[1], hi2_[1]) for z_ in (lo2_[2], hi2_[2])]
            wl_ = tuple(min(c_[q] for c_ in cw_) for q in range(3))
            wh_ = tuple(max(c_[q] for c_ in cw_) for q in range(3))
            if crate_hits_box(clo_, chi_, org_, yaw_, wl_, wh_, o2_, 0.0):
                raise SystemExit("coop_crates (fl_levels.json, level %s): crate %s at (%.1f %.1f %.1f) yaw %.1f intersects the placed "
                                 "object mesh fl_om_%s at (%.0f %.0f %.0f) - move or drop that stack"
                                 % ((level, tg_, org_[0], org_[1], org_[2], yaw_, tg2_) + tuple(o2_)))

    # ---- entities ----
    ents = L.entities()
    player = next((e for e in ents if "Player" in e["strs"]), None)
    sp = flpack.spec(level)
    ws = [("classname", "worldspawn"), ("message", f"Frontline {level} (converted locally, converter {CONVERTER_VERSION})"),
          ("farplane", "0" if os.environ.get("FL_DEBUGCOLOR") else str(os.environ.get("FL_FARPLANE") or sp.get("farplane", 12000))), ("farplane_color", sp.get("farplane_color", "0.55 0.6 0.65")),
          # [flfix2 bug-11058] fog start (the engine takes 18% of the far plane when this is 0)
          ("farplane_bias", str(sp.get("farplane_bias", 0))),
          # [flfix2 bug-11058] with the far plane as a cull plane the sky hull (further off than the fog end) is never
          # drawn and the void shows the fog colour; the level table can switch the culling off (fog only)
          ("farplane_cull", str(sp.get("farplane_cull", 1))),
          ("ambientlight", os.environ.get("FL_AMBIENT") or str(sp.get("ambientlight")
                                                                or (getattr(B, "hzm_charsun", None) or (None,))[0]
                                                                or _rig_ambient(sp, B) or "40 40 40")),
          # [nij31 9w NB57] the rig's directional as the engine's character-only sun (fl-linear-eng; older engines ignore it)
          *((getattr(B, "hzm_charsun", None) or (None, []))[1]),
          # [flpolish] engine extensions this map opts into (HZM engine >= 1.10.73; older engines ignore the keys):
          # entity coordinates past +-8192 (the jeep's start behind the gate) and Frontline's own step height (its body
          # walks over the 19-34u lips and kerbs MOHAA's 18u step snags on). server/sv_init.c reads both.
          ("hzm_widecoords", "1"), ("hzm_stepsize", str(sp.get("step_height", FL_STEP)))]
    # [flfix2 2026-11-17] the capsule step rule (HZM engine bg_public.h pm_hzmCapsuleStep): Frontline's player is a capsule
    # with no step-up routine (code decode: fl_player_move_notes.md) - it rides over a sill under any ceiling its body
    # fits and keeps a step onto a steep face. Without it our step refused both: low "invisible walls" a player had
    # to jump, where the original (no jump) walked. fl_levels.json "capsule_step" per level (absent = stock rule)
    if sp.get("capsule_step"):
        ws.append(("hzm_capsulestep", "1"))
    # [anvil] fl_levels "nav_spacing" (default 64 = 1_1 unchanged): 1_3 has 5380 navpoints, and the engine stops the map
    # at more than MAX_PATHNODES 4096 (navigate.h) path + cover nodes ("Exceeded MAX_PATHNODES", server crash, bug-11264)
    NAV_SP = float(sp.get("nav_spacing", 64))
    kept = []
    for n in L.navpoints():
        p = X(n["pos"])
        # Frontline packs navpoints tighter than MOHAA's PathSearch accepts ("Duplicate node ... not linked")
        if any((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < NAV_SP * NAV_SP and abs(p[2] - q[2]) < 48 for q in kept):
            continue
        kept.append(p)
    if coop_boxes_:
        # [trigrec5] no path node inside the coop crate row (a node in a solid prop strands the AI that paths to it)
        n0_ = len(kept)
        kept = [q for q in kept if not any(abs(q[0] - bx_) < 56 and abs(q[1] - by_) < 50 for bx_, by_ in coop_boxes_)]
        print("coop crates: %d stacks, %d path nodes inside dropped" % (len(coop_boxes_), n0_ - len(kept)))
    # [flfix2 round 21] the disc's AI cover points as MOHAA cover nodes (flcover.py has the decode and the flag mapping);
    # the same list goes into the data script (flpack: level.fl_cov_*). FL_NO_COVER=1 leaves the nodes out. Counted
    # before the stamp below, so a build with other cover nodes gets a new map_time (the engine rebuilds the .pth).
    import flcover
    acts_ = [(X(e_["pos"]), flscene.team(e_), (flscene.ids(e_) or [0])[0]) for e_ in L.entities() if flscene.kind(e_) == 3]
    L.cover = flcover.points(L, X, grid, cover_obst, acts_, B, float(sp.get("step_height", FL_STEP)))
    taken_ = {(int(f"{q[0]:.0f}"), int(f"{q[1]:.0f}")) for q in kept}
    nav_ = [(q[0], q[1], flcover.floor_at(grid, q[0], q[1], q[2]) or q[2]) for q in kept]
    cnodes_ = [] if os.environ.get("FL_NO_COVER") else flcover.nodes(L.cover, taken_, nav_)
    stats["cover_points"] = len(L.cover)
    stats["cover_nodes"] = len(cnodes_)
    # [soreach 2026-11-24] the disc's own navpoint links the engine would drop (over 384u, or ends the 64u merge moved):
    # nodes along them, so a net the disc has as one stays one (flnavlink.py). fl_levels "nav_links" (1_1); counted in
    # the map_time stamp below like the cover nodes
    lnodes_ = []
    # [sogate2 2026-11-29] fl_levels "nav_settle": a navpoint node where the engine cannot stand an AI box (no floor under
    # it - the engine drops it into the void - or its box starts in a brush) moves to the nearest spot within 64u that
    # has both, else is left out (flnavlink.settle); the disc-link nodes try 8..48u to either side of a blocked spot.
    # 1_1: 37 disc links joined two engine islands of the .pth, 14 of their ends in solid or over no floor
    settled_ = None
    if sp.get("nav_settle"):
        import flnavlink
        bru_, grid_, lift_ = flcover.points.last
        settled_, mv_, dr_ = flnavlink.settle(nav_, bru_, flnavlink.Floor(grid_, bru_), lift_,
                                              keep=[tuple(k_[:2]) for k_ in sp.get("nav_settle_keep", [])])
        stats["nav_settle_moved"], stats["nav_settle_dropped"] = mv_, dr_
        print("nav settle: %d nodes moved, %d dropped" % (mv_, dr_))
    if sp.get("nav_links") and not os.environ.get("FL_NO_NAVLINK"):
        import flnavlink
        bru_, grid_, lift_ = flcover.points.last
        nav_l_ = nav_ if settled_ is None else [q for q in settled_ if q is not None]
        lnodes_ = flnavlink.edge_links([X(n_["pos"]) for n_ in L.navpoints()], L.nav_edges(),
                                       nav_l_ + [(x_, y_, z_) for x_, y_, z_, c_ in cnodes_], bru_, grid_, lift_, log=print,
                                       detour=bool(sp.get("nav_settle")))
    stats["navlink_nodes"] = len(lnodes_)
    # [fl110 2026-12-22 bug-13771] the perch rule (flnavlink.perch): a navpoint or disc-link node the engine's drop box
    # would put on a prop / ledge top (or inside one) moves to the nearest floor spot within 48u where it lands on its
    # floor. Global (every level); FL_NO_PERCH=1 = off. 1_3: node 581 (disc 1961) on barrel fl_om_brl8 cut the pocket
    # where axis 43 spawns from the net (no path to MG point 560)
    perch_ = None
    if not os.environ.get("FL_NO_PERCH"):
        import flnavlink
        bru_, grid_, lift_ = flcover.points.last
        ps_ = flnavlink.PathSolid(B, om_static_)
        fl_ = flnavlink.Floor(grid_, bru_)
        idx_, in_ = [], []
        for i_, p in enumerate(kept):
            q_ = p
            if settled_ is not None and settled_[i_] is not nav_[i_]:
                if settled_[i_] is None:
                    continue
                q_ = settled_[i_]
            idx_.append(i_)
            in_.append((q_[0], q_[1], q_[2], nav_[i_][2] if q_ is p else q_[2]))
        if os.environ.get("FL_PERCH_STATE"):   # [bug-13771] the perch inputs, to tune the rule offline (then stop)
            import pickle as pickle_
            pickle_.dump({"in": in_, "ps": ps_, "fl": fl_, "cn": [(x_, y_, z_) for x_, y_, z_, c_ in cnodes_],
                          "ln": lnodes_, "keep": [tuple(k_[:2]) for k_ in sp.get("nav_settle_keep", [])]},
                         open(os.environ["FL_PERCH_STATE"], "wb"))
            raise SystemExit("FL_PERCH_STATE written")
        out_, pm_, pst_ = flnavlink.perch(in_, ps_, fl_, others=[(x_, y_, z_) for x_, y_, z_, c_ in cnodes_],
                                          keep=[tuple(k_[:2]) for k_ in sp.get("nav_settle_keep", [])])
        perch_ = [None] * len(kept)
        for i_, a_, o_ in zip(idx_, in_, out_):
            if o_[:2] != a_[:2]:
                perch_[i_] = o_[:3]
        if os.environ.get("FL_PERCH_DUMP"):   # [bug-13771] for the .pth check: written index, x, y, zb, floor, perched, moved to
            import json as json_
            json_.dump([[w_, a_[0], a_[1], a_[2], a_[3], flnavlink.perched(ps_, *a_), None if o_[:2] == a_[:2] else list(o_[:3])]
                        for w_, (a_, o_) in enumerate(zip(in_, out_))], open(os.environ["FL_PERCH_DUMP"], "w"))
        lout_, lm_, lst_ = flnavlink.perch([(x_, y_, z_, z_) for x_, y_, z_ in lnodes_], ps_, fl_)
        lnodes_ = [o_[:3] for o_ in lout_]
        stats["nav_perch_moved"], stats["nav_perch_stuck"] = pm_ + lm_, pst_ + lst_
        print("nav perch: %d solid props, %d nodes moved off a prop / ledge top, %d left (no floor spot within 48u)"
              % (ps_.props, pm_ + lm_, pst_ + lst_))
    if len(kept) + len(cnodes_) + len(lnodes_) > 4000:   # [anvil bug-11264] MAX_PATHNODES 4096 less headroom
        print("WARNING: %d path + %d cover nodes - over the engine limit, raise nav_spacing" % (len(kept), len(cnodes_)))
    print("pathnodes %d + cover %d" % (len(kept), len(cnodes_)))
    # [flfix2] bug-10969: the engine keeps the AI path graph it builds for a map in <home>/maps/<map>.pth and reuses it
    # while the BSP's map_time matches (navigate.cpp ArchiveLoadNodes). We wrote none, so every conversion matched every
    # other: the graph of the FIRST conversion was used for all later ones (soldiers that stand still, 'couldn't find
    # end node'). A stamp that changes with the converter and with what it built makes the engine rebuild it once.
    import zlib
    # [fl110 2026-12-22 bug-13816] the written node origins go into the stamp too: the perch way-out rule moved the same
    # 8 nodes as the nearest rule (equal stats, equal stamp), so the engine kept the old .pth and the pen stayed closed
    pn_ = []
    for i_, p in enumerate(kept):
        if settled_ is not None and settled_[i_] is not nav_[i_]:
            if settled_[i_] is None:
                continue
            p = settled_[i_]
        if perch_ is not None and perch_[i_] is not None:
            p = perch_[i_]
        pn_.append(f"{p[0]:.0f} {p[1]:.0f} {p[2] + 16:.0f}")
    nh_ = zlib.crc32(("|".join(pn_) + "#" + repr(cnodes_) + "#" + repr(lnodes_)).encode()) & 0xffffffff
    ws.append(("map_time", "hzm-%s-%d-%08x-%08x" % (CONVERTER_VERSION, flpack.CONV_BUILD, zlib.crc32(repr(sorted(
        (k, v) for k, v in stats.items() if isinstance(v, int))).encode()) & 0xffffffff, nh_)))
    B.entity(ws)
    for kv in om_ents:
        B.entity(kv)
    for o_ in pn_:
        B.entity([("classname", "info_pathnode"), ("origin", o_)])
    for x_, y_, z_, c_ in cnodes_:
        B.entity([("classname", "info_pathnode"), ("origin", f"{x_} {y_} {z_ + 16:.0f}"),
                  ("angle", f"{c_['node_yaw']:.0f}"), ("spawnflags", str(c_["flags"]))])
    for x_, y_, z_ in lnodes_:
        B.entity([("classname", "info_pathnode"), ("origin", f"{x_} {y_} {z_ + 16:.0f}")])

    # spawn points on Frontline's own navpoints (they are known-walkable): the 8 nearest the player start
    # for the allies/coop start and the 8 nearest the far end for axis - one shared point jams 8 bodies
    def nearest(o, k):
        return sorted(kept, key=lambda q: ((q[0] - o[0]) ** 2 + (q[1] - o[1]) ** 2, q))[:k]
    if player and kept:
        ps = X(player["pos"])
        far = max(kept, key=lambda q: (q[0] - ps[0]) ** 2 + (q[1] - ps[1]) ** 2)
        # [trigrec5] USER-APPROVED COOP ADDITION: fl_levels "coop_crates" spawns replace the start spawns (FIDELITY TR15)
        cs_ = (sp.get("coop_crates") or {}).get("spawns")
        starts_ = [((c_[0], c_[1], c_[2] - 40), c_[3]) for c_ in cs_] if cs_ else             [(q, (flscene.yaw(player, X.m < 0) if sp.get("start_facing") == "record" else math.degrees(math.atan2(-q[1], -q[0])) % 360)) for q in nearest(ps, 8)]
        for i, (q, yaw) in enumerate(starts_):
            for cls in (("info_player_start",) if i == 0 else ()) + ("info_player_deathmatch", "info_player_allied"):
                B.entity([("classname", cls), ("origin", f"{q[0]:.0f} {q[1]:.0f} {q[2] + 40:.0f}"), ("angle", f"{yaw:.0f}")])
        for q in nearest(far, 8):
            yaw = math.degrees(math.atan2(-q[1], -q[0])) % 360
            B.entity([("classname", "info_player_axis"), ("origin", f"{q[0]:.0f} {q[1]:.0f} {q[2] + 40:.0f}"), ("angle", f"{yaw:.0f}")])

    import flvis
    B.vis_occluders = flvis.occluders([(X(vs[a]), X(vs[b]), X(vs[c])) for _, vs, ts in coll for a, b, c, _f in ts
                                       if not coll_is_volume(_f)])
    bsp_path = out_pk3 + ".bsp.tmp"
    info = B.write(bsp_path)
    with open(bsp_path, "rb") as f:
        files[f"maps/{mapname}.bsp"] = f.read()
    os.remove(bsp_path)
    files[f"scripts/fl_{level}.shader"] = "".join(shader_lines).encode()
    # [flchar] the disc's own characters as MOHAA models (flchar.py, user approval 2026-11-15); the mission script
    # uses one only once its sheet passed QA (level.fl_chr_own). Never fails the conversion.
    import flchar
    try:
        chr_lines = flchar.build(L, level, mohaa_base, files)
    except Exception as e_:
        chr_lines = []
        print("flchar: characters skipped (%s)" % e_)
    # [flprops] the disc's own prop models (flprops.py: the Panzer IV) on the stock entities, built only when
    # fl_levels.json "props" switches them on (user-approved); never fails the conversion
    try:
        import flprops
        chr_lines = chr_lines + flprops.build(L, level, mohaa_base, files)
    except Exception as e_:
        print("flprops: props skipped (%s)" % e_)
    pack = flpack.build(L.disc, L, level, X, vgm, files, mohaa_base=mohaa_base, grid=grid,
                        extra_lines=chr_lines) if vgm else None
    # [flfix2] tier-1 textures (TEXTURES.md, approved 2026-11-11): CC0 ground / roof / plank / stone, cut-out upscale
    import flhd
    hd_rep = flhd.apply(files, level, flpack.spec(level), mapname)

    # [flwire 2026-12-16] fl_levels "mission_logic": the level's mission classes (.sin / .cbs + bsbifunc.dat from its
    # level.viv) compiled by flmission.py into maps/coop_fl_<level>_logic.scr, run by coop_mod/flvm.scr. Until now only a
    # hand-made test overlay carried it (nij31/out), so a player's own conversion of 3_1 had no objectives or scenes
    logic_rep = None
    if flpack.spec(level).get("mission_logic"):
        import tempfile
        import flmission
        with tempfile.TemporaryDirectory(prefix="flm_") as td:
            cd_ = os.path.join(td, "cls")
            os.makedirs(cd_)
            for n_, b_ in L.files.items():
                if n_.lower().endswith((".sin", ".cbs")) or n_.lower() == "bsbifunc.dat":
                    with open(os.path.join(cd_, os.path.basename(n_)), "wb") as f_:
                        f_.write(b_)
            tp_ = os.path.join(td, "chars.bum")
            with open(tp_, "wb") as f_:
                f_.write(L.disc.read("DATA/chars.bum"))
            op_ = os.path.join(td, "%s_logic.scr" % mapname)
            rp_ = os.path.join(td, "logic.json")
            flmission.main([cd_, level, op_, "--report", rp_, "--disc", img, "--text", tp_])
            files["maps/%s_logic.scr" % mapname] = open(op_, "rb").read()
            logic_rep = json.load(open(rp_))
        print("mission logic: maps/%s_logic.scr threads %s ops %s untranslated %s" % (
            mapname, logic_rep.get("threads"), logic_rep.get("ops"), logic_rep.get("ops_untranslated")))
    # [flwire 2026-12-16] a shader keyword the renderer rejects DEFAULTS the whole shader (its plain image, silently):
    # refuse to write such a pak (flshaderchk; EA agent: a shader-level nofog)
    stats["shaders_checked"] = flshaderchk.check(files)
    os.makedirs(os.path.dirname(os.path.abspath(out_pk3)), exist_ok=True)
    with zipfile.ZipFile(out_pk3, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name in sorted(files):
            zi = zipfile.ZipInfo(name, ZIP_TIME)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, files[name])
    sha = hashlib.sha256(open(out_pk3, "rb").read()).hexdigest()
    rep = {"level": level, "map": mapname, "converter": CONVERTER_VERSION, "scale": scale, "mirror": mirror,
           "flip_render": flip_render, "flip_collision": flip_coll,
           "votes": {"collision_up_down": [up, down], "render_up_down": [rup, rdown]},
           "brushes": nb, "prism_rejected": rejected, "bsp": info, "vis": getattr(B, "vis_stats", None), "stats": stats,
           "textured_pct": round(100.0 * stats["tris_textured"] / max(1, stats["tris"]), 2),
           "pk3": os.path.basename(out_pk3), "sha256": sha, "seconds": round(time.time() - t0, 1),
           "player_start": X(player["pos"]) if player else None, "offset_m": offset, "pack": pack,
           "mission_logic": logic_rep}
    if debug_ids:
        rep["debug_ids"] = {"%d,%d,%d" % k: v for k, v in debug_ids.items()}
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1, default=str)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("level")
    ap.add_argument("out")
    ap.add_argument("--scale", type=float, default=48.0)
    ap.add_argument("--mirror", action="store_true")
    ap.add_argument("--flip-render", dest="flip_render", action="store_const", const=True, default=None)
    ap.add_argument("--flip-collision", dest="flip_coll", action="store_const", const=True, default=None)
    ap.add_argument("--report")
    ap.add_argument("--vgmstream")
    ap.add_argument("--mohaa", help="the MOHAA install (basepath) - read for the alias bridge")
    a = ap.parse_args()
    r = convert(a.image, a.level, a.out, a.scale, a.mirror, a.flip_render, a.flip_coll, a.report,
                vgm=a.vgmstream, mohaa_base=a.mohaa)
    print(json.dumps({k: r[k] for k in ("map", "brushes", "prism_rejected", "textured_pct", "seconds", "sha256", "votes",
                                        "flip_render", "flip_collision", "pack")}, default=str))
