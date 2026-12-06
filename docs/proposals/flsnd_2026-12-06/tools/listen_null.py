r"""[flsnd 2026-12-06] null check for listen_probe: NCC of a clip at its logged starts vs at 40 random loud times
>0.6 s away from them.   listen_null.py <out dir> <guns pk3> <clip path> <client ms,...>"""
import sys, io, wave, zipfile, json
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
import numpy as np
from scipy.signal import fftconvolve, resample_poly
SR = 11025
D, PK, CL, TS = sys.argv[1], sys.argv[2], sys.argv[3], [int(x) / 1000.0 for x in sys.argv[4].split(",")]
z = zipfile.ZipFile(PK)
def load(b):
    w = wave.open(io.BytesIO(b) if isinstance(b, bytes) else b); sr, ch = w.getframerate(), w.getnchannels()
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float)
    if ch == 2: a = a.reshape(-1, 2).mean(1)
    g = np.gcd(sr, SR); return resample_poly(a, SR // g, sr // g)
X = load(open(D + "/audio.wav", "rb"))
off = json.load(open(D + "/sync.json"))["offset_s"]
r0 = load(z.read(CL))
refs = []
for p in np.arange(0.92, 1.11, 0.01):
    r = resample_poly(r0, 1000, int(round(1000 * p))); r = r - r.mean(); refs.append(r)
def ncc_at(t):
    a, b = int((t - 0.15) * SR), int((t + 0.15) * SR) + len(r0) + 400; seg = X[max(0, a):b]; bst = 0
    s2 = np.concatenate([[0], np.cumsum(seg ** 2)])
    for r in refs:
        if len(r) >= len(seg): continue
        c = fftconvolve(seg, r[::-1], "valid"); e = np.sqrt(s2[len(r):len(r) + len(c)] - s2[:len(c)]) + 1e-9
        bst = max(bst, float((c / (e * np.sqrt((r ** 2).sum()))).max()))
    return bst
rng = np.random.default_rng(1); nul = []
lo, hi = min(TS) + off - 15, max(TS) + off + 10
while len(nul) < 40:
    t = rng.uniform(lo, hi)
    if min(abs(t - (x + off)) for x in TS) < 0.6: continue
    if np.sqrt((X[int(t * SR):int((t + 0.3) * SR)] ** 2).mean()) < 100: continue
    nul.append(ncc_at(t))
print(CL.split("/")[-1], "true", [round(ncc_at(x + off), 3) for x in TS],
      "null max %.3f p95 %.3f median %.3f" % (max(nul), np.percentile(nul, 95), np.median(nul)))
