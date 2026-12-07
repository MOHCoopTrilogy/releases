#!/usr/bin/env python3
"""build_t1l1_sky2.py - zzzzzzzzzz_coop_t1l1sky2.pk3: t1l1's air war after landing (sh_drop item 6), its own pak so it
reverts on its own. Contents:
  gags/coop_t1l1_depth2.scr            docs/tools/t1l1_sky2/ (hand-written; runs depth.scr's builders in room 2)
  models/fx/coop_sky2_*.tik            docs/tools/t1l1_sky2/ (room 1's sky tikis x 0.15, from sh_drop make_sky_tikis_v2.py)
  models/static/coop_t1l1_ring2_*      docs/tools/gen_t1l1_ring2.py (generated here)
  scripts/zz_coop_t1l1_ring2.shader    idem
Needs the base mod's gags/coop_t1l1_depth.scr + coop_t1l1_ground.scr + scripts/zz_coop_sky_fx2.shader, and the engine's
r_hzmSkyboxSpeedLive (portal fog at the live skybox_speed) for the ground to take the stock fog exactly.
  python docs/tools/build_t1l1_sky2.py <out.pk3> [ring_ground.npz]"""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "t1l1_sky2")


def main(argv):
    out = argv[1]
    tmp = tempfile.mkdtemp(prefix="sky2_")
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "gen_t1l1_ring2.py"), tmp] + argv[2:3], check=True)
        for root, _, files in os.walk(SRC):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), SRC)
                d = os.path.join(tmp, rel)
                os.makedirs(os.path.dirname(d), exist_ok=True)
                shutil.copyfile(os.path.join(root, f), d)
        n = 0
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for root, _, files in os.walk(tmp):
                for f in sorted(files):
                    p = os.path.join(root, f)
                    z.write(p, os.path.relpath(p, tmp).replace(os.sep, "/"))
                    n += 1
        print(n, "files ->", out, os.path.getsize(out) // 1024, "KB")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv)
