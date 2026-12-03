"""per set node of each module: how pitch (port 0) and volume (port 2) are fed (chain to depth 3)"""
import sys
sys.path.insert(0, r"H:\hzm_work\wt_flanvil\docs\tools\frontline")
import flcore, flaudio
disc = flcore.Disc(r"H:\hzm_work\frontline_study\Medal of Honor - Frontline (USA).iso")
lvl = sys.argv[1]
for b in sys.argv[2:]:
    abk = disc.read("DATA/1/%s/%s%s.ABK" % (lvl, lvl.replace("_", ""), b))
    for m in flaudio.aems_modules(abk):
        g = flaudio.aems_graph(abk, m["module"])
        feeds = {}
        for k, nd in g.items():
            for outs in nd["out"]:
                for port, dst in outs:
                    feeds.setdefault((dst, port), []).append(k)
        def desc(k, d=0):
            nd = g[k]
            t = "%02x.%02x" % nd["type"]
            s = "%s#%x%s" % (t, nd["id"], list(nd["inl"][:4]) if nd["type"][0] in (8, 0x14, 0x0d, 0x1e, 9, 0x19, 0x0b) else "")
            if d < 3:
                ins = []
                for p in range(8):
                    for src in feeds.get((k, p), []):
                        ins.append("%d:%s" % (p, desc(src, d + 1)))
                if ins:
                    s += "(" + ", ".join(ins) + ")"
            return s
        seen = set()
        for k, nd in g.items():
            if nd["type"] != (4, 0x0B):
                continue
            key = tuple(tuple(feeds.get((k, p), [])) for p in (0, 2))
            if key in seen:
                continue
            seen.add(key)
            print(b, "mod", m["module"], "set", k, "PITCH", [desc(s) for s in feeds.get((k, 0), [])])
            print("     VOL", [desc(s) for s in feeds.get((k, 2), [])])
