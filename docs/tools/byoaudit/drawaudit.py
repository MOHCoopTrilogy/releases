#!/usr/bin/env python3
"""drawaudit - DRAW audit of a converted own-disc map, in the live engine: does every converted entity that should be
seen really draw? Born of bug-11583 (the Sealed Orders jeep ran its whole script but never drew: entity numbering).
Also takes the fixed REFERENCE STILLS (refstills) in the same client session. Our code; every still and log it writes
contains converted disc content: LOCAL ONLY (never git, releases, updater or servers).

  python drawaudit.py <map> <outdir> [--folder H:\\hzm_work\\absence\\client] [--limit N] [--no-stills]

Needs the HZM renderer_opengl2.dll with the draw-audit hooks (openmohaa-hzm branch drawaudit-eng,
code/renderergl2/tr_main.c): `r_hzmdrawdump <tag>` logs every refentity the cgame submitted in the next primary view
with its draw-surface count; `r_hzmDrawOnly <entnum>` (cheat) draws that one entity alone.

MANIFEST (what the converter placed that should be drawn), read from the pak:
  - every BSP script_object whose inline model *N has drawn surfaces (set pieces, vehicles, props, crates, panes)
  - characters at their spawns: the map script's own "FLSPAWN load ..." / "FLSPAWN ... atload=1" lines at load
VERDICTS per entity, from a camera put where the DRAWN world gives a clear line to it (mapgeo render rays):
  OK              submitted, draw surfaces > 0, and >= 40 pixels change when it is drawn alone (r_drawworld 0)
  NOT_SUBMITTED   the renderer never got it (cgame/snapshot never sent it, or the script hid it at load; names of
                  the converters' destroyed / broken variants - sobD_, *x<n> - are reported as HIDDEN_VARIANT)
  CULLED          submitted, but it added no draw surface (culled or dropped in the renderer: invisible)
  NO_PIXELS       draw surfaces added, but nothing changes on screen (all-transparent / behind the near plane)
Writes <outdir>/drawaudit.json, drawaudit.tsv, fails_sheet.jpg (a still of every non-OK entity, world on) and, unless
--no-stills, refstills/ + refstills_sheet.jpg (our view at each fixed spot, the emulator reference beside it where
refspots.json names one).
"""
import argparse
import json
import math
import os
import re
import shutil
import struct
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapgeo  # noqa: E402

PAKS = r"H:\hzm_work\rel1092\verify\paks"
EYE = 82.0
DUMP = re.compile(r"\^~\^~\^ DRAWAUDIT (\S+) ent=(\d+) surfs=(\d+) model=(\S+) type=(-?\d+) retype=(\d+) rfx=(\S+) "
                  r"org=(-?[\d.]+) (-?[\d.]+) (-?[\d.]+) parent=(-?\d+)")
LOADSPAWN = [re.compile(r"\^~\^~\^ FLSPAWN load (axis|ally) (\d+) rec \S+ at \( ?(-?[\d.]+) (-?[\d.]+) (-?[\d.]+)"),
             re.compile(r"\^~\^~\^ FLSPAWN (axis|allies|ally) (\d+) at \( ?(-?[\d.]+) (-?[\d.]+) (-?[\d.]+) ?\) atload=1")]
HIDDEN_VARIANT = re.compile(r"(sobD_|_om_\w*?x\d+$|_om_\w*sh\d+$|house_remove|_om_\w*empty)")


# ------------------------------------------------------------------ manifest
MODPAK = r"G:\GOG\Medal of Honor - Allied Assault War Chest\maintt\zzzzzz_co-op_hzm_mod_code.pk3"


def script_hidden(mapname, modpak=MODPAK):
    """targetnames the RELEASED map script hides: `$name hide` anywhere, and the Frontline 1_3 helper
    `fl_om13 "<name>" 0` (= $fl_om_<name> hidden at load). An entity on this list that the renderer never got is
    reported HIDDEN_BY_SCRIPT (info: check it is hidden by the original too), not NOT_SUBMITTED"""
    import zipfile
    try:
        z = zipfile.ZipFile(modpak)
        names = {n.lower(): n for n in z.namelist()}
        t = z.read(names["maps/%s.scr" % mapname.lower()]).decode("latin-1")
    except (OSError, KeyError):
        return set()
    out = set(re.findall(r"\$(\w+) hide\b", t))
    out |= {"fl_om_" + n for n in re.findall(r'fl_om13 "(\w+)" 0', t)}
    # dynamic names: `$( "fl_om_wb" + local.k )` with a `hide` within the next 4 lines (1_1's wall-break frames)
    lines = t.splitlines()
    for i, ln in enumerate(lines):
        for pre in re.findall(r'\$\(\s*"(\w+)"\s*\+', ln):
            if any(re.search(r"\bhide\b", x) for x in lines[i:i + 5]):
                out.add("prefix:" + pre)
    return out


