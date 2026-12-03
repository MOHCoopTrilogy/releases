#!/usr/bin/env python3
r"""[flanvil 2026-12-03] the fight run's hit table + frame sheets. usage: fight_report.py <out dir>
- every FLDEATH kind 1 line (pose, state, alias) against the alias's pose-state mask (level.fl_dth_s0 of the pak)
- which drawn aliases are FL_HITPOSE additions (not in the 1.10.97.1 pak)
- a sheet per drawn addition (frames hit-0.25 .. hit+dur+1.0 s, full-height crop around the screen centre)"""
import json, os, re, subprocess, sys, zipfile
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skcdump  # noqa: E402

ROOT = r"H:\hzm_work\flanvil"
LV = os.environ.get("FF_LV", "1_3")
AFTER = os.path.join(ROOT, "conv", "zzzz_coop_fl_%s.pk3" % LV)
BEFORE = os.path.join(ROOT, "exact_base13", "trace", "zzzz_coop_fl_1_3.pk3") if LV == "1_3" else os.path.join(ROOT, "exact_base_trace", "zzzz_coop_fl_1_1.pk3")


def table(p):
    t = zipfile.ZipFile(p).read("maps/coop_fl_%s_data.scr" % LV).decode("latin-1")
    d = {}
    for k, i, v in re.findall(r'level\.fl_dth_(\w+)\[(\d+)\] = "?([^"\n]*)"?', t):
        d.setdefault(int(i), {})[k] = v
    out = {}
    for r in d.values():
        if r.get("k") == "1":
            out.setdefault(r["a"], set()).update(n for n in range(31) if int(r["s0"]) >> n & 1)
    return out


def durs(p, aliases):
    z = zipfile.ZipFile(p)
    nl = z.namelist()
    o = {}
    for a in aliases:
        n = next((x for x in nl if x.endswith("/%s.skc" % a)), None)
        if n:
            ft, _n, fr = skcdump.load(z.read(n))
            o[a] = (len(fr), len(fr) * ft, fr[0][1]["Bip01 pos"][2], fr[-1][1]["Bip01 pos"][2])
    return o


def frames(mp4, fps):
    d = mp4[:-4] + "_frames"
    if not os.path.isdir(d) or not os.listdir(d):
        os.makedirs(d, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-vf", "fps=%d" % fps, os.path.join(d, "f%05d.png")], check=True)
    return d, sorted(os.listdir(d))


def main():
    D = sys.argv[1]
    run = json.load(open(os.path.join(D, "run.json")))
    A, B = table(AFTER), table(BEFORE)
    new = set(A) - set(B)
    marks = dict(run["marks"])
    rows = []
    last_hit = {}
    for r in run["rec"]:
        if r["kind"] == "FLFTHIT":
            m = re.search(r"ent (\d+) pos (\S+) aeon (\S+) f38 (\S+) loc (\S+) enemy (\S+)", r["rest"])
            if m:
                last_hit[m.group(1)] = (m.groups(), r["t"])
        if r["kind"] != "FLDEATH":
            continue
        m = re.match(r"(\d+) kind (\d) pos (\S+) st (\S+) .*-> (\S+)", r["rest"])
        if not m or m.group(2) != "1":
            continue
        ent, _k, pos, st, al = m.groups()
        st = int(float(st))
        ok = al == "NIL" or st in A.get(al, set())
        rows.append({"t": r["t"], "ent": ent, "pos": pos, "st": st, "alias": al, "new": al in new, "mask_ok": ok,
                     "hit": last_hit.get(ent, (None,))[0]})
    json.dump(rows, open(os.path.join(D, "hits.json"), "w"), indent=1)
    from collections import Counter
    print("hits (kind 1 draws):", len(rows), " mask violations:", sum(1 for r in rows if not r["mask_ok"]))
    print("by pos/state:", dict(Counter((r["pos"], r["st"]) for r in rows)))
    print("by state -> drawn new / old / NIL:")
    for st in sorted(set(r["st"] for r in rows)):
        rs = [r for r in rows if r["st"] == st]
        print("  st %2d  n %3d  new %3d  old %3d  NIL %3d   new aliases %s" % (
            st, len(rs), sum(r["new"] for r in rs), sum(1 for r in rs if not r["new"] and r["alias"] != "NIL"),
            sum(1 for r in rs if r["alias"] == "NIL"), sorted(set(r["alias"] for r in rs if r["new"]))))
    # pose sanity: a standing man (pos stand*, state 0 / 1) never draws a variant whose first pose is not standing
    dd = durs(AFTER, set(r["alias"] for r in rows if r["alias"] != "NIL"))
    bad = [r for r in rows if r["alias"] in dd and r["st"] in (0, 1) and dd[r["alias"]][2] < 80]
    print("standing man (state 0/1) drew a clip that starts below standing height:", len(bad), [r["alias"] for r in bad][:10])
    chain = [r for r in rows if r["st"] not in (0, 1, 4, 6, 8)]
    print("chain-state hits:", len(chain), dict(Counter((r["st"], r["alias"]) for r in chain)))
    # sheets of the drawn additions in the fight film
    mp4 = os.path.join(D, "fight.mp4")
    if os.path.exists(mp4) and "fight_cap" in marks:
        fps = 12
        fd, fl = frames(mp4, fps)
        from PIL import Image, ImageDraw, ImageEnhance
        sel = [r for r in rows if r["new"]]
        im0 = Image.open(os.path.join(fd, fl[0]))
        W, H = im0.size
        tw, th = 160, 180
        per = 8
        for s in range(0, len(sel), per):
            part = sel[s:s + per]
            sh = Image.new("RGB", (110 + tw * 14, th * len(part)))
            dr = ImageDraw.Draw(sh)
            for ri, r in enumerate(part):
                t0 = r["t"] - marks["fight_cap"] - 0.4
                ks = [int((t0 + j / fps) * fps) for j in range(14)]
                dr.text((4, ri * th + 4), "%s\nst %d %s\nt %.1f" % (r["alias"], r["st"], r["pos"], r["t"]), fill=(255, 255, 0))
                for ci, k in enumerate(ks):
                    if 0 <= k < len(fl):
                        im = Image.open(os.path.join(fd, fl[k])).convert("RGB").resize((tw * 4, int(tw * 4 * H / W)))
                        sh.paste(im.crop((0, 0, tw * 4, th * 4)).resize((tw, th)) if False else im.resize((tw, int(tw * H / W))), (110 + ci * tw, ri * th))
            p = os.path.join(D, "fight_new_%02d.jpg" % (s // per + 1))
            sh.save(p, quality=82)
            print("sheet", p)


if __name__ == "__main__":
    main()
