import sys, struct, zlib, re, collections
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eanav
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
xbe = open(r"H:\hzm_work\eafull\tools\default.xbe", "rb").read()
C = {}
for w in set(re.findall(rb"[A-Za-z_][A-Za-z0-9_ .\-]{2,80}", xbe + b"\0" + d)):
    C.setdefault(zlib.crc32(w) & 0xffffffff, w.decode("latin-1"))
TN = {zlib.crc32(s.encode()) & 0xffffffff: s for s in ["RuntimeRigDefinitionType", "RuntimeRigEntryDefinitionType",
      "RuntimeRigExitDefinitionType", "RuntimeRigTemplateType", "RuntimeRigInstanceType", "RuntimeRigCollectionType"]}
ch = {}
for p, cid, typ, sz in eanav.chunks(d): ch[cid] = (p, typ, sz)
def tname(t): return TN.get(t, C.get(t, "%08x" % t))
def owner(pos):
    for cid, (p, t, sz) in ch.items():
        if p <= pos < p + sz: return cid
rig = {}
for cid, (p, t, sz) in ch.items():
    if TN.get(t) == "RuntimeRigDefinitionType":
        f = eanav._tlv(d, p)
        g = f.get(0x6452bcfe, (0, b""))[1]
        tags = f.get(0xe65d80af, (0, b""))[1]
        tl = [C.get(struct.unpack_from("<I", tags, i)[0], "?") for i in range(0, len(tags), 4)] if len(tags) != 4 else [C.get(struct.unpack("<I", tags)[0], "?")]
        rig[cid] = (tl, ["%08x" % struct.unpack_from("<I", g, 0)[0]] if g else [])
rows = []
for cid, (p, t, sz) in sorted(ch.items(), key=lambda x: x[1][0]):
    if TN.get(t) in ("RuntimeRigEntryDefinitionType", "RuntimeRigExitDefinitionType"):
        f = eanav._tlv(d, p)
        st = C.get(struct.unpack("<I", f[0xe4b5ae33][1])[0], "?")
        rd = struct.unpack_from("<I", f[0x276d2c08][1], 0)[0] if 0x276d2c08 in f else 0
        refs = []
        k = 0
        pat = struct.pack("<I", cid)
        while True:
            k = d.find(pat, k + 1)
            if k < 0: break
            o = owner(k)
            if o != cid: refs.append("%s:%08x" % (tname(ch[o][1]) if o in ch else "?", o or 0))
        rows.append((TN[t][10:15], "%08x" % cid, st, "%08x" % rd, rig.get(rd, ([], []))[0], rig.get(rd, ([], []))[1], collections.Counter(r.split(":")[0] for r in refs), refs[:3]))
for r in rows: print(*r, sep=" | ")
