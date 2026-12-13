#!/usr/bin/env python3
"""build_t1l1_drop.py - zzzzzzzzzz_coop_t1l1drop.pk3: the client assets of the Spearhead t1l1 night drop (sh_drop rounds 1-24).
Out of band like the sky2 / ring / trees paks: the tex pak baseline gate (check_tex_pak_baseline.py) blocks any file added
under the mod tree's models/, a release build restores the shipped tey pak (TRAPS: new models/ files vanish), and a new
.wav under sound/ would re-pack the 631 MB assets_snd pak. Contents (docs/tools/t1l1_drop/, copied verbatim):
  models/fx/coop_drop_*.tik, coop_sky_*.tik, coop_skyfx_*.tik   room-1 sky + world fx (sh_drop make_sky_tikis_v2.py & co)
  models/fx/coop_brk_*.tik, models/static/coop_brk_c47t.tik + C47_Interior/coop_brk_c47t.skd,
  models/vehicles/coop_c47ft_tail.tik + coop_c47ft/c47ft_tail.skd   the player's C-47 losing its tail (v1.10.105,
                                                                 gags/coop_t1l1_breakup.scr)
  sound/vehicle/coop_c47_dive.wav                                stock t1l1_PlaneCrash.wav 2.20-5.95 s (SOURCES.txt)
The scripts that spawn them (gags/coop_t1l1_*.scr, maps/t1l1*.scr), the shaders (scripts/zz_coop_sky_fx*.shader,
zz_coop_drop_drama.shader) and the ubersound aliases (ubersound/coop_t1l1drop.scr) are in the code pak. Ship this pak to
players and servers together with that code pak: without it the drop spawns models that do not exist.
  python docs/tools/build_t1l1_drop.py <out.pk3>"""
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "t1l1_drop")
SKIP = {"FILES.txt", "SOURCES.txt"}


def main(argv):
    out = argv[1]
    names = []
    for root, _, files in os.walk(SRC):
        for f in files:
            if f in SKIP:
                continue
            names.append(os.path.relpath(os.path.join(root, f), SRC).replace(os.sep, "/"))
    names.sort()
    # deterministic: sorted entries, fixed timestamp (an unchanged pak keeps its sha256 for the updater)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n in names:
            zi = zipfile.ZipInfo(n, date_time=(2026, 12, 8, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            with open(os.path.join(SRC, *n.split("/")), "rb") as fh:
                z.writestr(zi, fh.read())
    print(len(names), "files ->", out, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv)
