#!/usr/bin/env python3
r"""[flmg99 2026-12-03] in-game check of the Frontline MG crews (LOCAL ONLY, H:\hzm_work\flmg99). One muted test
client on the test display (screen slot + heavy lock held by the caller, run_test.sh), private homes in flmg99\run
(v1.10.98 binaries + the flmg99 game.dll unless FM_ENG=old), ports 13771 / 13772. Based on flwire99's flwire_test.py.
    flmg_test.py <tag>      FM_LV = 1_3 | 1_1
  1_3: gun FM_GUN (3) with two disc Germans behind its point and the player FM_DEG (12) degrees off the gun's facing:
       a man runs to the gun, mounts, idles, fires (capture fire.mp4); the player steps 60 degrees off (leave.mp4);
       back in front (the next man takes it), the gunner killed (death.mp4), the next man takes it (take.mp4)
  1_1: the nest crew group started, the player in front of gun 1 (nest.mp4), the gunner killed, the lead takes the gun
       (take.mp4)"""
import json, os, re, shutil, sys, time, zipfile
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
sys.path.insert(0, r"H:\hzm_work\squadcmd")
sys.path.insert(0, r"H:\hzm_work\animgaps14\tools")
os.environ.setdefault("CAP_FPS", "12")
TAG = sys.argv[1]
import sqtest as T  # noqa: E402
import fastcap6 as A5  # noqa: E402

ROOT = r"H:\hzm_work\flmg99"
MOD = r"H:\hzm_work\wt_flmg99_mod"
LV = os.environ.get("FM_LV", "1_3")
T.FOLDER = os.path.join(ROOT, "run")
T.OVL = os.path.join(T.FOLDER, "paks", "zzzzzzzzzz_flmg99_test.pk3")
T.EA = "coop_fl_%s" % LV
T.SRV_PORT, T.CL_PORT = 13771, 13772
PAK = os.path.join(ROOT, os.environ.get("FM_CONV", "conv"), "zzzz_coop_fl_%s.pk3" % LV)
OUT = os.path.join(ROOT, "out", "test_%s_%s" % (TAG, LV))
FILES = ["anim/fl_mg.scr", "anim/fl_mgeng.scr", "anim/fl_mgseat.scr", "anim/mg42_idle.scr", "anim/mg42_shoot.scr", "maps/coop_fl_1_3.scr"]
KEEP = r"FLMG|FLMT|FLSET fx13 mg|FLSET mg|FLCREW|Couldn't compile|Script Error|unknown anim|Couldn't find|FLMSG"


def overlay():
    os.makedirs(os.path.dirname(T.OVL), exist_ok=True)
    with zipfile.ZipFile(T.OVL, "w", zipfile.ZIP_DEFLATED) as z:
        if os.environ.get("FM_MOD", "new") == "new":
            for f in FILES:
                z.write(os.path.join(MOD, f.replace("/", os.sep)), f)
        z.write(os.path.join(ROOT, "tools", "hzm_flmg.scr"), "anim/hzm_flmg.scr")
    dst = os.path.join(T.FOLDER, "paks", "zzzz_coop_fl_%s.pk3" % LV)
    if os.path.exists(dst):
        os.remove(dst)
    shutil.copyfile(PAK, dst)
    for h in ("srvhome", "home"):
        mt = os.path.join(T.FOLDER, h, "maintt")
        os.makedirs(mt, exist_ok=True)
        for fn in os.listdir(mt):
            if fn.lower().endswith(".pk3"):
                os.remove(os.path.join(mt, fn))
        for p in (os.path.basename(T.OVL), os.path.basename(dst)):
            os.link(os.path.join(T.FOLDER, "paks", p), os.path.join(mt, p))


def cam(c, m):
    cm = T.vec(re.search(r"cam=\(([^)]*)\)", m).group(1))
    at = T.vec(re.search(r"at=\(([^)]*)\)", m).group(1))
    pt, yv = T.look((cm[0], cm[1], cm[2] - 54), at, eye=54)
    T.cstep(c, ["face %.1f %.1f 0" % (pt, yv)])
    return cm, at


def grab(c, name, secs, cm=None, at=None):
    with A5.FastCap(c, os.path.join(OUT, name + ".mp4")):
        t = time.time()
        while time.time() - t < secs:
            if cm is not None:
                pt, yv = T.look((cm[0], cm[1], cm[2] - 54), at, eye=54)
                T.cstep(c, ["face %.1f %.1f 0" % (pt, yv)])
            time.sleep(1.5)


ONGUN = r"\^~\^~\^ (FLMG \d+ on gun|FLSET fx13 mg \d+ manned by axis \d+[ \r]*\n)"


