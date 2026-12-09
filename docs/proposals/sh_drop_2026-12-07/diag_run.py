#!/usr/bin/env python3
"""TEST ONLY moat diagnosis (sh_drop). After the landing, the fall's own render state (render_terrain, farplane from
the fall's height formula, farclipoverride 16000, first sky origin) at fixed viewpoints, then one screenshot per
toggle set. Uses whatever renderer DLL sits in G:\\mohaa-shdrop.
  SD_DIAG="name:on;on>off;off|name:..." python diag_run.py <tag> <terrain 0|1> [overlay.pk3 ...]
viewpoints: SD_VPS="name,z,pitch,yaw;..." (on the fall path), default low near the NW edge.
"""
import os, sys, time, glob, shutil, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SD_W", "1920")
os.environ.setdefault("SD_H", "804")
import drop_run as d  # noqa: E402

OUT = r"H:\hzm_work\sh_drop\shots\diag"
SDT = os.path.join(d.MAINTT, "sdtest")


def vps():
    out = []
    for item in os.environ.get("SD_VPS", "low,-5300,35,135").split(";"):
        n, z, p, y = item.split(",")
        out.append((n, int(z), int(p), int(y)))
    return out


def write_vps(terrain, fogfall):
    os.makedirs(SDT, exist_ok=True)
    for i, (name, z, p, yaw) in enumerate(vps()):
        f = (5300 - z) / 11750.0
        x, y = -4567 + f * (-3822 + 4567), 5639 + f * (5051 - 5639)
        fp = int(max(0, z + 6450) * 1.42 + 2000) if fogfall else 0
        body = ("main:\r\n\t$world render_terrain %d\r\n\t$world farclipoverride 16000\r\n\t$world farplane %d\r\n"
                "\t$second_sky_origin rendereffects \"-skyorigin\"\r\n\t$first_sky_origin rendereffects \"+skyorigin\"\r\n"
                "\t$player[1] unglue\r\n\t$player[1] physics_off\r\n\t$player[1] notsolid\r\n\t$player[1] hide\r\n"
                "\tif(level.sdspot == NIL){ level.sdspot = spawn script_origin }\r\n"
                "\tlevel.sdspot.origin = ( %d %d %d )\r\n\t$player[1].origin = level.sdspot.origin\r\n"
                "\t$player[1] glue level.sdspot 0\r\n\t$player[1].viewangles = ( %d %d 0 )\r\n"
                "\tprintln \"SDDIAG vp %s\"\r\nend\r\n") % (terrain, fp, x, y, z, p, yaw, name)
        open(os.path.join(SDT, "sd_dvp%d.scr" % i), "w", newline="").write(body)


def main(tag, terrain, overlays):
    out = os.path.join(OUT, tag)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    for old in glob.glob(os.path.join(d.MAINTT, "zzzzzzzzzzzzzzzzzzzz_sdtest_*.pk3")):
        os.remove(old)
    for i, p in enumerate(overlays):
        shutil.copyfile(p, os.path.join(d.MAINTT, "zzzzzzzzzzzzzzzzzzzz_sdtest_%d_%s" % (i, os.path.basename(p))))
    write_vps(int(terrain), os.environ.get("SD_FOGFALL", "1") == "1")
    diag = [x.split(":", 1) for x in os.environ.get("SD_DIAG", "asis:").split("|")]
    sd = os.path.join(d.MAINTT, "screenshots")
    shutil.rmtree(sd, ignore_errors=True)
    c = d.launch()
    with c:
        if not d.wait_log(r"Spawning Entities Done|Server: t1l1", 300):
            raise RuntimeError("map never loaded")
        time.sleep(8)
        d.log("joined:", d.join())
        pre = [x for x in os.environ.get("SD_PRE", "").split(";") if x]
        d.step(["set thereisnomonkey 1", "set cheats 1"] + pre + ["vid_restart"], timeout=120)
        time.sleep(25)
        start = len(d.read_log())
        for _ in range(20):
            d.rcon("popmenu 0"); d.rcon("+attackprimary"); time.sleep(0.3); d.rcon("-attackprimary"); time.sleep(2.0)
            m = re.search(r"location: (\S+) (\S+) (\S+)", d.rcon("coord"))
            if m and float(m.group(3)) > 5000:
                break
        if not d.wait_log(r"starting fogging changes", 420, start):
            raise RuntimeError("never reached the fall")
        time.sleep(46)
        d.step(["dog 1", "notarget 1", "cg_draw2d 0", "wait 500"], timeout=60)
        for i, (name, z, p, yaw) in enumerate(vps()):
            d.step(["testthread sdtest/sd_dvp%d.scr main" % i, "wait 2500"], timeout=60)
            for dn, cmds in diag:
                on_s, _, off_s = cmds.partition(">")
                on = [x for x in on_s.split(";") if x]
                off = [x for x in off_s.split(";") if x]
                d.step(on + ["wait 900", "screenshot sdg_%s_%s" % (name, dn), "wait 300"] + off + ["wait 300"], timeout=60)
        time.sleep(2)
    for f in sorted(glob.glob(os.path.join(sd, "sdg_*.*"))):
        shutil.move(f, os.path.join(out, os.path.basename(f)))
    shutil.copyfile(d.LOG, os.path.join(out, "qconsole.log"))
    d.log("files:", sorted(os.listdir(out)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
