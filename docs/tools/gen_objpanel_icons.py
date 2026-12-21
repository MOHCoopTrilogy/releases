#!/usr/bin/env python3
"""gen_objpanel_icons.py - the objectives panel's icons and plate corners (v1.10.110, cgame cg_coopobjpanel.c).

    python docs/tools/gen_objpanel_icons.py build [mod_root]   write hzm-mohaa-coop-mod/ui/hzm_objpanel/*.tga
    python docs/tools/gen_objpanel_icons.py check [mod_root]   exit 1 if any file on disk differs from what build writes

White art in the ALPHA channel only (cgame tints every one with R_SetColor), 16x supersampled coverage, so edges are
anti-aliased. They live under ui/ (the CODE pak bucket), not textures/, so a new icon never touches the 1.3 GB tex pak.
Icons are 64x64 drawn at ~16 px (1080p) - registered WITH mips (R_RegisterShader) so the minification is smooth.
The two corner quarters are 32x32: the plate's rounded corner (fill) and its hairline (ring, 1/6 of the radius thick,
= 1 px at the 1080p 6 px radius). TGA rows are written bottom-up (TRAPS T2: the loader ignores the top-down bit).
*.tga is gitignored in the mod: `git add -f` new files.
"""
import math, os, sys

import numpy as np

SS = 4  # 4x4 = 16 samples per pixel


def coverage(n, fn):
    """n x n alpha (0..255) from fn(x, y) -> bool over a supersampled grid; x, y in texel units, y DOWN."""
    k = np.arange(n * SS) + 0.5
    xs, ys = np.meshgrid(k / SS, k / SS)
    m = fn(xs, ys).astype(np.float64)
    m = m.reshape(n, SS, n, SS).mean(axis=(1, 3))
    return np.clip(np.round(m * 255.0), 0, 255).astype(np.uint8)


def seg_dist(x, y, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0.0, 1.0)
    return np.hypot(x - (ax + t * dx), y - (ay + t * dy))


def ring(x, y, cx, cy, r, w):
    d = np.hypot(x - cx, y - cy)
    return (d <= r + w * 0.5) & (d >= r - w * 0.5)


def icon_check(x, y):
    p = [(15.0, 33.0), (27.0, 45.0), (49.0, 20.0)]
    w = 8.0
    return (seg_dist(x, y, p[0], p[1]) <= w * 0.5) | (seg_dist(x, y, p[1], p[2]) <= w * 0.5)


def icon_ring(x, y):
    return ring(x, y, 32, 32, 21.0, 6.0)


def icon_target(x, y):
    return ring(x, y, 32, 32, 23.0, 5.5) | (np.hypot(x - 32, y - 32) <= 9.0)


def icon_dash(x, y):
    r = ring(x, y, 32, 32, 21.0, 6.0)
    ang = (np.degrees(np.arctan2(y - 32, x - 32)) + 360.0 + 11.25) % 45.0
    return r & (ang < 26.0)  # 8 dashes, 26 deg on / 19 off, the gaps centred on the 8 compass points


def corner_fill(x, y):
    return np.hypot(x - 32, y - 32) <= 32.0


def corner_line(x, y):
    d = np.hypot(x - 32, y - 32)
    return (d <= 32.0) & (d >= 32.0 - 32.0 / 6.0)


ART = [("op_check", 64, icon_check), ("op_ring", 64, icon_ring), ("op_target", 64, icon_target),
       ("op_dash", 64, icon_dash), ("op_cfill", 32, corner_fill), ("op_cline", 32, corner_line)]


def tga_bytes(alpha):
    h, w = alpha.shape
    head = bytes([0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, w & 255, w >> 8, h & 255, h >> 8, 32, 8])  # 8 alpha bits, bottom-up
    px = np.zeros((h, w, 4), np.uint8)
    px[..., 0:3] = 255
    px[..., 3] = alpha
    return head + px[::-1].tobytes()  # BGRA, bottom row first


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    here = os.path.dirname(os.path.abspath(__file__))
    mod = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "..", "..", "hzm-mohaa-coop-mod")
    out = os.path.join(mod, "ui", "hzm_objpanel")
    bad = 0
    for name, n, fn in ART:
        data = tga_bytes(coverage(n, fn))
        p = os.path.join(out, name + ".tga")
        if mode == "build":
            os.makedirs(out, exist_ok=True)
            with open(p, "wb") as f:
                f.write(data)
            print("wrote", p, len(data))
        else:
            cur = open(p, "rb").read() if os.path.exists(p) else b""
            if cur != data:
                print("DRIFT", p)
                bad = 1
    if mode != "build":
        print("OK" if not bad else "check FAILED: run build")
    sys.exit(bad)


if __name__ == "__main__":
    main()
