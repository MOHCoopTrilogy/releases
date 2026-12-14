#!/usr/bin/env python3
"""TEST ONLY daylight captures of the t1l1 drop (sh_drop). Reuses drop_run.py's private client G:\\mohaa-shdrop.
After the landing: the fall's sky + fog off + r_fullbright + 4x ground-portal brightness (day_*.pk3), fixed
viewpoints at three altitudes. Records a client demo while holding each viewpoint, then plays it back and takes
demo_photo (2x supersampled tiles -> 3840x2160) at each hold; live 1920x1080 screenshots as a fallback.
  python day_run.py <tag> <terrain 0|1> [overlay.pk3 ...]   -> H:\\hzm_work\\sh_drop\\shots\\day\\<tag>\\
"""
import os, sys, time, glob, shutil, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SD_W", "1920")
os.environ.setdefault("SD_H", "1080")
import drop_run as d  # noqa: E402

OUT = r"H:\hzm_work\sh_drop\shots\day"
SDT = os.path.join(d.MAINTT, "sdtest")
# fall path: playerspot_plane (-4567 5639) at z 5300 -> hitme (-3822 5051) at z -6450; ground ~ -7000
VPS = [("high", 4000), ("mid", -1500), ("low", -5300)]
PITCH, YAW = 35, 135          # toward the NW map edge (nearest edges: y 7672, x -7808)


def vp_files(terrain):
    os.makedirs(SDT, exist_ok=True)
    shutil.copyfile(r"H:\hzm_work\sh_drop\day\sd_day.scr", os.path.join(SDT, "sd_day.scr"))
    for i, (name, z) in enumerate(VPS):
        f = (5300 - z) / 11750.0
        x, y = -4567 + f * (-3822 + 4567), 5639 + f * (5051 - 5639)
        body = ("main:\r\n\tlevel.sdday_terrain = %d\r\n\twaitthread sdtest/sd_day.scr::main\r\n"
                "\twaitthread sdtest/sd_day.scr::vp %d %d %d %d %d\r\nend\r\n") % (terrain, x, y, z, PITCH, YAW)
        open(os.path.join(SDT, "sd_vp%d.scr" % i), "w", newline="").write(body)


def main(tag, terrain, overlays):
    out = os.path.join(OUT, tag)
    os.makedirs(out, exist_ok=True)
    for old in glob.glob(os.path.join(d.MAINTT, "zzzzzzzzzzzzzzzzzzzz_sdtest_*.pk3")):
        os.remove(old)
    for i, p in enumerate(overlays):
        shutil.copyfile(p, os.path.join(d.MAINTT, "zzzzzzzzzzzzzzzzzzzz_sdtest_%d_%s" % (i, os.path.basename(p))))
    vp_files(int(terrain))
    sd = os.path.join(d.MAINTT, "screenshots")
    shutil.rmtree(sd, ignore_errors=True)
    for f in glob.glob(os.path.join(d.HOME, "*", "photos", "*")) + glob.glob(os.path.join(d.HOME, "photos", "*")):
        os.remove(f)
    c = d.launch()
    with c:
        if not d.wait_log(r"Spawning Entities Done|Server: t1l1", 300):
            raise RuntimeError("map never loaded")
        time.sleep(8)
        d.log("joined:", d.join())
        d.step(["set thereisnomonkey 1", "set cheats 1", "set r_fullbright 1", "vid_restart"], timeout=120)
        time.sleep(25)
        start = len(d.read_log())
        for _ in range(20):
            d.rcon("popmenu 0"); d.rcon("+attackprimary"); time.sleep(0.3); d.rcon("-attackprimary"); time.sleep(2.0)
            m = re.search(r"location: (\S+) (\S+) (\S+)", d.rcon("coord"))
            if m and float(m.group(3)) > 5000:
                break
        if not d.wait_log(r"starting fogging changes", 420, start):
            raise RuntimeError("never reached the fall")
        time.sleep(46)        # landing + barn
        d.step(["dog 1", "notarget 1", "cg_draw2d 0", "r_globalFog 0", "ui_hud 0", "testthread sdtest/sd_vp0.scr main", "wait 2500"], timeout=60)
        d.step(["record sd%s" % tag, "wait 1500"], timeout=60)
        for i, (name, z) in enumerate(VPS):
            d.step(["testthread sdtest/sd_vp%d.scr main" % i, "wait 2500", "screenshot sdd_%s" % name, "wait 3500"], timeout=60)
        d.step(["stoprecord", "wait 500"], timeout=60)
        time.sleep(2)
        for f in sorted(glob.glob(os.path.join(sd, "sdd_*.*"))):
            shutil.move(f, os.path.join(out, os.path.basename(f)))
        # playback: the server goes away with "demo", so rcon is gone - the whole photo run is one queued cfg.
        # a photo every ~2 s across the whole demo (each pauses playback while its tiles render); sorted by content later
        lines = ["demo_photoScale 2", "demo_photoFormat png", "cg_draw2d 0", "demo sd%s" % tag, "wait 9000"]
        for k in range(16):
            lines += ["demo_photo", "wait 2000"]
        lines += ["echo SDDAY_PHOTOS_DONE"]
        open(os.path.join(d.MAINTT, "sdplay.cfg"), "w", newline="\n").write("\n".join(lines) + "\n")
        d.rcon("exec sdplay.cfg")
        m = d.wait_log(r"SDDAY_PHOTOS_DONE", 240, 0)
        d.log("photos done:", m is not None, len(re.findall(r"Photo: \d+ x \d+", d.read_log())))
        time.sleep(4)
    for f in sorted(glob.glob(os.path.join(sd, "sdd_*.*"))):
        shutil.move(f, os.path.join(out, os.path.basename(f)))
    for f in glob.glob(os.path.join(d.HOME, "**", "photos", "*.png"), recursive=True):
        shutil.move(f, os.path.join(out, os.path.basename(f)))
    shutil.copyfile(d.LOG, os.path.join(out, "qconsole.log"))
    d.log("files:", os.listdir(out))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
