"""eafull r8: the cover graph's moves into cover_stand_exit_stand (core pose names, transition states)."""
import sys, zlib
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eagraph
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
for gid, g in eagraph.graphs(d).items():
    cp = g.core_poses()
    if 101 not in cp or 1 not in cp:
        continue
    print("graph %08x core poses" % gid, cp)
    byh = {zlib.crc32(s["name"].encode("latin-1")) & 0xffffffff: s["name"] for s in g.states if s["name"]}
    for fr, to, h, _z in g.transitions:
        if "exit_stand" in cp.get(to, "") or "exit_stand" in cp.get(fr, "") or "EXIT_STAND" in byh.get(h, "").upper():
            print(fr, cp.get(fr), "->", to, cp.get(to), "%08x" % h, byh.get(h))
