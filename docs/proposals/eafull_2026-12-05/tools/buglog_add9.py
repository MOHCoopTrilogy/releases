"""eafull r9: append entries to C:/mohaa-coop-dev/.wolf/buglog.json before the final ']' (mixed line endings: use the
tail's). STAGED, NOT RUN (main checkout off limits to this worktree session). Run AFTER buglog_add8.py:
    python H:/hzm_work/eafull/tools/buglog_add9.py"""
import json
import re

P = r"C:\mohaa-coop-dev\.wolf\buglog.json"
raw = open(P, "rb").read()
s = raw.decode("utf-8")
ids = [int(x) for x in re.findall(r'"id":\s*"bug-(\d+)"', s)]
nxt = max(ids) + 1
nl = "\r\n" if "\r\n" in s[-400:] else "\n"
T = "2026-12-07T03:00:00Z"
E = [
    dict(error_message="EA 1_11: cover stand exit (C335) never played - no EACVXS in 150 s (r8a) nor with the enemy dropped (r9c / r9e)",
         file="anim/idle.scr + anim/ea_cover.scr exitstand (eafull mod worktree)",
         root_cause="two gaps: (1) idle.scr called exitstand only in its stand / walk / run branch, but a man who loses his "
                    "enemy while holding a CROUCH cover pose enters idle crouched and loops anim/crouch.scr; (2) a man caught in "
                    "a side aim / peek stands where that pose stepped him (25-51u along the cover), beyond exitstand's 24u spot test",
         fix="idle.scr's crouch branch asks exitstand first (goto IdleMain when it played); exitstand allows 72u when the held "
             "pose is an aim / peek, sets position stand after the move, logs EACVXSNO with the reason under coop_eaTacLogOn",
         tags=["ea", "animation", "cover", "idle", "fidelity", "eafull"]),
    dict(error_message="cgame build: cg_modelanim.c(3562) error C2001 newline in string literal",
         file="openmohaa cgame cg_modelanim.c (eafull engine worktree), patch written from a bash heredoc",
         root_cause="repeat of the heredoc escape gotcha: a python heredoc in Git-Bash turned the C string's \n into a real "
                    "newline (a sed fix failed the same way)",
         fix="the one-line fix written with the Write tool as a .py file (tools/fix_r9_printf.py); write C patches to files, "
             "never through heredocs",
         tags=["build", "heredoc", "escape", "cgame", "repeat", "eafull"]),
    dict(error_message="EA 1_11: the converted Panzer's wheels / treads never moved (C334)",
         file="docs/tools/ea/eaprops.py _build_panzer + cgame cg_modelanim.c CG_EaTankTreads",
         root_cause="the hull was retargeted onto the stock PanzerIV skeleton with every hull vertex on 'tank': no wheel joint, "
                    "and the tread surface shared the static texture shader",
         fix="converter: 20 JT_ROTATION wheel bones (disc wheel / sprocket joints, centre offsets), one-turn clips per radius "
             "(ea_wheels_<n>, length = circumference / 100), tread shader <pre>_tread with tcMod scroll 0 (1.35/m); cgame: "
             "distance along the hull's forward axis drives the clips' slot times and the entity shaderTime; coop_ea_ maps, "
             "coop_eaTreads 0 = off (EA FIDELITY C334)",
         tags=["ea", "vehicle", "panzer", "converter", "cgame", "fidelity", "eafull"]),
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
