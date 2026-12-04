"""composite_band.py <k>: graphics page k's shipped render (orig_out) with ONLY the BAND switch patch taken from the
re-render (blender/out), feathered 6 px; the box is the print-layer diff bbox (radio_faces: tex vs orig_tex) + 8 px."""
import sys
import numpy as np
from PIL import Image, ImageChops, ImageFilter
k = int(sys.argv[1])
pa = Image.open("orig_tex/rs_graphics_p%d_print.png" % k).convert("RGBA")
pb = Image.open("blender/tex/rs_graphics_p%d_print.png" % k).convert("RGBA")
x0, y0, x1, y1 = ImageChops.difference(pa, pb).getbbox()
PX, (px, py) = 10.0, (18, 62)
U = lambda x, y: (796 + (x / PX + px) * 3.2, (y / PX + py) * 3.2)
(hx0, hy0), (hx1, hy1) = U(x0, y0), U(x1, y1)
box = (int(hx0) - 8, int(hy0) - 8, int(hx1) + 9, int(hy1) + 9)
old = Image.open("orig_out/rset_graphics_p%d_hi.png" % k).convert("RGB")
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
