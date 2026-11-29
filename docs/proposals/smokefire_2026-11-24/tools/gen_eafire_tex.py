"""gen_eafire_tex.py - our OWN fire / smoke sprite textures, procedurally generated to the European Assault recipe
(smoke & fire "fire-smooth", PLAN.md section 6c). Nothing here reads or ships a disc asset: the EA textures are only
measured, on the player's PC, by `--compare` (statistics printed, never written into the pak).

    python gen_eafire_tex.py build <outdir>           # writes textures/coop_fx/ea/*.tga under <outdir>
    python gen_eafire_tex.py compare <ea_npy_dir>     # prints ours vs EA statistics (private reference, local only)
    python gen_eafire_tex.py sheet <outdir> <ea_npy_dir> <out.png>   # side-by-side contact sheet (local QA only)

What EA's fire is (decoded from the converted 1_11 particle packages, docs/tools/ea/eafx.py):
  - flame: ONE 16-frame looping flame flipbook, 32 px, played at 30-52 fps, on MANY small additive particles (20-30/s,
    life 1.5-2.3 s) with a random start roll, a slow spin, shrink over life, and a yellow-white -> deep orange colour
    ramp. The texture's colour is a function of its alpha: thin = black, mid = deep red-orange, dense = yellow-white.
  - glow: a single soft radial point (orange), blended.
  - smoke: single soft cauliflower puffs (64 px, white, the vertex colour makes them dark), rotated and spun.
Ours: the same shapes from periodic gradient noise (seamless 16-frame loop), at 64 px, same alpha profile, same
alpha -> colour ramp, same softness at the same on-screen size (checked by `compare`).
"""
import os
import sys

import numpy as np
from PIL import Image

N_FLAME = 32      # EA's loop has 16; ours has the same loop in 32 frames played twice as fast (half the change per step)


# ------------------------------------------------------------------------------------------- periodic gradient noise
def _grad_table(seed, shape):
    r = np.random.RandomState(seed)
    g = r.normal(size=shape + (3,))
    return g / np.linalg.norm(g, axis=-1, keepdims=True)


def pnoise3(x, y, z, per, seed):
    """3D gradient noise, periodic with per = (px, py, pz) lattice cells; x, y, z arrays in lattice units"""
    px, py, pz = per
    G = _grad_table(seed, (px, py, pz))
    xi, yi, zi = np.floor(x).astype(int), np.floor(y).astype(int), np.floor(z).astype(int)
    xf, yf, zf = x - xi, y - yi, z - zi
    fade = lambda t: t * t * t * (t * (t * 6 - 15) + 10)  # noqa: E731
    u, v, w = fade(xf), fade(yf), fade(zf)
    out = 0.0
    acc = {}
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                g = G[(xi + dx) % px, (yi + dy) % py, (zi + dz) % pz]
                acc[(dx, dy, dz)] = g[..., 0] * (xf - dx) + g[..., 1] * (yf - dy) + g[..., 2] * (zf - dz)
    lx = lambda a, b, t: a + (b - a) * t  # noqa: E731
    x00 = lx(acc[(0, 0, 0)], acc[(1, 0, 0)], u)
    x10 = lx(acc[(0, 1, 0)], acc[(1, 1, 0)], u)
    x01 = lx(acc[(0, 0, 1)], acc[(1, 0, 1)], u)
    x11 = lx(acc[(0, 1, 1)], acc[(1, 1, 1)], u)
    out = lx(lx(x00, x10, v), lx(x01, x11, v), w)
    return out * 1.6


def fbm(x, y, t, base, octaves, seed, gain=0.5, scroll=0.0, tper=2):
    """fBm over a loop: t in [0, 1); octave k has lattice 2^k * base; y scrolls `scroll` base periods per loop"""
    s, amp, tot = 0.0, 1.0, 0.0
    for k in range(octaves):
        f = base * (2 ** k)
        per = (max(1, int(round(f))), max(1, int(round(f))), tper * (2 ** k))
        s = s + amp * pnoise3(x * f, (y + scroll * t) * f, t * per[2], per, seed + 17 * k)
        tot += amp
        amp *= gain
    return s / tot


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------- the colour ramp
# alpha -> rgb, measured on EA's flame (rgb mean per alpha band): 0.05-0.3 black, 0.3-0.6 (0.32 0.13 0.03),
# 0.6-0.9 (0.68 0.50 0.22), 0.9-1 (0.94 0.92 0.62)
RAMP_A = np.array([0.0, 0.22, 0.45, 0.75, 0.95, 1.0])
RAMP_C = np.array([[0.0, 0.0, 0.0], [0.03, 0.0, 0.0], [0.32, 0.11, 0.02], [0.70, 0.40, 0.12], [0.96, 0.72, 0.32],
                   [1.0, 0.80, 0.44]])
