#!/usr/bin/env python3
"""[flgroups 2026-12-01] STAGED buglog entries (the release freeze keeps C:\\mohaa-coop-dev\\.wolf\\buglog.json - a
base-checkout-only file - untouched until 'published'). Run once after the freeze ends, from the base checkout:
    python -I docs/proposals/flgroups_2026-12-01/buglog_append.py .wolf/buglog.json
Append only: takes the next free bug ids at apply time; the existing bytes are not rewritten."""
import json
import sys

P = sys.argv[1]
ENTRIES = [
    {"error_message": "round 13 / flbulk t3: the 1_3 tower balcony man (rec 4) replayed the same 39.8 deg turn clip "
                      "fl_m14095_2 every 0.475 s, as if he never turned (151 FLTURN lines in one run)",
     "file": "hzm-mohaa-coop-mod/anim/fl_walk.scr",
     "root_cause": "mvturn turns a man by setting turnspeed = angle / clip time and relying on the think's facing; "
                   "MOHAA's balcony attack think (Actor::State_Balcony_FindEnemy / _Target) never sets a desired yaw "
                   "(AimAtTargetPos aims the torso only), so his body stayed put and the restarted aim script turned him "
                   "again. He also played the magazine turn 14095: the disc's balcony class always plays 14102",
     "fix": "mvturn steps the yaw by script over the clip (mvturnyaw) for a man in the balcony think / of class "
            "SoldierA_Balcony; aimturn and attackmove play 14102 for the balcony class and attackmove does only the "
            "aim turn for him (b1 227 / 1085-1093 has no turn-fire, dodge or step)",
     "tags": ["frontline", "fl_1_3", "balcony", "turn", "anim-script", "flgroups"]},
    {"error_message": "MG-nest crew roles swapped in the first flgroups draft: record 34 (FeederInitAlert) was given "
                      "family 999 and record 35 (LeadInitAlert) 1196",
     "file": "hzm-mohaa-coop-mod/maps/coop_fl_1_1.scr",
     "root_cause": "assumed the start-state name order (Feeder / Gunner / Lead) matched b0 states 79-84 in order; the "
                   "record's attr 7 holds the real state: Lead 82 (b0 85, b1 999), Gunner 83, Feeder 84 (b0 106, b1 1196) "
                   "- TRACE_mg_ambush_end agrees (feeder 770 / 771 / 778 / 779, lead 764-767 / 773-775)",
     "fix": "fl_mg_man starts rec 35 as role A (b0 85 rules, family 999) and rec 34 as role C (b0 106, family 1196); "
            "read start states from codedecode fl_actor_attrs (attr 7), never from the names",
     "tags": ["frontline", "fl_1_1", "mg-nest", "start-state", "attr7", "flgroups"]},
]

raw = open(P, "rb").read()
crlf = b"\r\n" in raw
d = json.loads(raw.decode("utf-8"))
import re
nums = [int(m.group(1)) for b in d for m in [re.match(r"bug-([0-9]+)$", str(b.get("id", "")))] if m]
n = max(nums) + 1
ts = "2026-12-01T22:00:00"
for e in ENTRIES:
    d.append(dict(id="bug-%d" % n, timestamp=ts, error_message=e["error_message"], file=e["file"],
                  root_cause=e["root_cause"], fix=e["fix"], tags=e["tags"], related_bugs=[], occurrences=1,
                  last_seen=ts))
    print("bug-%d" % n)
    n += 1
# append textually after the last entry: the file's existing bytes (mixed LF / CRLF) stay as they are
NL = "\n"
nl = (chr(13) + NL).encode() if crlf else NL.encode()
parts = [json.dumps(e, indent=2, ensure_ascii=False).encode("utf-8").replace(NL.encode(), nl)
         for e in d[len(d) - len(ENTRIES):]]
body = b"," + nl + (b"," + nl).join(parts)
k = raw.rstrip().rfind(b"}")
open(P, "wb").write(raw[:k + 1] + body + raw[k + 1:])
