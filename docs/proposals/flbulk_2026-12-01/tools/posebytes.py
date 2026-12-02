"""[flbulk] per unconverted anim id: its clips' bytes + the bytes of the poses only unconverted clips play (what
converting the id would move from D to C in the exact audit). usage: posebytes.py <level> -> out/gain_<level>.tsv"""
import sys, collections
sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools\frontline")
import flanim

lv = sys.argv[1]
E = flanim.Emt(open(r"H:/hzm_work/frontline_study/u/%s/emt_%s.emt" % (lv, lv), "rb").read())
inv = [l.rstrip("\n").split("\t") for l in open(r"H:/hzm_work/flbulk/out/inv_%s.tsv" % lv)][1:]
conv = {int(r[0]): r[2] for r in inv}
cbytes = {int(r[0]): int(r[1]) for r in inv}
sites = {int(r[0]): r[9] for r in inv}
pofs = sorted(set(E.poses))
size = {}
for pi, o in enumerate(E.poses):
    k = pofs.index(o)
    nxt = pofs[k + 1] if k + 1 < len(pofs) else min([x for x in E.clips if x > o] + [len(E.d)])
    size[pi] = nxt - o
pose_by = collections.defaultdict(set)
for ci in range(len(E.clips)):
    try:
        for kk, v, _t in E.events(ci):
            if kk == "pose":
                pose_by[v].add(ci)
    except Exception:
        pass
usedC = {ci for ci, c in conv.items() if c == "C"}
aid_of = collections.defaultdict(list)
for aid, a in E.anims.items():
    for ci, w, prm in a["variants"]:
        aid_of[ci].append(aid)
# exclusive pose bytes: poses no C clip plays, split evenly over the D clips that play them
share = collections.defaultdict(float)
for pi, cs in pose_by.items():
    if cs & usedC:
        continue
    for ci in cs:
        share[ci] += size[pi] / len(cs)
rows = collections.defaultdict(lambda: [0, 0, 0.0, 0, ""])
for ci, c in conv.items():
    if c != "D":
        continue
    for aid in aid_of.get(ci, [-1])[:1]:
        r = rows[aid]
        r[0] += 1; r[1] += cbytes[ci]; r[2] += share[ci]
        r[3] = E.anims[aid]["cls"] if aid in E.anims else 0
        r[4] = sites.get(ci, "")
out = open(r"H:/hzm_work/flbulk/out/gain_%s.tsv" % lv, "w", newline="\n")
out.write("aid\tacls\tnclips\tclipbytes\tposebytes\ttotal\tsites\n")
tot = collections.Counter()
for aid, r in sorted(rows.items(), key=lambda kv: -(kv[1][1] + kv[1][2])):
    out.write("%d\t%d\t%d\t%d\t%d\t%d\t%s\n" % (aid, r[3], r[0], r[1], r[2], r[1] + r[2], r[4]))
    tot[(r[3], bool(r[4]))] += r[1] + r[2]
print(lv, "gain by (anim class, has site):")
for k, v in sorted(tot.items(), key=lambda kv: -kv[1]):
    print("  ", k, int(v))
print("  total", int(sum(tot.values())))
