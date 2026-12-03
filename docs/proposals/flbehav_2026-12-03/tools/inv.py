"""[flbulk 2026-12-01] inventory of every Frontline clip: anim id, variant, converted or not (exact audit units tsv),
and every behaviour-script site that plays the id (PLAYANIMATION class:behaviour:state, with its stack args).
usage: inv.py <level> <listing dir> [units tsv]  -> out/inv_<level>.tsv, out/sites_<level>.tsv"""
import sys, re, glob, os, collections, json
sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools\frontline")
import flanim

lv, ld = sys.argv[1], sys.argv[2]
units = sys.argv[3] if len(sys.argv) > 3 else r"H:/hzm_work/decodeaudit/exact/units_fl_%s.tsv" % lv
E = flanim.Emt(open(r"H:/hzm_work/frontline_study/u/%s/emt_%s.emt" % (lv, lv), "rb").read())
conv = {}
for l in open(units, encoding="utf-8"):
    f = l.rstrip("\n").split("\t")
    if len(f) > 9 and f[5] == "emt.clip":
        conv[int(f[6])] = (f[9], int(f[7]))
clip_of = {}
for aid, a in E.anims.items():
    for n, (ci, w, prm) in enumerate(a["variants"]):
        clip_of.setdefault(ci, []).append((aid, n, w, a["cls"]))

sites = collections.defaultdict(list)
parent = {}
for p in sorted(glob.glob(os.path.join(ld, "*.lst"))):
    cls = os.path.basename(p)[:-4]
    lines = open(p, encoding="latin-1").read().splitlines()
    m = re.match(r"; class (\S+)\s+parent (\S+(?: \S+)?)", lines[0])
    if m:
        parent[cls] = m.group(2)
    beh, cur, pend, args = None, None, None, []
    for ln in lines:
        m = re.match(r"; ==== behaviour (\d+)", ln)
        if m:
            beh = int(m.group(1)); continue
        m = re.match(r"L([0-9a-f]+):\s*; state (\d+) (entry|on event (\d+))", ln)
        if m:
            cur = (beh, int(m.group(2)), m.group(3)); continue
        m3 = re.search(r"\bPLAYANIMATION\(([^)]+)\)", ln)
        if m3 and "STATICOBJECT" not in ln and cur:
            pa = [x.strip() for x in m3.group(1).split(",")]
            if not pa[0].isdigit() and len(pa) > 3:
                pa = pa[1:]
            key = int(pa[0]) if pa[0].isdigit() else pa[0]
            sites[key].append((cls, cur[0], cur[1], cur[2], ",".join(pa))); continue
        if re.search(r"\bPLAYANIMATION\(\)", ln) and "STATICOBJECT" not in ln:
            pend = []; continue
        if pend is not None:
            m2 = re.match(r"\s+[0-9a-f]+\s+\(left on stack\) (.+)$", ln)
            if m2:
                pend.append(m2.group(1).strip())
                continue
            nums = [x for x in pend if x.isdigit()]
            if nums:
                key = int(nums[0])
                sites[key].append((cls, cur[0] if cur else -1, cur[1] if cur else -1, cur[2] if cur else "", ",".join(pend)))
            pend = None

out = open(r"H:/hzm_work/flbehav/out/inv_%s.tsv" % lv, "w", newline="\n")
out.write("clip\tbytes\tconv\taid\tvar\tnvar\tw\tacls\tframes\tsites\n")
for ci in range(len(E.clips)):
    c, b = conv.get(ci, ("?", 0))
    for aid, n, w, acls in clip_of.get(ci, [(-1, -1, 0, 0)]):
        try:
            nf = len(E.frames(ci))
        except Exception:
            nf = -1
        nv = len(E.anims[aid]["variants"]) if aid in E.anims else 0
        ss = sorted({"%s:b%d:s%d" % (s[0], s[1], s[2]) for s in sites.get(aid, [])})
        out.write("%d\t%d\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%s\n" % (ci, b, c, aid, n, nv, w, acls, nf, " ".join(ss)))
out.close()
so = open(r"H:/hzm_work/flbehav/out/sites_%s.tsv" % lv, "w", newline="\n")
for k in sorted(sites, key=str):
    for s in sites[k]:
        so.write("%s\t%s\tb%d\ts%d\t%s\t%s\n" % (k, s[0], s[1], s[2], s[3], s[4]))
so.close()
json.dump(parent, open(r"H:/hzm_work/flbehav/out/parents_%s.json" % lv, "w"), indent=1)
# summary
D = [ci for ci in range(len(E.clips)) if conv.get(ci, ("?",))[0] == "D"]
print(lv, "clips", len(E.clips), "D", len(D), "D bytes", sum(conv[ci][1] for ci in D))
nos = [ci for ci in D if not any(sites.get(a) for a, *_ in clip_of.get(ci, []))]
print(" D clips whose id has no PLAYANIMATION site:", len(nos), "bytes", sum(conv[ci][1] for ci in nos))
orphan = [ci for ci in D if ci not in clip_of]
print(" D clips in no anim id:", len(orphan))
