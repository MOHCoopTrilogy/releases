#!/usr/bin/env python3
r"""[flanvil 2026-12-02] FL_HITPOSE on: in-game proof (LOCAL ONLY, H:\hzm_work\flanvil). One muted client on the test
display (screen slot + heavy lock held by the caller, run_hit.sh), private homes in flanvil\run (byte copies of the live
binaries), ports 13471 / 13472, the converted pak from flanvil\conv.
    flhit_test.py <tag> <level>
Phase A: every disc body tik of the pak spawned once in view (all their clips enter the skeletor cache on both sides)
         -> the logs must carry no 'Cache full' / 'Couldn't find' / unknown anim.
Phase B: each hit variant the switch adds (pak tik rows fl_h* not in the baseline pak) played on one body side-on, filmed
         (fl_hit.mp4) with the case times -> cases.json for the frame sheets.
Env: FH_TIK (the body for phase B), FH_MAX (cases, default all), CAP_FPS (12)."""
import json, os, re, shutil, sys, time, zipfile
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
sys.path.insert(0, r"H:\hzm_work\squadcmd")
sys.path.insert(0, r"H:\hzm_work\animgaps14\tools")
os.environ.setdefault("CAP_FPS", "12")
TAG, LV = sys.argv[1], sys.argv[2]
import sqtest as T  # noqa: E402
import fastcap6 as A5  # noqa: E402

ROOT = r"H:\hzm_work\flanvil"
T.FOLDER = os.path.join(ROOT, "run")
T.OVL = os.path.join(T.FOLDER, "paks", "zzzzzzzzzz_flanvil_test.pk3")
T.EA = "coop_fl_%s" % LV
T.SRV_PORT, T.CL_PORT = 13471, 13472
PAK = os.path.join(ROOT, "conv", "zzzz_coop_fl_%s.pk3" % LV)
BASE = os.path.join(ROOT, "exact_base13" if LV == "1_3" else "exact_base_trace", "trace" if LV == "1_3" else "",
                    "zzzz_coop_fl_%s.pk3" % LV)


def tik_rows(pak):
    """{tik path: set(fl_h aliases)} of the disc body tiks"""
    out = {}
    with zipfile.ZipFile(pak) as z:
        for n in z.namelist():
            if n.startswith("models/human/fl_") and n.endswith(".tik"):
                t = z.read(n).decode("latin-1")
                out[n] = set(re.findall(r"^\s*(fl_h\d+)\s", t, re.M))
    return out


def cases():
    a, b = tik_rows(PAK), tik_rows(BASE)
    bodies = sorted(a)
    tik = os.environ.get("FH_TIK") or max(bodies, key=lambda k: len(a[k] - b.get(k, set())))
    new = sorted(a[tik] - b.get(tik, set()), key=lambda s: int(s[4:]))
    return bodies, tik, new


