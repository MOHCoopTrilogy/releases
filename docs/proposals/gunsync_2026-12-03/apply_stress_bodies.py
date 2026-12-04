r"""v1.10.99 release: ship gunsync's per-row reload-sound byo gun bodies WITHOUT a new assets_tey pak.

models/weapons/byo/body/*.txt live under models/, so build.ps1's split_tex (HZM_SPLIT_TEX=1) moves every changed one into
zzzzzz_co-op_hzm_mod_assets_tey.pk3 (147 MB) - and the release recipe restores the shipped tey pak, which would silently
drop gunsync's bodies. coop_stress (13 z) sorts after the tey pak (6 z) and already changes this release (silpisads rows),
so the changed bodies ride there: same precedence as the tree copy for the engine, ~0 extra download.

  python apply_stress_bodies.py [--check]
Adds / replaces every models/weapons/byo/body/*.txt whose mod-tree bytes differ from the SHIPPED tey pak's member (new ones
too). Writes the pak in place (backup next to it as <pak>.pre_bodies once). Member date_time = the tree file's mtime;
compression deflated, as the rest of the pak. Idempotent: a second run changes nothing. --check: exit 1 if a body would
still need adding (use it before a release build)."""
import os, sys, time, shutil, zipfile

MOD = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
PAK = os.path.join(MOD, "zzzzzzzzzzzzz_coop_stress.pk3")
TEY = r"H:\hzm_work\rel1097\tey_shipped_1096.pk3"   # the shipped tey (v1.10.96 bytes, unchanged through v1.10.98)
DIR = "models/weapons/byo/body/"


def wanted():
    tey = zipfile.ZipFile(TEY)
    names = {n.lower(): n for n in tey.namelist()}
    out = {}
    d = os.path.join(MOD, *DIR.strip("/").split("/"))
    for f in sorted(os.listdir(d)):
        if not f.lower().endswith(".txt"):
            continue
        rel = DIR + f
        data = open(os.path.join(d, f), "rb").read()
        n = names.get(rel.lower())
        if n is None or tey.read(n) != data:
            out[rel] = (data, os.path.getmtime(os.path.join(d, f)))
    return out


def main():
    w = wanted()
    z = zipfile.ZipFile(PAK)
    have = {i.filename.lower(): i for i in z.infolist()}
    todo = {r: v for r, v in w.items() if r.lower() not in have or z.read(have[r.lower()]) != v[0]}
    print("bodies differing from the shipped tey: %d, still to put in coop_stress: %d" % (len(w), len(todo)))
    if "--check" in sys.argv:
        return 1 if todo else 0
    if not todo:
        return 0
    bak = PAK + ".pre_bodies"
    if not os.path.exists(bak):
        shutil.copy2(PAK, bak)
    tmp = PAK + ".tmp"
    with zipfile.ZipFile(tmp, "w") as zo:
        for i in z.infolist():
            if i.filename.lower() in {r.lower() for r in todo}:
                continue
            zi = zipfile.ZipInfo(i.filename, i.date_time)
            zi.compress_type, zi.external_attr = i.compress_type, i.external_attr
            zo.writestr(zi, z.read(i))
        for r in sorted(todo):
            data, mt = todo[r]
            zi = zipfile.ZipInfo(r, time.localtime(mt)[:6])
            zi.compress_type, zi.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            zo.writestr(zi, data)
            print("  +", r)
    z.close()
    with zipfile.ZipFile(tmp) as chk:
        assert chk.testzip() is None
    os.replace(tmp, PAK)
    print("wrote", PAK)
    return 0


if __name__ == "__main__":
    sys.exit(main())
