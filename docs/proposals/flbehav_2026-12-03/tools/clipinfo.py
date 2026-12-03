import sys
sys.path.insert(0, r"H:\hzm_work\wt_flbehav\docs\tools\frontline")
import flanim
lv = sys.argv[1]
E = flanim.Emt(open(r"H:/hzm_work/frontline_study/u/%s/emt_%s.emt" % (lv, lv), "rb").read())
for a in map(int, sys.argv[2:]):
    an = E.anims.get(a)
    if not an:
        print(a, "no anim"); continue
    for n, (ci, w, p) in enumerate(an["variants"]):
        fr = E.frames(ci)
        ev = [(k, (hex(v[0]) if isinstance(v, (tuple, list)) else v), t) for k, v, t in E.events(ci) if k == "op"]
        try:
            r0 = fr[0]["root"] if isinstance(fr[0], dict) and "root" in fr[0] else None
        except Exception:
            r0 = None
        print(a, n, "cls", an["cls"], "clip", ci, "w", w, "p", p, "nframes", len(fr), "ops", ev[:8])