# (round 11 tried green -10 % more: with the thin native tongues the fire is less dense, less overlap, and R/G went to
# 1.63 vs xemu 1.34 - too red. Back to the round-10 ramp; density, not the ramp, sets the yellow now)
# [round 7] the measured texture ramp, drawn additively in game, read YELLOWER than the xemu building fire (bright pixels
# R/G 1.16 vs 1.34, G/B 1.60 vs 1.83, fire_ab_stats.py on the 1_11 gable): the mid and dense bands moved to orange
# (round 9, beam fire at EA size: still R/G 1.16, G/B 1.71 where the tongues overlap - dense end down again)


def ramp(a):
    return np.stack([np.interp(a, RAMP_A, RAMP_C[:, i]) for i in range(3)], -1)


# ------------------------------------------------------------------------------------------- flame
# fitted (2026-11-24, 70-step random search against EA's flame statistics: coverage, alpha percentiles, edge gradient,
# frame-to-frame change, row / column profiles)
P = dict(width=0.553, taper=0.532, warp=0.70, gain=0.659, base=2.0, scroll=1.0, top=1.069, bottom=0.30, cx=0.05,
         ridge=5.0, rmix=0.815, pulse=0.45, tper=2, sat=3.15, edge=0.85, dfreq=2.2)   # round 2: crisper tongues (EA edge gradient); round 3: scroll 1 / tper 2 - the old scroll 4
# moved the detail ~8 px per EA frame, about one noise period, so it aliased into boiling (motion step 1.7 vs EA 1.28,
# rise 0 vs EA's 1.25 px per frame upward); now 0.9 px per frame upward, less boiling


def flame_frames(res=64, p=P, seed=7):
    n = res
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    u = (xx + 0.5) / n * 2 - 1                     # -1..1
    v = 1.0 - (yy + 0.5) / n                       # 0 bottom .. 1 top
    out = []
    for i in range(N_FLAME):
        t = i / float(N_FLAME)
        x01, y01 = (u + 1) / 2, v
        # large shape: a column that bends and breathes once per loop (EA's coverage swings 0.17 -> 0.29 -> 0.17)
        w1 = fbm(x01, -y01, t, p["base"], 3, seed, scroll=p["scroll"], tper=p["tper"])
        w2 = fbm(x01 + 0.37, -y01, t, p["base"], 3, seed + 101, scroll=p["scroll"], tper=p["tper"])
        pulse = 1.0 - p["pulse"] * np.sin(2 * np.pi * t) * (0.3 + 1.2 * v)
        uu = u - p["cx"] + p["warp"] * (0.2 + v) * w1
        vv = v + 0.15 * v * w2
        W = p["width"] * pulse * (1.0 - p["taper"] * np.clip(vv, 0, 1))
        body = smooth(W, W * p.get("edge", 0.15), np.abs(uu))
        body *= smooth(0.0, p["bottom"], v) * (1.0 - smooth(0.45, p["top"], vv)) * (1.0 - smooth(0.86, 1.0, v))
        # filaments: ridged noise (bright tongues with dark gaps between them), advected upward twice as fast
        d = fbm(x01 * 1.2, -y01, t, p["base"] * p.get("dfreq", 1.5), p.get("doct", 3), seed + 303, scroll=p["scroll"] * 2.0, tper=p["tper"])
        r = (1.0 - np.abs(d)) ** p["ridge"]
        a = body * ((1.0 - p["rmix"]) + p["rmix"] * r * 1.6) * p["gain"]
        a = 0.98 * (1.0 - np.exp(-p["sat"] * np.maximum(a, 0.0)))     # soft knee: EA's alpha seldom sits at 1
        out.append(a)
    return np.stack(out)


def rgba_flame(a):
    rgb = ramp(a)
    return np.concatenate([rgb, a[..., None]], -1)


# ------------------------------------------------------------------------------------------- glow, smoke
def WISP():
    """the small irregular puff (EA 071abae4: off-centre, flat-bottomed, lower coverage)"""
    return puff(seed=53, n_ball=12, spread=0.11, rad=(0.06, 0.12), erode=0.8, cy=0.08)


