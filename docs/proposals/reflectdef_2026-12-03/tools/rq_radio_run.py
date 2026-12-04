#!/usr/bin/env python3
r"""rq_radio_run.py - in-game QA of the GRAPHICS option radio's REFLECTIONS page (flat radio room and 3D attic twin) on a
PRIVATE client, G:\mohaa-rdradio (exe/DLLs copied from the reflectdef QA client G:\mohaa-reflect = the reflectdef-eng
cgame/renderer, AUTO -> Real + You). basepath = the GOG tree read-only; own home; the branch's files ride in ONE override
pk3 + the staged menus3d pk3 in that home. Started ONLY by harness_window.launch_background (1920x1080 test screen, never
focused, guard + job object, enforce), muted, in_mouse 0, in_gamepad 0.

Every command a step runs is READ from the built menus (the flat ui/hzm_radio_graphics.urc and the staged pk3's 3D twin),
so the test exercises the shipped strings. After each step: an engine screenshot and the four cvars echoed to the log.

    python rq_radio_run.py setup | flat | flat_c | attic | all
Results: H:\hzm_work\reflectdef\qa\radio\<case>\ (jpg stills, qconsole.log, result.json) - local only.
"""
import json, os, re, shutil, sys, time, zipfile

os.environ["HZM_TEST_RES"] = "1920x1080"
sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import harness_window as hw  # noqa: E402
from PIL import Image  # noqa: E402

GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
CL = r"G:\mohaa-rdradio"
SRC_CL = r"G:\mohaa-reflect"
HOME = os.path.join(CL, "home")
MT = os.path.join(HOME, "maintt")
MOD = r"H:\hzm_work\wt_reflectdef_mod"
M3D = os.environ.get("RQ_M3D") or r"H:\hzm_work\reflectdef\zzzzzzzzzzzzzz_hzm_menus3d.pk3"
OVR = "zzzzzzzzzzzzzzzzzzzzzzzz_rdradio.pk3"
OVR_FILES = ["ui/hzm_radio_graphics.urc", "scripts/hzm_radio.shader"]
RUNS = r"H:\hzm_work\reflectdef\qa\radio"
CVS = ["r_hzmReflect", "r_hzmWaterShore", "r_hzmWaterRipples", "r_hzmWaterCaustics", "ui_hzmRadPage"]
MUTE = ["set s_volume 0", "set s_musicvolume 0", "set s_ambientvolume 0", "set in_gamepad 0", "set in_joystick 0",
        "set in_mouse 0", "set in_nograb 1", "set com_maxfps 60"]


def rd(t):
    return t.decode("latin-1").replace("\r\n", "\n")


def flat_urc():
    return rd(open(os.path.join(MOD, "ui", "hzm_radio_graphics.urc"), "rb").read())


def twin_urc():
    with zipfile.ZipFile(M3D) as z:
        return rd(z.read("ui/hzm_radio3d_graphics.urc")), rd(z.read("ui/hzm_menus3d.urc"))


def cmd(urc, widget):
    m = re.search(r'resource\n\w+\n\{\n\tname "%s"\n.*?\n\tstuffcommand "([^"]*)"\n' % re.escape(widget), urc, re.S)
    if not m:
        m = re.search(r'resource\n\w+\n\{\nname "%s"\n.*?\nstuffcommand "([^"]*)"\n' % re.escape(widget), urc, re.S)
    assert m, widget
    return m.group(1)


def setup():
    os.makedirs(MT, exist_ok=True)
    for f in os.listdir(SRC_CL):
        p = os.path.join(SRC_CL, f)
        if os.path.isfile(p) and f.lower().endswith((".exe", ".dll")):
            shutil.copyfile(p, os.path.join(CL, f))
    shutil.copyfile(M3D, os.path.join(MT, os.path.basename(M3D)))
    with zipfile.ZipFile(os.path.join(MT, OVR), "w", zipfile.ZIP_STORED) as z:
        for f in OVR_FILES:
            z.write(os.path.join(MOD, f), f)
    print("setup:", CL, "menus3d + override", OVR_FILES)


