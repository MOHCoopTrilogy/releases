"""eafull r2 tail / r3: append entries to C:/mohaa-coop-dev/.wolf/buglog.json before the final ']' (mixed line endings: use the tail's)."""
import json
import re

P = r"C:\mohaa-coop-dev\.wolf\buglog.json"
raw = open(P, "rb").read()
s = raw.decode("utf-8")
ids = [int(x) for x in re.findall(r'"id":\s*"bug-(\d+)"', s)]
nxt = max(ids) + 1
nl = "\r\n" if "\r\n" in s[-400:] else "\n"
T = "2026-12-06T18:00:00Z"
E = [
    dict(error_message="EA 1_11: Panzer3 drove straight to its last objective point at wake, its later legs started from the wrong points; Protect_Tank / DestroyBridgeEncounter1 men stood at their spawns",
         file="docs/tools/ea/eavm.py + flconvert.py + maps/coop_ea_1_11.scr (eafull worktrees)",
         root_cause="the squad's first objective is the SquadDefinition's word 17 by the objective's own short name (word 43), not the lowest-numbered objective with no group; Panzer3's record _04 is its OBJ_1 and _01 its OBJ_4 (record suffixes are not the order); its _04 was dropped as not standable for a man",
         fix="converter: level.ea_sd_first, tank squads numbered / legged by own name and never dropped; map: ea_actor_goal / ea_tank_life take ea_sd_first, ea_tank_drive follows the objective's next (EA FIDELITY C324); chain test r5a 0 Script Errors",
         tags=["ea", "squad", "objective", "tank", "fidelity", "eafull", "decode"]),
    dict(error_message="EA 1_11: the objective leash (C317) capped how far a soldier chased, the disc's leash bounds only his cover choice",
         file="openmohaa-hzm code/fgame/actor.cpp + actor.h + navigate.cpp, maps/coop_ea_1_11.scr (eafull worktrees)",
         root_cause="MOHAA has one leash (m_fLeash round m_vHome) for path moves, turret run-home and cover / sniper node picks",
         fix="engine: Actor coverleash / coverhome (FindPotentialCover and the sniper-node search use them when set); ea_go_t sets coverhome = objective, coverleash = its leash, leash 8192 (coop_eaSoLeash 2 = r4 single leash)",
         tags=["ea", "leash", "engine", "fidelity", "eafull"]),
    dict(error_message="eafull harness route 4 (cellar scenes): the player fell out of the world (EAQPL z -6022) and the scenes never started",
         file="H:/hzm_work/eafull/tools/nat_eafull.py",
         root_cause="route 4's points (-3300 -330) are outside the cellar footprint: the ground trace from z -600 found nothing; and the opening chain starts at BR_BasicTrigger_05 (-3986 -156) which the route never entered",
         fix="route 4 starts in BR_BasicTrigger_05, then jumps (per-point trace height) to the cellar scene points; route 5 + QA_KEEPSQ / QA_FIRE for the chain test",
         tags=["harness", "ea", "test", "eafull"]),
]
out = []
for i, e in enumerate(E):
    d = {"id": "bug-%d" % (nxt + i), "timestamp": T}
    d.update(e)
    d.update({"related_bugs": [], "occurrences": 1, "last_seen": T})
    out.append(json.dumps(d, indent=2, ensure_ascii=False).replace("\n", nl))
ind = "  "
body = ("," + nl).join(nl.join(ind + l for l in o.split(nl)) for o in out)
k = s.rstrip().rfind("]")
head = s[:k].rstrip()
assert head.endswith("}")
s2 = head + "," + nl + body + nl + s[k:]
json.loads(s2)
open(P, "wb").write(s2.encode("utf-8"))
print("added", ["bug-%d" % (nxt + i) for i in range(len(E))])