def glow(res=32):
    n = res
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    r = np.hypot(yy - (n - 1) / 2, xx - (n - 1) / 2) / (n / 2)
    # radial profile measured on EA's glow: 0.89 0.31 0.11 0.06 0.03 0.02 0.01 0 per 1/8 radius
    ax = np.abs(xx - (n - 1) / 2) / (n / 2)
    ay = np.abs(yy - (n - 1) / 2) / (n / 2)
    star = 0.22 * (np.exp(-(ax / 0.035) ** 2) + np.exp(-(ay / 0.035) ** 2)) * np.exp(-r / 0.28)
    a = 0.92 * np.exp(-(r / 0.09) ** 2) + 0.36 * np.exp(-(r / 0.24) ** 1.2) * (1 - smooth(0.75, 1.0, r)) + star
    a = np.clip(a, 0, 1)
    rgb = np.ones(a.shape + (3,)) * np.array([1.0, 0.60, 0.06])
    return np.concatenate([rgb, a[..., None]], -1)


def puff(res=64, seed=11, n_ball=22, spread=0.15, rad=(0.07, 0.15), erode=0.55, hollow=0.0, cy=0.0):
    """a cauliflower smoke puff: a cluster of soft billows (each brighter on its lower side, as EA's are), joined by
    union, edge-eroded with fBm, fine detail on top. Alpha only (the vertex colour makes it dark)."""
    n = res
    r_ = np.random.RandomState(seed)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    u, v = (xx + 0.5) / n, (yy + 0.5) / n
    keep = np.ones((n, n))
    for _k in range(n_ball):
        ang = r_.uniform(0, 2 * np.pi)
        dist = abs(r_.normal(0, spread))
        bx, by = 0.5 + dist * np.cos(ang), 0.5 + cy + dist * np.sin(ang) * 0.8
        br = r_.uniform(*rad)
        d = np.hypot(u - bx, v - by) / br
        shade = 0.55 + 0.45 * np.clip((v - by) / br * 0.8 + 0.5, 0, 1)    # lower side denser / brighter
        ab = np.exp(-d ** 2 * 1.6) * shade
        keep *= 1.0 - np.clip(ab, 0, 1)
    a = 1.0 - keep
    if hollow > 0:
        a *= 1.0 - hollow * np.exp(-(np.hypot(u - 0.5, v - 0.5 - cy) / 0.16) ** 2)
    nz = fbm(u, v, 0.0, 4.0, 4, seed + 3)
    a = a * (1.0 + erode * nz) - 0.12 * erode * np.maximum(0, -nz)
    # billow detail: |noise| octaves = rounded cauliflower cells with dark creases between them
    bil = sum((0.5 ** k) * np.abs(pnoise3(u * 7 * 2 ** k, v * 7 * 2 ** k, np.zeros_like(u) + 0.5,
                                          (7 * 2 ** k, 7 * 2 ** k, 2), seed + 31 + k)) for k in range(3)) / 1.75
    a *= 0.45 + 1.25 * np.clip(bil, 0, 1) ** 0.7
    a *= 0.35 + 0.75 * smooth(0.15, 0.75, v)          # EA's puffs are thin on top, dense low (lit from below)
    r = np.hypot(u - 0.5, v - 0.5) * 2
    a = np.clip(a, 0, 1) * (1 - smooth(0.85, 1.0, r))
    a = 0.93 * (1.0 - np.exp(-2.2 * a))
    rgb = np.ones(a.shape + (3,))
    return np.concatenate([rgb, a[..., None]], -1)


# ------------------------------------------------------------------------------------------- stats
def stats(A):
    """A: (frames, n, n, 4) or (n, n, 4) floats -> dict of the numbers the A/B compares (resolution-independent)"""
    if A.ndim == 3:
        A = A[None]
    a = A[..., 3]
    n = a.shape[1]
    s = {"cov": a.mean(), "a_pct": np.percentile(a[a > 0.05], [10, 50, 90]) if (a > 0.05).any() else [0, 0, 0],
         "grad": np.abs(np.diff(a, axis=2)).mean() * n / 32.0}
    s["rows"] = a.mean((0, 2)).reshape(8, -1).mean(1)
    s["cols"] = a.mean((0, 1)).reshape(8, -1).mean(1)
    if A.shape[0] > 1:
        s["dt"] = np.abs(np.diff(a, axis=0, append=a[:1])).mean()
        s["cov_f"] = a.mean((1, 2))
    return s