def state(tag):
    return ["echo ^~^~^ RQ state %s" % tag] + CVS


def shots(spec, tag):
    L = []
    for name, cmds in spec:
        L += cmds + ["wait 900"] + state(name) + ["screenshot rq_%s_%s" % (tag, name), "wait 600"]
    return L


def chain(stages):
    """[2026-12-03] A long boot cfg with `wait`s cannot drive the attic: `uiafter` (the attic's own timing, cl_ui.cpp
    UI_After_f -> UIWindowManager::QueueAfter) STUFFS its command at the END of the command buffer, so while the boot cfg
    still sits there waiting, every queued fly / pushmenu / fade runs only after the whole script (the shipped pk3 shows the
    same). So the steps chain through uiafter themselves: stage i = its commands, then `uiafter <d> exec rq_c<i+1>.cfg`;
    the buffer is empty between stages, exactly as when a player clicks. Returns the boot lines (BOOT + exec stage 0)."""
    for i, (cmds, d) in enumerate(stages):
        nxt = ["uiafter %.2f exec rq_c%d.cfg" % (d, i + 1)] if i + 1 < len(stages) else ["echo ^~^~^ RQ done", "uiafter 1.0 quit"]
        open(os.path.join(MT, "rq_c%d.cfg" % i), "w", newline="\n").write("\n".join(list(cmds) + nxt) + "\n")
    return BOOT + ["exec rq_c0.cfg"]


def chain_shots(spec, tag):
    st = []
    for name, cmds in spec:
        st.append((cmds, 0.9))
        st.append((state(name) + ["screenshot rq_%s_%s" % (tag, name)], 0.6))
    return st


def run_client(tag, lines, out, sets, timeout=300):
    for f in os.listdir(MT):
        if f.lower().endswith(".pid") or f == "qconsole.log":
            os.remove(os.path.join(MT, f))
    shots_dir = os.path.join(MT, "screenshots")
    shutil.rmtree(shots_dir, ignore_errors=True)
    open(os.path.join(MT, "rq_boot.cfg"), "w", newline="\n").write("\n".join(lines) + "\n")
    base = [("com_target_game", "2"), ("fs_basepath", GOG), ("fs_homepath", HOME), ("cl_renderer", "opengl2"),
            ("r_mode", "-1"), ("r_customwidth", "1920"), ("r_customheight", "1080"), ("r_fullscreen", "0"),
            ("developer", "0"), ("logfile", "2"), ("in_gamepad", "0"), ("in_joystick", "0"), ("in_mouse", "0"),
            ("in_nograb", "1"), ("s_volume", "0"), ("name", "RQ_Radio")] + list(sets)
    args = [os.path.join(CL, "openmohaa.exe")]
    for k, v in base:
        args += ["+set", k, v]
    args += ["+exec", "rq_on.cfg", "+exec", "rq_boot.cfg"]
    d = hw.test_display()
    args, late = hw.apply_policy(args, width=1920, height=1080, display=d)
    open(os.path.join(MT, "rq_on.cfg"), "w", newline="\n").write("\n".join(MUTE + late) + "\n")
    c = hw.launch_background(args[0], args[1:], CL, policy=False, display=d, below_normal=True, watch_audio=True,
                             enforce=True, log=lambda *a: None)
    t0 = time.time()
    log = os.path.join(MT, "qconsole.log")
    try:
        while c.alive() and time.time() - t0 < timeout:
            time.sleep(2)
    finally:
        viol = c.report() if hasattr(c, "report") else None
        if c.alive():
            try:
                c.close()
            except Exception:  # noqa: BLE001
                pass
    shutil.copyfile(log, os.path.join(out, "qconsole.log"))
    for f in sorted(os.listdir(shots_dir)) if os.path.isdir(shots_dir) else []:
        if f.lower().endswith((".tga", ".jpg")):
            Image.open(os.path.join(shots_dir, f)).convert("RGB").save(os.path.join(out, os.path.splitext(f)[0] + ".jpg"), quality=92)
    return viol


