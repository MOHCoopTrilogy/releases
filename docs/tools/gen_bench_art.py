#!/usr/bin/env python3
"""gen_bench_art.py - the drawn art of the Bench (felt table, oak edge, paper, tags, buttons): made here from numbers, nothing downloaded.

    python docs/tools/gen_bench_art.py build      writes the pictures (docs/tools/assets/bench/, not in git) and packs them as
                                                  <mod>/zzzzzzzzzz_coop_bench.pk3
    python docs/tools/gen_bench_art.py check      the pak on disk holds exactly the pictures the four screens ask for, drawn by THIS version

Ships in its own pak: a new file under textures/ of the mod tree would re-hash the 1.3 GB assets pak (bug-3251). One picture per
(kind, width, height) used by gen_bench_urc.py, drawn at 6 x 4.5 pixels per menu unit (1:1 at 2160p) so corners and eyelets keep their shape on
a 16:9 screen, then stored at a power-of-two size.
"""
import os
import sys
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets", "bench", "textures", "mohmenu", "bench")
SX, SY = 6.0, 4.5
C = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
STYLE = {                       # top colour, bottom colour, border, corner radius, top light
    "btn": ("#41352f", "#2b221e", "#15100d", 9, 26),
    "btnhot": ("#5b4a41", "#3d312b", "#15100d", 9, 34),
    "tabon": ("#f0bd48", "#cf952a", "#6b4a10", 9, 40),
    "go": ("#3f7a4c", "#2a5535", "#152d1b", 9, 36),
    "gohot": ("#4f9460", "#356a43", "#152d1b", 9, 40),
}


def pot(v):
    p = 1
    while p < v * 0.75:
        p *= 2
    return min(p, 1024)


def lerp(a, b, t):
    return a + (b - a) * t


