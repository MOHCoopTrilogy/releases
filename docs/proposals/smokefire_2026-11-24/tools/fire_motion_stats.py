"""fire_motion_stats.py - objective motion statistics of a fire in a video region, for the EA-vs-ours A/B (PLAN 6c).

    python fire_motion_stats.py <video> <x0,y0,x1,y1> [<x0,y0,x1,y1> ...] [--t0 S] [--t1 S] [--label A,B]
                                [--dedupe] (drop repeated presentations; fps = unique frames / s) [--every N]

Per region, over the clip (grey = Rec.601 luma of the region minus its first-percentile background):
  energy       mean brightness of the fire (how much light it gives)
  flicker_hz   dominant frequency of the brightness wobble (FFT peak 0.5-15 Hz) and flicker_amp (its std / mean)
  step         frame-to-frame change |f(t) - f(t-1)| relative to the smooth part 0.5*|f(t+1) - f(t-1)|: ~1.0 = smooth
               motion (each frame half-way between its neighbours); >> 1 = frames JUMP (flipbook steps, pops)
  pop          share of frames whose change is > 3x the median change (births / deaths / loop resets that read as pops)
  rise_px_s    upward speed of the brightness pattern (row-profile cross-correlation between frames 2 apart)
  height, width  extent of the bright area (rows / cols above 20 % of the region's peak), and their wobble
Prints a table; with two regions also the ratio ours / reference.
"""
import subprocess
import sys

import numpy as np


def frames(path, t0, t1, dedupe=False, every=1):
    import cv2
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    out = []
    i = 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        t = i / fps
        i += 1
        if t < t0:
            continue
        if t1 and t > t1:
            break
        if (i - 1) % every:
            continue
        g = f[..., ::-1].astype(np.float32)
        if dedupe and out and np.abs(g - out[-1]).mean() < 0.3:
            continue                                  # a repeated presentation (xemu presents a 30 fps game at 60 Hz)
        out.append(g)
    if dedupe:
        fps = len(out) / max(1e-3, (i / fps) - t0 if not t1 else min(t1, i / fps) - t0)
    return np.stack(out), fps / every


def region_stats(F, fps, box):
    x0, y0, x1, y1 = box
    R = F[:, y0:y1, x0:x1]
    g = R[..., 0] * 0.299 + R[..., 1] * 0.587 + R[..., 2] * 0.114
    bg = np.percentile(g, 1, axis=0)                     # per-pixel background (darkest moment)
    g = np.clip(g - bg, 0, None)
    e = g.mean((1, 2))
    s = {"energy": float(e.mean())}
    x = e - e.mean()
    sp = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    fr = np.fft.rfftfreq(len(x), 1.0 / fps)
    band = (fr >= 0.5) & (fr <= 15)
    s["flicker_hz"] = float(fr[band][np.argmax(sp[band])]) if band.any() else 0.0
    s["flicker_amp"] = float(e.std() / max(1e-6, e.mean()))
    d1 = np.abs(np.diff(g, axis=0)).mean((1, 2))                      # |f(t) - f(t-1)|
    d2 = np.abs(g[2:] - g[:-2]).mean((1, 2)) * 0.5                     # half the 2-frame change
    s["step"] = float(np.median(d1[1:] / np.maximum(1e-6, d2)))
    s["pop"] = float((d1 > 3 * np.median(d1)).mean())
    rows = g.mean(2)                                                   # (T, H) vertical profile
    lags = []
    for t in range(len(rows) - 2):
        a, b = rows[t] - rows[t].mean(), rows[t + 2] - rows[t + 2].mean()
        c = np.correlate(b, a, "full")
        lag = np.argmax(c) - (len(a) - 1)
        if abs(lag) < len(a) // 4:
            lags.append(lag)
    s["rise_px_s"] = float(-np.mean(lags) * fps / 2.0) if lags else 0.0
    pk = np.percentile(g, 99.5)
    m = g > 0.2 * pk
    hgt = m.any(2).sum(1).astype(float)
    wid = m.any(1).sum(1).astype(float)
    s["height"], s["height_wob"] = float(hgt.mean()), float(hgt.std() / max(1, hgt.mean()))
    s["width"], s["width_wob"] = float(wid.mean()), float(wid.std() / max(1, wid.mean()))
    return s


def main():
    a = sys.argv[1:]
    path = a[0]
    t0 = float(a[a.index("--t0") + 1]) if "--t0" in a else 0.0
    t1 = float(a[a.index("--t1") + 1]) if "--t1" in a else 0.0
    labels = a[a.index("--label") + 1].split(",") if "--label" in a else None
    boxes = [tuple(int(v) for v in x.split(",")) for x in a[1:] if x.count(",") == 3]
    F, fps = frames(path, t0, t1, "--dedupe" in a, int(a[a.index("--every") + 1]) if "--every" in a else 1)
    res = [region_stats(F, fps, b) for b in boxes]
    keys = list(res[0])
    labels = labels or ["r%d" % i for i in range(len(res))]
    print("%-12s" % "stat" + "".join("%12s" % l for l in labels) + ("%12s" % "ratio" if len(res) == 2 else ""))
    for k in keys:
        row = "%-12s" % k + "".join("%12.3f" % r[k] for r in res)
        if len(res) == 2:
            row += "%12.2f" % (res[1][k] / res[0][k] if res[0][k] else 0.0)
        print(row)
    print("frames %d at %.1f fps" % (len(F), fps))


if __name__ == "__main__":
    main()
