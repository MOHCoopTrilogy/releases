"""p2_fireball.py <blender dir (fire/ + smoke/)> <name> <fps> [--n 32] [--px 256] [--fgain 1.0] [--sgain 1.0]

Smoke & fire Phase 2: a Blender fireball render (mk_smoke.py hllball / hllbig) -> TWO registered flipbooks in the p2 layer:
  cfx2_<name>f  fire  (additive: GL_SRC_ALPHA GL_ONE, image alpha opaque, the tik alpha fades it - D6 recipe)
  cfx2_<name>s  soot  (blend, straight alpha, colour bled into the clear border)
Both use ONE crop box (the union of both layers over all frames, centred, square) so the fire core sits inside its own
soot shell at every frame. Frames are resampled to --n evenly spaced frames. PNG under
docs/tools/assets/fx/pak_p2/textures/coop_fx/fx2/, shaders (re)written in pak_p2/scripts/coop_fx_p2_flip.shader.
Also writes a contact sheet <src>/sheet_<name>.jpg (fire over soot on a mid-grey sky). Our own renders, no third-party art.
"""
import glob, os, re, sys
import numpy as np
from PIL import Image

src, name, fps = sys.argv[1], sys.argv[2], float(sys.argv[3])
def opt(k, d):
    return type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
N, PX, FG, SG = opt("--n", 32), opt("--px", 256), opt("--fgain", 1.0), opt("--sgain", 1.0)
HERE = os.path.dirname(os.path.abspath(__file__))
LAYER = os.path.normpath(os.path.join(HERE, "..", "..", "..", "tools", "assets", "fx", "pak_p2"))
TEX = os.path.join(LAYER, "textures", "coop_fx", "fx2")
SH = os.path.join(LAYER, "scripts", "coop_fx_p2_flip.shader")
os.makedirs(TEX, exist_ok=True); os.makedirs(os.path.dirname(SH), exist_ok=True)

ff = sorted(glob.glob(os.path.join(src, "fire", "*.png")))
sf = sorted(glob.glob(os.path.join(src, "smoke", "*.png")))
assert ff and len(ff) == len(sf), (len(ff), len(sf))
idx = np.linspace(0, len(ff) - 1, min(N, len(ff))).round().astype(int)
load = lambda p: np.asarray(Image.open(p).convert("RGBA"), np.float32) / 255.0   # noqa: E731
F = [load(ff[i]) for i in idx]
S = [load(sf[i]) for i in idx]
H, W = F[0].shape[:2]
mask = np.zeros((H, W), bool)
for f, s in zip(F, S):
    mask |= (f[..., :3].max(-1) > 0.02) | (s[..., 3] > 0.01)
