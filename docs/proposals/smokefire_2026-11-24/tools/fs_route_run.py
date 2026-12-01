"""fs_route_run.py - the 6b FIRE SPREAD ROUTE CHECK (PLAN.md 6b "Route safety"): the maptest Phase 2 patrol
(coop_maptest 2) over every campaign map with living fire forced on (coop_fireSpread <mode>, default 2 = visual +
damage + badplaces) and the route seeder (coop_fireSpreadTest 1: fires kept burning along each map's pathnode routes).

    python fs_route_run.py <tag> [--mode 2] [--chunk 4] [--from m1l1] [--maps a,b,c]

A private listen client (G:/mohaa-fsroute: own home, GOG tree as read-only basepath with the deployed release paks,
engine binaries from FS_BIN = the shipped release engine build) + the staged test pak (fs_testpak.py, FS_BASEPAK =
the deployed code pak). The patrol advances itself (maptest.scr list); the runner holds the 1920x1080 test screen
(H:/hzm_work/screen_slot.py) for one CHUNK of maps at a time (a hold is capped at 15 min), kills the client after the
chunk's last MAPTEST2_ADVANCE, and starts the next chunk at its first map. Omaha (m3l1a / b) is skipped: fire never
spreads there. Logs: H:/hzm_work/smokefire/runs/<tag>/<first map>.log; report: fs_route_report.py <tag>.
Never touches G:/mohaa-gl2, %APPDATA% or the GOG folder (read only).
"""
import os, re, shutil, subprocess, sys, time
sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import harness_window as hw  # noqa: E402

ARGS = sys.argv[1:]
tag = ARGS[0]


def opt(name, dflt):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else dflt


MODE = opt("--mode", "2")
CHUNK = int(opt("--chunk", "3"))
GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
CLIENT = r"G:\mohaa-fsroute"
SEED = r"G:\mohaa-engrave"
HOME = os.path.join(CLIENT, "home")
MAINTT = os.path.join(HOME, "maintt")
LOG = os.path.join(MAINTT, "qconsole.log")
OUT = os.path.join(r"H:\hzm_work\smokefire\runs", tag)
BIN = os.environ.get("FS_BIN", r"H:\hzm_work\rel93-eng\.cmake")
PAK = os.environ.get("FS_PAK", r"H:\hzm_work\smokefire\paks\fsroute\zzzzzzzzzzzzzz_fs_test.pk3")
BINS = {"openmohaa.exe": r"Release\openmohaa.exe", "cgame.dll": r"code\client\cgame\Release\cgame.dll",
        "game.dll": r"code\server\fgame\Release\game.dll",
        "renderer_opengl1.dll": r"code\renderercommon\renderergl1\Release\renderer_opengl1.dll",
        "renderer_opengl2.dll": r"code\renderercommon\renderergl2\Release\renderer_opengl2.dll"}