def is_hidden(name, hidden):
    return name in hidden or any(h.startswith("prefix:") and re.fullmatch(re.escape(h[7:]) + r"\d+", name or "")
                                 for h in hidden)


def bsp_manifest(M):
    data = M.read("maps/%s.bsp" % M.mapname)
    lumps = [struct.unpack_from("<ii", data, 12 + 8 * i) for i in range(28)]
    o, l = lumps[mapgeo.L_SURFACES]
    ssz = struct.calcsize("<12i3f9f2if")
    sshader = [struct.unpack_from("<i", data, o + i)[0] for i in range(0, l, ssz)]
    out = []
    for idx, e in enumerate(M.entities):
        if e.get("classname") != "script_object" or not e.get("model", "").startswith("*"):
            continue
        mi = int(e["model"][1:])
        if mi >= len(M.models):
            out.append({"bsp_ent": idx, "model": e["model"], "name": e.get("targetname", ""), "drawn_surfs": 0,
                        "bad_model": True})
            continue
        mm = M.models[mi]
        fs, ns = mm[6], mm[7]
        drawn = 0
        for s in range(fs, fs + ns):
            nm, sf, _cf = M.shaders[sshader[s]]
            if not (sf & (mapgeo.SURF_SKY | mapgeo.SURF_NODRAW)) and "/sky/" not in nm:
                drawn += 1
        org = [float(v) for v in e.get("origin", "0 0 0").split()]
        lo = np.array(mm[0:3]) + org
        hi = np.array(mm[3:6]) + org
        out.append({"bsp_ent": idx, "model": e["model"], "name": e.get("targetname", ""), "drawn_surfs": drawn,
                    "lo": lo.round(1).tolist(), "hi": hi.round(1).tolist()})
    return [m for m in out if m["drawn_surfs"] > 0 or m.get("bad_model")]


NOCLIP_LIM = 8192 - 512 - 16         # q_shared.h MAX_MAP_BOUNDS; bg_pmove.cpp PM_NoclipMove resets past - 512