ys, xs = np.where(mask)
# centre the card on where the FIRE starts (its luminance centroid over the first frames), not on the bounding box: the
# soot rises, so a bbox-centred card puts the ball low and off-centre, and in game the ball floated above the blast and
# the fire and soot cards drifted apart (round 1 QA). The side is the largest reach from that centre; outside = empty.
lum = sum(f[..., :3].max(-1) for f in F[:6])
gy, gx = np.mgrid[0:H, 0:W]
cy, cx = float((lum * gy).sum() / lum.sum()), float((lum * gx).sum() / lum.sum())
half = max(cy - ys.min(), ys.max() - cy, cx - xs.min(), xs.max() - cx) * 1.04 + 2
side = int(2 * half)
y0, x0 = int(round(cy - half)), int(round(cx - half))
def crop(img):
    out = np.zeros((side, side, img.shape[2]), img.dtype)
    sy0, sx0 = max(0, y0), max(0, x0)
    sy1, sx1 = min(H, y0 + side), min(W, x0 + side)
    out[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = img[sy0:sy1, sx0:sx1]
    return out
print("crop", x0, y0, side, "of", W, H)

def edgefade(n):
    y, x = np.mgrid[0:n, 0:n]
    c = (n - 1) / 2.0
    r = np.maximum(np.abs(x - c), np.abs(y - c)) / c
    return np.clip((1.0 - r) / 0.08, 0, 1)
EF = edgefade(PX)

for g in glob.glob(os.path.join(TEX, name + "[fs][0-9][0-9][0-9].png")):
    os.remove(g)
sheet = []
for k, (f, s) in enumerate(zip(F, S)):
    f = crop(f)
    s = crop(s)
    f = np.asarray(Image.fromarray((np.clip(f, 0, 1) * 255).astype(np.uint8)).resize((PX, PX), Image.LANCZOS), np.float32) / 255
    s = np.asarray(Image.fromarray((np.clip(s, 0, 1) * 255).astype(np.uint8)).resize((PX, PX), Image.LANCZOS), np.float32) / 255
    # fire: filmic shoulder on the emission, alpha = its luminance (additive with alphaGen vertex fades it cleanly)
    rgb = f[..., :3] * FG
    rgb = 1.0 - np.exp(-2.2 * rgb)
    rgb *= EF[..., None]
    # round the fire: Mantaflow's sphere burst on a coarse grid grows as an axis-aligned DIAMOND for its first frames
    # (round 1 QA: "orange rotated square"). Clip it to a soft disc of its own area, centred on its own centroid.
    fl = rgb.max(-1)
    m = fl > 0.06
    # round 1f QA: the clip over-rounded the ball into a flat yellow disc - OFF by default (--round), the --jit variants
    # (turned burst) break the grid diamond instead
    if "--round" in sys.argv and m.sum() > 20:
        yy, xx = np.mgrid[0:PX, 0:PX]
        my, mx = (fl * yy).sum() / fl.sum(), (fl * xx).sum() / fl.sum()
        R = np.sqrt(m.sum() / np.pi)
        rr = np.sqrt((yy - my) ** 2 + (xx - mx) ** 2)
        rgb *= np.clip((R * 1.12 - rr) / (R * 0.40), 0, 1)[..., None]
    fa = np.ones(rgb.shape[:2], np.float32)   # opaque alpha (flipbook.py fire rule): rgb carries it, the tik alpha fades it
    fire = np.concatenate([rgb, fa[..., None]], -1)
    # soot: straight alpha, colour bled outward so bilinear filtering leaves no dark fringe
    a = np.clip(s[..., 3] * SG, 0, 1) * EF
    # round 1b QA: the soot card's early frames (fire-lit, beige) were drawn over the fire card and washed the fireball
    # out to a pale blob - the soot must not cover the burning core: cut its alpha where the fire is bright
    a = a * (1.0 - 0.92 * np.clip(rgb.max(-1) * 1.6, 0, 1))
    col = s[..., :3] / np.maximum(s[..., 3:4], 1e-3)
    col = np.clip(col, 0, 1)
    wsum = a[..., None] > 0.02
    mean = (col * wsum).sum((0, 1)) / max(1, wsum.sum())
    col = np.where(wsum, col, mean)
    # thin edges: un-premultiplying a faint, sky-lit rim gives a PALE HALO around the soot ball (QA of the first sheet) -
    # fade the edge colour to the ball's own mean, and darken the rim to it, so the silhouette dissolves instead
    ek = np.clip((a - 0.04) / 0.30, 0, 1)[..., None]
    col = mean * (1 - ek) + np.minimum(col, mean * 1.15 + 0.02) * ek
    soot = np.concatenate([col, a[..., None]], -1)
    Image.fromarray((fire * 255).astype(np.uint8), "RGBA").save(os.path.join(TEX, "%sf%03d.png" % (name, k + 1)), optimize=True)
    Image.fromarray((soot * 255).astype(np.uint8), "RGBA").save(os.path.join(TEX, "%ss%03d.png" % (name, k + 1)), optimize=True)
    bg = np.full((PX, PX, 3), 0.55, np.float32)
    comp = soot[..., :3] * soot[..., 3:] + bg * (1 - soot[..., 3:])
    comp = np.clip(comp + fire[..., :3] * fire[..., 3:], 0, 1)
    sheet.append(Image.fromarray((comp * 255).astype(np.uint8)).resize((128, 128)))
cols = 8
rows = (len(sheet) + cols - 1) // cols
sh = Image.new("RGB", (128 * cols, 128 * rows))
for i, im in enumerate(sheet):
    sh.paste(im, ((i % cols) * 128, (i // cols) * 128))
sh.save(os.path.join(src, "sheet_%s.jpg" % name), quality=88)

def block(nm, kind):
    paths = " ".join("textures/coop_fx/fx2/%s%s%03d.png" % (name, kind, k + 1) for k in range(len(F)))
    blend = "blendFunc GL_SRC_ALPHA GL_ONE" if kind == "f" else "blendfunc blend"
    soft = 32 if kind == "f" else 64
    return ("%s\n{\n\tqer_hzmSoftEdge %d\n\tcull none\n\tspriteGen parallel_oriented\n\tspritescale %g\n\t{\n\t\tanimMapOnce %g %s\n"
            "\t\t%s\n\t\trgbGen vertex\n\t\talphaGen vertex\n\t}\n}\n" % (nm, soft, 256.0 / PX, fps, paths, blend))
txt = open(SH, encoding="latin-1").read() if os.path.isfile(SH) else (
    "// [smoke&fire Phase 2] our own fireball flipbooks (mk_smoke.py -> p2_fireball.py). Generated - do not edit by hand.\n\n")
for kind in ("f", "s"):
    nm = "cfx2_%s%s" % (name, kind)
    txt = re.sub(r"(?s)%s\n\{.*?\n\}\n" % re.escape(nm), "", txt)
    txt = txt.rstrip("\n") + "\n\n" + block(nm, kind)
open(SH, "w", encoding="latin-1", newline="\n").write(txt)
print("cfx2_%sf / cfx2_%ss: %d frames %d px @ %g fps" % (name, name, len(F), PX, fps))
