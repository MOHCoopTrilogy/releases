"""gen_gameboard.py - the red SELECT THE GAME TYPE board in the multiplayer room: its yellow strip carries the mod's name (bug-14600).

  python docs/tools/brand/gen_gameboard.py <hzm_menus3d pak>

Writes docs/tools/assets/radiokey/textures/menu/hzm_hub_q_gb_face.jpg; gen_radiokey_pak.py ships it (its pak loads over hzm_menus3d).
Only the strip changes: the old letters are covered with the strip's own paint from its empty left end, then the new ones are set."""
import io, os, sys, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont

NAME = "textures/menu/hzm_hub_q_gb_face.jpg"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "radiokey", *NAME.split("/"))
im = Image.open(io.BytesIO(zipfile.ZipFile(sys.argv[1]).read(NAME))).convert("RGB")
a = np.asarray(im).copy()
x0, x1, y0, y1 = 200, 1850, 1206, 1284                 # inside the pale frame of the strip
clean = a[y0:y1, x0:580].copy()
row = np.concatenate([clean, clean[:, ::-1]] * 3, axis=1)[:, :x1 - x0]      # mirrored, so that no seam shows
assert (np.asarray(clean).astype(int).sum(axis=2) > 200).mean() > 0.99, "letters in the piece the paint is taken from"
a[y0:y1, 580:1470] = row[:, 580 - x0:1470 - x0]
im = Image.fromarray(a)
f = ImageFont.truetype("C:/Windows/Fonts/georgiab.ttf", 58)
t = "MEDAL OF HONOR ULTIMATE ASSAULT"
b = f.getbbox(t)
assert b[2] - b[0] < 1500
ImageDraw.Draw(im).text((1024 - (b[0] + b[2]) / 2, 1244 - (b[1] + b[3]) / 2), t, font=f, fill=(48, 26, 12))
im.save(OUT, quality=92, subsampling=0)
print("wrote", OUT, b[2] - b[0], "wide")
