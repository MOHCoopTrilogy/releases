"""bug-14115: the Bren's picture has pale blue-grey steel, and the barrel's end, the gas block and the butt plate are paler still, so the
gun looks washed out beside the Vickers-Berthier. Rewrites it in the tone of the Vickers: neutral dark steel, the pale places brought to
the same level, worn edges, rust, wood and lettering kept. The Bloody finish (the same picture with blood) gets the same steel.
usage: python bren_tone.py   (reads the first version of both pictures out of git) -> docs/tools/assets/wpnfix/textures/..."""
import io, os, subprocess
import numpy as np
from PIL import Image, ImageFilter
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")); W = "docs/tools/assets/wpnfix/textures/"; FIRST = "065cdbf9"
TARGET = 41.0                                   # dark enough to stand off the Bench; the edges stay light
def first(n, c=FIRST): return Image.open(io.BytesIO(subprocess.run(["git", "-C", ROOT, "show", c + ":" + W + n], capture_output=True, check=True).stdout)).convert("RGB")
def blur(a, r): return np.asarray(Image.fromarray(np.clip(a, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(r)), np.float32)
def tone(a):
    l = a @ np.float32((.35, .45, .2)); hue = (a[..., 0] - a[..., 2]) / (a.max(-1) + 4)
    m = blur(np.clip((.10 - hue) / .12, 0, 1) * 255, 1.2) / 255                       # steel: no warmer than grey; wood and rust stay as they are
    n = blur(m * 255, 14) + 1; low = blur(l * m, 14) * 255 / n                      # how light the steel around a pixel is
    med = np.median(l[m > .9]); g = np.where(low > med, (med / np.maximum(low, 1)) ** 1.0, 1.0)      # pale places down to the common level
    s = l * g; s = med + (s - med) * 1.9; s = np.maximum(s, 3) * TARGET / med
    o = s[..., None] * np.float32((1.0, .995, 1.01)) + (a - l[..., None]) * .05
    return a * (1 - m[..., None]) + np.clip(o, 0, 200) * m[..., None], med
if __name__ == "__main__":
    a = np.asarray(first("models/weapons/coop_bren/bren.jpg"), np.float32); o, med = tone(a)
    Image.fromarray(np.clip(o, 0, 255).astype("uint8")).save(os.path.join(ROOT, W, "models/weapons/coop_bren/bren.jpg"), quality=92)
    b = np.asarray(first("coop_skins/coop_bren/bren_bloody.jpg"), np.float32); k = blur(np.clip((30 - np.abs(b - a).max(-1)) / 16, 0, 1) * 255, 1)[..., None] / 255
    Image.fromarray(np.clip(b + (o - a) * k, 0, 255).astype("uint8")).save(os.path.join(ROOT, W, "coop_skins/coop_bren/bren_bloody.jpg"), quality=92)
    p = "models/weapons/coop_bren/bren_sight.jpg"; q = np.asarray(first(p, "e310f768"), np.float32); l = q @ np.float32((.35, .45, .2)); v = np.where(l > 110, 110 + (l - 110) * .5, l) * TARGET * 1.15 / np.median(l)
    Image.fromarray(np.clip(v[..., None] * np.float32((1, .995, 1.01)), 0, 200).astype("uint8")).save(os.path.join(ROOT, W, p), quality=92)
    print("steel median before", round(float(med)), "now", TARGET)
