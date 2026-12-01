"""fs_install.py - move the living fire (PLAN.md 6b) from proto/ into the mod tree, the sign-off step fs_testpak.py names.

    python fs_install.py check     -> what would change (no writes)
    python fs_install.py apply     -> copies + hooks + cvar seeds (idempotent)

1. proto/coop_mod/{firespread,firespread_breaks,wind}.scr -> hzm-mohaa-coop-mod/coop_mod/ (LF, byte copy)
2. the two hook lines fs_testpak.py applies in memory, now for real, in the WORKING TREE main.scr / fxwreck.scr
3. the 6b cvar seeds into coop_defaults.cfg after the coop_burn block (true defaults: a menu / host change persists)
Run it only when no release build is packing the mod tree (a half-moved feature must never reach a release pak).
Content the scripts draw (coop_fs_* tiks, char decals) already ships in zzzzzzzzzzzzz_coop_fx.pk3 since v1.10.93.
"""
import os, sys

MOD = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
PROTO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "proto", "coop_mod")
FILES = ("firespread.scr", "firespread_breaks.scr", "wind.scr")
HOOKS = {
    "coop_mod/main.scr": ("\tthread coop_mod/holdout.scr::holdout_init",
                          "\tthread coop_mod/wind.scr::init\t//[smokefire 6b] the map wind (coop_wind), every map\n"
                          "\tthread coop_mod/firespread.scr::init\t//[smokefire 6b] living fire (coop_fireSpread)"),
    "coop_mod/fxwreck.scr": ("\tlevel.coop_wreckState[local.i] = 0",
                             "\tthread coop_mod/firespread.scr::source local.org 2\t//[smokefire 6b] a wreck may spread fire"),
}
MODE = os.environ.get("FS_DEFAULT_MODE", "1")
SEEDS = """
// [smokefire 6b] LIVING FIRE (coop_mod/firespread.scr): fires grow, spread to grass / wood / hay nearby and burn out,
// leaving burnt ground. Host rule. 0 off / 1 visual (fire spreads; burning.scr still lights Germans standing in it) /
// 2 visual + fire damage (AI avoidance only with coop_fireSpreadAvoid 1). Never on Omaha, the MP / Push arenas, lobby / training, or the own-disc
// missions (coop_fireSpreadDisc 1 to allow there). Route check 2026-11-30: PLAN.md 6b.
seta coop_fireSpread %s
set coop_fireSpreadMax 10       // live spreading fires per map
set coop_fireSpreadTotal 120    // fires ever started per map
set coop_fireSpreadDisc 0       // 1 = also on the own-disc missions (they keep the original's events by default)
set coop_fireSpreadMapFires 1   // map-placed fires are spread sources
set coop_fireSpreadAvoid 0      // 1 = mode 2 also adds AI badplaces (crashed game.dll in the 2026-12-01 route check)
set coop_fireChar 1             // burnt ground / char where a fire burned
set coop_fireCharMax 6          // char lights alive at once
""" % MODE
ANCHOR = "set coop_burnRollSave"


def plan():
    ch = []
    for fn in FILES:
        src = open(os.path.join(PROTO, fn), "rb").read()
        dst = os.path.join(MOD, "coop_mod", fn)
        if not os.path.exists(dst) or open(dst, "rb").read() != src:
            ch.append(("copy", dst, src))
    for rel, (anchor, line) in HOOKS.items():
        p = os.path.join(MOD, rel)
        b = open(p, "rb").read().decode("latin-1")
        nl = "\r\n" if "\r\n" in b else "\n"
        if line.split("\n")[0].replace("\n", nl) in b:
            continue
        assert b.count(anchor + nl) == 1, (rel, "hook anchor not unique / missing")
        ch.append(("hook", p, b.replace(anchor + nl, anchor + nl + line.replace("\n", nl) + nl).encode("latin-1")))
    p = os.path.join(MOD, "coop_defaults.cfg")
    b = open(p, "rb").read().decode("latin-1")
    if "seta coop_fireSpread " not in b:
        nl = "\r\n" if "\r\n" in b else "\n"
        i = b.index(ANCHOR)
        j = b.index(nl, i) + len(nl)
        ch.append(("seed", p, (b[:j] + SEEDS.replace("\n", nl) + b[j:]).encode("latin-1")))
    return ch


if __name__ == "__main__":
    ch = plan()
    for kind, path, _ in ch:
        print(kind, path)
    if not ch:
        print("nothing to do")
    if sys.argv[1:] == ["apply"]:
        for _, path, data in ch:
            open(path, "wb").write(data)
        print("applied", len(ch))
