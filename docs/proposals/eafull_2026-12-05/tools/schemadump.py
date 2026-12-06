"""eafull r4: dump a LEVEL_A.STR object class's property schema (hash, type, offset -> record word) next to its
record values.   python -B schemadump.py Class [Class...]
Schema = {u32 class name string index, u32 size, u32 flags, u32 n, n x (u32 property CRC32, u32 type, u32 offset)};
record word = 15 + offset / 4. Types seen: 1 int, 2 string, 4 float, 5 bool, 6 list pointer (chunk offset - 0x20),
7 hash / enum, 8 resource path. Property names are CRC32 of plain names (Tactics 734b1c3e, Sprint e82c5081, Rush
550171d1, WaitTimer 0fd5d8d6, StartActive 3543808e, OneShot 6672b460, Loop 016db2d0, HeadTurn 48980d64)."""
import sys, struct, collections
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eadb
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
db = eadb.DB(d)
lo = d.find(db.c[:64])
for cls in sys.argv[1:]:
    ci = db.strs.index(cls)
    recs = db.of(cls)
    for o in range(lo, len(d) - 16, 4):
        a, sz, fl, n = struct.unpack_from("<4I", d, o)
        if a != ci or not (2 < n < 80) or sz > 0x400 or sz & 3:
            continue
        tr = [struct.unpack_from("<3I", d, o + 16 + 12 * k) for k in range(n)]
        if any(t > 20 or off >= sz for h, t, off in tr):
            continue
        print("== %s @%x size %x flags %x n %d" % (cls, o, sz, fl, n))
        for h, t, off in sorted(tr, key=lambda x: x[2]):
            w = 15 + off // 4
            vals = collections.Counter(r.w[w] for r in recs if w < len(r.w))
            print("   w%-3d t%-2d %08x  %s" % (w, t, h, " ".join("%x x%d" % kv for kv in vals.most_common(4))))
