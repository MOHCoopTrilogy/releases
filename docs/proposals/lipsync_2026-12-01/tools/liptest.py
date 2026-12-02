#!/usr/bin/env python3
r"""[lipsync 2026-12-01] close-up of a talking disc character (LOCAL ONLY, H:\hzm_work\lipsync): one muted client on the
test display (the caller holds the screen slot), private homes in lipsync\run, the lipsync mod worktree as the overlay.
    liptest.py <tag> <level> <sound alias> <lip alias> [reps] [gap] [dist] [fov]
Records the client window (FastCap, CAP_FPS) through the lines; server log lines FLLIP / FLLIPTEST -> out/<tag>/lip.log"""
import os, re, shutil, sys, time, zipfile
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
sys.path.insert(0, r"H:\hzm_work\squadcmd")
sys.path.insert(0, r"H:\hzm_work\flgaps\tools")
TAG, LV, SND, LIP = sys.argv[1:5]
REP = sys.argv[5] if len(sys.argv) > 5 else "3"
GAP = sys.argv[6] if len(sys.argv) > 6 else "6"
DIST = sys.argv[7] if len(sys.argv) > 7 else "64"
FOV = sys.argv[8] if len(sys.argv) > 8 else "30"
import sqtest as T  # noqa: E402
import fastcap6 as A5  # noqa: E402

ROOT = r"H:\hzm_work\lipsync"
T.FOLDER = os.path.join(ROOT, "run")
T.OVL = os.path.join(T.FOLDER, "paks", "zzzzzzzzzz_lipsync.pk3")
T.EA = "coop_fl_%s" % LV
T.SRV_PORT, T.CL_PORT = 13281, 13282
MOD = r"H:\hzm_work\wt_lipsync_mod"
FILES = ["maps/coop_fl_1_1.scr", "maps/coop_fl_1_3.scr", "maps/coop_fl_lip.scr"]
PAKS = ["zzzzzzzzzz_lipsync.pk3", "zzzz_coop_fl_%s.pk3" % LV]


def overlay():
    with zipfile.ZipFile(T.OVL, "w", zipfile.ZIP_DEFLATED) as z:
        for f in FILES:
            z.write(os.path.join(MOD, f.replace("/", os.sep)), f)
        ov = os.path.join(ROOT, "ovl")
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


def main():
    overlay()
    out = os.path.join(ROOT, "out", TAG)
    os.makedirs(out, exist_ok=True)
    T.OUT = out
    sets = [("coop_dev", "1"), ("coop_dbno", "0"), ("cheats", "1"), ("sv_cheats", "1"), ("developer", "1"),
            ("coop_flMusic", "0"), ("coop_lipTestSnd", SND), ("coop_lipTestLip", LIP), ("coop_lipTestRep", REP),
            ("coop_lipTestGap", GAP), ("coop_lipTestDist", DIST)] + [("coop_flLip", os.environ.get("FLLIP", "1"))]
    with T.Srv(T.EA, sets) as srv, T.client(1) as c:
        print("joined", T.join(srv, c, "squad1"))
        print("spawned", T.spawn_in(srv, c, "squad1"))
        time.sleep(2)
        T.god_on(c)
        T.cstep(c, ["notarget", "fov %s" % FOV, "cg_fov %s" % FOV] + A5.CLEAN)
        T.cstep(c, ["testthread anim/hzm_fllip_test.scr main"])
        m = srv.wait(r"FLLIPTEST man ent", 120, clients=(c,))
        print("placed", bool(m))
        with A5.FastCap(c, os.path.join(out, "close.mp4"), fps=int(os.environ.get("CAP_FPS", "30"))):
            srv.wait(r"FLLIPTEST done", int(float(GAP) * int(REP) + 30), clients=(c,))
        time.sleep(1)
        txt = srv.text()
        open(os.path.join(out, "lip.log"), "w").write("\n".join(
            l for l in txt.splitlines() if re.search(r"FLLIP|Couldn't compile|Script Error|unknown anim|morph", l)))
        c.keep_log(os.path.join(out, "cl.log"))
        shutil.copyfile(srv.log, os.path.join(out, "srv.log"))
    bad, mine, t = T.scan_errors(os.path.join(out, "srv.log"))
    print("script errors total", len(bad))
    for l in bad[:12]:
        print("  ", l)
    return 0


if __name__ == "__main__":
    sys.exit(main())
