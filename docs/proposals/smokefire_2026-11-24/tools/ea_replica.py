"""ea_replica.py - the clean-room replica of European Assault's 1_11 roof / beam fire (PLAN 6c, rounds 39+).

The user (2026-11-29): "deconstruct how the fire is made in EA and replicate it as your own". The SYSTEM (emitter
numbers) is rebuilt exactly as the converter decodes it; the flame FLIPBOOK is ours, generated procedurally from noise
(gen_eafire_tex.flame_frames) and fitted to MEASURED statistics of EA's frames. EA's pixels are read only on the
player's own machine to compute those numbers (never copied, traced, resampled into ours or shipped).

    python ea_replica.py measure <converted 1_11 pak> <stats.json>    numbers of EA's 16x32 flame cut (16 frames)
    python ea_replica.py fit <stats.json> <params.json> [iters]       random search of our generator against them
    python ea_replica.py build <params.json> <out dir> [res_w res_h]  our 16-frame flipbook + shader (+ test tiks)

Statistics (all on the 16-frame loop as drawn: RGBA, rows top->bottom):
  cov        mean alpha                         a_pct   alpha 10 / 50 / 90 % over a > 0.05
  grad       mean |d alpha / dx| x width / 16   (edge softness, resolution-normalised)
  tongues    runs of alpha > 0.35 per row, rows in the middle 60 %
  rows/cols  8-band alpha profiles              dt      mean |alpha(f+1) - alpha(f)| (frame-to-frame motion)
  rise       px per frame the alpha pattern moves up (best vertical shift between consecutive frames)
  lum_hist   8-bin histogram of premultiplied luma (rgb x a) over a > 0.05
  band_rgb   mean rgb in the alpha bands 0.3-0.6 / 0.6-0.9 / 0.9-1 (the colour ramp)
"""
import io
import json
import os
import sys
import zipfile

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_eafire_tex as g  # noqa: E402


def ext_stats(A):
    """A: (F, H, W, 4) floats 0..1"""
    a = A[..., 3]
    F, H, W = a.shape
    s = {"cov": float(a.mean())}
    m = a > 0.05
    s["a_pct"] = [float(x) for x in np.percentile(a[m], [10, 50, 90])] if m.any() else [0, 0, 0]
    s["grad"] = float(np.abs(np.diff(a, axis=2)).mean() * W / 16.0)
    r0, r1 = int(H * 0.2), int(H * 0.8)
    runs = []
    for f in range(F):
        for y in range(r0, r1):
            row = a[f, y] > 0.35
            runs.append(int(np.sum(row[1:] & ~row[:-1]) + (1 if row[0] else 0)))
    s["tongues"] = float(np.mean(runs))
    s["rows"] = [float(x) for x in a.mean((0, 2)).reshape(8, -1).mean(1)]
    s["cols"] = [float(x) for x in a.mean((0, 1)).reshape(8, -1).mean(1)]
    s["dt"] = float(np.abs(np.diff(a, axis=0, append=a[:1])).mean())
    best = []
    for f in range(F):
        n = (f + 1) % F
        errs = [np.abs(a[n, : H - k] - a[f, k:]).mean() if k >= 0 else np.abs(a[n, -k:] - a[f, : H + k]).mean()
                for k in range(-3, 4)]
        best.append(int(np.argmin(errs)) - 3)
    s["rise"] = float(np.mean(best)) * 32.0 / H
    lum = (A[..., :3] * A[..., 3:]).dot([0.299, 0.587, 0.114])
    h, _ = np.histogram(lum[m], bins=8, range=(0, 1))
    s["lum_hist"] = [float(x) for x in h / max(1, h.sum())]
    bands = []
    for lo, hi in ((0.3, 0.6), (0.6, 0.9), (0.9, 1.01)):
        mm = (a >= lo) & (a < hi)
        bands.append([float(x) for x in A[..., :3][mm].mean(0)] if mm.any() else [0, 0, 0])
    s["band_rgb"] = bands
    return s


