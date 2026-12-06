#!/usr/bin/env python3
r"""[flsnd 2026-12-06] in-game listen of the disc weapon-switch sounds (FIDELITY SX20) and the stick grenade throw (SX2),
LOCAL ONLY: private run folder H:/hzm_work/flsnd/run, audio to a WAV only (OpenAL Soft wave writer).
The caller holds screen_slot.   listen_test.py <tag> <guns pk3> <bodies dir>
The player gets the four converted guns (give), then switches between them every GAP s (use "<name>") and throws the
stick grenade twice; the wall-clock time of every command is kept (events.json). listen_sync.py finds each disc clip in
the WAV (pitch-searched NCC) and fits the WAV clock to the command clock."""
import json, os, re, shutil, sys, time, zipfile
sys.path.append(r"C:/Users/curry/AppData/Roaming/Python/Python314/site-packages")
sys.path.insert(0, r"H:\hzm_work\squadcmd")
import sqtest as T  # noqa: E402
import harness_window as hw  # noqa: E402

ROOT = "H:/hzm_work/flsnd"
TAG, GUNS, BODIES = sys.argv[1], sys.argv[2], sys.argv[3]
LV = os.environ.get("LT_LEVEL", "1_1")
OUT = os.path.join(ROOT, "out", "listen_" + TAG)
T.FOLDER = os.path.join(ROOT, "run")
T.EA = "coop_fl_" + LV
T.SRV_PORT, T.CL_PORT = 13785, 13786
OVL = "zzzzzzzzzzzz_flsnd_bodies.pk3"
CODE = ["H:/hzm_work/flsnd/codepaks/zzzzzz_co-op_hzm_mod_code.pk3",
        "H:/hzm_work/flsnd/codepaks/zzzzzz_co-op_hzm_mod_code_int101.pk3"]
LPAK = "H:/hzm_work/flsnd/audit/trace/zzzz_coop_fl_%s.pk3" % LV
VOL = ["0"]
GAP = float(os.environ.get("LT_GAP", "3.0"))
GUNSET = [("models/weapons/byo/colt45_fl.tik", "Colt 45 (Frontline)", "colt"),
          ("models/weapons/byo/m1_garand_fl.tik", "M1 Garand (Frontline)", "m1"),
          ("models/weapons/byo/m2frag_grenade_sp_start_fl.tik", "Frag Grenade (Frontline)", "frag"),
          ("models/weapons/byo/steilhandgranate_start_fl.tik", "Stielhandgranate (Frontline)", "stick")]
# [test only] one grenade at a time (MOHAA keeps one grenade weapon: the second give is refused)
GUNSET = [g for g in GUNSET if g[2] in os.environ.get("LT_KEYS", "colt,m1,frag,stick").split(",")]
# [test only] the mod's own switch / grab foley and body movement silenced (same paths, the overlay wins), so the disc
# clip is not masked in the WAV by the sounds that start in the same frame
MUTE = ["sound/weapons/foley/pistolforward1.wav", "sound/weapons/foley/mgforward1.wav",
        "sound/weapons/foley/grenadeforward1.wav", "sound/weapons/foley/rifleforward1.wav", "sound/weapons/foley/smgforward1.wav"] +     ["sound/coop_gunfoley/%s_grab_%02d.wav" % (k, i) for k in ("pistol", "rifle", "smg", "grenade", "heavy") for i in range(1, 7)] +     ["sound/characters/body_mvmt_%02d.wav" % i for i in range(1, 9)] + ["sound/characters/body_mvmtgear_%02d.wav" % i for i in range(1, 9)]


def cstep(c, lines, timeout=120):
    T.N[0] += 1
    mk = "LTSTEP_%d_done" % T.N[0]
    open(os.path.join(c.maintt, "byostep.cfg"), "w", newline="\n").write(
        "\n".join(["set s_musicvolume 0", "set s_ambientvolume 0"] + list(lines) + ["set s_volume " + VOL[0], "echo " + mk]) + "\n")
    start = len(c.text())
    t = time.time()
    while time.time() - t < timeout:
        c.c.post_key(0x77)
        if c.wait(re.escape(mk), 10, max(0, start - 10)):
            return time.time()
    raise RuntimeError("step timed out: %s" % lines[:3])


T.cstep = cstep


def ucmd(n):
    return "useweaponclass " + n[6:] if n.startswith("class:") else 'use "%s"' % n


def audio_env(wav):
    ini = os.path.splitext(wav)[0] + "_alsoft.ini"
    open(ini, "w", newline="\r\n").write("\n".join(["[general]", "drivers=wave", "frequency=44100", "channels=stereo",
                                                     "output-limiter=false", "sample-type=int16", "[wave]",
                                                     "file=%s" % wav.replace("\\", "/"), ""]))
    return {"ALSOFT_DRIVERS": "wave", "ALSOFT_CONF": ini}


def setup():
    pk = os.path.join(T.FOLDER, "paks")
    os.makedirs(pk, exist_ok=True)
    with zipfile.ZipFile(os.path.join(pk, OVL), "w", zipfile.ZIP_DEFLATED) as z:
        for fn in os.listdir(BODIES):
            if fn.endswith(".txt"):
                z.write(os.path.join(BODIES, fn), "models/weapons/byo/body/" + fn)
        import io as _io, wave as _wave
        b = _io.BytesIO(); ww = _wave.open(b, "wb"); ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(22050)
        ww.writeframes(bytes(4410)); ww.close()
        z.write(os.path.join(ROOT, "tools", "hzm_listen.scr"), "anim/hzm_listen.scr")
        for q in MUTE:
            z.writestr(q, b.getvalue())
    for h in ("srvhome", "home"):
        mt = os.path.join(T.FOLDER, h, "maintt")
        os.makedirs(mt, exist_ok=True)
        for fn in os.listdir(mt):
            if fn.lower().endswith(".pk3"):
                os.remove(os.path.join(mt, fn))
        shutil.copyfile(os.path.join(pk, OVL), os.path.join(mt, OVL))
        shutil.copyfile(GUNS, os.path.join(mt, os.path.basename(GUNS)))
        shutil.copyfile(LPAK, os.path.join(mt, "zzzz_coop_fl_%s.pk3" % LV))
        for c_ in CODE:
            shutil.copyfile(c_, os.path.join(mt, os.path.basename(c_)))


