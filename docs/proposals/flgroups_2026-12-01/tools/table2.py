"""[flgroups 2026-12-01] the flbulk clip tables (every clip the exact audit counted unconverted before flbulk) with this
round's status: the MG-nest crew families (AN28), the balcony hit machine (AN29), the hit variants by pose state (AN30),
Talk_Generic's machines never reached on the disc (AN31), and SEEN = played in this round's logged runs (the server
logs' FLCREWSEEN / FLFSM / FLBALCHIT / FLDEATH lines).
usage: table2.py <ids.json from flfsm.py> <seen log> [<seen log> ...] -> out/clips_<level>.tsv + out/clips_summary.md"""
import collections
import json
import os
import re
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, r"H:\hzm_work\wt_flgroups\docs\tools\frontline")
import flfsm  # noqa: E402
import flanim  # noqa: E402
import flanimconv  # noqa: E402

SRC = r"H:/hzm_work/wt_flgroups/docs/proposals/flbulk_2026-12-01"
OUT = r"H:/hzm_work/flgroups/out"
fs = json.load(open(sys.argv[1]))
logs = sys.argv[2:]

wired = collections.defaultdict(set)
for k, f in fs.items():
    if f["ok"] and (f["cls"], f["root"]) in flfsm.HOOKED:
        for lv in f["levels"]:
            wired[lv].update(f["ids"])
NEW = {("SoldierA_MachineGunNest", r) for r in (999, 1102, 1196)} | {("SoldierA_Balcony", 906)}
newids = collections.defaultdict(set)
for k, f in fs.items():
    if f["ok"] and (f["cls"], f["root"]) in NEW:
        for lv in f["levels"]:
            newids[lv].update(i_ for i_ in f["ids"] if i_ not in (8300, 8301))

# seen: anim ids and hit / death aliases played in the logs, per level (the log's map name)
seen_id = collections.defaultdict(set)
seen_alias = collections.defaultdict(set)
for p in logs:
    lv = "1_1" if "_1_1" in p else "1_3"
    for ln in open(p, encoding="latin-1"):
        for m in re.finditer(r"FLCREWSEEN \d+ \S+ root \d+ clip (\d+)", ln):
            seen_id[lv].add(int(m.group(1)))
        for m in re.finditer(r"FLFSM \d+ \S+ state \d+ clip (\d+)", ln):
            seen_id[lv].add(int(m.group(1)))
        for m in re.finditer(r"FLBALCHIT \d+ state \d+ clip (fl_[a-z]+(\d+))", ln):
            seen_alias[lv].add(m.group(1))
            seen_id[lv].add(int(m.group(2)))
        for m in re.finditer(r"-> (fl_[hd](\d+))\s*$", ln):
            seen_alias[lv].add(m.group(1))
        for m in re.finditer(r"FLCREW(?:HIT|DEATH) \d+ (fl_[a-z]+(\d+))", ln):
            seen_id[lv].add(int(m.group(2)))

summ = {}
for lv in ("1_1", "1_3"):
    E = flanim.Emt(open(r"H:/hzm_work/frontline_study/u/%s/emt_%s.emt" % (lv, lv), "rb").read())
    hp = {}
    for ci, w, prm in E.anims[8300]["variants"]:
        W = struct.unpack_from("<9I", E.d, prm + 4)
        mask = W[2] | (W[3] << 32)
        hp[ci] = (flanimconv.hit_pose_ok(E, prm), [n for n in range(64) if mask >> n & 1])
    rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(SRC, "clips_%s.tsv" % lv))]
    head, rows = rows[0], rows[1:]
    cnt = collections.Counter()
    out = []
    for r in rows:
        ci, aid, st, why = int(r[0]), int(r[1]), r[7], r[8]
        if aid in newids[lv]:
            fam = "MG-nest crew (AN28)" if lv == "1_1" else "balcony hit machine (AN29)"
            st, why = "WIRED", fam
        elif aid == 8300 and st != "WIRED" and ci in hp:
            ok, states = hp[ci]
            if ok:
                st, why = ("NOT WIRED", "decoded (AN30): hit variant of pose state(s) %s, which the port draws in; "
                           "converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows "
                           "on a full run" % ",".join(map(str, states)))
            else:
                st, why = ("NOT DECODED", "hit variant drawn only in pose state(s) %s: no ported machine puts a man in "
                           "them (the knock-down chain 818-875 / 888-905 and the other unported families set them)"
                           % ",".join(map(str, states)))
        elif "Talk_Generic" in r[6] or "Talk_Generic" in why:
            st, why = ("NA", "never played on the disc: records 57 / 58 carry start state -1 (attr 7; their names "
                       "StartBeginA / B resolve to nothing), so b0 state 1 takes 3 (StartIdle) and the men idle as plain "
                       "Roamers; 1010 / 1027 also need message 73 from a cat-1 link, which no record of 1_3 sends")
        if st == "WIRED":
            if aid in seen_id[lv] or ("fl_h%d" % ci) in seen_alias[lv]:
                st = "SEEN"
        cnt[st] += 1
        out.append(r[:7] + [st, why])
    with open(os.path.join(OUT, "clips_%s.tsv" % lv), "w", newline="\n") as f:
        f.write("\t".join(head) + "\n")
        for row in out:
            f.write("\t".join(map(str, row)) + "\n")
    summ[lv] = (cnt, out)
    print(lv, dict(cnt))
md = ["# flgroups: the flbulk clip tables with this round's status", "",
      "SEEN = wired and played in this round's logged runs; WIRED = converted and hooked, not seen in a run.", ""]
for lv, (cnt, out) in summ.items():
    md.append("## %s: %d clips" % (lv, len(out)))
    md.append("")
    for k, v in cnt.most_common():
        md.append("- %s: %d" % (k, v))
    md.append("")
    reasons = collections.Counter((r[7], r[8]) for r in out if r[7] not in ("WIRED", "SEEN"))
    md.append("| status | clips | reason |")
    md.append("|---|---:|---|")
    for (st, why), n in reasons.most_common():
        md.append("| %s | %d | %s |" % (st, n, why.replace("|", "/")))
    md.append("")
open(os.path.join(OUT, "clips_summary.md"), "w", newline="\n").write("\n".join(md) + "\n")
