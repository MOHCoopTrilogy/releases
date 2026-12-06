"""eafull r9 (C334): the disc Panzer's sub-meshes - shape, vertex count, the bones its vertices are skinned to, uv ranges"""
import sys, collections
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eaprops
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
m = eaprops.read(d, eaprops.PANZER["model"], eaprops.PANZER["chunk"])
db = eaprops.dominant_bones(m)
print("bones?", [k for k in m.keys()])
for k, (pos, uv, tris, shape) in enumerate(m["meshes"]):
    c = collections.Counter(db[k]) if db[k] else None
    print(k, shape, len(pos), len(tris), dict(sorted(c.items())) if c else None)
    if shape and "TREAD" in shape.upper():
        us = [u for u, v in uv]; vs = [v for u, v in uv]
        print("   uv", min(us), max(us), min(vs), max(vs))
s3 = m["skin"][3]
print({k: (type(v).__name__, (len(v) if hasattr(v, '__len__') else v)) for k, v in s3.items()})
for k in (0, 2, 3):
    pos, uv, tris, shape = m["meshes"][k]
    g = collections.defaultdict(list)
    for j, p in enumerate(pos):
        g[db[k][j]].append(p)
    for b, ps in sorted(g.items()):
        lo = [min(p[i] for p in ps) for i in range(3)]; hi = [max(p[i] for p in ps) for i in range(3)]
        print(k, b, "centre %.3f %.3f %.3f" % tuple((lo[i] + hi[i]) / 2 for i in range(3)), "size %.3f %.3f %.3f" % tuple(hi[i] - lo[i] for i in range(3)))
pos, uv, tris, shape = m["meshes"][0]
for j in range(0, 168, 12):
    print("v", ["%.2f" % x for x in pos[j]], "uv %.3f %.3f" % uv[j], db[0][j])
import math
for k in (0, 1):
    pos, uv, tris, shape = m["meshes"][k]
    rs = []
    for t in tris:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            dl = math.dist(pos[a], pos[b]); du = abs(uv[a][0] - uv[b][0]); dv = uv[a][1] - uv[b][1]
            if dl > 0.05 and du < 0.05:
                # signed: along the bottom run (z < 0.05) dv per +y
                if pos[a][2] < 0.05 and pos[b][2] < 0.05 and abs(pos[a][1] - pos[b][1]) > 0.05:
                    rs.append(dv / (pos[a][1] - pos[b][1]))
    rs.sort()
    print("mesh", k, "bottom dv/dy n", len(rs), "median %.3f" % rs[len(rs) // 2] if rs else "-", ["%.2f" % x for x in rs[::max(1, len(rs) // 12)]])
