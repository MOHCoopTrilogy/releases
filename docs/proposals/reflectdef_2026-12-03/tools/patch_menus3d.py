"""patch_menus3d.py - copy zzzzzzzzzzzzzz_hzm_menus3d.pk3 with some ui/*.urc entries replaced; every other entry is copied
with the same content, order, date and compression method. The pk3 is an untracked build artefact in the mod root (copied
verbatim by build.ps1), so the result is staged next to it for the integrator, never written over the original.

    python -I patch_menus3d.py <in pk3> <out pk3> <ui/name.urc>=<file> [...]
"""
import sys
import zipfile

src, dst = sys.argv[1], sys.argv[2]
repl = dict(a.split("=", 1) for a in sys.argv[3:])
with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w") as zo:
    seen = set()
    for info in zi.infolist():
        if info.filename in repl:
            data = open(repl[info.filename], "rb").read()
            ni = zipfile.ZipInfo(info.filename, info.date_time)
            ni.compress_type = info.compress_type
            ni.external_attr = info.external_attr
            zo.writestr(ni, data)
            seen.add(info.filename)
            print("replaced", info.filename, len(data))
        else:
            zo.writestr(info, zi.read(info.filename))
    missing = set(repl) - seen
    assert not missing, "not in the pk3: %s" % sorted(missing)
print("wrote", dst)