def parse_states(log):
    """{step: {cvar: value}} from the RQ state echoes followed by the engine's cvar prints"""
    st, cur = {}, None
    for line in log.splitlines():
        m = re.search(r"\^~\^~\^ RQ state (\S+)", line)
        if m:
            cur = st.setdefault(m.group(1), {})
            continue
        m = re.search(r'"(r_hzm\w+|ui_hzmRadPage)" is:"([^"]*?)\^?7?"', line)
        if cur is not None and m:
            cur[m.group(1)] = m.group(2).replace("^7", "")
    return st


def steps(u, lay, flat=True):
    """the REFLECTIONS page on layout lay (c / s), from AUTO; every command read from the menu u"""
    n = lambda key, suf: "rGR2%s%s%s" % (key, lay, suf)
    psw = lambda k: cmd(u, "rGRPswS%d%s" % (k, lay))                       # the BAND knob's own click at page k
    return [
        ("p0", ["set ui_hzmRadPage 0"]),
        ("band_to_p1", [psw(0)]),
        ("band_to_p2", [psw(1)]),
        ("auto", ["seta r_hzmReflect -1", "seta r_hzmWaterShore -1", "seta r_hzmWaterRipples -1", "seta r_hzmWaterCaustics -1"]),
        ("knob_from_auto", [cmd(u, n("Reflect", "PSA2"))]),                    # AUTO rests on Real + You; a click steps to Off
        ("knob_off_to_real", [cmd(u, n("Reflect", "PS0"))]),
        ("knob_real_to_you", [cmd(u, n("Reflect", "PS1"))]),
        ("legend_off", [cmd(u, n("Reflect", "PB0"))]),
        ("legend_you", [cmd(u, n("Reflect", "PB2"))]),
        ("shore_off", [cmd(u, n("WShore", "BOff"))]),
        ("ripple_off", [cmd(u, n("WRipple", "BOff"))]),
        ("caustic_on", [cmd(u, n("WCaustic", "BOn"))]),
        ("shore_on", [cmd(u, n("WShore", "BOn"))]),
        ("defaults", [cmd(u, "rGRDefaults")]),
        ("band_to_p0", [psw(2)]),
    ]


EXPECT = {"auto": ("-1", "-1", "-1", "-1"), "knob_from_auto": ("0", "-1", "-1", "-1"), "knob_off_to_real": ("1", "-1", "-1", "-1"),
          "knob_real_to_you": ("2", "-1", "-1", "-1"), "legend_off": ("0", "-1", "-1", "-1"), "legend_you": ("2", "-1", "-1", "-1"),
          "shore_off": ("2", "0", "-1", "-1"), "ripple_off": ("2", "0", "0", "-1"), "caustic_on": ("2", "0", "0", "1"),
          "shore_on": ("2", "1", "0", "1"), "defaults": ("-1", "-1", "-1", "-1")}
PAGES = {"p0": "0", "band_to_p1": "1", "band_to_p2": "2", "band_to_p0": "0"}


def judge(out, res, spec):
    log = open(os.path.join(out, "qconsole.log"), encoding="latin-1").read()
    st = parse_states(log)
    bad = []
    for name, _c in spec:
        s = st.get(name)
        if s is None:
            bad.append((name, "no state"))
            continue
        if name in EXPECT and tuple(s.get(c) for c in CVS[:4]) != EXPECT[name]:
            bad.append((name, s))
        if name in PAGES and s.get("ui_hzmRadPage") != PAGES[name]:
            bad.append((name, s))
        if name not in PAGES and name != "p0" and s.get("ui_hzmRadPage") not in (None, "2"):
            bad.append((name, "page", s))
    res["states"] = st
    res["bad"] = bad
    res["shots"] = sorted(f for f in os.listdir(out) if f.endswith(".jpg"))
    res["log_problems"] = [l.strip()[:200] for l in log.splitlines()
                           if re.search(r"(?i)couldn't|can't find|not found|bad menu|unknown command|script error|WARNING: .*(urc|menu|shader)", l)][:30]
    res["ok"] = not bad and len(res["shots"]) == len(spec) and "RQ done" in log