def main():
    os.makedirs(OUT, exist_ok=True)
    setup()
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
            ("coop_flMusic", "0"), ("coop_health", "60000")]
    res = {"tag": TAG, "level": LV, "guns": GUNS, "gap": GAP}
    ev = []
    t0 = None
    with T.Srv(T.EA, sets) as srv:
        hw.launch_background = lb
        try:
            c = T.client(1)
            c.__enter__()
            t0 = time.time()           # the client (and its WAV writer) started just before
        finally:
            hw.launch_background = orig
        try:
            res["joined"] = T.join(srv, c, "squad1")
            res["spawned"] = T.spawn_in(srv, c, "squad1")
            time.sleep(2)
            T.cstep(c, ["god", "notarget", "set s_show_sounds 1", "com_maxfps 60"])
            k0_ = len(srv.text())
            srv.wait(r"KITGIVE player=squad1", 40, start=0, clients=(c,))     # the coop kit first, then our gives
            time.sleep(3)
            pre = [x for x in os.environ.get("LT_PRE", "").split(";") if x]
            if "stick" in os.environ.get("LT_KEYS", ""):
                pre.append("testthread anim/hzm_listen.scr stick")
            T.cstep(c, pre + ["give %s" % g[0] for g in GUNSET])
            time.sleep(2)
            VOL[0] = "0.8"
            kc = len(c.text())
            T.cstep(c, [])
            time.sleep(2.0)
            have = [g[2] for g in GUNSET]
            order = [k for k in ["colt", "m1", "frag", "stick", "colt", "m1", "stick", "colt", "frag", "m1"] if k in have]
            names = {k: n for _p, n, k in GUNSET}
            names.update(dict(x.split("=", 1) for x in os.environ.get("LT_NAMES", "").split(";") if x))
            for k in order:
                t = T.cstep(c, [ucmd(names[k])])
                ev.append({"kind": "switch", "gun": k, "t": t - t0})
                time.sleep(GAP)
            # [dry] LT_FIRE=n: n taps of fire on the gun LT_FIREGUN (its reserve emptied by hzm_listen.scr dry): the clip
            # runs out, then each tap is a dry fire (Weapon noammosound = the disc's event 31 click, FIDELITY SX23)
            if os.environ.get("LT_FIRE"):
                T.cstep(c, [ucmd(names[os.environ.get("LT_FIREGUN", "colt")])])
                time.sleep(GAP)
                for _ in range(int(os.environ["LT_FIRE"])):
                    t = T.cstep(c, ["+attackprimary"])
                    time.sleep(0.08)
                    T.cstep(c, ["-attackprimary"])
                    ev.append({"kind": "fire", "gun": os.environ.get("LT_FIREGUN", "colt"), "t": t - t0})
                    time.sleep(0.6)
            # [bash] LT_BASH=n: n melee strikes (+attacksecondary) on each gun of LT_BASHGUNS (FIDELITY SX26)
            for g_ in [x for x in os.environ.get("LT_BASHGUNS", "").split(",") if x]:
                T.cstep(c, [ucmd(names[g_])])
                time.sleep(GAP)
                for _ in range(int(os.environ.get("LT_BASH", "0"))):
                    t = T.cstep(c, ["+attacksecondary"])
                    time.sleep(0.08)
                    T.cstep(c, ["-attacksecondary"])
                    ev.append({"kind": "bash", "gun": g_, "t": t - t0})
                    time.sleep(1.6)
            # the stick grenade throws (tap: the disc sends 26 at the release; MOHAA's throw alias at the fire anim)
            for _ in range(2 if "stick" in have else 0):
                T.cstep(c, [ucmd(names["stick"])])
                time.sleep(GAP)
                t = T.cstep(c, ["+attackprimary"])
                time.sleep(0.1)
                T.cstep(c, ["-attackprimary"])
                ev.append({"kind": "throw", "gun": "stick", "t": t - t0})
                time.sleep(GAP + 3.0)
            VOL[0] = "0"
            T.cstep(c, [])
            snd = re.findall(r"S_StartSound: (\S+)", c.text()[kc:])
            cnt = {}
            for s_ in snd:
                cnt[s_] = cnt.get(s_, 0) + 1
            res["sounds"] = sorted(cnt.items(), key=lambda x: -x[1])[:40]
        finally:
            try:
                shutil.copyfile(c.log, os.path.join(OUT, "cl.log"))
            except Exception:
                pass
            c.__exit__(None, None, None)
        shutil.copyfile(srv.log, os.path.join(OUT, "srv.log"))
    bad, _m, _t = T.scan_errors(os.path.join(OUT, "srv.log"))
    res["script_errors"] = len(bad)
    res["bad_sample"] = list(bad)[:8]
    res["events"] = ev
    json.dump(res, open(os.path.join(OUT, "run.json"), "w"), indent=1)
    for k, v in res.items():
        print(k, v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