def err(s, e):
    v = abs(s["cov"] - e["cov"]) * 6 + np.abs(np.array(s["a_pct"]) - e["a_pct"]).sum()
    v += abs(s["grad"] - e["grad"]) * 2 + abs(s["tongues"] - e["tongues"]) * 0.6
    v += np.abs(np.array(s["rows"]) - e["rows"]).sum() * 0.8 + np.abs(np.array(s["cols"]) - e["cols"]).sum() * 0.8
    v += abs(s["dt"] - e["dt"]) * 6 + abs(s["rise"] - e["rise"]) * 0.15
    v += np.abs(np.array(s["lum_hist"]) - e["lum_hist"]).sum() * 0.8
    return float(v)


def load_ea(pak):
    z = zipfile.ZipFile(pak)
    names = sorted(n for n in z.namelist() if n.startswith("textures/ea/1_11/fx/285a1ff7_16x32_"))
    return np.stack([np.asarray(Image.open(io.BytesIO(z.read(n))).convert("RGBA"), np.float64) / 255.0 for n in names])


# the colour ramp of the replica: EA's MEASURED mean rgb per alpha band (ea_flame16x32_stats band_rgb: 0.3-0.6 / 0.6-0.9 /
# 0.9-1 = (0.33 0.16 0.05) / (0.69 0.52 0.25) / (0.93 0.92 0.63)) - a white-yellow core that the emitter's own vertex
# colour (convfx color 0.84 0.62 0 -> colorend 0.56 0.23 0.05) tints orange. Our pak_fire ramp had been pushed orange to
# make up for the bloom and reads dim without it (round 25-27)
REP_A = np.array([0.0, 0.22, 0.45, 0.75, 0.95, 1.0])
REP_C = np.array([[0.0, 0.0, 0.0], [0.03, 0.0, 0.0], [0.33, 0.16, 0.05], [0.69, 0.52, 0.25], [0.93, 0.92, 0.63],
                  [0.97, 0.96, 0.70]])


# the shipped look (round 40, the xemu pass): generator parameter scales and the ramp's G / B scale (mid + dense bands)
LOOK = dict(set={}, ramp=(1.0, 1.0), cut=0.12)   # [round 45] cut 0.12 = K2 (crisp 0.737, tongue width 0.024 = xemu)
CUT = 0.0   # [round 44] alpha below CUT is dropped and the rest re-spread (build / cuts: --cut x, LOOK cut)


def rep_ramp(a):
    return np.stack([np.interp(a, REP_A, REP_C[:, i]) for i in range(3)], -1)


def ours(p, res_w=16, res_h=32, seed=7):
    """our 16-frame loop: the procedural sheet (32 frames) every other frame, squeezed to res like the converter cut"""
    a = g.flame_frames(64, p, seed)[::2]
    out = []
    for f in a:
        im = Image.fromarray(f.astype(np.float32), "F").resize((res_w, res_h), Image.BILINEAR)
        af = np.clip(np.asarray(im, np.float64), 0, 1)
        if CUT > 0:
            af = np.clip((af - CUT) / (1.0 - CUT), 0, 1)   # [round 44] a harder fringe: darker gaps, no haze ring
        out.append(np.concatenate([rep_ramp(af), af[..., None]], -1))
    return np.stack(out)


SPACE = dict(width=(0.35, 0.8), taper=(0.2, 0.8), warp=(0.3, 1.1), gain=(0.4, 1.0), base=(1.5, 3.0), top=(0.8, 1.3),
             bottom=(0.1, 0.5), cx=(-0.1, 0.1), ridge=(2.0, 8.0), rmix=(0.5, 0.95), pulse=(0.1, 0.6), sat=(1.8, 4.5),
             edge=(0.5, 1.0), dfreq=(1.4, 3.2), scroll=(0.6, 1.6))


