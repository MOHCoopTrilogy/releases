"""eafull r7: run eachar.build (characters + eaanimconv) on 1_11 alone and print the rig entry / exit data lines; the
written files are kept in memory (and the .skc / tiki of the new aliases dumped to rigio_out/ for a pak overlay)."""
import sys, os, time
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eachar, eaanimconv
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
files, lines = {}, []
t = time.time()
eachar.build(d, "1_11", r"G:\GOG\Medal of Honor - Allied Assault War Chest", files, lines, log=lambda *a: print(*a, flush=True) if "rig" in str(a[0]) or "mmg" in str(a[0]) else None)
print("build %.0f s, %d files, %d lines" % (time.time() - t, len(files), len(lines)))
out = r"H:\hzm_work\eafull\tools\rigio_out"
os.makedirs(out, exist_ok=True)
open(os.path.join(out, "lines.txt"), "w").write("\n".join(lines))
import pickle
pickle.dump(files, open(os.path.join(out, "files.pkl"), "wb"))
for l in lines:
    if "ea_rigIo" in l: print(l)
