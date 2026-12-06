"""eafull r7 (item 4): every LEVEL_A.STR on the disc - where 'muzzleNPC' (text), crc32('muzzlenpc') and its
StaticObjectType id b095be01 occur, by owning chunk; plus the XBE. A reference = an occurrence outside the object's own
definition chunks (its StaticObjectType, its mesh, the level resource table)."""
import sys, struct, zlib, re, collections
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eanav
from flcore import Disc
D = Disc(common.EA_ISO)
xbe = open("default.xbe", "rb").read()
TN = {}
for w in set(re.findall(rb"[A-Za-z_][A-Za-z0-9_]{3,60}Type", xbe)):
    TN[zlib.crc32(w) & 0xffffffff] = w.decode()
pats = {"text": b"muzzlenpc", "crc": struct.pack("<I", 0xa4c37e28), "id": struct.pack("<I", 0xb095be01)}
print("XBE:", {k: xbe.lower().count(p) if k == "text" else xbe.count(p) for k, p in pats.items()})
tot = collections.Counter()
for p in sorted(D.index):
    if not p.upper().endswith("LEVEL_A.STR"): continue
    d = D.read(p); low = d.lower()
    ch = [(q, cid, typ, sz) for q, cid, typ, sz in eanav.chunks(d)]
    def owner(i):
        for q, cid, typ, sz in ch:
            if q <= i < q + sz: return "%s:%08x" % (TN.get(typ, "%08x" % typ), cid)
        return "outside-chunks"
    row = []
    for k, pt in pats.items():
        hay = low if k == "text" else d
        i = hay.find(pt); own = collections.Counter()
        while i >= 0:
            own[owner(i)] += 1; i = hay.find(pt, i + 1)
        for o, n in own.items(): tot[(k, o.split(":")[0])] += n
        row.append("%s %s" % (k, dict(own)))
    print(p, " | ".join(row))
print("TOTAL by owner type:")
for (k, t), n in sorted(tot.items()): print("  %-5s %-36s %d" % (k, t, n))
