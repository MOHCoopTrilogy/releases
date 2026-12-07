"""t1l1: where are the sky / skyportal surfaces vs the terrain footprint, and what shaders are they."""
import sys, collections
sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import bsptrace

m = sys.argv[1] if len(sys.argv) > 1 else "t1l1"
B = bsptrace.BSP.load(m)
print("ver", B.ver, "shaders", len(B.shaders), "terrain patches", len(B.terrain))
xs = [k[0] for k in B.terrain]; ys = [k[1] for k in B.terrain]
if xs:
    print("terrain xy range", min(xs), max(xs) + 512, min(ys), max(ys) + 512)
agg = collections.defaultdict(lambda: [0, [1e9] * 3, [-1e9] * 3])
for name, mn, mx in B.surfaces():
    a = agg[name]
    a[0] += 1
    for i in range(3):
        a[1][i] = min(a[1][i], mn[i]); a[2][i] = max(a[2][i], mx[i])
for i, (n, sf, cf) in enumerate(B.shaders):
    if sf & 0x4 or "sky" in n.lower() or "portal" in n.lower():
        a = agg.get(n.lower())
        print("SKYISH %-50s surf=0x%x cont=0x%x n=%s %s" % (n, sf, cf, a and a[0], a and (tuple(int(v) for v in a[1]), tuple(int(v) for v in a[2]))))
print("--- top surfaces by count")
for n, a in sorted(agg.items(), key=lambda kv: -kv[1][0])[:25]:
    print("%5d %-50s %s %s" % (a[0], n, tuple(int(v) for v in a[1]), tuple(int(v) for v in a[2])))
# terrain patch shader names
