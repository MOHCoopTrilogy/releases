#!/usr/bin/env python3
"""absence_gate - the release gate for ABSENCE bugs on the bring-your-own-disc missions (bug-11583 invisible jeep,
bug-11569 bullets blocked over railings, bug-11568 fire escape only crouched, bug-11586 enemies that never spawn).
"The mission runs" is not enough: these five checks prove that what should be there IS there.

  python absence_gate.py run   [--maps coop_fl_1_1,coop_fl_1_3,coop_ea_1_11] [--paks DIR] [--out DIR]
                               [--offline] [--walk coop_fl_1_1=<server log>] [--no-draw] [--mod MOD_CHECKOUT]
        --mod: test this mod checkout (default: the mod installed in the game folder). Old mod paks and loose scripts in
        the harness homes are moved out first and the engine's own `which` must name the script under test, else the run
        stops (scriptpin.py: the 1.10.105 gate had passed on 1.10.102 scripts)
        runs every audit on the converted paks in --paks (default H:\\hzm_work\\rel1092\\verify\\paks - the paks the
        CURRENT converter produced from the user's discs), applies absence_waivers.json, writes
        <out>/ABSENCE_REPORT.md + absence_report.json and stamps absence_gate.json with the converter digest
  python absence_gate.py check
        publish_release.ps1: exit 1 unless absence_gate.json is a PASS for the converter sources as they are now
        (docs/tools/frontline/conv_guard.py digest + HZMCONV_VERSION). Any converter change voids the stamp.
  python absence_gate.py report <out>
        re-render the report from the audits already in <out> (no runs)
  python absence_gate.py carry --maps M --old-paks DIR --old-out DIR --paks DIR --out <out> [--walk M=DIR]
        a converter change that leaves a mission's paks identical byte for byte: its stamp moves to the new converter, with
        what it was carried from; refused when any file the mission uses differs, or without a pass of the lost step

Per map, the five audits (all ours; everything they write is converted disc content and stays LOCAL under
H:\\hzm_work\\absence - only absence_gate.json (counts and a digest) and absence_waivers.json (ids, coordinates and
reasons) are committed):
  1 draw     drawaudit.py   every BSP set piece / prop / vehicle / pane and every character at its load spawn,
                            proven drawn by the renderer (draw surfaces) and on screen (pixels)       [live client]
  2 shot     shotaudit.py   bullets over every clip sheet / low obstacle and across the field of fire [offline]
  2b dshot   drawnshot.py   bullets at / over every low DRAWN object (rails, railings, cards, windows) pass or stop as
                            the disc's own bullet rule says (Frontline; EA: not covered yet)          [offline]
  3b geo     geoaudit.py --strict  invisible stops of the walking hull; FAIL only on MORE than geo_baseline.json has for the
                              mission (the known ones are not all judged; discproof 2026-12-23) [offline]
  3c lost    lostcells.py   every place a player could stand in the last RELEASED pak (--prev / BYO_PREV) and no longer can,
                            listed by area; FAIL for each one that no box of lost_cells.json explains (bug-14257) [offline]
  3 step     stepaudit.py   every stair / door / opening on the AI graph and the player's walk, standing [offline]
  4 spawn    spawnaudit.py  every record the original spawns, against a mission walk's server log  [dedicated walk]
  5 stills   drawaudit.py   fixed camera spots, contact sheet for a human (not pass/fail)             [live client]
A map PASSES when no audit has an unwaived fail. A waiver is {"audit", "key", "reason"} in absence_waivers.json; keys:
draw = model or char name, shot = brush index or "box x0 y0 z0 x1 y1 z1" (its bounds, 2u), dshot = the same box key
(ours_blocks) or "cell cx cy cz" (64u cell of the disc's stop, ours_passes), step = "x y z" of the place (48u), spawn = "<side> <i>".
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
GATE = os.path.join(HERE, "absence_gate.json")
WAIVERS = os.path.join(HERE, "absence_waivers.json")
# [bug-13507 v1.10.110] Nijmegen (coop_fl_3_1, shipped since v1.10.107) gates the release like the others; in .109 it was
# checked by hand and the publisher's check passed without it. Its walk is the three drives of nij31_drive.py (run refuses
# it without --walk: the route walk cannot drive this map)
MAPS = ["coop_fl_1_1", "coop_fl_1_3", "coop_ea_1_11", "coop_fl_3_1"]
WALK_ONLY = {"coop_fl_3_1": "nij31_drive.py (drives w, x, y; see its docstring), then --walk coop_fl_3_1=<their server logs, concatenated>"}
PAKS = r"H:\hzm_work\rel1092\verify\paks"
OUT = r"H:\hzm_work\absence\runs"
CLIENT = os.environ.get("BYO_GATE_CLIENT", r"H:\hzm_work\absence\client")   # [flwire-11] env override: an agent's own harness copy
WALKER = os.environ.get("BYO_GATE_WALKER", r"H:\hzm_work\absence\client2")     # the walks' own folder (srvhome, home, home2): they can overlap a draw run
PREV = os.environ.get("BYO_PREV", "")       # the last released conversion's paks, for the lost step
SLOT = r"H:\hzm_work\screen_slot.py"
PY = sys.executable


def conv_state():
    sys.path.insert(0, os.path.join(ROOT, "docs", "tools", "frontline"))
    import conv_guard  # noqa: E402
    items = conv_guard.tree_now()
    ver = conv_guard.version_of(open(os.path.join(ROOT, "docs", "tools", "frontline", "hzmconv.py"),
                                     encoding="utf-8").read()) if os.path.exists(
        os.path.join(ROOT, "docs", "tools", "frontline", "hzmconv.py")) else "?"
    return conv_guard.digest(items), ver


def waivers():
    """a waiver with a "converter" field holds for that converter version only (a one-release waiver expires by itself)"""
    try:
        W = json.load(open(WAIVERS, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    ver = conv_state()[1]
    return {m: [w for w in v if w.get("converter") in (None, ver)] if isinstance(v, list) else v for m, v in W.items()}


def waived(W, mapname, audit, key):
    for w in W.get(mapname, []):
        if w.get("audit") == audit and str(w.get("key")) == str(key):
            return w.get("reason", "")
    return None


def sh(args, log):
    print(">", " ".join(args), flush=True)
    with open(log, "a", encoding="utf-8") as f:
        r = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT)
    return r.returncode


def must(args, log):
    """an audit that did not run must not pass on an older result"""
    if sh(args, log) != 0:
        raise SystemExit("ABSENCE GATE STOPPED: %s failed, see %s" % (os.path.basename(args[1]), log))


LANE = os.environ.get("BYO_GATE_LANE", "")     # missions side by side: each run its own client / walker folder, ports and lane name


def slot(what, minutes=15, agent="absence"):
    # never the words solo / fps / frame time in `what`: screen_slot runs such a hold ALONE and stalls everyone
    return subprocess.run([PY, "-I", SLOT, "acquire", agent + LANE, str(minutes), what]).returncode == 0


def unslot(agent="absence"):
    subprocess.run([PY, "-I", SLOT, "release", agent + LANE])


# ------------------------------------------------------------------ the walk for the spawn audit
def walk(mapname, outdir, paks=PAKS):
    """the map's own self-test route walk on a private dedicated server (EA: test 1, the team walk with two
    background clients - test 10, the client-less stand-in, stalls at GagDialogueTrigger02; Frontline: test 9 with
    two background clients). Runs in WALKER (its own homes). Returns the server log path."""
    os.environ["BYO_CLIENT"] = WALKER
    os.environ.setdefault("BYO_SRVPORT", "12861")
    sys.path.insert(0, HERE)
    import aiaudit  # noqa: E402
    import byoclient  # noqa: E402
    # the maps' test hooks are dev-gated (coop_dev 1); the Frontline route walk dwells 5 s per point (walk92 recipe)
    if not getattr(byoclient.Server, "_absence", False):
        _init = byoclient.Server.__init__

        def init(self, map, sets=(), **kw):
            _init(self, map, sets=list(sets) + [("coop_dev", "1"), ("coop_flRouteDwell", "5"),
                                                  ("coop_flDefendSecs", "60")], **kw)
        byoclient.Server.__init__ = init
        byoclient.Server._absence = True
    import scriptpin  # noqa: E402
    rec = scriptpin.pin(WALKER, ("srvhome", "home", "home2"), paks, scriptpin.mod_dir())
    try:
        link_paks(WALKER, ("srvhome", "home", "home2"), paks, rec)
        link_release(WALKER, ("srvhome", "home", "home2"), rec)
        return _walk(mapname, outdir, paks, aiaudit)
    finally:
        scriptpin.restore(rec)      # [flwire-11] the walker's homes as they were, pass or fail


def _walk(mapname, outdir, paks, aiaudit):
    ea = "_ea_" in mapname
    if not slot("absence walk %s 2 clients muted capped 60" % mapname, agent="absence2"):
        raise RuntimeError("no screen slot")
    try:
        aiaudit.run(mapname, outdir, "mission", clients=2, test="1" if ea else "9", minutes=40 if ea else 30,
                    game="ea" if ea else "fl",
                    pk3=os.path.join(paks, "zzzz_%s.pk3" % mapname))
    finally:
        unslot("absence2")
    return os.path.join(outdir, "server_qconsole.log")


_SHA = {}


def _sha(p):
    if p not in _SHA:
        _SHA[p] = file_sha(p)
    return _SHA[p]


def release_hashes():
    """{pak: sha256} of the release set the harness homes run (--release), None without one"""
    d = os.environ.get("BYO_RELEASE")
    if not d:
        return None
    return {p: file_sha(os.path.join(d, p)) for p in sorted(os.listdir(d)) if p.endswith(".pk3")}


def file_sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def link_release(folder, homes, rec):
    """[2026-12-20] without this the homes hold only the converted paks and every mod pak comes from the GOG folder, which
    still has the LAST release: the .109 gate first ran on the .108 fx / tey / code paks"""
    if os.environ.get("BYO_RELEASE"):
        link_paks(folder, homes, os.environ["BYO_RELEASE"], rec)


def link_paks(folder, homes, paks, rec=None):
    """hardlink (else copy) the converted paks under test into each home of a harness folder; with rec (scriptpin.pin's
    record) a pak it adds is noted, and one it replaces is moved aside, so scriptpin.restore puts the home back"""
    for h in homes:
        d = os.path.join(folder, h, "maintt")
        os.makedirs(d, exist_ok=True)
        for p in os.listdir(paks):
            if not p.endswith(".pk3"):
                continue
            s, t = os.path.join(paks, p), os.path.join(d, p)
            if os.path.exists(t) and os.path.getsize(t) == os.path.getsize(s) and os.path.getmtime(t) == os.path.getmtime(s):
                continue
            if os.path.exists(t):
                if rec is not None:
                    import shutil
                    a = os.path.join(folder, "_stale", time.strftime("%Y%m%d_%H%M%S"), h, p)
                    os.makedirs(os.path.dirname(a), exist_ok=True)
                    shutil.move(t, a)
                    rec["moved"].append((a, t))
                else:
                    os.remove(t)
            if rec is not None:
                rec["added"].append(t)
            try:
                os.link(s, t)
            except OSError:
                import shutil
                shutil.copy2(s, t)


# ------------------------------------------------------------------ judge
def judge(mapname, mdir, W):
    res = {"map": mapname, "audits": {}}

    def load(name):
        p = os.path.join(mdir, name)
        return json.load(open(p)) if os.path.exists(p) else None

    d = load(os.path.join("draw", "drawaudit.json"))
    if d:
        rows = []
        sys.path.insert(0, HERE)
        import drawaudit  # noqa: E402
        hidden = drawaudit.script_hidden(mapname)
        sp0 = d.get("setpieces") or (load(os.path.join("drawsp", "drawaudit.json")) or {}).get("setpieces") or []
        spnames = {r["name"] for r in sp0}
        for e in d["items"]:
            if e["verdict"] == "NOT_SUBMITTED" and e.get("name") in spnames:
                continue                              # a set piece: hidden until it plays, judged in the set-piece phase
            if e["verdict"] == "NOT_SUBMITTED" and e.get("vantage") and not e.get("dumped"):
                e["verdict"] = "CAMERA_FAILED"        # older drawaudit.py: the camera never reached it (unverified)
            if e["verdict"] == "NOT_SUBMITTED" and drawaudit.is_hidden(e.get("name"), hidden):
                e["verdict"] = "HIDDEN_BY_SCRIPT"     # the released map script hides it (info: check the original)
            if e["verdict"] == "NOT_SUBMITTED" and e.get("char"):
                e["verdict"] = "CHAR_NOT_AT_SPAWN"    # no man within 160u of his load spawn when the camera came:
                #                                       moved off / died since load - info, the spawn audit covers him
            if e["verdict"] in ("HIDDEN_BY_SCRIPT", "CHAR_NOT_AT_SPAWN"):
                continue
            if e["verdict"] in ("OK", "HIDDEN_VARIANT", "BROKEN_DRAWN"):   # [left102 bug-12139] broken by play, variant drawn
                continue
            key = e.get("model") or e.get("char")
            w = waived(W, mapname, "draw", key) or waived(W, mapname, "draw", e.get("name"))
            rows.append({"verdict": e["verdict"], "what": key, "name": e.get("name", ""), "ent": (e.get("sub") or {}).get("ent"),
                         "surfs": (e.get("sub") or {}).get("surfs"), "pixels": e.get("pixels"),
                         "where": ((e.get("vantage") or [None])[0]), "box": [e.get("lo"), e.get("hi")], "waived": w})
        # set pieces (Frontline): from the draw run itself, or a separate --only-setpieces run in drawsp/
        sp = d.get("setpieces") or (load(os.path.join("drawsp", "drawaudit.json")) or {}).get("setpieces") or []
        for r in sp:
            if r["verdict"] == "SP_OK":
                continue
            w = waived(W, mapname, "draw", r["model"]) or waived(W, mapname, "draw", r["name"])
            rows.append({"verdict": r["verdict"], "what": r["model"], "name": "%s (set piece %s %s)" % (
                r["name"], r["k"], r["motion"]), "ent": None, "surfs": r["max_surfs"], "pixels": None,
                "where": (r["orgs"] or [None])[0], "box": None, "waived": w})
        res["audits"]["draw"] = {"ran": True, "checked": d["entities"] + len(sp), "verdicts": d["verdicts"],
                                 "setpieces": {v: sum(1 for r in sp if r["verdict"] == v) for v in {r["verdict"] for r in sp}},
                                 "rows": rows, "fails": sum(1 for r in rows if r["waived"] is None)}
    else:
        res["audits"]["draw"] = {"ran": False, "fails": None}
    s = load("shotaudit.json")
    if s:
        rows = []
        for f in s["fails"]:
            w = waived(W, mapname, "shot", f["brush"])
            # [coll13] a shot key may also be "box x0 y0 z0 x1 y1 z1" (the brush's bounds, 2u tolerance): brush indices
            # shift with every rebuild, the collision's coordinates do not
            for wv in ([] if w is not None else W.get(mapname, [])):
                k_ = str(wv.get("key", ""))
                if wv.get("audit") == "shot" and k_.startswith("box "):
                    try:
                        q = [float(v) for v in k_.split()[1:]]
                        if len(q) == 6 and max(abs(a - b) for a, b in zip(q, list(f["bmin"]) + list(f["bmax"]))) <= 2:
                            w = wv.get("reason", "")
                            break
                    except ValueError:
                        pass
            rows.append({**{k: f[k] for k in ("brush", "shader", "contents", "bmin", "bmax", "rays", "kinds", "example")}, "waived": w})
        res["audits"]["shot"] = {"ran": True, "checked": s["rays"], "failed_rays": s["failed_rays"], "rows": rows,
                                 "fails": sum(1 for r in rows if r["waived"] is None)}
    else:
        res["audits"]["shot"] = {"ran": False, "fails": None}
    ds = load("drawnshot.json")
    if ds:
        rows = []
        for f in ds.get("ours_blocks", []) + ds.get("ours_passes", []):
            if "brush" in f:
                key, w = "box %s" % " ".join(str(v) for v in f["bmin"] + f["bmax"]), None
                for wv in W.get(mapname, []):
                    k_ = str(wv.get("key", ""))
                    if wv.get("audit") == "dshot" and k_.startswith("box "):
                        try:
                            q = [float(v) for v in k_.split()[1:]]
                            if len(q) == 6 and max(abs(a - b) for a, b in zip(q, list(f["bmin"]) + list(f["bmax"]))) <= 2:
                                w = wv.get("reason", "")
                                break
                        except ValueError:
                            pass
                what = "ours blocks: %s" % f["shader"].rsplit("/", 1)[-1]
            else:
                key = "cell " + f["cell64"]
                w = waived(W, mapname, "dshot", key)
                what = "ours passes: disc m%s" % f.get("disc_mat")
            rows.append({"key": key, "what": what, "rays": f["rays"], "kinds": f["kinds"], "example": f["example"],
                         "waived": w})
        res["audits"]["dshot"] = {"ran": True, "checked": ds["rays"], "note": ds.get("note"),
                                  "mismatch_rays": ds.get("mismatch_rays_world", 0), "rows": rows,
                                  "fails": sum(1 for r in rows if r["waived"] is None)}
    else:
        res["audits"]["dshot"] = {"ran": False, "fails": None}
    t = load("stepaudit.json")
    if t:
        rows = []
        for g in t["groups"]:
            key = "%d %d %d" % tuple(g["at"])
            w = None
            for wv in W.get(mapname, []):
                if wv.get("audit") == "step":
                    try:
                        q = [float(v) for v in str(wv["key"]).split()]
                        if sum((a - b) ** 2 for a, b in zip(q, g["at"])) ** 0.5 < 48:
                            w = wv.get("reason", "")
                    except ValueError:
                        pass
            f = g["first"]
            rows.append({"at": key, "links": g["links"], "src": f.get("src"), "need": f["need"], "from": f["from"],
                         "to": f["to"], "dz": f["dz"], "stand": f["stand"], "crouch": f["crouch"], "why": f["why"],
                         "hits": [h["shader"] for h in f["hits"]], "waived": w})
        res["audits"]["step"] = {"ran": True, "checked": t["walked"] + t.get("frontier_tested", 0), "rows": rows,
                                 "fails": sum(1 for r in rows if r["waived"] is None)}
    else:
        res["audits"]["step"] = {"ran": False, "fails": None}
    q = load(os.path.join("geo", "geoaudit.json"))
    if q:
        base = json.load(open(os.path.join(HERE, "geo_baseline.json"), encoding="utf-8")).get(mapname)
        now = {k: q[k] for k in ("invisible_brushes", "invisible_on_route")}
        more = ["%s %d, baseline %s" % (k, v, base[k] if base else "missing") for k, v in now.items() if not base or v > base[k]]
        res["audits"]["geo"] = {"ran": True, "checked": now["invisible_brushes"], "now": now, "baseline": base, "rows": more,
                                "fails": len(more)}
    else:
        res["audits"]["geo"] = {"ran": False, "fails": None}
    q = load(os.path.join("lost", "lostcells.json"))
    if q:
        A = [dict(x, kind=k) for k in ("lost", "fine") for x in q[k]]
        res["audits"]["lost"] = {"ran": True, "checked": sum(x["cells"] for x in A), "areas": A, "gained": q["gained"],
                                 "unexplained": sum(x["unexplained"] for x in A), "old": q["old"],
                                 "rows": [x for x in A if x["unexplained"]], "fails": sum(1 for x in A if x["unexplained"])}
    else:
        res["audits"]["lost"] = {"ran": False, "fails": None}
    p = load("spawnaudit.json")
    if p:
        kinds = {"MISSED", "REFUSED", "LATE"} | ({"NOT_REACHED"} if p["walk_completed"] else set())
        rows = []
        for r in p["rows"]:
            if r["verdict"] == "OK" and not r.get("flags"):
                continue
            key = "%s %d" % (r["side"], r["i"])
            w = waived(W, mapname, "spawn", key)
            rows.append({**r, "fail": r["verdict"] in kinds, "waived": w})
        res["audits"]["spawn"] = {"ran": True, "checked": p["records"], "walk_completed": p["walk_completed"],
                                  "verdicts": p["verdicts"], "rows": rows,
                                  # a walk that never finished proves nothing about what comes after it
                                  "fails": sum(1 for r in rows if r["fail"] and r["waived"] is None)
                                  + (0 if p["walk_completed"] else 1)}
    else:
        res["audits"]["spawn"] = {"ran": False, "fails": None}
    res["stills"] = os.path.exists(os.path.join(mdir, "draw", "refstills_sheet.jpg"))
    res["pass"] = all(a["ran"] and a["fails"] == 0 for a in res["audits"].values())
    return res


def report(out, results, digest, ver):
    L = ["# Absence gate - converter %s" % ver, "", "digest `%s`, %s" % (digest[:16], time.strftime("%Y-%m-%d %H:%M")), "",
         "| map | draw | shot | dshot | step | geo | lost | spawn | stills | verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        A = r["audits"]

        def cell(k):
            a = A.get(k, {})
            if k not in A or not a["ran"]:
                return "not run"
            return a["note"] if a.get("note") else "%d fail / %s" % (a["fails"], a.get("checked"))
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | **%s** |" % (r["map"], cell("draw"), cell("shot"), cell("dshot"), cell("step"), cell("geo"), cell("lost"),
                                                              cell("spawn"), "sheet" if r["stills"] else "-",
                                                              "PASS" if r["pass"] else "FAIL"))
    for r in results:
        A = r["audits"]
        L += ["", "## %s" % r["map"]]
        for x in A.get("geo", {}).get("rows") or []:
            L += ["", "**geo: more invisible stops than the baseline: %s** (geo/geoaudit.json)" % x]
        if A.get("lost", {}).get("ran"):
            L += ["", "### lost against %s" % os.path.basename(os.path.dirname(A["lost"]["old"])), "",
                  "| kind | places | from | to | height | path nodes | data | not explained | why |", "|---|---|---|---|---|---|---|---|---|"]
            for x in A["lost"]["areas"] + [dict(g, kind="gained", unexplained="-", why=[]) for g in A["lost"]["gained"][:20]]:
                L.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (x["kind"], x["cells"], x["lo"], x["hi"], x["z_median"],
                                                                      x["pathnodes"][:4], " ".join(x["data"][:5]), x["unexplained"], "; ".join(x["why"])))
        if A["draw"]["ran"]:
            L += ["", "### draw (%s)" % A["draw"]["verdicts"], "", "| verdict | model | name | ent | surfs | pixels | camera | waived |", "|---|---|---|---|---|---|---|---|"]
            for x in A["draw"]["rows"]:
                L.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (x["verdict"], x["what"], x["name"], x["ent"], x["surfs"],
                                                                     x["pixels"], x["where"], x["waived"] or ""))
        if A["shot"]["ran"]:
            L += ["", "### shot (%d failed rays of %d)" % (A["shot"]["failed_rays"], A["shot"]["checked"]), "",
                  "| brush | shader | contents | box | rays | kinds | example shot from -> stop | waived |", "|---|---|---|---|---|---|---|---|"]
            for x in A["shot"]["rows"][:60]:
                L.append("| %d | %s | %s | %s..%s | %d | %s | %s -> %s | %s |" % (
                    x["brush"], x["shader"].rsplit("/", 1)[-1], x["contents"], x["bmin"], x["bmax"], x["rays"],
                    ",".join("%s:%d" % kv for kv in x["kinds"].items()), x["example"]["from"], x["example"]["stop"], x["waived"] or ""))
            if len(A["shot"]["rows"]) > 60:
                L.append("| ... %d more brushes (absence_report.json) | | | | | | | |" % (len(A["shot"]["rows"]) - 60))
        if A.get("dshot", {}).get("ran") and A["dshot"]["rows"]:
            L += ["", "### dshot (%d mismatched rays of %d, disc bullet rule)" % (A["dshot"]["mismatch_rays"], A["dshot"]["checked"]), "",
                  "| key | what | rays | kinds | example from -> aim: ours stop / disc stop | waived |", "|---|---|---|---|---|---|"]
            for x in A["dshot"]["rows"][:60]:
                e = x["example"]
                L.append("| %s | %s | %d | %s | %s -> %s: %s / %s | %s |" % (
                    x["key"], x["what"], x["rays"], ",".join("%s:%d" % kv for kv in x["kinds"].items()), e["from"], e["aim"],
                    e["stop_ours"], e["stop_disc"], x["waived"] or ""))
            if len(A["dshot"]["rows"]) > 60:
                L.append("| ... %d more (absence_report.json) | | | | | |" % (len(A["dshot"]["rows"]) - 60))
        if A["step"]["ran"]:
            L += ["", "### step", "", "| place | links | source | need | dz | standing | crouched | stalled by | hits | waived |", "|---|---|---|---|---|---|---|---|---|---|"]
            for x in A["step"]["rows"]:
                L.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (x["at"], x["links"], x["src"], x["need"], x["dz"],
                                                                          x["stand"], x["crouch"], x["why"], ",".join(x["hits"][:3]), x["waived"] or ""))
        if A["spawn"]["ran"]:
            L += ["", "### spawn (%s, walk %s)" % (A["spawn"]["verdicts"], "complete" if A["spawn"]["walk_completed"] else "INCOMPLETE"), "",
                  "| verdict | side i | rec / name | class | group | starters (fired) | flags | at | waived |", "|---|---|---|---|---|---|---|---|---|"]
            for x in A["spawn"]["rows"]:
                L.append("| %s%s | %s %s | %s | %s | %s | %s (%s) | %s | %s | %s |" % (
                    x["verdict"], "" if x["fail"] else " (info)", x["side"], x["i"], x.get("rec") or x.get("name", ""), x.get("class", ""),
                    x.get("group"), " ".join(map(str, x.get("starters", []))) or ("in data" if x.get("starter_in_data") else "-"),
                    " ".join(map(str, x.get("starters_fired", []))), " ".join(x.get("flags", [])), x.get("at", ""), x["waived"] or ""))
    open(os.path.join(out, "ABSENCE_REPORT.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    json.dump(results, open(os.path.join(out, "absence_report.json"), "w"), indent=1, default=str)


def geo_run(maps, paks, out):
    """geoaudit --strict for each map, side by side at BelowNormal (offline). geo/done.json names the pak and the tool a
    result belongs to: the same pair is not run again, any other old result is removed first"""
    jobs = []
    for m in maps:
        pk3, d = os.path.join(paks, "zzzz_%s.pk3" % m), os.path.join(out, m, "geo")
        os.makedirs(d, exist_ok=True)
        want, mark, res = [_sha(pk3), _sha(os.path.join(HERE, "geoaudit.py"))], os.path.join(d, "done.json"), os.path.join(d, "geoaudit.json")
        if os.path.exists(mark) and os.path.exists(res) and json.load(open(mark)) == want:
            continue
        for f in (mark, res):
            if os.path.exists(f):
                os.remove(f)
        lg = open(os.path.join(d, "geo.log"), "w")
        jobs.append((m, mark, want, lg, subprocess.Popen(
            [PY, os.path.join(HERE, "geoaudit.py"), pk3, m, d, "--strict", "--cells"], stdout=lg, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0))))
    for m, mark, want, lg, p in jobs:
        rc = p.wait()
        lg.close()
        if rc == 0:
            json.dump(want, open(mark, "w"))
        print("geo %s rc %d" % (m, rc), flush=True)
    return max([p.returncode != 0 for *_x, p in jobs] or [0])


def lost_run(maps, paks, out):
    """[int116 2026-12-25, bug-14257] lostcells.py: the last released pak against this one, place by place"""
    if not PREV:
        print("lost: no --prev / BYO_PREV, not run", flush=True)
        return
    for m in maps:
        old, new = os.path.join(PREV, "zzzz_%s.pk3" % m), os.path.join(paks, "zzzz_%s.pk3" % m)
        d = os.path.join(out, m, "lost")
        os.makedirs(d, exist_ok=True)
        want = [_sha(old), _sha(new)] + [_sha(os.path.join(HERE, f)) for f in ("geoaudit.py", "lostcells.py", "lost_cells.json")]
        mark, res = os.path.join(d, "done.json"), os.path.join(d, "lostcells.json")
        if os.path.exists(mark) and os.path.exists(res) and json.load(open(mark)) == want:
            continue
        for f in (mark, res):
            if os.path.exists(f):
                os.remove(f)
        cells, jobs = {}, []
        for k, pk in (("old", old), ("new", new)):
            g = os.path.join(out, m, "geo", "cells.npy")
            gd = os.path.join(out, m, "geo", "done.json")
            if k == "new" and os.path.exists(g) and os.path.exists(gd) and json.load(open(gd))[0] == want[1]:
                cells[k] = g
                continue
            c = os.path.join(d, k)
            cells[k] = os.path.join(c, "cells.npy")
            with open(os.path.join(d, k + ".log"), "w") as lg:
                jobs.append((k, subprocess.Popen([PY, os.path.join(HERE, "geoaudit.py"), pk, m, c, "--strict", "--cells"],
                                                 stdout=lg, stderr=subprocess.STDOUT)))
        bad = [k for k, p in jobs if p.wait()]
        if bad:
            print("lost %s: the walk of the %s pak failed" % (m, " and ".join(bad)), flush=True)
            continue
        with open(os.path.join(d, "lost.log"), "w") as lg:
            rc = subprocess.call([PY, os.path.join(HERE, "lostcells.py"), old, new, m, d, "--old-cells", cells["old"],
                                  "--new-cells", cells["new"]], stdout=lg, stderr=subprocess.STDOUT)
        if rc == 0:
            json.dump(want, open(mark, "w"))
        print("lost %s rc %d" % (m, rc), flush=True)


def cmd_lost(a):
    """the lost step alone, before anything is converted for good or any client starts"""
    out = os.path.join(a.out, conv_state()[1])
    lost_run(a.maps.split(","), a.paks, out)
    rc = 0
    for m in a.maps.split(","):
        g = judge(m, os.path.join(out, m), {})["audits"]["lost"]
        print("lost %s: %s" % (m, "NOT RUN" if not g["ran"] else "%s, %d places lost in %d areas, %d not explained" % (
            "FAIL" if g["fails"] else "ok", g["checked"], len(g["areas"]), g["unexplained"])))
        rc |= not g["ran"] or g["fails"] != 0
    return int(rc)


def cmd_geo(a):
    """the geo step alone, all maps at once; the later 'run' of each map takes these results"""
    out = os.path.join(a.out, conv_state()[1])
    rc = geo_run(a.maps.split(","), a.paks, out)
    for m in a.maps.split(","):
        g = judge(m, os.path.join(out, m), {})["audits"]["geo"]
        print("geo %s: %s" % (m, "NOT RUN" if not g["ran"] else "%s %s, baseline %s" % ("FAIL" if g["fails"] else "ok", g["now"], g["baseline"])))
        rc |= g["fails"] != 0
    return int(rc)


def cmd_run(a):
    digest, ver = conv_state()
    out = os.path.join(a.out, ver)
    os.makedirs(out, exist_ok=True)
    W = waivers()
    if a.mod:
        os.environ["BYO_MOD"] = os.path.abspath(a.mod)
    if a.release:
        os.environ["BYO_RELEASE"] = os.path.abspath(a.release)
    walks = dict(kv.split("=", 1) for kv in (a.walk or []))
    for m in a.maps.split(","):
        if m in WALK_ONLY and m not in walks and not a.offline and not a.no_walk:
            raise SystemExit("ABSENCE GATE STOPPED: %s needs its own walk: %s" % (m, WALK_ONLY[m]))
    results = []
    for m in a.maps.split(","):
        mdir = os.path.join(out, m)
        os.makedirs(mdir, exist_ok=True)
        log = os.path.join(mdir, "audit.log")
        pk3 = os.path.join(a.paks, "zzzz_%s.pk3" % m)
        sh([PY, os.path.join(HERE, "shotaudit.py"), pk3, m, mdir], log)
        sh([PY, os.path.join(HERE, "drawnshot.py"), pk3, m, mdir], log)
        sh([PY, os.path.join(HERE, "stepaudit.py"), pk3, m, mdir], log)
        geo_run([m], a.paks, out)          # nothing to do when the geo step already judged this very pak
        lost_run([m], a.paks, out)
        if not a.offline:
            sys.path.insert(0, HERE)
            import scriptpin  # noqa: E402
            rec = scriptpin.pin(CLIENT, ("home",), a.paks, scriptpin.mod_dir())
            try:
                link_paks(CLIENT, ("home",), a.paks, rec)
                link_release(CLIENT, ("home",), rec)
                if not a.no_draw:
                    if slot("absence drawaudit %s SP client muted capped 60" % m):
                        try:
                            must([PY, os.path.join(HERE, "drawaudit.py"), m, os.path.join(mdir, "draw"), "--folder", CLIENT,
                                  "--port", os.environ.get("BYO_DRAWPORT", "12871")], log)
                        finally:
                            unslot()
            finally:
                scriptpin.restore(rec)      # [flwire-11] the draw client's home as it was, pass or fail
            if not a.no_walk:
                wl = walks.get(m) or walk(m, os.path.join(mdir, "walk"), a.paks)
                sh([PY, os.path.join(HERE, "spawnaudit.py"), pk3, m, wl, mdir], log)
        elif m in walks:
            sh([PY, os.path.join(HERE, "spawnaudit.py"), pk3, m, walks[m], mdir], log)
        results.append(judge(m, mdir, W))
    report(out, results, digest, ver)
    if not a.no_walk:                          # half a run is no verdict: the walk comes later, then report --stamp judges
        stamp(results, digest, ver, a.paks, out)
    print(open(os.path.join(out, "ABSENCE_REPORT.md"), encoding="utf-8").read().split("\n## ")[0])


def stamp(results, digest, ver, paks, out):
    """[flwire 2026-12-17] MERGE into absence_gate.json: a run with --maps X used to rewrite the file with X alone, dropping
    every other map's pass (and the release check then failed on "maps missing" or, worse, a hand revert was needed after
    each partial run). Now only the maps this run judged are replaced; each map carries its own stamp (converter digest /
    version, paks, date, report), and the file passes only when every map in MAPS is present, passing and stamped with
    the current converter digest. Only the shipping maps (MAPS) decide the pass; any other map (coop_fl_3_1 on its
    branch) is recorded with its own stamp and does not block a release"""
    paks_id = hashlib.sha256("".join("%s:%d" % (p, os.path.getsize(os.path.join(paks, p))) for p in sorted(os.listdir(paks))
                                     if p.endswith(".pk3")).encode()).hexdigest()[:16]
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    relp = release_hashes()
    rep = os.path.join(out, "ABSENCE_REPORT.md")
    try:
        old = json.load(open(GATE))
    except (OSError, ValueError):
        old = {}
    maps = {}
    for m, v in (old.get("maps") or {}).items():
        v = dict(v)
        for k in ("converter_digest", "converter_version", "paks", "paks_id", "date", "report"):
            v.setdefault(k, old.get(k))      # an entry from before per-map stamps inherits the file's own
        maps[m] = v
    for r in results:
        e = {k: (v["fails"] if v["ran"] else "not run") for k, v in r["audits"].items()}
        if r["audits"].get("geo", {}).get("ran"):
            e["geo_counts"] = r["audits"]["geo"]["now"]
        e.update({"pass": r["pass"], "converter_digest": digest, "converter_version": ver, "paks": paks,
                  "paks_id": paks_id, "date": now, "report": rep})
        if relp:
            e["release_paks"] = relp
        # a FAIL of the same converter and paks stays on record beside a later verdict (waived / re-judged)
        p = maps.get(r["map"]) or {}
        if p.get("converter_digest") == digest and p.get("paks_id") == paks_id:
            keep = {k: v for k, v in p.items() if k != "earlier_fail"} if p.get("pass") is False else p.get("earlier_fail")
            if keep:
                e["earlier_fail"] = keep
        maps[r["map"]] = e
    rel = {m: v for m, v in maps.items() if m in MAPS}     # the release judges the shipping maps; others ride along
    digests = {v.get("converter_digest") for v in rel.values()}
    g = {"_doc": "written by docs/tools/byoaudit/absence_gate.py run (merged per map since 2026-12-17: a run replaces only "
                 "the maps it judged); read by 'check' (publish_release.ps1). Counts only.",
         "converter_digest": digest if digests == {digest} else "mixed",
         "converter_version": ver, "paks": paks, "paks_id": paks_id, "date": now, "report": rep,
         "maps": maps,
         "pass": all(v.get("pass") for v in rel.values()) and set(rel) >= set(MAPS) and digests == {digest}}
    json.dump(g, open(GATE, "w"), indent=1)


def cmd_check(a):
    try:
        g = json.load(open(GATE))
    except (OSError, ValueError):
        print("ABSENCE GATE: no absence_gate.json - run `python docs/tools/byoaudit/absence_gate.py run` on the paks the "
              "current converter produced")
        return 1
    digest, ver = conv_state()
    stale = sorted(m for m, v in g.get("maps", {}).items()
                   if m in MAPS and v.get("converter_digest", g.get("converter_digest")) != digest)
    if g.get("converter_digest") != digest or stale:
        print("ABSENCE GATE: the converter changed since the last absence run of %s (stamped %s, %s; now %s) - re-convert "
              "and re-run absence_gate.py run --maps %s" % (", ".join(stale) or "the gate", g.get("converter_version"),
                                                           g.get("date"), ver, ",".join(stale) or "<all>"))
        return 1
    missing = sorted(set(MAPS) - set(g.get("maps", {})))
    if missing:
        print("ABSENCE GATE: no absence run recorded for %s - run absence_gate.py run --maps %s" % (", ".join(missing), ",".join(missing)))
        return 1
    if not g.get("pass"):
        bad = {m: v for m, v in g.get("maps", {}).items() if m in MAPS and not v.get("pass")}
        print("ABSENCE GATE: FAIL %s - see %s; fix, or waive each finding with a reason in absence_waivers.json"
              % (json.dumps(bad), g.get("report")))
        return 1
    if getattr(a, "staged", None):       # publish_release.ps1: the paks the runs mounted must be the paks being shipped
        bad = []
        for m in MAPS:
            rp = g["maps"][m].get("release_paks") or {}
            if not rp:
                bad.append("%s: no release paks recorded (run with --release)" % m)
            for n, h in rp.items():
                q = os.path.join(a.staged, n)
                if os.path.exists(q) and _sha(q) != h:
                    bad.append("%s ran %s %s, staged is %s" % (m, n, h[:12], _sha(q)[:12]))
        if bad:
            print("ABSENCE GATE: FAIL - not run on the staged paks: " + "; ".join(bad))
            return 1
    print("ABSENCE GATE: pass (converter %s, %s)" % (ver, g.get("date")))
    return 0


def pak_files(folder, mapname):
    """name in pak -> sha for every pak a mission mounts: its own and the shared ones, not another mission's"""
    import re
    import zipfile
    me = mapname.split("_", 2)[-1]
    ids = [m.split("_", 2)[-1] for m in MAPS]
    out = {}
    for n in sorted(os.listdir(folder)):
        k = re.search(r"_(%s)(_film)?\.pk3$" % "|".join(ids), n)
        if not n.endswith(".pk3") or (k and k.group(1) != me):
            continue
        z = zipfile.ZipFile(os.path.join(folder, n))
        for i in z.infolist():
            if not i.is_dir():
                out[n + ":" + i.filename] = hashlib.sha256(z.read(i)).hexdigest()
    return out


