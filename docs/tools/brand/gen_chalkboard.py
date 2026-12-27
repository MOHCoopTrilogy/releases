"""gen_chalkboard.py - the board over the attic main menu: MEDAL OF HONOR / ULTIMATE ASSAULT in chalk (was: MEDAL OF HONOR alone).

  python docs/tools/brand/gen_chalkboard.py <hzm_atc_chalk.jpg from the hzm_menus3d pak>

Writes docs/tools/assets/radiokey/textures/menu/hzm_atc_chalk.jpg; gen_radiokey_pak.py ships it (its pak loads over hzm_menus3d).
The board lies sideways in the picture: up on the wall = RIGHT, as the old letters stood. The first version had it the other way
round and hung upside down in the menu (bug-14599). The old letters are painted over with the board's own columns."""
import os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "radiokey", "textures", "menu", "hzm_atc_chalk.jpg")
random.seed(7)
rng = np.random.default_rng(7)
src = Image.open(sys.argv[1]).convert("RGB")
turn = 90
im = src.rotate(turn, expand=True)     # now the way it hangs; letters run left to right
a = np.asarray(im).astype(np.float32)
H, W = a.shape[:2]
if a[:300].mean() < a[-300:].mean():        # whichever turn puts the board at the top
    turn = -90
    im = src.rotate(turn, expand=True)
    a = np.asarray(im).astype(np.float32)
print("board size", W, H)
# old letters: every bright grey pixel in the band, grown, filled from the board left and right of it
y0, y1 = 75, 180
band = a[y0:y1]
mask = Image.fromarray(((band[:, :, 0] > 45) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(15))
m = np.asarray(mask) > 0
for y in range(band.shape[0]):
    good = np.flatnonzero(~m[y])
    bad = np.flatnonzero(m[y])
    if len(good) and len(bad):
        for c in range(3):
            row = band[y, :, c]
            smooth = np.interp(np.arange(W), good, row[good])
            band[y, bad, c] = smooth[bad] + rng.normal(0, 1.2, len(bad))
a[y0:y1] = band
base = Image.fromarray(a.clip(0, 255).astype(np.uint8))


def line(text, height, cx, cy, width):
    """hand-set chalk capitals: each letter a little turned and shifted, rough edges, dust holes"""
    f = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 300)
    f.set_variation_by_name("SemiBold SemiCondensed")
    L = Image.new("L", (6000, 520), 0)
    x = 60
    for ch in text:
        if ch == " ":
            x += 120
            continue
        b = f.getbbox(ch)
        g = Image.new("L", (b[2] - b[0] + 80, 420), 0)
        ImageDraw.Draw(g).text((40 - b[0], 40), ch, font=f, fill=255)
        g = g.rotate(random.uniform(-2.2, 2.2), Image.BICUBIC)
        L.paste(255, (int(x - 40), 30 + random.randint(-7, 7)), g)
        x += b[2] - b[0] + 44
    L = L.crop(L.getbbox())
    k = height / L.height
    w = min(width, int(L.width * k))
    L = L.resize((w, int(height)), Image.LANCZOS)
    n = Image.fromarray((rng.random((L.height, L.width)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.1))
    t = np.asarray(n).astype(np.float32)
    t = (t - t.mean()) / t.std()
    q = np.asarray(L).astype(np.float32) * np.clip(0.82 + 0.09 * t, 0.25, 1.0)
    return Image.fromarray(q.clip(0, 255).astype(np.uint8)), (int(cx - w / 2), int(cy - height / 2))


# in this turned picture the letters stand on their heads: the first line lies nearer the lower edge of the board (its top on the wall).
# the first line is the shorter one: a roof beam hides the upper left corner of the board in the main view
for text, h, cy, w in (("MEDAL OF HONOR", 62, 182, 600), ("ULTIMATE ASSAULT", 74, 94, 860)):
    g, at = line(text, h, W / 2, cy, w)
    g = g.rotate(180)
    base.paste(Image.new("RGB", g.size, (186, 190, 180)), at, g)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
base.rotate(-turn, expand=True).save(OUT, quality=95, subsampling=0)
print("wrote", OUT)
if len(sys.argv) > 2:
    base.crop((0, 0, W, 470)).rotate(180).save(sys.argv[2])     # to look at: the upper board is the lower one here
