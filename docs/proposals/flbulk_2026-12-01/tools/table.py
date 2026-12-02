"""[flbulk 2026-12-01] the full table of every clip the exact audit counted unconverted (D) before this round, per level:
clip, anim id, emt class, the behaviour sites that play it, the family (class:root) that selects it, and what this round
did with it (WIRED: the family is ported and played / NOT DECODED: what is missing / OUT OF SCOPE: why).
usage: table.py -> out/clips_<level>.tsv + out/clips_summary.md"""
import collections, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flfsm

OUT = r"H:/hzm_work/flbulk/out"
fs = json.load(open(os.path.join(OUT, "fsm_ids.json")))
rep = {l.split("\t")[0]: l.rstrip("\n").split("\t") for l in list(open(os.path.join(OUT, "fsm_report.tsv")))[1:]}
wired_ids = collections.defaultdict(set)      # level -> ids played by a hooked, ported family
for k, f in fs.items():
    if f["ok"] and (f["cls"], f["root"]) in flfsm.HOOKED:
        for lv in f["levels"]:
            wired_ids[lv].update(f["ids"])
# hand-wired this round (not through fl_fsm.scr)
HAND = {14123: "balcony aim grid (AN25)", 14124: "balcony fire grid (AN25)", 14125: "balcony rebolt grid (AN25)",
        14103: "turn before a throw (AN7 a)", 14096: "turn before a throw (AN7 a)", 14098: "turn before a throw (AN7 a)"}

# every family of every soldier class (Roamer's roots from its state graph): id -> [(cls, root, ok, why)]
fam_of = {lv: collections.defaultdict(list) for lv in ("1_1", "1_3")}
for lv in ("1_1", "1_3"):
    for cls in flfsm.classes(lv):
        L = flfsm.listing(lv, cls)
        if L is None or 1 not in L.beh:
            continue
        roots = flfsm.own_roots(lv, cls)
        if cls == "SoldierA_Roamer":
            st = L.beh[1]["states"]
            # Roamer: every state that b0 requests (L09aa) or that nothing in b1 sets literally
            roots = sorted(s for s in st if s != 0)
        for r in roots:
            try:
                f = flfsm.family(lv, cls, r)
            except Exception as e:
                continue
            for i in f["ids"]:
                fam_of[lv][i].append((cls, r, f["ok"], "; ".join(f["why"])[:160]))

SCENE = {"InterrogationOfficer", "InterrogationVictim", "Jeep_Gunner", "Jeep_Driver", "Jeep_Passenger",
         "Soldier_SayGetOutOfTheOpen", "Soldier_SayIncoming", "Soldier_SayPlanesAbove", "Soldier_SayTheyreAfterTheTanks",
         "AlliedSoldier_DeadGuy"}


def why_out(lv, aid, acls, sites, fams):
    if aid == -1:
        return "OUT", "in no animation id: nothing can play it"
    if acls == 1010:
        return "NOT DECODED", "lip-sync stream (no skeleton, drives the head's mouth morph targets); what picks it (the speech line) is not decoded and the converted head has no morph channels"
    if acls == 1300:
        return "OUT", "first-person gun clip (draw / fire / reload per gun); the disc guns use MOHAA's view animations"
    if aid == 8300:
        return "NOT DECODED", "hit variant that ends in another pose with no after-effect: what the disc plays after it (b0's reaction to event 31) is not decoded"
    cl = {c for c, r, ok, w in fams} | {s.split(":")[0] for s in sites}
    if cl & SCENE and not cl - SCENE:
        return "OUT", "scene class played by the mission script (%s)" % ", ".join(sorted(cl & SCENE))
    if "SoldierA_MachineGunNest" in cl:
        return "NOT DECODED", "MG-nest crew machine: driven by the mounted gun's events 110 / 226 / 227 and watchers, not by clip ends"
    if "Talk_Generic" in cl:
        return "NOT DECODED", "Talk_Generic: the record's start state (b0 79 / 80) is not emitted and its b0 watcher (p2 0x49 then 83 / 84) picks 1010 / 1027"
    bad = [f for f in fams if not f[2]]
    if bad:
        c, r, ok, w = bad[0]
        return "NOT DECODED", "%s family %d: %s" % (c, r, w or "?")
    if fams:
        c, r, ok, w = fams[0]
        return "NOT WIRED", "%s family %d transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet" % (c, r)
    return "NOT DECODED", "no behaviour script plays it: native selection (not decoded)"


summ = {}
for lv in ("1_1", "1_3"):
    inv = [l.rstrip("\n").split("\t") for l in list(open(os.path.join(OUT, "inv_%s.tsv" % lv)))[1:]]
    rows = []
    cnt = collections.Counter()
    for r in inv:
        ci, b, conv, aid, var, nvar, w, acls, nf, sites = r[0], int(r[1]), r[2], int(r[3]), r[4], r[5], r[6], int(r[7]), r[8], r[9]
        if conv != "D":
            continue
        fams = fam_of[lv].get(aid, [])
        if aid in wired_ids[lv]:
            st, why = "WIRED", "family " + ", ".join(sorted({"%s:%d" % (c, rr) for c, rr, ok, ww in fams if (c, rr) in flfsm.HOOKED}))
        elif aid in HAND:
            st, why = "WIRED", HAND[aid]
        elif aid == 8300:
            st, why = "AE?", ""
        else:
            st, why = why_out(lv, aid, acls, sites.split(), fams)
        rows.append((ci, aid, var, acls, b, sites, ";".join(sorted({"%s:%d" % (c, rr) for c, rr, ok, ww in fams}))[:200], st, why))
    # 8300: after-effect variants are wired (fl_dth_ae), the rest not
    sys.path.insert(0, r"H:/hzm_work/wt_flbulk/docs/tools/frontline")
    import struct, flanim, flanimconv
    E = flanim.Emt(open(r"H:/hzm_work/frontline_study/u/%s/emt_%s.emt" % (lv, lv), "rb").read())
    aev = set()
    for ci, w, prm in E.anims[8300]["variants"]:
        if prm and struct.unpack_from("<9I", E.d, prm + 4)[6]:
            aev.add(ci)
    out = []
    for row in rows:
        row = list(row)
        if row[7] == "AE?":
            if int(row[0]) in aev:
                row[7], row[8] = "WIRED", "hit variant with an after-effect (AN26)"
            else:
                row[7], row[8] = why_out(lv, 8300, 1200, [], [])
        cnt[row[7]] += 1
        out.append(row)
    with open(os.path.join(OUT, "clips_%s.tsv" % lv), "w", newline="\n") as f:
        f.write("clip\taid\tvariant\temt_class\tbytes\tsites\tfamilies\tstatus\twhy\n")
        for row in out:
            f.write("\t".join(map(str, row)) + "\n")
    summ[lv] = (cnt, out)
    print(lv, dict(cnt))
md = ["# flbulk: every clip the exact audit counted unconverted before this round", ""]
for lv, (cnt, out) in summ.items():
    md.append("## %s: %d clips" % (lv, len(out)))
    md.append("")
    for k, v in cnt.most_common():
        md.append("- %s: %d" % (k, v))
    md.append("")
    reasons = collections.Counter((r[7], r[8]) for r in out if r[7] != "WIRED")
    md.append("| status | clips | reason |")
    md.append("|---|---:|---|")
    for (st, why), n in reasons.most_common():
        md.append("| %s | %d | %s |" % (st, n, why.replace("|", "/")))
    md.append("")
open(os.path.join(OUT, "clips_summary.md"), "w", newline="\n").write("\n".join(md) + "\n")
