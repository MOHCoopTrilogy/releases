"""fire_tone_stats.py - the COLOUR / TONE side of the xemu A/B (PLAN 6c round 45): where in the tonal range a fire's
colour differs, and how much its fringe lifts the background.

    python fire_tone_stats.py "<video>|<x0,y0,x1,y1>|<t0>|<t1>|<label>" ... [--json out.json]

Per clip (frames sampled at 4 / s inside the box):
  bands     for luma bands 40-80 / 80-120 / 120-160 / 160-200 / 200+ (above the box's 1st-percentile background):
            share of fire pixels, mean RGB, R/G, G/B, HSV saturation - the "milky vs saturated" question by band
  ring      mean luma of NON-fire pixels at 2-4 / 4-8 / 8-16 / 16-32 px (at a 368 px fire height) from the fire mask,
            and the far background (the box's 10th percentile) - the haze lift
"""
import json
import subprocess
import sys

import numpy as np
import cv2


def frames(path, t0, t1, fps=4):
    cap = cv2.VideoCapture(path)
    vf = cap.get(cv2.CAP_PROP_FPS) or 30
    out = []
    t = t0
    while t < t1:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * vf))
        ok, f = cap.read()
        if not ok:
            break
        out.append(f[..., ::-1].astype(np.float32))
        t += 1.0 / fps
    return out


def tone(F, box):
    x0, y0, x1, y1 = box
    bands = [(40, 80), (80, 120), (120, 160), (160, 200), (200, 256)]
    acc = {b: [] for b in bands}
    ring = {k: [] for k in ("2-4", "4-8", "8-16", "16-32")}
    far = []
    Hs = []
    for f in F:
        R = f[y0:y1, x0:x1]
        g = R[..., 0] * 0.299 + R[..., 1] * 0.587 + R[..., 2] * 0.114
        bg = np.percentile(g, 10)
        far.append(bg)
        m = (g - bg) > 40
        rows = np.where(m.any(1))[0]
        if len(rows) < 4:
            continue
        H = rows[-1] - rows[0] + 1
        Hs.append(H)
        s = H / 368.0
        mu8 = m.astype(np.uint8)
        dist = cv2.distanceTransform(1 - mu8, cv2.DIST_L2, 3)
        for k in ring:
            a, b = [float(v) * s for v in k.split("-")]
            sel = (dist > a) & (dist <= b)
            if sel.any():
                ring[k].append(float(g[sel].mean()))
        hsv = cv2.cvtColor(np.clip(R, 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV)
        for b in bands:
            sel = m & (g >= b[0]) & (g < b[1])
            if sel.sum() > 10:
                px = R[sel]
                acc[b].append((sel.sum() / m.sum(), px.mean(0), hsv[..., 1][sel].mean() / 255.0))
    out = {"far_bg": float(np.mean(far)), "H": float(np.mean(Hs)) if Hs else 0}
    for k in ring:
        out["ring_" + k] = float(np.mean(ring[k])) if ring[k] else None
    for b in bands:
        if not acc[b]:
            continue
        share = float(np.mean([a[0] for a in acc[b]]))
        rgb = np.mean([a[1] for a in acc[b]], 0)
        sat = float(np.mean([a[2] for a in acc[b]]))
        out["band_%d" % b[0]] = dict(share=round(share, 3), rgb=[round(float(v), 1) for v in rgb],
                                     r_g=round(float(rgb[0] / max(rgb[1], 1)), 3), g_b=round(float(rgb[1] / max(rgb[2], 1)), 3),
                                     sat=round(sat, 3))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    js = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    if js in args:
        args.remove(js)
    res = {}
    for a in args:
        p, box, t0, t1, lab = a.split("|")
        F = frames(p, float(t0), float(t1))
        res[lab] = tone(F, [int(v) for v in box.split(",")])
        r = res[lab]
        print("%-8s far %.0f  ring 2-4 %s 4-8 %s 8-16 %s 16-32 %s  H %.0f" % (lab, r["far_bg"], *[
            ("%.0f" % r["ring_" + k]) if r["ring_" + k] is not None else "-" for k in ("2-4", "4-8", "8-16", "16-32")], r["H"]))
        for k in sorted(x for x in r if x.startswith("band_")):
            b = r[k]
            print("   %-9s share %.3f rgb %5.1f %5.1f %5.1f  R/G %.2f G/B %.2f sat %.2f" % (k, b["share"], *b["rgb"], b["r_g"], b["g_b"], b["sat"]))
    if js:
        json.dump(res, open(js, "w"), indent=1)


if __name__ == "__main__":
    main()
