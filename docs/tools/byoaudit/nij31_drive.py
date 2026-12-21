"""[bug-13507 v1.10.110] the absence gate's walk for coop_fl_3_1 (Nijmegen), moved into the repo from rel1109/drive31_109.py
(= flwire's copy of nij31 run31p.py). The route walk (absence_gate.walk) cannot drive Nijmegen; its spawn audit judges the
three drives below instead, concatenated:
  python -u -I nij31_drive.py <folder> <out>/<s> nij31_steps/steps31<s>.json coop_dev=1,coop_fl31God=1     for s in w x y
  then: absence_gate.py run --maps coop_fl_3_1 ... --walk coop_fl_3_1=<the three server_qconsole.log, concatenated>
<folder> = a harness folder with the build's binaries and srvhome / home maintt holding the release paks + the 3_1 disc paks
(hard links; setup as rel1109/setup31_109.py). w = completion drive, x / y = the spawn-starter tours."""
"""nij31 mission drive (pass 3: steps may carry "rcon" server commands): a private dedicated server on coop_fl_3_1 and ONE muted background client (secondary screen,
in_gamepad 0 - byoclient), between screen_slot acquire / release. The client walks the mission by dev teleports:
the start (fog, Tarver), the eight charges under the bridge (+use held at each), the tower, the AA gun, the escape
trigger. LOCAL ONLY output under <out dir>. Only the PIDs started here are stopped.
usage: nij31_drive.py <folder> <out dir> <steps.json> [extra server sets k=v,...]"""
import os, re, subprocess, sys, time, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import byoclient

CL = sys.argv[1]
OUT = sys.argv[2]
STEPS = json.load(open(sys.argv[3]))
EXTRA = [tuple(kv.split("=", 1)) for kv in sys.argv[4].split(",")] if len(sys.argv) > 4 and sys.argv[4] else []
PORT = 12597
SLOT = os.environ.get("HZM_SCREEN_SLOT", r"H:\hzm_work\screen_slot.py")
VK_F10 = 0x79
os.makedirs(OUT, exist_ok=True)
os.environ["BYO_CLIENT"] = CL


# [flwire-19 guard] the harness homes must hold only what a drive means to load: abort before the drive on any top-level
# file in a pak dir that is not *.pk3 / *.cfg (the engine's own qconsole.log and *.pid excepted), on any loose .scr
# under them (it overrides every pak), and on any pak carrying a coop_fl_3_1_tour*.scr test harness
def home_guard():
    import zipfile
    bad = []
    for home in ("srvhome", "home"):
        d = os.path.join(CL, home, "maintt")
        for n in os.listdir(d):
            f = os.path.join(d, n)
            if os.path.isdir(f):
                for r, _ds, fs in os.walk(f):
                    bad += [os.path.join(r, x) + " (loose script)" for x in fs if x.lower().endswith(".scr")]
                continue
            low = n.lower()
            if low in ("qconsole.log",) or low.endswith(".pid"):
                continue
            if not (low.endswith(".pk3") or low.endswith(".cfg")):
                bad.append(f + " (not *.pk3 / *.cfg)")
                continue
            if low.endswith(".pk3"):
                try:
                    names = zipfile.ZipFile(f).namelist()
                except Exception as e:
                    bad.append(f + " (unreadable pak: %s)" % e)
                    continue
                bad += [f + " :: " + x + " (tour harness)" for x in names
                        if re.search(r"coop_fl_3_1_tour[^/]*\.scr$", x, re.I)]
    if bad:
        print("HOME GUARD: abort before the drive\n  " + "\n  ".join(bad), flush=True)
        raise SystemExit(4)
    print("home guard: clean", flush=True)


home_guard()


def slot(*a):
    return subprocess.run([sys.executable, "-I", SLOT] + list(a), capture_output=True, text=True).stdout.strip()



def aimface(aim, t):
    """face command from aim["cam"] toward aim["track"] at time t (rows [t, x, y, z], linear between them)"""
    import math
    tr = aim["track"]
    p = tr[-1][1:]
    for a, b in zip(tr, tr[1:]):
        if a[0] <= t <= b[0]:
            f = (t - a[0]) / max(1e-6, b[0] - a[0])
            p = [a[k] + (b[k] - a[k]) * f for k in (1, 2, 3)]
            break
    if t < tr[0][0]:
        p = tr[0][1:]
    cx, cy, cz = aim["cam"]
    dx, dy, dz = p[0] - cx, p[1] - cy, p[2] - (cz + 80)
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = -math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return "face %.1f %.1f 0" % (pitch, yaw)

def cam(c, lines):
    open(os.path.join(c.maintt, "nij31cam.cfg"), "w", newline="\n").write("\n".join(lines) + "\n")
    c.c.post_key(VK_F10)


