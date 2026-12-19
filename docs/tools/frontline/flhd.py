#!/usr/bin/env python3
"""[flfix2] Tier-1 texture pass (user approved 2026-11-11, docs/proposals/flpolish_2026-11-10/TEXTURES.md).

Two treatments, both listed per level in fl_levels.json "hd":

  "swap"    homogeneous, tiling materials (cobbles, earth, slates, planks, rough stone) are redrawn with a CC0
            texture shipped beside the converter (hd/<asset>.jpg, Poly Haven, see hd/CREDITS.txt): see bake(). The
            new detail is tinted to the disc texture's mean colour and carries the disc texture's own low-frequency
            stains and patches, so the surface keeps its dirt instead of looking newly built. Geometry and texture
            coordinates are not touched.
  "cutout"  alpha-tested tree / bush cards: 4x Lanczos of the disc's own image, done here on the player's machine.
            The leaf colour is bled into the clear texels first, so the resample cannot pull the key colour into the
            edge (no dark or magenta halo), and the alpha is resampled with the colour so the cut edge is round
            instead of stair-stepped. No learned upscaler: nothing is invented.

Nothing disc-derived leaves the player's machine; a missing hd file or any failure keeps the disc's texture.
Runs on the converter's `files` dict just before the pak is written.
"""
import io
import os

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
HD_DIR = os.path.join(HERE, "hd")


def _tga(im):
    b = io.BytesIO()
    im.save(b, "TGA")
    return b.getvalue()


def tint(new_rgb, orig_mean, contrast=0.85):
    """the CC0 image carrying the original's mean colour; a little of its contrast is taken off so a sharp 1k
    texture does not read harsher than the soft level around it"""
    a = np.asarray(new_rgb, np.float64)
    m = a.reshape(-1, 3).mean(0)
    o = np.asarray(orig_mean, np.float64)
    a = (a - m) * contrast * (o.mean() / max(m.mean(), 1.0)) ** 0.5 + m * (o / np.maximum(m, 1.0))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def bleed(im, rounds=8):
    """RGBA cut-out: push the opaque texels' colour outwards into the clear ones (alpha untouched)"""
    a = np.asarray(im, np.float64)
    al = (a[:, :, 3:4] > 127).astype(np.float64)
    rgb = a[:, :, :3] * al
    w = al.copy()
    for _ in range(rounds):
        p = np.asarray(Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(1)), np.float64)
        q = np.asarray(Image.fromarray(np.clip(w[:, :, 0] * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(1)),
                       np.float64)[:, :, None] / 255.0
        fill = np.where(q > 1e-3, p / np.maximum(q, 1e-3), 0.0)
        got = w > 0.5
        rgb = np.where(got, rgb, fill)
        w = np.where(got, w, (q > 1e-3).astype(np.float64))
    rgb = np.where(w > 0.5, rgb, a[:, :, :3])
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a[:, :, 3]]).astype(np.uint8), "RGBA")


def upscale_cutout(im, k=4):
    im = bleed(im.convert("RGBA"))
    big = im.resize((im.width * k, im.height * k), Image.LANCZOS)
    rgb = big.convert("RGB").filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    rgb.putalpha(big.getchannel("A"))
    return rgb


def _wrap_blur(im, sigma):
    """Gaussian blur of a tiling image that wraps at the edges"""
    w, h = im.size
    big = Image.new("RGB", (3 * w, 3 * h))
    for x in range(3):
        for y in range(3):
            big.paste(im, (x * w, y * h))
    return big.filter(ImageFilter.GaussianBlur(sigma)).crop((w, h, 2 * w, 2 * h))


def _profile(p, n, soft):
    """a periodic 1-D darkening profile (1 = none) resampled to n samples: nearest, then a short wrapped box so
    the joint keeps a hard edge without stair steps"""
    x = ((np.arange(n) + 0.5) * len(p) / n).astype(int) % len(p)
    q = p[x]
    r = max(1, int(round(soft * n / len(p))))
    k = np.ones(2 * r + 1) / (2 * r + 1)
    return np.convolve(np.concatenate([q[-r:], q, q[:r]]), k, "valid")


