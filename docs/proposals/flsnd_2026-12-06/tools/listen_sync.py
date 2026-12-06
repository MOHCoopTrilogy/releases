r"""[flsnd 2026-12-06] listen_test.py analysis: each disc clip of the guns pak searched in the WAV by a pitch-searched
normalised cross-correlation (the aliases draw pitch base + random x mod: raise 0.952..1.074, grenade 0.928..1.099);
hits NCC >= TH, then the WAV clock is fitted to the command clock (median offset of the switch events whose expected
clip was found) and every event gets its clip + delay.   listen_sync.py <out dir> <guns pk3>"""
import io, json, sys, wave, zipfile
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
import numpy as np
from scipy.signal import fftconvolve, resample_poly

D, PK = sys.argv[1], sys.argv[2]
TH = 0.55
SR = 11025
z = zipfile.ZipFile(PK)
REF = {"colt": "sound/weapons/byo/colt45_fl/fl_colt45_snd_raise.wav",
       "m1": "sound/weapons/byo/m1_garand_fl/fl_m1_snd_raise.wav",
       "colt_dry": "sound/weapons/byo/colt45_fl/colt45_snd_noammo.wav"}
REF = {k: v for k, v in REF.items() if v in z.namelist()}
for n in z.namelist():
    pass
import re
for tik, key, al in (("models/weapons/byo/m2frag_grenade_sp_start_fl.tik", "nade_raise", "fl_m2frag_snd_raise"),
                     ("models/weapons/byo/steilhandgranate_start_fl.tik", "stick_throw", "steilhandgranate_snd_grenade_throw"),
                     ("models/weapons/byo/steilhandgranate_start_fl.tik", "stick_pull", "steilhandgranate_snd_grenade_pull"),
                     ("models/weapons/byo/m2frag_grenade_sp_start_fl.tik", "frag_throw", "m2frag_snd_grenade_throw")):
    if tik not in z.namelist():
        continue
    t = z.read(tik).decode("latin-1")
    REF[key] = re.search(r"aliascache %s (\S+)" % al, t).group(1)


def load(b):
    w = wave.open(io.BytesIO(b) if isinstance(b, bytes) else b)
    sr, ch = w.getframerate(), w.getnchannels()
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float)
    if ch == 2:
        a = a.reshape(-1, 2).mean(1)
    g = np.gcd(sr, SR)
    return resample_poly(a, SR // g, sr // g)


X = load(open(D + "/audio.wav", "rb"))
X2 = np.concatenate([[0], np.cumsum(X ** 2)])
hits = {}
for k, p in REF.items():
    r0 = load(z.read(p))
    best = None
    for pitch in np.arange(0.92, 1.11, 0.015):
        r = resample_poly(r0, 1000, int(round(1000 * pitch)))[: int(SR * 0.35)]
        r = r - r.mean()
        nr = np.sqrt((r ** 2).sum()) + 1e-9
        c = fftconvolve(X, r[::-1], "valid")
        e = np.sqrt(X2[len(r):len(r) + len(c)] - X2[:len(c)]) + 1e-9
        ncc = c / (e * nr)
        best = ncc if best is None else np.maximum(best[:min(len(best), len(ncc))], ncc[:min(len(best), len(ncc))])
    pk = []
    i = 0
    idx = np.where(best >= TH)[0]
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and idx[j + 1] - idx[i] < SR * 0.3:
            j += 1
        seg = idx[i:j + 1]
        m = seg[np.argmax(best[seg])]
        pk.append((round(m / SR, 3), round(float(best[m]), 3)))
        i = j + 1
    hits[k] = pk
import re as _re
P2K = {REF[k]: k for k in REF}
ev = []
for l in open(D + "/cl.log", encoding="latin-1"):
    m = _re.search(r"OpenAL: (\d+) \(#\d+\) - (\S+)", l)
    if m and m.group(2).lower() in {p.lower() for p in P2K}:
        k = [P2K[p] for p in P2K if p.lower() == m.group(2).lower()][0]
        ev.append((k, int(m.group(1)) / 1000.0))
# the WAV clock = the client's sound clock + one constant: the offset that puts the most started clips on a found peak
cands = [h[0] - t for k, t in ev for h in hits[k]]
best_o, best_n = None, -1
for o in cands:
    n = sum(any(abs(h[0] - (t + o)) < 0.03 for h in hits[k]) for k, t in ev)
    if n > best_n:
        best_n, best_o = n, o
rep = []
for k, t in ev:
    near = [h for h in hits[k] if abs(h[0] - (t + best_o)) < 0.1] if best_o is not None else []
    h = min(near, key=lambda x: abs(x[0] - (t + best_o))) if near else None
    rep.append({"clip": k, "client_ms": round(t * 1000), "found": bool(h), "residual_ms": round((h[0] - t - best_o) * 1000, 1) if h else None,
                "ncc": h[1] if h else None})
run = json.load(open(D + "/run.json"))
# each started clip against the command that caused it (client sound clock vs the harness clock: one constant too)
out = {"offset_s": best_o, "started": len(ev), "found": best_n, "events": rep, "hits": hits, "commands": run["events"]}
json.dump(out, open(D + "/sync.json", "w"), indent=1, default=float)
for r in rep:
    print(r)
print("started", len(ev), "found in WAV", best_n)
