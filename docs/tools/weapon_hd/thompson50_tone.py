"""bug-14028: the drum Thompson's two pictures (s93_thompson, clip50 of the xw weapon pack) are nearly black. Writes brighter
copies whose steel is neutral grey and whose wood has the walnut of the normal Thompson (thompsonsmg), pixel by pixel: one
brightening for the whole picture turns either the steel blue or the wood red.
usage: python thompson50_tone.py <folder with the installed coop_hd_wpn_*.pk3>   -> docs/tools/assets/smallfix/textures/hzm/t50/"""
import glob, io, os, sys, zipfile
import numpy as np
from PIL import Image, ImageFilter
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "smallfix", "textures", "hzm", "t50")
def rd(n):
    for p in glob.glob(os.path.join(sys.argv[1], "*coop_hd_wpn_*.pk3")):
        z = zipfile.ZipFile(p)
        if n in z.namelist(): return Image.open(io.BytesIO(z.read(n))).convert("RGB")
    raise SystemExit("not found: " + n)
def wood(a): return np.clip(((a[..., 0] - a[..., 2]) / (a.max(-1) + 1.5) - .42) / .16, 0, 1)      # 1 = orange wood, 0 = steel
def f(im): return np.asarray(im, dtype=np.float32)
def smooth(m, r): return f(Image.fromarray((m * 255).astype("uint8")).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(r))) / 255
ref = f(rd("textures/models/weapons/thompsonsmg/thompsonsmg.dds").resize((1024, 1024), 3)); rw = wood(ref); L = ref.mean(-1)
W = ref[(rw > .9) & (L > 8)].mean(0); S = ref[(rw < .05) & (L > 8)].mean(0); S = S * 1.6; print("normal Thompson: wood", W.round(1), "steel x1.6", S.round(1))   # the parts seen from behind the gun are the dark ones of this picture: measured in the hands, not on the sheet
os.makedirs(OUT, exist_ok=True)
for n, size in (("s93_thompson", 2048), ("clip50", 1024)):
    a = f(rd("textures/models/weapons/thompson/%s.dds" % n).resize((size, size), 3)); l = a @ np.float32((.35, .45, .2))
    m = smooth(wood(a), 1.5) if n != "clip50" else np.zeros(a.shape[:2], np.float32)
    ls = l[(m < .05) & (l > 5)].mean(); steel = l[..., None] / ls * S.mean() * np.float32((.985, 1, 1.02))
    steel = .8 * steel + .2 * a * S.mean() / ls                       # a little of its own patina
    o = steel
    if m.max() > 0:
        lw = l[m > .95].mean(); w = (l / lw)[..., None]; k = w ** np.float32((.92, 1.0, 1.08)) * W
        o = steel * (1 - m[..., None]) + k * m[..., None]
    o = np.where(o > 190, 190 + (o - 190) * .4, o).clip(0, 255).astype("uint8")
    Image.fromarray(o).save(os.path.join(OUT, n + ".jpg"), quality=92); print(n, "steel mean", o[(m < .05) & (l > 5)].mean(0).round(1), "wood", o[m > .95].mean(0).round(1) if m.max() > 0 else "")
