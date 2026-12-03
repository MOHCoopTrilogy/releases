"""[eagunbass] run the worktree's eadiscsfx NPC_FIRE build on the disc for a level; write the pools + alias text to
<out>, and run npc_fire_retarget on the user's pak copy's AI gun tiks / cannon tik (already retargeted: tests the far
line). usage: buildtest.py <level> <out> <worktree>"""
import sys, os, io, types, zipfile
lv, out, wt = sys.argv[1:4]
sys.path.insert(0, r"H:\hzm_work\decodeaudit\snd\eagun")
from common import disc   # noqa: E402  (puts main's docs/tools/ea on the path)
sys.path.insert(0, os.path.join(wt, "docs", "tools", "ea"))
for m in [k for k in sys.modules if k == "eadiscsfx"]:
    del sys.modules[m]
import eadiscsfx as X   # noqa: E402
assert os.path.abspath(X.__file__).lower().startswith(os.path.abspath(wt).lower()), X.__file__
VGM = r"H:\hzm_work\frontline_tools\hzmconv_release\dist\hzmconv\tools\vgmstream\vgmstream-cli.exe"
X.TARGETS = []
os.environ["EA_PICKUP_SFX"] = "0"
L = types.SimpleNamespace(disc=disc)
files = {}
z = zipfile.ZipFile(r"H:\hzm_work\eagunbass\pak\zzzz_coop_ea_%s.pk3" % lv)
bridge = z.read("ubersound/ea_aliasbridge.scr").decode("latin-1")
done = X.build(L, lv, VGM, files, bridge, log=print)
X.ANIM_NEEDED.clear()
os.makedirs(out, exist_ok=True)
for rel, b in files.items():
    p = os.path.join(out, rel.replace("/", os.sep))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(b)
tiks = {n: z.read(n) for n in z.namelist() if n.endswith(".tik") and (
    n.startswith("models/weapons/coop_ea%s_" % lv.replace("_", "")) or "panzer_cannon" in n)}
before = dict(tiks)
X.npc_fire_retarget(tiks, lv, done, log=print)
for n in tiks:
    if tiks[n] != before[n]:
        a, b = before[n].decode("latin-1").splitlines(), tiks[n].decode("latin-1").splitlines()
        print("TIK", n, len(b) - len(a), "lines added:", [l.strip() for l in b if "_far" in l])
        p = os.path.join(out, n.replace("/", os.sep))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(tiks[n])
print("FAR", X.FAR)
