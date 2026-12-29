#!/usr/bin/env python3
"""byoclient - one private background test client for the own-disc map audits (Frontline / European Assault).
Our code. Nothing from a disc is in here; screenshots and logs it writes are LOCAL ONLY (never committed).

Client folder (default G:\\mohaa-flpolish, override BYO_CLIENT): byte copies of the engine build, basepath = the GOG
tree read-only, home inside the folder (harness_guard classifies it HARNESS). Started ONLY through
harness_window.launch_background: test display picked by resolution (BYO_TEST_RES, default 1920x1080 = the second
screen, because the user plays on the ultrawide), never focused, cursor / capture / audio guard ENFORCED, job object,
muted, in_mouse 0 / in_nograb 1 / in_gamepad 0 / in_joystick 0. Cheats and every latched cvar go on the command line.
Input = rcon `exec` of a step cfg (no key injection, no pad). Only the PID this module started is ever stopped.

    with Client(map="coop_fl_1_1", sets=[("coop_fltest", "0")]) as c:
        c.wait(r"Spawning Entities Done", 300); c.join()
        c.step(["noclip", "tele 0 0 0", "screenshot x"]); c.grab("x", outdir)
"""
import os
import re
import shutil
import socket
import sys
import time

TOOLS = r"C:\mohaa-coop-dev\docs\tools"
sys.path.insert(0, TOOLS)
import harness_guard as hg      # noqa: E402
import harness_window as hw     # noqa: E402

GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
MAGIC = b"\xff\xff\xff\xff"
QUIET = ["set s_volume 0", "set s_musicvolume 0", "set s_ambientvolume 0", "set in_gamepad 0", "set in_joystick 0",
         "set in_mouse 0", "set in_nograb 1", "set com_maxfps 60", "set con_notifytime -1", "set coop_joinCard 0",
         # player.scr stufftexts s_volume <coop_tinnitusBaseVol> on every spawn (bug-10805): keep all of these at 0
         "set coop_tinnitusBaseVol 0", "set coop_tinnitusMuffle 0", "set coop_woundMuffleVol 0"]


# 2026-12-23: a code pak replaced under a running server made its log grow to 38 GB, and text() took all of the PC's memory
LOG_PART = 50 << 20     # a log over twice this is read as its first and last part
LOG_STOP = 200 << 20    # a log over this ends the run


def log_size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def read_log(path, start=None):
    """the log as text (latin-1: one byte, one character). Over 2 * LOG_PART: its first and last LOG_PART; with start,
    what follows byte start, at most the last LOG_PART"""
    try:
        with open(path, "rb") as f:
            size = os.fstat(f.fileno()).st_size
            if size <= 2 * LOG_PART:
                return f.read(2 * LOG_PART).decode("latin-1")[start or 0:]
            if start is not None:
                f.seek(max(start, size - LOG_PART))
                return f.read(LOG_PART).decode("latin-1")
            head = f.read(LOG_PART)
            f.seek(size - LOG_PART)
            return (head + b"\n[byoclient: %d MB left out]\n" % ((size - 2 * LOG_PART) >> 20) + f.read(LOG_PART)).decode("latin-1")
    except OSError:
        return ""


def search_log(path, rx, start=0):
    """rx.search from start on; the match counts from the log's first byte (drawaudit cuts text() with it) while it is read whole"""
    if log_size(path) <= 2 * LOG_PART:
        return rx.search(read_log(path), start)
    return rx.search(read_log(path, start))


def log_guard(path, proc):
    """ends proc (a process this module started) when its log passes LOG_STOP; the next check / wait raises"""
    size = log_size(path)
    if size > LOG_STOP and proc is not None and proc.poll() is None:
        print("byoclient: LOG TOO BIG, %d MB: %s - run ended" % (size >> 20, path), flush=True)
        proc.kill()
        proc.wait(10)


def side_ports(port):
    """[2026-12-28] the public servers of this PC run on 12203-12214. The IPv6 and the server list socket take 12203 by themselves when
    nothing is set, so every test process gets its own for all three, and none may lie below 13000."""
    if port < 13000:
        raise RuntimeError("test port %d: below 13000 is for the public servers" % port)
    return [("net_port6", str(port + 20000)), ("net_gamespy_port", str(port + 30000))]


class GuardTrip(RuntimeError):
    pass


