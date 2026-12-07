#!/usr/bin/env python3
"""gen_t1l1_ring.py - real 3D countryside under the Spearhead night drop (t1l1 parachute fall).

WHY. During the fall the only real geometry is the playable "island" (terrain + brush trees, x -7808..3648,
y -6784..8064, ground z -7196..-6528). Everything around it is the 3D-skybox miniature groundPortal_1_1.tik: one flat
painted plane at world z -6983, drawn through the portal sky. From drop height the island reads as a lit diorama with
stepped 512 u terrain-patch edges (and a ~140 u cliff) sitting on a flat dark picture.

WHAT. A heightfield countryside (rolling ground, wood masses taken from the painting's own dark woods, hill-shaded),
continuous with the island's terrain edge, textured with the HD painting (gen_groundportal_hd.py tiles) so the layout is
the original one. It lives IN THE SKY ROOM, as two script_models at the sky origin (7376 7376 7100), built in sky units:
the portal sky draws a sky-room point S = skyorigin + skybox_speed * W exactly where the world point W would be
(cg_view.c sky origin = skyorigin + speed * vieworg), so a mesh built at speed * W IS real 3D geometry at W for every
eye position - perspective and parallax are exact. Being sky content it is drawn behind every world surface: it can never
cover the island, never collides, never blocks AI or sight lines, and the server sends it only through the sky origin's
PVS (sv_snapshot.c portalsky -> RF_SKYENTITY); after t1l1_barn_crash.scr swaps to $second_sky_origin it is not drawn.
The retail plane stays as the fallback (every ring vertex is above it, so it is hidden by depth while the ring exists).

GRID. One 241 x 241 vertex grid in a warped (u, v) space: ~300 u cells over the island, ~2400 u at the far edge
(+-63840 = the retail plane's extent). 64 chunk surfaces of 31 x 31 verts (TIKI caps: 1000 verts / 2000 tris per
surface, 32 surfaces per model) -> two models. The texture is baked in the same warped space (2 x 2 quadrants of
2048 px), so texel density follows the grid: dense near, coarse far.

  python docs/tools/gen_t1l1_ring.py build [out.pk3]      (needs numpy, scipy, Pillow; reads the retail t1l1.bsp and
                                                           the HD tiles in the groundportal pak, both read-only)
"""
import io
import os
import struct
import sys
import zipfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
MAINMOD = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
sys.path.insert(0, os.path.join(MAINMOD, "_research", "nohat"))
sys.path.insert(0, HERE)
import gen_coop_sea as SEA  # noqa: E402  (SKD v5 / SKC v13 writers, the shipped coop_sea recipe)
import bsptrace  # noqa: E402

S = 0.01203                         # $world skybox_speed (maps/t1l1.scr)
SKYORG = (7376.0, 7376.0, 7100.0)   # $first_sky_origin
HALF = 63840.0                      # the retail plane: 1536 sky u / 0.01203 / 2
PLANE_Z = -6983.0                   # world z of the retail plane (7016 - 7100) / S
FLOOR_Z = PLANE_Z + 50.0            # every ring vertex stays this high: the plane is hidden by depth, never z-fights
CX, CY = -2000.0, 640.0             # warp centre = the island's middle
N = 240                             # grid cells per axis (8 chunks x 30)
CHUNK = 30
A_LIN = 0.42                        # warp: linear share (near cell ~ A_LIN * side / (N/2))
TEX = 2048                          # per quadrant
RES = 128.0                         # world raster for heights / woods / shading
BASE_Z = -6880.0
WOOD_H = 620.0
GAIN = 4
GP_PAK = os.environ.get("GP_PAK", r"H:\hzm_work\sh_drop\zzzzzzzzzz_coop_groundportal.pk3")
PAK_NAME = "zzzzzzzzzz_coop_t1l1ring.pk3"
STAMP = (2026, 12, 7, 0, 0, 0)
MODEL_DIR = "models/static/coop_t1l1_ring"
TEX_DIR = "textures/coop_t1l1_ring"
SHADER = "scripts/zz_coop_t1l1_ring.shader"


# ---------------------------------------------------------------- warp
def warp(u, c, lo, hi):
    """u in [-1, 1] -> world: monotone, dense at the centre c, exact ends lo / hi."""
    h = A_LIN * u + (1 - A_LIN) * u ** 5
    return np.where(u < 0, c + h * (c - lo), c + h * (hi - c))


def grid_xy(n):
    u = np.linspace(-1, 1, n)
    xs = warp(u, CX, -HALF, HALF)
    ys = warp(u, CY, -HALF, HALF)
    return xs, ys


