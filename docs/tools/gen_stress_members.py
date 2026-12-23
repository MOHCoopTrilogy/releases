"""gen_stress_members.py - put mod-tree files into zzzzzzzzzzzzz_coop_stress.pk3 where that pak shadows them (v1.10.113).

    python -I docs/tools/gen_stress_members.py <in.pk3> <out.pk3>

The stress pak carries whole-file copies of player animation lists and sorts above the mod paks, so a change to such a file in the
mod tree never reaches a player (found 2026-12-23: the MG 42's aimed reload was only in the mod tree's anims_shared.txt).
Names: gen_smallfix_pak.STRESSFILES, bytes from the mod repo's HEAD. Every other member is copied as it is, same order and stamps.
"""
import os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_smallfix_pak as g


def main(src, dst):
    want = {n.lower(): g.modfile(n) for n in g.STRESSFILES}
    done = []
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst + ".tmp", "w", zipfile.ZIP_DEFLATED) as b:
        for i in a.infolist():
            d = a.read(i.filename)
            k = i.filename.lower()
            if k in want and want[k].replace(b"\r\n", b"\n") != d.replace(b"\r\n", b"\n"):
                d = want[k]
                done.append(i.filename)
            b.writestr(i, d, compresslevel=9)
        missing = set(want) - {n.lower() for n in a.namelist()}
        if missing:
            raise SystemExit("not in the stress pak: %s" % sorted(missing))
    os.replace(dst + ".tmp", dst)
    print("stress pak: %d member(s) replaced %s, %d bytes" % (len(done), done, os.path.getsize(dst)))


if __name__ == "__main__":
    main(*sys.argv[1:3])