class Client:
    def __init__(self, map, sets=(), folder=None, port=13391, rconpw="byoaudit", coop=True, w=960, h=540,
                 renderer="opengl2", cfg=(), name="auditor", connect=None, home=None):
        self.folder = folder or os.environ.get("BYO_CLIENT", r"G:\mohaa-flpolish")
        self.home = home or os.path.join(self.folder, "home")
        self.connect = connect
        self.maintt = os.path.join(self.home, "maintt")
        self.log = os.path.join(self.maintt, "qconsole.log")
        self.map, self.sets, self.port, self.pw, self.coop = map, list(sets), port, rconpw, coop
        self.w, self.h, self.renderer, self.cfg, self.name = w, h, renderer, list(cfg), name
        self.c = None
        self.n = 0

    # ---------------------------------------------------------------- launch
    def __enter__(self):
        # [user 2026-11-15] "use my primary display for testing": always the primary display
        res = os.environ.get("BYO_TEST_RES") or "auto"  # user 2026-11-15: primary, or the small monitor while the user plays Anno 117
        os.environ["HZM_TEST_RES"] = res
        os.makedirs(self.maintt, exist_ok=True)
        if os.environ.get("HZM_EMPTY_PROFILE") == "1":
            # [coordinator 2026-12-24, bug-14058] every client test runs once as a new player: no progress, no settings
            import shutil
            for d in ("coop_mod", "coop_freeze", "hzm_preload", "configs"):
                shutil.rmtree(os.path.join(self.maintt, d), ignore_errors=True)
        for fn in os.listdir(self.maintt):
            if fn.lower().endswith(".pid") or fn == "qconsole.log":
                for k in range(20):         # the server before this one may still hold its log for a moment
                    try:
                        os.remove(os.path.join(self.maintt, fn))
                        break
                    except PermissionError:
                        if k == 19:
                            raise
                        time.sleep(1)
        # bug-12190: since bug-11702 a client binds an ephemeral port unless it hosts a multiplayer map; the draw
        # client runs a single-player listen map, so without net_clientEphemeral 0 nothing listens on net_port for rcon
        base = [("com_target_game", "2"), ("fs_basepath", GOG), ("fs_homepath", self.home),
                ("cl_renderer", self.renderer), ("r_mode", "-1"), ("r_customwidth", str(self.w)),
                ("r_customheight", str(self.h)), ("r_fullscreen", "0"), ("developer", "1"), ("logfile", "2"),
                *side_ports(self.port), ("net_port", str(self.port)), ("net_clientEphemeral", "0"), ("net_ip", "127.0.0.1"), ("in_gamepad", "0"), ("in_joystick", "0"),
                ("in_mouse", "0"), ("in_nograb", "1"), ("s_volume", "0"), ("name", self.name),
                ("cheats", "1"), ("thereisnomonkey", "1")] + self.sets
        args = [os.path.join(self.folder, "openmohaa.exe")]
        for k, v in base:
            args += ["+set", k, v]
        if self.connect:
            args += ["+exec", "byoaudit_on.cfg", "+connect", self.connect]
        elif self.coop:
            args += ["+set", "g_gametype", "2", "+exec", "byoaudit_on.cfg", "+set", "ui_dmmap", self.map,
                     "+exec", "coop_mod/start_server.cfg"]
        else:
            args += ["+set", "g_gametype", "0", "+exec", "byoaudit_on.cfg", "+map", self.map]
        d = hw.test_display()
        args, late = hw.apply_policy(args, width=self.w, height=self.h, display=d)
        on = QUIET + ([JOIN_BIND, USE_BIND, FIRE_BIND] if self.connect else []) + ["set rconPassword %s" % self.pw, "set sv_maxbots 0", "set sv_numbots 0", "set coop_dev 1",
                      "set g_teamswitchdelay 0"] + self.cfg + late
        open(os.path.join(self.maintt, "byoaudit_on.cfg"), "w", newline="\n").write("\n".join(on) + "\n")
        self.c = hw.launch_background(args[0], args[1:], self.folder, policy=False, display=d, below_normal=True,
                                      watch_audio=True, log=lambda *a: None)
        self.c.__enter__()
        return self

    def __exit__(self, *exc):
        try:
            if self.c is not None:
                self.c.__exit__(*exc)
        finally:
            self.c = None
        return False

    # ---------------------------------------------------------------- io
    def text(self):
        log_guard(self.log, self.c.proc if self.c is not None else None)
        return read_log(self.log)

    def check(self):
        v = getattr(getattr(self.c, "watcher", None), "violations", None)
        if v:
            raise GuardTrip(repr(v[:3]))
        if self.c is not None and self.c.proc.poll() is not None:
            raise RuntimeError("client exited")

    def wait(self, pat, timeout, start=0):
        rx = re.compile(pat)
        t = time.time()
        while time.time() - t < timeout:
            self.check()
            log_guard(self.log, self.c.proc if self.c is not None else None)
            m = search_log(self.log, rx, start)
            if m:
                return m
            time.sleep(1.0)
        return None

    def rcon(self, cmd, timeout=1.5):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(timeout)
        try:
            s.sendto(MAGIC + b"\x02rcon " + self.pw.encode() + b" " + cmd.encode(), ("127.0.0.1", self.port))
            try:
                return s.recvfrom(16384)[0][4:].decode("latin-1")
            except (socket.timeout, ConnectionResetError):     # no answer (yet); the callers repeat and give up by themselves
                return ""
        finally:
            s.close()

    def step(self, lines, timeout=240):
        """exec a cfg of console lines on the server/client and wait for its end marker"""
        self.n += 1
        mk = "BYOSTEP_%d_done" % self.n
        open(os.path.join(self.maintt, "byostep.cfg"), "w", newline="\n").write(
            "\n".join(["set s_volume 0", "set s_musicvolume 0"] + list(lines) + ["set s_volume 0", "echo " + mk]) + "\n")
        start = log_size(self.log)
        self.rcon("exec byostep.cfg")
        if not self.wait(re.escape(mk), timeout, max(0, start - 10)):
            raise RuntimeError("step timed out: %s" % lines[:3])

    def join(self, team="allies"):
        start = log_size(self.log)
        for _ in range(5):
            self.step(["popmenu 0", "wait 10", "primarydmweapon rifle", "wait 5", "join_team " + team, "wait 20",
                       "popmenu 0", "wait 40", "popmenu 0", "wait 20"])
            if self.wait(r"has joined the|joined the (Allies|Axis)", 20, start):
                return True
        return False

    def grab(self, name, outdir):
        """move screenshots/<name>.(jpg|tga) to outdir (LOCAL ONLY)"""
        os.makedirs(outdir, exist_ok=True)
        time.sleep(1.0)
        for ext in (".jpg", ".tga"):
            src = os.path.join(self.maintt, "screenshots", name + ext)
            if os.path.exists(src):
                dst = os.path.join(outdir, name + ext)
                shutil.move(src, dst)
                return dst
        return None

    def keep_log(self, path):
        if log_size(self.log) > 2 * LOG_PART:
            open(path, "w", encoding="latin-1", newline="").write(read_log(self.log))
        else:
            shutil.copyfile(self.log, path)