BOOT = ["set ui_menuRoom 1", "set ui_camslow 1", "wait 9000", "echo ^~^~^ RQ start"]


def case_flat(out, res, lay):
    u = flat_urc()
    spec = steps(u, lay)
    center = "1" if lay == "c" else "0"
    lines = BOOT + ["set ui_menuCenter " + center, "set ui_hzmRadPage 0", "pushmenu hzm_radio_graphics", "wait 2500"] + \
        shots(spec, "flat" + lay) + ["echo ^~^~^ RQ done", "wait 1000", "quit"]
    res["violations"] = run_client("flat", lines, out, [("ui_atticMain", "0"), ("ui_menuCenter", center)])
    judge(out, res, spec)


def case_attic(out, res):
    u, scene = twin_urc()
    m = re.search(r'scenehot "graphics" [^\n]*?"(set ui_atcStop 2;[^"]*)"', scene)
    assert m, "no graphics hot in hzm_menus3d.urc"
    enter = m.group(1)
    spec = steps(u, "s")
    lines = chain([(["set ui_menuCenter 0", "exec ui/hzm_attic_enter.cfg"], 3.5), ([enter], 3.5)] + chain_shots(spec, "attic"))
    res["enter"] = enter
    res["violations"] = run_client("attic", lines, out, [("ui_atticMain", "1"), ("ui_menuCenter", "0")])
    judge(out, res, spec)


def case_diag(out, res):
    """the attic entry alone: shots + the menu-state cvars at a few moments after the graphics hot's own command"""
    _u, scene = twin_urc()
    enter = re.search(r'scenehot "graphics" [^\n]*?"(set ui_atcStop 2;[^"]*)"', scene).group(1)
    probe = lambda t: ["echo ^~^~^ RQ diag %s" % t, "ui_hzmRadFade", "ui_atcStop", "ui_hzmRad3d", "ui_atticMain", "screenshot rq_diag_%s" % t]
    lines = BOOT + ["set ui_menuCenter 0"] + probe("home") + ["exec ui/hzm_attic_enter.cfg", "wait 3500"] + probe("shelf") +         [enter, "wait 400"] + probe("t04") + ["wait 2500"] + probe("t29") + ["listmenus", "wait 500", "echo ^~^~^ RQ done", "quit"]
    res["violations"] = run_client("diag", lines, out, [("ui_atticMain", "1"), ("ui_menuCenter", "0")])
    res["ok"] = True


def main():
    cases = sys.argv[1:] or ["all"]
    if cases == ["all"]:
        cases = ["setup", "flat", "flat_c", "attic"]
    rc = 0
    for case in cases:
        if case == "setup":
            setup()
            continue
        out = os.path.join(RUNS, case)
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(out)
        res = {"case": case, "t": time.strftime("%Y-%m-%d %H:%M:%S")}
        t0 = time.time()
        if case == "flat":
            case_flat(out, res, "s")
        elif case == "flat_c":
            case_flat(out, res, "c")
        elif case == "attic":
            case_attic(out, res)
        elif case.startswith("diag"):
            case_diag(out, res)
        res["secs"] = int(time.time() - t0)
        json.dump(res, open(os.path.join(out, "result.json"), "w"), indent=1, default=str)
        print(case, "ok" if res.get("ok") else "FAIL", "bad", res.get("bad"), "problems", res.get("log_problems"), "shots", len(res.get("shots", [])))
        rc |= 0 if res.get("ok") else 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
