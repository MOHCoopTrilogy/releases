import sys
sys.path.insert(0, r"C:/mohaa-coop-dev/docs/tools/frontline")
import flcore, flscene, flcover
d = flcore.Disc(r"H:\hzm_work\frontline_study\Medal of Honor - Frontline (USA).iso")
for lv in ("1_1", "1_3"):
    L = flcore.Level(d, lv)
    for e, team, tag, typ, mg in flcover.records(L):
        if not mg: continue
        w = flscene.words(e)
        print(lv, e["i"], "n", len(w), " ".join("%d:%x" % (i, x) for i, x in enumerate(w)))
