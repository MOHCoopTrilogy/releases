"""perf_timedemo.py - frame-rate A/B of renderer settings on an sf_run demo, at any resolution (timedemo: every frame
drawn as fast as the GPU allows, the demo's own timeline, no video capture).

    python perf_timedemo.py <tag> <scene.json> <variant> <out.json> --res 3440x1440 --rep 3 --set "r_hzmFireMask 0" --set ...

Each --case "<label>=<cvar val>;<cvar val>" is one setting; the cases run interleaved --rep times (A B A B ...), one
client launch each, so thermal drift lands on both. The demo is <SF_CLIENT>/home/maintt/demos/<tag>_<variant>.dm_*;
paks and binaries come from the scene's variant, exactly as sf_demo_video.py. Result: frames / seconds / fps per run,
and the per-case mean, from the engine's own timedemo line. The CALLER holds the screen slot. Uncapped frame rate for
the length of the demo only (a frame-time gate: user-approved exemption to com_maxfps 60).
"""
import glob
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import harness_window as hw  # noqa: E402

a = sys.argv[1:]
tag, scenefile, variant, outjson = a[:4]
res = a[a.index("--res") + 1] if "--res" in a else "1280x720"
W, H = (int(x) for x in res.split("x"))
REP = int(a[a.index("--rep") + 1]) if "--rep" in a else 3
CASES = [a[i + 1] for i, x in enumerate(a) if x == "--case"]
EXTRA = [a[i + 1] for i, x in enumerate(a) if x == "--set"]
if not any(s.split()[0] == "r_renderScale" for s in EXTRA):
    EXTRA.append("r_renderScale 1")     # never inherit an archived scale from an earlier run
cfg = json.load(open(scenefile))
V = cfg["variants"][variant]
GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
CLIENT = os.environ.get("SF_CLIENT", r"G:\mohaa-sffire")
HOME = os.path.join(CLIENT, "home")
MAINTT = os.path.join(HOME, "maintt")
BIN = os.environ.get("SF_BIN", r"H:\hzm_work\eng-hotfix13661\.cmake")
BINS = {"openmohaa.exe": r"Release\openmohaa.exe", "cgame.dll": r"code\client\cgame\Release\cgame.dll",
        "game.dll": r"code\server\fgame\Release\game.dll",
        "renderer_opengl2.dll": r"code\renderercommon\renderergl2\Release\renderer_opengl2.dll"}


def log(*x):
    print(time.strftime("%H:%M:%S"), *x, flush=True)


def setup():
    for dst, src in BINS.items():
        shutil.copy2(os.path.join(BIN, src), os.path.join(CLIENT, dst))
    for dst, src in V.get("bins", {}).items():
        shutil.copy2(src, os.path.join(CLIENT, dst))
    for fn in os.listdir(MAINTT):
        if fn.lower().endswith(".pk3"):
            os.remove(os.path.join(MAINTT, fn))
    for p in V.get("paks", []):
        shutil.copy2(p, os.path.join(MAINTT, os.path.basename(p)))