def user_playing():
    return hg.user_game_running_raw() if hasattr(hg, "user_game_running_raw") else hg.user_game_running()


class Server:
    """a private DEDICATED server (cheats really on - a listen host's ui_startdmmap runs 'set cheats 0'), no window
    (harness_window.popen_kwargs: CREATE_NO_WINDOW, below-normal priority). Home = <folder>/srvhome."""

    def __init__(self, map, sets=(), folder=None, port=13391, rconpw="byoaudit", cfg=()):
        import subprocess
        self.subprocess = subprocess
        self.folder = folder or os.environ.get("BYO_CLIENT", r"G:\mohaa-flpolish")
        self.home = os.path.join(self.folder, "srvhome")
        self.maintt = os.path.join(self.home, "maintt")
        self.log = os.path.join(self.maintt, "qconsole.log")
        self.map, self.sets, self.port, self.pw, self.cfg = map, list(sets), port, rconpw, list(cfg)
        self.p = None

    def __enter__(self):
        os.makedirs(self.maintt, exist_ok=True)
        for fn in os.listdir(self.maintt):
            if fn.lower().endswith(".pid") or fn == "qconsole.log":
                for k in range(20):         # the server before this one may still hold its log for a moment
                    try:
                        os.remove(os.path.join(self.maintt, fn))
                        break
                    except PermissionError:
                        if k == 19:
                            raise
                        time.sleep(1)
        open(os.path.join(self.maintt, "byoaudit_srv.cfg"), "w", newline="\n").write("\n".join(
            ["set coop_tinnitusBaseVol 0", "set coop_tinnitusMuffle 0", "set coop_woundMuffleVol 0", "set developer 1",
             "set thereisnomonkey 1", "set cheats 1", "set g_inactivekick 0", "set g_inactivespectate 0"]
            + ['set %s "%s"' % (k, v) for k, v in self.sets] + self.cfg) + "\n")
        args = [os.path.join(self.folder, "omohaaded.exe"), "+set", "com_target_game", "2", "+set", "fs_basepath", GOG,
                "+set", "fs_homepath", self.home, "+set", "dedicated", "1", "+set", "net_port", str(self.port),
                *(x for k, v in side_ports(self.port) for x in ("+set", k, v)),
                "+set", "net_ip", "127.0.0.1", "+set", "sv_maxclients", "4", "+set", "g_gametype", "2",
                "+set", "logfile", "2", "+set", "developer", "1", "+set", "cheats", "1", "+set", "thereisnomonkey", "1",
                "+set", "coop_joinCard", "0", "+set", "g_teamswitchdelay", "0", "+set", "rconpassword", self.pw,
                "+set", "sv_timeout", "400",   # a loaded PC: a client needed over 2 minutes and was dropped before he joined
                "+set", "g_inactivekick", "0", "+set", "g_inactivespectate", "0"]   # a parked audit player is not idle
        # [fl110 2026-12-22 bug-13819] the run's own sets go in byoaudit_srv.cfg, not on the command line: the engine keeps
        # only 32 '+' commands (MAX_CONSOLE_LINES) and dropped +exec / +map past them - the server then idled with no map
        args += ["+exec", "byoaudit_srv.cfg", "+map", self.map]
        self.p = self.subprocess.Popen(args, **hw.popen_kwargs())
        return self

    def __exit__(self, *exc):
        if self.p is not None and self.p.poll() is None:
            self.p.kill()        # only the PID this object started
        self.p = None
        return False

    def text(self):
        log_guard(self.log, self.p)
        return read_log(self.log)

    def wait(self, pat, timeout, start=0, clients=()):
        rx = re.compile(pat)
        t = time.time()
        while time.time() - t < timeout:
            for c in clients:
                c.check()
            if self.p.poll() is not None:
                raise RuntimeError("server exited")
            log_guard(self.log, self.p)
            m = search_log(self.log, rx, start)
            if m:
                return m
            time.sleep(1.0)
        return None

    def rcon(self, cmd, timeout=1.5):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(timeout)
        try:
            s.sendto(MAGIC + b"\x02rcon " + self.pw.encode() + b" " + cmd.encode(), ("127.0.0.1", self.port))
            try:
                return s.recvfrom(16384)[0][4:].decode("latin-1")
            except (socket.timeout, ConnectionResetError):     # no answer (yet); the callers repeat and give up by themselves
                return ""
        finally:
            s.close()


