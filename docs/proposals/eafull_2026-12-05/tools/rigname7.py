import sys, struct, zlib, re
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
xbe = open(r"H:\hzm_work\eafull\tools\default.xbe", "rb").read()
C = {}
for w in set(re.findall(rb"[A-Za-z_][A-Za-z0-9_ .\-]{2,80}", xbe + b"\0" + d)):
    s = w.decode("latin-1")
    for v in {s, s.lower(), s.split("\\")[-1], s.split("\\")[-1].split(".")[0], s.split("\\")[-1].split(".")[0].lower()}:
        C.setdefault(zlib.crc32(v.encode()) & 0xffffffff, v)
for line in open("rigee7.txt"):
    f = [x.strip() for x in line.split("|")]
    print(f[0], f[2], "rig", f[3], C.get(int(f[3], 16), "?"), "graph", f[5], C.get(int(f[5].strip("[]'"), 16), "?"))