def cmd_carry(a):
    """[int116 2026-12-25, coordinator's ruling] a stamp may move to a new converter only for paks that did not change"""
    digest, ver = conv_state()
    import shutil
    g = json.load(open(GATE))
    out = os.path.join(a.out, ver)
    walks = dict(kv.split("=", 1) for kv in (a.walk or []))
    rc = 0
    for m in a.maps.split(","):
        v = dict(g["maps"].get(m) or {})
        x, y = pak_files(a.old_paks, m), pak_files(a.paks, m)
        diff = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))
        # the audits of the old conversion are judged again beside the lost step of the new one; --walk <map>=<dir> puts a
        # newer walk's spawnaudit.json in the place of the old one (the walk belongs to the programs, not to the paks)
        d = os.path.join(out, m)
        src = os.path.join(a.old_out, m)
        for f in ("shotaudit.json", "drawnshot.json", "stepaudit.json", "spawnaudit.json", os.path.join("draw", "drawaudit.json"),
                  os.path.join("draw", "refstills_sheet.jpg"), os.path.join("geo", "geoaudit.json"), os.path.join("geo", "done.json")):
            q = os.path.join(walks[m], f) if f == "spawnaudit.json" and m in walks else os.path.join(src, f)
            if os.path.exists(q):
                os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True)
                shutil.copyfile(q, os.path.join(d, f))
        res = judge(m, d, waivers())
        lost = res["audits"]["lost"]
        open_ = {k: x["fails"] for k, x in res["audits"].items() if not x["ran"] or x["fails"]}
        why = ("no pass: %s" % open_ if not res["pass"] else "%d of %d files differ: %s" % (len(diff), len(y), diff[:4]) if diff or not y
               else "the lost step has not passed on the new paks" if not lost["ran"] or lost["fails"] else None)
        if why:
            print("carry %s: REFUSED, %s" % (m, why))
            rc = 1
            continue
        paks_id = hashlib.sha256("".join("%s:%d" % (p, os.path.getsize(os.path.join(a.paks, p))) for p in sorted(os.listdir(a.paks))
                                         if p.endswith(".pk3")).encode()).hexdigest()[:16]
        v["carried_from"] = {k: v.get(k) for k in ("converter_digest", "converter_version", "paks", "paks_id", "date", "report")}
        v["carried_from"]["reason"] = "%d files of %s identical byte for byte in both conversions" % (len(y), m)
        if m in walks:
            v["carried_from"]["walk"] = walks[m]
        if not v.get("pass"):
            v["earlier_fail"] = {k: x for k, x in v.items() if k not in ("earlier_fail", "carried_from")}
        v.update({k: x["fails"] for k, x in res["audits"].items()})
        v.update({"pass": True, "converter_digest": digest, "converter_version": ver, "paks": a.paks, "paks_id": paks_id})
        g["maps"][m] = v
        print("carry %s: ok, %s" % (m, v["carried_from"]["reason"]))
    rel = {m: v for m, v in g["maps"].items() if m in MAPS}
    ds = {v.get("converter_digest") for v in rel.values()}
    g["converter_digest"] = digest if ds == {digest} else "mixed"
    g["converter_version"], g["paks"] = ver, a.paks
    g["pass"] = all(v.get("pass") for v in rel.values()) and set(rel) >= set(MAPS) and ds == {digest}
    json.dump(g, open(GATE, "w"), indent=1)
    return rc