def lay_lines(out, o, k):
    """[anvil 1_3 HD] the disc texture's straight joints (slab joints, formwork seams, sheet laps, string courses)
    laid over a swap: rows and columns whose MEDIAN texel is darker than its neighbourhood are joints, the rest is
    noise and is left alone (rows / columns lighter than their neighbourhood - sheet laps, ridges - likewise kept).
    Only full-length straight lines, so nothing of the disc's 128 px
    blockiness comes back - the joints stay exactly where the level's geometry expects them."""
    lum = np.asarray(o.convert("L"), np.float64)
    bl = np.asarray(_wrap_blur(o, 2.0).convert("L"), np.float64)
    hp = lum / np.maximum(bl, 1.0)

    def coherent(p):
        # dark joints AND bright laps / ridges (corrugated sheet seams read as a light line, QA 2026-11-23)
        return np.where((p < 0.95) | (p > 1.05), p, 1.0)
    W, H = out.size
    r = _profile(coherent(np.median(hp, axis=1)), H, 0.15)[:, None]
    c = _profile(coherent(np.median(hp, axis=0)), W, 0.15)[None, :]
    f = (1.0 + k * (np.clip(r, 0.35, 1.8) - 1.0)) * (1.0 + k * (np.clip(c, 0.35, 1.8) - 1.0))
    return Image.fromarray(np.clip(np.asarray(out, np.float64) * f[:, :, None], 0, 255).astype(np.uint8), "RGB")


def flatten(tile, k=1.0, frac=0.12):
    """[flwire .108, user 2026-12-19] the CC0 tile's own low frequency (its light / dark patches, which repeat at the
    tile period and read as bands on a long wall) divided out before tiling; the level's own low frequency comes back
    with the overlay"""
    a = np.asarray(tile.convert("RGB"), np.float64)
    bl = np.asarray(_wrap_blur(tile.convert("RGB"), max(2.0, frac * tile.width)), np.float64)
    m = a.reshape(-1, 3).mean(0)
    f = a / np.maximum(bl, 1.0) * m
    return Image.fromarray(np.clip(a + k * (f - a), 0, 255).astype(np.uint8), "RGB")


def detile(tile, Wp, Hp, seed):
    """[flwire .108, user 2026-12-19] Wp x Hp of the CC0 material without a lattice: cells of the source taken at random
    (wrapped) offsets, randomly mirrored, laid at 0.6 of their size and blended with a raised-cosine window, so no
    feature of the source sits on a regular grid"""
    rng = np.random.RandomState(seed & 0x7FFFFFFF)
    a = np.asarray(tile.convert("RGB"), np.float64)
    S = min(a.shape[0], a.shape[1])
    step = max(4, int(S * 0.6))
    win1 = 0.5 - 0.5 * np.cos(2 * np.pi * (np.arange(S) + 0.5) / S)
    win = np.outer(win1, win1)[:, :, None] + 1e-4
    acc = np.zeros((Hp + 2 * S, Wp + 2 * S, 3))
    wsum = np.zeros((Hp + 2 * S, Wp + 2 * S, 1))
    for y in range(0, Hp + 2 * S - S + 1, step):
        for x in range(0, Wp + 2 * S - S + 1, step):
            c = np.roll(np.roll(a, -rng.randint(a.shape[0]), 0), -rng.randint(a.shape[1]), 1)[:S, :S]
            if rng.rand() < 0.5:
                c = c[:, ::-1]
            if rng.rand() < 0.5:
                c = c[::-1, :]
            acc[y:y + S, x:x + S] += c * win
            wsum[y:y + S, x:x + S] += win
    out = acc / np.maximum(wsum, 1e-6)
    return Image.fromarray(np.clip(out[S:S + Hp, S:S + Wp], 0, 255).astype(np.uint8), "RGB")


