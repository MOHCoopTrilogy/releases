"""fire_ab_stats.py - appearance + motion numbers of a fire in TWO clips (the xemu reference and ours), side by side, for
the "near-mirror" A/B (PLAN 6c, user 2026-11-24 "Get it perfect, damn near mirrored").

    python fire_ab_stats.py "<video>|<x0,y0,x1,y1>|<t0>|<t1>|<label>" "<video>|..." [--dedupe-first] [--json out.json]

The regions should frame the same structure (same fire, same view) in both clips; every SIZE is given relative to the
fire's own height in that clip, so the two framings / resolutions need not match exactly. Per clip:
  motion (fire_motion_stats.region_stats): energy, flicker_hz / flicker_amp, step, pop, rise (in fire heights / s)
  tongues   mean count of separate bright runs per row (rows in the middle 60 % of the fire, threshold 35 % of peak)
  tongue_w  mean run width / fire height;   gap_w  mean dark gap between runs / fire height
  fill      share of the fire's bounding box that is bright (low = separate tongues, high = a blob)
  crisp     mean |gradient| over the bright pixels / their mean luma (edge sharpness, resolution-normalised)
  bright    99th percentile luma;   core   mean luma of the bright pixels;   white  share of bright px with all channels > 235
  r_g, g_b  mean R/G and G/B of the bright pixels (the colour ramp: orange vs yellow vs white)
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fire_motion_stats as fms  # noqa: E402


def appearance(F, box):
    x0, y0, x1, y1 = box
    R = F[:, y0:y1, x0:x1]
    g = R[..., 0] * 0.299 + R[..., 1] * 0.587 + R[..., 2] * 0.114
    bg = np.percentile(g, 1, axis=0)
    gg = np.clip(g - bg, 0, None)
    pk = np.percentile(gg, 99.5)
    out = {k: [] for k in ("tongues", "tongue_w", "gap_w", "fill", "crisp", "core", "white", "r_g", "g_b", "H")}
    for t in range(len(gg)):
        m = gg[t] > 0.35 * pk
        rows = np.where(m.any(1))[0]
        if len(rows) < 4:
            continue
        H = float(rows[-1] - rows[0] + 1)
        cols = np.where(m.any(0))[0]
        Wb = float(cols[-1] - cols[0] + 1)
        out["H"].append(H)
        out["fill"].append(m[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1].mean())
        a, b = rows[0] + int(0.2 * H), rows[0] + int(0.8 * H)
        cnt, ws, gs = [], [], []
        for r in range(a, b):
            row = m[r].astype(np.int8)
            d = np.diff(np.concatenate([[0], row, [0]]))
            st, en = np.where(d == 1)[0], np.where(d == -1)[0]
            keep = (en - st) >= 2
            st, en = st[keep], en[keep]
            if not len(st):
                continue
            cnt.append(len(st))
            ws += list(en - st)
            gs += list(st[1:] - en[:-1])
        if cnt:
            out["tongues"].append(np.mean(cnt))
            out["tongue_w"].append(np.mean(ws) / H)
            out["gap_w"].append((np.mean(gs) / H) if gs else 0.0)
        gy, gx = np.gradient(gg[t])
        v = gg[t][m]
        out["crisp"].append(np.hypot(gx, gy)[m].mean() / max(1e-6, v.mean()) * H / 100.0)
        out["core"].append(g[t][m].mean())
        rgb = R[t][m]
        out["white"].append((rgb.min(1) > 235).mean())
        out["r_g"].append((rgb[:, 0] + 1).mean() / (rgb[:, 1] + 1).mean())
        out["g_b"].append((rgb[:, 1] + 1).mean() / (rgb[:, 2] + 1).mean())
    s = {k: float(np.mean(v)) if v else 0.0 for k, v in out.items()}
    s["bright"] = float(np.percentile(g, 99))
    return s


def clip_stats(spec, dedupe):
    v, box, t0, t1, label = spec.split("|")
    box = tuple(int(x) for x in box.split(","))
    F, fps = fms.frames(v, float(t0), float(t1), dedupe)
    s = fms.region_stats(F, fps, box)
    a = appearance(F, box)
    s["rise_h_s"] = s.pop("rise_px_s") / max(1.0, a["H"])
    for k in ("height", "width"):
        s.pop(k, None)
    s.update(a)
    s["aspect"] = s.get("H", 1) and fms_width(F, box) / a["H"]
    s["fps"] = fps
    return label, s


def fms_width(F, box):
    x0, y0, x1, y1 = box
    R = F[:, y0:y1, x0:x1]
    g = R[..., 0] * 0.299 + R[..., 1] * 0.587 + R[..., 2] * 0.114
    gg = np.clip(g - np.percentile(g, 1, axis=0), 0, None)
    m = gg > 0.35 * np.percentile(gg, 99.5)
    return float(m.any(1).sum(1).mean())


def main():
    a = sys.argv[1:]
    specs = [x for x in a if x.count("|") == 4]
    res = [clip_stats(sp, i == 0 and "--dedupe-first" in a) for i, sp in enumerate(specs)]
    keys = ["tongues", "tongue_w", "gap_w", "fill", "aspect", "crisp", "bright", "core", "white", "r_g", "g_b",
            "energy", "flicker_hz", "flicker_amp", "step", "pop", "rise_h_s", "height_wob", "width_wob", "H", "fps"]
    print("%-12s" % "stat" + "".join("%11s" % l for l, _ in res) + ("%9s" % "ours/EA" if len(res) == 2 else ""))
    for k in keys:
        row = "%-12s" % k + "".join("%11.3f" % s.get(k, 0) for _, s in res)
        if len(res) == 2 and res[0][1].get(k):
            row += "%9.2f" % (res[1][1].get(k, 0) / res[0][1][k])
        print(row)
    if "--json" in a:
        json.dump({l: s for l, s in res}, open(a[a.index("--json") + 1], "w"), indent=1)


if __name__ == "__main__":
    main()