def cmd_report(a):
    digest, ver = conv_state()
    W = waivers()
    results = [judge(m, os.path.join(a.out, m), W) for m in a.maps.split(",") if os.path.isdir(os.path.join(a.out, m))]
    report(a.out, results, digest, ver)
    if a.stamp:
        stamp(results, digest, ver, a.paks, a.out)
    print(open(os.path.join(a.out, "ABSENCE_REPORT.md"), encoding="utf-8").read().split("\n## ")[0])


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--maps", default=",".join(MAPS))
    r.add_argument("--paks", default=PAKS)
    r.add_argument("--out", default=OUT)
    r.add_argument("--offline", action="store_true")
    r.add_argument("--no-draw", action="store_true")
    r.add_argument("--no-walk", action="store_true", help="all but the walk (a later game.dll is coming): no stamp; put the walk's "
                                                          "spawnaudit.json into <out>/<version>/<map> and run report --stamp")
    r.add_argument("--walk", action="append", help="<map>=<server qconsole.log of a finished walk>")
    r.add_argument("--mod", help="mod checkout under test (default: the installed mod)")
    r.add_argument("--release", help="folder with the release paks under test: linked into every harness home, hashes stamped")
    q = sub.add_parser("geo")
    q.add_argument("--maps", default=",".join(MAPS))
    q.add_argument("--paks", default=PAKS)
    q.add_argument("--out", default=OUT)
    for n in ("run", "lost"):
        x = r if n == "run" else sub.add_parser("lost")
        x.add_argument("--prev", default=PREV, help="folder with the last RELEASED conversion's paks (lost step)")
        if n == "lost":
            x.add_argument("--maps", default=",".join(MAPS))
            x.add_argument("--paks", default=PAKS)
            x.add_argument("--out", default=OUT)
    y = sub.add_parser("carry")
    y.add_argument("--maps", required=True)
    y.add_argument("--old-out", required=True, help="<out>/<version> folder with the results of that conversion")
    y.add_argument("--walk", action="append", help="<map>=<folder with the spawnaudit.json of a newer finished walk>")
    y.add_argument("--old-paks", required=True, help="the conversion the stamp on record was made with")
    y.add_argument("--paks", required=True)
    y.add_argument("--out", default=OUT)
    k = sub.add_parser("check")
    k.add_argument("--staged", help="the staged mod tree: fail unless the runs used these very paks")
    p = sub.add_parser("report")
    p.add_argument("out")
    p.add_argument("--paks", default=PAKS)
    p.add_argument("--maps", default=",".join(MAPS))
    p.add_argument("--stamp", action="store_true")
    a = ap.parse_args()
    globals()["PREV"] = getattr(a, "prev", "") or PREV
    sys.exit({"run": cmd_run, "lost": cmd_lost, "carry": cmd_carry, "geo": cmd_geo, "check": cmd_check, "report": cmd_report}[a.cmd](a) or 0)


if __name__ == "__main__":
    main()