print(slot("acquire", "flwire", "30", "flwire 3_1 completion drive (dedicated + 1 muted client)"), flush=True)
shots = []
try:
    with byoclient.Server("coop_fl_3_1", sets=[("coop_flmTrace", "2")] + EXTRA, port=PORT) as srv:
        ok = srv.wait(r"FL31 spawn|Spawning Entities Done", 420)
        t_srv = time.time()
        print("server loaded:", bool(ok), flush=True)
        c = byoclient.Client("coop_fl_3_1", connect="127.0.0.1:%d" % PORT, name="nij31", port=PORT + 1, w=960, h=540,
                             sets=[("cheats", "1")], cfg=["set r_gamma %s" % os.environ.get("NIJ31_GAMMA", "1.7"), "bind F10 \"exec nij31cam.cfg\""])
        with c:
            time.sleep(15)
            print("joined:", byoclient.join_client(srv, c, "nij31", 300), flush=True)
            for k, st in enumerate(STEPS):
                c.check()
                lines = list(st.get("cfg", []))
                if st.get("shot"):
                    lines.append("screenshot %s" % st["shot"])
                    shots.append(st["shot"])
                for sq in st.get("seq", []):
                    for ln in sq[0]:
                        if ln.startswith("screenshot "):
                            shots.append(ln.split()[1])
                    cam(c, list(sq[0]))
                    time.sleep(float(sq[1]))
                # [flwire-21] closed-loop walk: viewpos -> face the next waypoint -> a short +forward pulse; a leg ends
                # within 20u of its waypoint, or as a STALL after 6 pulses that each moved < 4u (crouch: "+movedown" held)
                if st.get("walkto"):
                    import math
                    pre = ["+movedown"] if st.get("crouch") else []
                    post = ["-movedown"] if st.get("crouch") else []
                    def vpos():
                        n0 = len(c.text())
                        cam(c, ["viewpos"])
                        tw = time.time()
                        while time.time() - tw < 3:
                            m = re.findall(r"\((-?\d+) (-?\d+) (-?\d+)\) : ", c.text()[n0:])
                            if m:
                                return [float(v) for v in m[-1]]
                            time.sleep(0.05)
                        return None
                    for wp in st["walkto"]:
                        slow, res = 0, "timeout"
                        p0 = vpos()
                        for _i in range(80):
                            if p0 is None:
                                res = "no viewpos"
                                break
                            dx, dy = wp[0] - p0[0], wp[1] - p0[1]
                            if math.hypot(dx, dy) < 20:
                                res = "reached"
                                break
                            cam(c, pre + ["face 10 %.1f 0" % math.degrees(math.atan2(dy, dx)), "+forward"])
                            time.sleep(float(st.get("pulse", 0.15)))
                            cam(c, ["-forward"] + post)
                            time.sleep(0.1)
                            p1 = vpos()
                            if p1 is not None and math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 4:
                                slow += 1
                                if slow >= 6:
                                    # [flwire 2026-12-18] n31 wedged on a newel post corner at a stair foot: before a
                                    # STALL, sidestep left, right, then back once each (as xnb68c), then retry
                                    sd = getattr(vpos, "sd", 0)
                                    if st.get("sidestep") and sd < 3:
                                        vpos.sd = sd + 1
                                        cam(c, [("+moveleft", "+moveright", "+back")[sd]])
                                        time.sleep((0.3, 0.6, 0.4)[sd])
                                        cam(c, [("-moveleft", "-moveright", "-back")[sd]])
                                        time.sleep(0.1)
                                        print("  sidestep %d at %s" % (sd, p1), flush=True)
                                        slow = 0
                                        p0 = vpos()
                                        continue
                                    res = "STALL"
                                    break
                            else:
                                slow = 0
                            p0 = p1
                        vpos.sd = 0
                        print("walkto %s -> %s at %s" % (wp, res, p0), flush=True)
                        if res == "STALL" and st.get("stallshot"):
                            # [flwire 2026-12-18] one still per stall (was one name, overwritten)
                            nst = getattr(vpos, "nst", 0) + 1
                            vpos.nst = nst
                            cam(c, ["screenshot %s_stall%02d" % (st["stallshot"], nst)])
                            shots.append("%s_stall%02d" % (st["stallshot"], nst))
                            time.sleep(1.5)
                        # [flwire 2026-12-18, coordinator] squad-block check: on a STALL wait stallhold s and retry the
                        # waypoint once, so a transient squadmate in the way is told apart from a lasting block
                        if res == "STALL" and st.get("stallhold"):
                            time.sleep(float(st["stallhold"]))
                            p0 = vpos()
                            res2, slow = "timeout", 0
                            for _i in range(80):
                                if p0 is None:
                                    break
                                dx, dy = wp[0] - p0[0], wp[1] - p0[1]
                                if math.hypot(dx, dy) < 20:
                                    res2 = "reached"
                                    break
                                cam(c, pre + ["face 10 %.1f 0" % math.degrees(math.atan2(dy, dx)), "+forward"])
                                time.sleep(float(st.get("pulse", 0.15)))
                                cam(c, ["-forward"] + post)
                                time.sleep(0.1)
                                p1 = vpos()
                                if p1 is not None and math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 4:
                                    slow += 1
                                    if slow >= 6:
                                        res2 = "STALL"
                                        break
                                else:
                                    slow = 0
                                p0 = p1
                            print("walkto %s -> after %ss hold: %s at %s" % (wp, st["stallhold"], res2, p0), flush=True)
                tb = st.get("burst")
                if tb and len(tb) > 3:
                    if lines:
                        cam(c, lines)
                        lines = []
                    rcf = int(st.get("rcon_frame", 0))
                    rcs = list(st.get("rcon", []))
                    st = dict(st)
                    st["rcon"] = []
                    if rcf <= 0:
                        for rc in rcs:
                            srv.rcon(rc)
                    if st.get("after"):
                        tw = time.time()
                        while time.time() - tw < 90 and not re.search(st["after"], srv.text()):
                            time.sleep(0.25)
                        print("burst %s: after '%s' %.1f s" % (tb[0], st["after"], time.time() - tw), flush=True)
                    t0 = time.time()
                    for j in range(int(tb[1])):
                        if rcf > 0 and j == rcf:
                            for rc in rcs:
                                srv.rcon(rc)
                        fl = []
                        if st.get("aim"):
                            fl.append(aimface(st["aim"], time.time() - t0 + float(st["aim"].get("lag", 0))))
                        fl.append("screenshot %s_%02d" % (tb[0], j))
                        cam(c, fl)
                        shots.append("%s_%02d" % (tb[0], j))
                        time.sleep(float(tb[3]))
                elif tb:
                    # [pass 3] a GIF burst: prefix, frames, client frames between shots
                    bp, bn, bw = tb[:3]
                    for j in range(int(bn)):
                        lines.append("screenshot %s_%02d" % (bp, j))
                        lines.append("wait %d" % int(bw))
                        shots.append("%s_%02d" % (bp, j))
                if lines:
                    cam(c, lines)
                for rc in st.get("rcon", []):
                    srv.rcon(rc)
                time.sleep(float(st.get("sleep", 10)))
                s = srv.text()
                if time.time() - t_srv > 30 and re.search(r"\^~\^~\^ TOUR ", s):     # [flwire-19 guard]
                    print("TOUR line in the server log after 30 s: a tour harness is loaded - drive aborted", flush=True)
                    raise SystemExit(5)
                print("step %d %s: obj=%d fog=%d text=%d" % (k, st.get("note", ""), len(re.findall("FLM obj ", s)),
                      len(re.findall("FLM fog ", s)), len(re.findall("FLM (text|prompt) ", s))), flush=True)
                if "Server crashed" in s:
                    print("SERVER CRASHED", flush=True)
                    break
            time.sleep(4)
            for sh in shots:
                c.grab(sh, OUT)
            c.keep_log(os.path.join(OUT, "client_qconsole.log"))
        open(os.path.join(OUT, "server_qconsole.log"), "w", encoding="latin-1").write(srv.text())
finally:
    print(slot("release", "flwire"), flush=True)
s = open(os.path.join(OUT, "server_qconsole.log"), encoding="latin-1").read()
rep = {k: len(re.findall(p, s)) for k, p in [("script_errors", r"Script Error"), ("flm_obj", r"FLM obj "),
       ("flm_soldier", r"FLM soldier o\d+ "), ("flm_own", r"FL31 axis "), ("flm_died", r"FLM soldier o\d+ died"),
       ("flm_trig", r"FLM trig "), ("flm_fog", r"FLM fog "), ("flm_text", r"FLM text "), ("flm_end", r"FLM end level"),
       ("flm_untranslated", r"FLM native \d+ not translated"), ("ladder_down", r"FLSET ladder \d+ down"), ("ladder_top", r"FLSET ladder \d+ top"), ("health", r"FL31 health rec"), ("ally", r"FL31 ally "), ("active", r"active=1"), ("mesh", r"FLM mesh o"), ("mover", r"FLM mover o\d+ \S+ path"), ("motion", r"FLM motion o"), ("complete", r"FLMISSION complete"), ("obj_done", r"FLM obj \d+ state 1")]}
json.dump(rep, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
print(rep)
