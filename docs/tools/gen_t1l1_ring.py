#!/usr/bin/env python3
"""gen_t1l1_ring.py - real 3D countryside under the Spearhead night drop (t1l1 parachute fall), round 3.

WHY. During the fall the only real geometry is the playable "island" (terrain + brush trees, x -7808..3648,
y -6784..8064). Everything around it was the 3D-skybox miniature groundPortal_1_1.tik: one flat painted plane. Round 2
draped the HD painting over a heightfield; scaled to world size the painting is a blurry stretched picture.

WHAT (round 3). The countryside is built like the real map: each field class is its own surface set wearing the SAME
stock textures the map's terrain uses, tiled at the map's own world scale (one repeat per 512 u, as the terrain patches'
texcoords) - so the HD packs that replace those paths apply automatically:
  grass   textures/wilderness/m3l3grass_1          (the island's 410 grass patches)
  plough  textures/TAnatural/furroughed_base       (4 furrow directions, from the painting's stripe orientation)
  woods   raised canopy, textures/TAnatural/nospritetreesundown crowns (the island's own tree-top sprite), 2 layers
  roads   strips of textures/wilderness/m3l3grass_bocroad_new along the painting's light lines
  hedges  ta_hedgerow cards (+ a top strip so they read from above) along the painting's thin dark lines
  wood edges  treeline_cntr cards (the island's own boundary wall texture, 1152 u tall)
The painting is used only to CLASSIFY (dark mass = woods, thin light line = road, thin dark line = hedge, oriented stripe
energy = plough) and for a soft macro shade (per-field tone + moonlit hill shade, x2 modulate, 1.0 near the island so
the join carries no colour step). A skirt runs to +-HALF and fades into the sky-room fog.

SKY ROOM. Two-plus script_models at $first_sky_origin built in sky units: the portal sky draws S = skyorigin +
skybox_speed * W exactly where world point W is, so the mesh IS real 3D geometry at world scale for every eye position.
Sky content is drawn behind every world surface: never covers the island, never collides, no AI / sight-line effect.

MESH. Quadtree of 16 x 16-cell chunks: 64 u cells (= the terrain's own vertex spacing, grid-aligned, so the vertices
along the island edge carry the terrain's exact heights) within ~1 chunk of the terrain edge, doubling outward to
4096 u cells. Chunks wholly inside the terrain are skipped (hidden by the island). Class boundaries are cut exactly
through each triangle (linear class weights -> convex pieces), so fields have clean edges, not cell stairs. Every chunk
carries a short skirt against LOD cracks. TIKI caps: 1000 verts / 2000 tris a surface, 32 surfaces a model.

  python docs/tools/gen_t1l1_ring.py build <out.pk3>     (numpy, scipy, Pillow, contourpy; reads the retail t1l1.bsp and
                                                          the HD painting tiles in the groundportal pak, both read-only)
  env: RING_PREVIEW=<dir> writes class / shade previews; RING_DAY=1 builds the TEST-ONLY daylight shader variant
"""
import io
import math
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
E = 65536.0                         # quadtree root half size (world u)
HALF = 63840.0                      # the retail plane / painting extent
PLANE_Z = -6983.0                   # world z of the retail plane
PLANE_DROP = 4.0                    # sky units the trees pak lowers the retail plane by (gen_t1l1_trees.py, same value)
FLOOR_Z = PLANE_Z - PLANE_DROP / S + 50.0   # = -7265: under every terrain height (-7184), so the ring follows the real
                                    # terrain to the hull walls (round 5 clamped to -6933: a void band under the NE edge)
RES = 128.0                         # classification / height raster
NR = int(2 * E / RES)               # 1024
BASE_Z = -6880.0
WOOD_H = 900.0                      # canopy top above ground
TREELINE_H = 1152.0                 # treeline_center cards on the island are 944..1152 tall
HEDGE_H = 248.0                     # ta_hedgerow cards on the island: 232..316, median 248
ROAD_W = 384.0
CARD_R = 34000.0                    # cards / roads only this far from the island centre (beyond: fogged out)
LEAF_MIN = 1024.0                   # finest chunk (16 cells of 64 u)
LEAF_MAX = 65536.0
CELLS = 8
TREELINE = os.environ.get("RING_TREELINE", "0") == "1"   # treeline_cntr card walls: off - read as billboards from the air
SKIRT = os.environ.get("RING_SKIRT", "0") == "1"   # LOD-crack skirts: off - from the air they draw as a bright lattice (round 3 test)
LOD_K = float(os.environ.get("RING_LOD_K", "0.35"))   # subdivide while the terrain edge is nearer than LOD_K x size
CX, CY = -2080.0, 640.0             # island centre
GP_PAK = os.environ.get("GP_PAK", r"H:\hzm_work\sh_drop\zzzzzzzzzz_coop_groundportal.pk3")
STAMP = (2026, 12, 7, 0, 0, 0)
MODEL_DIR = "models/static/coop_t1l1_ring"
TEX_DIR = "textures/coop_t1l1_ring"
SHADER = "scripts/zz_coop_t1l1_ring.shader"
DAY = os.environ.get("RING_DAY") == "1"
# horizon haze: the portal sky has no fog (GL1 never applies skybox_farplane), so the ring fades itself into the sky's
# horizon colour: alpha 0 inside HAZE_R0, 0.85 by HAZE_R1 (radial from the island), 1.0 within ~1000 u of the square edge
HAZE = os.environ.get("RING_HAZE", "1") == "1"
HAZE_R0, HAZE_R1 = 34000.0, 62000.0
HAZE_RGB = (0.86, 0.87, 0.89) if DAY else (0.025, 0.032, 0.062)   # night: sky just above the horizon (f2), /1.3 for the GL2 constant gain (f3)
# the island's river (canal_water / subpen_water_clear, z -7096) leaves the hull at both ends: carried out to the edge
RIVER = os.environ.get("RING_RIVER", "1") == "1"
# [t1l1seams 2026-12-20] the ring river met the island creek as a different stream: 1.5 x as wide and dull blue against the
# creek's teal (drop film, look-down stills). RING_RIVER_MATCH 1 (default): the west arm leaves at the creek's own width
# and the night tint is the creek's colour as filmed from the fall (ring river x (1.0, 1.2, 0.85)); 0 = shipped
RIVER_MATCH = os.environ.get("RING_RIVER_MATCH", "1") == "1"
APRON_RIVER = os.environ.get("RING_APRON", "1") == "1"
# [t1l1seams 2026-12-21, bug-13623] RING_HMFIX 1 (default): terrain() reads the 9x9 heights where the engine does
# (cTerraPatch_t: 52 header bytes + 2 x 63 variance nodes = offset 304, then 3 pad bytes). It read them at 307: every
# height sat 3 samples (192 u) further along its row, the last 3 of each patch were the pad bytes (= the patch's base
# height) - so the ring met the map's outline at the wrong heights and the island stand-in was sheared. Proof: at 304
# no vertex shared by two patches disagrees (4223 do at 307) and 70 % of the retail static trees stand within 8 u of
# the ground (28 % at 307). 0 = the old read (rebuilds the earlier paks byte for byte).
HMFIX = os.environ.get("RING_HMFIX", "1") == "1"
# [t1l1seams 2026-12-21, QA of the r6 film] RING_CREEK_CURVE 1 (default): the creek leaves its west end heading
# north-west (the end cap of the water brush faces 140 deg); the first channel ran due west from the end basin, so the
# river kinked 40 deg where the map's creek hands over, widened in the basin, and the ring river began to meander
# and widen within a few hundred units of the outline - "the join is the spot where the river changes character".
# Now the channel is a curve from the cap (CREEK_PATH_W, gen_t1l1_trees cuts its bed along it and fills the basin
# beside it to a bank, so the water keeps the creek's width), the ring river leaves the outline on the curve's
# heading, runs straight for 500 u and takes 5 k to reach its meander and its width. Dark bank tone carries on along
# both sides (terrain lightmap inside the outline, shade texture outside), fading out over BANK_FADE. 0 = as filmed r7
CURVE = HMFIX and APRON_RIVER and RIVER_MATCH and os.environ.get("RING_CREEK_CURVE", "1") == "1"
BANK_FADE = 1500.0
BANK_A = 0.26
# [t1l1seams 2026-12-21, film of r9 / t9: straight down over the join] RING_CREEK_GULLY 1 (default). The curve left
# from the middle of the WATER BRUSH's end, but the creek one sees is the bed between the bank model's walls ($creek,
# 10 Bezier patches): at the west end 140 u of bed heading 128.7 deg, cut off by the plane x -7099; at the east end
# 230 u of bed heading 52 deg, cut off by x 3220 (the east end is open too, not a pool). The channel was 1.8 x the
# visible water's width with an elbow at each end, flat grass for banks. Now: the paths leave the bed's own centre on
# its own heading (measured from the patches, tools/creek_model.py), the water is a smooth strip of the creek's
# visible width (gen_t1l1_trees), the terrain a gully under it with the bank tops carried on, the banks' dark tone
# hugs the water in the bank model's colour and is as dark past the outline. 0 = as filmed r9
GULLY = CURVE and os.environ.get("RING_CREEK_GULLY", "1") == "1"
GULLY_BANK_A = 0.62
GULLY_HW = ((80.0, 80.0), (118.0, 84.0))     # the water's half width at the creek's end and 350 u on (west, east)
# [same QA] RING_EDGEWOOD 1 (default): the map's own wood density carried across the outline. Where a wood of the map
# stands within EDGE_REACH of the outline, the bare outer terrain inside (gen_t1l1_trees.apron_spots) and the first
# EDGE_W u of the ring outside (trees() here) are planted at that wood's density, thinning outward into the
# countryside's own; a soft dark patch lies under each of those trees. 0 = as filmed r7 (single trees on pale grass on
# both sides: a pale belt that follows the outline)
EDGEWOOD = HMFIX and APRON_RIVER and os.environ.get("RING_EDGEWOOD", "1") == "1"
EDGE_SHADE = 0.20
EDGE_SPOTS = []                 # x, y of the edge trees of this build (shade patches)
EDGE_BLOCK = None               # raster mask: no edge tree here (the river)


