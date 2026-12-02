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
    {"error_message": "flgroups run b1 (1_3, every start trigger crossed): 2232 'Script Error : unknown animation fl_c14000 / "
                      "fl_w14127 ...' on late-spawned disc men; 'Skeletor CacheData, Cache full, can't load ...skc' x616",
     "file": "docs/tools/frontline/flanimconv.py",
     "root_cause": "the session-wide skeletor cache holds MAX_TIKI_ALIASES = 8192 distinct .skc (tiki_files.cpp "
                   "SkeletorCacheLoadData); disc clips are retargeted per body (1_3: 11 bodies, ~620 clips each, 6863 "
                   ".skc) on top of the stock human set. The hit-pose variants (+62 per body) pushed it over once the "
                   "trigger-crossing run had spawned every body, and the men loaded after that lost ALL their disc clips. "
                   "The flbulk count (6139) was already near the cap: earlier tours never spawned every body",
     "fix": "FL_HITPOSE defaults to 0 (the 67 pose-state hit variants stay unconverted); any further per-body clip "
            "growth on 1_3 needs the cache raised (exe) or clips shared across bodies",
     "tags": ["frontline", "fl_1_3", "skeletor", "cache", "tiki", "engine-limit", "flgroups"]},
    {"error_message": "flgroups: a game.dll build script and the running game test both used heavy.py agent name "
                      "'flgroups': acquire printed 'already held' and the build ran during the test; its release freed "
                      "the lock the test still needed (another agent then took it)",
     "file": "H:/hzm_work/flgroups/tools/buildeng.sh",
     "root_cause": "heavy.py treats a second acquire by the same agent name as already held, and release by name drops "
                   "the hold regardless of which script took it",
     "fix": "each concurrent script of one round takes the lock under its own agent name (flgroupseng for the build)",
     "tags": ["test-harness", "heavy-lock", "flgroups"]},
    {"error_message": "flgroups run a1 (1_1): the nest gunner never played his family's clips on the turret (no FLCREWSEEN "
                      "for him until his death)",
     "file": "hzm-mohaa-coop-mod/anim/mg42_idle.scr",
     "root_cause": "the first crewgun call ran family 1102's entry, which plays no clip, so it returned NIL and the script "
                   "jumped to the stock idle loop for good",
     "fix": "a NIL from crewgun plays one stock idle cycle and asks the family again",
     "tags": ["frontline", "fl_1_1", "mg-nest", "anim-script", "flgroups"]},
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
