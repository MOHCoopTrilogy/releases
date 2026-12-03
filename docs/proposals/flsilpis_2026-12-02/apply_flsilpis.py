"""apply_flsilpis.py - the Frontline Hi-Standard still racked its slide by hand after every shot (user 2026-12-02: "I see
you pulling the slide still", "frontlines silenced pistol is semi auto with no cocking").

Cause: S27c's per-weapon hands row `coopr_hi_standard_silenced_frontline_fire` lives in the mod tree's
models/player/base/fps_anims_pistol.txt (packed into zzzzzz_co-op_hzm_mod_assets_tey.pk3), but the three out-of-band
paks that sort after it (coop_fixes, coop_fixes2, coop_stress) carry whole-file copies of fps_anims_pistol.txt without
that row; the last one (coop_stress) wins, so the cgame found no per-weapon row and played histandard_fire
(fire_hp.skc, the stock hand rack). Same trap as bug-10899 (anims_shared.txt).

Fix: insert the row after `histandard_fire` in each pak's copy (every other entry copied byte-for-byte). Inserting,
not stripping the entry (bug-10899's way): the pak copies hold rows the mod tree's copy does not.

    python apply_flsilpis.py                         dry run (stages into H:/hzm_work/flsilpis/paks)
    python apply_flsilpis.py --apply [--base DIR]    back up to H:/hzm_work/flsilpis/bak, replace the paks in DIR
"""
import os
import shutil
import sys
import zipfile

STAGE = r"H:\hzm_work\flsilpis\paks"
BAK = r"H:\hzm_work\flsilpis\bak"
PAKS = ["zzzzzzzzzz_coop_fixes.pk3", "zzzzzzzzzzzz_coop_fixes2.pk3", "zzzzzzzzzzzzz_coop_stress.pk3"]
ENTRY = "models/player/base/fps_anims_pistol.txt"
ROW = b"\tcoopr_hi_standard_silenced_frontline_fire\tviewmodel/pistol/coop_histandardfl_fire.skc\tcrossblend 0.05"
KEY = b"coopr_hi_standard_silenced_frontline_fire"


def arg(n, d):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


BASE = arg("--base", r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod")


def patch_text(b):
    if KEY in b:
        return None
    nl = b"\r\n" if b"\r\n" in b else b"\n"
    lines = b.split(nl)
    for i, l in enumerate(lines):
        t = l.strip().split()
        if t and t[0] == b"histandard_fire":
            lines.insert(i + 1, ROW)
            return nl.join(lines)
    raise SystemExit("no histandard_fire row in the pak copy")


def main():
    os.makedirs(STAGE, exist_ok=True)
    plan = []
    for p in PAKS:
        live, staged = os.path.join(BASE, p), os.path.join(STAGE, p)
        zin = zipfile.ZipFile(live)
        names = [i.filename for i in zin.infolist()]
        hit = [n for n in names if n.lower() == ENTRY]
        if not hit:
            print("%s: no %s" % (p, ENTRY))
            continue
        new = patch_text(zin.read(hit[0]))
        if new is None:
            print("%s: row already there" % p)
            continue
        with zipfile.ZipFile(staged, "w") as zout:
            for i in zin.infolist():
                data = new if i.filename == hit[0] else zin.read(i.filename)
                zi = zipfile.ZipInfo(i.filename, i.date_time)
                zi.compress_type, zi.external_attr = i.compress_type, i.external_attr
                zout.writestr(zi, data)
        zin.close()
        chk = zipfile.ZipFile(staged)
        assert KEY in chk.read(hit[0]) and len(chk.namelist()) == len(names)
        chk.close()
        plan.append((live, staged))
        print("%s: row inserted (staged %s)" % (p, staged))
    if "--apply" not in sys.argv:
        print("dry run - pass --apply")
        return 0
    os.makedirs(BAK, exist_ok=True)
    for live, staged in plan:
        shutil.copy2(live, os.path.join(BAK, os.path.basename(live)))
        shutil.copy2(staged, live + ".new")
        os.replace(live + ".new", live)
        print("applied", live)
    return 0


if __name__ == "__main__":
    sys.exit(main())
