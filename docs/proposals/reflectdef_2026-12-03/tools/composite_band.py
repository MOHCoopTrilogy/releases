"""composite_band.py <k> [<base hi png> <base print png>]   (run in the staged face dir, after run.py rset --page k)
graphics page k's BASE render (default: the shipped one, orig_out) with ONLY the BAND switch patch taken from the
re-render (blender/out), feathered 6 px; the box is the print-layer diff bbox (blender/tex vs the base print) + PAD.
Used twice on 2026-12-03: the 3-detent BAND legend, then band_legend.py's aligned column (base = the first result)."""
import sys
import numpy as np
from PIL import Image, ImageChops, ImageFilter
k = int(sys.argv[1])
PAD = 20            # the 6 px feather + blur must clear the OLD glyphs too (an 8 px pad left a ghost L/R on page 3)
BASE_HI = sys.argv[2] if len(sys.argv) > 3 else "orig_out/rset_graphics_p%d_hi.png" % k
BASE_PR = sys.argv[3] if len(sys.argv) > 3 else "orig_tex/rs_graphics_p%d_print.png" % k
pa = Image.open(BASE_PR).convert("RGBA")
pb = Image.open("blender/tex/rs_graphics_p%d_print.png" % k).convert("RGBA")
x0, y0, x1, y1 = ImageChops.difference(pa, pb).getbbox()
PX, (px, py) = 10.0, (18, 62)
U = lambda x, y: (796 + (x / PX + px) * 3.2, (y / PX + py) * 3.2)
(hx0, hy0), (hx1, hy1) = U(x0, y0), U(x1, y1)
box = (int(hx0) - PAD, int(hy0) - PAD, int(hx1) + PAD + 1, int(hy1) + PAD + 1)
old = Image.open(BASE_HI).convert("RGB")
new = Image.open("blender/out/rset_graphics_p%d_hi.png" % k).convert("RGB")
new.save("qa/rset_graphics_p%d_rerender.png" % k)
mask = Image.new("L", old.size, 0)
mask.paste(255, (box[0] + 6, box[1] + 6, box[2] - 6, box[3] - 6))
mask = mask.filter(ImageFilter.BoxBlur(3)).filter(ImageFilter.BoxBlur(3))
out = Image.composite(new, old, mask)
out.save("blender/out/rset_graphics_p%d_hi.png" % k)
d = np.abs(np.asarray(out).astype(int) - np.asarray(old).astype(int)).max(axis=2)
ys, xs = np.nonzero(d)
print("page", k, "patch box hi px", box, "changed px bbox", (xs.min(), ys.min(), xs.max(), ys.max()))
out.crop((box[0] - 120, box[1] - 60, box[2] + 120, box[3] + 60)).resize(((box[2] - box[0] + 240) * 3, (box[3] - box[1] + 120) * 3), Image.LANCZOS).save("qa/band_p%d.png" % k)
