"""eafull r8: append entries to C:/mohaa-coop-dev/.wolf/buglog.json before the final ']' (mixed line endings: use the
tail's). STAGED, NOT RUN (main checkout off limits to this worktree session). Run AFTER buglog_add7.py:
    python H:/hzm_work/eafull/tools/buglog_add8.py"""
import json
import re

P = r"C:\mohaa-coop-dev\.wolf\buglog.json"
raw = open(P, "rb").read()
s = raw.decode("utf-8")
ids = [int(x) for x in re.findall(r'"id":\s*"bug-(\d+)"', s)]
nxt = max(ids) + 1
nl = "\r\n" if "\r\n" in s[-400:] else "\n"
T = "2026-12-07T01:00:00Z"
E = [
    dict(error_message="EA 1_11: cover stand exit built nothing - the converter asked for core pose 'cover_stand_exit_stand'",
         file="docs/tools/ea/eaanimconv.py _cvd_want (eafull root worktree)",
         root_cause="the cover graph's core pose 811 is named off its transition table by the FIRST transition seen "
                    "(cover_stand_enter_stand_TO_stand_exit_stand), so it is 'stand_exit_stand' although every other move "
                    "into it is <pose>_TO_cover_stand_exit_stand; the filter matched nothing (0 cvd lines)",
         fix="match b == 'stand_exit_stand' (eagraph core_poses naming); 11 moves written; anim/ea_cover.scr::exitstand asks "
             "for the same key (EA FIDELITY C335)",
         tags=["ea", "animation", "cover", "converter", "naming", "eafull"]),
    dict(error_message="EA 1_11 test r7c: 18 Script Errors (coop_ea_1_11_seat.scr / _head.scr / coop_mod/sqeng.scr not loaded)",
         file="H:/hzm_work/eafull/tools/nat7.py (harness invocation)",
         root_cause="run without CAST_FOLDER: the harness fell back to binaries / paks that lack the eafull mod scripts; "
                    "not a script fault (r7d with CAST_FOLDER=H:/hzm_work/eafull/run: 0 errors)",
         fix="always pass CAST_FOLDER for eafull nat runs; nat7.py also takes QA_EXTRA (mod files overlaid beside the map script)",
         tags=["test-harness", "ea", "false-alarm", "eafull"]),
    dict(error_message="EA 1_11: disc MG crew sat on the gun at once (no mount / dismount clip)",
         file="maps/coop_ea_1_11.scr ea_mmg_io / ea_mmg_off (eafull mod worktree)",
         root_cause="the MMG rig's ENTER / EXIT (647c2159 / 58f52873) were never played: the nest code handed the gun over in "
                    "the same frame it seated him",
         fix="ea_mmg_io plays the crew's enter clip on the seat with his AI held (disable_ai) before mg42_active, and the exit "
             "when his gun is vanished (then plain combat); coop_eaMmgMount 0 = the instant seat (EA FIDELITY C331)",
         tags=["ea", "animation", "mg42", "fidelity", "eafull"]),
]
out = []
for i, e in enumerate(E):
    d = {"id": "bug-%d" % (nxt + i), "timestamp": T}
    d.update(e)
    d.update({"related_bugs": [], "occurrences": 1, "last_seen": T})
    out.append(json.dumps(d, indent=2, ensure_ascii=False).replace("\n", nl))
k = s.rstrip().rfind("]")
head = s[:k].rstrip()
s2 = head + "," + nl + ("," + nl).join(out) + nl + "]" + nl
open(P, "wb").write(s2.encode("utf-8"))
print("added", ["bug-%d" % (nxt + i) for i in range(len(E))])
