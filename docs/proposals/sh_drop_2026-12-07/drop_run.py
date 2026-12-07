#!/usr/bin/env python3
"""sh_drop capture harness: t1l1 (Spearhead night drop) parachute fall, stills + frame burst for a GIF.

Private client G:\\mohaa-shdrop (byte copies of the LIVE G:\\mohaa-gl2 exe/DLLs, read only), basepath = G:\\mohaa-gl2
READ ONLY (its main/mainta/maintt = the user's real pack stack), own home G:\\mohaa-shdrop\\home seeded with a copy of
the user's omconfig.cfg/autoexec.cfg (in_gamepad 0 in the copy). Optional overlay pk3s are copied into the home.
Launched only through harness_window.launch_background (test screen, never focused, muted, guard + job object).
Only the PID this script starts is ever stopped. Modelled on docs/tools/ea/flharness.py.

  python drop_run.py <tag> [overlay.pk3 ...]     -> H:\\hzm_work\\sh_drop\\shots\\<tag>\\
"""
import os, re, shutil, socket, sys, time, glob

sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import harness_guard as hg      # noqa: E402
import harness_window as hw     # noqa: E402

CLIENT = r"G:\mohaa-shdrop"
BASE = r"G:\mohaa-gl2"          # read only
EXE = os.path.join(CLIENT, "openmohaa.exe")
HOME = os.path.join(CLIENT, "home")
MAINTT = os.path.join(HOME, "maintt")
LOG = os.path.join(MAINTT, "qconsole.log")
OWNER = "unregistered:mohaa-shdrop"
PORT = 12781
RCONPW = "shdrop"
MAGIC = b"\xff\xff\xff\xff"
W, H = int(os.environ.get("SD_W", "1920")), int(os.environ.get("SD_H", "804"))   # the user's 3440x1440 aspect
OUT = r"H:\hzm_work\sh_drop\shots"
C = {"c": None}


def log(*a):
    print(*a, flush=True)


def rcon(cmd):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(1.5)
    try:
        s.sendto(MAGIC + b"\x02rcon " + RCONPW.encode() + b" " + cmd.encode(), ("127.0.0.1", PORT))
        try:
            return s.recvfrom(16384)[0][4:].decode("latin-1")
        except socket.timeout:
            return ""
    finally:
        s.close()


def read_log():
    try:
        return open(LOG, "rb").read().decode("latin-1")
    except OSError:
        return ""


def wait_log(pat, timeout, start=0):
    rx = re.compile(pat)
    t0 = time.time()
    while time.time() - t0 < timeout:
        c = C["c"]
        if c is not None and c.proc.poll() is not None:
            raise RuntimeError("client exited")
        if c is not None and c.watcher.violations:
            raise RuntimeError("window policy violation %s" % c.watcher.violations[:2])
        m = rx.search(read_log(), start)
        if m:
            return m
        time.sleep(0.25)
    return None


_N = {"n": 0}


def step(lines, timeout=240, wait=True):
    _N["n"] += 1
    mk = "SDSTEP_%d_done" % _N["n"]
    with open(os.path.join(MAINTT, "sdstep%d.cfg" % _N["n"]), "w", newline="\n") as f:
        f.write("\n".join(["set s_volume 0", "set s_musicvolume 0"] + lines + ["set s_volume 0", "echo %s" % mk]) + "\n")
    start = len(read_log())
    rcon("exec sdstep%d.cfg" % _N["n"])
    if wait and not wait_log(re.escape(mk), timeout, max(0, start - 10)):
        raise RuntimeError("step timed out: %s" % lines[:3])


def launch():
    for fn in os.listdir(MAINTT):
        if fn.lower().endswith(".pid"):
            os.remove(os.path.join(MAINTT, fn))
    if os.path.exists(LOG):
        os.remove(LOG)
    on = ["set rconPassword %s" % RCONPW, "set sv_maxbots 0", "set sv_numbots 0", "set com_maxfps 60",
          "set coop_joinCard 0", "set coop_dev 1", "set cheats 1", "set thereisnomonkey 1", "set g_teamswitchdelay 0", "set con_notifytime -1",
          "set s_volume 0", "set s_musicvolume 0", "set s_ambientvolume 0",
          "set coop_tinnitusBaseVol 0", "set coop_tinnitusMuffle 0",
          "set in_gamepad 0", "set in_joystick 0"] + [x.strip() for x in os.environ.get("SD_SETS", "").split(";") if x.strip()]
    sets = [("com_target_game", "2"), ("fs_basepath", BASE), ("fs_homepath", HOME), ("cl_renderer", "opengl2"),
            ("r_mode", "-1"), ("r_customwidth", str(W)), ("r_customheight", str(H)), ("r_fullscreen", "0"),
            ("developer", "1"), ("cheats", "1"), ("thereisnomonkey", "1"), ("logfile", "2"), ("net_port", str(PORT)), ("net_ip", "127.0.0.1"),
            ("s_volume", "0"), ("in_gamepad", "0"), ("in_joystick", "0")]
    args = [EXE]
    for k, v in sets:
        args += ["+set", k, v]
    args += ["+set", "g_gametype", "2", "+exec", "sd_on.cfg", "+set", "ui_dmmap", "t1l1", "+exec", "coop_mod/start_server.cfg"]
    d = hw.test_display()
    args, late = hw.apply_policy(args, width=W, height=H, display=d)
    on += late
    with open(os.path.join(MAINTT, "sd_on.cfg"), "w", newline="\n") as f:
        f.write("\n".join(on) + "\n")
    c = hw.launch_background(args[0], args[1:], CLIENT, policy=False, log=log, display=d)
    C["c"] = c
    log("client pid", c.proc.pid)
    return c