def noise(h, w, seed, blur=0):
    if blur > 4:                               # slow unevenness: a few random points, smoothly joined (8-bit blurs show as squares)
        g = np.random.default_rng(seed).normal(0, 1, (max(4, h // (blur * 3)), max(4, w // (blur * 3)))).astype(np.float32)
        n = np.asarray(Image.fromarray(g, "F").resize((w, h), Image.BICUBIC))
        return n / (n.std() + 1e-6)
    n = np.random.default_rng(seed).normal(0, 1, (h, w)).astype(np.float32)
    if blur:
        im = Image.fromarray(np.uint8(np.clip(n * 32 + 128, 0, 255))).filter(ImageFilter.GaussianBlur(blur))
        n = (np.asarray(im).astype(np.float32) - 128)
        n = n / (n.std() + 1e-6)
    return n


def rounded(w, h, r, ss=2):
    im = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255


GAMMA = 1.35                    # the game brightens menu pictures by r_gamma (1.35 .. 1.6): drawn darker by that, they look as designed
dim = lambda rgb: 255 * (np.clip(rgb, 0, 255) / 255.0) ** GAMMA


def save(name, rgb, a=None):
    h, w = rgb.shape[:2]
    im = Image.fromarray(np.uint8(dim(rgb)))
    if a is not None:
        im.putalpha(Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255)))
    im = im.resize((pot(w), pot(h)), Image.LANCZOS)
    im.save(os.path.join(OUT, name))


def felt():
    """the whole screen: olive felt with a warm lamp spot and a dark rim, the oak table edge from y = 433"""
    W, H = 2048, 1024
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = x / W, y / H
    d = np.sqrt(((u - .54) / .80) ** 2 + ((v - .42) / .92) ** 2)
    a, b, c = [np.array(C(q), np.float32) for q in ("#565b45", "#363a2c", "#1b1d16")]
    t = np.clip(d / .62, 0, 1)[..., None]
    t2 = np.clip((d - .55) / .55, 0, 1)[..., None]
    col = lerp(lerp(a, b, t), c, t2 ** 1.1)
    spot = np.exp(-(((u - .55) / .26) ** 2 + ((v - .40) / .36) ** 2))[..., None]
    col += spot * np.array([33, 29, 12], np.float32)
    # cloth: fine fibre + a faint weave + slow unevenness
    fib = noise(H, W, 1, .7) * 2.6 + noise(H, W, 2, 0) * 1.6 + noise(H, W, 3, 60) * 2.2
    weave = np.sin(x * 2 * np.pi / 4) * np.sin(y * 2 * np.pi / 4) * .8
    col += (fib + weave)[..., None] * np.array([1, 1.02, .86], np.float32)
    # oak edge
    e = int(round(433 / 480 * H))
    hh = H - e
    ty = np.clip((y[e:] - e) / hh, 0, 1)
    stops = [(0, "#a3763f"), (.10, "#7d5328"), (.22, "#6b4520"), (1, "#54351a")]
    oak = np.zeros((hh, W, 3), np.float32)
    for k in range(3):
        oak[..., k] = np.interp(ty, [s[0] for s in stops], [C(s[1])[k] for s in stops])
    grain = np.asarray(Image.fromarray(np.uint8(np.clip(noise(hh, 48, 5, 0) * 40 + 128, 0, 255))).resize((W, hh), Image.BICUBIC)).astype(np.float32) - 128
    fine = np.asarray(Image.fromarray(np.uint8(np.clip(noise(hh, 256, 6, 0) * 40 + 128, 0, 255))).resize((W, hh), Image.BICUBIC)).astype(np.float32) - 128
    oak += (grain * .11 + fine * .05)[..., None]
    oak *= (1 - .22 * np.abs(u[e:] - .5)[..., None])
    col[e:] = oak
    col[e:e + 4] = np.array(C("#c59a5e"), np.float32)
    col[e + 4:e + 7] = col[e + 4:e + 7] * .55 + np.array(C("#c59a5e"), np.float32) * .3
    for k in range(18):                        # the edge throws a soft line on the cloth
        col[e - 1 - k] *= 1 - .45 * (1 - k / 18.0) ** 2
    Image.fromarray(np.uint8(dim(col))).save(os.path.join(OUT, "felt.jpg"), quality=93, subsampling=0)


def button(kind, w, h):
    top, bot, bor, rad, light = STYLE[kind]
    W, H = int(w * SX), int(h * SY)
    m = 6                                      # room for the shadow
    a = rounded(W - 2 * m, H - 2 * m, rad)
    t = np.linspace(0, 1, H - 2 * m)[:, None, None]
    col = lerp(np.array(C(top), np.float32), np.array(C(bot), np.float32), t) * np.ones((1, W - 2 * m, 1), np.float32)
    col += noise(H - 2 * m, W - 2 * m, 7, .6)[..., None] * 1.2
    col[3:6, 6:-6] += light
    col[-6:-3, 6:-6] -= 10
    inner = np.zeros_like(a)
    inner[3:-3, 3:-3] = rounded(W - 2 * m - 6, H - 2 * m - 6, max(rad - 3, 1))
    col = col * inner[..., None] + np.array(C(bor), np.float32) * (1 - inner[..., None])
    A = np.zeros((H, W), np.float32)
    A[m:-m, m:-m] = a
    sh = np.asarray(Image.fromarray(np.uint8(np.roll(A, 3, 0) * 255)).filter(ImageFilter.GaussianBlur(4))).astype(np.float32) / 255 * .55
    rgb = np.zeros((H, W, 3), np.float32)
    rgb[m:-m, m:-m] = col
    al = A + sh * (1 - A)
    rgb = rgb * (A / np.maximum(al, 1e-4))[..., None]
    save("%s_%dx%d.tga" % (kind, w, h), rgb, al)


def paper(kind, w, h):
    """cream card (kind paper) or tag (kind tag: brass eyelet at the left)"""
    W, H = int(w * SX), int(h * SY)
    m = 8
    pw, ph = W - 2 * m, H - 2 * m
    y, x = np.mgrid[0:ph, 0:pw].astype(np.float32)
    t = np.clip((x / pw * .55 + y / ph * .45), 0, 1)[..., None]
    a, b = ("#ecdfbf", "#dccb9f") if kind == "paper" else ("#eadcb8", "#d6c394")
    col = lerp(np.array(C(a), np.float32), np.array(C(b), np.float32), t)
    col += (noise(ph, pw, 11, 1.0) * 1.3 + noise(ph, pw, 12, 30) * 1.8)[..., None]
    edge = np.minimum(np.minimum(x, pw - 1 - x), np.minimum(y, ph - 1 - y))
    col *= (1 - .10 * np.clip(1 - edge / 16, 0, 1) ** 2)[..., None]
    A0 = rounded(pw, ph, 6)
    if kind == "tag":
        cx, cy, ro, ri = 38, ph / 2, 22.0, 13.0
        d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
        ring = np.clip(ro - d + .5, 0, 1)[..., None]
        shade = 1 + .30 * ((cy - y) / ro)[..., None] - .10 * ((x - cx) / ro)[..., None]
        col = col * (1 - ring) + np.array(C("#b08a4c"), np.float32) * np.clip(shade, .55, 1.45) * ring
        hole = np.clip(ri - d + .5, 0, 1)
        col = col * (1 - hole[..., None]) + np.array(C("#2c2f23"), np.float32) * hole[..., None]
    A = np.zeros((H, W), np.float32)
    A[m:-m, m:-m] = A0
    sh = np.asarray(Image.fromarray(np.uint8(np.roll(A, 5, 0) * 255)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32) / 255 * .60
    rgb = np.zeros((H, W, 3), np.float32)
    rgb[m:-m, m:-m] = col
    al = A + sh * (1 - A)
    save("%s_%dx%d.tga" % (kind, w, h), rgb * (A / np.maximum(al, 1e-4))[..., None], al)


def panel(kind, w, h):
    """card (see-through dark), sel (yellow frame), strip (dark), rowp (list row on paper), rowon (chosen row), field (white paper)"""
    fill, fa, bor, ba, bw = {"card": ("#14160f", .50, "#0c0d08", .70, 3), "sel": ("#fac747", .17, "#fac747", 1.0, 5), "strip": ("#0e0c09", .80, "#0a0806", .85, 2),
                             "rowp": ("#a08a58", .22, "#8d7847", .60, 3), "rowon": ("#f0bd48", 1.0, "#8a6015", 1.0, 5), "field": ("#fffaf0", 1.0, "#6b4a20", 1.0, 3),
                             "hover": ("#ffe9a8", .10, "#ffe9a8", .35, 3)}[kind]
    W, H = int(w * SX), int(h * SY)
    o, i = rounded(W, H, 9), np.zeros((H, W), np.float32)
    i[bw:-bw, bw:-bw] = rounded(W - 2 * bw, H - 2 * bw, max(9 - bw, 2))
    rim = np.clip(o - i, 0, 1)
    al = i * fa + rim * ba
    f, b = np.array(C(fill), np.float32), np.array(C(bor), np.float32)
    rgb = (f * (i * fa)[..., None] + b * (rim * ba)[..., None]) / np.maximum(al, 1e-4)[..., None]
    save("%s_%dx%d.tga" % (kind, w, h), rgb, al)


def shadow():
    y, x = np.mgrid[0:64, 0:256].astype(np.float32)
    d = np.sqrt(((x - 127.5) / 127.5) ** 2 + ((y - 31.5) / 31.5) ** 2)
    a = np.clip(1 - d, 0, 1) ** 1.4 * .62
    save("shadow.tga", np.zeros((64, 256, 3), np.float32), a)


def lock():
    """a small brass padlock (own drawing)"""
    S = 256
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.arc([70, 24, 186, 170], 180, 360, fill=(196, 190, 176, 255), width=24)
    d.rectangle([70, 92, 93, 130], fill=(196, 190, 176, 255))
    d.rectangle([163, 92, 186, 130], fill=(196, 190, 176, 255))
    d.rounded_rectangle([42, 112, 214, 236], 20, fill=(74, 52, 20, 255))
    d.rounded_rectangle([50, 118, 206, 228], 15, fill=(214, 166, 74, 255))
    d.rectangle([58, 124, 198, 136], fill=(240, 204, 122, 255))
    d.ellipse([112, 150, 144, 182], fill=(58, 38, 12, 255))
    d.polygon([(121, 172), (135, 172), (141, 208), (115, 208)], fill=(58, 38, 12, 255))
    im.resize((64, 64), Image.LANCZOS).save(os.path.join(OUT, "lock.tga"))


def build(want):
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        os.remove(os.path.join(OUT, f))
    felt()
    shadow()
    lock()
    for k, w, h in sorted(want):
        (button if k in STYLE else paper if k in ("paper", "tag") else panel)(k, w, h)
    n = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
    print("bench art: %d pictures, %.1f MB" % (len(os.listdir(OUT)), n / 1e6))


def stamp(want):
    """what the pictures depend on: this file and the list of sizes"""
    import hashlib
    src = open(os.path.abspath(__file__), "rb").read().replace(b"\r\n", b"\n")
    return hashlib.sha256(src + repr(sorted(want)).encode()).hexdigest()


def main():
    import gen_bench_urc as gu
    gu.build([1, 8, 21], 3)
    mod = os.environ.get("HZM_MOD") or os.path.join(HERE, "..", "..", "hzm-mohaa-coop-mod")
    p = os.path.join(mod, "zzzzzzzzzz_coop_bench.pk3")
    names = sorted(["felt.jpg", "shadow.tga", "lock.tga"] + ["%s_%dx%d.tga" % a for a in gu.ART])
    if "check" in sys.argv:
        ok = False
        if os.path.isfile(p):
            with zipfile.ZipFile(p) as z:
                ok = z.comment.decode() == stamp(gu.ART) and sorted(z.namelist()) == ["textures/mohmenu/bench/" + n for n in names]
        print("bench art: %s" % ("%d pictures, up to date" % len(names) if ok else "STALE or missing - python docs/tools/gen_bench_art.py build"))
        return 0 if ok else 1
    build(gu.ART)
    assert sorted(os.listdir(OUT)) == names
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.comment = stamp(gu.ART).encode()
        for f in names:
            zi = zipfile.ZipInfo("textures/mohmenu/bench/" + f, (2026, 12, 23, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, open(os.path.join(OUT, f), "rb").read())
    print("wrote", p, os.path.getsize(p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