def overlay(bodies, new):
    src = open(os.path.join(ROOT, "tools", "hzm_flhit.scr.in"), encoding="latin-1").read()
    import struct
    dur = {}
    with zipfile.ZipFile(PAK) as z:
        names = z.namelist()
        for a in new:
            n = next((x for x in names if x.endswith("/%s.skc" % a)), None)
            if n:
                h = z.read(n)[:48]
                dur[a] = struct.unpack_from("<i", h, 44)[0] * struct.unpack_from("<f", h, 16)[0]
    lst = ["\tlocal.n = %d" % len(new)]
    for i, a in enumerate(new):
        lst += ['\tlocal.c[%d] = "%s"' % (i + 1, a), "\tlocal.d[%d] = %.2f" % (i + 1, max(0.3, dur.get(a, 2.0)))]
    print("durations", {a: round(dur.get(a, -1), 2) for a in new})
    tour = ["\tlocal.nb = %d" % len(bodies)] + ['\tlocal.b[%d] = "%s"' % (i + 1, b) for i, b in enumerate(bodies)]
    body = src.replace("@LIST@", "\n".join(lst))
    body += "\n\ntour:{\n\twhile( $player == NULL ){ wait 1 }\n" + "\n".join(tour) + """
	local.pl = $player[1]
	local.f = angles_toforward ( 0 local.pl.angles[1] 0 )
	for( local.i = 1; local.i <= local.nb; local.i++ ){
		local.e = spawn local.b[local.i]
		local.e.origin = local.pl.origin + local.f * 200
		local.e exec global/disable_ai.scr
		local.e nodamage
		wait 0.6
		println( "^~^~^ FLHTOUR body " + local.i + " " + local.b[local.i] )
		local.e remove
		wait 0.2
	}
	println "^~^~^ FLHTOUR done"
}end
"""
    os.makedirs(os.path.dirname(T.OVL), exist_ok=True)
    with zipfile.ZipFile(T.OVL, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("anim/hzm_flhit.scr", body.replace("\r\n", "\n"))
    dst = os.path.join(T.FOLDER, "paks", "zzzz_coop_fl_%s.pk3" % LV)
    if os.path.exists(dst):
        os.remove(dst)
    os.link(PAK, dst)
    for h in ("srvhome", "home"):
        mt = os.path.join(T.FOLDER, h, "maintt")
        os.makedirs(mt, exist_ok=True)
        for fn in os.listdir(mt):
            if fn.lower().endswith(".pk3"):
                os.remove(os.path.join(mt, fn))
        for p in (os.path.basename(T.OVL), os.path.basename(dst)):
            os.link(os.path.join(T.FOLDER, "paks", p), os.path.join(mt, p))


def main():
    bodies, tik, new = cases()
    if os.environ.get("FH_MAX"):
        new = new[:int(os.environ["FH_MAX"])]
    print("bodies", len(bodies), "film tik", tik, "new hit clips", len(new))
    overlay(bodies, new)
    out = os.path.join(ROOT, "out", "game_%s_%s" % (TAG, LV))
    os.makedirs(out, exist_ok=True)
    T.OUT = out
    sets = [("coop_dev", "1"), ("coop_dbno", "0"), ("cheats", "1"), ("sv_cheats", "1"), ("developer", "1"),
            ("coop_flHitTik", tik), ("coop_flMusic", "0")]
    rc = 9
    cs = []
    with T.Srv(T.EA, sets) as srv, T.client(1) as c:
        print("joined", T.join(srv, c, "squad1"))
        print("spawned", T.spawn_in(srv, c, "squad1"))
        time.sleep(2)
        T.god_on(c)
        T.cstep(c, ["notarget"] + A5.CLEAN)
        try:
            # phase A: every body once, in view
            T.cstep(c, ["noclip", "testthread anim/hzm_flhit.scr tour"])
            print("tour", bool(srv.wait(r"FLHTOUR done", 60 + 2 * len(bodies), clients=(c,))))
            # phase B: the film
            if os.environ.get("FH_START"):
                T.cstep(c, ["tele " + os.environ["FH_START"]])
                time.sleep(1.5)
            T.cstep(c, ["r_fullbright 1"])      # pose QA: the night lighting hides the limbs
            T.cstep(c, ["testthread anim/hzm_flhit.scr main"])
            m = srv.wait(r"FLHTEST (setup[^\n]*|none[^\n]*)", 120, clients=(c,))
            print("setup", m.group(0) if m else None)
            if m and "none" not in m.group(0):
                cam = T.vec(re.search(r"cam=\(([^)]*)\)", m.group(0)).group(1))
                at = T.vec(re.search(r"at=\(([^)]*)\)", m.group(0)).group(1))
                T.cstep(c, ["tele %.0f %.0f %.0f" % (cam[0], cam[1], cam[2] - 54)])
                time.sleep(1.0)
                pt, yv = T.look((cam[0], cam[1], cam[2] - 54), (at[0], at[1], at[2] + 34), eye=54)
                T.cstep(c, ["face %.1f %.1f 0" % (pt, yv)])
                time.sleep(1.0)
                with A5.FastCap(c, os.path.join(out, "fl_hit.mp4")) as fc:
                    t0 = time.time()
                    k0 = len(srv.text())
                    srv.rcon("set coop_flWalkGo 1")
                    seen = set()
                    while time.time() - t0 < 60 + 12 * len(new):
                        tail = srv.text()[k0:]
                        for mm in re.finditer(r"FLHTEST (case|end) (\d+) (\S+)([^\n]*)", tail):
                            key = (mm.group(1), int(mm.group(2)))
                            if key not in seen:
                                seen.add(key)
                                cs.append({"kind": mm.group(1), "i": key[1], "alias": mm.group(3),
                                           "rest": mm.group(4).strip(), "t": round(time.time() - t0, 2)})
                        if "FLHTEST done" in tail:
                            break
                        time.sleep(0.1)
                    time.sleep(1)
                print("captured", fc.n, "frames in", round(getattr(fc, "secs", 0), 1), "s")
                rc = 0
        finally:
            time.sleep(1)
            json.dump(cs, open(os.path.join(out, "cases.json"), "w"), indent=1)
            c.keep_log(os.path.join(out, "cl.log"))
            shutil.copyfile(srv.log, os.path.join(out, "srv.log"))
    for nm in ("srv.log", "cl.log"):
        txt = open(os.path.join(out, nm), encoding="latin-1", errors="replace").read()
        print(nm, "Cache full", txt.count("Cache full"), "unknown anim", len(re.findall(r"unknown anim", txt, re.I)),
              "Couldn't find", txt.count("Couldn't find"), "Script Error", txt.count("Script Error"))
    bad, mine, t = T.scan_errors(os.path.join(out, "srv.log"))
    print("rc", rc, "script errors total", len(bad))
    for l in bad[:12]:
        print("  ", l)
    return rc


if __name__ == "__main__":
    sys.exit(main())
