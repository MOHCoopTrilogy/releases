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
CAMERA: noclip inside the 7680u noclip bound; a box past it is seen from where a player stands (walk mode, noclip off).
CUE PASS (refspots.json "cues"): on a fresh level the mission's own cues are played in order (camera onto each trigger,
its log line awaited) and what was not yet proven drawn is dumped again - a cue-created piece is proven, not waived.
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
# [left102 bug-12139] a breakable the level broke before the camera came. The intact piece is gone by design and its
# broken variant stands in its place, so the same paks passed one run and failed the next (EA tombstone 18 broken by
# the AI one second before its check; FL crate 15). The map scripts' own break lines, with where each intact name's
# broken variant lives. EA prints "broken" also when its piece is already NULL (the wait loop ends at once), so an EA
# break counts only when it comes >= BREAK_MIN_S after the piece's "ready" line: a real break needs damage
BREAKS = [(re.compile(r"\^~\^~\^ EABREAK broken (\S+)"), lambda m: "ea_sob_" + m.group(1), "ea_sobD_",
           re.compile(r"\^~\^~\^ EABREAK ready (\S+) ")),
          (re.compile(r"\^~\^~\^ FLSET crate (\d+) broken"), lambda m: "fl_om_crt" + m.group(1), "fl_om_crtx", None)]
BREAK_MIN_S = 2.0
STAMP = re.compile(r"\[(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d)")


def _stamp_before(txt, pos):
    """the qconsole time stamp (seconds) of the line holding pos, or None"""
    ls = txt.rfind("\n", 0, pos) + 1
    m = STAMP.match(txt, ls)
    if not m:
        return None
    y, mo, dd, h, mi, s = (int(v) for v in m.groups())
    return ((dd * 24 + h) * 60 + mi) * 60 + s


def broken_breakables(txt):
    """{intact name: (log offset of its break line, broken variant name)} from a client log; first break wins"""
    out = {}
    for rx, name_of, vpre, ready in BREAKS:
        for m in rx.finditer(txt):
            nm = name_of(m)
            if nm in out:
                continue
            if ready is not None:
                r = None
                for rm in ready.finditer(txt, 0, m.start()):
                    if rm.group(1) == m.group(1):
                        r = rm
                t0, t1 = (_stamp_before(txt, r.start()) if r else None), _stamp_before(txt, m.start())
                if r is None or t0 is None or t1 is None or t1 - t0 < BREAK_MIN_S:
                    continue
            out[nm] = (m.start(), vpre + m.group(1))
    return out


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
                    "lo": lo.round(1).tolist(), "hi": hi.round(1).tolist(), "org": org})
    return [m for m in out if m["drawn_surfs"] > 0 or m.get("bad_model")]


NOCLIP_LIM = 8192 - 512 - 16         # q_shared.h MAX_MAP_BOUNDS; bg_pmove.cpp PM_NoclipMove resets past - 512


def _thin_ok(lo, hi, d):
    """[sogate4 2026-11-29] a flat box (a window pane: one extent < 4u) is not looked at edge-on - 1_3's pane *174 got
    a vantage in its own plane (eye y = the pane's y) and showed 10 pixels = NO_PIXELS"""
    ext = np.asarray(hi, float) - np.asarray(lo, float)
    n = float(np.linalg.norm(d)) or 1.0
    # [rel1094 2026-12-01] < 4u, not < 2u: the Frontline panes became 2u-thick slabs (the shot rule, bug-11821), so
    # 1_3's garage panes *173 / *175 / *177 passed as "not flat" and got an edge-on walk vantage (33-36 px = NO_PIXELS)
    return all(ext[k] >= 4.0 or abs(d[k]) / n > 0.3 for k in range(3))


