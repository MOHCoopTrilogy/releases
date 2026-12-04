import sys
sys.path.insert(0, r"C:/mohaa-coop-dev/docs/tools/frontline")
import flcore, flanim, flanimconv
d = flcore.Disc(r"H:\hzm_work\frontline_study\Medal of Honor - Frontline (USA).iso")
for lv in ("1_1","1_3"):
    L = flcore.Level(d, lv)
    emt = flanimconv._emt(L) if hasattr(flanimconv, "_emt") else None
    if emt is None:
        name = [k for k in L.files if k.lower().startswith("emt_")][0]
        emt = flanim.Emt(L.files[name])
    for aid in (853, 2971, 776, 777, 784, 826, 823, 810, 864, 865, 2963, 2964, 2965, 2966, 2967, 2968, 2969, 2970, 2972, 14095):
        a = emt.anims.get(aid)
        if not a: print(lv, aid, "-"); continue
        ci = a["variants"][0][0]
        ft = emt.clip_info(ci)["frame_time"]
        n = len(emt.frames(ci))
        ev = [(hex(v[0]) if isinstance(v, tuple) else v, round(t/flanim.TICKS_PER_SECOND,3)) for k, v, t in emt.events(ci) if k == "op"]
        print(lv, aid, "nvar", len(a["variants"]), "secs %.2f" % ((n-1)*ft/flanim.TICKS_PER_SECOND), ev[:14])
