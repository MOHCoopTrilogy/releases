"""fire_pair.py - the 1:1 still pair (xemu | ours ...) at MATCHED fire scale (PLAN 6c round 45+).

    python fire_pair.py <out.png> "<video>|<x0,y0,x1,y1>|<t>|<label>|<fire height px>" ... [--h 600] [--zoom 2]

Each crop is resized so that its fire (height measured by fire_tone_stats / fire_ab_stats `H`) has the same on-screen
height as the FIRST clip's, then all crops are cut to the same window around their box centre and laid side by side
with a label strip. --zoom upsamples the final strip with NEAREST (pixel inspection, no smoothing added).
"""
import sys

import cv2
import numpy as np


def frame(path, t):
    c = cv2.VideoCapture(path)
    c.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
    ok, f = c.read()
    if not ok:
        raise SystemExit("no frame %s @ %s" % (path, t))
    return f


def main():
    args = [a for a in sys.argv[2:] if not a.startswith("--")]
    out = sys.argv[1]
    H = int(sys.argv[sys.argv.index("--h") + 1]) if "--h" in sys.argv else 420
    zoom = int(sys.argv[sys.argv.index("--zoom") + 1]) if "--zoom" in sys.argv else 1
    for k in ("--h", "--zoom"):
        if k in sys.argv:
            v = sys.argv[sys.argv.index(k) + 1]
            if v in args:
                args.remove(v)
    crops = []
    ref_h = None
    for a in args:
        p, box, t, lab, fh = a.split("|")
        x0, y0, x1, y1 = [int(v) for v in box.split(",")]
        f = frame(p, float(t))
        fh = float(fh)
        ref_h = ref_h or fh
        s = ref_h / fh
        f = cv2.resize(f, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        cx, cy = (x0 + x1) / 2 * s, (y0 + y1) / 2 * s
        w = int(H * 0.85)
        xa, ya = int(cx - w / 2), int(cy - H / 2)
        pad = cv2.copyMakeBorder(f, H, H, H, H, cv2.BORDER_CONSTANT, value=(0, 0, 0))
        c = pad[ya + H:ya + 2 * H, xa + H:xa + H + w].copy()
        cv2.rectangle(c, (0, 0), (w, 22), (0, 0, 0), -1)
        cv2.putText(c, lab, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (235, 235, 235), 1, cv2.LINE_AA)
        crops.append(c)
    strip = np.concatenate(crops, 1)
    if zoom > 1:
        strip = cv2.resize(strip, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(out, strip)
    print(out, strip.shape)


if __name__ == "__main__":
    main()
