#!/usr/bin/env python3
r"""[flbulk 2026-12-01] FL class-machine tour (LOCAL ONLY, H:\hzm_work\flbulk): one muted client on the test display
(the screen slot is held by run.sh), private homes in flbulk\run, the flbulk mod worktree as the overlay.
    animtestb.py <tag> <level 1_3|1_1> tour
Env: TOUR_CLS ("A B ..."), TOUR_CLS2 (phase 2, the men see him), TOUR_DWELL (s, 25), TOUR_DWELL2 (s, 25)."""
import os, re, shutil, sys, time, zipfile
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
sys.path.insert(0, r"H:\hzm_work\squadcmd")
sys.path.insert(0, r"H:\hzm_work\flgaps\tools")
TAG, LV = sys.argv[1], sys.argv[2]
JOBS = sys.argv[3:] or ["tour"]
import sqtest as T  # noqa: E402
import fastcap6 as A5  # noqa: E402  (FastCap, CLEAN)

ROOT = r"H:\hzm_work\flbulk"
T.FOLDER = os.path.join(ROOT, "run")
T.OVL = os.path.join(T.FOLDER, "paks", "zzzzzzzzzz_flbulk.pk3")
T.EA = "coop_fl_%s" % LV
T.SRV_PORT, T.CL_PORT = 13171, 13172
MOD = r"H:\hzm_work\wt_flbulk_mod"
_ANIM = sorted("anim/" + f for f in os.listdir(os.path.join(MOD, "anim")) if f.endswith(".scr"))
FILES = _ANIM + ["maps/coop_fl_1_1.scr", "maps/coop_fl_1_3.scr", "maps/coop_fl_tg.scr", "maps/coop_fl_hear.scr",
                 "coop_mod/sqeng.scr", "coop_mod/main.scr"]
PAKS = ["zzzzzzzzzz_flbulk.pk3", "zzzz_coop_fl_%s.pk3" % LV]


def overlay():
    with zipfile.ZipFile(T.OVL, "w", zipfile.ZIP_DEFLATED) as z:
        ov = os.path.join(ROOT, "tools", "ovl")
        for f in FILES:
            if os.path.exists(os.path.join(ov, f.replace("/", os.sep))):
                continue
            z.write(os.path.join(MOD, f.replace("/", os.sep)), f)
        for dp, _, fs in os.walk(ov):
            for f in fs:
                p = os.path.join(dp, f)
                z.write(p, os.path.relpath(p, ov).replace(os.sep, "/"))
    src = os.path.join(ROOT, "conv", "zzzz_coop_fl_%s.pk3" % LV)
    dst = os.path.join(T.FOLDER, "paks", "zzzz_coop_fl_%s.pk3" % LV)
    if os.path.exists(dst):
        os.remove(dst)
    shutil.copyfile(src, dst)
    for h in ("srvhome", "home"):
        mt = os.path.join(T.FOLDER, h, "maintt")
        for fn in os.listdir(mt):
            if fn.lower().endswith(".pk3"):
                os.remove(os.path.join(mt, fn))
        for p in PAKS:
            os.link(os.path.join(T.FOLDER, "paks", p), os.path.join(mt, p))


def job_tour(srv, c, out):
    for cl in os.environ.get("TOUR_CLS", "").split():
        srv.rcon("set coop_flTour_%s 1" % cl)
    for cl in os.environ.get("TOUR_CLS2", "").split():
        srv.rcon("set coop_flTour2_%s 1" % cl)
    srv.rcon("set coop_flTourDwell %s" % os.environ.get("TOUR_DWELL", "25"))
    srv.rcon("set coop_flTourDwell2 %s" % os.environ.get("TOUR_DWELL2", "25"))
    T.cstep(c, ["noclip", "testthread anim/hzm_fltour.scr main"])
    m = srv.wait(r"FLTOUR phase1 done", int(os.environ.get("TOUR_T1", "560")), clients=(c,))
    print("phase1", bool(m))
    if os.environ.get("TOUR_CLS2"):
        T.cstep(c, ["notarget"])        # a toggle: main() turned it on
        srv.rcon("set coop_flTourGo2 1")
        m = srv.wait(r"FLTOUR done", int(os.environ.get("TOUR_T2", "300")), clients=(c,))
        print("phase2", bool(m))
    return 0


def main():
    overlay()
    out = os.path.join(ROOT, "out", "game_%s_%s" % (TAG, LV))
    os.makedirs(out, exist_ok=True)
    T.OUT = out
    sets = [("coop_dev", "1"), ("coop_dbno", "0"), ("cheats", "1"), ("sv_cheats", "1"), ("developer", "1"),
            ("coop_flMusic", "0")]
    rc = 9
    with T.Srv(T.EA, sets) as srv, T.client(1) as c:
        print("joined", T.join(srv, c, "squad1"))
        print("spawned", T.spawn_in(srv, c, "squad1"))
        time.sleep(2)
        T.god_on(c)
        T.cstep(c, ["notarget"] + A5.CLEAN)
        try:
            rc = {"tour": job_tour}[JOBS[0]](srv, c, out)
        finally:
            time.sleep(1)
            txt = srv.text()
            open(os.path.join(out, "anim.log"), "w").write("\n".join(
                l for l in txt.splitlines() if re.search(r"Couldn't compile|FLFSM|FLTOUR|FLIDLE|FLCOMBAT|FLTURN|FLTHROW|GREN|FLSET ambush|FLOA|FLTALK|FLBALC|FLDEATH|FLALERT|FLCURIOUS|FLWALK|FLHAND|Script Error|fl_walk|fl_fsm|unknown anim|Couldn't find|HOLSTER", l)))
            c.keep_log(os.path.join(out, "cl.log"))
            shutil.copyfile(srv.log, os.path.join(out, "srv.log"))
    bad, mine, t = T.scan_errors(os.path.join(out, "srv.log"))
    print("rc", rc, "script errors total", len(bad))
    for l in bad[:12]:
        print("  ", l)
    return rc


if __name__ == "__main__":
    sys.exit(main())
