"""fs_testpak.py - the living-fire prototype test pak (PLAN.md 6b) for sf_run.py, built from the mod tree WITHOUT
touching it: proto/coop_mod/firespread.scr + wind.scr (staged here, NOT in the mod tree) + the mod's main.scr / fxwreck.scr with
the two hook lines applied in memory. Nothing enters the mod tree until the prototype is signed off, so no other
session's build.ps1 can pack a half-tested feature into the user's install. Sign-off = move the file into coop_mod/
and add the two HOOKS lines for real.

    python fs_testpak.py            -> H:/hzm_work/smokefire/paks/fs/zzzzzzzzzzzzzz_fs_test.pk3
"""
import os, subprocess, zipfile

MOD = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
OUT = r"H:\hzm_work\smokefire\paks\fs\zzzzzzzzzzzzzz_fs_test.pk3"
HOOKS = {
    "coop_mod/main.scr": ("\tthread coop_mod/holdout.scr::holdout_init",
                          "\tthread coop_mod/wind.scr::init\t//[smokefire 6b] the map wind (coop_wind), every map\n"
                          "\tthread coop_mod/firespread.scr::init\t//[smokefire 6b] living fire (coop_fireSpread)"),
    "coop_mod/fxwreck.scr": ("\tlevel.coop_wreckState[local.i] = 0",
                             "\tthread coop_mod/firespread.scr::source local.org 2\t//[smokefire 6b] a wreck may spread fire"),
}


def hooked(rel):
    # the COMMITTED file: the working tree carries other sessions' in-flight hooks (fs5: an uncommitted
    # burning.scr hook in main.scr -> "Can't find coop_mod/burning.scr" in the test client)
    b = subprocess.run(["git", "-C", MOD, "show", "HEAD:" + rel], capture_output=True, check=True).stdout.decode("latin-1")
    nl = "\r\n" if "\r\n" in b else "\n"
    anchor, line = HOOKS[rel]
    assert b.count(anchor + nl) == 1, (rel, "hook anchor not unique / missing")
    return b.replace(anchor + nl, anchor + nl + line.replace("\n", nl) + nl).encode("latin-1")


os.makedirs(os.path.dirname(OUT), exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for fn in ("firespread.scr", "firespread_breaks.scr", "wind.scr"):
        z.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "proto", "coop_mod", fn), "coop_mod/" + fn)
    for rel in HOOKS:
        z.writestr(rel, hooked(rel))
    # committed mod scripts the committed main.scr already threads but the GOG basepath pak may not carry yet
    for rel in ("coop_mod/burning.scr",):
        z.writestr(rel, subprocess.run(["git", "-C", MOD, "show", "HEAD:" + rel], capture_output=True, check=True).stdout)
print("fs_testpak: wrote", OUT)
