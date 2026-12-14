"""eafull r7: append entries to C:/mohaa-coop-dev/.wolf/buglog.json before the final ']' (mixed line endings: use the
tail's). STAGED, NOT RUN (main checkout off limits to this worktree session). Run AFTER buglog_add6.py:
    python H:/hzm_work/eafull/tools/buglog_add7.py"""
import json
import re

P = r"C:\mohaa-coop-dev\.wolf\buglog.json"
raw = open(P, "rb").read()
s = raw.decode("utf-8")
ids = [int(x) for x in re.findall(r'"id":\s*"bug-(\d+)"', s)]
nxt = max(ids) + 1
nl = "\r\n" if "\r\n" in s[-400:] else "\n"
T = "2026-12-06T23:00:00Z"
E = [
    dict(error_message="EA 1_11: converter labelled the mounted-gunner ENTER / EXIT clips the wrong way round",
         file="docs/tools/ea/eaanimconv.py MMG_ONE (eafull root worktree)",
         root_cause="MMG_ONE named 58f52873 'enter' and 647c2159 'exit'; MMG.aso (02bea96a) and MMGTower.aso (ae13bfa3) name "
                    "647c2159 ENTER (0.58 m in onto the grip) and 58f52873 EXIT; latent because no script played them",
         fix="labels swapped to the graph's own state names (EA FIDELITY C331); the rig entry / exit table now carries them",
         tags=["ea", "animation", "mg42", "converter", "labels", "eafull"]),
    dict(error_message="EA 1_11: ICS scene actors popped straight into / out of their scene clips (no rig entry / exit)",
         file="maps/coop_ea_1_11.scr ea_rig_play / ea_rig_in / ea_rig_out + docs/tools/ea/eaanimconv.py rig_io (eafull)",
         root_cause="RuntimeRigEntryDefinitionType / RuntimeRigExitDefinitionType were never decoded: each names the state "
                    "of its rig's graph a character enters / leaves the rig through",
         fix="decoded (state crc + rig ref); converter emits level.ea_rigIo per ICS rig (ENTER / OW_ENTER / EXIT clips, "
             "length, travel, end offset); scenes play the entry first and the exit on release (EA FIDELITY C330; "
             "coop_eaRigIo 0 = off). First cut moved the origin by each entry clip's travel - wrong, the clips stand in "
             "the rig's frame (r7a callsplayer 100u displaced); fixed to no move on entry, end-offset move on exit",
         tags=["ea", "animation", "ics", "scene", "fidelity", "eafull"]),
    dict(error_message="EA audit: muzzleNPC counted as a smart-object mesh no record places",
         file="H:/hzm_work/eafull/audit/ea_audit.py",
         fix="NEVER_SOB: disc-wide scan (27 LEVEL_A.STR + 2179 other files incl. VIV / REZ members + DEFAULT.XBE) finds its "
             "name / id / crc only in its own definition, mesh and relocation table -> NA with proof (EA FIDELITY C333)",
         tags=["audit", "ea", "never-shown", "eafull"]),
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
