"""dump an AEMS module graph: every node, its inl, and what feeds each port of each set node"""
import sys
sys.path.insert(0, r"H:\hzm_work\wt_flanvil\docs\tools\frontline")
import flcore, flaudio
ISO = r"H:\hzm_work\frontline_study\Medal of Honor - Frontline (USA).iso"
path, mod = sys.argv[1], int(sys.argv[2])
disc = flcore.Disc(ISO)
abk = disc.read(path)
print("modules", [(m["module"], m["objects"]) for m in flaudio.aems_modules(abk)])
g = flaudio.aems_graph(abk, mod)
feeds = {}
for k, nd in g.items():
    for outs in nd["out"]:
        for port, dst in outs:
            feeds.setdefault(dst, []).append((port, k))
for k, nd in g.items():
    t = "%02x.%02x" % nd["type"]
    print(k, hex(nd["id"]), t, "inl", list(nd["inl"][:8]), "<-", sorted(feeds.get(k, [])), "->", nd["out"])
