"""eafull r4: per class, every field index: how many distinct values over the level's records, read by the converter
(trace fields) or not, and a sample of values (u32 / f32 / string guess).   fieldvar.py Class [Class...]"""
import sys, json, collections, struct
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea")
sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eadb
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
db = eadb.DB(d)
TR = json.load(open(r"H:\hzm_work\eafull\audit\trace_ea_1_11.json"))
fr = TR.get("fields", {})


def show(v, db):
    f = struct.unpack("<f", struct.pack("<I", v))[0]
    if v == 0:
        return "0"
    if 0 < v < len(db.strs) and v < 200000 and db.strs[v] and db.strs[v].isprintable() and len(db.strs[v]) > 2:
        return "s:%s" % db.strs[v][:24]
    if 1e-4 < abs(f) < 1e6 and v > 0x1000000:
        return "%.3g" % f
    return "%x" % v


for cls in sys.argv[1:]:
    recs = db.of(cls)
    if not recs:
        print("==", cls, "no records"); continue
    rd = fr.get(cls, {})
    rset = set(int(k) for k in (rd.keys() if isinstance(rd, dict) else rd)) if rd else set()
    n = max(len(r.w) for r in recs)
    print("== %s  %d records, %d words; read: %s" % (cls, len(recs), n, sorted(rset)))
    for i in range(15, n):
        vals = collections.Counter(r.w[i] for r in recs if i < len(r.w))
        if len(vals) <= 1 and i not in rset:
            continue
        tag = "R" if i in rset else "-"
        print("  %3d %s %3d  %s" % (i, tag, len(vals), "  ".join("%s x%d" % (show(v, db), c) for v, c in vals.most_common(5))))