def _bez(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        u = i / n
        a, b, c, d = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def _path_cross(path, x):
    """(y, dy per unit of |x|) where the path crosses x"""
    for a, b in zip(path, path[1:]):
        if (a[0] - x) * (b[0] - x) <= 0 and a[0] != b[0]:
            u = (x - a[0]) / (b[0] - a[0])
            return a[1] + u * (b[1] - a[1]), (b[1] - a[1]) / abs(b[0] - a[0])
    raise AssertionError(x)


# from the middle of the brush's end edge (-7157 6352)-(-6981 6562), on its normal, to 20 u past the outline
CREEK_PATH_W = (_bez((-7099.0, 6520.0), (-7243.0, 6700.0), (-7468.0, 6800.0), (-7700.0, 6848.0)) if GULLY else
                _bez((-7069.0, 6457.0), (-7268.0, 6624.0), (-7473.0, 6641.0), (-7700.0, 6680.0)))
CREEK_PATH_E = _bez((3220.0, 6748.0), (3312.0, 6866.0), (3465.0, 6949.0), (3620.0, 6990.0))
# west end with RING_APRON: the river starts on the terrain's outline, on the axis and at the width of the channel that
# gen_t1l1_trees.creek_cut cuts from the creek's end basin to there (it used to leave 230 u south of it, 310 u wide).
# East end the same: the trench turns north-east into a shallow basin that reaches the outline at y 6656..6848; the
# river used to leave 480 u south of it (y 6270, where the outline stands 56 u over the water), 680 u wide
RIVER_ENDS = (((((-7680.0, _path_cross(CREEK_PATH_W, -7680.0)[0]), -1, 280.0, _path_cross(CREEK_PATH_W, -7680.0)[1]) if CURVE else
               ((-7680.0, 6560.0), -1, 290.0) if HMFIX else ((-7680.0, 6520.0), -1, 250.0)) if APRON_RIVER and RIVER_MATCH else
               ((-7158.0, 6330.0), -1, 330.0 if RIVER_MATCH else 460.0)),
              (((3584.0, 6752.0), 1, 350.0) if HMFIX and APRON_RIVER and RIVER_MATCH else ((3196.0, 6270.0), 1, 680.0)))   # (water end, direction, width there)
if GULLY:
    RIVER_ENDS = (((-7680.0, _path_cross(CREEK_PATH_W, -7680.0)[0]), -1, 172.0, _path_cross(CREEK_PATH_W, -7680.0)[1]),
                  ((3584.0, _path_cross(CREEK_PATH_E, 3584.0)[0]), 1, 176.0, _path_cross(CREEK_PATH_E, 3584.0)[1]))
# [t1l1seams 2026-12-21, film r6] water colour at native brightness: the creek's brush reads 5 21 21 (of 255) from the
# fall at every height; a flat constant-colour surface reads 1.43 x its constant + (5 3 4) (ring river 0.022 0.080
# 0.068 -> 12 31 27, the static sheet 0.036 0.092 0.076 -> 18 37 32). Both now use the constant that lands on the creek
RIVER_LEVEL = HMFIX and APRON_RIVER and RIVER_MATCH
# [t1l1seams 2026-12-21, film of r9 / t9, west camera, native frames at 4500..2500] the creek's brush reads 3..6 / 19..21
# / 19..20 of 255; the sheet and the ring river (both 0.002 0.050 0.047) read 2 / 14 / 14 - they matched each other but
# stood 30 % under the creek (the "1.43 x" of the r6 note was wrong: a flat constant reads x 1.1 + 1.5 there). One
# tint for both that lands on the creek; straight down from 1500 u the creek reads 3 / 19 / 18, the old sheet 1 / 15 / 13
GULLY_TINT = (0.012, 0.070, 0.067)
RIVER_TINT = (0.55, 0.58, 0.61) if DAY else GULLY_TINT if GULLY else ((((0.002, 0.050, 0.047) if HMFIX else (0.022, 0.080, 0.068)) if APRON_RIVER else (0.060, 0.090, 0.085)) if RIVER_MATCH else (0.060, 0.075, 0.100))   # flat water (noise.tga drew as black grain, f3)
TREE_SPOTS = []                 # every tree of this build (QA tools)
LEAF_GRIDS = []                     # (x0, y0, size, gz) of every built leaf: river_mesh_z() reads the DRAWN ground

# night tint (rgbGen constant) per class, calibrated against the island's lightmapped terrain at its edge
TINT = {"grass": (0.30, 0.31, 0.36), "plough": (0.30, 0.30, 0.34), "canopy": (0.26, 0.28, 0.32),
        "road": (0.30, 0.30, 0.34), "hedge": (0.26, 0.28, 0.32), "treeline": (0.26, 0.28, 0.32)}
for _k, _v in list(TINT.items()):
    _f = os.environ.get("RING_TINT_" + _k.upper())
    if _f:
        TINT[_k] = tuple(float(t) for t in _f.split(","))
PLOUGH_DIRS = (0, 45, 90, 135)      # furrow direction (degrees from +x)
GROUND = ["grass"] + ["plough%d" % d for d in PLOUGH_DIRS]
GROUND_DEG = [0] + list(PLOUGH_DIRS)
TILE = 512.0                        # world u per texture repeat (the terrain patches' own scale)
# tiling texcoords: "baked" = written into the mesh (s/t from world x/y), the macro shade derived from them by a
# tcMod transform. "tcgen" (round 3) = tcGen vector on the stage: on these sky-room TIKI models the generated
# coordinates follow height contours (banding), see round 4 grid test. "mixed" = grass tcgen, plough baked (test only)
UVMODE = os.environ.get("RING_UV", "baked")
GRID = os.environ.get("RING_GRID") == "1"          # TEST ONLY: a numbered grid texture in place of grass / plough
RING_MODELS = 34                    # fixed: maps/t1l1.scr spawns coop_t1l1_ring1..34
HULL = os.environ.get("RING_HULL", "1") == "1"      # ring covers everything outside the skyportal hull (round 6)
CANOPY = os.environ.get("RING_CANOPY", "0") == "1"  # round-3 raised canopy sheet (drew as black blobs); off: 3D trees


def baked(k):
    return UVMODE == "baked" or (UVMODE == "mixed" and k > 0)


def tile_uv(x, y, deg):
    """s across / t along the furrow direction `deg`, one repeat per TILE world u (= tcvec without the sky scale)"""
    a = math.radians(deg)
    return ((math.sin(a) * x - math.cos(a) * y) / TILE, (math.cos(a) * x + math.sin(a) * y) / TILE)


def shade_from_tile(deg):
    """tcMod transform taking tile_uv back to shade_uv: x = T(sin s + cos t), y = T(-cos s + sin t)"""
    a = math.radians(deg)
    k = TILE / (2 * E)
    # s' = s*m00 + t*m10 + t0 ; t' = s*m01 + t*m11 + t1
    m00, m10 = k * math.sin(a), k * math.cos(a)
    m01, m11 = k * math.cos(a), -k * math.sin(a)
    return "tcMod transform %.8f %.8f %.8f %.8f 0.5 0.5" % (m00, m01, m10, m11)


# ---------------------------------------------------------------- raster helpers
def cell_xy():
    xs = -E + (np.arange(NR) + 0.5) * RES
    ys = E - (np.arange(NR) + 0.5) * RES
    return np.meshgrid(xs, ys)


def sample(r, x, y, order=1):
    from scipy.ndimage import map_coordinates
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    col = ((x + E) / RES - 0.5).ravel()
    row = ((E - y) / RES - 0.5).ravel()
    return map_coordinates(r, [row, col], order=order, mode="nearest").reshape(x.shape)


# ---------------------------------------------------------------- inputs
def terrain():
    B = bsptrace.BSP.load("t1l1")

    def L(i):
        if B.ver <= 18 and i > 12:
            i += 1
        off, ln = struct.unpack_from("<ii", B.b, 12 + i * 8)
        return B.b[off:off + ln]
    tr = L(22)
    hm = 304 if HMFIX else 307
    if HMFIX:
        import gen_t1l1_trees as GT
        if GT.APRON and GT.CREEK_CUT:      # the heights the coop map ships with (the creek channel on the outline)
            tr = GT.creek_cut_lump(tr, quiet=True)
    P = []
    for i in range(len(tr) // 388):        # cTerraPatch_t: x, y (signed char, << 6) at 36, iBaseHeight at 38, 9x9 heights at 304
        o = i * 388
        x, y = struct.unpack_from("<2b", tr, o + 36)
        base = struct.unpack_from("<h", tr, o + 38)[0]
        h = np.frombuffer(tr[o + hm:o + hm + 81], np.uint8).astype(np.float32).reshape(9, 9)
        P.append((x * 64, y * 64, h * 2 + base))
    return P


# [t1l1seams 2026-12-20] ISLAND PROXY. The playable hull is an hourglass: from the fall line every sight line to the
# far (south-west) block leaves the hull through a skyportal wall, so that block is never the real map - it is whatever
# the sky room draws at its place. That used to be bare grass at the terrain heights (no fields, no trees, flat tint)
# with two rectangular holes onto the retail painting 332 u below: the real map and its stand-in met along the wall
# silhouettes ("stitched together"). Now the ring's part under the island is built from the map itself: the terrain
# patches' own textures (grass / furrowed), the terrain LIGHTMAP as the shade (and carried ~1500 u out past the hull,
# so the countryside starts at the island's own brightness instead of a flat 1.0), and a tree at every static tree.
ISLAND = os.environ.get("RING_ISLAND", "1") == "1"   # 0 = the shipped ring11 island (bare grass, holes)
ISLAND_TREE_LOD = int(os.environ.get("RING_ISLAND_TREE_LOD", "2"))
ISLAND_LIGHT_LO, ISLAND_LIGHT_HI = 0.55, 1.7
ISLAND_FADE = 1500.0            # u past the terrain's edge over which its light hands over to the macro shade
ISLAND_GAIN = float(os.environ.get("RING_ISLAND_GAIN", "1.0"))   # proxy brightness against the real terrain (in-game match)
# [t1l1seams 2026-12-21, bug-13603] with the wood belt gone the film (west view, h 2500 and 1500, unlifted frames) still
# showed the terrain's outline as a colour step: the real apron (texture x lightmap) reads x1.22 / x1.21 / x1.47 (r g b)
# of the ring grass next to it (texture x TINT x shade 1.0) - the tints were picked by eye for the far countryside, the
# lightmap is bluer and brighter. RING_APRON 1 (default): the shade texture carries that gain on the terrain's footprint
# and hands back to the plain tints over APRON_FADE u (a gradient, no line). 0 = no gain
APRON = os.environ.get("RING_APRON", "1") == "1"
APRON_GAIN = tuple(float(v) for v in os.environ.get("RING_APRON_GAIN", "1.16,1.15,1.40" if HMFIX else "1.22,1.21,1.47").split(","))
APRON_FADE = float(os.environ.get("RING_APRON_FADE", "3000"))
_ISLAND_D = None                # distance from the terrain's footprint on the shade raster (u), set by island_light_hi
# broad light / dark blotches shared with the real terrain's outer lightmap (gen_t1l1_trees.apron_lightmap): the same
# world-space field on both sides, so the patches run across the outline and a small leftover step hides in them
APRON_NOISE_A = float(os.environ.get("RING_APRON_NOISE", "0.14"))
APRON_NOISE_FADE = 2500.0
_APN = None


def apron_noise(n=2048):
    global _APN
    if _APN is None:
        from scipy.ndimage import gaussian_filter
        a = gaussian_filter(np.random.default_rng(1948).standard_normal((n, n)).astype(np.float32), 5.5)
        _APN = np.clip(a / a.std(), -2.0, 2.0)
    return _APN


def apron_noise_at(x, y, n=2048):
    cell = 2 * E / n
    return float(apron_noise(n)[min(n - 1, max(0, int((E - y) // cell))), min(n - 1, max(0, int((x + E) // cell)))])


def terrain_meta():
    """per terrain patch: (x, y, shader name, lightmap scale, s, t, page)"""
    B = bsptrace.BSP.load("t1l1")

    def L(i):
        off, ln = struct.unpack_from("<ii", B.b, 12 + i * 8)
        return off, ln
    so, sl = L(0)
    names = [B.b[so + i * 140:so + i * 140 + 64].split(b"\0")[0].decode("latin-1") for i in range(sl // 140)]
    to, tl = L(22)
    out = []
    for i in range(tl // 388):
        o = to + i * 388
        _f, sc, ls, lt = struct.unpack_from("<4B", B.b, o)
        x, y = struct.unpack_from("<2b", B.b, o + 36)
        ish, page = struct.unpack_from("<HH", B.b, o + 40)
        out.append((x * 64, y * 64, names[ish], sc, ls, lt, page))
    return out, B.b[L(2)[0]:L(2)[0] + L(2)[1]]


def island_classes(cls, have):
    """the island's own furrowed terrain patches as plough (the proxy wears the map's field plots)"""
    meta, _lm = terrain_meta()
    cls = cls.copy()
    n = 0
    for (px, py, name, _sc, _s, _t, _pg) in meta:
        if "furrough" not in name.lower():
            continue
        r0, c0 = int((E - (py + 512)) // RES), int((px + E) // RES)
        sub = have[r0:r0 + 4, c0:c0 + 4]
        cls[r0:r0 + 4, c0:c0 + 4] = np.where(sub, 1, cls[r0:r0 + 4, c0:c0 + 4])
        n += 1
    print("  island: %d furrowed terrain patches -> plough" % n)
    return cls


_COOP_BSP = None


def coop_bsp():
    """the coop map as shipped (gen_t1l1_trees.patch_bsp on the retail bsp): bytes"""
    global _COOP_BSP
    if _COOP_BSP is None:
        import gen_t1l1_trees as GT
        _COOP_BSP = GT.patch_bsp(GT.pak_read("maps/%s.bsp" % GT.MAP), for_ring=True)[0]
    return _COOP_BSP


def island_light_hi(have, n=2048):
    """the terrain's lightmap as the coop map draws it (the past-hull fill of gen_t1l1_trees included), as an RGB ratio
    against the hull-rim mean (the level the ring's tints stand for), on the shade texture's raster (n x n, 64 u).
    -> (ratio (n, n, 3), g (n, n)): g = 1 on the terrain's footprint, falling to 0 by ISLAND_FADE u outside it, where
    the ratio is the nearest footprint cell's (smoothed)."""
    from scipy.ndimage import distance_transform_edt, binary_erosion, gaussian_filter
    import gen_t1l1_trees as GT
    b = coop_bsp()
    L = GT.lumps_of(b)
    lm = np.frombuffer(b[L[2][0]:L[2][0] + L[2][1]], np.uint8).reshape(-1, 128, 128, 3).astype(np.float64)
    cell = 2 * E / n
    acc = np.zeros((n, n, 3), np.float64)
    cnt = np.zeros((n, n), np.float64)
    tro, trl = L[22]
    for i in range(trl // 388):
        o = tro + i * 388
        _f, sc, ls, lt = struct.unpack_from("<4B", b, o)
        x, y = struct.unpack_from("<2b", b, o + 36)
        page = struct.unpack_from("<H", b, o + 42)[0]
        m, step = sc * 8 + 1, 64.0 / sc
        wx = x * 64 + np.arange(m) * step
        wy = y * 64 + np.arange(m) * step
        # a texel stands for the square around it: spread it over the cells it touches (2 x 2 samples)
        for dx in (-0.25, 0.25):
            for dy in (-0.25, 0.25):
                c = np.clip(((wx + dx * step + E) // cell).astype(int), 0, n - 1)
                r = np.clip(((E - (wy + dy * step)) // cell).astype(int), 0, n - 1)
                rr, cc = np.meshgrid(r, c, indexing="ij")
                np.add.at(acc, (rr, cc), lm[page, lt:lt + m, ls:ls + m])
                np.add.at(cnt, (rr, cc), 1.0)
    tf = cnt > 0
    mean = np.zeros((n, n, 3))
    mean[tf] = acc[tf] / cnt[tf][:, None]
    k = n // NR
    hv = np.kron(have, np.ones((k, k), bool)).astype(bool)
    rim = tf & binary_erosion(hv, iterations=k) & ~binary_erosion(hv, iterations=5 * k)   # 128..640 u inside the hull
    ref = mean[rim].mean(axis=0)
    d, (ii, jj) = distance_transform_edt(~tf, return_indices=True)
    # clamped: the x2 shade stage is not fogged (tr_shade.c calls DST_COLOR/SRC_COLOR unfoggable), so at full fog the
    # ring reads fog x 2 x shade - a lamp-lit patch at 2.1 would stand a faint ghost in the fog past the farplane
    full = np.clip(mean[ii, jj] / ref, ISLAND_LIGHT_LO, ISLAND_LIGHT_HI)
    sm = np.dstack([gaussian_filter(full[..., q], 4.0) for q in range(3)])
    ratio = np.where(tf[..., None], full, sm)
    g = np.clip(1.0 - d * cell / ISLAND_FADE, 0, 1)
    g = g * g * (3 - 2 * g)
    global _ISLAND_D
    _ISLAND_D = d * cell
    print("  island light: %d cells of %.0f u on the terrain, hull-rim mean rgb %s, ratio pct 5/50/95 %s" % (
        int(tf.sum()), cell, ref.round(1), np.percentile(full[tf].mean(axis=1), [5, 50, 95]).round(2)))
    return ratio, g


def hull_mask():
    """the playable hull: the inside of the map's textures/common/skyportal walls (x/y). The terrain runs on past those
    walls, but nothing of the world is drawn outside them - so the ring has to cover everything outside the HULL, not
    outside the terrain (round 5 left a void band there: the black 'island flanks' / north wall from the air).
    Walls are rasterised as 2-cell lines (closes the few-unit seams between wall faces) and the hull is flood-filled
    from the island centre."""
    from scipy.ndimage import label
    from PIL import ImageDraw
    B = bsptrace.BSP.load("t1l1")

    def L(i):
        off, ln = struct.unpack_from("<ii", B.b, 12 + i * 8)
        return B.b[off:off + ln]
    shd, srf, vtx = L(0), L(3), L(4)
    names = [shd[i * 140:i * 140 + 64].split(b"\0")[0].decode("latin-1") for i in range(len(shd) // 140)]
    im = Image.new("L", (NR, NR), 0)
    dr = ImageDraw.Draw(im)
    nwall = 0
    for i in range(len(srf) // 108):
        shn, _fog, _typ, fv, nv = struct.unpack_from("<5i", srf, i * 108)
        if "skyportal" not in names[shn].lower() or nv < 3:
            continue
        if abs(struct.unpack_from("<f", vtx, fv * 44 + 36)[0]) > 0.5:     # floor / ceiling
            continue
        ps = [struct.unpack_from("<2f", vtx, k * 44) for k in range(fv, fv + nv)]
        a = min(ps)
        z = max(ps, key=lambda q: (q[0] - a[0]) ** 2 + (q[1] - a[1]) ** 2)
        dr.line([((a[0] + E) / RES, (E - a[1]) / RES), ((z[0] + E) / RES, (E - z[1]) / RES)], fill=255, width=2)
        nwall += 1
    walls = np.array(im) > 0
    lab, _n = label(~walls)
    inside = lab == lab[int((E - CY) // RES), int((CX + E) // RES)]
    inside |= walls & np.roll(inside, 1, 0) | walls & np.roll(inside, -1, 0) | walls & np.roll(inside, 1, 1) | walls & np.roll(inside, -1, 1)
    print("  hull: %d skyportal walls, %.1f M u^2 inside" % (nwall, inside.sum() * RES * RES / 1e6))
    return inside


def terrain_vertex_dict(P):
    """exact terrain heights at the 64 u vertex lattice: {(ix, iy): z} with ix = (x + E) / 64"""
    d = {}
    for (px, py, h) in P:
        for j in range(9):
            for i in range(9):
                d[(int((px + E) // 64) + i, int((py + E) // 64) + j)] = float(h[j, i])
    return d


def raster_terrain(P):
    z = np.full((NR, NR), np.nan, np.float32)
    for (px, py, h) in P:
        for j in range(4):
            for i in range(4):
                gx, gy = px + (i + 0.5) * RES, py + (j + 0.5) * RES
                fx, fy = (gx - px) / 64.0, (gy - py) / 64.0
                ix, iy = min(int(fx), 7), min(int(fy), 7)
                tx, ty = fx - ix, fy - iy
                v = (h[iy, ix] * (1 - tx) * (1 - ty) + h[iy, ix + 1] * tx * (1 - ty) +
                     h[iy + 1, ix] * (1 - tx) * ty + h[iy + 1, ix + 1] * tx * ty)
                z[int((E - gy) // RES), int((gx + E) // RES)] = v
    return z


def painting():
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


def painting_raster(cen, out):
    """painting colour on the RES raster (outer mosaic everywhere; the centre mosaic inside +-21280)"""
    from scipy.ndimage import map_coordinates
    gx, gy = cell_xy()
    res = np.zeros((NR, NR, 3), np.float32)
    inc = (np.abs(gx) < 21280) & (np.abs(gy) < 21280)
    for img, half, m in ((out, HALF, ~inc), (cen, 21280.0, inc)):
        n = img.shape[0]
        col = (gx[m] + half) / (2 * half) * n - 0.5
        row = (half - gy[m]) / (2 * half) * n - 0.5
        for c in range(3):
            res[m, c] = map_coordinates(img[:, :, c].astype(np.float32), [row, col], order=1, mode="nearest")
    return res


# ---------------------------------------------------------------- classification
def stripes(out):
    """oriented stripe energy on the outer mosaic (41.6 u/px): band-pass + structure tensor -> score, gradient angle"""
    from scipy.ndimage import gaussian_filter, sobel, zoom
    lum = out.astype(np.float32).mean(axis=2)
    bp = gaussian_filter(lum, 0.8) - gaussian_filter(lum, 3.0)
    gx, gy = sobel(bp, 1), sobel(bp, 0)
    jxx, jyy, jxy = (gaussian_filter(a, 9.0) for a in (gx * gx, gy * gy, gx * gy))
    tr = jxx + jyy + 1e-6
    coh = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / tr
    energy = gaussian_filter(bp * bp, 5.0) / (gaussian_filter(lum, 5.0) ** 2 + 25.0)
    # to the RES raster (the mosaic spans +-HALF, the raster +-E)
    f = NR * HALF / E / out.shape[0]
    pad = int(round((NR - out.shape[0] * f) / 2))

    def rs(a):
        r = zoom(a, f, order=1)
        o = np.full((NR, NR), float(np.median(a)), np.float32)
        n = min(r.shape[0], NR - pad)
        o[pad:pad + n, pad:pad + n] = r[:n, :n]
        return o
    # image axes: col = +x, row = -y -> world gradient (gx, -gy)
    return rs(coh), rs(jxx - jyy), rs(-2 * jxy)


def thin(m):
    """Zhang-Suen skeleton"""
    m = m.astype(np.uint8).copy()
    while True:
        changed = False
        for step in (0, 1):
            P = np.pad(m, 1)
            p2, p3, p4, p5 = P[:-2, 1:-1], P[:-2, 2:], P[1:-1, 2:], P[2:, 2:]
            p6, p7, p8, p9 = P[2:, 1:-1], P[2:, :-2], P[1:-1, :-2], P[:-2, :-2]
            Bn = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
            seq = [p2, p3, p4, p5, p6, p7, p8, p9, p2]
            A = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.uint8) for i in range(8))
            if step == 0:
                c = (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
            else:
                c = (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
            d = (m == 1) & (Bn >= 2) & (Bn <= 6) & (A == 1) & c
            if d.any():
                m[d] = 0
                changed = True
        if not changed:
            return m.astype(bool)


def trace(sk):
    """skeleton pixels -> polylines of (row, col)"""
    pts = set(zip(*np.nonzero(sk)))
    nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

    def nbrs(p):
        return [(p[0] + a, p[1] + b) for a, b in nb if (p[0] + a, p[1] + b) in pts]
    deg = {p: len(nbrs(p)) for p in pts}
    used = set()
    lines = []
    starts = [p for p in pts if deg[p] != 2] + [p for p in pts if deg[p] == 2]
    for s in starts:
        for n0 in nbrs(s):
            e = (min(s, n0), max(s, n0))
            if e in used:
                continue
            line = [s, n0]
            used.add(e)
            cur, prev = n0, s
            while deg[cur] == 2:
                nx = [q for q in nbrs(cur) if q != prev and (min(cur, q), max(cur, q)) not in used]
                if not nx:
                    break
                prev, cur = cur, nx[0]
                used.add((min(prev, cur), max(prev, cur)))
                line.append(cur)
            lines.append(line)
    return lines


def rdp(pts, eps):
    if len(pts) < 3:
        return pts
    a, b = np.array(pts[0], float), np.array(pts[-1], float)
    ab = b - a
    L = np.hypot(*ab)
    P = np.array(pts, float)
    if L < 1e-9:
        d = np.hypot(*(P - a).T)
    else:
        d = np.abs(ab[0] * (P[:, 1] - a[1]) - ab[1] * (P[:, 0] - a[0])) / L
    i = int(np.argmax(d))
    if d[i] > eps:
        return rdp(pts[:i + 1], eps)[:-1] + rdp(pts[i:], eps)
    return [pts[0], pts[-1]]


def to_world(line):
    return [(-E + (c + 0.5) * RES, E - (r + 0.5) * RES) for (r, c) in line]


SEAM = os.environ.get("RING_SEAM", "1") == "1"     # round 9: hide the hull's square outline (belt + patches)
SEAM_OFF = float(os.environ.get("RING_SEAM_OFF", "128"))    # class clearance from the hull with SEAM
SEAM_W = float(os.environ.get("RING_SEAM_W", "1100"))       # mean wood-belt depth past the hull
SEAM_ZONE = 5000.0                                          # field patches this far out


def seam_dist(have):
    from scipy.ndimage import distance_transform_edt
    return distance_transform_edt(~have) * RES


# [t1l1seams 2026-12-20, bug-13603] filmed from the fall looking west (h 5500..700): the map's outer terrain is a bare,
# pale apron (retail never showed it) and the wood belt sat right on its edge - dark trees on a dark forest floor against
# pale grass, along the terrain's stair-stepped outline: "the map is stitched together". RING_PARK 1 (default): past
# the edge the ring starts as the apron's own grass (same texture, the apron's light) and the countryside fades IN -
# no ploughed field inside a noisy 250..900 u margin, forest floor shade and tree density ramping from single trees
# at the edge to the full wood by ~2400 u further out. 0 = the round-9 belt as shipped
PARK = os.environ.get("RING_PARK", "1") == "1"
PARK_D0 = 550.0                 # mean grass margin past the edge (x 0.45..1.65 along it)
PARK_D1 = 2400.0                # the ramp's length past the margin
PARK_TREES = 0.20 if os.environ.get("RING_APRON", "1") == "1" else 0.05     # share of the wood's trees kept at the edge (single trees on the grass)
_PARK = None


def park_ramp(have):
    """(ramp 0..1, margin mask): 0 on the island's edge -> 1 where the countryside is itself"""
    global _PARK
    if _PARK is None:
        from scipy.ndimage import gaussian_filter
        rng = np.random.default_rng(1944)
        d = seam_dist(have)
        n = gaussian_filter(rng.standard_normal((NR, NR)).astype(np.float32), 9)
        n /= max(1e-6, n.std())
        d0 = PARK_D0 * np.clip(1.0 + 0.6 * n, 0.45, 1.65)
        t = np.clip((d - d0) / PARK_D1, 0, 1)
        _PARK = ((t * t * (3 - 2 * t)).astype(np.float32), (d > 0) & (d < d0))
    return _PARK


def seam_belt(have):
    """a wood belt hugging the hull: depth wanders 0.3..2.2 x SEAM_W along the edge (two noise scales) with ~20%
    gaps where fields run to the edge, so the outline is lost in woods and never a constant-width frame"""
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(1909)
    d = seam_dist(have)
    n1 = gaussian_filter(rng.standard_normal((NR, NR)).astype(np.float32), 5)
    n2 = gaussian_filter(rng.standard_normal((NR, NR)).astype(np.float32), 14)
    n1 /= max(1e-6, n1.std())
    n2 /= max(1e-6, n2.std())
    w = SEAM_W * np.clip(1.0 + 0.35 * n1 + 0.45 * n2, 0.3, 2.2)
    gap = n2 < -0.85
    return (d > 0) & (d <= w) & ~gap


def seam_patches(have):
    """class map (1..4 plough, 0 none) of Voronoi field cells 1400..2800 u across within SEAM_ZONE of the hull;
    a third of the cells stay grass"""
    from scipy.spatial import cKDTree
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(1918)
    d = seam_dist(have)
    xs, ys = cell_xy()
    zone = (d > 0) & (d < SEAM_ZONE)
    pts = []
    step = 2000.0
    for j in range(int(2 * E / step)):
        for i in range(int(2 * E / step)):
            pts.append((-E + (i + rng.random()) * step, -E + (j + rng.random()) * step))
    pts = np.array(pts)
    kind = rng.choice([0, 1, 2, 3, 4], size=len(pts), p=[0.34, 0.165, 0.165, 0.165, 0.165])
    # a little warp so cell borders are not ruler-straight
    wx = gaussian_filter(rng.standard_normal((NR, NR)).astype(np.float32), 6) * 2500
    wy = gaussian_filter(rng.standard_normal((NR, NR)).astype(np.float32), 6) * 2500
    _, idx = cKDTree(pts).query(np.dstack([xs + wx, ys + wy]).reshape(-1, 2))
    out = kind[idx].reshape(NR, NR).astype(np.int8)
    return np.where(zone, out, 0)


def classify(tz, paint, out):
    from scipy.ndimage import (distance_transform_edt, gaussian_filter, binary_opening, binary_dilation,
                               grey_opening, grey_closing, label, binary_closing)
    have = ~np.isnan(tz)
    lum = gaussian_filter(paint.mean(axis=2), 0.7)
    # clearance from the island: round 6 kept 700 u of bare grass round the hull - from the air that strip drew the
    # map's square outline. SEAM (round 9): painting classes run to the hull, and a noisy wood belt sits on it
    off = ~binary_dilation(have, iterations=max(1, int((SEAM_OFF if SEAM else 700) / RES)))
    # woods: the painting's dark masses (as round 2)
    thr = np.percentile(lum[~have], 32)
    wood = binary_opening(lum < thr, iterations=2) & off
    wood = binary_closing(wood, iterations=1) & off
    if SEAM:
        wood |= seam_belt(have) & off
    # thin light lines = roads, thin dark lines = hedges
    top = lum - grey_opening(lum, size=(5, 5))
    bot = grey_closing(lum, size=(5, 5)) - lum
    score, a, b = stripes(out)
    # a striped (ploughed) field's own furrows answer both top-hats: no lines inside the stripe zones, and a line
    # must be a long connected run (furrow dashes are short)
    ss = gaussian_filter(score, 3.0)
    calm = ss < np.percentile(ss[off], 60)

    def long_runs(m, n):
        lab, k = label(m, structure=np.ones((3, 3)))
        if not k:
            return m
        sz = np.bincount(lab.ravel())
        keepl = sz >= n
        keepl[0] = False
        return keepl[lab]
    road = long_runs((top > np.percentile(top[off], 95.5)) & (lum > np.percentile(lum[off], 85)) & off & ~wood, 16)
    hedge = long_runs((bot > np.percentile(bot[off], 95)) & off & ~binary_dilation(wood, iterations=2) & ~road & calm, 30)
    # plough, per cell: oriented stripes (structure-tensor coherence, smoothed to field scale), cleaned to field-sized
    # regions; furrow direction from the smoothed tensor (gradient angle + 90)
    coh = gaussian_filter(score, 4.0)
    cut = float(os.environ.get("RING_PLOUGH_COH", "0.34"))
    print("  coherence pct 25/50/75/90 (fields):", np.percentile(coh[off & ~wood], [25, 50, 75, 90]).round(3))
    road = long_runs(road, 24)
    pl = binary_closing(binary_opening(coh > cut, iterations=3), iterations=2) & off & ~wood & ~binary_dilation(road, iterations=1)
    lab, k = label(pl)
    if k:
        sz = np.bincount(lab.ravel())
        okl = sz >= 300
        okl[0] = False
        pl = okl[lab]
    g = 0.5 * np.degrees(np.arctan2(gaussian_filter(b, 6.0), gaussian_filter(a, 6.0)))
    fur = (g + 90.0) % 180.0
    cls = np.where(pl, 1 + (np.round(fur / 45.0).astype(int) % 4), 0).astype(np.int8)
    if SEAM:
        # irregular field patches over the seam zone: random-direction ploughs in Voronoi cells (field-sized), so
        # field boundaries - and the tree rows trees() plants along them - run across the edge, not along it
        sp = seam_patches(have)
        free = off & ~wood & ~binary_dilation(road, iterations=1) & (cls == 0) & (sp > 0)
        cls = np.where(free, sp, cls).astype(np.int8)
    if PARK:
        cls = np.where(park_ramp(have)[1], 0, cls).astype(np.int8)
       # furrow glints inside a ploughed field are not roads
    return wood, road, hedge, cls, have, lum


# ---------------------------------------------------------------- heights + shade
def heights(tz, wood):
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    have = ~np.isnan(tz)
    d, (ii, jj) = distance_transform_edt(~have, return_indices=True)
    near = tz[ii, jj]
    rng = np.random.default_rng(1944)
    roll = gaussian_filter(rng.standard_normal((NR, NR)).astype(np.float32), 18)
    roll = roll / max(1e-6, roll.std()) * 110.0
    far = gaussian_filter(rng.standard_normal((NR, NR)).astype(np.float32), 60)
    roll += far / max(1e-6, far.std()) * 220.0
    w = np.clip(d * RES / 3000.0, 0, 1)
    w = w * w * (3 - 2 * w)
    ground = np.where(have, tz, near * (1 - w) + (BASE_Z + roll) * w)
    ground = np.maximum(ground, FLOOR_Z).astype(np.float32)
    crown = gaussian_filter(rng.standard_normal((NR, NR)).astype(np.float32), 1.0)
    canopy = (WOOD_H * (1.0 + 0.22 * crown / max(1e-6, crown.std()))).astype(np.float32)
    return ground, canopy, d * RES


def river_lines():
    """centrelines (world x/y, step 256) + widths: straight out of the water end, meander growing over 4 k"""
    rng = np.random.default_rng(1945)
    out = []
    for end in RIVER_ENDS:
        (x0, y0), sgn, w0 = end[:3]
        slope = end[3] if len(end) > 3 else 0.0         # the channel's heading where it meets the outline
        ph = rng.uniform(0, 2 * math.pi, 4)
        ph4 = rng.uniform(0, 2 * math.pi)
        pts, wid = [], []
        sd = 0.0
        while abs(x0 + sgn * sd) <= E + 600:
            amp = min(1.0, max(0.0, sd - 500.0) / 5000.0) if CURVE else min(1.0, sd / 4000.0)
            amp = amp * amp * (3 - 2 * amp)
            # f3 QA: a 600 u / 1.9 k wiggle read as a cartoon snake -> 220 u, plus an incommensurate 3.1 k term
            y = y0 + amp * (1400 * math.sin(sd / 5200 + ph[0]) + 220 * math.sin(sd / 1900 + ph[1])
                            + 2600 * math.sin(sd / 17000 + ph[2]) + 500 * math.sin(sd / 3100 + ph4)
                            - 1400 * math.sin(ph[0]) - 220 * math.sin(ph[1]) - 2600 * math.sin(ph[2])
                            - 500 * math.sin(ph4))
            if slope:                                    # the heading eases to due west over 2.5 k (integral of 1 - smoothstep)
                th = min(1.0, sd / 2500.0)
                y += slope * 2500.0 * (th - th ** 3 + th ** 4 / 2.0)
            pts.append((x0 + sgn * sd, y))
            t = min(1.0, max(0.0, sd - 700.0) / 5000.0) if CURVE else min(1.0, sd / 3000.0)
            wid.append(w0 + (540.0 - w0) * t + 110.0 * math.sin(sd / 7000 + ph[3]) * t)
            sd += 256.0
        out.append((x0, pts, wid))
    return out


def river_raster(rl):
    """distance (world u) from the nearest river centreline, the river's half width there, and its water z"""
    from PIL import ImageDraw
    from scipy.ndimage import distance_transform_edt
    im = Image.new("I", (NR, NR), 0)
    dr = ImageDraw.Draw(im)
    halfw = {}
    k = 1
    for x0, pts, wid in rl:
        for (a, b), w in zip(zip(pts, pts[1:]), wid):
            ca = ((a[0] + E) / RES, (E - a[1]) / RES)
            cb = ((b[0] + E) / RES, (E - b[1]) / RES)
            dr.line([ca, cb], fill=k)
            halfw[k] = (w / 2.0, x0, math.hypot(b[0] - x0, 0.0))
            k += 1
    lab = np.asarray(im)
    d, (ii, jj) = distance_transform_edt(lab == 0, return_indices=True)
    near = lab[ii, jj]
    hw = np.vectorize(lambda q: halfw.get(int(q), (300.0, 0, 0))[0])(near).astype(np.float32)
    xs = -E + (np.arange(NR) + 0.5) * RES
    x0s = np.vectorize(lambda q: halfw.get(int(q), (0, 0.0, 0))[1])(near)
    zr = np.maximum(-7096.0 - 0.002 * np.abs(xs[None, :] - x0s), -7230.0).astype(np.float32)
    return (d * RES).astype(np.float32), hw, zr


def river_classes(rl, wood, road, hedge, have):
    """no woods / roads / hedges on the water; patchy bank woods (a gallery forest) 0.45..1.6 k out"""
    from scipy.ndimage import gaussian_filter
    d, hw, zr = river_raster(rl)
    rng = np.random.default_rng(1946)
    n = gaussian_filter(rng.standard_normal((NR, NR)).astype(np.float32), 5)
    n /= max(1e-6, n.std())
    wet = (d < hw + 260.0) & ~have
    bank = (d > hw + 450.0) & (d < hw + 1600.0) & (n > 0.1) & ~have
    return wood & ~wet | bank, road & ~wet, hedge & ~wet, (d, hw, zr)


def river_carve(ground, rr, have):
    """a shallow valley: ground never above the water + 8 + a 500 u bank rising over 2.4 k"""
    d, hw, zr = rr
    t = np.clip((d - hw) / 2400.0, 0, 1)
    bank = t * t * (3 - 2 * t) * 500.0
    cap = zr + 8.0 + bank
    if RIVER_LEVEL:
        # the bed 28 u under the water, so the water mesh can lie AT the creek's level (river_surfs): it used to ride
        # 38 u over it on the capped ground, and from the fall the ring's grass showed as a pale line under its raised
        # end where it met the creek on the outline (film r6)
        t2 = np.clip((d - hw - (64.0 if GULLY else 0.0)) / 96.0, 0, 1)
        cap = zr - 28.0 + 36.0 * t2 * t2 * (3 - 2 * t2) + bank
    return np.where(~have & (d < hw + 2400.0), np.minimum(ground, cap), ground).astype(np.float32)


def river_mesh_z(x, y):
    """height of the DRAWN ground mesh at x, y (the leaf grid's own triangle, diagonal (j,i)-(j+1,i+1))"""
    for x0, y0, s, gz in LEAF_GRIDS:
        if x0 <= x < x0 + s and y0 <= y < y0 + s:
            c = s / CELLS
            i = min(CELLS - 1, int((x - x0) / c))
            j = min(CELLS - 1, int((y - y0) / c))
            u, v = (x - x0) / c - i, (y - y0) / c - j
            z00, z10, z11, z01 = gz[j][i], gz[j][i + 1], gz[j + 1][i + 1], gz[j + 1][i]
            if u >= v:
                return float(z00 + u * (z10 - z00) + v * (z11 - z10))
            return float(z00 + v * (z01 - z00) + u * (z11 - z01))
    return None


def river_surfs(rl):
    sf = Surf("coop_t1l1_cs_river")
    for x0, pts, wid in rl:
        line = resample(pts, 256.0)
        ws = np.interp(np.arange(len(line)), np.linspace(0, len(line) - 1, len(wid)), wid)
        for k in range(len(line) - 1):
            a, b = line[k], line[k + 1]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 1e-3:
                continue
            q = []
            for (px, py), w in ((a, ws[k]), (b, ws[k + 1])):
                nx, ny = -(b[1] - a[1]) / L * w / 2, (b[0] - a[0]) / L * w / 2
                q.append(((px - nx, py - ny), (px + nx, py + ny)))
            corners = [q[0][0], q[1][0], q[1][1], q[0][1]]
            zs = [river_mesh_z(*c) for c in corners]
            if any(z is None for z in zs):
                continue
            if RIVER_LEVEL:
                # at the water's own level (2 u over, like the creek sheets); further out, where the leaves are too
                # coarse to hold the carved bed, never less than 30 u over the drawn ground. The first 300 u from the
                # outline are level whatever the banks there do (the ring's ground hides what lies under them)
                wz = [max(-7096.0 - 0.002 * abs(c[0] - x0), -7230.0) + 2.0 for c in corners]
                zs = [w if abs(c[0] - x0) < 300.0 else max(w, z + 30.0) for c, z, w in zip(corners, zs, wz)]
            else:
                zs = [z + 30.0 for z in zs]
            sf.poly([(S * c[0], S * c[1], S * z) for c, z in zip(corners, zs)], [shade_uv(*c) for c in corners])
    return [sf] if sf.t else []


def haze_alpha():
    """horizon haze alpha in the shade texture's layout (row 0 = +E y, col 0 = -E x)"""
    xs = -E + (np.arange(NR) + 0.5) * RES
    X, Y = np.meshgrid(xs, -xs)
    r = np.hypot(X - CX, Y - CY)
    t = np.clip((r - HAZE_R0) / (HAZE_R1 - HAZE_R0), 0, 1)
    a1 = 0.85 * t * t * (3 - 2 * t)
    e = E - np.maximum(np.abs(X), np.abs(Y))
    t2 = np.clip((6000.0 - e) / 5000.0, 0, 1)
    a2 = t2 * t2 * (3 - 2 * t2)
    return np.maximum(a1, a2).astype(np.float32)


def shade_map(ground, lum, cls, wood, dist, park=None):
    """x2-modulate macro shade, 0.5 = 1.0: moonlit hill shade x per-field tone; exactly 1.0 within 1500 u of the island"""
    from scipy.ndimage import gaussian_filter
    gy, gx = np.gradient(ground, RES)
    gy = -gy
    nrm = np.dstack([-gx, -gy, np.ones_like(ground)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    Lv = np.array([-0.45, 0.35, 0.82])
    Lv /= np.linalg.norm(Lv)
    hs = np.clip((nrm * Lv).sum(axis=2) / Lv[2], 0.6, 1.25)
    tone = np.ones_like(ground)
    key = np.where(wood, 9, cls)
    for k in np.unique(key):
        m = key == k
        mu = float(np.median(lum[m])) + 1e-3
        tone[m] = np.clip(lum[m] / mu, 0.55, 1.5)
    tone = gaussian_filter(tone, 1.5)
    f = np.clip((dist - 1500.0) / 4000.0, 0, 1)
    val = 1.0 + (hs * tone - 1.0) * f
    if TREES:
        # forest floor: the gaps between the 3D crowns read as shade, not lawn (round 4)
        wf = np.clip(gaussian_filter(wood.astype(np.float32), 1.2), 0, 1)
        if park is not None:
            wf = wf * park
        val *= 1.0 - 0.42 * wf
    return np.clip(val * 0.5, 0, 1)


# ---------------------------------------------------------------- mesh building
class Surf:
    def __init__(s, shader):
        s.shader = shader
        s.v = {}
        s.vl = []
        s.t = []

    def vid(s, p, uv):
        k = (round(p[0], 1), round(p[1], 1), round(p[2], 1), round(uv[0], 5), round(uv[1], 5))
        i = s.v.get(k)
        if i is None:
            i = s.v[k] = len(s.vl)
            s.vl.append((p, uv))
        return i

    def poly(s, pts, uvs):
        ids = [s.vid(p, u) for p, u in zip(pts, uvs)]
        for k in range(1, len(ids) - 1):
            if len({ids[0], ids[k], ids[k + 1]}) == 3:
                s.t.append((ids[0], ids[k + 1], ids[k]))     # clockwise from above = front-facing (round-2 winding)


def shade_uv(x, y):
    return ((x + E) / (2 * E), (E - y) / (2 * E))


def clip(poly, g):
    """Sutherland-Hodgman: poly = list of (x, y, w-vector); keep g(w) >= 0 (g linear in w)"""
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ga, gb = g(a[2]), g(b[2])
        if ga >= 0:
            out.append(a)
        if (ga >= 0) != (gb >= 0):
            t = ga / (ga - gb)
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2])))
    return out


STITCH = os.environ.get("RING_STITCH", "1") == "1"   # 0 = the shipped ring11 mesh (cracks + stair-step field borders)
STITCH_SIG = float(os.environ.get("RING_STITCH_SIG", "0.9"))   # class-weight blur, in cells of the leaf


def stitch_leaves(lv, attrs):
    """coarse to fine: a border vertex lying on the edge of a COARSER leaf takes that edge's linear interpolation
    (all attributes: class weights, height, canopy). The coarsest touching leaf wins, and it is final by then, so
    three-leaf corners agree. Returns the number of vertices changed."""
    order = sorted(range(len(lv)), key=lambda i: -lv[i][2])
    eps = 1e-6
    nfix = 0

    def edge_val(i, x, y):
        x0, y0, s = lv[i]
        c = s / CELLS
        u, v = (x - x0) / c, (y - y0) / c
        A = attrs[i]
        if abs(u) < eps or abs(u - CELLS) < eps:
            iu = 0 if abs(u) < eps else CELLS
            j = min(CELLS - 1, max(0, int(math.floor(v + eps))))
            f = v - j
            return A[j, iu] * (1 - f) + A[j + 1, iu] * f
        jv = 0 if abs(v) < eps else CELLS
        k = min(CELLS - 1, max(0, int(math.floor(u + eps))))
        f = u - k
        return A[jv, k] * (1 - f) + A[jv, k + 1] * f
    for n, i in enumerate(order):
        x0, y0, s = lv[i]
        coarser = [j for j in order[:n] if lv[j][2] > s + eps and
                   lv[j][0] - eps <= x0 + s and x0 <= lv[j][0] + lv[j][2] + eps and
                   lv[j][1] - eps <= y0 + s and y0 <= lv[j][1] + lv[j][2] + eps]
        if not coarser:
            continue
        c = s / CELLS
        for jj in range(CELLS + 1):
            for ii in range(CELLS + 1):
                if 0 < jj < CELLS and 0 < ii < CELLS:
                    continue
                x, y = x0 + ii * c, y0 + jj * c
                for j in coarser:                      # coarsest first
                    bx, by, bs = lv[j]
                    if bx - eps <= x <= bx + bs + eps and by - eps <= y <= by + bs + eps:
                        nv = edge_val(j, x, y)
                        if np.abs(nv - attrs[i][jj, ii]).max() > 1e-9:
                            nfix += 1
                        attrs[i][jj, ii] = nv
                        break
    return nfix


def leaves(dist_edge, have):
    """quadtree leaves (x0, y0, size): fine near the terrain edge, skipped deep inside the terrain"""
    out = []

    def node(x0, y0, s):
        c0, c1 = int((x0 + E) / RES), int((x0 + s + E) / RES)
        r0, r1 = int((E - y0 - s) / RES), int((E - y0) / RES)
        sub_d = dist_edge[r0:r1, c0:c1]
        sub_h = have[r0:r1, c0:c1]
        if sub_h.all() and sub_d.min() > 900.0 and not ISLAND:
            return                                                     # wholly inside the island: never seen
        if s > LEAF_MIN and (sub_d.min() < LOD_K * s or s > LEAF_MAX / 2 and sub_d.min() < 2 * s
                             or ISLAND and sub_h.any()):
            h = s / 2
            for dx in (0, h):
                for dy in (0, h):
                    node(x0 + dx, y0 + dy, h)
            return
        out.append((x0, y0, s))
    for x0 in (-E, 0.0):
        for y0 in (-E, 0.0):
            node(x0, y0, E)
    return out


def build(tz, P, wood, road, hedge, cls, have, ground, canopy, dist):
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    tvd = terrain_vertex_dict(P)
    edge_in = distance_transform_edt(have) * RES
    dist_edge = np.where(have, edge_in, dist)
    # class weights (smoothed one-hot) for exact cuts; wood weight for the canopy
    W = np.stack([gaussian_filter((cls == k).astype(np.float32), 0.8) for k in range(len(GROUND))], -1)
    Ww = gaussian_filter(wood.astype(np.float32), 0.8)
    surfs = []

    def z_at(x, y):
        k = (int(round((x + E) / 64)), int(round((y + E) / 64)))
        if abs((x + E) / 64 - k[0]) < 1e-6 and abs((y + E) / 64 - k[1]) < 1e-6 and k in tvd:
            return max(tvd[k], FLOOR_Z)
        return float(sample(ground, x, y))
    lv = leaves(dist_edge, have)
    from collections import Counter
    print("  leaves by size:", sorted(Counter(int(l[2]) for l in lv).items()))
    # [t1l1seams 2026-12-20] per-leaf vertex attributes first, then STITCH: the quadtree had no
    # T-junction handling (skirts off since round 3), so a fine leaf's border vertices sat up to 257 u off the coarse
    # neighbour's straight edge (cracks showing the retail plane 332 u below), and the class weights were point-sampled
    # at the leaf's own vertex spacing from a ~100 u raster (aliasing: field borders drew as 45/90 degree stair steps
    # the size of a cell, and jumped at every leaf border). Now (a) the class weights are band-limited to each leaf's
    # cell size, so the cut lines are smooth at every LOD, and (b) every border vertex that lies on a coarser leaf's
    # edge takes that edge's interpolated height AND weights: no cracks, field borders continuous across LODs.
    NG = len(GROUND)
    Wsig = {}

    def w_for(c):
        sg = max(0.8, STITCH_SIG * c / RES) if STITCH else 0.8
        k = round(sg, 3)
        if k not in Wsig:
            Wsig[k] = W if k == 0.8 else np.stack(
                [gaussian_filter((cls == q).astype(np.float32), sg) for q in range(NG)], -1)
        return Wsig[k]
    attrs = []
    for (x0, y0, s) in lv:
        c = s / CELLS
        xs = x0 + np.arange(CELLS + 1) * c
        ys = y0 + np.arange(CELLS + 1) * c
        gx, gy = np.meshgrid(xs, ys)
        gz = np.array([[z_at(x, y) for x in xs] for y in ys])
        Wl = w_for(c)
        wv = np.stack([sample(Wl[..., k], gx, gy) for k in range(NG)], -1)
        attrs.append(np.concatenate([wv, gz[..., None], sample(Ww, gx, gy)[..., None],
                                     sample(canopy, gx, gy)[..., None]], -1).astype(np.float64))
    if STITCH:
        nfix = stitch_leaves(lv, attrs)
        print("  stitch: %d border vertices moved onto a coarser leaf's edge" % nfix)
    for li, (x0, y0, s) in enumerate(lv):
        c = s / CELLS
        xs = x0 + np.arange(CELLS + 1) * c
        ys = y0 + np.arange(CELLS + 1) * c
        gx, gy = np.meshgrid(xs, ys)
        A = attrs[li]
        gz = A[..., NG]
        LEAF_GRIDS.append((x0, y0, s, gz))
        wv = A[..., :NG]
        ww = A[..., NG + 1]
        cz = A[..., NG + 2]
        ground_s = {k: Surf("coop_t1l1_cs_" + GROUND[k]) for k in range(len(GROUND))}
        can = Surf("coop_t1l1_cs_canopy")

        def P3(x, y, zz):
            return (S * x, S * y, S * zz)
        for j in range(CELLS):
            for i in range(CELLS):
                quad = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                for tri in ((quad[0], quad[1], quad[2]), (quad[0], quad[2], quad[3])):
                    V = [(gx[a], gy[a], np.concatenate([wv[a], [gz[a], ww[a], cz[a]]])) for a in tri]
                    am = [int(np.argmax(v[2][:len(GROUND)])) for v in V]
                    for k in set(am):
                        if len(set(am)) == 1:
                            poly = V
                        else:
                            poly = V
                            for jj in set(am):
                                if jj != k and poly:
                                    poly = clip(poly, lambda w, k=k, jj=jj: w[k] - w[jj])
                        if len(poly) >= 3:
                            pts = [P3(p[0], p[1], p[2][len(GROUND)]) for p in poly]
                            if baked(k):
                                ground_s[k].poly(pts, [tile_uv(p[0], p[1], GROUND_DEG[k]) for p in poly])
                            else:
                                ground_s[k].poly(pts, [shade_uv(p[0], p[1]) for p in poly])
                    if CANOPY and max(v[2][len(GROUND) + 1] for v in V) >= 0.5:
                        cp = clip(V, lambda w: w[len(GROUND) + 1] - 0.5)
                        if len(cp) >= 3:
                            pts = [P3(p[0], p[1], p[2][len(GROUND)] + p[2][len(GROUND) + 2]) for p in cp]
                            can.poly(pts, [shade_uv(p[0], p[1]) for p in cp])
        # skirt against LOD cracks: border vertices dropped, in the chunk's grass surface
        drop = 0.35 * c + 40.0
        border = [(0, i) for i in range(CELLS + 1)] + [(i, CELLS) for i in range(1, CELLS + 1)] + \
                 [(CELLS, i) for i in range(CELLS - 1, -1, -1)] + [(i, 0) for i in range(CELLS - 1, 0, -1)]
        for a, b in (zip(border, border[1:] + border[:1]) if SKIRT else ()):
            pa, pb = (gx[a], gy[a], gz[a]), (gx[b], gy[b], gz[b])
            pts = [P3(*pa), P3(*pb), P3(pb[0], pb[1], pb[2] - drop), P3(pa[0], pa[1], pa[2] - drop)]
            ground_s[0].poly(pts, [shade_uv(pa[0], pa[1]), shade_uv(pb[0], pb[1])] * 2)
        surfs += [g for g in ground_s.values() if g.t] + ([can] if can.t else [])
    surfs += cards(wood, road, hedge, ground, have)
    if TREES:
        surfs += trees(wood, road, cls, have, ground, dist_edge)
    return surfs


# ---------------------------------------------------------------- 3D trees (stock meshes, gen_t1l1_trees.load_tree)
TREES = os.environ.get("RING_TREES", "1") == "1"
TREE_MIX = (("commontree", 50, (1.15, 1.9)), ("oak", 30, (0.55, 0.9)), ("juniper", 20, (0.42, 0.66)))
# (max distance from the island edge, wood spacing, row spacing, lod): full mesh near, crowns mid, cross cards far
TREE_BANDS = ((1200.0, 270.0, 340.0, 0), (3500.0, 300.0, 420.0, 1), (14000.0, 430.0, 640.0, 2), (30000.0, 720.0, 0.0, 2))
TREE_TINT = (0.26, 0.29, 0.30)


def tree_lods(kind):
    import gen_t1l1_trees as GT
    surfs = GT.load_tree(kind)[0]
    trunk = [s for s in surfs if s[1].endswith("_1")]
    crown = [s for s in surfs if not s[1].endswith("_1")]
    small = [s for s in crown if len(s[2]) <= 12] or crown[:1]
    return (surfs, crown, small)


def tree_shader(stock):
    return "coop_t1l1_cs_tree_" + stock


def island_tree_spots():
    """(x, y, z, kind, scale, yaw rad) of every tree static model of the coop map (gen_t1l1_trees.patch_bsp on the
    retail bsp: the swapped commontrees and the 3D trees that replace the brush pines)"""
    import gen_t1l1_trees as GT
    nb = coop_bsp()
    L = GT.lumps_of(nb)
    defs = nb[L[25][0]:L[25][0] + L[25][1]]
    out = []
    for i in range(len(defs) // 164):
        e = struct.unpack_from("<128s3f3ffii", defs, i * 164)
        name = e[0].split(b"\0")[0].decode().lower()
        if not name.startswith("static/coop_t1l1/tree_"):
            continue
        kind = name[len("static/coop_t1l1/tree_"):-4]
        out.append((e[1], e[2], e[3], kind, e[7], math.radians(e[5])))
    return out


def trees(wood, road, cls, have, ground, dist_edge):
    """woods: jittered fill at a spacing that grows with the distance from the island; field edges (class
    boundaries) and hedge lines: irregular rows. Never on the island (+400 u), roads, or beyond the last band."""
    from scipy.ndimage import binary_dilation
    rng = np.random.default_rng(1966)
    lods = {k: tree_lods(k) for k, _, _ in TREE_MIX}
    clear = ~binary_dilation(have, iterations=int((320 if SEAM else 400) / RES)) & ~binary_dilation(road, iterations=1)
    if EDGEWOOD:
        import gen_t1l1_trees as GT
        if GT.FULLFOOT:              # the real terrain draws over the ring wherever it has a patch: no ring tree there
            clear &= ~binary_dilation(GT._drawn_mask(GT._heights()[1])[0], iterations=1)
    edge = np.zeros_like(have)
    edge[:, 1:] |= cls[:, 1:] != cls[:, :-1]
    edge[1:, :] |= cls[1:, :] != cls[:-1, :]
    edge &= ~wood & clear

    def at(m, x, y):
        c, r = int((x + E) / RES), int((E - y) / RES)
        return 0 <= r < NR and 0 <= c < NR and bool(m[r, c])

    def band(x, y):
        d = float(sample(dist_edge, x, y, order=0))
        for b in TREE_BANDS:
            if d < b[0]:
                return b
        return None
    spots = []
    # woods: candidate lattice at the finest spacing, thinned per band
    step = TREE_BANDS[0][1]
    n = int(2 * E / step)
    for j in range(n):
        for i in range(n):
            x = -E + (i + rng.random()) * step
            y = -E + (j + rng.random()) * step
            if not (at(wood, x, y) and at(clear, x, y)):
                continue
            b = band(x, y)
            if b is None or rng.random() > (step / b[1]) ** 2:
                continue
            if PARK and rng.random() > PARK_TREES + (1 - PARK_TREES) * float(sample(park_ramp(have)[0], x, y, order=0)):
                continue
            spots.append((x, y, b[3]))
    # rows along field edges: one tree per row-spacing cell that holds edge pixels, at a random edge pixel
    er, ec = np.nonzero(edge)
    cells = {}
    for r, c in zip(er, ec):
        x, y = -E + (c + 0.5) * RES, E - (r + 0.5) * RES
        b = band(x, y)
        if b is None or not b[2]:
            continue
        key = (int((x + E) // b[2]), int((y + E) // b[2]), b[2])
        cells.setdefault(key, []).append((x, y, b[3]))
    for key in sorted(cells):
        if rng.random() < 0.28:          # gaps in the rows
            continue
        if PARK and rng.random() > 0.15 + 0.85 * float(sample(park_ramp(have)[0], key[0] * key[2] - E, key[1] * key[2] - E, order=0)):
            continue
        pts = cells[key]
        x, y, lod = pts[int(rng.integers(len(pts)))]
        spots.append((x + rng.normal(0, 30), y + rng.normal(0, 30), lod))
    del EDGE_SPOTS[:]
    rng_e = np.random.default_rng(1968)                # its own stream: every other tree stays where r7 had it
    if EDGEWOOD:
        import gen_t1l1_trees as GT
        _da, _de, drawn, dout = GT.edge_wood([(s[0], s[1]) for s in island_tree_spots()])
        fb = GT.patch_bsp(GT.pak_read("maps/%s.bsp" % GT.MAP))[0]         # the map as shipped: its own trees + the apron's
        fl = GT.lumps_of(fb)[25]
        De = GT.edge_out([struct.unpack_from("<2f", fb, fl[0] + q * 164 + 128) for q in range(fl[1] // 164)
                          if b"coop_t1l1/tree_" in fb[fl[0] + q * 164:fl[0] + q * 164 + 128]])
        st = GT.EDGE_STEP
        lobe = GT._EDGE[5]
        rr_, cc_ = np.nonzero(drawn)
        xa, xb = -E + cc_.min() * RES - 1.9 * GT.EDGE_W, -E + (cc_.max() + 1) * RES + 1.9 * GT.EDGE_W
        ya, yb = E - (rr_.max() + 1) * RES - 1.9 * GT.EDGE_W, E - rr_.min() * RES + 1.9 * GT.EDGE_W
        y = ya
        while y < yb:
            x = xa
            while x < xb:
                px, py = x + rng_e.random() * st, y + rng_e.random() * st
                u = rng_e.random()
                x += st
                r, c = int((E - py) / RES), int((px + E) / RES)
                if drawn[r, c] or dout[r, c] >= GT.EDGE_W * lobe[r, c] or at(road, px, py) or (EDGE_BLOCK is not None and EDGE_BLOCK[r, c]):
                    continue
                if any(drawn[int((E - py - b_) / RES), int((px + a_ + E) / RES)] for a_, b_ in ((70, 0), (-70, 0), (0, 70), (0, -70))):
                    continue                             # a crown's width clear of the map's own ground
                f = dout[r, c] / (GT.EDGE_W * lobe[r, c])
                if u > De[r, c] * (1.0 - f * f * (3 - 2 * f)) * st * st / 1e6:
                    continue
                b = band(px, py)
                spots.append((px, py, b[3] if b else 0, 1))
                EDGE_SPOTS.append((px, py))
            y += st
        print("  edge wood: %d trees past the map's outline (lobes of %.0f..%.0f u), at the density of the map's own woods" % (
            len(EDGE_SPOTS), 0.4 * GT.EDGE_W, 1.9 * GT.EDGE_W))
    # meshes, bucketed by 8192 u tiles so each model stays spatially compact
    buckets = {}
    kinds = [k for k, w, _ in TREE_MIX for _ in range(w)]
    placed = []
    for sp in spots:
        x, y, lod = sp[:3]
        if len(sp) > 3:                                  # edge wood: the map's own two species
            kind = "commontree" if rng_e.random() < 0.85 else "juniper"
            sc = rng_e.uniform(*dict((k, r) for k, _, r in TREE_MIX)[kind])
            yaw = rng_e.uniform(0, 2 * math.pi)
        else:
            kind = kinds[int(rng.integers(len(kinds)))]
            sc = rng.uniform(*dict((k, r) for k, _, r in TREE_MIX)[kind])
            yaw = rng.uniform(0, 2 * math.pi)
        z = float(sample(ground, x, y)) - 8.0
        placed.append((x, y, z, kind, sc, yaw, lod))
    TREE_SPOTS[:] = placed          # QA tools read the ring's own trees here
    n_isl = 0
    if ISLAND:
        for (x, y, z, kind, sc, yaw) in island_tree_spots():
            if kind not in lods:
                lods[kind] = tree_lods(kind)
            placed.append((x, y, z, kind, sc, yaw, ISLAND_TREE_LOD))
            n_isl += 1
        print("  island trees (the map's own static trees, lod %d): %d" % (ISLAND_TREE_LOD, n_isl))
    for x, y, z, kind, sc, yaw, lod in placed:
        ca, sa = math.cos(yaw), math.sin(yaw)
        bk = (int((x + E) // 8192), int((y + E) // 8192))
        for sname, sh, vv, tris in lods[kind][lod]:
            surf = buckets.setdefault(bk, {}).setdefault(sh, Surf(tree_shader(sh)))
            base = len(surf.vl)
            for p, uv, nrm in vv:
                px, py, pz = p[0] * sc, p[1] * sc, p[2] * sc
                wx, wy = x + ca * px - sa * py, y + sa * px + ca * py
                surf.vl.append(((S * wx, S * wy, S * (z + pz)), uv))
            for t in tris:
                surf.t.append((base + t[0], base + t[1], base + t[2]))
    out = [s for bk in sorted(buckets) for sh, s in sorted(buckets[bk].items())]
    from collections import Counter
    print("  trees:", len(spots), "lods", dict(Counter(s[2] for s in spots)), "verts", sum(len(s.vl) for s in out))
    return out


def resample(poly, step):
    out = [poly[0]]
    for a, b in zip(poly, poly[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(L / step)))
        for k in range(1, n + 1):
            out.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    return out


def near_island(p):
    return math.hypot(p[0] - CX, p[1] - CY) < CARD_R


def strip(surf, line, z_of, width, lift, tile, vertical=None):
    """road strip (vertical None) or a vertical card of height `vertical` along a world polyline"""
    acc = 0.0
    for a, b in zip(line, line[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-3:
            continue
        za, zb = z_of(*a), z_of(*b)
        u0, u1 = acc / tile, (acc + L) / tile
        acc += L
        if vertical is None:
            nx, ny = -(b[1] - a[1]) / L * width / 2, (b[0] - a[0]) / L * width / 2
            pts = [(a[0] - nx, a[1] - ny, za + lift), (b[0] - nx, b[1] - ny, zb + lift),
                   (b[0] + nx, b[1] + ny, zb + lift), (a[0] + nx, a[1] + ny, za + lift)]
            uvs = [(u0, 1.0), (u1, 1.0), (u1, 0.0), (u0, 0.0)]
        else:
            pts = [(a[0], a[1], za - 24), (b[0], b[1], zb - 24), (b[0], b[1], zb + vertical), (a[0], a[1], za + vertical)]
            uvs = [(u0, 1.0), (u1, 1.0), (u1, 0.0), (u0, 0.0)]
        surf.poly([(S * p[0], S * p[1], S * p[2]) for p in pts], uvs)


def cards(wood, road, hedge, ground, have):
    import contourpy
    from scipy.ndimage import gaussian_filter, binary_dilation
    z_of = lambda x, y: float(sample(ground, x, y))  # noqa: E731
    keep = ~binary_dilation(have, iterations=int(500 / RES))
    if EDGEWOOD:
        import gen_t1l1_trees as GT
        if GT.FULLFOOT:
            keep &= ~binary_dilation(GT._drawn_mask(GT._heights()[1])[0], iterations=1)
    out = []
    tl, hg, hgtop, rd = (Surf("coop_t1l1_cs_treeline"), Surf("coop_t1l1_cs_hedge"), Surf("coop_t1l1_cs_hedgetop"),
                         Surf("coop_t1l1_cs_road"))
    gen = contourpy.contour_generator(z=gaussian_filter(wood.astype(np.float32), 1.0))
    for ln in (gen.lines(0.5) if TREELINE else ()):
        pts = [(-E + (c + 0.5) * RES, E - (r + 0.5) * RES) for c, r in ln]
        pts = [p for p in resample(rdp(pts, 90.0), 376.0)]
        run = []
        for p in pts + [None]:
            ok = p is not None and near_island(p) and keep[int((E - p[1]) / RES) % NR, int((p[0] + E) / RES) % NR]
            if ok:
                run.append(p)
            elif len(run) > 1:
                strip(tl, run, z_of, 0, 0, 376.0, vertical=TREELINE_H)
                run = []
            else:
                run = []
    for mask, kind in ((road, "road"), (hedge, "hedge")):
        for line in trace(thin(mask & keep)):
            w = to_world(line)
            if len(w) < 4 or not near_island(w[len(w) // 2]):
                continue
            w = resample(rdp(w, 1.2 * RES), 512.0)
            if kind == "road":
                strip(rd, w, z_of, ROAD_W, 6.0, ROAD_W)
            else:
                strip(hg, w, z_of, 0, 0, 232.0, vertical=HEDGE_H)
                strip(hgtop, w, z_of, 150.0, HEDGE_H - 40.0, 232.0)
    for s in (tl, hg, hgtop, rd):
        if s.t:
            out.append(s)
    return out


def split(surfs):
    """TIKI caps: <= 1000 verts, <= 2000 tris a surface"""
    out = []
    for s in surfs:
        if len(s.vl) <= 1000 and len(s.t) <= 2000:
            out.append(s)
            continue
        cur = Surf(s.shader)
        for t in s.t:
            if len(cur.vl) > 996 or len(cur.t) >= 2000:
                out.append(cur)
                cur = Surf(s.shader)
            cur.t.append(tuple(cur.vid(*s.vl[i]) for i in t))
        if cur.t:
            out.append(cur)
    return merge(out)


def merge(surfs):
    """pack small same-shader surfaces (one per quadtree leaf / tree tile: ~80 verts each) into shared ones under the
    TIKI caps, in build order (= spatial order), so the 34 fixed models have room and the draw count drops (round 9)"""
    out, cur = [], {}
    for s in surfs:
        m = cur.get(s.shader)
        if m is not None and (len(m.vl) + len(s.vl) > 996 or len(m.t) + len(s.t) > 2000):
            out.append(m)
            m = None
        if m is None:
            m = cur[s.shader] = Surf(s.shader)
        base = len(m.vl)
        m.vl += s.vl
        m.t += [(a + base, b + base, c + base) for a, b, c in s.t]
    out += [m for m in cur.values() if m.t]
    return out


# ---------------------------------------------------------------- shaders
def tcvec(deg, rep):
    """tcGen vector: s across, t along the furrow direction `deg` (the texture's furrows run along t); rep world u / repeat"""
    a = math.radians(deg)
    k = 1.0 / (rep * S)
    return "tcGen vector ( %.6f %.6f 0 ) ( %.6f %.6f 0 )" % (math.sin(a) * k, -math.cos(a) * k, math.cos(a) * k, math.sin(a) * k)


def rgb(k):
    t = (1.0, 1.0, 1.0) if DAY else TINT[k]
    return "rgbGen constant %.3f %.3f %.3f" % t


def shader_text():
    shade = ["\t{", "\t\tclampmap %s/shade.jpg" % TEX_DIR, "\t\tblendFunc GL_DST_COLOR GL_SRC_COLOR", "\t}"]
    haze = (["\t{", "\t\tclampmap %s/haze.tga" % TEX_DIR, "\t\tblendFunc blend",
             "\t\trgbGen constant %.3f %.3f %.3f" % HAZE_RGB, "\t}"] if HAZE else [])
    o = ["// GENERATED by docs/tools/gen_t1l1_ring.py - do not edit by hand. t1l1 drop countryside (sky-room mesh):",
         "// the map's own stock textures tiled at its world scale (512 u a repeat), x2-modulated by a soft macro shade." +
         ("  TEST-ONLY DAYLIGHT VARIANT." if DAY else ""), ""]
    for k, name in enumerate(GROUND):
        tex = "textures/wilderness/m3l3grass_1.tga" if k == 0 else "textures/TAnatural/furroughed_base.tga"
        if GRID:
            tex = "%s/grid.tga" % TEX_DIR
        d = GROUND_DEG[k]
        tc = [] if baked(k) else ["\t\t" + tcvec(d, TILE)]
        sh = list(shade)
        hz = list(haze)
        if baked(k):
            sh.insert(3, "\t\t" + shade_from_tile(d))
            if hz:
                hz.insert(3, "\t\t" + shade_from_tile(d))
        sh += hz
        o += ["coop_t1l1_cs_" + name, "{", "\t{", "\t\tmap " + tex] + tc + \
             ["\t\t" + rgb("grass" if k == 0 else "plough"), "\t}"] + sh + ["}"]
    base = (0.18, 0.26, 0.16) if DAY else (0.05, 0.065, 0.05)       # the shadowed gaps between crowns
    o += ["coop_t1l1_cs_canopy", "{", "\t{", "\t\tmap $whiteimage", "\t\trgbGen constant %.3f %.3f %.3f" % base, "\t}",
          "\t{", "\t\tmap textures/TAnatural/nospritetreesundown.tga", "\t\t" + tcvec(17, 300.0), "\t\tblendFunc blend",
          "\t\t" + rgb("canopy"), "\t}",
          "\t{", "\t\tmap textures/TAnatural/nospritetreesundown.tga", "\t\t" + tcvec(71, 410.0), "\t\tblendFunc blend",
          "\t\t" + rgb("canopy"), "\t}"] + shade + haze + ["}"]
    o += ["coop_t1l1_cs_river", "{", "\tpolygonOffset", "\t{", "\t\tmap $whiteimage",
          "\t\trgbGen constant %.3f %.3f %.3f" % RIVER_TINT, "\t}"] + haze + ["}"]
    for name, tex, k in (("treeline", "textures/misc_outside/treeline_cntr.tga", "treeline"),
                         ("hedge", "textures/TAnatural/ta_hedgerow.tga", "hedge")):
        o += ["coop_t1l1_cs_" + name, "{", "\tcull none", "\t{", "\t\tmap " + tex, "\t\talphaFunc GE128", "\t\tdepthWrite",
              "\t\t" + rgb(k), "\t}", "}"]
    o += ["coop_t1l1_cs_hedgetop", "{", "\tcull none", "\t{", "\t\tmap textures/TAnatural/ta_hedgerow.tga",
          "\t\ttcMod transform 1 0 0 0.45 0 0.55", "\t\t" + rgb("hedge"), "\t}", "}"]
    if TREES:
        import gen_t1l1_trees as GT
        tint = "rgbGen constant %.3f %.3f %.3f" % ((1.0, 1.0, 1.0) if DAY else TREE_TINT)
        for st in sorted({s[1] for k, _, _ in TREE_MIX for s in GT.load_tree(k)[0]}):
            o += [tree_shader(st)] + GT.variant(GT.stock_shader_block(st), tint, False).splitlines()
    o += ["coop_t1l1_cs_road", "{", "\tcull none", "\tpolygonOffset", "\t{", "\t\tmap textures/wilderness/m3l3grass_bocroad_new.tga",
          "\t\t" + rgb("road"), "\t}", "}"]
    return ("\r\n".join(o) + "\r\n").encode("ascii")


def tik_text(k, n, surfs):
    lines = "\n".join("\tsurface %s shader %s" % (s[0], s[1]) for s in surfs)
    return ("TIKI\n"
            "// GENERATED by docs/tools/gen_t1l1_ring.py - do not hand-edit. t1l1 drop countryside, part %d of %d.\n"
            "// Sky-room geometry in sky units (skybox_speed 0.01203): spawned at $first_sky_origin by maps/t1l1.scr.\n"
            "setup\n{\n\tscale 1.0\n\tpath %s\n\tskelmodel ring%d.skd\n%s\n}\n\n"
            "init\n{\n\tserver\n\t{\n\t\tclassname script_model\n\t\tnotsolid\n\t}\n}\n\n"
            "animations\n{\n\tidle ring%d.skc\n}\n") % (k, n, MODEL_DIR, k, lines, k)


def main(argv):
    out_pak = argv[1]
    P = terrain()
    tz_all = raster_terrain(P)
    tz = np.where(hull_mask(), tz_all, np.nan).astype(np.float32) if HULL else tz_all   # 'have' = drawn island only
    cen, outer = painting()
    paint = painting_raster(cen, outer)
    wood, road, hedge, cls, have, lum = classify(tz, paint, outer)
    if ISLAND:
        cls = island_classes(cls, have)
    rl = river_lines() if RIVER else None
    if RIVER:
        wood, road, hedge, rr = river_classes(rl, wood, road, hedge, have)
    ground, canopy, dist = heights(tz_all, wood)
    if RIVER:
        ground = river_carve(ground, rr, have)
        global EDGE_BLOCK
        EDGE_BLOCK = rr[0] < rr[1] + 90.0
    if HULL:
        from scipy.ndimage import distance_transform_edt
        dist = distance_transform_edt(np.isnan(tz)) * RES                # distance from the DRAWN island
    shade = shade_map(ground, lum, cls, wood, dist, park_ramp(have)[0] if PARK else None)
    built = build(tz, P, wood, road, hedge, cls, have, ground, canopy, dist)
    if RIVER:
        built += river_surfs(rl)
    surfs = split(built)
    ref_skd = open(os.path.join(MAINMOD, "models", "coop_helmets", "us_helmetfit.skd"), "rb").read()
    ref_skc = open(os.path.join(MAINMOD, "models", "coop_helmets", "us_helmetfit.skc"), "rb").read()
    bone = ref_skd[148:264]
    ft = SEA.selftest_skc_writer(ref_skc)
    members = []
    # ALWAYS RING_MODELS models (maps/t1l1.scr spawns coop_t1l1_ring1..RING_MODELS): the surfaces are spread over them
    nmod = RING_MODELS
    from collections import Counter as _C
    print("  surfaces by shader:", sorted(_C(x.shader.replace("coop_t1l1_cs_", "") for x in surfs).items()))
    per = -(-len(surfs) // nmod)
    assert per <= 32, "%d surfaces need more than %d models: raise RING_MODELS here AND the loop in maps/t1l1.scr" % (len(surfs), nmod)
    for k in range(1, nmod + 1):
        part = surfs[(k - 1) * len(surfs) // nmod:k * len(surfs) // nmod]      # balanced: every model non-empty
        assert part, "model %d empty" % k
        named = []
        for i, s in enumerate(part):
            tris = b"".join(struct.pack("<3i", *t) for t in s.t)
            svl = [((0.0, 0.0, 1.0), uv, p) for (p, uv) in s.vl]
            named.append(("cs%d_%d" % (k, i), s.shader, tris, svl))
        skd = SEA.build_skd("ring%d.skd" % k, [(n, t, v) for (n, _, t, v) in named], bone, tail_from_ref=True)
        pts = np.array([v[2] for s in named for v in s[3]])
        bmin, bmax = pts.min(0) - 1, pts.max(0) + 1
        rad = float(np.linalg.norm(np.maximum(np.abs(bmin), np.abs(bmax))))
        skc = SEA.build_skc(ft, tuple(bmin), tuple(bmax), rad, SEA.CHANNELS, [(0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)])
        members += [("%s/ring%d.skd" % (MODEL_DIR, k), skd), ("%s/ring%d.skc" % (MODEL_DIR, k), skc),
                    ("models/static/coop_t1l1_ring%d.tik" % k, tik_text(k, nmod, [(n, sh) for (n, sh, _, _) in named]).encode("ascii"))]
    b = io.BytesIO()
    simg = Image.fromarray((shade * 255).astype(np.uint8)).convert("RGB").resize((2048, 2048), Image.BILINEAR)
    if ISLAND:
        ratio, g = island_light_hi(have)
        sa = np.asarray(simg, np.float64) / 255.0
        sa = sa * (1.0 - g[..., None]) + np.clip(0.5 * ISLAND_GAIN * ratio, 0, 1) * g[..., None]
        if APRON:
            w = np.clip(1.0 - _ISLAND_D / APRON_FADE, 0, 1)
            w = (w * w * (3 - 2 * w))[..., None]
            wn = np.clip(1.0 - _ISLAND_D / APRON_NOISE_FADE, 0, 1)
            wn = (wn * wn * (3 - 2 * wn))[..., None]
            sa = np.clip(sa * (1.0 + (np.array(APRON_GAIN) - 1.0) * w) * (1.0 + APRON_NOISE_A * apron_noise()[..., None] * wn), 0, 1)
        kpx = sa.shape[0] / (2.0 * E)
        if EDGEWOOD and EDGE_SPOTS:
            from scipy.ndimage import gaussian_filter
            bl = np.zeros(sa.shape[:2], np.float64)
            for ex, ey in EDGE_SPOTS:
                bl[min(sa.shape[0] - 1, int((E - ey) * kpx)), min(sa.shape[1] - 1, int((ex + E) * kpx))] += 1.0
            bl = gaussian_filter(bl, 1.7) * (2 * math.pi * 1.7 ** 2)          # one tree alone: 1.0 under it
            sa = sa * (1.0 - EDGE_SHADE * np.clip(bl, 0, 1.5))[..., None]
        if CURVE and RIVER:
            # the banks' dark tone past the outline: a band along both edges of the water, fading out over BANK_FADE
            for x0, pts, wid in rl:
                seg = [(p, w) for p, w in zip(pts, wid) if abs(p[0] - x0) <= BANK_FADE + 300.0]
                xs_ = [p[0] for p, _ in seg]
                ys_ = [p[1] for p, _ in seg]
                c0, c1 = int((min(xs_) - 500 + E) * kpx), int((max(xs_) + 500 + E) * kpx) + 1
                r0, r1 = int((E - max(ys_) - 500) * kpx), int((E - min(ys_) + 500) * kpx) + 1
                gx = (np.arange(c0, c1) + 0.5) / kpx - E
                gy = E - (np.arange(r0, r1) + 0.5) / kpx
                X, Y = np.meshgrid(gx, gy)
                best = np.full(X.shape, 1e9)
                hw = np.zeros(X.shape)
                for (pa, wa), (pb, wb) in zip(seg, seg[1:]):
                    dx, dy = pb[0] - pa[0], pb[1] - pa[1]
                    L2 = dx * dx + dy * dy
                    u = np.clip(((X - pa[0]) * dx + (Y - pa[1]) * dy) / L2, 0, 1)
                    dd = np.hypot(X - pa[0] - u * dx, Y - pa[1] - u * dy)
                    m = dd < best
                    best[m] = dd[m]
                    hw[m] = (wa + u[m] * (wb - wa)) / 2.0
                fd = np.clip(np.abs(X - x0) / BANK_FADE, 0, 1)
                past = np.clip((X - x0) * (1.0 if pts[1][0] > x0 else -1.0) / 64.0, 0, 1)      # only past the outline
                if GULLY:
                    band_ = np.exp(-((best - hw - 25.0) / 45.0) ** 2) * (1.0 - fd * fd * (3 - 2 * fd)) * past
                    sa[r0:r1, c0:c1] *= (1.0 - GULLY_BANK_A * band_)[..., None]
                else:
                    band_ = np.exp(-((best - hw - 40.0) / 60.0) ** 2) * (1.0 - fd * fd * (3 - 2 * fd)) * past
                    sa[r0:r1, c0:c1] *= (1.0 - BANK_A * band_)[..., None]
        simg = Image.fromarray((sa * 255.0 + 0.5).astype(np.uint8))
        if os.environ.get("RING_PREVIEW"):
            simg.save(os.path.join(os.environ["RING_PREVIEW"], "ring_shade_hi.png"))
    simg.save(b, "JPEG", quality=95 if ISLAND else 92)
    members.append(("%s/shade.jpg" % TEX_DIR, b.getvalue()))
    if HAZE:
        hb = io.BytesIO()
        ha = (haze_alpha() * 255).astype(np.uint8)
        rgba = np.dstack([np.full_like(ha, 255)] * 3 + [ha])
        Image.fromarray(rgba, "RGBA").resize((512, 512), Image.BILINEAR).save(hb, "TGA")
        members.append(("%s/haze.tga" % TEX_DIR, hb.getvalue()))
    if GRID:
        # red ramps along s, green along t, dark lines every 1/8 repeat, white tile border: contour-following
        # coordinates show as lines that bend with the hills, true planar ones as a straight square lattice
        g = np.zeros((256, 256, 3), np.uint8)
        g[..., 0] = np.arange(256)[None, :]
        g[..., 1] = np.arange(256)[:, None]
        g[..., 2] = 60
        g[::32, :] = 20
        g[:, ::32] = 20
        g[:3, :] = 255
        g[:, :3] = 255
        gb = io.BytesIO()
        Image.fromarray(g).save(gb, "TGA")
        members.append(("%s/grid.tga" % TEX_DIR, gb.getvalue()))
    members.append((SHADER, shader_text()))
    tmp = out_pak + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as zf:
        for name, data in sorted(members):
            zi = zipfile.ZipInfo(name, STAMP)
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, data)
    os.replace(tmp, out_pak)
    from collections import Counter
    cnt = Counter()
    for s in surfs:
        cnt[s.shader] += len(s.vl)
    print("wrote", out_pak, "models", nmod, "surfaces", len(surfs), "verts", sum(len(s.vl) for s in surfs),
          "tris", sum(len(s.t) for s in surfs))
    print("  per shader verts:", dict(cnt))
    print("  woods %.1f%% roads %.2f%% hedges %.2f%% plough %.1f%% of the raster" % (
        100 * wood.mean(), 100 * road.mean(), 100 * hedge.mean(), 100 * (cls > 0).mean()))
    print("RING_MODELS", nmod)
    prev = os.environ.get("RING_PREVIEW")
    if prev:
        pal = np.array([[90, 140, 60], [150, 110, 60], [170, 120, 70], [130, 90, 50], [190, 140, 90]], np.uint8)
        im = pal[cls]
        im[wood] = (20, 60, 25)
        im[hedge] = (0, 0, 0)
        im[road] = (240, 240, 220)
        im[have] = (90, 90, 200)
        Image.fromarray(im).save(os.path.join(prev, "ring_classes.png"))
        Image.fromarray((shade * 255).astype(np.uint8)).save(os.path.join(prev, "ring_shade.png"))


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "build":
        raise SystemExit(__doc__)
    main(sys.argv[1:])
