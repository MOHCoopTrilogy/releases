#!/usr/bin/env python3
r"""[flanvil 2026-12-03] loudness of the fight runs' WAVs (OpenAL Soft wave writer, 48 kHz stereo int16).
usage: fight_audio.py <after dir> <before dir>
The WAV holds digital silence while s_volume is 0, so the loud stretches are: the calibration series (8 groups of 8 one-shots,
2.5 s apart) and the 20 s of combat. Per calibration event: peak and 120 ms RMS (dBFS) from its onset; per group the
median. Combat: RMS / peak over the 20 s, transient census (onsets by a 10 ms envelope)."""
import json, os, sys, wave
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
import numpy as np

CALIB = ["kar98 fire @450", "mp40 fire @450", "kar98 fire @150", "fly-by (snd_b_zing) @listener",
         "impact dirt @150", "impact stone @150", "impact wood @150", "impact metal @150"]


def read(p):
    w = wave.open(p, "rb")
    n, ch, sw, fr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
    a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float64) / 32768.0
    return a.reshape(-1, ch), fr


def db(x):
    return 20 * np.log10(max(x, 1e-9))


def segments(x, fr, gap=0.6, floor=1e-4):
    """loud stretches separated by >= gap s of digital silence (|x| < floor)"""
    m = np.abs(x).max(axis=1) > floor
    idx = np.flatnonzero(m)
    if not len(idx):
        return []
    segs, s0, prev = [], idx[0], idx[0]
    g = int(gap * fr)
    for i in idx[1:]:
        if i - prev > g:
            segs.append((s0, prev))
            s0 = i
        prev = i
    segs.append((s0, prev))
    return segs


def env(x, fr, win=0.01):
    mono = np.abs(x).max(axis=1)
    k = int(win * fr)
    n = len(mono) // k
    return mono[:n * k].reshape(n, k).max(axis=1), k


def onsets(x, fr, thr_db=-40, rise_db=12):
    e, k = env(x, fr)
    ed = 20 * np.log10(e + 1e-9)
    out = []
    last = -999
    for i in range(3, len(ed)):
        if ed[i] > thr_db and ed[i] - ed[i - 3] > rise_db and i - last > 15:
            out.append(i * k)
            last = i
    return out


def event_levels(x, fr, s):
    seg = x[s:s + int(0.12 * fr)]
    mono = seg.mean(axis=1)
    return db(np.abs(seg).max()), db(np.sqrt(np.mean(mono ** 2)))


def analyse(d):
    """calibration: the first 8 silence-delimited blocks (gap >= 1.2 s) are the 8 groups in CALIB order; inside each,
    shots by onset detection (the schedule/wall-clock alignment drifted - bug-12056). combat: the first block that
    starts more than 75 s after the first sound."""
    x, fr = read(os.path.join(d, "audio.wav"))
    segs = [(a, b) for a, b in segments(x, fr, gap=1.2) if b - a > 0.5 * fr]
    res = {"wav_secs": round(len(x) / fr, 1)}
    cal = []
    for (a, b), what in zip(segs[:8], CALIB):
        seg = x[a:b]
        e, k = env(seg, fr)
        ed = 20 * np.log10(e + 1e-9)
        on = []
        for i in range(3, len(ed)):
            if ed[i] > -60 and ed[i] - ed[i - 3] > 15 and (not on or i - on[-1] > 40):
                on.append(i)
        pk = [float(ed[i:i + 30].max()) for i in on]
        cal.append({"what": what, "n": len(on), "peak_med": round(float(np.median(pk)), 1),
                    "peak_min": round(min(pk), 1), "peak_max": round(max(pk), 1)})
    res["calib"] = cal
    t0 = segs[0][0]
    ca, cb = segs[0][0] - fr // 2, segs[7][1] + fr // 2
    big = [(a, b) for a, b in segments(x, fr, gap=2.5) if a > t0 + 75 * fr]
    a, b = big[0]
    xc = x[a:b]
    mono = xc.mean(axis=1)
    oc = onsets(xc, fr)
    lv = sorted(event_levels(xc, fr, o)[0] for o in oc)
    res["combat"] = {"secs": round(len(xc) / fr, 1), "rms": round(db(np.sqrt(np.mean(mono ** 2))), 1),
                     "peak": round(db(np.abs(xc).max()), 1), "onsets": len(oc)}
    if lv:
        res["combat"]["onset_peak_p10_p50_p90"] = [round(float(np.percentile(lv, q)), 1) for q in (10, 50, 90)]
    for nm, (p0, p1) in (("combat", (a, b)), ("calib", (ca, cb))):
        w = wave.open(os.path.join(d, "%s.wav" % nm), "wb")
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(fr)
        w.writeframes((np.clip(x[p0:p1], -1, 1) * 32767).astype(np.int16).tobytes())
        w.close()
    return res


if __name__ == "__main__":
    out = {}
    for d in sys.argv[1:]:
        out[d] = analyse(d)
        print(json.dumps(out[d], indent=1))
    if len(sys.argv) == 3:
        a, b = out[sys.argv[1]]["calib"], out[sys.argv[2]]["calib"]
        print("\nrelative to the kar98 @450 group (peak median dB):")
        for ga, gb in zip(a, b):
            print("  %-32s after %+6.1f  before %+6.1f  (after-before %+5.1f)" % (
                ga["what"], ga["peak_med"] - a[0]["peak_med"], gb["peak_med"] - b[0]["peak_med"],
                ga["peak_med"] - gb["peak_med"]))
