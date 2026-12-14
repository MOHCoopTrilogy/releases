import sys, math
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eaanim
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
B = eaanim.Bank(d)
for h in sys.argv[1:]:
    c = B.clip(int(h, 16)); dur = c["duration"]
    a, b = B.sample(c, 0.0), B.sample(c, dur)
    big = [(j, a[j][1], b[j][1]) for j in a if math.dist(a[j][1], (0, 0, 0)) > 0.4]
    print(h, "dur %.2f" % dur, " ".join("%08x:(%.2f %.2f %.2f)->(%.2f %.2f %.2f)" % (j, *p, *q) for j, p, q in big[:3]))