def walk_vantage(M, lo, hi):
    """[sogate4 2026-11-29] a box past the noclip bound seen from where a player STANDS: the camera walks (noclip off:
    bg_pmove resets only a NOCLIP origin past 7680u), feet on the player's floor, eye at EYE. 1_3's far dock (x 7700..
    9075: barrels, crates, the alarm, the garage panes; truck 3's charge is an objective there) had NO_VANTAGE with
    the eye held inside the bound. (eye, (pitch, yaw), True) or None"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    c = (lo + hi) / 2
    r = max(24.0, float(np.linalg.norm(hi - lo)) / 2)
    for dist in (r * 1.6 + 48, r * 2.5 + 96, r * 4 + 160, r * 6 + 320):
        for az in range(0, 360, 15):
            a = math.radians(az)
            x, y = c[0] + dist * math.cos(a), c[1] + dist * math.sin(a)
            for ztop in (lo[2] + 96, c[2] + 200):
                z, _n, _b = M.ground(x, y, ztop, lo[2] - 320)
                if z is None:
                    continue
                eye = np.array([x, y, z + EYE])
                if M.trace(eye, eye + [0, 0, 0.01], (-4, -4, -4), (4, 4, 4))[4]:
                    continue
                d = c - eye
                if not _thin_ok(lo, hi, d):
                    continue
                L = float(np.linalg.norm(d))
                f = M.render_ray(eye, c)
                if f < 1.0 and f * L < L - r * 0.9:
                    continue
                yaw = math.degrees(math.atan2(d[1], d[0]))
                pitch = -math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))
                return eye, (pitch, yaw), True
    return None


def vantage(M, lo, hi):
    """(eye, (pitch, yaw), walk) with a clear DRAWN line to the box centre, from outside the box; None if no spot works"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    c = (lo + hi) / 2
    r = max(24.0, float(np.linalg.norm(hi - lo)) / 2)
    # [sogate 2026-11-24] the camera flies in noclip, and bg_pmove's noclip move puts a player whose origin is
    # >= MAX_MAP_BOUNDS - 512 (7680u) off the centre on any axis back at (0 0 0): every vantage past that (1_1's
    # start crates and cigarette case, x 7850..8080) dumped the view from 0 0 82 = CAMERA_FAILED. Eyes stay inside
    # NOCLIP_LIM; far boxes get longer distances (the drawn-line test below still has to pass)
    far = bool(np.any(np.abs(hi) > NOCLIP_LIM - 48) or np.any(np.abs(lo) > NOCLIP_LIM - 48))
    if far:
        w = walk_vantage(M, lo, hi)
        if w is not None:
            return w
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
                if not _thin_ok(lo, hi, c - eye):
                    continue
                L = float(np.linalg.norm(c - eye))
                f = M.render_ray(eye, c)
                if f < 1.0 and f * L < L - r * 0.9:
                    continue
                d = c - eye
                yaw = math.degrees(math.atan2(d[1], d[0]))
                pitch = -math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))
                return eye, (pitch, yaw), False
    return None


def set_noclip(c, on):
    """[sogate4] noclip is a TOGGLE (and a resent exec runs twice): toggle until the LAST printed state is the one wanted"""
    if getattr(c, "_noclip", None) == on:
        return
    for _ in range(4):
        t = c.text()
        now = t.rfind("noclip ON") > t.rfind("noclip OFF")
        if now == on:
            c._noclip = on
            return
        step(c, ["noclip", "wait 300"])
        time.sleep(1.5)
    raise RuntimeError("noclip never went %s" % ("ON" if on else "OFF"))


def cam(c, v):
    """cam_lines for a stored vantage [eye, angles(, walk)], the camera's noclip state set to match first"""
    set_noclip(c, not (len(v) > 2 and v[2]))
    return cam_lines(v[0], v[1])


def sp_live_boxes(M, mapname, man):
    """[sogate4 2026-11-29] a set piece's inline model is built at the map origin and the script puts it at
    fl_sp_base + its motion's first key (fl_hoist13 / fl_ramp13_setup / fl_uboat13): the box from the BSP alone is where
    it never is (1_3's two crane hoists, *187 / *188, were looked for at 0 0 473 = NO_PIXELS). Moves each set piece's
    lo / hi there (rotation ignored: the camera aims at the centre, the radius covers the swing)"""
    t = (M.read("maps/%s_data.scr" % mapname) or b"").decode("latin-1")
    om = dict(re.findall(r'level\.fl_sp_om\[(\d+)\] = "(\w+)"', t))
    mot = dict(re.findall(r'level\.fl_sp_motion\[(\d+)\] = "(\w+)"', t))
    base = {k: np.array([float(v) for v in xyz]) for k, *xyz in
            re.findall(r"level\.fl_sp_base\[(\d+)\] = \( (\S+) (\S+) (\S+) \)", t)}
    key1 = {nm: np.array([float(v) for v in xyz]) for nm, *xyz in
            re.findall(r'level\.fl_mot\["(\w+)"\]\[1\] = \( (\S+) (\S+) (\S+) \)', t)}
    by_name = {e.get("name"): e for e in man if e.get("model")}
    for k, nm in om.items():
        e = by_name.get(nm)
        if e is None or k not in base or mot.get(k) not in key1:
            continue
        off = base[k] + key1[mot[k]] - np.asarray(e.get("org", [0.0, 0.0, 0.0]), float)
        e["lo"] = (np.asarray(e["lo"], float) + off).round(1).tolist()
        e["hi"] = (np.asarray(e["hi"], float) + off).round(1).tolist()
        e["sp_live_box"] = True