def main():
    global CUT
    cmd = sys.argv[1]
    if cmd == "measure":
        s = ext_stats(load_ea(sys.argv[2]))
        json.dump(s, open(sys.argv[3], "w"), indent=1)
        print(json.dumps(s))
    elif cmd == "fit":
        e = json.load(open(sys.argv[2]))
        iters = int(sys.argv[4]) if len(sys.argv) > 4 else 120
        rng = np.random.default_rng(11)
        best_p, best = dict(g.P), err(ext_stats(ours(g.P)), e)
        print("start err %.3f" % best)
        for it in range(iters):
            p = dict(best_p)
            for k, (lo, hi) in SPACE.items():
                if rng.random() < 0.35:
                    p[k] = float(np.clip(p[k] + rng.normal(0, 0.15) * (hi - lo), lo, hi))
            v = err(ext_stats(ours(p)), e)
            if v < best:
                best, best_p = v, p
                print("it %d err %.3f" % (it, v), flush=True)
        json.dump(dict(params=best_p, err=best, stats=ext_stats(ours(best_p))), open(sys.argv[3], "w"), indent=1)
    elif cmd == "cuts":
        # [round 41] pak_fire: the replica flipbook in all three of EA's cuts, at twice EA's pixels (spritescale 0.5 in
        # gen_eafire_tiks keeps EA's world size): flamers (32x32 -> 64x64), flamerw (32x16 -> 64x32), flamert
        # (16x32 -> 32x64). The look (LOOK below) = the xemu pass of round 40
        prm = dict(json.load(open(sys.argv[2]))["params"])
        out = sys.argv[3]
        for k, v in LOOK["set"].items():
            prm[k] *= v
        CUT = LOOK.get("cut", 0.0)
        REP_C[2:, 1] *= LOOK["ramp"][0]
        REP_C[2:, 2] *= LOOK["ramp"][1]
        T = os.path.join(out, "textures", "coop_fx", "ea")
        for suf, (rw, rh) in (("s", (64, 64)), ("w", (64, 32)), ("t", (32, 64))):
            for i, f in enumerate(ours(prm, rw, rh)):
                g.write_tga(os.path.join(T, "flamer%s%02d.tga" % (suf, i)), f)
        print("cuts: s / w / t x 16 frames ->", T)
    elif cmd == "build":
        prm = json.load(open(sys.argv[2]))["params"]
        out = sys.argv[3]
        rw, rh = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 and not sys.argv[4].startswith("--") else (16, 32)
        # [round 40] the xemu pass: --set key=x scales a fitted generator parameter (gain, sat, width ...);
        # --ramp g b scales G / B of the mid and dense colour bands (alpha >= 0.45: xemu reads redder than EA's
        # texture does in our engine, R/G 1.34 vs 1.20)
        av = sys.argv
        for i, x in enumerate(av):
            if x == "--set":
                k, v = av[i + 1].split("=")
                prm[k] = prm[k] * float(v)
            if x == "--cut":
                CUT = float(av[i + 1])
            if x == "--ramp":
                REP_C[2:, 1] *= float(av[i + 1])
                REP_C[2:, 2] *= float(av[i + 2])
        A = ours(prm, rw, rh)
        T = os.path.join(out, "textures", "coop_fx", "ea")
        for i, f in enumerate(A):
            g.write_tga(os.path.join(T, "flamer%02d.tga" % i), f)
        fr = " ".join("textures/coop_fx/ea/flamer%02d.tga" % i for i in range(len(A)))
        # the replica of EA's own sprite shader: nomipmaps (EA draws its 16x32 cut unfiltered by mips - part of
        # its crispness), animMap at the system's own 30.45 fps, additive, vertex colour / alpha; world size = EA's
        # (16 u wide x scale: spritescale 16 / width); qer_hzmFireMask for the smokefire-eng bloom / FXAA mask
        sh = ("cfxe_flamer\n{\n\tqer_hzmFireMask\n\tcull none\n\tnomipmaps\n\tspriteGen parallel_oriented\n"
              "\tspritescale %g\n\t{\n\t\tanimMap 30.45 %s\n\t\tblendFunc GL_SRC_ALPHA GL_ONE\n\t\trgbGen vertex\n"
              "\t\talphaGen vertex\n\t}\n}\n" % (16.0 / rw, fr))
        os.makedirs(os.path.join(out, "scripts"), exist_ok=True)
        open(os.path.join(out, "scripts", "coop_fx_eareplica.shader"), "w", newline="\n").write(sh)
        print("build: %d frames %dx%d -> %s" % (len(A), rw, rh, out))


if __name__ == "__main__":
    main()
