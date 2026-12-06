import sys, re, csv
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eagraph
from flcore import Disc
D = Disc(common.EA_ISO)
d = D.read("DATA/1/1_11/LEVEL_A.STR")
rows = list(csv.DictReader(open(r"H:\hzm_work\eafull\audit\units_ea_1_11.tsv", encoding="utf-8"), delimiter="\t"))
info = {r["uid"]: (r["cls"], r.get("bytes", "")) for r in rows if r["type"] == "anim.clip"}
G = eagraph.graphs(d)
for gid, g in G.items():
    m = re.search(rb"([ -~]{3,120}\.aso)", d[g.p:g.p + g.size])
    gn = m.group(1).decode().split("\\")[-1] if m else ""
    if not any(w in gn for w in sys.argv[1:]):
        continue
    print("==", gn, "states", len(g.states), "nT", len(getattr(g, "trans", []) or []))
    for s in g.states:
        cl = eagraph.clips_of(g.node(s["tree"]))
        print("  %-12s %s" % (s.get("name"), " ".join("%08x:%s" % (c, info.get("%08x" % c, ("?",))[0]) for c in cl)))
