#!/usr/bin/env python3
"""[flanvil] frame sheets + GIF from a flhit_test run: every captured frame of each case (case .. end + 0.25 s), cropped
to the middle of the view, one row per clip. usage: make_sheets.py <game_dir> [clips per sheet] [gif aliases,...]"""
import json, os, subprocess, sys
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
from PIL import Image, ImageDraw, ImageEnhance
BR = float(os.environ.get("BR", "3.2"))

D = sys.argv[1]
PER = int(sys.argv[2]) if len(sys.argv) > 2 else 6
GIFS = sys.argv[3].split(",") if len(sys.argv) > 3 else []
vid = os.path.join(D, "fl_hit.mp4")
fr_dir = os.path.join(D, "frames")
os.makedirs(fr_dir, exist_ok=True)
FPS = 12
if not os.listdir(fr_dir):
    subprocess.run(["ffmpeg", "-v", "error", "-i", vid, "-vf", "fps=%d" % FPS, os.path.join(fr_dir, "f%05d.png")], check=True)
frames = sorted(os.listdir(fr_dir))
cs = json.load(open(os.path.join(D, "cases.json")))
starts = {c["i"]: c for c in cs if c["kind"] == "case"}
ends = {c["i"]: c for c in cs if c["kind"] == "end"}
rows = []
for i in sorted(starts):
    if i not in ends:
        continue
    t0, t1 = starts[i]["t"] - 0.1, ends[i]["t"] + 0.25
    idx = [k for k in range(len(frames)) if t0 <= k / FPS <= t1]
    rows.append((i, starts[i]["alias"], idx))
im0 = Image.open(os.path.join(fr_dir, frames[0]))
W, H = im0.size
crop = (int(W * 0.36), int(H * 0.22), int(W * 0.64), int(H * 0.98))     # the man stands in the middle of the view
tw = 120
th = int(tw * (crop[3] - crop[1]) / (crop[2] - crop[0]))
maxn = max(len(r[2]) for r in rows)
out = []
for s in range(0, len(rows), PER):
    part = rows[s:s + PER]
    cols = min(maxn, 20)
    sh = Image.new("RGB", (90 + tw * cols, th * len(part)), (0, 0, 0))
    d = ImageDraw.Draw(sh)
    for r, (i, alias, idx) in enumerate(part):
        d.text((4, r * th + 4), "%d %s\n%d fr" % (i, alias, len(idx)), fill=(255, 255, 0))
        for c, k in enumerate(idx[:cols]):
            im = Image.open(os.path.join(fr_dir, frames[k])).convert("RGB").crop(crop).resize((tw, th))
            im = ImageEnhance.Brightness(im).enhance(BR)
            sh.paste(im, (90 + c * tw, r * th))
    p = os.path.join(D, "sheet_%02d.jpg" % (s // PER + 1))
    sh.save(p, quality=82)
    out.append(p)
print("sheets", out)
for g in GIFS:
    r = next((x for x in rows if x[1] == g), None)
    if not r:
        continue
    seq = [Image.open(os.path.join(fr_dir, frames[k])).convert("RGB").crop(crop).resize((300, int(300 * th / tw))).point(lambda v: min(255, int(v * BR)))
           for k in r[2]]
    seq = [x.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for x in seq]
    p = os.path.join(D, "hit_%s.gif" % g)
    seq[0].save(p, save_all=True, append_images=seq[1:], duration=int(1000 / FPS), loop=0, optimize=True)
    print("gif", p, os.path.getsize(p))