def one(name, case_sets):
    for fn in os.listdir(MAINTT):
        if fn.lower().endswith(".pid"):
            os.remove(os.path.join(MAINTT, fn))
    lg = os.path.join(MAINTT, "qconsole.log")
    if os.path.exists(lg):
        os.remove(lg)
    sets = cfg.get("pre", []) + [s for s in V.get("sets", []) if not s.startswith("record")] + cfg.get("playback", [])
    L = ["set cg_draw2d 0", "set cg_drawviewmodel 0", "set ui_hud 0", "set cg_drawhud 0", "set cg_effectdetail 1",
         "set ui_crosshair 0"] + sets + ["set " + s for s in EXTRA] + ["set " + s for s in case_sets] + [
        "set com_maxfps 0", "set r_swapInterval 0", "set timedemo 1", "demo %s" % name]
    boot = ["set in_joystick 0", "set in_gamepad 0", "set in_mouse 0", "set in_nograb 1", "set s_volume 0",
            "set s_musicvolume 0", "set s_ambientvolume 0", "set developer 1"]
    args = [os.path.join(CLIENT, "openmohaa.exe"), "+set", "com_target_game", "2", "+set", "fs_basepath", GOG,
            "+set", "fs_homepath", HOME, "+set", "cl_renderer", "opengl2", "+set", "r_mode", "-1",
            "+set", "r_customwidth", str(W), "+set", "r_customheight", str(H), "+set", "r_fullscreen", "0",
            "+set", "cl_memorial", "0", "+set", "logfile", "2", "+set", "in_gamepad", "0",
            "+set", "in_joystick", "0", "+set", "in_mouse", "0", "+set", "in_nograb", "1", "+set", "s_volume", "0",
            "+set", "s_musicvolume", "0"]
    for s in EXTRA + list(case_sets):          # renderer init reads some cvars (r_hzmFireMask allocates at FBO init)
        k, v = s.split(None, 1)
        args += ["+set", k, v]
    args += ["+exec", "sf_perf.cfg"]
    wd = hw.sdl_display_index(hw.test_display()) if hw.supports_window_cvars(CLIENT) else None
    args, late = hw.apply_policy(args, width=W, height=H, display=hw.test_display(), window_display=wd)
    open(os.path.join(MAINTT, "sf_perf.cfg"), "w", newline="\n").write("\n".join(late + boot + L) + "\n")
    cl = hw.launch_background(args[0], args[1:], CLIENT, policy=False, log=log, display=hw.test_display())
    t0, got = time.time(), None
    try:
        while time.time() - t0 < 240:
            if cl.proc.poll() is not None:
                break
            if os.path.exists(lg):
                txt = open(lg, "rb").read().decode("latin-1")
                m = re.search(r"(\d+) frames,? +([0-9.]+) seconds:? +([0-9.]+) fps", txt)
                if m:
                    got = dict(frames=int(m.group(1)), secs=float(m.group(2)), fps=float(m.group(3)))
                    ms = re.findall(r"\^~\^~\^ (?:MSAA|FIREMASK)[^\n]*", txt)
                    got["log"] = ms[:3]
                    break
            time.sleep(1)
    finally:
        if cl.proc.poll() is None:
            cl.proc.kill()
        cl.close()
    return got


def main():
    # [round 34] the client archives what a case sets (r_renderScale 1.5 stayed in omconfig.cfg and the next playbacks
    # rendered at 1.5x without MSAA): keep the profile as it was before the timing runs
    cfgp = os.path.join(MAINTT, "configs", "omconfig.cfg")
    saved = open(cfgp, "rb").read() if os.path.exists(cfgp) else None
    try:
        run_all()
    finally:
        if saved is not None:
            open(cfgp, "wb").write(saved)


def run_all():
    setup()
    dem = sorted(glob.glob(os.path.join(MAINTT, "demos", "%s_%s.dm_*" % (tag, variant))), key=os.path.getmtime)
    if not dem:
        sys.exit("no demo %s_%s" % (tag, variant))
    name = os.path.basename(dem[-1]).rsplit(".", 1)[0]
    cases = [(c.split("=", 1)[0], [s.strip() for s in c.split("=", 1)[1].split(";") if s.strip()]) for c in CASES]
    runs = []
    for r in range(REP):
        for lab, cs in cases:
            g = one(name, cs)
            log(lab, r, g)
            runs.append(dict(case=lab, rep=r, **(g or {})))
    summ = {}
    for lab, _ in cases:
        f = [x["fps"] for x in runs if x["case"] == lab and "fps" in x]
        summ[lab] = dict(n=len(f), mean_fps=sum(f) / len(f) if f else None, ms=1000.0 * len(f) / sum(f) if f else None)
    json.dump(dict(res=res, runs=runs, summary=summ), open(outjson, "w"), indent=1)
    for lab, s in summ.items():
        log("SUMMARY", lab, s)
    for fn in os.listdir(MAINTT):
        if fn.lower().endswith(".pid"):
            os.remove(os.path.join(MAINTT, fn))


if __name__ == "__main__":
    main()