def run13(srv, c, log):
    k = os.environ.get("FM_GUN", "3")
    deg = os.environ.get("FM_DEG", "12")
    k0 = len(srv.text())
    srv.rcon("set coop_mtK %s" % k); srv.rcon("set coop_mtDeg %s" % deg)
    srv.rcon("set coop_mtDist %s" % os.environ.get("FM_DIST", "650"))
    srv.rcon("set coop_mtCam %s" % os.environ.get("FM_CAM", "0"))
    T.cstep(c, ["testthread anim/hzm_flmg.scr gun13"])
    m = srv.wait(r"\^~\^~\^ FLMT (setup[^\n]*|none[^\n]*)", 60, clients=(c,))
    print("setup", m.group(0) if m else None)
    if not m or "none" in m.group(0):
        return 9
    cm, at = cam(c, m.group(0))
    log["setup"] = m.group(0)
    with A5.FastCap(c, os.path.join(OUT, "mount.mp4")):
        ok = srv.wait(ONGUN, 60, k0, clients=(c,))
        time.sleep(2)
    print("mounted", ok.group(0) if ok else None)
    if not ok:
        return 8
    if os.environ.get("FM_HIDE"):
        T.cstep(c, ["testthread anim/hzm_flmg.scr hidegun"])
    grab(c, "fire", float(os.environ.get("FM_FIRE", "20")), cm, at)
    if os.environ.get("FM_HIDE"):
        return 0
    k1 = len(srv.text())
    with A5.FastCap(c, os.path.join(OUT, "death.mp4")):
        T.cstep(c, ["testthread anim/hzm_flmg.scr killg"])
        time.sleep(7)
    ok = srv.wait(ONGUN, 60, k1, clients=(c,))
    print("taken over", ok.group(0) if ok else None)
    if ok:
        grab(c, "take", 16, cm, at)
    srv.rcon("set coop_mtDeg 60")
    k2 = len(srv.text())
    T.cstep(c, ["testthread anim/hzm_flmg.scr side13"])
    m = srv.wait(r"\^~\^~\^ FLMT side 60[^\n]*", 20, k2, clients=(c,))
    cm, at = cam(c, m.group(0))
    grab(c, "leave", 12, cm, at)
    ok = srv.wait(r"\^~\^~\^ FLMG \d+ leave", 5, k2, clients=(c,))
    print("left", ok.group(0) if ok else None)
    return 0


def run11(srv, c, log):
    srv.rcon("set coop_mtCam %s" % os.environ.get("FM_CAM", "0"))
    srv.rcon("set coop_mtDist %s" % os.environ.get("FM_DIST", "700"))
    T.cstep(c, ["testthread anim/hzm_flmg.scr nest11"])
    m = srv.wait(r"\^~\^~\^ FLMT (setup[^\n]*|none[^\n]*)", 90, clients=(c,))
    print("setup", m.group(0) if m else None)
    if not m:
        return 9
    cm, at = cam(c, m.group(0))
    log["setup"] = m.group(0)
    grab(c, "nest", float(os.environ.get("FM_NEST", "45")), cm, at)
    srv.rcon("set coop_mtRole G")
    T.cstep(c, ["testthread anim/hzm_flmg.scr nestkill"])
    grab(c, "take", 40, cm, at)
    return 0


def main():
    os.makedirs(OUT, exist_ok=True)
    overlay()
    sets = [("coop_dev", "1"), ("coop_dbno", "0"), ("cheats", "1"), ("sv_cheats", "1"), ("developer", "1"),
            ("coop_flMusic", "0"), ("coop_health", "60000")]
    for kv in os.environ.get("FM_SETS", "").split():
        sets.append(tuple(kv.split("=", 1)))
    log = {"lv": LV, "pak": PAK}
    rc = 9
    with T.Srv(T.EA, sets) as srv, T.client(1) as c:
        try:
            print("joined", T.join(srv, c, "squad1"))
            print("spawned", T.spawn_in(srv, c, "squad1"))
            time.sleep(2)
            T.god_on(c)
            T.cstep(c, ["set in_gamepad 0", "cg_drawgun 0"] + A5.CLEAN)
            rc = (run13 if LV == "1_3" else run11)(srv, c, log)
            time.sleep(1)
        finally:
            txt = srv.text()
            open(os.path.join(OUT, "mg.log"), "w").write("\n".join(l for l in txt.splitlines() if re.search(KEEP, l)))
            json.dump(log, open(os.path.join(OUT, "run.json"), "w"), indent=1)
            try:
                c.keep_log(os.path.join(OUT, "cl.log"))
            except Exception:
                pass
            shutil.copyfile(srv.log, os.path.join(OUT, "srv.log"))
    bad, _m, _t = T.scan_errors(os.path.join(OUT, "srv.log"))
    print("rc", rc, "script errors total", len(bad))
    for l in bad[:12]:
        print("  ", l)
    return rc


if __name__ == "__main__":
    sys.exit(main())
