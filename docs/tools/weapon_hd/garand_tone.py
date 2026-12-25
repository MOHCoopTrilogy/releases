"""bug-14082: the pictures of the scoped and the silenced M1 Garand (s93_garand, m1d2 of the xw weapon pack) are nearly black.
Writes brighter copies in the tone of the normal M1 Garand (m1garand/garand), the same cure as thompson50_tone.py: neutral steel,
the wood to the normal Garand's walnut, pixel by pixel; brass and lens glass keep their colour.
usage: python garand_tone.py <folder with the installed coop_hd_wpn_*.pk3>   -> docs/tools/assets/smallfix/textures/hzm/garand/"""
import glob, io, os, sys, zipfile
import numpy as np
from PIL import Image, ImageFilter
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "smallfix", "textures", "hzm", "garand")
def rd(n):
    for p in glob.glob(os.path.join(sys.argv[1], "*coop_hd_wpn_*.pk3")):
        z = zipfile.ZipFile(p)
        if n in z.namelist(): return Image.open(io.BytesIO(z.read(n))).convert("RGB")
    raise SystemExit("not found: " + n)
def f(im): return np.asarray(im, dtype=np.float32)
def sat(a): return (a.max(-1) - a.min(-1)) / (a.max(-1) + 1.5)
def warm(a, lo, hi): return np.clip(((a[..., 0] - a[..., 2]) / (a.max(-1) + 1.5) - lo) / (hi - lo), 0, 1)
def smooth(m, r): return f(Image.fromarray((m * 255).astype("uint8")).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(r))) / 255
ref = f(rd("textures/models/weapons/m1garand/garand.dds").resize((1024, 1024), 3)); L = ref.mean(-1); rw = warm(ref, .42, .58)
W = ref[(rw > .9) & (L > 8)].mean(0) * 1.15; S = np.median(ref[(rw < .05) & (L > 8)], 0) * 1.3   # medians: a few white parts of the pictures pull a mean far up
print("normal Garand: wood", W.round(1), "steel", S.round(1))
os.makedirs(OUT, exist_ok=True)
for n, size, lo, hi in (("s93_garand", (2048, 2048), .42, .58), ("m1d2", (512, 1024), .62, .74)):
    im = rd("textures/models/weapons/m1garand/%s.dds" % n).resize(size, 3); a = f(im)
    b = f(im.filter(ImageFilter.GaussianBlur(1.6))); e = np.abs(a - b).max(-1)[..., None] / (b.max(-1)[..., None] + 6)   # the grain of a dark
    a = b + (a - b) * np.clip((e - .18) / .3, 0, 1); l = a @ np.float32((.35, .45, .2))                                 # picture made 5 x brighter: flat places smoothed, edges and words kept
    m = warm(a, lo, hi); c = Image.fromarray((m * 255).astype("uint8")).resize((size[0] // 4, size[1] // 4), 4)
    c = c.filter(ImageFilter.MaxFilter(17)).filter(ImageFilter.MinFilter(17)).resize(size, 2)
    m = smooth(np.where(l < 7, np.maximum(m, f(c) / 255), m), 1.5)                             # the black pores inside the wood are wood, not steel
    ls = np.median(l[(m < .05) & (l > 4)]); g = S.mean() / ls
    steel = .85 * l[..., None] * g * np.float32((.985, 1, 1.02)) + .15 * a * g
    lw = np.median(l[m > .95]); w = (l / lw)[..., None]; k = w ** np.float32((.62, .68, .74)) * W
    o = steel * (1 - m[..., None]) + k * m[..., None]
    keep = (np.clip((sat(a) - .35) / .2, 0, 1) * np.clip((l - 45) / 30, 0, 1))[..., None]      # lens glass, brass: their own colour
    o = o * (1 - keep) + np.minimum(a * 1.6, 230) * keep
    o = np.where(o > 170, 170 + (o - 170) * .3, o).clip(0, 235).astype("uint8")
    Image.fromarray(o).save(os.path.join(OUT, n + ".jpg"), quality=92)
    print(n, "steel x%.1f" % g, np.median(o[(m < .05) & (l > 4)], 0).round(1), "wood", o[m > .95].mean(0).round(1))
