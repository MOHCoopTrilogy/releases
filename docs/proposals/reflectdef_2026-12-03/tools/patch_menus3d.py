"""patch_menus3d.py - copy zzzzzzzzzzzzzz_hzm_menus3d.pk3 with some entries replaced and some added; every other entry is
copied with the same content, order, date and compression method. The pk3 is an untracked build artefact in the mod root
(copied verbatim by build.ps1), so the result is staged next to it for the integrator, never written over the original.

    python -I patch_menus3d.py <in pk3> <out pk3> <name>=<file> [...] [+<name>=<file> ...]

<name>=<file> replaces an existing entry; +<name>=<file> adds a new one (appended, date and compression of the pk3's
first entry). [2026-12-03] Added entries: the GRAPHICS radio's REFLECTIONS page art - its 3D overlay
(textures/menu/hzm_rdov_graphics_p2.jpg) and the flat radio's backdrops (textures/mohmenu/hzm_theme/bd_rs_graphics_*):
this pak sorts after zzzzzzzzzzzz_coop_fixes2, whose older copies of the page 1-2 backdrops would otherwise win.
"""
import sys
import zipfile

src, dst = sys.argv[1], sys.argv[2]
repl = dict(a.split("=", 1) for a in sys.argv[3:] if not a.startswith("+"))
adds = [a[1:].split("=", 1) for a in sys.argv[3:] if a.startswith("+")]
with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w") as zo:
    seen = set()
    infos = zi.infolist()
    have = {i.filename for i in infos}
    for info in infos:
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
    t = infos[0]
    for name, path in adds:
        assert name not in have, "already in the pk3 (replace it instead): %s" % name
        data = open(path, "rb").read()
        ni = zipfile.ZipInfo(name, t.date_time)
        ni.compress_type = t.compress_type
        ni.external_attr = t.external_attr
        zo.writestr(ni, data)
        print("added", name, len(data))
print("wrote", dst)
