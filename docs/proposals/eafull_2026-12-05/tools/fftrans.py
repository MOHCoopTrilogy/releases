import sys, re, zlib
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eagraph
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
for gid, g in eagraph.graphs(d).items():
    m = re.search(rb"([ -~]{3,120}\.aso)", d[g.p:g.p + g.size])
    if not m or b"FixedFire" not in m.group(1): continue
    byh = {zlib.crc32(s["name"].encode("latin-1")) & 0xffffffff: s["name"] for s in g.states if s["name"]}
    print("transitions", len(g.transitions))
    for fr, to, h, z in g.transitions:
        print(fr, to, byh.get(h, "%08x" % h))