SLOT = r"H:\hzm_work\screen_slot.py"
AGENT = "fsroute"
W, H = 1280, 720
LIST = re.findall(r'local\.m\[\d+\]\s*=\s*"(\w+)"',
                  open(r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod\coop_mod\maptest.scr", encoding="latin-1").read())
SKIP = {"m3l1a", "m3l1b"}
# --disc: the own-disc missions (not in the maptest list): no patrol, the player held at spawn, fires seeded on the
# actors' origins for DWELL s; their converted paks (FS_EXTRA, ';'-separated) go into the client home with the test pak
DISC = "--disc" in ARGS
DWELL = int(opt("--dwell", "180"))
EXTRA = [p for p in os.environ.get("FS_EXTRA", "").split(";") if p]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def chunks():
    maps = opt("--maps", "")
    if maps:
        want = maps.split(",")
    else:
        want = [m for m in LIST if m not in SKIP]
        f = opt("--from", "")
        if f:
            want = want[want.index(f):]
    if DISC:
        return [[m] for m in want]
    out, cur = [], []
    for m in want:
        # a chunk is a CONSECUTIVE run of the maptest list (the patrol advances to the list's next map itself)
        if cur and (len(cur) >= CHUNK or LIST.index(m) != LIST.index(cur[-1]) + 1):
            out.append(cur)
            cur = []
        cur.append(m)
    if cur:
        out.append(cur)
    return out


def setup():
    os.makedirs(os.path.join(MAINTT, "configs"), exist_ok=True)
    for fn in ("OpenAL64.dll", "SDL2.dll", "libcurl.dll"):
        if not os.path.exists(os.path.join(CLIENT, fn)):
            shutil.copy2(os.path.join(SEED, fn), os.path.join(CLIENT, fn))
    for dst, src in BINS.items():
        shutil.copy2(os.path.join(BIN, src), os.path.join(CLIENT, dst))
    keep = {os.path.basename(p): os.path.getsize(p) for p in EXTRA}
    for fn in os.listdir(MAINTT):
        if fn in keep and os.path.getsize(os.path.join(MAINTT, fn)) == keep[fn]:
            continue
        if fn.lower().endswith(".pk3") or fn.lower().endswith(".pid") or fn == "whatsnew_pending.cfg":
            os.remove(os.path.join(MAINTT, fn))
    shutil.copy2(PAK, os.path.join(MAINTT, os.path.basename(PAK)))
    for p in EXTRA:
        if not os.path.exists(os.path.join(MAINTT, os.path.basename(p))):
            shutil.copy2(p, os.path.join(MAINTT, os.path.basename(p)))
    shutil.copyfile(os.path.join(SEED, "pristine", "omconfig_fresh.cfg"), os.path.join(MAINTT, "configs", "omconfig.cfg"))


def script(first, minutes):
    L = ["wait 12000", "set thereisnomonkey 1", "set cheats 1"]
    src = open(r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod\coop_mod\start_server.cfg", encoding="latin-1").read().splitlines()
    for ln in src:
        s = ln.split("//")[0].strip()
        if s and not s.lower().startswith("ui_startdmmap"):
            L.append(s)
    L += ["set dedicated 0", "set sv_maxclients 4", "set g_gametype 2", 'set g_gametypestring "Team-Match"',
          "set fraglimit 0", "set timelimit 0", "set g_teamdamage 0", "set sv_maplist " + first, "set cheats 1",
          "set coop_dev 1", "set developer 1", "set g_scriptcheck 0", "set coop_dbno 0",
          "set coop_maptest %s" % ("0" if DISC else "2"), "set coop_maptest_dwell 300", "set coop_maptest_waypoints 20", "set coop_maptest_dwell_wpt 3", "set coop_maptest_observe " + opt("--observe", "100"),
          "set coop_fireSpread " + MODE, "set coop_fireSpreadTest %s" % ("0" if "--notest" in ARGS else "1"), "set coop_fireSpreadMax 10",
          "set coop_fireSpreadTotal 120", "set coop_fireSpreadDisc 1",
          "set coop_tinnitusBaseVol 0", "set coop_tinnitusMuffle 0", "set coop_woundMuffleVol 0", "set ui_gmbox 0",
          "seta coop_hardcore 0"] + [x for x in os.environ.get("FS_SETS", "").split(";") if x] + ["wait", "map " + first]
    # spawn pokes for the whole hold: the patrol's death test and every map change need a click; a join / respawn
    # poke on a living player is harmless (one rifle shot)
    for _ in range(int(minutes * 60 / 6)):
        L += ["wait 6000", "popmenu 0", "finishloadingscreen", "join_team allies", "primarydmweapon rifle",
              "+attackprimary", "wait 30", "-attackprimary"]
    L.append("quit")
    return L


def acquire(what):
    subprocess.run([sys.executable, "-I", SLOT, "acquire", AGENT, "15", what], check=True)


def release():
    subprocess.run([sys.executable, "-I", SLOT, "release", AGENT])


def run_chunk(maps):
    setup()
    if os.path.exists(LOG):
        os.remove(LOG)
    late_args = [os.path.join(CLIENT, "openmohaa.exe"), "+set", "com_target_game", "2", "+set", "fs_basepath", GOG,
                 "+set", "fs_homepath", HOME, "+set", "cl_renderer", "opengl2", "+set", "r_mode", "-1",
                 "+set", "r_customwidth", str(W), "+set", "r_customheight", str(H), "+set", "r_fullscreen", "0",
                 "+set", "cl_memorial", "0", "+set", "logfile", "2", "+set", "com_maxfps", "60", "+set", "in_gamepad", "0",
                 "+set", "in_joystick", "0", "+set", "in_mouse", "0", "+set", "in_nograb", "1", "+set", "s_volume", "0",
                 "+set", "s_musicvolume", "0", "+set", "coop_tinnitusBaseVol", "0", "+set", "net_port", "12991",
                 "+exec", "fs_route.cfg"]
    mon = hw.test_display()
    wd = hw.sdl_display_index(mon) if hw.supports_window_cvars(CLIENT) else None
    args, late = hw.apply_policy(late_args, width=W, height=H, display=mon, window_display=wd)
    boot = ["set in_joystick 0", "set in_gamepad 0", "set in_mouse 0", "set in_nograb 1", "set s_volume 0",
            "set s_musicvolume 0", "set s_ambientvolume 0", "set coop_tinnitusBaseVol 0", "set developer 1"]
    budget = 6.5
    open(os.path.join(MAINTT, "fs_route.cfg"), "w", newline="\n").write("\n".join(late + boot + script(maps[0], budget)) + "\n")
    last = maps[-1]
    cl = hw.launch_background(args[0], args[1:], CLIENT, policy=False, log=log, display=mon)
    t0 = time.time()
    why = "timeout"
    t0_disc = [None]
    try:
        while time.time() - t0 < budget * 60:
            if cl.watcher.violations:
                why = "violation %s" % cl.watcher.violations[:2]
                break
            if cl.proc.poll() is not None:
                why = "client exited %s" % cl.proc.returncode
                break
            if os.path.exists(LOG):
                t = open(LOG, encoding="latin-1", errors="replace").read()
                if DISC:
                    m0 = re.search(r"FIRESPREAD test %s" % last, t)
                    if m0 and t0_disc[0] is None:
                        t0_disc[0] = time.time()
                    if t0_disc[0] is not None and time.time() - t0_disc[0] > DWELL:
                        why = "disc dwell done"
                        break
                elif re.search(r"MAPTEST2_ADVANCE %s " % last, t) or "MAPTEST_COMPLETE" in t or "MAPTEST_PHASE_END" in t:
                    why = "chunk done"
                    time.sleep(3)
                    break
            time.sleep(5)
    finally:
        if cl.proc.poll() is None:
            cl.proc.kill()
        cl.close()
    os.makedirs(OUT, exist_ok=True)
    if os.path.exists(LOG):
        shutil.copyfile(LOG, os.path.join(OUT, "%s.log" % maps[0]))
    log("chunk", ",".join(maps), "->", why, "%ds" % (time.time() - t0))
    return why


if __name__ == "__main__":
    for ch in chunks():
        acquire("fire-spread route check %s..%s (1 client 1920x1080, muted, ~14 min)" % (ch[0], ch[-1]))
        try:
            # one launch per map: the patrol's own `stuffsrv map <next>` never fired from this listen client (smoke1:
            # MAPTEST2_ADVANCE m5l2b, then the map stayed up), so the runner changes maps itself
            for m in ch:
                run_chunk([m])
        finally:
            release()
        time.sleep(20)
    log("ALL DONE")
