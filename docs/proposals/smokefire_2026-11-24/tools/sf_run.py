"""sf_run.py - same-camera, same-timestamp stills (and GIF bursts) of smoke & fire effects on a PRIVATE client, for the
smoke & fire A/B (docs/proposals/smokefire_2026-11-24/PLAN.md). Derived from water_extras_2026-11-13/tools/water_fx_run.py.

    python sf_run.py <tag> <map> <scene.json> [<variant> ...]     (default variants: A B)

A variant is a pak set: A = the shipped mod as deployed in the GOG maintt (basepath), B = A + every pak listed in
scene["variants"]["B"] copied into the client's own home/maintt (homepath beats basepath). Cvar-only variants
(engine switches) are scene["variants"][name] = {"paks": [], "sets": ["set x 1", ...]}. Each variant is its own launch;
the scene is replayed identically, so frames with the same index are the same moment.

scene.json:
  {"loadwait": 45, "postload": 6,
   "variants": {"A": {"paks": [], "sets": []}, "B": {"paks": ["H:/hzm_work/smokefire/paks/zzzzzzzzzzzzz_coop_fx.pk3"]}},
   "pre": ["console line", ...],
   "shots": [{"name": "grenade", "at": [x, y, z], "cam": {"yaw": 270, "dist": 300, "h": 25, "look_h": 60},
              "fx": [{"model": "models/fx/f1grenadeexplosion.tik", "kind": "expl", "d": [0, 0, 0]}],
              "times": [100, 250, 600, 1500], "burst": {"every": 100, "n": 20}, "settle": 1500, "clear": 4000}]}
  kind: expl = `spawn <tik> origin` (a server Explosion / effectentity: the real cgame explosion path,
        CG_MakeExplosionEffect -> models/fx/grenexp_<surface>), sm = script_model + anim start (fx blasts),
        em = bare spawn + anim start (emitters), fire = +attackprimary for `ms` at the camera's aim (bullet impacts).
Camera = a script Camera (the mod's cutscene recipe) at centre - dist*dir(yaw) + h, looking at centre + look_h.

Client G:/mohaa-smokefire (own home; GOG tree = read-only basepath; binaries from SF_BIN, default the release engine
build). Launched only through harness_window.launch_background (the 1920x1080 test screen, never activated, muted,
in_mouse 0, in_nograb 1, in_gamepad 0). The CALLER holds the screen slot (H:/hzm_work/screen_slot.py). Never touches
G:/mohaa-gl2, %APPDATA% or the GOG folder (read only). Output: H:/hzm_work/smokefire/runs/<tag>/<variant>/.
"""
import json, math, os, shutil, sys, time
sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import harness_guard as hg  # noqa: E402
import harness_window as hw  # noqa: E402

tag, mapname, scenefile = sys.argv[1], sys.argv[2], sys.argv[3]
cfg = json.load(open(scenefile))
want = sys.argv[4:] or sorted(cfg.get("variants", {"A": {}, "B": {}}))
W, H = 1280, 720
GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
CLIENT = os.environ.get("SF_CLIENT", r"G:\mohaa-smokefire")
SEED = r"G:\mohaa-engrave"
HOME = os.path.join(CLIENT, "home")
MAINTT = os.path.join(HOME, "maintt")
LOG = os.path.join(MAINTT, "qconsole.log")
SHOTS = os.path.join(MAINTT, "screenshots")
OUTROOT = os.path.join(r"H:\hzm_work\smokefire\runs", tag)
BIN = os.environ.get("SF_BIN", r"H:\hzm_work\eng-hotfix13661\.cmake")
BINS = {"openmohaa.exe": r"Release\openmohaa.exe", "cgame.dll": r"code\client\cgame\Release\cgame.dll",
        "game.dll": r"code\server\fgame\Release\game.dll",
        "renderer_opengl1.dll": r"code\renderercommon\renderergl1\Release\renderer_opengl1.dll",
        "renderer_opengl2.dll": r"code\renderercommon\renderergl2\Release\renderer_opengl2.dll"}
mon = [hw.test_display()]