def pixel_pair(c, e, t, shots):
    """the entity alone vs nothing, from its vantage: changed pixels (None = no screenshot pair)"""
    step(c, cam(c, e["vantage"]) + [
        "set r_drawworld 0", "set r_hzmDrawOnly %d" % e["sub"]["ent"], "wait 300", "screenshot %s_on" % t,
        "wait 300", "set r_hzmDrawOnly 4095", "wait 300", "screenshot %s_off" % t, "wait 300",
        "set r_hzmDrawOnly -1", "set r_drawworld 1"])
    on = shoot(c, t + "_on", shots, send=False)
    off = shoot(c, t + "_off", shots, send=False)
    if not (on and off):
        return None
    try:
        px = changed(load_img(on), load_img(off))
    except Exception:  # noqa: BLE001
        return None
    if px >= 40:
        for q in (on, off):
            os.remove(q)
    return px


def _vrow(w):
    return w and [np.round(w[0], 1).tolist(), [round(w[1][0], 1), round(w[1][1], 1)], bool(w[2])]


def cue_pass(c, M, mapname, man, sp_items, shots):
    """[sogate4 2026-11-29] the mission's own cues, played in order on a fresh level (refspots.json "<map>": "cues"):
    what the original creates only at a cue (1_3: trucks 1-3, the crane crates and the walkway at trigger 17 = rec 55;
    truck 4 at rec 499 after the roster; the sinking U-boat) is hidden at load, so the load-time passes can only call it
    NOT_SUBMITTED - and the 11-24 gate waived those as "hidden until its cue by design" without ever seeing them drawn.
    Each cue: optional pre-aim at a set piece ("aim"), a camera tele onto its trigger ("tele"; "walk": past the noclip
    bound), console lines ("cmds"), cvars ("set"), then its own log line ("until"); then every entity / set piece not yet proven drawn is
    dumped from its vantage again (entities: the pixel pair too). Proven here: OK / SP_OK with "cue" = the cue's name"""
    cues = json.load(open(os.path.join(HERE, "refspots.json"))).get(mapname, {}).get("cues") or []
    if not cues:
        return []
    pend = [e for e in man if e.get("vantage") and e.get("model") and e.get("verdict") in (
        "NOT_SUBMITTED", "HIDDEN_BY_SCRIPT", "NO_PIXELS", "CULLED", "CAMERA_FAILED")]
    spn = {r["name"] for r in sp_items}
    pend = [e for e in pend if e.get("name") not in spn]      # a set piece is judged below, once
    by_model = {e["model"]: e for e in man if e.get("model")}
    sp_pend = []
    for r in sp_items:
        e = by_model.get(r["model"])
        if r["verdict"] != "SP_OK" and e is not None:
            v = e.get("vantage") or _vrow(vantage(M, e["lo"], e["hi"]))
            if v:
                sp_pend.append((r, e, v))
    log = []
    n = 0
    for cue in cues:
        mark = len(c.text())
        rec = {"name": cue["name"], "fired": False}
        for r, e, v in sp_pend:
            if cue.get("aim") and r["name"] == cue["aim"]:
                step(c, cam(c, v))
        if cue.get("tele"):
            x, y, z = cue["tele"]
            set_noclip(c, not cue.get("walk"))
            step(c, ["tele %.0f %.0f %.0f" % (x, y, z), "wait 300"])
        if cue.get("cmds"):            # [flwire 2026-12-17] console lines the cue needs (3_1: +use to defuse a charge)
            step(c, list(cue["cmds"]))
        for cv, val in cue.get("set", []):
            step(c, ["set %s %s" % (cv, val)])
        if c.wait(cue["until"], cue.get("timeout", 40), mark):
            rec["fired"] = True
        if cue.get("timescale"):
            step(c, ["timescale %g" % cue["timescale"]])
        time.sleep(cue.get("settle", 2))
        for k_try in range(cue.get("tries", 1)):
            # [flwire 2026-12-18] fixed cameras for set pieces that fly far from their BSP box (3_1: Navpoint 351)
            for vi, vw in enumerate(cue.get("views") or []):
                if all(r["verdict"] == "SP_OK" for r, _e, _v in sp_pend):
                    break
                n += 1
                rows = dump_at(c, "cq%d" % n, [vw[0], vw[1], True]) or []
                for r, _e, _v in sp_pend:
                    hit = [w for w in rows if w["model"] == r["model"]]
                    r["dumps"] += len(hit)
                    if hit and r["verdict"] != "SP_OK":
                        r["max_surfs"] = max([r["max_surfs"]] + [w["surfs"] for w in hit])
                        r["orgs"] = (r["orgs"] + [w["org"] for w in hit])[:5]
                        if r["max_surfs"] > 0:
                            r["verdict"], r["cue"] = "SP_OK", cue["name"]
                            step(c, ["screenshot spc_%s" % r["k"]])
                            shoot(c, "spc_%s" % r["k"], shots, send=False)
            if cue.get("views"):
                if all(r["verdict"] == "SP_OK" for r, _e, _v in sp_pend):
                    break
                continue
            for r, e, v in sp_pend:
                if r["verdict"] == "SP_OK":
                    continue
                n += 1
                rows = dump_at(c, "cq%d" % n, v, target=(np.array(e["lo"]) + np.array(e["hi"])) / 2) or []
                hit = [w for w in rows if w["model"] == r["model"]]
                r["dumps"] += len(hit)
                if hit:
                    r["max_surfs"] = max([r["max_surfs"]] + [w["surfs"] for w in hit])
                    r["orgs"] = (r["orgs"] + [w["org"] for w in hit])[:5]
                if r["max_surfs"] > 0:
                    r["verdict"], r["cue"] = "SP_OK", cue["name"]
                    step(c, ["screenshot spc_%s" % r["k"]])
                    shoot(c, "spc_%s" % r["k"], shots, send=False)
            if all(r["verdict"] == "SP_OK" for r, _e, _v in sp_pend):
                break
        if cue.get("timescale"):
            step(c, ["timescale 1"])
        for e in pend:
            if e.get("verdict") == "OK":
                continue
            n += 1
            t = "cq%d" % n
            rows = dump_at(c, t, e["vantage"], target=(np.array(e["lo"]) + np.array(e["hi"])) / 2) or []
            cand = [w for w in rows if w["model"] == e["model"]]
            hit = max(cand, key=lambda w: w["surfs"]) if cand else None
            if hit is None or hit["surfs"] == 0:
                continue
            e["sub"] = hit
            px = pixel_pair(c, e, t, shots)
            if px is not None and px >= 40:
                e["verdict_before_cue"], e["verdict"], e["pixels"], e["cue"] = e["verdict"], "OK", px, cue["name"]
        rec["proven"] = [e["name"] for e in pend if e.get("cue") == cue["name"]] + \
                        [r["name"] for r, _e, _v in sp_pend if r.get("cue") == cue["name"]]
        log.append(rec)
        print("cue %s: fired=%s proven %s" % (cue["name"], rec["fired"], rec["proven"]), flush=True)
    return log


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
    for _ in range(20):         # 160 s: on a loaded PC a client answered later than 48 s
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
    lines = cam(c, vantage) + ["r_hzmdrawdump " + tag]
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

    set_noclip(c, True)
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
    # [sogate4 2026-11-29] a piece with no start spot (1_3 has none: its hoists run from the load, the walkway and the
    # U-boat come with cues) is not toured above: the entity pass (its live box) or the cue pass proves it drawn
    by_name = {e.get("name"): e for e in man}
    for r in seen.values():
        e = by_name.get(r["name"]) or {}
        if r["k"] not in at and r["max_surfs"] == 0 and e.get("verdict") == "OK":
            r["max_surfs"], r["dumps"] = (e.get("sub") or {}).get("surfs", 0), 1
            r["note"] = "no start spot: drawn from the load (entity pass, %s px)" % e.get("pixels")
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
    ap.add_argument("--no-cues", action="store_true", help="skip the cue pass (refspots.json cues)")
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
    sp_live_boxes(M, a.map, man)
    if a.limit:
        man = man[:a.limit]
    t0 = time.time()
    with byoclient.Client(a.map, sets=[("coop_dev", "1"), ("coop_fltest", "0"), ("coop_eatest", "0")], coop=False,
                          w=a.w, h=a.h, port=a.port) as c:
        def ready(since=0):
            # [flwire-14] a reload by rcon `map` prints no "Spawning Entities Done" banner, and Nijmegen (flmission)
            # has no FLAI line: its own start line "FLM start" counts too
            if not c.wait(r"Spawning Entities Done|FLAI |FLM start ", 420, since):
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
            c._noclip = None          # [sogate4] cam() re-reads the state from the log

        ready()
        import scriptpin  # noqa: E402
        scriptpin.verify(c, a.map, pk3, scriptpin.mod_dir())      # the scripts under test, or stop here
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
            e["vantage"] = [np.round(v[0], 1).tolist(), [round(v[1][0], 1), round(v[1][1], 1)], bool(v[2])]
        todo = [] if a.only_setpieces else [e for e in man if e.get("vantage")]
        todo.sort(key=lambda e: bool(e["vantage"][2]))      # [sogate4] the walk-mode (far) vantages last: one toggle
        # ONE entity per step, synchronised on the log: a cfg's `wait` is frame-counted, and a background client
        # does not render every frame, so a batched cfg let several dumps arm before one view was drawn (the first
        # 1_3 run lost 207 of 377 tags). Each dump is checked to come from THIS camera (its view= origin).
        for k, e in enumerate(todo):
            e["tag"] = "e%d" % k
            e["log_at"] = len(c.text())          # [left102] where its check sits in the log (broken_breakables)
            e["dump"] = dump_at(c, e["tag"], e["vantage"],
                                target=(np.array(e["lo"]) + np.array(e["hi"])) / 2)
            e["log_end"] = len(c.text())         # [int106] a break DURING the check counts too (crate 15, 2 s into e52)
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
            step(c, cam(c, e["vantage"]) + [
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
            step(c, cam(c, e["vantage"]) + [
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
        # ---- [left102 bug-12139] a breakable the level broke before its check: its broken variant is dumped from
        # its own vantage; drawn there = BROKEN_DRAWN (a pass). Not broken first, or the variant not drawn = unchanged
        brk = broken_breakables(c.text())
        by_name = {e.get("name"): e for e in man}
        for e in todo:
            b = brk.get(e.get("name"))
            if e.get("sub") or not e.get("dumped") or not b or b[0] > e.get("log_end", e.get("log_at", -1)):
                continue
            v = by_name.get(b[1])
            if not v or not v.get("model") or not v.get("vantage"):
                continue
            rows = dump_at(c, e["tag"] + "b", v["vantage"], target=(np.array(v["lo"]) + np.array(v["hi"])) / 2) or []
            hit = [r for r in rows if r["model"] == v["model"] and r["surfs"] > 0]
            e["broken"] = {"variant": b[1], "variant_model": v["model"], "drawn": bool(hit),
                           "surfs": max([r["surfs"] for r in hit] or [0])}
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
            elif not e.get("sub") and (e.get("broken") or {}).get("drawn"):
                e["verdict"] = "BROKEN_DRAWN"      # [left102 bug-12139] broken by play before its check; variant drawn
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
        fails = [] if a.only_setpieces else [e for e in man if e["verdict"] not in ("OK", "HIDDEN_VARIANT", "HIDDEN_BY_SCRIPT", "BROKEN_DRAWN")]
        items = []
        for e in fails[:120]:
            pth = None
            if e.get("vantage"):
                step(c, cam(c, e["vantage"]) + ["wait 300", "screenshot f_%s" % e.get("tag", "x")])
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
                set_noclip(c, True)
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
        cue_log = []
        if not a.no_cues and json.load(open(os.path.join(HERE, "refspots.json"))).get(a.map, {}).get("cues"):
            # a fresh level: the tours above may have walked into a cue's trigger already
            since = len(c.text())
            c.rcon("map " + a.map)
            ready(since)
            cue_log = cue_pass(c, M, a.map, man, sp_items, shots)
        c.keep_log(os.path.join(out, "client_qconsole.log"))
    from collections import Counter
    cnt = Counter(e["verdict"] for e in man)
    res = {"map": a.map, "pk3": pk3, "entities": len(man), "verdicts": dict(cnt),
           "fails": sum(v for k, v in cnt.items() if k not in ("OK", "HIDDEN_VARIANT")), "secs": round(time.time() - t0),
           "items": man, "setpieces": sp_items, "cues": cue_log,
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
