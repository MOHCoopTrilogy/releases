import sys, zlib
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eagraph
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
G = eagraph.graphs(d)
for gid, g in G.items():
    names = [s["name"] for s in g.states]
    if any("MELEE" in n for n in names):
        byh = {zlib.crc32(n.encode("latin-1")) & 0xffffffff: n for n in names}
        print("graph %08x states %d trans %d" % (gid, len(g.states), len(g.transitions)))
        for s in g.states: print("  S", s["id"], s["name"])
        for t in g.transitions: print("  T", t[0], t[1], byh.get(t[2], "%08x" % t[2]), t[3])