def join():
    start = len(read_log())
    for _ in range(4):
        step(["popmenu 0", "wait 10", "primarydmweapon rifle", "wait 5", "join_team allies", "wait 20",
              "popmenu 0", "wait 40", "popmenu 0", "wait 20", "+attackprimary", "wait 10", "-attackprimary"])
        if wait_log(r"has joined the (Allies|Axis|Free)|joined the", 20, start):
            return True
    return False


def main(tag, overlays):
    out = os.path.join(OUT, tag)
    os.makedirs(out, exist_ok=True)
    for old in glob.glob(os.path.join(MAINTT, "zzzzzzzzzzzzzzzzzzzz_sdtest_*.pk3")):
        os.remove(old)
    for i, p in enumerate(overlays):
        shutil.copyfile(p, os.path.join(MAINTT, "zzzzzzzzzzzzzzzzzzzz_sdtest_%d_%s" % (i, os.path.basename(p))))
    sd = os.path.join(MAINTT, "screenshots")
    shutil.rmtree(sd, ignore_errors=True)
    c = launch()
    with c:
        if not wait_log(r"Spawning Entities Done|Server: t1l1", 300):
            raise RuntimeError("map never loaded")
        time.sleep(8)
        log("joined:", join())
        if os.environ.get("SD_PROBE") or os.environ.get("SD_BURST", "1") == "0":
            # TRAPS: ui_startdmmap latches cheats 0; set it, then vid_restart re-registers it (bug-10362)
            step(["set thereisnomonkey 1", "set cheats 1", "vid_restart"], timeout=120)
            time.sleep(25)
            log("cheats:", rcon("cheats"))
        start = len(read_log())
        # the coop spawn needs a second fire press after the join; the ride starts once player 1 is in the plane
        for _ in range(20):
            rcon("popmenu 0")
            rcon("+attackprimary")
            time.sleep(0.3)
            rcon("-attackprimary")
            time.sleep(2.0)
            m = re.search(r"location: (\S+) (\S+) (\S+)", rcon("coord"))
            if m and float(m.group(3)) > 5000:
                log("in the plane", m.group(0))
                break
        # the plane ride runs on its own; wait for the jump (falling gag prints this when PlayerFall starts)
        m = wait_log(r"starting fogging changes", 420, start)
        if not m:
            raise RuntimeError("never reached the fall")
        t0 = time.time()
        log("fall started")
        if os.environ.get("SD_BURST", "1") == "0":
            time.sleep(32)
            probe(c)
            return finish(c, out, sd)
        # 30 s fall: one frame every 0.5 s (cfg wait = ms here, bug-2995) -> 60 frames + the landing
        lines = []
        if os.environ.get("SD_TOGGLE"):
            # during the REAL fall: normal frame, then one layer off for one frame, then back (view moves slowly)
            tog = [tuple(x.split("|")) for x in os.environ["SD_TOGLIST"].split(";")] if os.environ.get("SD_TOGLIST") else [("terr", "r_drawterrain 0", "r_drawterrain 1"), ("sky", "r_fastsky 1", "r_fastsky 0"),
                   ("world", "r_drawworld 0", "r_drawworld 1"), ("ents", "r_drawentities 0", "r_drawentities 1"),
                   ("stat", "r_drawstaticmodels 0", "r_drawstaticmodels 1"), ("fog", "r_fog 0", "r_fog 1")]
            lines += ["wait %s" % os.environ.get("SD_TOGGLE_WAIT", "6000")]
            for k in range(int(os.environ.get("SD_TOGGLE_N", "3"))):
                for name, off, on in tog:
                    lines += ["screenshot sd_t%d_%s_0" % (k, name), "wait 60", off, "wait 120",
                              "screenshot sd_t%d_%s_1" % (k, name), "wait 60", on, "wait 700"]
        for k in range(0 if os.environ.get("SD_TOGGLE") else 62):
            lines += ["screenshot sd_%03d" % k, "wait 500"]
        step(lines, timeout=120)
        log("burst done after %.1fs" % (time.time() - t0))
        time.sleep(3)
        if os.environ.get("SD_PROBE"):
            probe(c)
        rep = c.report() if hasattr(c, "report") else None
        log("window report clean:", (rep or {}).get("clean"))
    finish(c, out, sd)


def finish(c, out, sd):
    for f in sorted(glob.glob(os.path.join(sd, "sd_*.*"))):
        shutil.move(f, os.path.join(out, os.path.basename(f)))
    shutil.copyfile(LOG, os.path.join(out, "qconsole.log"))
    log("frames:", len(glob.glob(os.path.join(out, "sd_*.*"))), "->", out)


def probe(c):
    """after the landing: fixed mid-fall view in the fall's render state, then one layer off per shot"""
    time.sleep(14)
    step(["dog 1", "notarget 1", "testthread sdtest/sd_probe.scr main", "wait 3000"], timeout=60)
    shots = [("a_asis", []), ("b_noterrain_cvar", ["r_drawterrain 0"]), ("c_noworld", ["r_drawterrain 1", "r_drawworld 0"]),
             ("d_noents", ["r_drawworld 1", "r_drawentities 0"]), ("e_nostatic", ["r_drawentities 1", "r_drawstaticmodels 0"]),
             ("f_noportal", ["r_drawstaticmodels 1", "r_fastsky 1"]), ("g_terrain_on", ["r_fastsky 0", "testthread sdtest/sd_probe.scr terr"])]
    for name, cmds in shots:
        step(cmds + ["wait 1500", "screenshot sd_p_%s" % name, "wait 300"], timeout=60)
    time.sleep(2)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
