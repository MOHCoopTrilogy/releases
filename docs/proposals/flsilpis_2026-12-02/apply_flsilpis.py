"""apply_flsilpis.py - the Frontline Hi-Standard still racked its slide by hand after every shot (user 2026-12-02: "I see
you pulling the slide still", "frontlines silenced pistol is semi auto with no cocking").

Cause: S27c's per-weapon hands row `coopr_hi_standard_silenced_frontline_fire` lives in the mod tree's
models/player/base/fps_anims_pistol.txt (packed into zzzzzz_co-op_hzm_mod_assets_tey.pk3), but the three out-of-band
paks that sort after it (coop_fixes, coop_fixes2, coop_stress) carry whole-file copies of fps_anims_pistol.txt without
that row; the last one (coop_stress) wins, so the cgame found no per-weapon row and played histandard_fire
(fire_hp.skc, the stock hand rack). Same trap as bug-10899 (anims_shared.txt).

Fix: insert the row after `histandard_fire` in each pak's copy (every other entry copied byte-for-byte). Inserting,
not stripping the entry (bug-10899's way): the pak copies hold rows the mod tree's copy does not.

Round 2 (silpisads, 2026-12-03; user on v1.10.98: "Frontline silenced still cocks when ads"): an AIMED shot still racked
the slide by hand. Not the server's rechamber (the histandard prefix has no rechamber / rechamber_ads row): the cgame's
client-only aimed per-shot cycle (cg_viewmodelanim.c, COOP_VM_ANIM_CYCLE, added 2026-10-12 for the stock hand-cycled gun)
plays `<prefix>_cycle_ads` = histandard_cycle_ads (32 frames, 1.07 s, the hand rack) when the clip drops while the
server's aim row `charge` is up. It tries the gun's own `coopr_<key>_cycle` + `coopr_<key>_cycle_ads` first
(CoopPerWeaponCycleRow - the Welrod's recipe), so this gun gets both rows on the HELD aim pose
viewmodel/pistol/histandard_ads2h.skc (the histandard_charge clip itself, 1 frame, 0.032 s): the cycle starts and hands
back to `charge` the next frame on the same pose - the hands stay still, only the gun's own slide moves (its fire_ads
clip, S27c). No `_cyclelast` row: the last round already plays no cycle. Stress pak only (it loads last and wins);
every other gun keeps its rows (exact-key lookup; no other gun has this key, the stock / finish Hi-Standards still find
histandard_cycle_ads).

    python apply_flsilpis.py                         dry run (stages into H:/hzm_work/flsilpis/paks)
    python apply_flsilpis.py --apply [--base DIR] [--bak DIR]   back up (default H:/hzm_work/flsilpis/bak), replace the paks in DIR
"""
import os
import shutil
import sys
import zipfile

STAGE = r"H:\hzm_work\flsilpis\paks"
BAK = r"H:\hzm_work\flsilpis\bak"
PAKS = ["zzzzzzzzzz_coop_fixes.pk3", "zzzzzzzzzzzz_coop_fixes2.pk3", "zzzzzzzzzzzzz_coop_stress.pk3"]
ENTRY = "models/player/base/fps_anims_pistol.txt"
HOLD = b"viewmodel/pistol/histandard_ads2h.skc"
# (key, full row, the row it goes after, paks it goes into); a key already in a pak copy is left alone
ROWS = [
    (b"coopr_hi_standard_silenced_frontline_fire",
     b"\tcoopr_hi_standard_silenced_frontline_fire\tviewmodel/pistol/coop_histandardfl_fire.skc\tcrossblend 0.05",
     b"histandard_fire", PAKS[2:]),   # round 1 shipped in coop_stress only (the last pak wins); the two below are shadowed
    # round 2 (silpisads): the aimed per-shot cycle holds the aim pose (tiki alias names hold 47 chars: these are 42 / 46)
    (b"coopr_hi_standard_silenced_frontline_cycle",
     b"\tcoopr_hi_standard_silenced_frontline_cycle\t" + HOLD + b"\tcrossblend 0.08\t// HZM coop [silpisads] FL semi-auto: aimed shot holds, no rack",
     b"histandard_cycle_ads", ["zzzzzzzzzzzzz_coop_stress.pk3"]),
    (b"coopr_hi_standard_silenced_frontline_cycle_ads",
     b"\tcoopr_hi_standard_silenced_frontline_cycle_ads\t" + HOLD + b"\tcrossblend 0.08",
     b"coopr_hi_standard_silenced_frontline_cycle", ["zzzzzzzzzzzzz_coop_stress.pk3"]),
]
NEW_ROWS = [r[1] for r in ROWS]


def arg(n, d):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


BASE = arg("--base", r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod")
BAK = arg("--bak", BAK)   # round 2 applied with --bak H:/hzm_work/flsilpis/bak_r2 (bak = round 1's originals)


def first_tok(line):
    t = line.strip().split()
    return t[0] if t else None


def patch_text(b, pak):
    """insert every row of ROWS meant for this pak and missing from it, after its anchor -> (text, keys) or (None, [])"""
    nl = b"\r\n" if b"\r\n" in b else b"\n"
    lines = b.split(nl)
    done = []
    for key, row, anchor, paks in ROWS:
        if pak not in paks or any(first_tok(l) == key for l in lines):
            continue
        at = [i for i, l in enumerate(lines) if first_tok(l) == anchor]
        if not at:
            raise SystemExit("%s: no %s row in the pak copy" % (pak, anchor.decode()))
        lines.insert(at[0] + 1, row)
        done.append(key)
    return (nl.join(lines), done) if done else (None, [])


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
        orig = zin.read(hit[0])
        new, done = patch_text(orig, p)
        if new is None:
            print("%s: nothing to insert" % p)
            continue
        # insert-only: with the new rows taken out, the copy is the original byte-for-byte
        nl = b"\r\n" if b"\r\n" in orig else b"\n"
        assert nl.join(l for l in new.split(nl) if l not in NEW_ROWS) == nl.join(l for l in orig.split(nl) if l not in NEW_ROWS)
        with zipfile.ZipFile(staged, "w") as zout:
            for i in zin.infolist():
                data = new if i.filename == hit[0] else zin.read(i.filename)
                zi = zipfile.ZipInfo(i.filename, i.date_time)
                zi.compress_type, zi.external_attr = i.compress_type, i.external_attr
                zout.writestr(zi, data)
        chk = zipfile.ZipFile(staged)
        got = chk.read(hit[0])
        assert all(k in got for k in done) and chk.namelist() == names
        for n in names:
            if n != hit[0]:
                assert chk.read(n) == zin.read(n), n
        chk.close()
        zin.close()
        plan.append((live, staged))
        print("%s: inserted %s (staged %s)" % (p, ", ".join(k.decode() for k in done), staged))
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
