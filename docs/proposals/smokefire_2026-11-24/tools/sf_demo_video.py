"""sf_demo_video.py - turn an sf_run.py demo into a fixed-frame-time video (no dropped frames under heavy effects).

    python sf_demo_video.py <tag> <scene.json> <variant> [--fps 60] [--secs N]

WHY: the engine's `video` command (cl_avi.cpp, cl_aviFrameRate) fixes every frame to 1000/fps ms and writes every frame,
so a heavy effect cannot drop frames - but it refuses outside demo playback ("The video command can only be used when
playing back demos"). sf_run.py therefore RECORDS a demo during the shot (scene "fxsets": ["record <name>"]; quitting
closes it), and this tool plays that demo back on the same client, the same paks and binaries, with `video` running.

Demo: <SF_CLIENT>/home/maintt/demos/<tag>_<variant>.dm_* (newest), moved afterwards into
H:/hzm_work/smokefire/runs/<tag>/<variant>/ with the .avi (MJPEG) and an .mp4 (x264 crf 16, same fps).
The CALLER holds the screen slot. Client: SF_CLIENT (default G:/mohaa-smokefire), launched like sf_run.py.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import harness_window as hw  # noqa: E402

a = sys.argv[1:]
tag, scenefile, variant = a[0], a[1], a[2]
FPS = int(a[a.index("--fps") + 1]) if "--fps" in a else 60
SECS = float(a[a.index("--secs") + 1]) if "--secs" in a else 40.0
cfg = json.load(open(scenefile))
V = cfg["variants"][variant]
W, H = 1280, 720
GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
CLIENT = os.environ.get("SF_CLIENT", r"G:\mohaa-smokefire")
SEED = r"G:\mohaa-engrave"
HOME = os.path.join(CLIENT, "home")
MAINTT = os.path.join(HOME, "maintt")
OUT = os.path.join(r"H:\hzm_work\smokefire\runs", tag, variant)
BIN = os.environ.get("SF_BIN", r"H:\hzm_work\eng-hotfix13661\.cmake")
BINS = {"openmohaa.exe": r"Release\openmohaa.exe", "cgame.dll": r"code\client\cgame\Release\cgame.dll",
        "game.dll": r"code\server\fgame\Release\game.dll",
        "renderer_opengl1.dll": r"code\renderercommon\renderergl1\Release\renderer_opengl1.dll",
        "renderer_opengl2.dll": r"code\renderercommon\renderergl2\Release\renderer_opengl2.dll"}


def log(*x):
    print(time.strftime("%H:%M:%S"), *x, flush=True)


def main():
    # the demo itself is <name>.dm_<protocol>; <name>.dmi / .animtab are side files written after it (the newest
    # file used to be taken, so the .dmi was the one kept)
    dem = sorted(glob.glob(os.path.join(MAINTT, "demos", "%s_%s.dm_*" % (tag, variant))), key=os.path.getmtime)
    if not dem:
        sys.exit("no demo %s_%s in %s" % (tag, variant, os.path.join(MAINTT, "demos")))
    demo = os.path.basename(dem[-1])
    name = demo.rsplit(".", 1)[0]
    for dst, src in BINS.items():
        shutil.copy2(os.path.join(BIN, src), os.path.join(CLIENT, dst))
    for dst, src in V.get("bins", {}).items():
        shutil.copy2(src, os.path.join(CLIENT, dst))
    for fn in os.listdir(MAINTT):
        if fn.lower().endswith(".pk3"):
            os.remove(os.path.join(MAINTT, fn))
    for p in V.get("paks", []):
        shutil.copy2(p, os.path.join(MAINTT, os.path.basename(p)))
    shutil.rmtree(os.path.join(MAINTT, "videos"), ignore_errors=True)
    sets = cfg.get("pre", []) + V.get("sets", []) + cfg.get("playback", [])
    L = ["set cg_draw2d 0", "set cg_drawviewmodel 0", "set ui_hud 0", "set cg_drawhud 0", "set cg_effectdetail 1",
         "set ui_crosshair 0", "set cl_aviFrameRate %d" % FPS, "set cl_aviMotionJpeg 1",
         # [round 10] keep the MJPEG AVI (cl_aviMp4 1 = the engine's own veryfast crf-20 H.264, which halved the fire's
         # edge sharpness: crisp 0.38 live vs 0.20 in that MP4, bug-11690) at JPEG quality 98; encoded below at crf 12
         "set cl_aviMp4 0", "set r_aviMotionJpegQuality %s" % os.environ.get("SF_AVIQ", "98")] + sets + [
        "demo %s" % name, "wait 200", "video %s" % name]
    boot = ["set in_joystick 0", "set in_gamepad 0", "set in_mouse 0", "set in_nograb 1", "set s_volume 0",
            "set s_musicvolume 0", "set s_ambientvolume 0", "set developer 1"]
    args = [os.path.join(CLIENT, "openmohaa.exe"), "+set", "com_target_game", "2", "+set", "fs_basepath", GOG,
            "+set", "fs_homepath", HOME, "+set", "cl_renderer", "opengl2", "+set", "r_mode", "-1",
            "+set", "r_customwidth", str(W), "+set", "r_customheight", str(H), "+set", "r_fullscreen", "0",
            "+set", "cl_memorial", "0", "+set", "logfile", "2", "+set", "com_maxfps", "60", "+set", "in_gamepad", "0",
            "+set", "in_joystick", "0", "+set", "in_mouse", "0", "+set", "in_nograb", "1", "+set", "s_volume", "0",
            "+set", "s_musicvolume", "0"]
    # [round 29] cvars the renderer reads at init (r_hzmFireMask allocates its mask at FBO_Init; it is ARCHIVE, so the
    # previous run's value is what init sees) go on the command line too: a cfg `set` lands after the renderer started
    for s_ in sets:
        p_ = s_.split()
        if len(p_) == 3 and p_[0] == "set" and p_[1] in ("r_hzmFireMask", "r_renderScale", "r_ext_compressed_textures", "r_msaa", "r_picmip", "r_texturemode", "r_hdr", "r_toneMap", "r_ppSharpen", "r_softParticles"):
            args += ["+set", p_[1], p_[2]]
    if not any(s_.split()[1:2] == ["r_renderScale"] for s_ in sets):
        args += ["+set", "r_renderScale", "1"]   # [round 34] never inherit an archived scale (a perf run left 1.5)
    for k_, d_ in (("r_msaa", "-1"), ("r_ext_compressed_textures", "1"), ("r_hdr", "1"), ("r_texturemode", "GL_LINEAR_MIPMAP_LINEAR"),
                   ("r_toneMap", "1"), ("r_ppSharpen", "1"), ("r_softParticles", "1")):
        if not any(s_.split()[1:2] == [k_] for s_ in sets):
            args += ["+set", k_, d_]   # [round 41] the harness defaults; a variant that changed one must not leak it
    args += ["+exec", "sf_demo.cfg"]
    wd = hw.sdl_display_index(hw.test_display()) if hw.supports_window_cvars(CLIENT) else None
    args, late = hw.apply_policy(args, width=W, height=H, display=hw.test_display(), window_display=wd)
    open(os.path.join(MAINTT, "sf_demo.cfg"), "w", newline="\n").write("\n".join(late + boot + L) + "\n")
    log("playback", demo, "->", FPS, "fps video")
    cl = hw.launch_background(args[0], args[1:], CLIENT, policy=False, log=log, display=hw.test_display())
    t0 = time.time()
    vids = os.path.join(MAINTT, "videos")
    try:
        last, still = -1, 0
        while time.time() - t0 < 60 + SECS * 12:
            if cl.proc.poll() is not None:
                break
            # (this engine build may write the capture as .mp4 instead of .avi - watch both)
            sz = sum(os.path.getsize(f) for f in glob.glob(os.path.join(vids, "*.avi")) + glob.glob(os.path.join(vids, "*.mp4"))) if os.path.isdir(vids) else 0
            # the demo ended (the AVI stopped growing for 8 s after it started) -> done
            still = still + 1 if (sz == last and sz > 0) else 0
            last = sz
            if still >= 8:
                break
            time.sleep(1)
    finally:
        if cl.proc.poll() is None:
            cl.proc.kill()
        cl.close()
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(vids, "*.avi")) + glob.glob(os.path.join(vids, "*.mp4")):
        dst = os.path.join(OUT, os.path.basename(f)[:-4] + "_raw" + f[-4:])
        shutil.move(f, dst)
        mp4 = dst[:-8] + ".mp4"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", dst, "-c:v", "libx264", "-preset", "slow", "-crf", "12",
                        "-pix_fmt", "yuv420p", "-r", str(FPS), "-threads", "2", mp4])
        log("video", mp4)
    for f in glob.glob(os.path.join(MAINTT, "demos", name + ".*")):
        shutil.copy2(f, os.path.join(OUT, os.path.basename(f)))
    lg = os.path.join(MAINTT, "qconsole.log")
    if os.path.exists(lg):
        shutil.copyfile(lg, os.path.join(OUT, "playback_qconsole.log"))


if __name__ == "__main__":
    main()
