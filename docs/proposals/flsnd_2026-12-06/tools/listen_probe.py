r"""[flsnd 2026-12-06] listen_sync follow-up: for each started byo clip, the best pitch-searched NCC within +-W s of
its expected WAV time (offset from sync.json), with the whole clip (not 0.35 s) as the reference.   listen_probe.py <out dir> <guns pk3>"""
import io, json, re, sys, wave, zipfile
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
import numpy as np
from scipy.signal import fftconvolve, resample_poly
D, PK = sys.argv[1], sys.argv[2]
W, SR = 0.15, 11025
z = zipfile.ZipFile(PK)
def load(b):
    w = wave.open(io.BytesIO(b) if isinstance(b, bytes) else b)
    sr, ch = w.getframerate(), w.getnchannels()
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float)
    if ch == 2:
        a = a.reshape(-1, 2).mean(1)
    g = np.gcd(sr, SR)
    return resample_poly(a, SR // g, sr // g)
X = load(open(D + "/audio.wav", "rb"))
off = json.load(open(D + "/sync.json"))["offset_s"]
names = {n.lower(): n for n in z.namelist()}
for l in open(D + "/cl.log", encoding="latin-1"):
    m = re.search(r"OpenAL: (\d+) \(#\d+\) - (sound/weapons/byo/\S+)", l)
    if not m or m.group(2).lower() not in names:
        continue
    t = int(m.group(1)) / 1000.0 + off
    r0 = load(z.read(names[m.group(2).lower()]))
    a, b = int((t - W) * SR), int((t + W) * SR) + len(r0)
    seg = X[max(0, a):b]
    best = (0, 0, 0)
    for p in np.arange(0.92, 1.11, 0.01):
        r = resample_poly(r0, 1000, int(round(1000 * p)))
        r = r - r.mean()
        if len(r) >= len(seg):
            continue
        c = fftconvolve(seg, r[::-1], "valid")
        s2 = np.concatenate([[0], np.cumsum(seg ** 2)])
        e = np.sqrt(s2[len(r):len(r) + len(c)] - s2[:len(c)]) + 1e-9
        n = c / (e * np.sqrt((r ** 2).sum()) + 1e-9)
        k = int(np.argmax(n))
        if n[k] > best[0]:
            best = (float(n[k]), round((max(0, a) + k) / SR - t, 3) * 1000, round(p, 2))
    rms = float(np.sqrt((seg ** 2).mean()))
    print("%-62s client %6d  ncc %.3f  at %+6.0f ms  pitch %.2f  win rms %.0f" % (m.group(2)[19:], int(m.group(1)), best[0], best[1], best[2], rms))