VK_F10 = 0x79
USE_BIND = 'bind F10 "+use"'      # a test route's use press: a joined client has no rcon, the key is the way in
JOIN_BIND = ('bind F9 "popmenu 0; wait 10; primarydmweapon rifle; wait 5; join_team allies; wait 30; popmenu 0; '
             'wait 30; popmenu 0"')
VK_F9 = 0x78
VK_F8 = 0x77
FIRE_BIND = 'bind F8 "+attackprimary"'      # a dead player comes back when he presses fire (Player::ClientThink), like anyone


def is_dead(text, name):
    """the server log's last word on this client: his obituary, with no new kit after it"""
    d = [m.start() for m in re.finditer(r"\} " + re.escape(name) + r"(?: ,\S+)* (?!has )\w", text)]
    k = max(text.rfind("KITGIVE player=" + name), text.rfind("REISSUE called player=" + name))
    return bool(d) and k >= 0 and d[-1] > k     # never had a kit = never joined, not dead


def join_client(srv, c, name, timeout=300):
    """press F9 in OUR client window (post_key to the test HWND only) until the server log shows the player joined"""
    t = time.time()
    while time.time() - t < timeout:
        s = srv.text()
        if re.search(re.escape(name) + r"(?: ,\S+)? has joined the (Allies|American)", s, re.I):
            # joined is not spawned: on a fresh server the rifle is still banned at the first F9, so the first client
            # joined the team without a weapon and stayed a spectator (2026-12-13: one of the two walkers, all walk
            # long). The mod prints PLAYER HIT BACKUP SPAWN every frame for such a player; F9 again picks the weapon
            # [bug-13966] and a client that joined in its very first frame printed no BACKUP SPAWN at all and stood there
            # without a kit for the whole walk: only the mod's own KITGIVE line proves he was deployed
            for _ in range(15):
                time.sleep(2)
                if re.search(r"KITGIVE player=" + re.escape(name) + r"\b", srv.text()):
                    return True
                c.c.post_key(VK_F9)
                time.sleep(2)
            raise RuntimeError("join_client: %s joined the team but never spawned" % name)
        if ("CS_ACTIVE for " + name) in s or "entered the battle" in s:
            c.c.post_key(VK_F9)
        c.check()
        time.sleep(5)
    raise RuntimeError("join_client: %s never joined within %d s - the walk did not start" % (name, timeout))