def lay_profile(out, o, k, axes="both"):
    """[flwire .108, user 2026-12-19] the disc texture's straight structure at every width - panel joints AND the wider
    ledge strips the joint finder (lay_lines, 2-texel scale) misses: the median of each row / column against a heavy
    1-D smoothing of that profile, so only what runs the full length comes back (no disc blockiness)"""
    lum = np.asarray(o.convert("L"), np.float64)

    def prof(p):
        n = len(p)
        r = max(2, n // 4)
        q = np.concatenate([p[-r:], p, p[:r]])
        g = np.exp(-0.5 * (np.arange(-r, r + 1) / (r / 2.0)) ** 2)
        sm = np.convolve(q, g / g.sum(), "valid")
        return np.clip(p / np.maximum(sm, 1.0), 0.35, 1.8)
    W, H = out.size
    r = _profile(prof(np.median(lum, axis=1)), H, 0.3)[:, None]
    c = _profile(prof(np.median(lum, axis=0)), W, 0.3)[None, :]
    if axes == "rows":       # horizontal structure only (a0f00: courses and the ledge strip, no vertical joints)
        c = np.ones_like(c)
    elif axes == "cols":     # vertical structure only (c5_135580: the pillar edges)
        r = np.ones_like(r)
    f = (1.0 + k * (r - 1.0)) * (1.0 + k * (c - 1.0))
    return Image.fromarray(np.clip(np.asarray(out, np.float64) * f[:, :, None], 0, 255).astype(np.uint8), "RGB")


def lay_rough(out, o, k):
    """[flwire .108, user 2026-12-19] the disc texture's rough courses (a0f00's bottom ledge strip is a band of coarse
    speckle, not a darker line): the swap's own fine detail scaled row by row by the disc row's texel spread against
    the texture's median spread, so the strip reads rough where the disc is rough"""
    lum = np.asarray(o.convert("L"), np.float64)
    sd = lum.std(axis=1)
    g = np.clip(sd / max(np.median(sd), 1.0), 0.5, 4.0) ** k
    W, H = out.size
    gy = _profile(g, H, 0.5)[:, None, None]
    a = np.asarray(out, np.float64)
    bl = np.asarray(out.filter(ImageFilter.GaussianBlur(max(1.0, W / 256.0))), np.float64)
    return Image.fromarray(np.clip(bl + (a - bl) * gy, 0, 255).astype(np.uint8), "RGB")


def phys_tile(tile, ph):
    """[flwire 3_1 HD 2026-12-18, user 'Both'] the CC0 image laid at its own real size over the disc tile's real extent:
    ph = {"tile_m": [metres per U, metres per V] measured on the map's own surfaces, "size_cm": [w, h] of the CC0 image}.
    One disc repeat then holds tile_m / size the CC0 repeats on each axis (not rounded, not squared), as on the review
    sheet (H:/hzm_work/discwire/fl/tex31/nijmegen_cc0_sheet.jpg); capped at 2048 px on the long side."""
    tile = tile.convert("RGB")
    tu, tv = [float(v) for v in ph["tile_m"]]
    cx, cy = [float(v) for v in ph["size_cm"]]
    if ph.get("rot"):        # the CC0 image turned 90 degrees (planks / tread run the disc's way); its size turns with it
        tile = tile.rotate(90, expand=True)
        cx, cy = cy, cx
    ppm = tile.width / (cx / 100.0)
    Wp, Hp = max(8, int(tu * ppm)), max(8, int(tv * ppm))
    if float(ph.get("flatten", 0)) > 0:
        tile = flatten(tile, float(ph["flatten"]))
    if ph.get("detile"):
        big = detile(tile, Wp, Hp, int(ph.get("_seed", 1)))
    else:
        a = np.asarray(tile)
        reps = (int(np.ceil(Hp / a.shape[0])) + 1, int(np.ceil(Wp / a.shape[1])) + 1, 1)
        big = Image.fromarray(np.tile(a, reps)[:Hp, :Wp])
    k = min(1.0, 2048.0 / max(Wp, Hp))
    if k < 1.0:
        big = big.resize((max(8, int(Wp * k)), max(8, int(Hp * k))), Image.LANCZOS)
    return big


def bake(orig, tile, sw):
    """One repeat of the DISC texture, redrawn with the CC0 material: the new tile is repeated `repeat` times inside
    it (so the surfaces' texture coordinates stay the disc's), laid in `rows` offset courses when the original is
    built that way, and the original's own low-frequency colour (its stains, moss, dirt, lichen - a blur of the disc
    texture divided by its mean) is multiplied over it. The detail is new; where it is light and dark is the level's."""
    if "phys" in sw:
        tile = phys_tile(tile, dict(sw["phys"], detile=sw.get("detile", 0), flatten=sw.get("flatten", 0),
                                    _seed=sw.get("_seed", 1)))
        sw = dict(sw, repeat=[1, 1])
    rx, ry = int(sw["repeat"][0]), int(sw["repeat"][1])
    rows = int(sw.get("rows", 1))
    o = orig.convert("RGB")
    mean = np.asarray(o, np.float64).reshape(-1, 3).mean(0)
    tile = tile.convert("RGB")
    k_hi = float(sw.get("mortar", 1.0))
    if k_hi < 1.0:
        # [user 2026-11-15, dark_brick_wall on 4aa80] mortar toned down toward the original's dark joints: the CC0 tile's
        # light end (above its 70th percentile luminance) compressed by `mortar`, so the joints stop reading bright
        ta = np.asarray(tile, np.float64)
        lum = ta @ np.array([0.299, 0.587, 0.114])
        p = np.percentile(lum, 70)
        k = np.where(lum > p, (p + (lum - p) * k_hi) / np.maximum(lum, 1.0), 1.0)
        tile = Image.fromarray(np.clip(ta * k[:, :, None], 0, 255).astype(np.uint8), "RGB")
    t = tint(tile, mean)
    px = min(1024, max(256, 4096 // max(rx, ry)))
    if "out" in sw:                                  # [anvil 1_3 HD] long-side cap of the baked texture (texture memory)
        px = max(128, min(px, int(sw["out"]) // max(rx, ry)))
    tw, th = px, px
    if sw.get("aspect"):                             # [flwire .108] the disc texture's own aspect (256 x 128 -> 1024 x 512)
        if o.width >= o.height:
            th = max(8, int(round(px * o.height / float(o.width))))
        else:
            tw = max(8, int(round(px * o.width / float(o.height))))
    t = t.resize((tw, th), Image.LANCZOS)
    W, H = tw * rx, th * ry
    out = Image.new("RGB", (W, H))
    for x in range(rx):
        for y in range(ry):
            out.paste(t, (x * tw, y * th))
    if rows > 1:                                     # courses of boards: each course a shifted copy, a shadow line between
        a = np.asarray(out, np.float64)
        rh = H // rows
        res = np.empty_like(a)
        for r in range(rows):
            band = np.asarray(out.resize((W, rh), Image.LANCZOS), np.float64)
            band = np.roll(band, (r * W * 5) // (rows * 8), axis=1)
            y = np.arange(rh, dtype=np.float64)
            sh = 1.0 - 0.55 * np.exp(-y / (rh * 0.012)) - 0.18 * np.exp(-(rh - 1 - y) / (rh * 0.03))
            res[r * rh:(r + 1) * rh] = band * sh[:, None, None]
        out = Image.fromarray(np.clip(res[:rows * rh], 0, 255).astype(np.uint8), "RGB").resize((W, H), Image.LANCZOS)
    k = float(sw.get("overlay", 1.0))
    if k > 0:
        lo = _wrap_blur(o, max(0.8, float(sw.get("blur", 0.045)) * o.width)).resize((W, H), Image.BICUBIC)
        ratio = np.asarray(lo, np.float64) / np.maximum(mean, 1.0)
        ratio = 1.0 + k * (np.clip(ratio, 0.45, 1.8) - 1.0)
        out = Image.fromarray(np.clip(np.asarray(out, np.float64) * ratio, 0, 255).astype(np.uint8), "RGB")
    if float(sw.get("lines", 0)) > 0:
        out = lay_lines(out, o, float(sw["lines"]))
    if float(sw.get("profile", 0)) > 0:
        out = lay_profile(out, o, float(sw["profile"]), sw.get("profile_axes", "both"))
    if float(sw.get("rough", 0)) > 0:
        out = lay_rough(out, o, float(sw["rough"]))
    if W > 4096 or H > 4096:
        out = out.resize((min(W, 4096), min(H, 4096)), Image.LANCZOS)
    return out


def _jpg(im):
    b = io.BytesIO()
    im.save(b, "JPEG", quality=92, subsampling=0)
    return b.getvalue()


def apply(files, level, spec, mapname, log=print, hd_dir=HD_DIR):
    """files: the pak's name -> bytes dict (changed in place). Returns a small report."""
    rep = {"swapped": [], "cutouts": [], "skipped": []}
    hd = dict((spec or {}).get("hd") or {})
    # [look 2026-11-12, user: CC0 replacements for the smudged walls and ground] extra swaps kept in hd/swaps_look.json
    # ({level: {key: swap}}) so this texture pass never edits fl_levels.json; a key listed in both uses this file
    try:
        import json as _json
        _ex = _json.load(open(os.path.join(hd_dir, "swaps_look.json"))).get(level, {})
    except Exception:
        _ex = {}
    if _ex:
        hd["swap"] = dict(hd.get("swap", {}), **{k: v for k, v in _ex.items() if not k.startswith("_")})
    if not hd:
        return rep
    pre = "textures/fl/%s/" % level
    shn = "scripts/fl_%s.shader" % level
    sh = files[shn].decode("latin-1") if shn in files else None
    for key, sw in sorted(hd.get("swap", {}).items()):
        src = os.path.join(hd_dir, sw["asset"] + ".jpg")
        name = pre + key + ".tga"
        ref = "map " + name
        if name not in files or not os.path.isfile(src) or sh is None or sh.count(ref) != 1:
            rep["skipped"].append(key)
            continue
        try:                                         # stored as JPEG (opaque, large); the shader's map line follows
            import zlib
            img = _jpg(bake(Image.open(io.BytesIO(files[name])), Image.open(src),
                            dict(sw, _seed=zlib.crc32((level + "/" + key).encode()))))
        except Exception as e:                       # keep the disc's texture
            log("flhd: swap %s failed: %s" % (key, e))
            rep["skipped"].append(key)
            continue
        del files[name]
        files[pre + key + ".jpg"] = img
        sh = sh.replace(ref, "map " + pre + key + ".jpg")
        rep["swapped"].append(key)
    if sh is not None:
        files[shn] = sh.encode("latin-1")
    for key in hd.get("cutout", []):
        name = pre + key + ".tga"
        if name not in files:
            rep["skipped"].append(key)
            continue
        try:
            files[name] = _tga(upscale_cutout(Image.open(io.BytesIO(files[name]))))
            rep["cutouts"].append(key)
        except Exception as e:
            log("flhd: cutout %s failed: %s" % (key, e))
            rep["skipped"].append(key)
    log("flhd: %d swapped, %d cut-outs upscaled, %d skipped" % (len(rep["swapped"]), len(rep["cutouts"]), len(rep["skipped"])))
    return rep