# ---------------------------------------------------------------- inputs
def terrain():
    B = bsptrace.BSP.load("t1l1")

    def L(i):
        if B.ver <= 18 and i > 12:
            i += 1
        off, ln = struct.unpack_from("<ii", B.b, 12 + i * 8)
        return B.b[off:off + ln]
    tr = L(22)
    P = []
    for i in range(len(tr) // 388):        # cTerraPatch_t: x, y (signed char, << 6) at 36, iBaseHeight at 38, 9x9 heights last
        o = i * 388
        x, y = struct.unpack_from("<2b", tr, o + 36)
        base = struct.unpack_from("<h", tr, o + 38)[0]
        h = np.frombuffer(tr[o + 307:o + 388], np.uint8).astype(np.float32).reshape(9, 9)
        P.append((x * 64, y * 64, h * 2 + base))
    return P


def raster_terrain(P):
    """world raster (RES) over +-HALF: terrain z where a patch covers the cell, nan elsewhere. Row 0 = +y."""
    n = int(2 * HALF / RES)
    z = np.full((n, n), np.nan, np.float32)
    for (px, py, h) in P:
        for j in range(4):                  # 512 u patch = 4 raster cells of 128
            for i in range(4):
                gx, gy = px + (i + 0.5) * RES, py + (j + 0.5) * RES
                fx, fy = (gx - px) / 64.0, (gy - py) / 64.0
                ix, iy = min(int(fx), 7), min(int(fy), 7)
                tx, ty = fx - ix, fy - iy
                # heightmap index [y][x] (row = y)
                v = (h[iy, ix] * (1 - tx) * (1 - ty) + h[iy, ix + 1] * tx * (1 - ty) +
                     h[iy + 1, ix] * (1 - tx) * ty + h[iy + 1, ix + 1] * tx * ty)
                c, r = int((gx + HALF) // RES), int((HALF - gy) // RES)
                z[r, c] = v
    return z


def painting():
    """HD painting (gain 4) as two mosaics: centre (+-21280) and outer (+-63840)."""
    z = zipfile.ZipFile(GP_PAK)

    def tile(n):
        return Image.open(io.BytesIO(z.read("textures/coop_groundportal/%s.jpg" % n))).convert("RGB")
    T = 2048
    cen = Image.new("RGB", (3 * T, 3 * T))
    for k, c in enumerate("abcdefghi"):
        cen.paste(tile("t1l1_center_" + c), ((k % 3) * T, (k // 3) * T))
    out = Image.new("RGB", (3 * T, 3 * T))
    for k, c in enumerate("abcdefghi"):
        out.paste(cen.resize((T, T), Image.LANCZOS) if c == "e" else tile("t1l1_" + c), ((k % 3) * T, (k // 3) * T))
    return np.asarray(cen), np.asarray(out.resize((3072, 3072), Image.LANCZOS))


def sample_painting(cen, out, x, y):
    from scipy.ndimage import map_coordinates
    res = np.zeros(x.shape + (3,), np.float32)
    inc = (np.abs(x) < 21280) & (np.abs(y) < 21280)
    for img, half, m in ((out, HALF, ~inc), (cen, 21280.0, inc)):
        if not m.any():
            continue
        n = img.shape[0]
        col = (x[m] + half) / (2 * half) * n - 0.5
        row = (half - y[m]) / (2 * half) * n - 0.5
        for c in range(3):
            res[m, c] = map_coordinates(img[:, :, c].astype(np.float32), [row, col], order=1, mode="nearest")
    return res


# ---------------------------------------------------------------- heights
def heights(tz, cen, out):
    from scipy.ndimage import distance_transform_edt, gaussian_filter, binary_opening, binary_dilation
    n = tz.shape[0]
    xs = -HALF + (np.arange(n) + 0.5) * RES
    ys = HALF - (np.arange(n) + 0.5) * RES
    gx, gy = np.meshgrid(xs, ys)
    have = ~np.isnan(tz)
    # island edge carried outward: nearest terrain z, blended to the rolling base over ~3000 u
    d, (ii, jj) = distance_transform_edt(~have, return_indices=True)
    near = tz[ii, jj]
    rng = np.random.default_rng(1944)
    roll = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), 18)
    roll = roll / max(1e-6, roll.std()) * 110.0
    far = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), 60)
    roll += far / max(1e-6, far.std()) * 220.0
    base = BASE_Z + roll
    w = np.clip(d * RES / 3000.0, 0, 1)
    w = w * w * (3 - 2 * w)
    ground = np.where(have, tz, near * (1 - w) + base * w)
    # woods: the painting's dark masses (thin hedge lines and the river removed by an opening), kept off the island
    p = sample_painting(cen, out, gx, gy).mean(axis=2)
    pl = gaussian_filter(p, 1.5)
    thr = np.percentile(pl[~have], 32)
    wood = binary_opening(pl < thr, iterations=2)
    keep_off = binary_dilation(have, iterations=int(900 / RES))
    wood &= ~keep_off
    canopy = gaussian_filter(wood.astype(np.float32), 1.6)
    crown = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), 1.2)
    crown = crown / max(1e-6, crown.std())
    wz = WOOD_H * np.clip(canopy * 1.6, 0, 1) * (1 + 0.18 * crown)
    z = np.maximum(ground + np.maximum(wz, 0), FLOOR_Z)
    return z.astype(np.float32), wood, have


def shade(z):
    """moonlit hill-shade, 1.0 on flat ground: lets the wood masses and rolls read as 3D from the air."""
    gy, gx = np.gradient(z, RES)
    gy = -gy                                   # row 0 = +y
    nrm = np.dstack([-gx, -gy, np.ones_like(z)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    L = np.array([-0.45, 0.35, 0.82])
    L /= np.linalg.norm(L)
    d = (nrm * L).sum(axis=2) / L[2]
    return np.clip(0.55 + 0.45 * d, 0.35, 1.25).astype(np.float32)


def sample_raster(r, x, y):
    from scipy.ndimage import map_coordinates
    col = (x + HALF) / RES - 0.5
    row = (HALF - y) / RES - 0.5
    return map_coordinates(r, [row, col], order=1, mode="nearest")


# ---------------------------------------------------------------- texture (warped space)
def bake(cen, out, sh):
    quads = {}
    for qy in range(2):
        for qx in range(2):
            t = np.arange(TEX) / (TEX - 1)              # first / last texel centre ON the quadrant edge (seamless)
            u = (qx + t) - 1.0
            v = 1.0 - (qy + t)
            X = warp(u, CX, -HALF, HALF)
            Y = warp(v, CY, -HALF, HALF)
            gx, gy = np.meshgrid(X, Y)
            col = sample_painting(cen, out, gx, gy) * sample_raster(sh, gx, gy)[:, :, None]
            quads[(qx, qy)] = np.clip(np.round(col), 0, 255).astype(np.uint8)
    return quads


# ---------------------------------------------------------------- mesh
def build_models(z):
    xs, ys = grid_xy(N + 1)                     # ys from -HALF..+HALF; v = +1 is +y
    gx, gy = np.meshgrid(xs, ys[::-1])          # row 0 = +y
    gz = sample_raster(z, gx, gy)
    surfaces = []
    for cj in range(N // CHUNK):
        for ci in range(N // CHUNK):
            qx, qy = ci * CHUNK // (N // 2), cj * CHUNK // (N // 2)
            svl = []
            for j in range(cj * CHUNK, cj * CHUNK + CHUNK + 1):
                for i in range(ci * CHUNK, ci * CHUNK + CHUNK + 1):
                    # texture coords in the quadrant: grid index -> [0, 1] across N/2 cells, half-texel inset
                    tu = (i - qx * N // 2) / (N / 2)
                    tv = (j - qy * N // 2) / (N / 2)
                    su = (0.5 + tu * (TEX - 1)) / TEX
                    sv = (0.5 + tv * (TEX - 1)) / TEX
                    off = (S * float(gx[j, i]),
                           S * float(gy[j, i]),
                           S * float(gz[j, i]))
                    svl.append(((0.0, 0.0, 1.0), (su, sv), off))
            tris = bytearray()
            c = CHUNK + 1
            for j in range(CHUNK):
                for i in range(CHUNK):
                    a, b, d, e = j * c + i, j * c + i + 1, (j + 1) * c + i, (j + 1) * c + i + 1
                    tris += struct.pack("<3i", a, d, e) + struct.pack("<3i", a, e, b)
            surfaces.append(("ring_%d_%d" % (ci, cj), bytes(tris), svl, "coop_t1l1_ring_q%d%d" % (qx, qy)))
    return surfaces, gz


def tik_text(k, surfs):
    lines = "\n".join("\tsurface %s shader %s" % (s[0], s[3]) for s in surfs)
    return ("TIKI\n"
            "// GENERATED by docs/tools/gen_t1l1_ring.py - do not hand-edit. t1l1 drop countryside, part %d of 2.\n"
            "// Sky-room geometry in sky units (skybox_speed 0.01203): spawned at $first_sky_origin by maps/t1l1.scr.\n"
            "setup\n{\n\tscale 1.0\n\tpath %s\n\tskelmodel ring%d.skd\n%s\n}\n\n"
            "init\n{\n\tserver\n\t{\n\t\tclassname script_model\n\t\tnotsolid\n\t}\n}\n\n"
            "animations\n{\n\tidle ring%d.skc\n}\n") % (k, MODEL_DIR, k, lines, k)


def shader_text():
    out = ["// GENERATED by docs/tools/gen_t1l1_ring.py - do not edit by hand.",
           "// t1l1 drop countryside (sky-room mesh): HD painting + hill-shade baked at gain %d, drawn at 1/%d." % (GAIN, GAIN), ""]
    for qy in range(2):
        for qx in range(2):
            out += ["coop_t1l1_ring_q%d%d" % (qx, qy), "{", "\tnopicmip", "\tcull none",
                    "\t{", "\t\tclampmap %s/q%d%d.jpg" % (TEX_DIR, qx, qy),
                    "\t\trgbGen constant %.2f %.2f %.2f" % ((1.0 / GAIN,) * 3), "\t}", "}"]
    return ("\r\n".join(out) + "\r\n").encode("ascii")


def main(argv):
    out_pak = argv[1] if len(argv) > 1 else os.path.join(MAINMOD, PAK_NAME)
    P = terrain()
    tz = raster_terrain(P)
    cen, outer = painting()
    z, wood, have = heights(tz, cen, outer)
    sh = shade(z)
    surfs, gz = build_models(z)
    quads = bake(cen, outer, sh)
    ref_skd = open(os.path.join(MAINMOD, "models", "coop_helmets", "us_helmetfit.skd"), "rb").read()
    ref_skc = open(os.path.join(MAINMOD, "models", "coop_helmets", "us_helmetfit.skc"), "rb").read()
    bone = ref_skd[148:264]
    ft = SEA.selftest_skc_writer(ref_skc)
    members = []
    for k in (1, 2):
        part = surfs[(k - 1) * 32:k * 32]
        skd = SEA.build_skd("ring%d.skd" % k, [(s[0], s[1], s[2]) for s in part], bone, tail_from_ref=True)
        pts = np.array([v[2] for s in part for v in s[2]])
        bmin, bmax = pts.min(0) - 1, pts.max(0) + 1
        rad = float(np.linalg.norm(np.maximum(np.abs(bmin), np.abs(bmax))))
        skc = SEA.build_skc(ft, tuple(bmin), tuple(bmax), rad, SEA.CHANNELS,
                            [(0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)])
        members += [("%s/ring%d.skd" % (MODEL_DIR, k), skd), ("%s/ring%d.skc" % (MODEL_DIR, k), skc),
                    ("models/static/coop_t1l1_ring%d.tik" % k, tik_text(k, part).encode("ascii"))]
    for (qx, qy), img in quads.items():
        b = io.BytesIO()
        Image.fromarray(img).save(b, "JPEG", quality=93, subsampling=0, optimize=True)
        members.append(("%s/q%d%d.jpg" % (TEX_DIR, qx, qy), b.getvalue()))
    members.append((SHADER, shader_text()))
    tmp = out_pak + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as zf:
        for name, data in sorted(members):
            zi = zipfile.ZipInfo(name, STAMP)
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, data)
    os.replace(tmp, out_pak)
    print("wrote", out_pak, len(members), "members")
    print("verts %d tris %d; ring z %.0f..%.0f (plane %.0f); woods %.1f%% of the raster; near cell %.0f u, far %.0f u" % (
        sum(len(s[2]) for s in surfs), sum(len(s[1]) // 12 for s in surfs), gz.min(), gz.max(), PLANE_Z,
        100.0 * wood.mean(), np.diff(grid_xy(N + 1)[0]).min(), np.diff(grid_xy(N + 1)[0]).max()))
    # previews for QA
    prev = os.environ.get("RING_PREVIEW")
    if prev:
        q = np.vstack([np.hstack([quads[(0, 0)], quads[(1, 0)]]), np.hstack([quads[(0, 1)], quads[(1, 1)]])])
        Image.fromarray(np.clip(q.astype(np.float32) * 1.5, 0, 255).astype(np.uint8)).resize((2048, 2048)).save(
            os.path.join(prev, "ring_tex.png"))
        zz = (z - z.min()) / max(1.0, float(z.max() - z.min()))
        Image.fromarray((zz * 255).astype(np.uint8)).resize((1000, 1000)).save(os.path.join(prev, "ring_z.png"))


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] != "build":
        raise SystemExit(__doc__)
    main(sys.argv[1:])