SF_SCR = r"""// sf_run.py test overlay (private client only) - camera + effect spawner driven by cvars
cam:
	level.sf_lk = spawn script_origin
	level.sf_cam = spawn Camera
	level.sf_cam fov 80
	waitthread place
	// sf_pov 1: no script Camera - the PLAYER is the camera (a demo records the player's view, never a script Camera's:
	// the demo+video replay of a Camera shot was pure black, bug-11666)
	if( getcvar "sf_pov" != "1" ){
		if(level.gametype != 0){ waitthread coop_mod/cutscene.scr::cut_cam level.sf_cam }else{ cuecamera level.sf_cam }
	}
	println "^~^~^ SFCAM cam"
	local.last = ""
	while(1){
		local.k = getcvar "sf_cx" + getcvar "sf_cy" + getcvar "sf_cz" + getcvar "sf_lx" + getcvar "sf_ly" + getcvar "sf_lz"
		if(local.k != local.last){ waitthread place; local.last = local.k }
		wait 0.05
	}
end
place:
	local.x = int( getcvar "sf_cx" )
	local.y = int( getcvar "sf_cy" )
	local.z = int( getcvar "sf_cz" )
	local.gz = int( getcvar "sf_gz" )
	local.g = trace ( local.x local.y ( local.gz + 600 ) ) ( local.x local.y ( local.gz - 1200 ) ) 1
	local.o = ( local.x local.y ( local.g[2] + local.z - local.gz ) )
	if( getcvar "sf_abs" == "1" ){ local.o = ( local.x local.y local.z ) }
	local.lx = int( getcvar "sf_lx" )
	local.ly = int( getcvar "sf_ly" )
	local.lz = int( getcvar "sf_lz" )
	local.g2 = trace ( local.lx local.ly ( local.gz + 600 ) ) ( local.lx local.ly ( local.gz - 1200 ) ) 1
	level.sf_lk.origin = ( local.lx local.ly ( local.g2[2] + local.lz - local.gz ) )
	if( getcvar "sf_abs" == "1" ){ level.sf_lk.origin = ( local.lx local.ly local.lz ) }
	if( getcvar "sf_auto" == "1" ){ local.o = waitthread autocam level.sf_lk.origin local.o }
	if( getcvar "sf_pov" == "1" && $player != NULL ){
		local.d = level.sf_lk.origin - local.o
		local.a = vector_toangles local.d
		$player[1].origin = local.o - ( 0 0 82 )
		$player[1].viewangles = local.a
		println ("^~^~^ SFCAM pov player " + $player[1].origin + " angles " + local.a)
		end
	}
	level.sf_cam movetopos local.o
	// tele: park the (noclip, notarget) player 48 u behind the camera, 40 u lower - snapshots follow the PLAYER's PVS,
	// and game rules keyed to player distance (living fire: no new fire within 384 u of a player) then hold at the
	// camera as they would in play (fs20). It did NOT fix t1l2: there every capture showed one frozen view (fs13-21)
	if( getcvar "sf_tele" == "1" && $player != NULL ){
		local.bk = local.o - level.sf_lk.origin
		local.bl = vector_length local.bk
		if( local.bl > 1 ){ local.bk = vector_scale local.bk ( 48.0 / local.bl ) }
		$player[1].origin = local.o + local.bk - ( 0 0 40 )
		println ("^~^~^ SFCAM tele player " + $player[1].origin)
	}
	level.sf_cam watch level.sf_lk 0
	level.sf_cam cut
	println ("^~^~^ SFCAM at " + local.o + " look " + level.sf_lk.origin)
end
// auto framing: keep the asked height, try 12 yaws (30 deg) from the asked one, and take the yaw whose line from the
// subject runs furthest before world geometry (traced, world only, mask 1); the camera sits 24 u short of the hit.
// (The first version tested `trace` end == camera and found nothing clear in fs11 / fs12.)
autocam local.t local.want:
	local.h = local.want[2] - local.t[2]
	local.dx = local.want[0] - local.t[0]
	local.dy = local.want[1] - local.t[1]
	local.dv = ( local.dx local.dy 0 )
	local.d0 = vector_length local.dv
	local.a0 = 0
	if( local.d0 > 1 ){
		local.ang = vector_toangles ( local.dx local.dy 0 )
		local.a0 = local.ang[1]
	}
	local.best = 0 - 1
	local.bc = local.want
	for( local.s = 0; local.s < 12; local.s++ ){
		local.a = local.a0 + local.s * 30
		local.cx = ( cos local.a ) * local.d0
		local.cy = ( sin local.a ) * local.d0
		local.c = local.t + ( local.cx local.cy local.h )
		local.tr = traced local.t local.c 0 ( 0 0 0 ) ( 0 0 0 ) 1
		if( local.tr["startSolid"] == 1 ){ continue }
		local.f = local.tr["fraction"]
		if( local.f > local.best ){
			local.best = local.f
			local.k = local.f - 24.0 / local.d0
			if( local.k < 0.05 ){ local.k = 0.05 }
			local.bc = local.t + ( vector_scale ( local.cx local.cy local.h ) local.k )
			local.ba = local.a
		}
	}
	println ("^~^~^ SFCAM auto yaw " + local.ba + " clear " + local.best + " of " + local.d0)
end local.bc
fx:
	local.m = getcvar "sf_model"
	local.k = getcvar "sf_kind"
	local.fx = int( getcvar "sf_fx" )
	local.fy = int( getcvar "sf_fy" )
	local.fz = int( getcvar "sf_fz" )
	local.fd = int( getcvar "sf_fdz" )
	local.g = trace ( local.fx local.fy ( local.fz + 600 ) ) ( local.fx local.fy ( local.fz - 1200 ) ) 1
	local.os = local.fx + " " + local.fy + " " + ( local.g[2] + local.fd )
	if(local.k == "expl"){
		local.e = spawn local.m "origin" local.os
		local.cg = getcvar "sf_cgm"
		if(local.cg != "" && local.cg != "-"){ local.e explosioneffect local.cg }
	}
	if(local.k == "sm"){
		local.e = spawn script_model "model" local.m "origin" local.os
		local.e notsolid
		local.e anim start
	}
	if(local.k == "anim"){
		local.e = spawn local.m "origin" local.os
		local.e notsolid
		local.e anim (getcvar "sf_anim")
	}
	if(local.k == "em"){
		local.e = spawn local.m "origin" local.os
		local.e notsolid
		local.e anim start
	}
	// [smoke&fire Phase 2] wreck = a burning wreck record at the point (coop_mod/fxwreck.scr, the real LOD manager);
	// rd = radiusdamage 6000 over 260 u at the point + 60 u (kills a vehicle through its own death script)
	if(local.k == "wreck"){
		thread coop_mod/fxwreck.scr::wreck ( local.fx local.fy local.g[2] )
	}
	if(local.k == "rd"){
		radiusdamage ( local.fx local.fy ( local.g[2] + 60 ) ) 6000 260
	}
	println ("^~^~^ SFFX " + local.k + " " + local.m + " at " + local.os)
	local.life = int( getcvar "sf_life" )
	if(local.life > 0){
		wait local.life
		if(local.e != NULL){ if(local.k != "expl"){ local.e anim stop } }
		wait 1
		if(local.e != NULL){ local.e remove }
	}
end
"""


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