def show(name, s):
    print("%-10s cov %.3f grad %.3f a10/50/90 %s%s" % (name, s["cov"], s["grad"], np.round(s["a_pct"], 2),
                                                       ("  dt %.3f" % s["dt"]) if "dt" in s else ""))
    print("%-10s rows %s cols %s" % ("", np.round(s["rows"], 2), np.round(s["cols"], 2)))


def write_tga(path, rgba):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(np.clip(rgba * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(path)


def build(out):
    T = os.path.join(out, "textures", "coop_fx", "ea")
    fl = flame_frames()
    for i, a in enumerate(fl):
        f = rgba_flame(a)
        write_tga(os.path.join(T, "flame%02d.tga" % i), f)
        # EA cuts its sheet to the particle's mean shape: a wide (2:1) and a tall (1:2) copy of every frame
        im = Image.fromarray(np.clip(f * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA")
        im.resize((64, 32), Image.LANCZOS).save(os.path.join(T, "flamew%02d.tga" % i))
        im.resize((32, 64), Image.LANCZOS).save(os.path.join(T, "flamet%02d.tga" % i))
    write_tga(os.path.join(T, "glow.tga"), glow())
    write_tga(os.path.join(T, "puff_a.tga"), puff(seed=11))
    write_tga(os.path.join(T, "puff_b.tga"), puff(seed=23))
    write_tga(os.path.join(T, "puff_c.tga"), puff(seed=37))
    # the small irregular puff (EA 071abae4 profile: hollow-ish centre, 0.08 coverage)
    write_tga(os.path.join(T, "wisp_a.tga"), WISP())
    print("wrote", T)


# ------------------------------------------------------------------------------------------- native tall tongues
# [round 6] a REAL flame: mk_flametongue.py renders a Mantaflow flame tongue as an intensity sequence (ortho side view,
# 1:2 frame). Here: loop it (the last M frames cross-faded into the first M), crop to the flame's own column, turn the
# intensity into alpha with a curve fitted to EA's 16x32 flame statistics, colour it by the EA alpha -> colour ramp and
# write TONGUE_PX frames, drawn at EA's world size by spritescale (16 / width).
TONGUE_PX = (128, 384)    # [round 10] 8x EA's 16x32 (Blender --px 256): crisp at close range; spritescale 0.125
                          # [round 27 adoption] 1:3 - the same renders 1.5x taller (rounds 14-18: xemu's tongues stand
                          # off the beam; every NATIVE_TONGUES fire type draws 1.5x taller with it)
# [round 27] the tongue frames' own colour (the flame sheet keeps RAMP_C): with the smokefire-eng fire mask the bloom no
# longer adds white / blue to the flames, so they read red and dim (R/G 1.44, G/B 2.29 vs xemu 1.34 / 1.83). G and B of
# the mid and dense bands (alpha >= 0.45) x g / b, then the mid bands (0.45 / 0.75) x mid, capped at 1. Fitted on the
# 1_11 gable (eag24 V1: R/G 1.33, G/B 1.90, crisp 0.66, core 120 vs xemu 159 - the brightness gap is still open)
TONGUE_RAMP = dict(g=1.18, b=1.75, mid=1.35)
# [round 36] a brighter CORE per tongue without a softer edge: the dense part of the alpha (a 0.45 .. 0.85 and up) is
# pushed toward 0.98 by this share, the thin edge alpha is untouched (raising k thickened the edges: crisp 0.67 -> 0.61)
TONGUE_CORE = 0.0
TONGUE_FIT = dict(k=6.0, g=1.25, crop=1.0)    # alpha = 1 - exp(-k * I^g); crop = kept share of the frame width


def fibre_field(shape, n, cyc_x=14.0, cyc_y=3.0, rise=1, seed=7):
    """[round 20] periodic ridged noise for dark fibre lines inside a tongue (xemu's crispness is internal: bright cores
    cut by dark streaks). Built in Fourier space, so it tiles; anisotropic (cyc_x cycles across the frame width, cyc_y up
    its height: long vertical filaments); frame i is the field rolled up by rise * i / n of its height, so the loop of n
    frames closes exactly and the fibres stream upward through the flame. Returns n arrays in 0..1 (1 = a fibre core)."""
    H, W = shape
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(H)[:, None] * H
    fx = np.fft.fftfreq(W)[None, :] * W
    r = np.sqrt((fx / cyc_x) ** 2 + (fy / cyc_y) ** 2)
    amp = np.exp(-((r - 1.0) ** 2) / 0.18) * (r > 0)
    spec = amp * np.exp(2j * np.pi * rng.random((H, W)))
    f = np.real(np.fft.ifft2(spec))
    f /= np.abs(f).max() + 1e-9
    ridge = 1.0 - np.abs(f)                      # thin bright ridges where the field crosses 0
    out = []
    for i in range(n):
        out.append(np.roll(ridge, -int(round(rise * H * i / n)), axis=0))
    return out


TONGUE_FIBRE = None    # e.g. dict(depth=0.6, p=3.0, cyc_x=14, cyc_y=3, rise=1): set by a test build, None = off


def tongue_frames(src, n=32, m=8, k=None, g=None, crop=None):
    k = TONGUE_FIT["k"] if k is None else k
    g = TONGUE_FIT["g"] if g is None else g
    crop = TONGUE_FIT["crop"] if crop is None else crop
    fs = sorted(f for f in os.listdir(src) if f.endswith(".png"))
    seq = [np.asarray(Image.open(os.path.join(src, f)), np.float64) / 65535.0 for f in fs[:n + m]]
    assert len(seq) == n + m, (src, len(seq))
    loop = []
    for i in range(n):
        if i < m:
            w = (i + 0.5) / m
            loop.append(w * seq[i] + (1 - w) * seq[n + i])
        else:
            loop.append(seq[i])
    A = np.stack(loop)
    H, W = A.shape[1:]
    cw = int(round(W * crop / 2)) * 2
    x0 = (W - cw) // 2
    A = A[:, :, x0:x0 + cw]
    out = []
    fib = None
    if TONGUE_FIBRE:
        fp = {k_: v_ for k_, v_ in TONGUE_FIBRE.items() if k_ not in ("depth", "p", "gain")}
        fib = fibre_field((TONGUE_PX[1], TONGUE_PX[0]), len(A), **fp)
    for fi, f in enumerate(A):
        im = Image.fromarray(f.astype(np.float32), "F").resize(TONGUE_PX, Image.LANCZOS)
        I = np.clip(np.asarray(im, np.float64), 0, None)
        if fib is not None:
            # dark fibre lines cut into the body; the gain keeps the mean intensity (coverage) where it was
            d, p_ = TONGUE_FIBRE["depth"], TONGUE_FIBRE["p"]
            F = fib[fi]
            if TONGUE_FIBRE.get("bend", 1):
                # the fibres follow the tongue's sway: each row of the field is shifted to the flame's own centre line
                # there (a smoothed intensity centroid), so they bend with the flame instead of standing as bars
                w = I.sum(1) + 1e-6
                xc = (I * np.arange(I.shape[1])[None, :]).sum(1) / w
                xc = np.where(w > 1e-3 * w.max(), xc, I.shape[1] / 2)
                kern = np.ones(15) / 15
                xc = np.convolve(np.pad(xc, 7, mode="edge"), kern, "valid")
                sh = np.round(xc - I.shape[1] / 2).astype(int)
                idx = (np.arange(I.shape[1])[None, :] - sh[:, None]) % I.shape[1]
                F = np.take_along_axis(F, idx, 1)
            I = I * (1.0 - d + d * F ** p_) * TONGUE_FIBRE.get("gain", 1.0)
        a = 0.98 * (1.0 - np.exp(-k * I ** g))
        if TONGUE_CORE > 0:
            a = a + TONGUE_CORE * smooth(0.45, 0.85, a) * (0.98 - a)
        # the sim's round fuel source reads as a bright knob at every tongue's foot: fade the lowest 12 % in
        v = 1.0 - (np.arange(a.shape[0]) + 0.5) / a.shape[0]
        out.append(a * smooth(0.0, 0.12, v)[:, None])
    return np.stack(out)


def tongue_ramp():
    c = RAMP_C.copy()
    c[2:, 1] = np.minimum(c[2:, 1] * TONGUE_RAMP["g"], 1.0)
    c[2:, 2] = np.minimum(c[2:, 2] * TONGUE_RAMP["b"], 1.0)
    c[2:4] = np.minimum(c[2:4] * TONGUE_RAMP["mid"], 1.0)
    return c


def tongue_build(srcs, out):
    """srcs: one render folder, or several comma separated - one flipbook each (flamen / flamenb / flamenc ...), the
    tiks pick one per particle at random, so no two neighbouring tongues share a shape"""
    T = os.path.join(out, "textures", "coop_fx", "ea")
    tc = tongue_ramp()
    for k, s_ in enumerate(srcs.split(",")):
        seq = tongue_frames(s_)
        for i in range(seq.shape[0]):
            a = seq[i]
            rgb = np.stack([np.interp(a, RAMP_A, tc[:, j]) for j in range(3)], -1)
            write_tga(os.path.join(T, "flamen%s%02d.tga" % ("" if k == 0 else "bcdef"[k - 1], i)),
                      np.concatenate([rgb, a[..., None]], -1))
        print("tongue: wrote", seq.shape[0], "frames", TONGUE_PX, "from", s_, "to", T)


def main():
    cmd = sys.argv[1]
    if cmd == "tongue":
        # [round 25] optional test knobs: tongue <srcs> <out> [height px] [G x] [B x] [k] [mid x] - TONGUE_RAMP g / b,
        # TONGUE_FIT k (the alpha knee: higher = denser, brighter, softer tongues), TONGUE_RAMP mid; omitted = shipped.
        # NB the round 25-27 test packs were built when these knobs multiplied the OLD defaults (ramp 1 / 1 / 1)
        if len(sys.argv) > 7:
            TONGUE_FIT["k"] = float(sys.argv[7])
        if len(sys.argv) > 8:
            TONGUE_RAMP["mid"] = float(sys.argv[8])
        if len(sys.argv) > 9:
            global TONGUE_CORE
            TONGUE_CORE = float(sys.argv[9])
        if len(sys.argv) > 4:
            global TONGUE_PX
            TONGUE_PX = (TONGUE_PX[0], int(sys.argv[4]))
        if len(sys.argv) > 6:
            TONGUE_RAMP["g"], TONGUE_RAMP["b"] = float(sys.argv[5]), float(sys.argv[6])
        tongue_build(sys.argv[2], sys.argv[3])
        return
    if cmd == "tonguefit":
        # fit k, g, crop to EA's 16x32 flame (a local .npy of the player's own converted frames, never shipped)
        ea = np.load(sys.argv[3])
        se = stats(ea)
        show("EA 16x32", se)
        best = None
        for kk in (1.2, 1.8, 2.6, 3.6, 5.0):
            for gg in (0.6, 0.85, 1.1, 1.4):
                for cc in (0.4, 0.5, 0.62, 0.75):
                    a = tongue_frames(sys.argv[2], k=kk, g=gg, crop=cc)
                    so = stats(np.concatenate([np.zeros(a.shape + (3,)), a[..., None]], -1))
                    e = (abs(so["cov"] - se["cov"]) * 4 + np.abs(np.array(so["a_pct"]) - se["a_pct"]).sum()
                         + np.abs(so["cols"] - se["cols"]).sum() * 0.7 + np.abs(so["rows"] - se["rows"]).sum() * 0.5)
                    if best is None or e < best[0]:
                        best = (e, kk, gg, cc, so)
        print("best k %.2f g %.2f crop %.2f err %.3f" % (best[1], best[2], best[3], best[0]))
        show("ours", best[4])
        return
    if cmd == "build":
        build(sys.argv[2])
    elif cmd == "compare":
        d = sys.argv[2]
        ea = np.load(os.path.join(d, "ea_flame.npy"))
        ours = np.stack([rgba_flame(a) for a in flame_frames()])[::N_FLAME // 16]
        show("EA flame", stats(ea))
        show("our flame", stats(ours))
        for nm, mk in (("d7884ca3_64x64", lambda: puff(seed=11)), ("071abae4_64x64", lambda: WISP()), ("b21c49a2_32x32", glow)):
            show("EA " + nm[:4], stats(np.load(os.path.join(d, "ea_%s.npy" % nm))))
            show("ours " + nm[:4], stats(mk()))
    elif cmd == "sheet":
        out, d, png = sys.argv[2], sys.argv[3], sys.argv[4]
        ea = np.load(os.path.join(d, "ea_flame.npy"))
        ours = np.stack([rgba_flame(a) for a in flame_frames()])
        S = 96
        im = Image.new("RGB", (16 * S, 4 * S))
        for row, A in enumerate((ea, ours)):
            for i, f in enumerate(A):
                pm = (f[..., :3] * f[..., 3:]) * 255
                im.paste(Image.fromarray(pm.astype(np.uint8)).resize((S, S), Image.BILINEAR), (i * S, row * 2 * S))
                al = (f[..., 3] * 255).astype(np.uint8)
                im.paste(Image.fromarray(al).convert("RGB").resize((S, S), Image.BILINEAR), (i * S, row * 2 * S + S))
        im.save(png)


if __name__ == "__main__":
    main()
