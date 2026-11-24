"""gen_p2_tex.py - smoke & fire Phase 2 procedural sprites (our own, numpy + PIL, deterministic):
  flash001..004  white-hot blast core, additive (alpha = brightness), short spiky rays, 256 px
  ring           ground shockwave / dust ring, RGBA (light tan dust, alpha = a noisy thin annulus), 512 px
  streak         spark / ember streak for `alignstretch`, additive, 64x16 -> written square 64 (the engine stretches it)
Output: docs/tools/assets/fx/pak_p2/textures/coop_fx/fx2/
    python gen_p2_tex.py
"""
import os
import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools", "assets", "fx", "pak_p2",
                   "textures", "coop_fx", "fx2")
OUT = os.path.normpath(OUT)
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(2602)


def fbm(n, oct_=5, seed=0):
    r = np.random.default_rng(seed)
    acc = np.zeros((n, n))
    amp, tot = 1.0, 0.0
    for o in range(oct_):
        s = 4 * 2 ** o
        g = r.random((s + 1, s + 1))
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
        acc += amp * np.asarray(im, float) / 255.0
        tot += amp
        amp *= 0.55
    return acc / tot


def polar(n):
    y, x = np.mgrid[0:n, 0:n]
    c = (n - 1) / 2.0
    dx, dy = (x - c) / c, (y - c) / c
    return np.sqrt(dx * dx + dy * dy), np.arctan2(dy, dx)


def flash():
    n = 256
    r, a = polar(n)
    for k in range(4):
        s = 1.0 - 0.22 * k                     # each frame smaller / dimmer: frame 1 is the brightest
        rays = np.zeros_like(r)
        rr = np.random.default_rng(40 + k)
        for _ in range(9):
            ang = rr.random() * 2 * np.pi
            w = 0.05 + 0.05 * rr.random()
            d = np.abs((a - ang + np.pi) % (2 * np.pi) - np.pi)
            rays = np.maximum(rays, np.exp(-(d / w) ** 2) * np.clip(1 - r / (0.95 * s), 0, 1) ** 1.5)
        core = np.exp(-(r / (0.32 * s)) ** 2)
        halo = np.exp(-(r / (0.62 * s)) ** 2) * 0.45
        v = np.clip(core + halo + 0.28 * rays * (0.6 + 0.4 * fbm(n, 4, 50 + k)), 0, 1) * (1.0 - 0.15 * k)
        v *= np.clip((1 - r) / 0.12, 0, 1)      # nothing at the card edge
        rgb = np.stack([v ** 0.75, v ** 0.95, v ** 1.35], -1)   # white centre, warm rim
        im = np.concatenate([rgb, v[..., None]], -1)
        Image.fromarray((im * 255).astype(np.uint8), "RGBA").save(os.path.join(OUT, "flash%03d.png" % (k + 1)))


def ring():
    n = 512
    r, a = polar(n)
    nz = fbm(n, 6, 7)
    # radial noise breaks the annulus into puffs; inner edge soft, outer edge a little sharper (the wave front)
    rad = 0.78 + 0.07 * (fbm(n, 3, 9) - 0.5)
    d = r - rad
    band = np.where(d < 0, np.exp(-(d / 0.20) ** 2), np.exp(-(d / 0.07) ** 2))
    al = band * np.clip(0.35 + 1.1 * (nz - 0.35), 0, 1)
    al *= np.clip((1 - r) / 0.06, 0, 1)
    al = np.clip(al * 1.15, 0, 1)
    shade = 0.80 + 0.25 * (nz - 0.5)
    rgb = np.stack([shade * 1.0, shade * 0.93, shade * 0.84], -1).clip(0, 1)
    im = np.concatenate([rgb, al[..., None]], -1)
    Image.fromarray((im * 255).astype(np.uint8), "RGBA").save(os.path.join(OUT, "ring.png"))


def streak():
    n = 64
    y, x = np.mgrid[0:n, 0:n]
    c = (n - 1) / 2.0
    dx, dy = (x - c) / c, (y - c) / c
    v = np.exp(-(dx / 0.75) ** 2 - (dy / 0.16) ** 2)
    v *= np.clip(1 - np.abs(dx), 0, 1)
    rgb = np.stack([v ** 0.6, v ** 0.9, v ** 1.6], -1)
    im = np.concatenate([rgb, v[..., None]], -1)
    Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8), "RGBA").save(os.path.join(OUT, "streak.png"))


flash()
ring()
streak()
print("wrote", OUT, sorted(os.listdir(OUT)))
