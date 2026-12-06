"""eafull r9 (C334): run eaprops._build_panzer alone, write its files under run/pz9 for inspection"""
import sys, os, struct
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eaprops
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
files, lines = {}, []
eaprops._build_panzer(d, "1_11", r"G:\GOG\Medal of Honor - Allied Assault War Chest", files, lines, print)
out = r"H:\hzm_work\eafull\run\pz9"
for k, v in files.items():
    p = os.path.join(out, k); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(v)
b = files["models/vehicles/ea_1_11/panzer_base.skd"]
blk, names = eaprops.skd_bones(b)
print(len(names), names[-22:])
t = files["models/vehicles/ea_1_11_panzer.tik"].decode()
i = t.find("animations"); print(t[i:i+200])
print([l for l in t.splitlines() if "tread" in l])
sh = files["scripts/ea_1_11_props.shader"].decode(); i = sh.find("_tread"); print(sh[i-20:i+300])
