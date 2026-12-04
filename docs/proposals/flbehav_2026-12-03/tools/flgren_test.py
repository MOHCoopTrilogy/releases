#!/usr/bin/env python3
r"""[flanvil 2026-12-03] real-fight check of FL_HITPOSE + the AEMS impact / fly-by parms (LOCAL ONLY, H:\hzm_work\flanvil).
One test client on the test display (screen slot + heavy lock held by the caller, run_fight.sh), private homes in
flanvil\run (byte copies of the live binaries), ports 13471 / 13472. Its audio goes ONLY to a WAV (OpenAL Soft wave
writer: no device is opened, nothing reaches the speakers).
    flfight_test.py <tag> <after|before>
after  = flanvil\conv pak (c27fb63d), phases audio, fight, h20, stagger
before = the clean 1.10.97.1 pak (exact_base13), phase audio only
Phases (FF_PHASES overrides):
  audio   calibration series (gun at 450 / 150 u, fly-by at the listener, impacts at 150 u) + 20 s of combat (4 real disc
          Germans at 450 u shooting at the god-mode player, the player firing bursts back) -> audio.wav
  fight   120 s of hits on the 4 Germans through the engine's damage event (MOD_BULLET, random location, the direction
          from the player); a man in an after-effect chain is hit again first -> fight.mp4 + hits.json
  h20     fresh out-of-combat men hit in the head from behind until the selector draws fl_h20; filmed side-on -> h20.mp4
  stagger the six long stagger clips, AI off, each turned so its travel crosses the view -> stag.mp4 (full frames)"""
import json, math, os, re, shutil, struct, sys, time, zipfile
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
sys.path.insert(0, r"H:\hzm_work\squadcmd")
sys.path.insert(0, r"H:\hzm_work\animgaps14\tools")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("CAP_FPS", "12")
TAG, MODE = sys.argv[1], sys.argv[2]
import sqtest as T  # noqa: E402
import fastcap6 as A5  # noqa: E402
import byoclient  # noqa: E402
import harness_window as hw  # noqa: E402
import skcdump  # noqa: E402

ROOT = r"H:\hzm_work\flbehav"
LV = os.environ.get("FF_LV", "1_3")
T.FOLDER = os.path.join(ROOT, "run")
T.OVL = os.path.join(T.FOLDER, "paks", "zzzzzzzzzz_flbehav_test.pk3")
T.EA = "coop_fl_%s" % LV
T.SRV_PORT, T.CL_PORT = 13581, 13582
PAK = os.path.join(ROOT, "conv", "zzzz_coop_fl_%s.pk3" % LV)
MOD = r"H:\hzm_work\wt_flbehav_mod"
MODFILES = ["anim/fl_walk.scr", "anim/fl_gren.scr", "anim/grenadereturn.scr", "anim/grenadekick.scr", "anim/grenademartyr.scr"]
PHASES = os.environ.get("FF_PHASES", "show,moods,gren").split(",")
OUT = os.path.join(ROOT, "out", "fight_%s_%s" % (TAG, MODE))
STAG = ["fl_gr_ret8", "fl_gr_ret", "fl_gr_retl", "fl_gr_retr", "fl_gr_ret0", "fl_gr_kick", "fl_gr_dive7", "fl_gr_dive8", "fl_gr_lie"]
CALIB = [("fl13_kar98_fire1", 450), ("fl13_mp40_fire1", 450), ("fl13_kar98_fire1", 150), ("snd_b_zing", 0),
         ("snd_bh_dirt", 150), ("snd_bh_stone", 150), ("snd_bh_wood", 150), ("snd_bh_metal", 150)]
CALIB_N = 8
VOL = ["0"]


