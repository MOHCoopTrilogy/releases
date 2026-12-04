"""[flmg99 2026-12-04] buglog entries for the MG-crew round, staged here because .wolf/buglog.json is base-checkout only.
Run from the main checkout AFTER the flmg99 merge:  python docs/proposals/flmg99_2026-12-03/apply_buglog.py
Inserts before the final ']' (the file has mixed line endings: never rewritten), ids = next free bug-N."""
import json, re, sys

FN = r"C:/mohaa-coop-dev/.wolf/buglog.json"
TS = "2026-12-04T10:00:00Z"
ENTRIES = [
    dict(error_message="Anchor & Anvil: when an MG gunner died nobody took the gun over (claim rule logged "
                       "'runner axis N did not reach it' x5 from 184u, the runner never moved)",
         file="hzm-mohaa-coop-mod/maps/coop_fl_1_3.scr",
         root_cause="fl_mgrun13 sent the chosen runner with runto while he still had an enemy; MOHAA ignores runto while "
                    "an actor is attacking (the alarm runner's known trap), so only a man already within 56u of the "
                    "MMGPoint could ever man a gun",
         fix="enableEnemy 0 before the runto, back to 1 once he arrives / times out (flmg99-mod 61cd6d538); in-game t9: "
             "gunner killed, the next man runs 80u and mans the gun",
         tags=["frontline", "fl_1_3", "mg", "runto", "enableEnemy", "flmg99"]),
    dict(error_message="flmg99 in-game harness: testthread args arrived NIL ('Bad hash code value: NIL'), and the "
                       "harness regex matched the echoed source line of the println",
         file="docs/proposals/flmg99_2026-12-03/tools/flmg_test.py",
         root_cause="testthread passes no arguments to the thread; the console echoes the script source on a compile "
                    "error, so an unanchored regex on the message text matches the source",
         fix="parameters through rcon cvars (coop_mtK / coop_mtDeg / coop_mtDist), regexes anchored on '\\^~\\^~\\^ FLMT', "
             "srv.wait given a start offset so a later wait cannot match an earlier line",
         tags=["test-harness", "testthread", "flmg99"]),
    dict(error_message="Frontline disc MG gunner (Anchor & Anvil gun 3) stood ~55u behind the gun holding his own rifle, "
                       "no gun clips (no FLMGSEEN), never seated",
         file="hzm-mohaa-coop-mod/anim/fl_mg.scr",
         root_cause="the mount clip is played with `anim`; that think ends a frame after the clip and resets type_idle to "
                    "idle, so the machinegunner think (mg42_idle / mg42_shoot, the engine seat, Holster) never ran (t18: ti idle "
                    "/ ta machinegunner). Separately the engine's seat trace never lands on the 1_3 deck and the stock 62.4u seat "
                    "does not fit the disc clips' hands",
         fix="type_idle machinegunner re-asserted 0.2 s after the mount and every gun cycle; turretseat fitted per gunner from "
             "both hands in his clip (anim/fl_mgseat.scr, own file), held on it by script, weaponless on the gun (flmg99-mod "
             "4c4d7eee2); t20: crouched with the hands on the firing gun; n2: Sealed Orders nest seated and firing on the marks",
         tags=["frontline", "fl_1_3", "fl_1_1", "mg", "turretseat", "type_idle", "anim-think", "flmg99"]),
]

raw = open(FN, "rb").read()
ids = [int(m) for m in re.findall(rb'"id"\s*:\s*"bug-(\d+)"', raw)]
n = max(ids) + 1
end = raw.rstrip()
assert end.endswith(b"]"), "buglog does not end with ]"
cut = len(end) - 1
body = raw[:cut].rstrip()
nl = b"\r\n" if raw[cut - 2:cut] == b"\r\n" or b"\r\n" in raw[-400:] else b"\n"
add = b""
for i, e in enumerate(ENTRIES):
    e = dict(id="bug-%d" % (n + i), timestamp=TS, **e, related_bugs=[], occurrences=1, last_seen=TS)
    add += b"," + nl + json.dumps(e, indent=2).replace("\n", nl.decode()).encode()
open(FN, "wb").write(body + add + nl + raw[cut:])
json.loads(open(FN, encoding="utf-8").read())
print("added bug-%d .. bug-%d" % (n, n + len(ENTRIES) - 1))
