#!/usr/bin/env python3
"""[squadatk 2026-12-01] the squad ATTACK order's marker art (cgame cg_coopsquad.c CG_SqDrawAtkMark), our own drawing:
    textures/hud/coop_sq_atk_badge.tga  64x80  a rounded shield badge - red top with a white muzzle-burst emblem, a pale
                                               lower band with a small down-chevron, dark outline all round
    textures/hud/coop_sq_atk_disc.tga   32x32  the round target disc on the enemy - orange-red, dark rim, white ring + dot
Drawn 4x and downsampled (smooth edges), written as uncompressed 32-bit bottom-left TGA (type 2, the HUD loader's form).
    python docs/tools/gen_squad_atk_icons.py <mod root>
"""
import math
import os
import struct
import sys

from PIL import Image, ImageDraw

S = 4  # supersample


def tga(img, path):
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()
    out = bytearray(struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 8))
    for y in range(h - 1, -1, -1):  # bottom-left origin
        for x in range(w):
            r, g, b, a = px[x, y]
            out += bytes((b, g, r, a))
    open(path, "wb").write(out)


def shield(d, w, h, inset, fill):
    """heater-shield outline: straight sides, rounded top corners, sides curving into a rounded point"""
    r = w * 0.28
    pts = []
    x0, x1, y0 = inset, w - inset, inset
    ys = h * 0.58  # where the sides start to curve in
    yb = h - inset
    for i in range(0, 91, 5):  # top-left corner
        a = math.radians(180 + i)
        pts.append((x0 + r + r * math.cos(a), y0 + r + r * math.sin(a)))
    for i in range(0, 91, 5):  # top-right corner
        a = math.radians(270 + i)
        pts.append((x1 - r + r * math.cos(a), y0 + r + r * math.sin(a)))
    for i in range(0, 41):  # right side down to the point (quadratic curve)
        t = i / 40.0
        cx, cy = x1, yb - (yb - ys) * 0.15
        px = (1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t * t * (w / 2)
        py = (1 - t) ** 2 * ys + 2 * (1 - t) * t * cy + t * t * yb
        pts.append((px, py))
    for i in range(0, 41):  # left side back up
        t = i / 40.0
        cx, cy = x0, yb - (yb - ys) * 0.15
        px = (1 - t) ** 2 * (w / 2) + 2 * (1 - t) * t * cx + t * t * x0
        py = (1 - t) ** 2 * yb + 2 * (1 - t) * t * cy + t * t * ys
        pts.append((px, py))
    d.polygon(pts, fill=fill)
    return pts


def badge():
    W, H = 64 * S, 80 * S
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    shield(d, W, H, 1 * S, (12, 10, 10, 235))                 # the dark outline
    body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    db = ImageDraw.Draw(body)
    shield(db, W, H, 4 * S, (255, 255, 255, 255))             # the inner mask
    mask = body.split()[3]
    fill = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    df = ImageDraw.Draw(fill)
    split = int(H * 0.60)
    for y in range(H):  # red top (lighter at the crown), pale band below
        if y < split:
            k = y / split
            c = (int(222 - 40 * k), int(42 - 14 * k), int(32 - 10 * k), 255)
        else:
            k = (y - split) / (H - split)
            c = (int(232 - 22 * k), int(230 - 22 * k), int(222 - 22 * k), 255)
        df.line([(0, y), (W, y)], fill=c)
    df.rectangle([0, split - 1 * S, W, split + 1 * S], fill=(20, 14, 14, 255))  # the divider
    # the emblem: a white eight-point muzzle burst
    cx, cy, ro, ri = W / 2, split * 0.54, W * 0.27, W * 0.11
    pts = []
    for i in range(16):
        a = math.radians(i * 22.5 - 90)
        rr = ro if i % 2 == 0 else ri
        if i % 4 == 2:
            rr = ro * 0.72  # the diagonal spikes shorter: a burst, not a star
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    df.polygon(pts, fill=(250, 246, 236, 255))
    df.ellipse([cx - ri * 0.55, cy - ri * 0.55, cx + ri * 0.55, cy + ri * 0.55], fill=(196, 34, 26, 255))
    # the lower band: a small dark down-chevron (the target is below)
    by = split + (H - split) * 0.30
    cw, ch, th = W * 0.16, H * 0.07, 3.2 * S
    df.line([(W / 2 - cw, by), (W / 2, by + ch), (W / 2 + cw, by)], fill=(40, 30, 30, 255), width=int(th), joint="curve")
    out.paste(fill, (0, 0), mask)
    return out.resize((64, 80), Image.LANCZOS)


def disc():
    W = 32 * S
    out = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.ellipse([1 * S, 1 * S, W - 1 * S, W - 1 * S], fill=(12, 10, 10, 230))
    d.ellipse([3.5 * S, 3.5 * S, W - 3.5 * S, W - 3.5 * S], fill=(238, 88, 30, 255))
    c = W / 2
    r = W * 0.22
    d.ellipse([c - r, c - r, c + r, c + r], outline=(252, 248, 238, 255), width=int(2.4 * S))
    d.ellipse([c - 2.2 * S, c - 2.2 * S, c + 2.2 * S, c + 2.2 * S], fill=(252, 248, 238, 255))
    return out.resize((32, 32), Image.LANCZOS)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "hzm-mohaa-coop-mod"
    d = os.path.join(root, "textures", "hud")
    os.makedirs(d, exist_ok=True)
    tga(badge(), os.path.join(d, "coop_sq_atk_badge.tga"))
    tga(disc(), os.path.join(d, "coop_sq_atk_disc.tga"))
    print("wrote", d)


if __name__ == "__main__":
    main()