def stagger_block():
    z = zipfile.ZipFile(PAK)
    nl = z.namelist()
    lines = ["\tlocal.n = %d" % len(STAG)]
    for i, a in enumerate(STAG, 1):
        n_ = next((x for x in nl if x.endswith("/%s.skc" % a)), None)
        if not n_:
            continue
        b = z.read(n_)
        ft, _n, fr = skcdump.load(b)
        dx, dy = sum(f[0][0] for f in fr), sum(f[0][1] for f in fr)
        h = math.degrees(math.atan2(dy, dx)) if math.hypot(dx, dy) > 4 else 0.0
        lines += ['\tlocal.c[%d] = "%s"' % (i, a), "\tlocal.d[%d] = %.2f" % (i, len(fr) * ft),
                  "\tlocal.h[%d] = %.1f" % (i, h), "\tlocal.ox[%d] = %.1f" % (i, math.hypot(dx, dy) * 0.52 / 2)]
    return "\n".join(lines)


def calib_block():
    lines = ["\tlocal.n = %d" % len(CALIB), "\tlocal.cnt = %d" % CALIB_N]
    for i, (a, d) in enumerate(CALIB, 1):
        lines += ['\tlocal.a[%d] = "%s"' % (i, a), "\tlocal.dd[%d] = %d" % (i, d)]
    return "\n".join(lines)


