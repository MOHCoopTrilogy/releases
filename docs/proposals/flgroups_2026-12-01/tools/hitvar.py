"""[flgroups 2026-12-01] the 8300 hit variants that end in another pose (the flbulk tables' 123 / 125): per variant its
pose-state mask (W2 | W3 << 32: bit n = the pose state m29.f38 == n the draw takes it in), its after-effect mask W6 and
its root height change; which pose states they serve. usage: hitvar.py <level>"""
import collections
import struct
import sys
sys.path.insert(0, r"H:\hzm_work\wt_flgroups\docs\tools\frontline")
import flanim  # noqa: E402
import flanimconv  # noqa: E402

lv = sys.argv[1]
E = flanim.Emt(open(r"H:/hzm_work/frontline_study/u/%s/emt_%s.emt" % (lv, lv), "rb").read())
a = E.anims[8300]
by = collections.Counter()
rows = []
for ci, w, prm in a["variants"]:
    W = struct.unpack_from("<9I", E.d, prm + 4)
    ok = flanimconv.hit_ok(E, ci, prm)
    ae = W[6]
    fr = E.frames(ci)
    dz = fr[-1][1]["z"] - fr[0][1]["z"] if fr else 0
    mask = W[2] | (W[3] << 32)
    states = [n for n in range(64) if mask >> n & 1]
    cls = "ok" if ok else ("ae" if ae else "other")
    rows.append((ci, cls, states, ae, W[7], round(dz, 2), W[5]))
    if cls == "other":
        for s in states or ["any"]:
            by[s] += 1
print("variants", len(rows), "ok", sum(r[1] == "ok" for r in rows), "ae", sum(r[1] == "ae" for r in rows),
      "other", sum(r[1] == "other" for r in rows))
print("other variants by pose state (f38):", sorted(by.items(), key=lambda kv: str(kv[0])))
for r in rows:
    if r[1] == "other":
        print("clip %5d states %-20s W6 %d W7 %d dz %+.2f W5 %#x" % (r[0], ",".join(map(str, r[2])), r[3], r[4], r[5], r[6]))
