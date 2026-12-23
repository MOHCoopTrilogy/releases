"""v1.10.37: keep zzzzzz_co-op_hzm_mod_assets_tex.pk3 byte-identical to the release.
Moves every added / changed file under textures/ models/ gfx/ env/ of the mod tree into a side pak
(zzzzzz_co-op_hzm_mod_assets_tey.pk3 - sorts right after the tex pak, before the code pak, so the
precedence equals 'inside the tex pak'), and restores the released bytes + mtime in the tree.
Run with -I. Writes a list of touched paths so the tree can be put back with git afterwards."""
import os, sys, shutil, zipfile, zlib, time
sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import check_tex_pak_baseline as cb
# [v1.10.113] files that ship in the small fix pak or the stress pak: taken out of the tree like the rest, never put into tey
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_smallfix_pak as smallfix
ELSEWHERE = {n.lower() for n in smallfix.MODFILES + smallfix.STRESSFILES}

SRC = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
REL_PAK = r"G:\GOG\Medal of Honor - Allied Assault War Chest\maintt\zzzzzz_co-op_hzm_mod_assets_tex.pk3"
# build.ps1 copies the side pak from here and the restore step reads tey_stage: keep the three in one folder
TEY = os.environ.get("HZM_TEY_DIR") or r"H:\hzm_work\rel1038"
STAGE = os.path.join(TEY, "tey_stage")
OUT = os.path.join(TEY, "paks", "zzzzzz_co-op_hzm_mod_assets_tey.pk3")
LIST = os.path.join(TEY, "tey_touched.txt")

meta, base = cb.read_baseline(os.path.join(r"C:\mohaa-coop-dev\docs\tools", "tex_pak_baseline.tsv"))
tree = cb.scan(SRC)
added = sorted(r for r in tree if r not in base)
removed = sorted(r for r in base if r not in tree)
changed = []
for r, (size, ticks, full) in tree.items():
    if r in base:
        bs, bt, bc = base[r]
        if size != bs or cb.crc_of(full) != bc:
            changed.append(r)
changed.sort()
# [v1.10.44] TOUCHED files (same bytes, new mtime - a generator rewrote them): the packer keys on mtime, so put the released time back
touched = 0
for r, (size, ticks, full) in tree.items():
    if r in base and r not in changed:
        bs, bt, bc = base[r]
        if ticks != bt:
            ns = (bt - cb.TICKS_EPOCH) * 100
            os.utime(full, ns=(ns, ns))
            touched += 1
print("touched (mtime restored)", touched)
print("added", len(added), "changed", len(changed), "removed", len(removed))
if removed:
    print("REMOVED files present - not handled:", removed[:10]); sys.exit(1)

rel = zipfile.ZipFile(REL_PAK)
names = {n.lower(): n for n in rel.namelist()}
if os.path.isdir(STAGE):
    shutil.rmtree(STAGE)
for r in added + changed:
    dst = os.path.join(STAGE, *r.split("/"))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(os.path.join(SRC, *r.split("/")), dst)
for r in added:
    os.remove(os.path.join(SRC, *r.split("/")))
for r in changed:
    bs, bt, bc = base[r]
    data = rel.read(names[r.lower()])
    assert len(data) == bs and "%08x" % (zlib.crc32(data) & 0xFFFFFFFF) == bc, r
    p = os.path.join(SRC, *r.split("/"))
    with open(p, "wb") as f:
        f.write(data)
    ns = (bt - cb.TICKS_EPOCH) * 100
    os.utime(p, ns=(ns, ns))
with open(LIST, "w") as f:
    f.write("\n".join(added + changed))
files = []
for root, ds, fs in os.walk(STAGE):
    for fn in fs:
        p = os.path.join(root, fn)
        if os.path.relpath(p, STAGE).replace("\\", "/").lower() in ELSEWHERE:
            continue
        files.append((os.path.relpath(p, STAGE).replace("\\", "/"), p))
files.sort()
# [v1.10.44] REPEAT-SAFE: a second run (e.g. build.ps1's HZM_SPLIT_TEX after a manual pre-build split) sees a tree that the first
# run already stripped, so it would write a side pak WITHOUT the first run's files - that dropped textures/menu/hzm_hot_glow.jpg
# (white squares on hover). Carry every entry of the existing side pak forward unless this run has a newer copy of that path.
prev = {}
if os.path.exists(OUT):
    with zipfile.ZipFile(OUT) as old:
        for info in old.infolist():
            prev[info.filename] = (info, old.read(info.filename))
staged = {r for r, p in files}
with zipfile.ZipFile(OUT + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
    for r in sorted(set(prev) | staged):
        if r in staged:
            p = dict(files)[r]
            st = os.stat(p)
            zi = zipfile.ZipInfo(r, time.localtime(st.st_mtime)[:6])
            zi.compress_type = zipfile.ZIP_DEFLATED
            with open(p, "rb") as f:
                z.writestr(zi, f.read())
        else:
            z.writestr(prev[r][0], prev[r][1])
os.replace(OUT + ".tmp", OUT)
files = list(set(prev) | staged)
print("side pak", OUT, len(files), "files", os.path.getsize(OUT))
