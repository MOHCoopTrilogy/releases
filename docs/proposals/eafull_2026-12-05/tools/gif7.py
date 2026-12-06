"""eafull r7: GIF from harness burst frames (brightened, cropped round the centre), QA sheet beside it.
usage: gif7.py <shots dir> <glob> <out.gif> [gain] [fps]"""
import glob
import os
import sys
from PIL import Image, ImageEnhance

src, pat, out = sys.argv[1], sys.argv[2], sys.argv[3]
gain = float(sys.argv[4]) if len(sys.argv) > 4 else 1.6
fps = float(sys.argv[5]) if len(sys.argv) > 5 else 8
fs = sorted(glob.glob(os.path.join(src, pat)))
frames = []
for f in fs:
    im = Image.open(f).convert("RGB")
    w, h = im.size
    im = im.crop((w // 8, h // 10, w - w // 8, h - h // 10)).resize((640, int(640 * (h * 0.8) / (w * 0.75))))
    frames.append(ImageEnhance.Brightness(im).enhance(gain))
frames[0].save(out, save_all=True, append_images=frames[1:], duration=int(1000 / fps), loop=0)
W = 4
sheet = Image.new("RGB", (320 * W, 180 * ((len(frames) + W - 1) // W)))
for i, im in enumerate(frames):
    sheet.paste(im.resize((320, 180)), ((i % W) * 320, (i // W) * 180))
sheet.save(out[:-4] + "_sheet.jpg", quality=80)
print(out, len(frames), "frames", os.path.getsize(out))
