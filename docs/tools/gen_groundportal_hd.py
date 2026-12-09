#!/usr/bin/env python3
"""gen_groundportal_hd.py - HD ground for the Spearhead night drop (t1l1 parachute fall).

What the player sees under the parachute is NOT the map: t1l1 runs the fall with `$world render_terrain 0`
(gags/t1l1_falling.scr::change_lod) and the ground is the 3D-skybox diorama static/groundPortal_1_1.tik, a 1536 x 1536
plane in the portal-sky room (static model at 7376 7376 7016) drawn at the skybox scale 1/0.01203 = 83x. It is 17
painted 512 px tiles (textures/GroundPortal/t1l1_*.jpg): an outer 3x3 ring at ~83 world units per texel and a 3x3
centre at ~28 (t1l1_center_e alone covers the whole playable map). Seen from 1-12 km up that is a single blurry
image stretched 4-12x, and the art is night-dark (values 0..63), so the driver's DXT1 (r_ext_compressed_textures 1)
keeps only a handful of levels per channel: the blotchy, flat "giant picture" the user reported.

Fix (content unchanged, quality only):
  * each ring is stitched into ONE 1536 px mosaic first (the tiles are pieces of one painting: upscaling them one by
    one would cut seams at every tile border), reflect-padded, Real-ESRGAN x4 (docs/tools/ea/flupscale.py recipe:
    realesrgan-x4plus, 512 px tiles), colour-matched back, QA-gated, cut into 2048 px tiles;
  * stored at GAIN 4x (source max 63 -> 252, never clipped) and drawn with `rgbGen constant 0.25` instead of
    `rgbGen identity`: the same colour on screen, four times the levels through JPEG and DXT1;
  * shipped OUT OF BAND in zzzzzzzzzz_coop_groundportal.pk3 (mod root, copied by build.ps1, staged by
    publish_release.ps1): NEW image names (textures/coop_groundportal/*.jpg) plus, in the same pak, a same-name override
    of the 17 retail shaders gPortal_1..17 (scripts/zz_coop_groundportal.shader; a maintt pak outranks mainta/pak1.pk3).
    Not under the mod tree's textures/: that would change the 1.3 GB assets_tex pak (TEX PAK BASELINE GATE, bug-3901).
    The retail images are never shadowed and the shader never ships without its images, so no pak = the stock look.
t1l1_e.jpg is not on the model (the outer ring's middle cell is the centre sub-grid); it only pads the outer mosaic.

  python docs/tools/gen_groundportal_hd.py build [out.pk3]          upscale + pack (default hzm-mohaa-coop-mod/<pak>)
  python docs/tools/gen_groundportal_hd.py repack <jpg dir> [out]   re-pack tiles generated earlier (no GPU)
Not -I: needs numpy/scipy from the user site-packages; the only inputs are the retail tiles, read from
G:\\GOG\\...\\mainta\\pak1.pk3 read-only. Needs a Vulkan GPU (realesrgan-ncnn-vulkan). ESRGAN on another GPU/driver
may differ in the last bits, so the shipped pak, not a rebuild, is the reference.
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ea"))
import flupscale as FU  # noqa: E402  (colour_match, lap_energy, WORM_LIMIT)

GOG_PAK = r"G:\GOG\Medal of Honor - Allied Assault War Chest\mainta\pak1.pk3"
ESR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "_tools", "realesrgan", "realesrgan-ncnn-vulkan.exe")
if not os.path.exists(ESR):
    ESR = r"C:\mohaa-coop-dev\_tools\realesrgan\realesrgan-ncnn-vulkan.exe"
GAIN = 4                      # source max is 63 (outer) / 52 (centre): x4 never clips
TILE = 512
UP = 4
PAD = 128
OUTDIR = "textures/coop_groundportal"
SHADER = "scripts/zz_coop_groundportal.shader"
MOD_DEFAULT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "hzm-mohaa-coop-mod")
# model surface -> retail image (static_groundPortal_1_1.shader); row-major, row 0 = +y (t = 0), col 0 = -x (u = 0)
OUTER = ["a", "b", "c", "d", "e", "f", "g", "h", "i"]
SURF = {1: "t1l1_a", 2: "t1l1_b", 3: "t1l1_c", 4: "t1l1_d", 5: "t1l1_f", 6: "t1l1_g", 7: "t1l1_h", 8: "t1l1_i"}
SURF.update({9 + k: "t1l1_center_" + c for k, c in enumerate("abcdefghi")})


def read_tile(z, name):
    return np.asarray(Image.open(io.BytesIO(z.read("textures/GroundPortal/%s.jpg" % name))).convert("RGB"))


def mosaic(z, names):
    m = np.zeros((3 * TILE, 3 * TILE, 3), np.uint8)
    for k, n in enumerate(names):
        r, c = divmod(k, 3)
        m[r * TILE:(r + 1) * TILE, c * TILE:(c + 1) * TILE] = read_tile(z, n)
    return m


def esrgan(src_rgb, tmp):
    p = np.pad(src_rgb, ((PAD, PAD), (PAD, PAD), (0, 0)), mode="reflect")
    i, o = os.path.join(tmp, "in.png"), os.path.join(tmp, "out.png")
    Image.fromarray(p).save(i)
    r = subprocess.run([ESR, "-i", i, "-o", o, "-n", "realesrgan-x4plus", "-s", "4", "-t", "512", "-f", "png"],
                       cwd=os.path.dirname(ESR), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=0x08000000 | 0x00000040, timeout=1800)
    if r.returncode != 0 or not os.path.exists(o):
        raise SystemExit("realesrgan failed (%s)" % r.returncode)
    up = np.asarray(Image.open(o).convert("RGB"))
    return up[PAD * UP:-PAD * UP, PAD * UP:-PAD * UP]


def _blur(x, s):
    from scipy.ndimage import gaussian_filter
    x = x.astype(np.float32)
    if x.ndim == 2:
        return gaussian_filter(x, s, mode="reflect")
    return np.dstack([gaussian_filter(x[:, :, c], s, mode="reflect") for c in range(x.shape[2])])


def _up(x, n):
    return np.asarray(Image.fromarray(x.astype(np.float32), "F").resize((x.shape[1] * n, x.shape[0] * n),
                                                                      Image.BILINEAR))


GRAIN_SEED = 1944
GRAIN_BETA = 1.0


def regrain(base, g):
    """ESRGAN reads the painted field grain as noise and irons it flat (a plastic field from the air - the opposite
    of the fix). Put grain back at the NEW resolution: unit white noise, slightly softened, scaled by the source's
    local grain strength (std of its 1-px residual), hue-preserving, and only where the upscale lost texture
    (weight = 1 - base grain / source grain). Deterministic seed, so a rebuild is byte-identical."""
    s = g.astype(np.float32)
    b = base.astype(np.float32)
    # 1) mid band (the field's green/brown mottling, ~1.5-6 source px): what the source has in that band minus what the
    #    upscale kept there (measured on the upscale boxed back to source size), added back smoothly (bicubic)
    h, wd = s.shape[:2]
    bb = np.asarray(Image.fromarray(base).resize((wd, h), Image.BOX)).astype(np.float32)
    miss = (_blur(s, 0.6) - _blur(s, 3.0)) - (_blur(bb, 0.6) - _blur(bb, 3.0))
    miss_up = np.dstack([np.asarray(Image.fromarray(miss[:, :, c], "F").resize((wd * UP, h * UP), Image.BICUBIC))
                         for c in range(3)])
    b = b + miss_up
    lum_s = s.mean(axis=2)
    res = lum_s - _blur(lum_s, 1.2)
    sig_s = _up(np.sqrt(_blur(res * res, 3.0)), UP)                    # source grain std, at the new size
    lum_b = b.mean(axis=2)
    rb = lum_b - _blur(lum_b, 1.2 * UP)
    sig_b = np.sqrt(_blur(rb * rb, 3.0 * UP))                          # what the upscale kept, same band
    w = np.clip(1.0 - sig_b / np.maximum(sig_s, 1e-3), 0.0, 1.0)
    rng = np.random.default_rng(GRAIN_SEED)
    n = _blur(rng.standard_normal(lum_b.shape).astype(np.float32), 0.7)
    n /= max(1e-6, float(n.std()))
    loc = _blur(b, 2.0)
    ratio = loc / np.maximum(loc.mean(axis=2, keepdims=True), 1.0)     # keep the local hue
    out = b + (GRAIN_BETA * w * sig_s * n)[:, :, None] * ratio
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def qa(up, src):
    """flupscale._opaque_qa gates on the gained images, minus 'detail lost' (fine grain boxes away by design; the
    grain is checked by eye on the before/after stills). Returns a reason or None."""
    h, w = src.shape[:2]
    back = np.asarray(Image.fromarray(up).resize((w, h), Image.BOX)).astype(np.float32)
    o = src.astype(np.float32)
    if abs(back.mean() - o.mean()) / max(1.0, o.mean()) > FU.DRIFT_LIMIT:
        return "brightness drift %.1f -> %.1f" % (o.mean(), back.mean())
    for c in range(3):
        if abs(back[:, :, c].mean() - o[:, :, c].mean()) > 3.0:
            return "colour shift in channel %d" % c
    if np.abs(back - o).mean() > 14:
        return "downscale-back mismatch %.1f" % np.abs(back - o).mean()
    bic = np.asarray(Image.fromarray(src).resize((w * UP, h * UP), Image.BICUBIC))
    if FU.lap_energy(up) > FU.WORM_LIMIT * max(1.0, FU.lap_energy(bic)):
        return "worm noise"
    return None


def ring(z, names, tmp):
    src = mosaic(z, names).astype(np.float32)
    g = np.clip(np.round(src * GAIN), 0, 255).astype(np.uint8)
    up = esrgan(g, tmp)
    up = FU.colour_match(up, g)
    up = regrain(up, g)
    why = qa(up, g)
    if why:
        raise SystemExit("QA failed: %s - nothing written" % why)
    return up


STAMP = (2026, 12, 6, 0, 0, 0)
PAK_NAME = "zzzzzzzzzz_coop_groundportal.pk3"


def shader_text():
    inv = 1.0 / GAIN
    lines = ["// GENERATED by docs/tools/gen_groundportal_hd.py - do not edit by hand.",
             "// t1l1 night drop: same-name override of the retail groundPortal_1_1 tile shaders",
             "// (mainta scripts/static_groundPortal_1_1.shader) with 4x upscaled tiles stored at gain %d;" % GAIN,
             "// rgbGen constant %.2f restores the retail brightness exactly. Remove %s for the stock look." % (inv, PAK_NAME),
             ""]
    for s in sorted(SURF):
        n = SURF[s]
        lines += ["gPortal_%d" % s, "{", "\tqer_editorimage %s/%s.jpg" % (OUTDIR, n), "\t{",
                  "\t\tmap %s/%s.jpg" % (OUTDIR, n), "\t\trgbGen constant %.2f %.2f %.2f" % (inv, inv, inv), "\t}", "}"]
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def pack(jpgs, out):
    """jpgs: {tile name: jpg bytes}. Deterministic: sorted members, ZIP_STORED, fixed timestamp. The shader rides in the
    same pak as its images, so the override can never point at missing art: no pak = the retail look, whole."""
    want = sorted(set(SURF.values()))
    if sorted(jpgs) != want:
        raise SystemExit("tile set mismatch: %s" % sorted(set(want) ^ set(jpgs)))
    members = [(SHADER, shader_text())] + [("%s/%s.jpg" % (OUTDIR, n), jpgs[n]) for n in want]
    tmp = out + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        for name, data in sorted(members):
            zi = zipfile.ZipInfo(name, STAMP)
            zi.external_attr = 0o644 << 16
            z.writestr(zi, data)
    os.replace(tmp, out)
    print("wrote", out, len(members), "members")


def build():
    tmp = tempfile.mkdtemp(prefix="gp_hd_")
    jpgs = {}
    try:
        with zipfile.ZipFile(GOG_PAK) as z:
            rings = {"outer": (["t1l1_" + c for c in OUTER], ring(z, ["t1l1_" + c for c in OUTER], tmp)),
                     "center": (["t1l1_center_" + c for c in "abcdefghi"],
                                ring(z, ["t1l1_center_" + c for c in "abcdefghi"], tmp))}
        T = TILE * UP
        for key, (names, up) in rings.items():
            for k, n in enumerate(names):
                if n == "t1l1_e":
                    continue
                r, c = divmod(k, 3)
                b = io.BytesIO()
                Image.fromarray(up[r * T:(r + 1) * T, c * T:(c + 1) * T]).save(b, "JPEG", quality=95, subsampling=0,
                                                                                optimize=True)
                jpgs[n] = b.getvalue()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return jpgs


def main(argv):
    out = argv[1] if len(argv) > 1 else os.path.join(MOD_DEFAULT, PAK_NAME)
    if argv[0] == "build":
        pack(build(), out)
    elif argv[0] == "repack":           # repack <jpg dir> [out]: re-pack already generated tiles (no GPU)
        d = argv[1]
        out = argv[2] if len(argv) > 2 else os.path.join(MOD_DEFAULT, PAK_NAME)
        pack({n: open(os.path.join(d, n + ".jpg"), "rb").read() for n in SURF.values()}, out)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:] or ["?"])
