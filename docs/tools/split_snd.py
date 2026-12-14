"""v1.10.38: keep zzzzzz_co-op_hzm_mod_assets_snd.pk3 identical to the released one: added/changed files under sound/
go to zzzzzz_co-op_hzm_mod_assets_sne.pk3 (sorts right after it); the tree gets the released bytes + entry mtimes back."""
import os, sys, zipfile, shutil, time
SRC = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
OLD = r"H:\hzm_archive\cdrive\hzm-root-integ136\build_out\zzzzzz_co-op_hzm_mod_assets_snd.pk3"
OUT = r"H:\hzm_work\rel1038\paks\zzzzzz_co-op_hzm_mod_assets_sne.pk3"
LIST = r"H:\hzm_work\rel1038\sne_touched.txt"
z = zipfile.ZipFile(OLD)
old = {i.filename: i for i in z.infolist()}
tree = {}
for root, ds, fs in os.walk(os.path.join(SRC, "sound")):
    for f in fs:
        p = os.path.join(root, f)
        if os.path.splitext(f)[1].lower() in (".bak", ".pk3", ".mp4"): continue
        tree[os.path.relpath(p, SRC).replace("\\", "/")] = p
added = sorted(r for r in tree if r not in old)
removed = sorted(r for r in old if r not in tree)
changed = sorted(r for r in tree if r in old and open(tree[r], "rb").read() != z.read(r))
print("added", len(added), "changed", len(changed), "removed", len(removed), added[:5], changed[:5], removed[:5])
side = {}
for r in added + changed:
    side[r] = open(tree[r], "rb").read()
for r in added:
    os.remove(tree[r])
for r in changed + removed:
    p = os.path.join(SRC, *r.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(z.read(r))
    t = time.mktime(old[r].date_time + (0, 0, -1))
    os.utime(p, (t, t))
open(LIST, "w").write("\n".join(added + changed + removed))
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as o:
    for r in sorted(side):
        zi = zipfile.ZipInfo(r, (2026, 10, 28, 12, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED; o.writestr(zi, side[r])
print("side pak", len(side), os.path.getsize(OUT))