def overlay():
    src = open(os.path.join(ROOT, "tools", "hzm_flgren.scr.in"), encoding="latin-1").read()
    body = src.replace("coop_fl_1_3.scr::", "coop_fl_%s.scr::" % LV).replace("@SHOW@", stagger_block())
    os.makedirs(os.path.dirname(T.OVL), exist_ok=True)
    with zipfile.ZipFile(T.OVL, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("anim/hzm_flgren.scr", body.replace("\r\n", "\n"))
        for f in MODFILES:
            z.write(os.path.join(MOD, f.replace("/", os.sep)), f)
    dst = os.path.join(T.FOLDER, "paks", "zzzz_coop_fl_%s.pk3" % LV)
    if os.path.exists(dst):
        os.remove(dst)
    os.link(PAK, dst)
    for h in ("srvhome", "home"):
        mt = os.path.join(T.FOLDER, h, "maintt")
        os.makedirs(mt, exist_ok=True)
        for fn in os.listdir(mt):
            if fn.lower().endswith(".pk3"):
                os.remove(os.path.join(mt, fn))
        for p in (os.path.basename(T.OVL), os.path.basename(dst)):
            os.link(os.path.join(T.FOLDER, "paks", p), os.path.join(mt, p))


def audio_env(wav):
    ini = os.path.splitext(wav)[0] + "_alsoft.ini"
    open(ini, "w", newline="\r\n").write("\n".join(["[general]", "drivers=wave", "frequency=48000", "channels=stereo", "output-limiter=false",
                                                     "sample-type=int16", "[wave]", "file=%s" % wav.replace("\\", "/"), ""]))
    return {"ALSOFT_DRIVERS": "wave", "ALSOFT_CONF": ini}


N = [0]


def cstep(c, lines, timeout=120):
    """console lines on OUR client; ends with s_volume VOL[0] (the WAV only: no device is open)"""
    N[0] += 1
    mk = "FFSTEP_%d_done" % N[0]
    open(os.path.join(c.maintt, "byostep.cfg"), "w", newline="\n").write(
        "\n".join(["set s_musicvolume 0", "set s_ambientvolume 0"] + list(lines) + ["set s_volume " + VOL[0], "echo " + mk]) + "\n")
    start = len(c.text())
    t = time.time()
    while time.time() - t < timeout:
        c.c.post_key(0x77)
        if c.wait(re.escape(mk), 10, max(0, start - 10)):
            return
    raise RuntimeError("step timed out: %s" % lines[:3])


T.cstep = cstep


REC, SEEN = [], [0]


def poll(srv, k0, t0):
    """every new FLDEATH / FLAFTER / FLFTHIT / FLFT line since k0 -> REC with its wall time since t0"""
    lines = re.findall(r"\^~\^~\^ (FLGREN|FLDEATH|FLFT)([^\n]*)", srv.text()[k0:])
    for kind, rest in lines[SEEN[0]:]:
        REC.append({"kind": kind, "rest": rest.strip(), "t": round(time.time() - t0, 2)})
    SEEN[0] = len(lines)


def watch(srv, k0, until_rx, secs, _unused, t0):
    end = time.time() + secs
    while time.time() < end:
        poll(srv, k0, t0)
        if until_rx and re.search(until_rx, srv.text()[k0:]):
            return True
        time.sleep(0.1)
    return False


def setcam(c, cam, at):
    T.cstep(c, ["tele %.0f %.0f %.0f" % (cam[0], cam[1], cam[2] - 54)])
    time.sleep(1.0)
    pt, yv = T.look((cam[0], cam[1], cam[2] - 54), (at[0], at[1], at[2] + 34), eye=54)
    T.cstep(c, ["face %.1f %.1f 0" % (pt, yv)])
    time.sleep(0.8)
    return pt, yv


def main():
    os.makedirs(OUT, exist_ok=True)
    overlay()
    wav = os.path.join(OUT, "audio.wav")
    if os.path.exists(wav):
        os.remove(wav)
    env = audio_env(wav)
    orig = hw.launch_background

    def lb(exe, args, cwd, env_=None, **kw):
        e = dict(kw.pop("env", None) or env_ or {})
        e.update(env)
        return orig(exe, args, cwd, env=e, **kw)
    sets = [("coop_dev", "1"), ("coop_dbno", "0"), ("cheats", "1"), ("sv_cheats", "1"), ("developer", "1"),
            ("coop_flMusic", "0")]
    log = {"mode": MODE, "pak": PAK, "phases": PHASES, "marks": []}
    rc = 9
    with T.Srv(T.EA, sets) as srv:
        hw.launch_background = lb
        try:
            c = T.client(1)
            c.__enter__()
        finally:
            hw.launch_background = orig
        try:
            print("joined", T.join(srv, c, "squad1"))
            print("spawned", T.spawn_in(srv, c, "squad1"))
            time.sleep(2)
            T.god_on(c)
            T.cstep(c, ["notarget"] + A5.CLEAN + ["give models/weapons/thompsonsmg.tik", "give models/weapons/m1_garand.tik", "wait 20", "use Thompson"])
            T.cstep(c, ["tele " + os.environ.get("FH_START", "-5863 -6019 -185")])
            time.sleep(1.5)
            k0 = len(srv.text())
            T.cstep(c, ["testthread anim/hzm_flfight.scr setup"])
            m = srv.wait(r"FLFT (setup[^\n]*|none[^\n]*)", 60, clients=(c,))
            print("setup", m.group(0) if m else None)
            if not m or "none" in m.group(0):
                return 9
            cam = T.vec(re.search(r"cam=\(([^)]*)\)", m.group(0)).group(1))
            at = T.vec(re.search(r"at=\(([^)]*)\)", m.group(0)).group(1))
            log["cam"], log["at"] = cam, at
            setcam(c, cam, at)
            t0 = time.time()
            log["t0"] = t0
            yaw = float(re.search(r"yaw (-?[\d.]+)", m.group(0)).group(1))
            fw = (math.cos(math.radians(yaw)), math.sin(math.radians(yaw)))
            if "show" in PHASES:
                bodies = {}
                with zipfile.ZipFile(PAK) as z:
                    for n in z.namelist():
                        if n.startswith("models/human/fl_") and n.endswith(".tik") and "_fade" not in n:
                            t = z.read(n).decode("latin-1")
                            bodies[n] = all(re.search(r"^\s*%s\s" % a, t, re.M) for a in STAG)
                tik = next(k for k, v in sorted(bodies.items()) if v)
                srv.rcon("set ff_tik %s" % tik)
                cs_ = (at[0] - fw[0] * 170, at[1] - fw[1] * 170, at[2] + 54)
                setcam(c, cs_, at)
                T.cstep(c, ["r_fullbright 1"])
                k2 = len(srv.text())
                with A5.FastCap(c, os.path.join(OUT, "show.mp4"), fps=15) as fc:
                    log["marks"].append(("show_cap", round(time.time() - t0, 2)))
                    T.cstep(c, ["testthread anim/hzm_flgren.scr show"])
                    end = time.time() + 150
                    while time.time() < end and "FLFT show done" not in srv.text()[k2:]:
                        time.sleep(0.2)
                    time.sleep(1)
                print("show captured", fc.n, "tik", tik)
                log["show_tik"] = tik
            if "moods" in PHASES:
                T.cstep(c, ["testthread anim/hzm_flgren.scr men"])
                watch(srv, k0, r"FLFT men \d", 60, None, t0)
                setcam(c, cam, at)
                T.cstep(c, ["r_fullbright 1"])
                with A5.FastCap(c, os.path.join(OUT, "moods.mp4")) as fc:
                    log["marks"].append(("moods_cap", round(time.time() - t0, 2)))
                    T.cstep(c, ["testthread anim/hzm_flgren.scr moods"])
                    watch(srv, k0, r"FLFT moods done", 45, None, t0)
                print("moods captured", fc.n)
                T.cstep(c, ["testthread anim/hzm_flgren.scr clearmen", "notarget"])
                watch(srv, k0, r"FLFT men cleared", 20, None, t0)
            if "gren" in PHASES:
                T.cstep(c, ["testthread anim/hzm_flgren.scr men"])
                watch(srv, k0, r"FLFT men \d", 60, None, t0)
                T.cstep(c, ["testthread anim/hzm_flgren.scr aware"])
                T.cstep(c, ["testthread anim/hzm_flgren.scr armgren"])
                watch(srv, k0, r"FLFT armed grenade", 20, None, t0)
                setcam(c, cam, at)
                T.cstep(c, ["r_fullbright 1"])
                ntr = int(os.environ.get("FG_THROWS", "10"))
                with A5.FastCap(c, os.path.join(OUT, "gren.mp4")) as fc:
                    log["marks"].append(("gren_cap", round(time.time() - t0, 2)))
                    for k in range(ntr):
                        # aim a little short of the men so it lands among them, a short cook
                        pt, yv = T.look((cam[0], cam[1], cam[2] - 54), (at[0], at[1], at[2] + 90), eye=54)
                        log["marks"].append(("throw%d" % k, round(time.time() - t0, 2)))
                        T.cstep(c, ["face %.1f %.1f 0" % (pt, yv), "useweaponclass grenade", "+attackprimary"])
                        time.sleep(0.35)
                        T.cstep(c, ["-attackprimary"])
                        watch(srv, k0, None, 7.5, None, t0)
                        T.cstep(c, ["give models/weapons/m2frag_grenade.tik"])
                    time.sleep(2)
                print("gren captured", fc.n)
            watch(srv, k0, None, 0.5, None, t0)
            log["rec"] = REC
            rc = 0
        finally:
            time.sleep(1)
            json.dump(log, open(os.path.join(OUT, "run.json"), "w"), indent=1)
            try:
                c.keep_log(os.path.join(OUT, "cl.log"))
            except Exception:
                pass
            shutil.copyfile(srv.log, os.path.join(OUT, "srv.log"))
            c.__exit__(None, None, None)
    for nm in ("srv.log", "cl.log"):
        p = os.path.join(OUT, nm)
        if os.path.exists(p):
            txt = open(p, encoding="latin-1", errors="replace").read()
            print(nm, "Cache full", txt.count("Cache full"), "unknown anim", len(re.findall(r"unknown anim", txt, re.I)),
                  "Script Error", txt.count("Script Error"), "FLDEATH", txt.count("FLDEATH"))
    bad, _mine, _t = T.scan_errors(os.path.join(OUT, "srv.log"))
    print("rc", rc, "script errors total", len(bad))
    for l in bad[:12]:
        print("  ", l)
    return rc


if __name__ == "__main__":
    sys.exit(main())
