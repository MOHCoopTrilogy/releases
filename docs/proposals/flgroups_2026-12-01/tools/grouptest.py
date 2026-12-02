#!/usr/bin/env python3
r"""[flgroups 2026-12-01] long logged run that crosses the start triggers (LOCAL ONLY, H:\hzm_work\flgroups): one
muted client on the test display (screen slot held by the caller), private homes in flgroups\run, the flgroups mod
worktree as the overlay, ports 13391 / 13392.
    grouptest.py <tag> <level 1_1|1_3>
Env: FG_CLS ("A B ...": phase-1 classes to visit), FG_CLS2 (1_3 phase 2), FG_TRIG (s per trigger, 4), FG_MAN (s per
man, 20), FG_MAN2, FG_NEST (s in front of the 1_1 nest, 120), FG_T1 / FG_T2 (timeouts)."""
import os, re, shutil, sys, time, zipfile
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
sys.path.insert(0, r"H:\hzm_work\squadcmd")
sys.path.insert(0, r"H:\hzm_work\flgaps\tools")
TAG, LV = sys.argv[1], sys.argv[2]
import sqtest as T  # noqa: E402
import fastcap6 as A5  # noqa: E402

ROOT = r"H:\hzm_work\flgroups"
T.FOLDER = os.path.join(ROOT, "run")
T.OVL = os.path.join(T.FOLDER, "paks", "zzzzzzzzzz_flgroups.pk3")
T.EA = "coop_fl_%s" % LV
T.SRV_PORT, T.CL_PORT = 13391, 13392
MOD = r"H:\hzm_work\wt_flgroups_mod"
_ANIM = sorted("anim/" + f for f in os.listdir(os.path.join(MOD, "anim")) if f.endswith(".scr"))
FILES = _ANIM + ["maps/coop_fl_1_1.scr", "maps/coop_fl_1_3.scr", "maps/coop_fl_tg.scr", "maps/coop_fl_hear.scr",
                 "coop_mod/sqeng.scr", "coop_mod/main.scr"]
PAKS = ["zzzzzzzzzz_flgroups.pk3", "zzzz_coop_fl_%s.pk3" % LV]
KEEP = (r"Couldn't compile|FLFSM|FGTOUR|FLCREW|FLMSG|FLB0|FLIDLE|FLCOMBAT|FLTURN|FLTHROW|FLMOVE|FLSET ambush|FLSET mg|"
        r"FLOA|FLTALK|FLBALC|FLDEATH|FLAFTER|FLALERT|FLCURIOUS|FLHAND|FLGRP|FLTRIG|FLSPAWN|Script Error|fl_walk|fl_fsm|"
        r"unknown anim|Couldn't find|HOLSTER|FLMG|FLAMB|FLLEAN|FLSPRING")


def overlay():
    os.makedirs(os.path.dirname(T.OVL), exist_ok=True)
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
        os.makedirs(mt, exist_ok=True)
        for fn in os.listdir(mt):
            if fn.lower().endswith(".pk3"):
                os.remove(os.path.join(mt, fn))
        for p in PAKS:
            os.link(os.path.join(T.FOLDER, "paks", p), os.path.join(mt, p))


def job(srv, c):
    for cl in os.environ.get("FG_CLS", "").split():
        srv.rcon("set coop_fgCls_%s 1" % cl)
    for cl in os.environ.get("FG_CLS2", "").split():
        srv.rcon("set coop_fgCls2_%s 1" % cl)
    for cl in os.environ.get("FG_HIT", "").split():
        srv.rcon("set coop_fgHit_%s 1" % cl)
    srv.rcon("set coop_fgTrigDwell %s" % os.environ.get("FG_TRIG", "4"))
    srv.rcon("set coop_fgManDwell %s" % os.environ.get("FG_MAN", "20"))
    srv.rcon("set coop_fgManDwell2 %s" % os.environ.get("FG_MAN2", "25"))
    srv.rcon("set coop_fgNestDwell %s" % os.environ.get("FG_NEST", "120"))
    T.cstep(c, ["noclip", "testthread anim/hzm_flgroups.scr main"])
    m = srv.wait(r"FGTOUR phase1 done", int(os.environ.get("FG_T1", "900")), clients=(c,))
    print("phase1", bool(m))
    T.cstep(c, ["notarget"])        # a toggle: notarget off, the men see him
    srv.rcon("set coop_fgGo2 1")
    m = srv.wait(r"FGTOUR done", int(os.environ.get("FG_T2", "600")), clients=(c,))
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
        T.cstep(c, ["notarget", "set in_gamepad 0"] + A5.CLEAN)
        try:
            rc = job(srv, c)
        finally:
            time.sleep(1)
            txt = srv.text()
            open(os.path.join(out, "anim.log"), "w").write("\n".join(l for l in txt.splitlines() if re.search(KEEP, l)))
            c.keep_log(os.path.join(out, "cl.log"))
            shutil.copyfile(srv.log, os.path.join(out, "srv.log"))
    bad, mine, t = T.scan_errors(os.path.join(out, "srv.log"))
    print("rc", rc, "script errors total", len(bad))
    for l in bad[:12]:
        print("  ", l)
    return rc


if __name__ == "__main__":
    sys.exit(main())
