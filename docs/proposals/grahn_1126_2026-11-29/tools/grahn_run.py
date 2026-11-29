"""grahn_run.py - bug-11695 (sandbag), bug-11696 (m5l3 artillery after a down), bug-11697 (hidden HUD hint) on a PRIVATE
listen-server client, m5l3. Derived from docs/proposals/smokefire_2026-11-24/tools/sf_run.py (the coop start with cheats).

    python grahn_run.py <tag> [cgame.dll]

Client G:/mohaa-grahn1126: the SHIPPED v1.10.92 binaries copied (read only) from G:/mohaa-gl2, the GOG tree as a read-only
basepath, its own home. Overlay pak = the edited coop_mod files + global/grahn_t.scr. Launched only through
harness_window.launch_background (test display, muted, never focused). The CALLER holds the screen slot.
Output: H:/hzm_work/grahn1126/runs/<tag>/
"""
import os, shutil, sys, time, zipfile
sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import harness_window as hw  # noqa: E402

tag = sys.argv[1]
CGAME = sys.argv[2] if len(sys.argv) > 2 else None
W, H = 1280, 720
GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
LIVE = r"G:\mohaa-gl2"
SEED = r"G:\mohaa-engrave"
CLIENT = r"G:\mohaa-grahn1126"
HOME = os.path.join(CLIENT, "home")
MAINTT = os.path.join(HOME, "maintt")
LOG = os.path.join(MAINTT, "qconsole.log")
SHOTS = os.path.join(MAINTT, "screenshots")
OUT = os.path.join(r"H:\hzm_work\grahn1126\runs", tag)
MOD = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
HERE = os.path.dirname(os.path.abspath(__file__))
OVERLAY = ["coop_mod/cover.scr", "maps/m5l3.scr"]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def prep():
    os.makedirs(os.path.join(MAINTT, "configs"), exist_ok=True)
    for fn in ("openmohaa.exe", "game.dll", "cgame.dll", "renderer_opengl1.dll", "renderer_opengl2.dll", "OpenAL64.dll", "SDL2.dll"):
        shutil.copy2(os.path.join(LIVE, fn), os.path.join(CLIENT, fn))
    shutil.copy2(os.path.join(SEED, "libcurl.dll"), os.path.join(CLIENT, "libcurl.dll"))
    if CGAME:
        shutil.copy2(CGAME, os.path.join(CLIENT, "cgame.dll"))
    for fn in os.listdir(MAINTT):
        if fn.lower().endswith(".pk3") or fn.lower().endswith(".pid") or fn == "whatsnew_pending.cfg":
            os.remove(os.path.join(MAINTT, fn))
    pk = os.path.join(MAINTT, "zzzzzzzzzzzzzzzzzzzzzz_grahn_test.pk3")
    with zipfile.ZipFile(pk, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in OVERLAY:
            z.write(os.path.join(MOD, rel.replace("/", os.sep)), rel)
        z.write(os.path.join(HERE, "grahn_t.scr"), "global/grahn_t.scr")
    shutil.copyfile(os.path.join(SEED, "pristine", "omconfig_fresh.cfg"), os.path.join(MAINTT, "configs", "omconfig.cfg"))
    if os.path.exists(LOG):
        os.remove(LOG)
    shutil.rmtree(SHOTS, ignore_errors=True)
    os.makedirs(SHOTS, exist_ok=True)


def script():
    L = []
    c = L.append
    w = lambda ms: L.append("wait %d" % int(ms))  # noqa: E731  (cfg wait = milliseconds here, TRAPS T14)
    def T(lbl):
        parts = lbl.split(" ", 1)
        if len(parts) > 1:
            c("set grt_tag " + parts[1])
        c("testthread global/grahn_t.scr " + parts[0])
    shot = lambda n: (w(400), c("screenshotJPEG grt_%s" % n), w(400))  # noqa: E731
    w(15000)
    c("set thereisnomonkey 1"); c("set cheats 1")
    src = open(os.path.join(MOD, "coop_mod", "start_server.cfg"), encoding="latin-1").read().splitlines()
    for ln in src:
        s = ln.split("//")[0].strip()
        if s and not s.lower().startswith("ui_startdmmap"):
            c(s)
    for s in ["set dedicated 0", "set sv_maxclients 4", "set g_gametype 2", 'set g_gametypestring "Team-Match"',
              "set fraglimit 0", "set timelimit 0", "set g_teamdamage 0", "set sv_maplist m5l3", "set cheats 1",
              "set coop_dev 1", "set coop_dbno 1", "set bridge 1", "set coop_hardcore 0", "set debug 1", "set coop_tinnitusBaseVol 0",
              "set coop_tinnitusMuffle 0", "set coop_woundMuffleVol 0", "wait", "map m5l3"]:
        c(s)
    w(100000)
    for s in ["popmenu 0", "wait 20", "popmenu 0", "wait 20", "join_team allies", "wait 3000", "primarydmweapon rifle",
              "wait 20", "popmenu 0", "wait 20", "+attackprimary", "wait 10", "-attackprimary", "wait 30"]:
        c(s)
    w(12000)
    c("dog 1"); c("notarget"); w(500)
    if os.environ.get("GRT_MODE") == "wheel":
        # the wheel's Airstrike slice with the map's binoculars (no E press needed twice), then the commands both
        # cgame versions send, checked on the server
        c("set cl_wheelX 0"); c("set cl_wheelY 100")
        c("+coopwheel"); w(700); c("echo ^~^~^ GRT WHEELKEY"); w(1200); shot("wheel_mapbinos"); c("-coopwheel"); w(1500)
        c("useweaponclass rifle"); w(1500)
        c("use models/items/binoculars.tik"); w(2500); T("info cmd_mapbinos"); shot("cmd_mapbinos")
        c("toggleitem"); w(1500); c("useweaponclass rifle"); w(1500)
        T("grant_officer"); w(2000); c("useweaponclass rifle"); w(2000); T("info officer_granted")
        c("use models/items/binoculars.tik"); w(2500); T("info officer_oldcmd"); shot("cmd_officer_oldcmd")
        c("useweaponclass rifle"); w(2000)
        c('use "Bombing Run"'); w(2500); T("info officer_newcmd"); shot("cmd_officer_newcmd")
        c("echo ^~^~^ GRT done"); w(500); c("quit")
        return L
    T("info start"); shot("00_start")
    # ---- bug-11695 sandbag ----
    T("cov_old"); w(2600); c("+forward"); w(1500); c("-forward"); w(300); T("cov_moved old_walk"); w(600)
    T("cov_clear"); w(800)
    c("+movedown"); w(1400); c("-movedown"); w(1200); T("info prone"); w(400)
    T("cov_old"); w(2600)
    for _ in range(3):
        c("+moveup"); w(120); c("-moveup"); w(900)
    T("cov_moved old_standup"); w(300)
    T("cov_clear"); w(800); c("+moveup"); w(120); c("-moveup"); w(1500)
    c("+movedown"); w(1400); c("-movedown"); w(1200)
    T("cov_force"); w(1500)
    c("+moveup"); w(120); c("-moveup"); w(1500)
    T("cov_moved new_standup"); c("set cg_3rd_person 1"); shot("03_new_freed"); c("set cg_3rd_person 0")
    c("+forward"); w(1500); c("-forward"); w(300); T("cov_moved new_walk"); w(600)
    T("cov_clear"); w(1000)
    T("cov_actor"); w(2200); shot("04_refused")
    T("cov_actor_gone"); w(1500); c("set cg_3rd_person 1"); shot("05_placed_clear"); c("set cg_3rd_person 0")
    # ---- bug-11696 m5l3 artillery ----
    def volley(tagname, n=9):
        T("arty_reset"); T("arty_place"); w(1500)
        c("toggleitem"); w(2200)
        for i in range(1, n + 1):
            c("set grt_i %d" % i); T("arty_aim"); w(700)
            c("+attackprimary"); w(150); c("-attackprimary"); w(1100)
            T("arty_check %s" % tagname); w(300)
        shot("arty_" + tagname)
    c("set grt_vant right")
    T("arty_setup"); w(1200)
    volley("pre", 4)
    c("toggleitem"); w(1500)
    # the report's own spot, outside every vantage trigger: refused, with the reason on screen
    T("arty_off"); w(500); c("toggleitem"); w(2200); c("set grt_i 1"); T("arty_aim"); w(700)
    c("+attackprimary"); w(150); c("-attackprimary"); w(1500); T("arty_check offvantage"); w(200); shot("arty_offvantage")
    c("toggleitem"); w(1500)
    T("down"); w(3000); shot("06_downed"); T("revive"); w(4500)
    volley("revived", 4)
    c("toggleitem"); w(1500)
    # ---- the wheel's Airstrike slice (cgame): map binoculars, then the officer's Bombing Run ----
    def wheel(tagname):
        c("set cl_wheelX 0"); c("set cl_wheelY 100")
        c("+coopwheel"); w(700); c("echo ^~^~^ GRT WHEELKEY"); w(1200)
        shot("wheel_" + tagname)
        c("-coopwheel"); w(2500)
        T("info wheel_" + tagname); shot("wheel_" + tagname + "_after")
    wheel("mapbinos")
    c("toggleitem"); w(1500)
    T("grant_officer"); w(2500)
    wheel("officer")
    # ---- bug-11697 the hidden-HUD hint ----
    c("useweaponclass rifle"); w(1500)
    c("demo_hidehud"); w(1500); shot("10_hidden_hint")
    w(7000); shot("11_hidden_after")
    c("demo_hidehud"); w(1500); shot("12_back")
    c("echo ^~^~^ GRT done"); w(500); c("quit")
    return L


def main():
    prep()
    L = script()
    secs = sum(int(x.split()[1]) for x in L if x.startswith("wait ") and len(x.split()) > 1) / 1000.0
    with open(r"H:\hzm_work\display_queue.txt", "a") as q:
        q.write("%s grahn1126 %s m5l3 (1 client, 1920x1080 screen, %dx%d, muted, ~%d min)\n" % (
            time.strftime("%Y-%m-%d %H:%M"), tag, W, H, int(secs // 60) + 1))
    mon = hw.test_display()
    args = [os.path.join(CLIENT, "openmohaa.exe"), "+set", "com_target_game", "2", "+set", "fs_basepath", GOG,
            "+set", "fs_homepath", HOME, "+set", "cl_renderer", "opengl2", "+set", "r_mode", "-1",
            "+set", "r_customwidth", str(W), "+set", "r_customheight", str(H), "+set", "r_fullscreen", "0",
            "+set", "cl_memorial", "0", "+set", "logfile", "2", "+set", "com_maxfps", "60", "+set", "in_gamepad", "0",
            "+set", "in_joystick", "0", "+set", "in_mouse", "0", "+set", "in_nograb", "1", "+set", "s_volume", "0",
            "+set", "s_musicvolume", "0", "+set", "coop_tinnitusBaseVol", "0", "+set", "net_port", "12991",
            "+exec", "grt_run.cfg"]
    wd = hw.sdl_display_index(mon) if hw.supports_window_cvars(CLIENT) else None
    args, late = hw.apply_policy(args, width=W, height=H, display=mon, window_display=wd)
    boot = ["set in_joystick 0", "set in_gamepad 0", "set in_mouse 0", "set in_nograb 1", "set s_volume 0",
            "set s_musicvolume 0", "set s_ambientvolume 0", "set coop_tinnitusBaseVol 0", "set developer 1",
            "set coop_proneWhy 1"]
    open(os.path.join(MAINTT, "grt_run.cfg"), "w", newline="\n").write("\n".join(late + boot + L) + "\n")
    log("launch, script ~%d s" % secs)
    cl = hw.launch_background(args[0], args[1:], CLIENT, policy=False, log=log, display=mon)
    t0 = time.time()
    keyed = 0
    try:
        while time.time() - t0 < secs + 150:
            try:
                txt = open(LOG, "rb").read().decode("latin-1")
                k = txt.count("GRT WHEELKEY")
                while keyed < k:
                    cl.post_key(0x45)
                    keyed += 1
                    log("posted E for the wheel page", keyed)
            except OSError:
                pass
            if cl.watcher.violations:
                log("VIOLATION", cl.watcher.violations[:3])
                break
            if cl.proc.poll() is not None:
                break
            time.sleep(1)
    finally:
        if cl.proc.poll() is None:
            cl.proc.kill()
        cl.close()
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    for fn in sorted(os.listdir(SHOTS)):
        shutil.move(os.path.join(SHOTS, fn), os.path.join(OUT, fn))
    if os.path.exists(LOG):
        shutil.copyfile(LOG, os.path.join(OUT, "qconsole.log"))
    log("done", OUT, int(time.time() - t0), "s")


main()
