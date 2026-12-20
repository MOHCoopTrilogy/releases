#!/usr/bin/env python3
"""scriptpin - the audits run the scripts they are meant to test, or they stop (2026-12-13).

The 1.10.105 absence gate passed on 1.10.102 map scripts: the walk client's home still held an old
zzzzzz_co-op_hzm_mod_code_int102.pk3, and the home folder wins over the installed mod. So:
  pin(folder, homes, paks, mod)  before a run: every pk3 in a harness home that is neither a pak under test nor this
                                 tool's overlay, and every loose script, is moved to <folder>/_stale; with `mod` (a mod
                                 checkout) its files that differ from the installed mod become one overlay pk3
  verify(run, mapname, mod, pk3) after the map is up: the engine itself (rcon `which`) says which file it runs; its
                                 bytes must equal the checkout's (or the installed mod's), else RuntimeError
The mod checkout comes from BYO_MOD (absence_gate.py --mod); empty = the mod installed in the game folder."""
import hashlib
import os
import re
import shutil
import subprocess
import time
import zipfile

GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
OVERLAY = "z" * 40 + "_audit_mod.pk3"
TEXT = (".scr", ".cfg", ".tik", ".st", ".shader")
LOOSE = ("maps", "coop_mod", "anim", "global")


def mod_dir():
    return os.environ.get("BYO_MOD") or None


def _installed():
    """the installed mod's paks, the winner (last name) first"""
    d = os.path.join(GOG, "maintt")
    at = {f.lower(): os.path.join(d, f) for f in os.listdir(d)}
    rel = os.environ.get("BYO_RELEASE")         # absence_gate.py --release: the paks of the release under test win
    if rel:
        at.update({f.lower(): os.path.join(rel, f) for f in os.listdir(rel)})
    return [at[f] for f in sorted(at, reverse=True) if f.startswith("zzzzzz_co-op_hzm_mod") and f.endswith(".pk3")]


def _lf(b):
    """a checkout has CRLF line ends, the built pak LF: the same script"""
    return (b or b"").replace(b"\r\n", b"\n")


def _from_paks(paks, name):
    for p in paks:
        with zipfile.ZipFile(p) as z:
            hit = next((n for n in z.namelist() if n.lower() == name.lower()), None)
            if hit:
                return z.read(hit)
    return None


def expected(name, mod, pk3):
    """what `name` must be: the converted pak's own data, else the checkout, else the installed mod"""
    if name.endswith("_data.scr"):
        return _from_paks([pk3], name)
    if mod:
        with open(os.path.join(mod, name), "rb") as f:
            return f.read()
    return _from_paks(_installed(), name)


def overlay(mod, out):
    """the checkout's text files that differ from the installed mod, as one pk3"""
    base = {}
    for p in reversed(_installed()):
        with zipfile.ZipFile(p) as z:
            for i in z.infolist():
                if i.filename.lower().endswith(TEXT):
                    base[i.filename.lower()] = hashlib.sha256(_lf(z.read(i))).digest()
    names = subprocess.run(["git", "-C", mod, "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
    n = []
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in names:
            if not f.lower().endswith(TEXT) or not os.path.exists(os.path.join(mod, f)):
                continue
            b = open(os.path.join(mod, f), "rb").read()
            if base.get(f.lower()) != hashlib.sha256(_lf(b)).digest():
                z.writestr(f, b)
                n.append(f)
    return n


def pin(folder, homes, paks, mod=None):
    """returns the record restore() needs: [(moved-to, original)] and the files this run added"""
    rec = {"moved": [], "added": []}
    keep = {f.lower() for f in os.listdir(paks) if f.lower().endswith(".pk3")}
    src = os.path.join(folder, "_audit_mod.pk3")
    if mod:
        n = overlay(mod, src)
        print("scriptpin: %d files of %s over the installed mod: %s" % (len(n), mod, ", ".join(n[:12])), flush=True)
    for h in homes:
        d = os.path.join(folder, h, "maintt")
        os.makedirs(d, exist_ok=True)
        stale = [f for f in os.listdir(d) if f.lower().endswith(".pk3") and f.lower() not in keep]
        for sub in LOOSE:
            for r, _s, fs in os.walk(os.path.join(d, sub)):
                stale += [os.path.relpath(os.path.join(r, f), d) for f in fs if f.lower().endswith(".scr")]
        for f in stale:
            t = os.path.join(folder, "_stale", time.strftime("%Y%m%d_%H%M%S"), h, f)
            os.makedirs(os.path.dirname(t), exist_ok=True)
            shutil.move(os.path.join(d, f), t)
            rec["moved"].append((t, os.path.join(d, f)))
            if f != OVERLAY:
                print("scriptpin: moved out of %s: %s" % (h, f), flush=True)
        if mod and n:
            shutil.copy2(src, os.path.join(d, OVERLAY))
            rec["added"].append(os.path.join(d, OVERLAY))
    return rec


def restore(rec):
    """[flwire-11 2026-12-17] put a harness home back as pin() found it, also after a failed run: the files the run
    added go, the files pin() (or the gate's link_paks) moved aside come back"""
    if not rec:
        return
    for f in reversed(rec.get("added", [])):
        if os.path.exists(f):
            os.remove(f)
    for t, orig in reversed(rec.get("moved", [])):
        if os.path.exists(t) and not os.path.exists(orig):
            os.makedirs(os.path.dirname(orig), exist_ok=True)
            shutil.move(t, orig)
            print("scriptpin: restored %s" % orig, flush=True)
    for t, _o in rec.get("moved", []):
        dd = os.path.dirname(t)
        while os.path.isdir(dd) and not os.listdir(dd) and os.path.basename(dd) != "_stale":
            os.rmdir(dd)
            dd = os.path.dirname(dd)


def verify(run, mapname, pk3, mod=None):
    """run = byoclient.Server or Client (rcon, text). RuntimeError when the running scripts are not the ones under test"""
    names = ["maps/%s.scr" % mapname, "maps/%s_data.scr" % mapname]
    if "_fl_" in mapname:
        names.append("maps/coop_fl_tg.scr")
    res = {}
    for name in names:
        want = expected(name, mod, pk3)
        if want is None:
            if name.endswith("_data.scr"):
                continue
            raise RuntimeError("scriptpin: %s is in neither the checkout nor the installed mod" % name)
        m = None
        for _ in range(60):         # a big map still links its AI paths after 'Spawning Entities Done': no rcon answer till then
            at = len(run.text())
            reply = run.rcon("which " + name)
            time.sleep(1)
            m = re.search(r'File "%s" found (?:in|at) "([^"]+)"' % re.escape(name), reply + run.text()[at:], re.I)
            if m:
                break
        if not m:
            raise RuntimeError("scriptpin: the engine did not say where %s comes from" % name)
        src = m.group(1)
        if src.lower().endswith(".pk3"):
            got = _from_paks([src], name)
        else:
            p = src if src.lower().endswith(".scr") else os.path.join(src, name)
            got = open(p, "rb").read()
        h = [hashlib.sha256(_lf(x)).hexdigest()[:12] for x in (got, want)]
        print("scriptpin: %s runs from %s (%s)" % (name, src, h[0]), flush=True)
        if h[0] != h[1]:
            raise RuntimeError("scriptpin: WRONG SCRIPT - %s runs from %s (%s), under test is %s" % (name, src, h[0], h[1]))
        res[name] = h[0]
    return res
