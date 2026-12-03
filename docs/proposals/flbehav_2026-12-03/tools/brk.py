import sys, collections
lv = sys.argv[1]
rows = [l.rstrip("\n").split("\t") for l in list(open("out/inv_%s.tsv" % lv))[1:]]
seen = {}
for r in rows:
    if r[2] != "D": continue
    ci = int(r[0])
    seen.setdefault(ci, []).append(r)
by = collections.Counter(); ex = collections.defaultdict(list)
for ci, rs in seen.items():
    acls = rs[0][7]; sites = " ".join(x[9] for x in rs)
    fams = sorted({s.split(":")[0] + ":" + s.split(":")[1] for s in sites.split() if s})
    k = (acls, ",".join(fams[:3]) if fams else "-nosite-")
    by[k] += 1; ex[k].append("%s/%s" % (rs[0][3], rs[0][4]))
for k, n in by.most_common():
    print(n, k, " ".join(ex[k][:8]))