def vantage(M, lo, hi):
    """(eye, (pitch, yaw)) with a clear DRAWN line to the box centre, from outside the box; None if no spot works"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    c = (lo + hi) / 2
    r = max(24.0, float(np.linalg.norm(hi - lo)) / 2)
    # [sogate 2026-11-24] the camera flies in noclip, and bg_pmove's noclip move puts a player whose origin is
    # >= MAX_MAP_BOUNDS - 512 (7680u) off the centre on any axis back at (0 0 0): every vantage past that (1_1's
    # start crates and cigarette case, x 7850..8080) dumped the view from 0 0 82 = CAMERA_FAILED. Eyes stay inside
    # NOCLIP_LIM; far boxes get longer distances (the drawn-line test below still has to pass)
    far = bool(np.any(np.abs(hi) > NOCLIP_LIM - 48) or np.any(np.abs(lo) > NOCLIP_LIM - 48))
    dists = (r * 1.6 + 48, r * 2.5 + 96, r * 1.2 + 24) + ((r * 4 + 256, r * 5 + 400, r * 6 + 600) if far else ())
    for dist in dists:
        for el in (20.0, 5.0, 40.0, -10.0):
            for az in range(0, 360, 45 if not far else 15):
                a, e = math.radians(az), math.radians(el)
                eye = c + dist * np.array([math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)])
                if np.any(np.abs(eye) > NOCLIP_LIM - EYE):
                    continue
                # the eye must be in open air (player collision) and see the box
                if M.trace(eye, eye + [0, 0, 0.01], (-4, -4, -4), (4, 4, 4))[4]:
                    continue
                L = float(np.linalg.norm(c - eye))
                f = M.render_ray(eye, c)
                if f < 1.0 and f * L < L - r * 0.9:
                    continue
                d = c - eye
                yaw = math.degrees(math.atan2(d[1], d[0]))
                pitch = -math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))
                return eye, (pitch, yaw)
    return None


# ------------------------------------------------------------------ images
def load_img(path):
    from PIL import Image
    return np.asarray(Image.open(path).convert("RGB"), np.int16)


def changed(a, b, thr=8):
    return int((np.abs(a - b).max(2) > thr).sum())


def sheet(items, out, cols=6, w=320, h=180, title=None):
    """items: [(label, path or None, path2 or None)] -> one jpg; a pair is drawn side by side"""
    from PIL import Image, ImageDraw
    if not items:
        return None
    cw = w * (2 if any(i[2] for i in items) else 1)
    rows = (len(items) + cols - 1) // cols
    S = Image.new("RGB", (cols * cw, rows * (h + 18) + (24 if title else 0)), (20, 20, 20))
    D = ImageDraw.Draw(S)
    y0 = 24 if title else 0
    if title:
        D.text((6, 6), title, fill=(255, 255, 255))
    for k, (lab, p1, p2) in enumerate(items):
        x, y = (k % cols) * cw, y0 + (k // cols) * (h + 18)
        for j, p in enumerate((p1, p2)):
            if p and os.path.exists(p):
                im = Image.open(p).convert("RGB")
                im.thumbnail((w, h))
                S.paste(im, (x + j * w, y))
        D.text((x + 4, y + h + 2), lab[:60], fill=(255, 230, 120))
    S.save(out, quality=85)
    return out


# ------------------------------------------------------------------ the run
def refspots(M, mapname):
    """fixed camera spots: player start, every objective position, every 4th trigger (at most ~18) - each looking at the next"""
    cfg = json.load(open(os.path.join(HERE, "refspots.json"))).get(mapname, {})
    if cfg.get("spots"):
        return cfg["spots"]
    t = (M.read("maps/%s_data.scr" % mapname) or b"").decode("latin-1")
    pts = []
    m = re.search(r"level\.(fl|ea)_start = \( (\S+) (\S+) (\S+) \)", t)
    if m:
        pts.append(("start", tuple(float(v) for v in m.group(2, 3, 4))))
    for mm in re.finditer(r'level\.(fl_pos\["(\w+)"\]|ea_ob_pos\[(\d+)\]) = \( (\S+) (\S+) (\S+) \)', t):
        nm = mm.group(2) or ("obj%s" % mm.group(3))
        if nm != "Player":
            pts.append((nm, tuple(float(v) for v in mm.group(4, 5, 6))))
    trig = [(int(mm.group(2)), tuple(float(v) for v in mm.group(3, 4, 5))) for mm in re.finditer(
        r"level\.(fl_trig|ea_trig_pos)\[(\d+)\] = \( (\S+) (\S+) (\S+) \)", t)]
    for k, p in sorted(trig)[::max(4, len(trig) // 18)]:
        pts.append(("trig%d" % k, p))
    spots = []
    for i, (nm, p) in enumerate(pts):
        z, _n, _b = M.ground(p[0], p[1], p[2] + 48, p[2] - 256)
        z = p[2] if z is None else z
        q = pts[(i + 1) % len(pts)][1]
        yaw = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
        spots.append({"name": nm, "eye": [p[0], p[1], z + EYE], "angles": [8.0, round(yaw, 1)]})
    return spots + cfg.get("extra", [])


def step(c, lines, timeout=600):
    """byoclient.Client.step, but a lost rcon packet (UDP: the 2026-11-24 first run stalled 10 minutes on one) is
    re-sent: the cfg echoes a begin marker first, and the exec is repeated until that marker shows"""
    c.n += 1
    b, d = "ABSSTEP_%d_begin" % c.n, "ABSSTEP_%d_done" % c.n
    NL = chr(10)
    open(os.path.join(c.maintt, "byostep.cfg"), "w", newline=NL).write(
        NL.join(["echo " + b, "set s_volume 0", "set s_musicvolume 0"] + list(lines) + ["echo " + d]) + NL)
    start = max(0, len(c.text()) - 10)
    for _ in range(6):
        c.rcon("exec byostep.cfg")
        if c.wait(re.escape(b), 8, start):
            break
    else:
        raise RuntimeError("step never started: %s" % lines[:2])
    if not c.wait(re.escape(d), timeout, start):
        raise RuntimeError("step timed out: %s" % lines[:3])


def dump_at(c, tag, vantage, tries=3, target=None):
    """camera to the vantage, then r_hzmdrawdump until this tag's dump shows, taken from this camera (its view
    origin within 48u, and - with a renderer that prints fwd= - looking within ~25 deg of the target)"""
    eye = np.array(vantage[0])
    lines = cam_lines(*vantage) + ["r_hzmdrawdump " + tag]
    for _ in range(tries):
        start = max(0, len(c.text()) - 10)
        step(c, lines)          # ONE rcon per try (rcon is ~1/s: bug-11404)
        lines = ["wait 600", "face %.1f %.1f 0" % tuple(vantage[1]), "wait 600", "r_hzmdrawdump " + tag]
        m = c.wait(r"DRAWAUDIT %s end" % re.escape(tag), 6, start)
        if not m:
            continue
        txt = c.text()[start:m.end()]
        b = re.search(r"DRAWAUDIT %s begin refents=\d+ time=\d+ view=(-?[\d.]+) (-?[\d.]+) (-?[\d.]+) drops=\d+"
                      r"(?: fwd=(-?[\d.]+) (-?[\d.]+) (-?[\d.]+))?" % re.escape(tag), txt)
        if b and np.linalg.norm(np.array([float(v) for v in b.group(1, 2)]) - eye[:2]) > 48:
            continue
        if b and b.group(4) is not None and target is not None:
            to = np.asarray(target, float) - np.array([float(v) for v in b.group(1, 2, 3)])
            fw = np.array([float(v) for v in b.group(4, 5, 6)])
            if fw.dot(to) / (np.linalg.norm(to) or 1) < 0.9:
                continue
        rows = []
        for mm in DUMP.finditer(txt):
            if mm.group(1) == tag:
                rows.append({"ent": int(mm.group(2)), "surfs": int(mm.group(3)), "model": mm.group(4),
                             "rfx": mm.group(7), "org": [float(v) for v in mm.group(8, 9, 10)],
                             "retype": int(mm.group(6))})
        return rows
    return None


def shoot(c, name, outdir, timeout=8, send=True):
    src = [os.path.join(c.maintt, "screenshots", name + x) for x in (".tga", ".jpg")]
    if send:
        c.rcon("screenshot " + name)
    t = time.time()
    while time.time() - t < timeout:
        for q in src:
            if os.path.exists(q) and os.path.getsize(q) > 0:
                time.sleep(0.3)
                dst = os.path.join(outdir, os.path.basename(q))
                shutil.move(q, dst)
                return dst
        time.sleep(0.2)
    return None


def setpieces(c, M, mapname, man, shots, dumps=14, ts=0.1, hold=75, since=0):
    """[sodraw 2026-11-24] the v1.10.92 gate never framed four pieces that do draw: bomb A lives ~0.5 s (it starts
    late on the bomber's clock), the rockets ~2 s, and the rocket pass starts only after its 45 s hold for the
    Panzer's shots, when the camera had long moved on. So: game time runs at `ts` (timescale, a cheat) while a spot
    plays, and ~1 dump/s sees a piece many times; the camera follows ANY wanted piece not yet seen drawn (the bombs
    are the bomber's children, started at its spot); a spot whose piece has not started is held at timescale 1 up to
    `hold` s for its FLSP start; a spot whose piece already ended is skipped; the first dump that sees a piece drawn
    takes its still (spd_<k>; a bomb or rocket is a few pixels or behind smoke there - the dump is the proof)."""
    t = (M.read("maps/%s_data.scr" % mapname) or b"").decode("latin-1")
    om = dict(re.findall(r'level\.fl_sp_om\[(\d+)\] = "(\w+)"', t))
    at = {k: [float(v) for v in xyz] for k, *xyz in re.findall(r"level\.fl_sp_at\[(\d+)\] = \( (\S+) (\S+) (\S+) \)", t)}
    mot = dict(re.findall(r'level\.fl_sp_motion\[(\d+)\] = "(\w+)"', t))
    model_of = {e["name"]: e.get("model") for e in man if e.get("model")}
    want = {model_of[n]: (k, n) for k, n in om.items() if n in model_of}      # *N -> (sp index, targetname)
    seen = {m: {"k": k, "name": n, "motion": mot.get(k, ""), "dumps": 0, "max_surfs": 0, "orgs": []}
            for m, (k, n) in want.items()}
    by_k = {r["k"]: r for r in seen.values()}
    # a child piece (the bombs) starts the moment its parent's spot fires and lives ~0.4 s of game time: the camera
    # faces the middle of the children's key paths from the start instead of waiting for a dump to find them
    par = dict(re.findall(r'level\.fl_sp_parent\[(\d+)\] = "(\w+)"', t))
    keys = {}
    for nm, i, x, y, z in re.findall(r'level\.fl_mot\["(\w+)"\]\[(\d+)\] = \( (\S+) (\S+) (\S+) \)', t):
        keys.setdefault(nm, []).append((int(i), [float(x), float(y), float(z)]))
    base = {k: [float(v) for v in xyz] for k, *xyz in re.findall(r"level\.fl_sp_base\[(\d+)\] = \( (\S+) (\S+) (\S+) \)", t)}

    def kids_mid(k):
        pts = []
        for kk, pn in par.items():
            if pn == mot.get(k) and keys.get(mot.get(kk)):
                ks = sorted(keys[mot[kk]])
                b = np.array(base.get(kk, [0.0, 0.0, 0.0]))
                pts.append((np.array(ks[0][1]) + np.array(ks[-1][1])) / 2 + b)
        return np.mean(pts, axis=0) if pts else None

    def logged(what, k, since):
        return re.search(r"\^~\^~\^ FLSP %s %s " % (what, k), c.text()[since:]) is not None

    for k in sorted(at, key=int):
        if logged("end", k, since):
            continue                       # played already (a child of an earlier spot, or started by the walk)
        p = at[k]
        eye = [p[0], p[1], p[2] + EYE + 48]
        mark = len(c.text())
        km = kids_mid(k)
        # [sogate 2026-11-24] a spot with child pieces runs 3x slower still: bomb A lived ~2 s of wall time at 0.1
        # (FLSP start 3 -> end 3), one dump at most, and two of three runs never framed it (SP_NEVER_SEEN)
        tsk = ts / 3 if km is not None else ts
        step(c, ["timescale %g" % tsk, "wait 300"])          # its own step: in the same cfg as the tele it was late
        face = []
        if km is not None:
            d = km - np.array(eye)
            face = ["face %.1f %.1f 0" % (-math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))), math.degrees(math.atan2(d[1], d[0])))]
        step(c, ["tele %.0f %.0f %.0f" % (p[0], p[1], p[2] + 48)] + face + ["wait 300"])
        if not logged("start", k, mark):
            step(c, ["timescale 1"])
            t0 = time.time()
            while time.time() - t0 < hold and not logged("start", k, mark):
                time.sleep(0.5)
            step(c, ["timescale %g" % tsk])
        aim = None
        for i in range(dumps * 3):
            tag = "sp%s_%d" % (k, i)
            lines = (["face %.1f %.1f 0" % aim, "wait 200"] if aim else []) + ["r_hzmdrawdump " + tag]
            start = max(0, len(c.text()) - 10)
            step(c, lines)
            m = c.wait(r"DRAWAUDIT %s end" % re.escape(tag), 5, start)
            if not m:
                continue
            txt = c.text()[start:m.end()]
            aim, pend, new, few = None, False, [], None
            for mm in DUMP.finditer(txt):
                if mm.group(1) != tag or mm.group(4) not in seen:
                    continue
                r = seen[mm.group(4)]
                was = r["max_surfs"]
                r["dumps"] += 1
                r["max_surfs"] = max(r["max_surfs"], int(mm.group(3)))
                org = [float(v) for v in mm.group(8, 9, 10)]
                r["orgs"].append(org)
                if was == 0 and r["max_surfs"] > 0:
                    new.append(r["k"])
                # follow what is not yet seen drawn, the least-dumped first (bomb A is in frame ~2 s even slowed)
                if r["max_surfs"] == 0 and (few is None or r["dumps"] < few or (r["dumps"] == few and r["k"] == k)):
                    pend, few = True, r["dumps"]
                    d = np.array(org) - np.array(eye)
                    aim = (-math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))), math.degrees(math.atan2(d[1], d[0])))
            for kk in new:
                step(c, ["screenshot spd_%s" % kk])
                shoot(c, "spd_%s" % kk, shots, send=False)
            # every piece this spot starts (the two rockets share one trigger; the second waits 0.6 s) is seen or over
            sibs = [kk for kk in at if at[kk] == at[k]]
            if i + 1 >= dumps and not pend and all(by_k.get(kk) is None or by_k[kk]["max_surfs"] > 0
                                                   or logged("end", kk, mark) for kk in sibs):
                break
            time.sleep(0.3)
        step(c, ["timescale 1", "screenshot spk_%s" % k])
        shoot(c, "spk_%s" % k, shots, send=False)
    out = []
    for m, r in seen.items():
        r["verdict"] = ("SP_OK" if r["max_surfs"] > 0 else "SP_SUBMITTED_NOT_DRAWN" if r["dumps"] else "SP_NEVER_SEEN")
        r["model"] = m
        r["orgs"] = r["orgs"][:3] + r["orgs"][-2:]
        out.append(r)
    return out


def cam_lines(eye, ang):
    # cfg `wait` is MILLISECONDS here (TRAPS T14, bug-10727); the view eases to a teleport over ~1 s
    return ["tele %.0f %.0f %.0f" % (eye[0], eye[1], eye[2] - EYE), "wait 100",
            "face %.1f %.1f 0" % (ang[0], ang[1]), "wait 1200"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("map")
    ap.add_argument("outdir")
    ap.add_argument("--folder", default=r"H:\hzm_work\absence\client")
    ap.add_argument("--port", type=int, default=12871)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-stills", action="store_true")
    ap.add_argument("--no-setpieces", action="store_true")
    ap.add_argument("--only-setpieces", action="store_true", help="skip the entity passes and stills (set pieces only)")
    ap.add_argument("--w", type=int, default=640)
    ap.add_argument("--h", type=int, default=360)
    a = ap.parse_args()
    if a.only_setpieces:
        a.no_stills = True
    os.environ["BYO_CLIENT"] = a.folder
    import byoclient  # noqa: E402  (after BYO_CLIENT)
    out = os.path.abspath(a.outdir)
    shots = os.path.join(out, "shots")
    os.makedirs(shots, exist_ok=True)
    pk3 = os.path.join(a.folder, "home", "maintt", "zzzz_%s.pk3" % a.map)
    M = mapgeo.MapGeo.load(pk3, a.map)
    man = bsp_manifest(M)
    if a.limit:
        man = man[:a.limit]
    t0 = time.time()
    with byoclient.Client(a.map, sets=[("coop_dev", "1"), ("coop_fltest", "0"), ("coop_eatest", "0")], coop=False,
                          w=a.w, h=a.h, port=a.port) as c:
        def ready(since=0):
            if not c.wait(r"Spawning Entities Done|FLAI ", 420, since):
                raise RuntimeError("map never loaded")
            # a map may re-send the gamestate after load (Their Dying Breath does: the 2026-11-24 EA run lost its
            # cheats that way and the auditor died - every still a death screen). Wait until no resend for 20 s.
            quiet, t0w = 0, time.time()
            n0 = c.text().count("dropped gamestate")
            while quiet < 20 and time.time() - t0w < 180:
                time.sleep(5)
                n = c.text().count("dropped gamestate")
                quiet = 0 if n != n0 else quiet + 5
                n0 = n
            time.sleep(5)
            for _ in range(3):
                start = len(c.text())
                step(c, ["noclip", "wait 300", "dog 1", "wait 300", "notarget 1", "wait 300", "cg_drawviewmodel 0",
                         "cg_hud 0", "ui_hud 0", "cg_draw2d 0", "set coop_hudOff 1", "set r_hzmDrawOnly -1",
                         "set r_drawworld 1", "set cl_paused 0"])
                time.sleep(3)
                tail = c.text()[start:]
                # noclip is a TOGGLE and a resent exec runs twice (the 2026-11-24 1_1 run ended with noclip OFF):
                # judge by the LAST state printed
                if tail.rfind("noclip ON") > tail.rfind("noclip OFF") and "godmode ON" in tail:
                    break
                if tail.rfind("noclip OFF") > tail.rfind("noclip ON"):
                    step(c, ["noclip"])
                    time.sleep(2)
                    if c.text().rfind("noclip ON") > c.text().rfind("noclip OFF"):
                        break
            time.sleep(2)

        ready()
        log0 = c.text()
        # characters at their spawns (the map script's own load lines)
        for rx in LOADSPAWN:
            for mm in rx.finditer(log0):
                p = [float(v) for v in mm.group(3, 4, 5)]
                man.append({"char": "%s %s" % (mm.group(1), mm.group(2)), "name": "%s_%s" % (mm.group(1), mm.group(2)),
                            "lo": [p[0] - 16, p[1] - 16, p[2]], "hi": [p[0] + 16, p[1] + 16, p[2] + 72], "at": p})
        # ---- pass 1: dump at each vantage
        for k, e in enumerate(man):
            if e.get("bad_model"):
                continue
            v = vantage(M, e["lo"], e["hi"])
            if v is None:
                e["vantage"] = None
                continue
            e["vantage"] = [np.round(v[0], 1).tolist(), [round(v[1][0], 1), round(v[1][1], 1)]]
        todo = [] if a.only_setpieces else [e for e in man if e.get("vantage")]
        # ONE entity per step, synchronised on the log: a cfg's `wait` is frame-counted, and a background client
        # does not render every frame, so a batched cfg let several dumps arm before one view was drawn (the first
        # 1_3 run lost 207 of 377 tags). Each dump is checked to come from THIS camera (its view= origin).
        for k, e in enumerate(todo):
            e["tag"] = "e%d" % k
            e["dump"] = dump_at(c, e["tag"], e["vantage"],
                                target=(np.array(e["lo"]) + np.array(e["hi"])) / 2)
        for e in todo:
            rows = e.pop("dump") or []
            e["dumped"] = bool(rows)
            hit = None
            if "model" in e:
                cand = [r for r in rows if r["model"] == e["model"]]
                hit = max(cand, key=lambda r: r["surfs"]) if cand else None
            else:
                p = np.array(e["at"])
                cand = [r for r in rows if r["model"].endswith(".tik") and "/human/" in r["model"].lower()
                        and np.linalg.norm(np.array(r["org"]) - p) < 160]
                hit = min(cand, key=lambda r: np.linalg.norm(np.array(r["org"]) - p)) if cand else None
            e["sub"] = hit
        # ---- pass 2: pixels, the entity alone vs nothing (each screenshot waited for on disk)
        test = [e for e in todo if e.get("sub") and e["sub"]["surfs"] > 0]
        for e in test:
            t = e["tag"]
            step(c, cam_lines(*e["vantage"]) + [
                "set r_drawworld 0", "set r_hzmDrawOnly %d" % e["sub"]["ent"], "wait 300", "screenshot %s_on" % t,
                "wait 300", "set r_hzmDrawOnly 4095", "wait 300", "screenshot %s_off" % t, "wait 300",
                "set r_hzmDrawOnly -1", "set r_drawworld 1"])
            on = shoot(c, t + "_on", shots, send=False)
            off = shoot(c, t + "_off", shots, send=False)
            if on and off:
                try:
                    e["pixels"] = changed(load_img(on), load_img(off))
                except Exception as ex:  # noqa: BLE001
                    e["pixels"] = None
                    e["img_err"] = str(ex)
                if (e.get("pixels") or 0) >= 40:      # keep the pair of a suspect for the human
                    for q in (on, off):
                        os.remove(q)
        # [sogate 2026-11-24] a suspect of the pixel pass is dumped once more from its vantage: the level fights on while
        # the camera tours (1_1: crate 8 shot to pieces by the AI 8 min after pass 1 proved it drawn, so its pixel pair
        # showed the debris = NO_PIXELS). Still submitted: the pixel pair is retaken. Gone from the scene since pass 1
        # (the same entity number no longer submits this model): pass 1's proof stands, noted as pixels_note
        for e in [e for e in test if (e.get("pixels") or 0) < 40]:
            t = e["tag"] + "r"
            rows = dump_at(c, t, e["vantage"], target=(np.array(e["lo"]) + np.array(e["hi"])) / 2)
            if rows is None:
                continue
            if not any(r["ent"] == e["sub"]["ent"] and r["model"] == e["sub"]["model"] and r["surfs"] > 0 for r in rows):
                e["pixels_note"] = "gone since pass 1 (destroyed / swapped in the run); pass 1 dump surfs=%d" % e["sub"]["surfs"]
                continue
            step(c, cam_lines(*e["vantage"]) + [
                "set r_drawworld 0", "set r_hzmDrawOnly %d" % e["sub"]["ent"], "wait 300", "screenshot %s_on" % t,
                "wait 300", "set r_hzmDrawOnly 4095", "wait 300", "screenshot %s_off" % t, "wait 300",
                "set r_hzmDrawOnly -1", "set r_drawworld 1"])
            on = shoot(c, t + "_on", shots, send=False)
            off = shoot(c, t + "_off", shots, send=False)
            if on and off:
                try:
                    e["pixels"] = changed(load_img(on), load_img(off))
                except Exception as ex:  # noqa: BLE001
                    e["img_err"] = str(ex)
        # ---- verdicts
        hidden = script_hidden(a.map)
        for e in man:
            nm = e.get("name", "")
            if e.get("bad_model"):
                e["verdict"] = "BAD_MODEL"
            elif not e.get("vantage"):
                e["verdict"] = "NO_VANTAGE"
            elif not e.get("dumped"):
                e["verdict"] = "CAMERA_FAILED"     # the camera never got there (tele refused / reset): not judged
            elif not e.get("sub"):
                e["verdict"] = ("HIDDEN_VARIANT" if HIDDEN_VARIANT.search(nm) else
                                "HIDDEN_BY_SCRIPT" if is_hidden(nm, hidden) else "NOT_SUBMITTED")
            elif e["sub"]["surfs"] == 0:
                e["verdict"] = "CULLED"
            elif (e.get("pixels") or 0) < 40 and e.get("pixels_note"):
                e["verdict"] = "OK"                # proven drawn in pass 1; destroyed before the pixel pass (pixels_note)
            elif (e.get("pixels") or 0) < 40:
                e["verdict"] = "NO_PIXELS" if e.get("pixels") is not None else "NO_SHOT"
            else:
                e["verdict"] = "OK"
        # ---- stills of the fails, world on
        fails = [] if a.only_setpieces else [e for e in man if e["verdict"] not in ("OK", "HIDDEN_VARIANT", "HIDDEN_BY_SCRIPT")]
        items = []
        for e in fails[:120]:
            pth = None
            if e.get("vantage"):
                step(c, cam_lines(*e["vantage"]) + ["wait 300", "screenshot f_%s" % e.get("tag", "x")])
                pth = shoot(c, "f_%s" % e.get("tag", "x"), shots, send=False)
            items.append(("%s %s %s" % (e["verdict"], e.get("model", e.get("char", "")), e.get("name", "")), pth, None))
        sheet(items, os.path.join(out, "fails_sheet.jpg"), title="%s draw audit: %d not OK" % (a.map, len(fails)))
        # ---- reference stills
        ref_items = []
        if not a.no_stills:
            rs = refspots(M, a.map)
            rdir = os.path.join(out, "refstills")
            os.makedirs(rdir, exist_ok=True)
            refs = json.load(open(os.path.join(HERE, "refspots.json"))).get(a.map, {}).get("refs", {})
            for k, sp in enumerate(rs):
                step(c, cam_lines(sp["eye"], sp["angles"]) + ["wait 1500", "screenshot rs_%02d" % k])
                pth = shoot(c, "rs_%02d" % k, rdir, send=False)
                ref_items.append(("%02d %s" % (k, sp["name"]), pth, refs.get(sp["name"])))
            sheet(ref_items, os.path.join(out, "refstills_sheet.jpg"), cols=4,
                  title="%s reference stills (ours | emulator where available)" % a.map)
            json.dump(rs, open(os.path.join(out, "refspots_used.json"), "w"), indent=1)
        # ---- SET PIECES (Frontline): hidden at load by design (fl_sp_all), shown while they play - the invisible
        # jeep (bug-11583) was one of these, so a load-time audit alone can never see that bug. Each set piece with a
        # start spot is started by putting the camera player in its radius; then ~14 dumps, the camera re-aimed each
        # time at where the dump says the piece is. Run LAST: it changes the level (bombs, the house).
        sp_items = []
        if not a.no_setpieces:
            since = 0
            if todo or not a.no_stills:
                # [sodraw 2026-11-24] the camera tour above walks into set-piece triggers (the rockets, the flyby and
                # the jeep scene played before this phase in the first full run with the new phase: NEVER_SEEN): a
                # fresh level for the set pieces
                since = len(c.text())
                c.rcon("map " + a.map)
                ready(since)
            sp_items = setpieces(c, M, a.map, man, shots, since=since)
        c.keep_log(os.path.join(out, "client_qconsole.log"))
    from collections import Counter
    cnt = Counter(e["verdict"] for e in man)
    res = {"map": a.map, "pk3": pk3, "entities": len(man), "verdicts": dict(cnt),
           "fails": sum(v for k, v in cnt.items() if k not in ("OK", "HIDDEN_VARIANT")), "secs": round(time.time() - t0),
           "items": man, "setpieces": sp_items,
           "setpiece_verdicts": dict(Counter(r["verdict"] for r in sp_items))}
    json.dump(res, open(os.path.join(out, "drawaudit.json"), "w"), indent=1, default=str)
    with open(os.path.join(out, "drawaudit.tsv"), "w") as f:
        f.write("verdict\tmodel\tname\tent\tsurfs\tpixels\tvantage\n")
        for e in man:
            s = e.get("sub") or {}
            f.write("%s\t%s\t%s\t%s\t%s\t%s\t%s\n" % (e["verdict"], e.get("model", e.get("char", "")), e.get("name", ""),
                                                    s.get("ent", ""), s.get("surfs", ""), e.get("pixels", ""),
                                                    (e.get("vantage") or [""])[0]))
    print("drawaudit %s: %d entities %s, %ds" % (a.map, len(man), dict(cnt), res["secs"]))


if __name__ == "__main__":
    main()
