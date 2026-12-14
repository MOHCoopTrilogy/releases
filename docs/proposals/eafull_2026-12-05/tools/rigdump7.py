"""eafull r7: dump RuntimeRig{Definition,EntryDefinition,ExitDefinition,Template}Type chunks of 1_11 LEVEL_A.STR (TLV)."""
import sys, struct, zlib, re, collections
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eanav
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
xbe = open(r"H:\hzm_work\eafull\tools\default.xbe", "rb").read()
words = set(re.findall(rb"[A-Za-z_][A-Za-z0-9_ ]{2,60}", xbe)) | set(re.findall(rb"[A-Za-z_][A-Za-z0-9_ .\-]{2,80}", d))
C = {}
for w in words:
    s = w.decode("latin-1"); C.setdefault(zlib.crc32(w) & 0xffffffff, s)
def nm(c): return C.get(c, "%08x" % c)
T = {zlib.crc32(s.encode()) & 0xffffffff: s for s in sys.argv[1:] or
     ["RuntimeRigDefinitionType", "RuntimeRigEntryDefinitionType", "RuntimeRigExitDefinitionType", "RuntimeRigTemplateType"]}
ids = {}
for p, cid, typ, sz in eanav.chunks(d): ids[cid] = (p, typ, sz)
def val(t, b):
    if len(b) == 4:
        v = struct.unpack("<I", b)[0]; f = struct.unpack("<f", b)[0]
        if v in ids: return "->%08x(%s)" % (v, nm(ids[v][1]))
        if v in C: return "crc:%s" % C[v]
        if 1e-4 < abs(f) < 1e6: return "%.4g" % f
        return "%x" % v
    if b and all(32 <= c < 127 for c in b.rstrip(b"\0")) and b.rstrip(b"\0"): return repr(b.rstrip(b"\0").decode())
    ws = [struct.unpack_from("<I", b, i)[0] for i in range(0, len(b) - len(b) % 4, 4)]
    return "[%d] " % len(b) + " ".join(("->%08x" % w if w in ids else (C[w] if w in C else "%x" % w)) for w in ws[:24])
for p, cid, typ, sz in eanav.chunks(d):
    if typ in T:
        f = eanav._tlv(d, p)
        print("== %s %08x @%x sz %d" % (T[typ], cid, p, sz))
        for k, (t, b) in f.items():
            print("   %-28s t%-3d %s" % (nm(k), t, val(t, b)))