VIDS = []


def script(variant):
    L = []
    c = L.append
    w = lambda ms: L.append("wait %d" % int(ms))   # noqa: E731  (cfg wait is milliseconds in this engine - TRAPS)
    w(15000)
    c("set thereisnomonkey 1"); c("set cheats 1")
    if cfg.get("coopcheat", True):
        # the coop start with cheats on (water_fx_run.py recipe): start_server.cfg's settings without its ui_startdmmap,
        # then the command text UI_StartDMMap_f queues, only with cheats 1. (spdevmap starts m5l2b in a vehicle and
        # the script Camera never took the view - run p0day #2.)
        src = open(r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod\coop_mod\start_server.cfg", encoding="latin-1").read().splitlines()
        for ln in src:
            s = ln.split("//")[0].strip()
            if s and not s.lower().startswith("ui_startdmmap"):
                c(s)
        for s in ["set dedicated 0", "set sv_maxclients 4", "set g_gametype 2", 'set g_gametypestring "Team-Match"',
                  "set fraglimit 0", "set timelimit 0", "set g_teamdamage 0", "set sv_maplist " + mapname, "set cheats 1",
                  "set coop_dev 1", "wait", "map " + mapname]:
            c(s)
        w(cfg.get("loadwait", 90) * 1000)
        for s in ["popmenu 0", "wait 20", "popmenu 0", "wait 20", "join_team allies", "wait 3000", "primarydmweapon rifle",
                  "wait 20", "popmenu 0", "wait 20", "+attackprimary", "wait 10", "-attackprimary", "wait 30"]:
            c(s)
        w(cfg.get("postload", 8) * 1000)
    else:
        c("spdevmap " + mapname); w(cfg.get("loadwait", 45) * 1000); c("finishloadingscreen"); w(cfg.get("postload", 6) * 1000)
    c("god"); c("notarget"); c("dog 1"); c("noclip")
    c("set cg_draw2d 0"); c("set cg_drawviewmodel 0"); c("set ui_hud 0"); c("set cg_drawhud 0"); c("set cg_effectdetail 1")
    for s in ("hidemenu hud_compass", "hidemenu hud_health", "hidemenu hud_ammo", "set ui_crosshair 0", "set coop_compassBar 0"):
        c(s)
    for s in cfg.get("pre", []) + cfg["variants"].get(variant, {}).get("sets", []):
        c(s)
    k = 0
    first = True
    for sh in cfg["shots"]:
        x, y, z = sh["at"]
        if sh.get("cam") is None:            # first-person shot (the player's own view, e.g. muzzle smoke): no camera
            for s_ in sh.get("sets", []):
                c(s_)
            w(sh.get("settle", 1500))
            k += 1
            c("screenshotJPEG %s_%s_%02d_%s_0000" % (tag, variant, k, sh["name"]))
            for fx in sh["fx"]:
                if fx.get("kind") == "fire":
                    c("+attackprimary"); w(fx.get("ms", 200)); c("-attackprimary")
            t = 0
            for m in sorted(sh.get("times", [])):
                w(m - t); t = m
                c("screenshotJPEG %s_%s_%02d_%s_%04d" % (tag, variant, k, sh["name"], m))
            w(sh.get("clear", 2000))
            continue
        cm = sh["cam"]
        yaw = math.radians(cm.get("yaw", 0))
        cx, cy = x - cm.get("dist", 300) * math.cos(yaw), y - cm.get("dist", 300) * math.sin(yaw)
        c("set sf_abs %d" % (1 if cm.get("abs") else 0))
        c("set sf_auto %d" % (1 if cm.get("auto") else 0))
        c("set sf_pov %d" % (1 if cm.get("pov") else 0))   # pov: the player IS the camera (demo capture)
        c("set sf_tele %d" % (1 if cm.get("tele") else 0))   # tele: park the player by the camera (entity PVS)   # auto: turn / pull in until the camera has a clear line to the subject
        for nm, v in (("sf_gz", z), ("sf_cx", cx), ("sf_cy", cy), ("sf_cz", z + cm.get("h", 40)), ("sf_lx", x), ("sf_ly", y),
                      ("sf_lz", z + cm.get("look_h", 60))):
            c("set %s %.1f" % (nm, v))
        if first:
            c("testthread global/sf_run.scr cam"); first = False
        for s_ in sh.get("sets", []):
            c(s_)
        w(sh.get("settle", 1500))
        for s_ in sh.get("fxsets", []):
            c(s_)
        c("echo ^~^~^ SFRUN %s %s start" % (variant, sh["name"]))
        k += 1
        w(300)
        c("screenshotJPEG %s_%s_%02d_%s_0000" % (tag, variant, k, sh["name"]))
        vid = sh.get("video")
        if vid:
            # [smoke&fire Phase 2] the engine's own capture, in two passes: this pass RECORDS a demo of the shot; a
            # second launch plays each demo back under `video` (allowed only during demo playback, cl_main.c), which
            # fixes every frame's msec to 1000/cl_aviFrameRate - so no frame can drop (the 33 ms screenshotJPEG
            # burst lost most frames, bug-11661)
            vname = "%s_%s_%02d_%s" % (tag, variant, k, sh["name"])
            VIDS.append((vname, vid.get("secs", 4), vid.get("fps", 60)))
            c("record %s" % vname)
            w(1200)   # lead-in: the playback's first ~0.5 s is lost to the map load before `video` starts
        for fx in sh["fx"]:
            d = fx.get("d", [0, 0, 0])
            if fx.get("kind") == "fire":
                c("+attackprimary"); w(fx.get("ms", 600)); c("-attackprimary")
                continue
            for nm, v in (("sf_fx", x + d[0]), ("sf_fy", y + d[1]), ("sf_fz", z), ("sf_fdz", d[2])):
                c("set %s %.1f" % (nm, v))
            c("set sf_model %s" % fx["model"]); c("set sf_kind %s" % fx.get("kind", "sm")); c("set sf_life %s" % fx.get("life", 0))
            c("set sf_cgm %s" % fx.get("cgm", "-")); c("set sf_anim %s" % fx.get("anim", "idle"))
            c("testthread global/sf_run.scr fx")
        if vid:
            w(int(vid.get("secs", 4) * 1000))
            c("stoprecord")
        t = int(vid.get("secs", 4) * 1000) if vid else 0
        bu = None if vid else sh.get("burst")
        marks = sorted(set([m for m in sh.get("times", []) if m > t] + ([bu["every"] * (i + 1) for i in range(bu["n"])] if bu else [])))
        for m in marks:
            w(m - t); t = m
            c("screenshotJPEG %s_%s_%02d_%s_%04d" % (tag, variant, k, sh["name"], m))
        w(sh.get("clear", 3000))
    c("echo ^~^~^ SFRUN %s done" % variant); c("quit")
    return L


def run(variant):
    V = cfg["variants"].get(variant, {})
    # [coordinator 2026-11-24, user "don't stop testing for me"] no refusal while the user plays: the caller holds a
    # screen_slot grant, and the client is background-only (secondary screen, muted, never focused, harness_window)
    os.makedirs(os.path.join(MAINTT, "configs"), exist_ok=True)
    os.makedirs(os.path.join(MAINTT, "global"), exist_ok=True)
    for fn in ("OpenAL64.dll", "SDL2.dll", "libcurl.dll"):
        if not os.path.exists(os.path.join(CLIENT, fn)):
            shutil.copy2(os.path.join(SEED, fn), os.path.join(CLIENT, fn))
    for dst, src in BINS.items():
        shutil.copy2(os.path.join(BIN, src), os.path.join(CLIENT, dst))
    for dst, src in V.get("bins", {}).items():     # a variant's own binary, e.g. the smokefire-eng gl2 renderer
        shutil.copy2(src, os.path.join(CLIENT, dst))
    for fn in os.listdir(MAINTT):     # variant paks: only what this variant lists
        if fn.lower().endswith(".pk3"):
            os.remove(os.path.join(MAINTT, fn))
    for p in V.get("paks", []):
        shutil.copy2(p, os.path.join(MAINTT, os.path.basename(p)))
    shutil.copyfile(os.path.join(SEED, "pristine", "omconfig_fresh.cfg"), os.path.join(MAINTT, "configs", "omconfig.cfg"))
    open(os.path.join(MAINTT, "global", "sf_run.scr"), "w", newline="\n").write(SF_SCR)
    for fn in os.listdir(MAINTT):
        if fn.lower().endswith(".pid") or fn == "whatsnew_pending.cfg":
            os.remove(os.path.join(MAINTT, fn))
    if os.path.exists(LOG):
        os.remove(LOG)
    shutil.rmtree(SHOTS, ignore_errors=True)
    os.makedirs(SHOTS, exist_ok=True)
    shutil.rmtree(os.path.join(MAINTT, "videos"), ignore_errors=True)
    if not os.environ.get("SF_PLAYONLY"):     # SF_PLAYONLY=1: re-run only the playback pass over the demos already there
        shutil.rmtree(os.path.join(MAINTT, "demos"), ignore_errors=True)
    L = script(variant)
    secs = sum(int(x.split()[1]) for x in L if x.startswith("wait ")) / 1000.0
    with open(r"H:\hzm_work\display_queue.txt", "a") as q:
        q.write("%s smokefire %s/%s/%s (1 client 1920x1080 screen, %dx%d, muted, ~%d min)\n" % (
            time.strftime("%Y-%m-%d %H:%M"), tag, mapname, variant, W, H, max(1, int(secs // 60) + 1)))
    args = [os.path.join(CLIENT, "openmohaa.exe"), "+set", "com_target_game", "2", "+set", "fs_basepath", GOG,
            "+set", "fs_homepath", HOME, "+set", "cl_renderer", os.environ.get("SF_RENDERER", "opengl2"), "+set", "r_mode", "-1",
            "+set", "r_customwidth", str(W), "+set", "r_customheight", str(H), "+set", "r_fullscreen", "0",
            "+set", "cl_memorial", "0", "+set", "logfile", "2", "+set", "com_maxfps", "60", "+set", "in_gamepad", "0",
            "+set", "in_joystick", "0", "+set", "in_mouse", "0", "+set", "in_nograb", "1", "+set", "s_volume", "0",
            "+set", "s_musicvolume", "0", "+set", "coop_tinnitusBaseVol", "0", "+set", "net_port", os.environ.get("SF_PORT", "12987"),
            "+exec", "sf_run.cfg"]
    for k_, v_ in V.get("launch", {}).items():     # latched cvars a variant needs at launch (e.g. r_msaa 0)
        args[-2:-2] = ["+set", k_, str(v_)]
    wd = hw.sdl_display_index(mon[0]) if hw.supports_window_cvars(CLIENT) else None
    args, late = hw.apply_policy(args, width=W, height=H, display=mon[0], window_display=wd)
    boot = ["set in_joystick 0", "set in_gamepad 0", "set in_mouse 0", "set in_nograb 1", "set s_volume 0", "set s_musicvolume 0",
            "set s_ambientvolume 0", "set coop_tinnitusBaseVol 0", "set developer 1"]
    open(os.path.join(MAINTT, "sf_run.cfg"), "w", newline="\n").write("\n".join(late + boot + L) + "\n")
    t0 = time.time()
    if not os.environ.get("SF_PLAYONLY"):
        wait_client(args, secs)
    if VIDS:
        # pass 2: play every recorded shot back under `video` (fixed frame time, no dropped frames)
        # [round 58] MJPEG quality: at the engine default a 60 fps 720p clip hits the 2 GB AVI limit at ~44 s (bug-11766)
        P = ["wait 8000", "set demo_editor 1", "set cl_aviMp4 0",
             "set r_aviMotionJpegQuality %s" % os.environ.get("SF_AVIQ", "85"), "set cg_draw2d 0", "set cg_drawviewmodel 0", "set ui_hud 0", "set cg_drawhud 0"]
        for vname, vs, fps in VIDS:
            P += ["set cl_aviFrameRate %d" % fps, "demo %s" % vname, "wait 1"]
            # the demo editor's commands work only once the demo plays (DE_Ready): keep asking it to pause through the
            # map load, then rewind to 0, and only then start `video` and play - the load is never in the clip
            P += ["finishloadingscreen", "demo_pause 1", "wait 1"] * 400   # one FRAME each: the 26 s cgame load is one huge frame that empties any ms wait at once   # the mod loading screen waits for a click
            P += ["demo_seek 0", "wait 500", "video %s" % vname, "demo_pause 0",
                  "wait %d" % int(vs * 1000 + 1500), "stopvideo", "disconnect", "wait 3000"]
        P.append("quit")
        open(os.path.join(MAINTT, "sf_run.cfg"), "w", newline="\n").write("\n".join(late + boot + P) + "\n")
        wait_client(args, sum(v[1] + 25 for v in VIDS) * 4 + 60)
        del VIDS[:]
    collect(variant, t0)


def wait_client(args, secs):
    cl = hw.launch_background(args[0], args[1:], CLIENT, policy=False, log=log, display=mon[0])
    t0 = time.time()
    try:
        while time.time() - t0 < secs + 120:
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


def collect(variant, t0):
    out = os.path.join(OUTROOT, variant)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    n = 0
    for fn in sorted(os.listdir(SHOTS)):
        shutil.move(os.path.join(SHOTS, fn), os.path.join(out, fn))
        n += 1
    vd = os.path.join(MAINTT, "videos")
    if os.path.isdir(vd):
        for fn in sorted(os.listdir(vd)):
            shutil.move(os.path.join(vd, fn), os.path.join(out, fn))
            n += 1
    if os.path.exists(LOG):
        shutil.copyfile(LOG, os.path.join(out, "qconsole.log"))
    log("variant", variant, "shots", n, "out", out, "seconds", int(time.time() - t0))


for v in want:
    run(v)
