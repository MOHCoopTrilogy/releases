"""gen_char.py <outdir> [--px 512] [--n 4] - procedural BURNT-GROUND decals for the living fire (PLAN 6b / 6c stage 4,
charring; our own art, no third-party pixels). Unlike a blast scorch (gen_scorch.py: soot spray, blown-clean centre),
a fire burns a patch from the inside: a charcoal-black core with grey-white ash drifts in it, a brown singed ring
where the grass / wood only browned, and a ragged, lobed outline that follows the fuel - no radial spray.
RGBA, straight alpha, colour bled into the clear border (no dark fringe under filtering). Deterministic per variant.
Also writes <outdir>/char_sheet.jpg (every variant over grass-, dirt- and plank-coloured ground) for QA.

    python gen_char.py H:/hzm_work/smokefire/char --px 512 --n 4
"""
import argparse
import os

import numpy as np
from PIL import Image


def fbm(n, seed, octaves=6, base=3):
    rng = np.random.default_rng(seed)
    acc = np.zeros((n, n), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        g = base * (2 ** o)
        small = rng.random((g + 1, g + 1)).astype(np.float32)
        img = np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) / 255.0
        acc += amp * img
        tot += amp
        amp *= 0.5
    return acc / tot


def variant(n, seed):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    c = (n - 1) / 2.0
    dx, dy = (x - c) / c, (y - c) / c
    r = np.sqrt(dx * dx + dy * dy)
    th = np.arctan2(dy, dx)
    rng = np.random.default_rng(seed)
    # lobed outline: a few low harmonics (the fuel's shape) + fbm warp
    lobes = np.zeros_like(th)
    for k in (2, 3, 5, 7):
        lobes += rng.uniform(0.02, 0.05) * np.sin(k * th + rng.uniform(0, 6.28))
    warp = (fbm(n, seed + 1, base=4) - 0.5) * 0.22
    rr = r / (0.97 + lobes) + warp
    edge = np.clip((1.0 - rr) / 0.35, 0, 1)                     # 0 outside -> 1 inside, feathered
    edge = edge * edge * (3 - 2 * edge)
    core = np.clip((0.62 - rr) / 0.35, 0, 1) ** 0.8                      # the fully burnt middle
    n1 = fbm(n, seed + 2, base=6)
    n2 = fbm(n, seed + 3, base=12)
    # ash: pale drifts where the fuel burned out completely, mostly in the core
    ash = np.clip((n1 - 0.55) * 4.0, 0, 1) * core * 0.85
    ash *= np.clip((n2 - 0.35) * 3.0, 0, 1)
    # colour layers (linear 0..1): singed brown ring -> charcoal core -> ash
    singe = np.array([0.13, 0.085, 0.045], np.float32)
    charc = np.array([0.055, 0.045, 0.038], np.float32)
    ashc = np.array([0.42, 0.40, 0.37], np.float32)
    t = core[..., None]
    rgb = singe * (1 - t) + charc * t
    rgb = rgb * (0.75 + 0.5 * n2[..., None])                     # mottling
    rgb = rgb * (1 - ash[..., None]) + ashc * ash[..., None] * (0.8 + 0.4 * n1[..., None])
    # alpha: the singed ring is a stain, the core opaque soot, broken by noise near the rim
    a = edge * (0.62 + 0.3 * core) * np.clip(0.72 + (n2 - 0.5) * 1.4 + core, 0, 1)
    a = np.clip(a, 0, 0.92)
    # bleed colour into the clear border (straight alpha)
    m = a > 0.02
    mean = rgb[m].mean(0) if m.any() else charc
    rgb = np.where(m[..., None], rgb, mean)
    return np.concatenate([np.clip(rgb, 0, 1), a[..., None]], -1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--px", type=int, default=512)
    ap.add_argument("--n", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tiles = []
    grounds = [(0.20, 0.27, 0.12), (0.33, 0.27, 0.20), (0.42, 0.31, 0.19)]
    for i in range(a.n):
        v = variant(a.px, 9100 + 37 * i)
        img = Image.fromarray((v * 255 + 0.5).astype(np.uint8), "RGBA")
        img.save(os.path.join(a.out, "char_%s.tga" % "abcdefgh"[i]))
        row = []
        for gcol in grounds:
            g = np.ones((a.px, a.px, 3), np.float32) * np.array(gcol, np.float32)
            g *= 0.85 + 0.3 * fbm(a.px, 77 + i, base=24)[..., None]
            al = v[..., 3:]
            row.append(g * (1 - al) + v[..., :3] * al)
        tiles.append(np.concatenate(row, 1))
    sheet = np.concatenate(tiles, 0)
    Image.fromarray((np.clip(sheet, 0, 1) * 255).astype(np.uint8)).resize(
        (sheet.shape[1] // 2, sheet.shape[0] // 2), Image.LANCZOS).save(os.path.join(a.out, "char_sheet.jpg"), quality=90)
    print("gen_char: %d variants -> %s" % (a.n, a.out))


if __name__ == "__main__":
    main()
