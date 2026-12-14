"""Exact decode-completeness audit, Frontline 1_1 "Sealed Orders" / 1_3 "Anchor & Anvil" (LOCAL analysis, read only).

  python -I -B fl_audit.py 1_1     -> units_fl_1_1.tsv   (needs trace_fl_1_1.json from fl_trace.py)
  python -I -B fl_audit.py 1_3     -> units_fl_1_3.tsv

Every disc file the level loads is partitioned into unit rows (common.COLS): the sub-units of a file are laid on a
byte-owner map (first claim wins), the unclaimed bytes become one 'rest' row, so rows sum to the file size exactly
(asserted). Evidence, strongest first:
  T  trace_fl_<level>.json: what the CURRENT converter actually read / decoded / sampled (fl_trace.py)
  O  output: the traced pak trace\\zzzz_coop_fl_<level>.pk3 (data script rec arrays, sounds, textures, tiks)
  A  anchor(): converter code with comments / docstrings stripped (common.anchor)
  K  decode knowledge (H:\\hzm_work\\codedecode\\CODE_FINDINGS_fl_1_1*.md, FL_PROGRESS.md), quoted in the note
Record-level field coverage: frac = informative words the converter reads / informative words of the class
(informative = non-zero in at least one instance; read = per-word trace + the header / pose / volume words that
flcore.entities + flscene.volume unpack from the raw record + the inline behaviour-chain strings)."""
import collections
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("HZM_DEV_ROOT", r"C:\mohaa-coop-dev") + r"\docs\tools\frontline")
sys.path.insert(1, HERE)
sys.path.append(r"C:\Users\curry\AppData\Roaming\Python\Python314\site-packages")
import numpy as np  # noqa: E402
import common  # noqa: E402
from common import row, anchor  # noqa: E402
import flcore  # noqa: E402
import flaudio  # noqa: E402
import flanim  # noqa: E402
import flchar  # noqa: E402
import viv  # noqa: E402

LEVEL = sys.argv[1] if len(sys.argv) > 1 else "1_1"
LV = LEVEL.replace("_", "")
# [snd round 2026-11-30] ScrBnk streams with no sender on the level (static proof) -> NA; see snd	ools\scr_class.py
SCRCLS = json.load(open(r"H:\hzm_work\decodeaudit\snd\scr_class.json")).get(LEVEL, {})     if os.path.exists(r"H:\hzm_work\decodeaudit\snd\scr_class.json") else {}
T_ = common.FL_TOOLS
NATFX = []
VGM = r"H:\hzm_work\frontline_tools\hzmconv_release\dist\hzmconv\tools\vgmstream\vgmstream-cli.exe"
TR = json.load(open(os.path.join(HERE, "trace_fl_%s.json" % LEVEL)))
PAK = zipfile.ZipFile(os.path.join(HERE, "trace", "zzzz_coop_fl_%s.pk3" % LEVEL))
PAKN = set(n.lower() for n in PAK.namelist())
DATA = PAK.read("maps/coop_fl_%s_data.scr" % LEVEL).decode("latin-1")
GUNPAK = r"H:\hzm_work\decodeaudit\fl\r103\full\paks\zzzzzzzzzzzzzzzzzzzz_byo_guns_fl.pk3"
CACHE_P = os.path.join(HERE, "fl_cache.json")
CACHE = json.load(open(CACHE_P)) if os.path.exists(CACHE_P) else {}
ROWS = []
disc = flcore.Disc(common.FL_ISO)
D = flcore.level_dir(LEVEL)
SPEC = json.load(open(os.path.join(T_, "fl_levels.json"), encoding="utf-8"))[LEVEL]
MEMB = collections.Counter({k.split(":", 1)[1]: v for k, v in TR["members"].items() if k.startswith(LEVEL + "/")})
VGMSET = collections.defaultdict(set)          # (file, kind, off) -> {sub}
for v in TR["vgm"]:
    if "src" in v and v.get("rc") == 0:
        f, k, o = v["src"]
        VGMSET[(f, k, o)].add(v["sub"])


def add(file, member, kind, typ, uid, nbytes, cls, vis, impact="", ev="", note="", frac="", inst=1):
    ROWS.append(row(game="fl", level=LEVEL, file=file, member=member, kind=kind, type=typ, uid=uid, bytes=int(nbytes),
                    instances=inst, cls=cls, frac=frac, visible=vis, impact=impact, evidence=ev, note=note))


class Owner:
    """byte-owner map of one buffer: claim(lo, hi, label) - first claim wins; parts() -> {label: bytes}, rest"""
    def __init__(self, n):
        self.n = n
        self.m = np.full(n, -1, dtype=np.int32)
        self.labels = []

    def claim(self, lo, hi, label):
        lo, hi = max(0, int(lo)), min(self.n, int(hi))
        if hi <= lo:
            return
        k = len(self.labels)
        self.labels.append(label)
        seg = self.m[lo:hi]
        seg[seg < 0] = k

    def parts(self):
        cnt = np.bincount(self.m[self.m >= 0], minlength=len(self.labels))
        out = collections.Counter()
        for k, lab in enumerate(self.labels):
            out[lab] += int(cnt[k])
        return out, int((self.m < 0).sum())


# ------------------------------------------------------------------ audio helpers
def vgm_meta(path_key, buf, sub):
    k = "%s#%s" % (path_key, sub)
    if k in CACHE:
        return CACHE[k]
    fd, p = tempfile.mkstemp(suffix=".bnk", dir=os.path.join(HERE, "tmp"))
    os.write(fd, buf)
    os.close(fd)
    try:
        r = subprocess.run([VGM, "-m", "-s", str(sub), p], capture_output=True, text=True, creationflags=0x08000000)
        t = r.stdout
    finally:
        os.remove(p)
    g = lambda rx, d=0: (lambda m: m.group(1) if m else d)(re.search(rx, t))  # noqa: E731
    meta = {"rate": int(g(r"sample rate: (\d+)", 0)), "ch": int(g(r"channels: (\d+)", 1)),
            "samples": int(g(r"stream total samples: (\d+)", 0)), "enc": g(r"encoding: (.*)", "?"),
            "count": int(g(r"stream count: (\d+)", 1))}
    CACHE[k] = meta
    return meta


def est_bytes(m):
    e = m["enc"].lower()
    if "ima" in e or "adpcm" in e:
        return m["samples"] * m["ch"] * 36 // 64
    if "pcm" in e and "16" in e:
        return m["samples"] * m["ch"] * 2
    if "pcm" in e:
        return m["samples"] * m["ch"]
    return m["samples"] * m["ch"] // 2


# per bank: what the converter takes it for (flpack config), for the notes
BANK_ROLE = {"GunBnk": "weapon sounds", "ImpBnk": "impacts", "Load": "barks / one-shots (AEMS modules 14 / 15)",
             "MovBnk": "footsteps / foley", "ScrBnk": "dialogue / scripted cues", "StrBnk": "streamed beds",
             "VehBnk": "vehicle engines", "VocBnk": "vocal efforts"}


_OSB = None


def load_static(f, b):
    """[flgaps 2026-12-01] static proof for the samples of a LOADED one-shot bank that the disc never plays audibly:
    -> {stream: reason}. (a) slot 0 = digital silence (every bank's entry 1; peak 0, measured), the sample the
    non-speaking voice families point at; (b) a live slot that NO path of the bank's own AEMS graph can select - every
    family's sample set over every event range of module 15 (flaudio.bark_slots, events 0..39) and module 14's sets -
    e.g. 11Load3 slot 141 sits at set index 132 between event 7's range 130..131 and event 8's 140..141"""
    import flaudio
    if not re.search(r"LOAD\d+\.ABK$", f.upper()):
        return {}
    live = flaudio.bnk_live_streams(b)
    reach = set()
    for fam in flaudio.bark_slots(b, events=range(0, 40)).values():
        for sl in fam.values():
            reach |= set(sl)
    for mod in (14, 15):
        g = flaudio.aems_graph(b, mod)
        if mod == 14:
            for nd in g.values():
                if nd["type"] == (4, 0x0B):
                    reach |= set(flaudio.aems_set_slots(b, nd))
    out = {}
    for slot, st in live.items():
        if slot == 0:
            out[st] = "slot 0: digital silence (peak 0), the sample of the non-speaking voice families"
        elif slot not in reach:
            out[st] = "BNK slot %d is outside every event range of the bank's module 15 / 14 graph: never selected" % slot
    return out


# [flgaps 2026-12-01] a vehicle bank no class of the level reaches (fl_levels.json <level>._vehicle_engines, static)
VEH_UNREACHED = {"1_3": "no 1_3 class reaches 13VehBnk: no HierobjVehicle / GunVehicle / TankVehicle, the "
                        "MovingMech / AnimatedMovingMech engine-start functions are never called (fl_levels 1_3._vehicle_engines)"}


# [flanvil 2026-12-02] 1_1 11VehBnk: the Panzer sends its module-16 arguments ONCE at begin (no AEMSEVENT(2) sender;
# measured bp_tank.log: running level 8 at 49.1 m), so the level never changes and the two gear-change one-shots (slots
# 8 / 21, the bank's only samples besides the idle / drive loops the converter plays) never fire (fl_levels.json
# 1_1._vehicle_engines). The jeep never reaches its engine-sound code.
VEH_FROZEN = {"1_1": "the gear-change one-shots (slots 8 / 21): the tank's module-16 arguments are sent once at begin "
                     "and never updated (bp_tank.log), so the running level never changes and no gear change fires"}


def oneshot_unloaded(f):
    """[snd round 3, 2026-11-30] <l>LOAD<n>.ABK that no placed LoadOneShotSound record names (word 14): that class's
    LOADONESHOTSOUNDBANK(attr 2) is the only loader in the level's behaviour listings, so the disc never loads the bank"""
    global _OSB
    m_ = re.search(r"LOAD(\d+)\.ABK$", f.upper())
    if not m_:
        return False
    if _OSB is None:
        import flscene
        _OSB = {flscene.words(e)[14] for e in flcore.Level(disc, LEVEL).entities()
                if "LoadOneShotSound" in e["strs"] and len(flscene.words(e)) > 14}
    return int(m_.group(1)) not in _OSB


# [flsnd 2026-12-05] a level bank sample that is the SAME PCM as a stream the guns pak (flguns, level 7_1) converts, at
# the same place of the same AEMS graph (module, sample set, index): the player's disc gun plays it on the same trigger
def pcm_sha(path_key, buf, sub):
    k = "pcm#%s#%s" % (path_key, sub)
    if k in CACHE:
        return CACHE[k]
    fd, p = tempfile.mkstemp(suffix=".bnk", dir=os.path.join(HERE, "tmp"))
    os.write(fd, buf)
    os.close(fd)
    w = p + ".wav"
    try:
        subprocess.run([VGM, "-o", w, "-s", str(sub), p], capture_output=True, creationflags=0x08000000)
        import wave
        with wave.open(w) as f_:
            fr = f_.readframes(f_.getnframes())
        v = [hashlib.sha1(fr).hexdigest(), not any(fr)]
    except Exception:
        v = [None, False]
    finally:
        for q in (p, w):
            if os.path.exists(q):
                os.remove(q)
    CACHE[k] = v
    return v


def set_pos(abk, slot):
    """{(module, set id, index)} of every AEMS sample set naming a BNK slot"""
    out = set()
    for m in flaudio.aems_modules(abk):
        for nd in flaudio.aems_graph(abk, m["module"]).values():
            if nd["type"] == (4, 11):
                try:
                    sl = flaudio.aems_set_slots(abk, nd)
                except Exception:
                    continue
                out |= {(m["module"], nd["id"], i) for i, x in enumerate(sl) if x == slot}
    return out


_GUN71 = {}

# [flsnd 2026-12-06] bank samples proven never sent on the level (FL FIDELITY SX22 / SX24): (level, BANK, stream) ->
# (evidence, reason)
_MOV_NEVER = ("K flsnd emt scan + native module-4 senders + cbs_sends (FIDELITY SX22)",
              "MovBnk big set 0x1c74 index %d = movement action %d: no clip of the level's only emt carries it, the native "
              "module-4 senders send events 0 / 9 / 20 and the surface-step actions only, and the level's scripts send "
              "modules 1 and 7 only")
_IMP3 = ("K r100 senders FINDINGS (impact demux 0x66b) + cbs_sends (FIDELITY SX24)",
         "ImpBnk module 3 event 3 -> set 0x804: no native sender (0x80340 / 0x80420 call sites send events 1 / 2 / 4 / 5) "
         "and the level's scripts send modules 1 and 7 only")
_TAIL13 = ("K flsnd 13GunBnk tables (FIDELITY SX24)",
           "GunBnk module 1 tail set 0xa59 index %d: table 0xad4 sends indexes 0..2 only for ammo type 7 (the M1 Garand); "
           "13GunBnk has no Garand body (BNK slot 6 not live: no Garand fires on Anchor & Anvil)")
FLSND_NEVER = {("1_1", "11MOVBNK.ABK", 10): (_MOV_NEVER[0], _MOV_NEVER[1] % (19, 40)),
               ("1_3", "13MOVBNK.ABK", 1): (_MOV_NEVER[0], _MOV_NEVER[1] % (1, 22)),
               ("1_1", "11IMPBNK.ABK", 11): _IMP3, ("1_3", "13IMPBNK.ABK", 3): _IMP3,
               ("1_3", "13GUNBNK.ABK", 19): (_TAIL13[0], _TAIL13[1] % 0),
               ("1_3", "13GUNBNK.ABK", 20): (_TAIL13[0], _TAIL13[1] % 1),
               ("1_3", "13GUNBNK.ABK", 21): (_TAIL13[0], _TAIL13[1] % 2)}


def gun71():
    """{(module, set, index): (stream, pcm sha1)} of the 7_1 GunBnk streams the traced guns pak decoded"""
    if _GUN71:
        return _GUN71
    # [flsnd 2026-12-06] every GunBnk the traced guns pak decodes, not only 7_1: flguns.HIQ_LEVELS takes the Colt's
    # reload from 11GunBnk 34..36 and the MP40's out / in / bolt from 13GunBnk 30..32 (the full-rate takes)
    srcs = sorted({str(v["src"][0]).upper() for v in (GUNS.get("vgm") or []) if "src" in v and v.get("rc") == 0
                   and "GUNBNK" in str(v["src"][0]).upper()}, key=lambda x: (x != "DATA/7/7_1/71GUNBNK.ABK", x))
    for f71 in srcs:
        subs = sorted({v["sub"] for v in (GUNS.get("vgm") or []) if "src" in v and str(v["src"][0]).upper() == f71
                       and v.get("rc") == 0})
        b71 = disc.read(f71)
        tail = b71[b71.find(b"BNKl"):]
        inv = {st: sl for sl, st in flaudio.bnk_live_streams(b71).items()}
        for st in subs:
            sh = pcm_sha(f71, tail, st)[0]
            for pos in set_pos(b71, inv.get(st, -1)):
                _GUN71.setdefault(pos, [])
                _GUN71[pos].append((st, sh, f71))
    _GUN71.setdefault(None, None)
    return _GUN71


def bank(f, b):
    o = b.find(b"BNKl")
    if o >= 0 and oneshot_unloaded(f):
        add(f, "", "file", "abk.unloaded", os.path.basename(f), len(b), "NA", 1, "-",
            "K snd round 3 (LoadOneShotSound records, static)", "one-shot bank no LoadOneShotSound record loads on this level")
        return
    role = next((v for k, v in BANK_ROLE.items() if k.lower() in f.lower()), "bank")
    # impact of a sample that is never decoded, by what the bank carries
    imp_d = "M-H" if "scrbnk" in f.lower() else "M" if ("load" in f.lower() or "vehbnk" in f.lower()) else "L"
    if o < 0:
        add(f, "", "file", "abk.noBNK", "", len(b), "C" if TR["files"].get(f) else "D", 0, ev="T read" if
            TR["files"].get(f) else "", note="bank header only (stream refs for the .ast)")
        return
    tail = b[o:]
    first = vgm_meta(f, tail, 1)
    n = first["count"]
    subs = set()
    for key, s in VGMSET.items():
        if key[0] == f and key[1] in ("BNKl", "file"):
            subs |= s
    sizes = {}
    for s in range(1, n + 1):
        sizes[s] = est_bytes(vgm_meta(f, tail, s))
    tot = sum(sizes.values())
    scale = min(1.0, (len(tail) - 64) / tot) if tot else 0
    used = 0
    lst = load_static(f, b)
    for s in range(1, n + 1):
        nb = int(sizes[s] * scale)
        used += nb
        hit = s in subs
        sc = SCRCLS.get(str(s)) if "scrbnk" in f.lower() and not hit else None
        if sc and sc["cls"] == "NA":
            add(f, "BNKl", "sample", "abk.sample", "%s#%d" % (os.path.basename(f), s), nb, "NA", 1, "-",
                "K snd/scr_class.json (static sender proof)", "no sender on this level: " + sc["reason"])
            continue
        if not hit and s in lst:
            add(f, "BNKl", "sample", "abk.sample", "%s#%d" % (os.path.basename(f), s), nb, "NA", 1, "-",
                "K flgaps load_static (AEMS graph / decoded silence)", "never audible on the disc: " + lst[s])
            continue
        if not hit and "vehbnk" in f.lower() and LEVEL in VEH_FROZEN:
            add(f, "BNKl", "sample", "abk.sample", "%s#%d" % (os.path.basename(f), s), nb, "NA", 1, "-",
                "K fl_levels _vehicle_engines (decodeaudit r100 aems, bp_tank.log)", "never played on the disc: " + VEH_FROZEN[LEVEL])
            continue
        if not hit and "vehbnk" in f.lower() and LEVEL in VEH_UNREACHED:
            add(f, "BNKl", "sample", "abk.sample", "%s#%d" % (os.path.basename(f), s), nb, "NA", 1, "-",
                "K fl_levels _vehicle_engines (static)", "never played on the disc: " + VEH_UNREACHED[LEVEL])
            continue
        if not hit and "gunbnk" in f.lower() and GUNS.get("vgm"):
            inv_ = {st_: sl_ for sl_, st_ in flaudio.bnk_live_streams(b).items()}
            sh_ = pcm_sha(f, tail, s)[0]
            g71_ = [x for pos_ in set_pos(b, inv_.get(s, -1)) for x in (gun71().get(pos_) or [])]
            own_ = [x for x in g71_ if x[2] == f.upper() and x[0] == s]
            g71_ = [x for x in g71_ if x[1] == sh_ and sh_]
            if own_:
                add(f, "BNKl", "sample", "abk.sample", "%s#%d" % (os.path.basename(f), s), nb, "C", 1, "",
                    "T guns pak decodes this stream itself (flguns.HIQ_LEVELS: the full-rate take of the player's gun)",
                    role + " (the player's disc gun, flguns, on the same trigger)")
                continue
            if g71_:
                add(f, "BNKl", "sample", "abk.sample", "%s#%d" % (os.path.basename(f), s), nb, "C", 1, "",
                    "T guns pak: PCM-identical (sha1 %s) to %s stream %d, which the traced guns pak decodes, "
                    "at the same AEMS module / set / index" % (sh_[:12], "7_1 GunBnk" if "7_1" in g71_[0][2] else
                                                               os.path.basename(g71_[0][2]), g71_[0][0]),
                    role + " (the player's disc gun, flguns, on the same trigger)")
                continue
        nv_ = FLSND_NEVER.get((LEVEL, os.path.basename(f).upper(), s))
        if not hit and nv_:
            add(f, "BNKl", "sample", "abk.sample", "%s#%d" % (os.path.basename(f), s), nb, "NA", 1, "-", nv_[0],
                "never played on the disc: " + nv_[1])
            continue
        if not hit and "impbnk" in f.lower() and pcm_sha(f, tail, s)[1]:
            add(f, "BNKl", "sample", "abk.sample", "%s#%d" % (os.path.basename(f), s), nb, "NA", 1, "-",
                "K flsnd decoded silence (every PCM sample 0)", "never audible on the disc: digital silence (module 3 "
                "event 5 -> slot 16, r100 senders FINDINGS: the impact demux 0x66b)")
            continue
        if not hit and "vocbnk" in f.lower() and pcm_sha(f, tail, s)[1]:
            add(f, "BNKl", "sample", "abk.sample", "%s#%d" % (os.path.basename(f), s), nb, "NA", 1, "-",
                "K flsnd decoded silence (every PCM sample 0)", "never audible on the disc: the bank's only sample is "
                "digital silence (r100 senders: module 8 is never sent on 1_1 either)")
            continue
        add(f, "BNKl", "sample", "abk.sample", "%s#%d" % (os.path.basename(f), s), nb, "C" if hit else "D", 1,
            "" if hit else imp_d, "T vgmstream subsong" if hit else "decodable (vgmstream); never decoded by the "
            "converter" + ("; " + sc["reason"] if sc else ""), role)
    add(f, "BNKl", "rest", "abk.bnkheader", os.path.basename(f), len(tail) - used, "C", 0,
        ev="vgmstream BNK header", note="sample headers + size-estimate remainder (sizes = samples x codec rate)")
    # AEMS header: event graph + bank ref runs.
    # [flanvil 2026-12-02] MEASURED per module instead of the fixed 0.5 / 0.2: frac = 0.2 (the stream-ref runs) + 0.8 x
    # the bank's graph objects weighted by what the converter reads of each module: 0.5 its SELECTION logic (which sample
    # for which event / surface / speed), 0.5 its PARAMETERS (the pitch / volume nodes and randomisers). Each credit
    # needs its call anchored in converter code (A); the module numbers are the decoded EventSystem indices.
    ev = anchor(r"bank_stream\(|_ref_runs\(", T_)
    kind = next((k for k in ("Load", "MovBnk", "VehBnk", "GunBnk", "ImpBnk", "ScrBnk", "VocBnk") if k.lower() in f.lower()), None)
    credit_rx = {   # kind -> module -> (selection regex, parameter regex, parameter share of the 0.5)
        "Load": {15: (r"bark_slots\(", r"stream_params\(abk, \(15", 1.0), 14: (None, r"stream_params\(abk, \(15, 14", 1.0)},
        "MovBnk": {4: (r"step_sets\(", r"step_sets\(", 0.5)},             # step_sets reads the pitch tables, not volume
        "VehBnk": {16: (r"vehicle_loops\(", r"vehicle_params\(", 1.0)},
        "GunBnk": {6: (r"aems_graph\(abk, 6\)", None, 0)},
        "ImpBnk": {3: (None, r"stream_params\(abk, \(3", 1.0), 5: (None, r"stream_params\(abk, \(3, 5", 1.0)},
    }.get(kind, {})
    tot_o, got, evs, what = 0, 0.0, [], []
    for md in flaudio.aems_modules(b):
        n_ = md["objects"]
        tot_o += n_
        sel, par, share = credit_rx.get(md["module"], (None, None, 0))
        a1 = anchor(sel, T_) if sel else ""
        a2 = anchor(par, T_) if par else ""
        c_ = (0.5 if a1 else 0) + (0.5 * share if a2 else 0)
        got += n_ * c_
        evs += [x for x in (a1, a2) if x]
        what.append("m%d %s%s" % (md["module"], "sel" if a1 else "-", "+par" if a2 and share >= 1 else ("+pitch" if a2 else "")))
    fr_ = 0.2 + 0.8 * (got / tot_o if tot_o else 0)
    add(f, "AEMS", "rest", "abk.aems", os.path.basename(f), o, "P", 1, "M", "A " + "; ".join([ev] + sorted(set(evs))),
        "AEMS event graph: ref runs + per module (selection / parameters read): " + ", ".join(what),
        frac=round(fr_, 3))


def schl_file(f, b, typ, role):
    segs = flaudio.split_schl(b)
    own = Owner(len(b))
    p = 0
    labs = []
    for k, s in enumerate(segs):
        at = b.find(s[:64], p)
        if at < 0:
            continue
        p = at + 1
        own.claim(at, at + len(s), k)
        labs.append((k, at, len(s)))
    parts, rest = own.parts()
    hits = set(o for (ff, kk, o) in VGMSET if ff == f and kk == "SCHl")
    sha = {k: hashlib.sha1(segs[k]).digest() for k, _a, _n in labs}
    conv = set(sha[k] for k, at, _n in labs if at in hits)
    for k, at, n in labs:
        hit = at in hits
        if not hit and sha[k] in conv:
            add(f, "", "stream", typ, "%s@%x" % (os.path.basename(f), at), parts[k], "NA", 1, "",
                "byte-identical to a converted stream (sha1)", role + ": intro copy, the same audio as the converted "
                "loop (the trace matches identical streams to the first copy)")
            continue
        add(f, "", "stream", typ, "%s@%x" % (os.path.basename(f), at), parts[k], "C" if hit else "D", 1,
            "" if hit else ("M" if typ == "mus.segment" else "L"), "T vgmstream on the stream" if hit else
            "SCHl stream, decodable; not converted" + (" (the converter's walk of the music map never plays it)"
                                                        if typ == "mus.segment" else ""), role)
    if rest:
        add(f, "", "rest", typ + ".rest", os.path.basename(f), rest, "NA", 0, note="padding between streams")


# ------------------------------------------------------------------ data-script record evidence
REC_EMIT = collections.defaultdict(set)
for arr, rec in re.findall(r"level\.(fl_\w*rec)(?:\[[^\]]*\])+ = (\d+)", DATA):     # [trigrec 2026-11-30] 2-D arrays too (fl_area_trig_rec[a][j], fl_pg_trig_rec[k][t])
    REC_EMIT[int(rec)].add(arr)
for o in SPEC.get("object_meshes", []):
    if isinstance(o.get("object"), int):
        REC_EMIT[o["object"]].add("fl_levels.object_meshes")


# the hand-written map script, comments stripped (a class named only in a comment is no evidence)
MAPSCR = re.sub(r"//[^\n]*|/\*.*?\*/", "", open(os.environ.get("HZM_MOD_ROOT", r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod") + r"\maps\coop_fl_%s.scr"
                                             % LEVEL, encoding="latin-1").read(), flags=re.S)
SPECTXT = json.dumps(SPEC)
N_HEALTH = len(re.findall(r"level\.fl_health\[\d+\] =", DATA))
N_AMMO = len(re.findall(r"level\.fl_ammo\[\d+\] =", DATA))
N_GUNPK = len(re.findall(r"level\.fl_gun_pick\[[^\]]+\] =", DATA))


# classes the data script emits under a role key instead of the class name (checked by hand in the data script)
ROLE_KEY = {"Jeep_Driver": r'fl_jeepcrew\["driver"\]', "Jeep_Gunner": r'fl_jeepcrew\["gunner"\]',
            "Jeep_Passenger": r'fl_jeepcrew\["passenger"\]'}


def class_ev(cls_, n_health, n_ammo):
    """output evidence that a class's records reach the game without a per-record rec array"""
    if cls_ in ROLE_KEY and re.search(ROLE_KEY[cls_], DATA):
        return "O data script %s" % ROLE_KEY[cls_].replace("\\", "")
    q = '"%s"' % cls_
    if q in DATA:
        return "O data script keys on %s" % cls_
    if cls_.startswith("Health") and n_health == N_HEALTH:
        return "O fl_health x%d = every Health* record" % N_HEALTH
    if cls_.endswith("Ammo") and n_ammo == N_AMMO:
        return "O fl_ammo x%d = every *Ammo record" % N_AMMO
    if cls_ in SPECTXT:
        return "A fl_levels.json %s rule" % LEVEL
    if re.search(r"\b%s\b" % re.escape(cls_), MAPSCR):
        return "O map script coop_fl_%s.scr names %s" % (LEVEL, cls_)
    return ""


def strings_words(raw):
    """word indices covered by the inline C strings flcore.entities extracts"""
    out = set()
    for m in re.finditer(rb"[A-Za-z_][A-Za-z0-9_]{3,}(?=\x00)", raw):
        for w in range(m.start() // 4, (m.end() + 1 + 3) // 4):
            out.add(w)
    return out


_CBS = {}


def rec_class(e, L):
    """a record's class: the first chain string that names a behaviour script (<class>.cbs) on the level, else the
    first string that is not a 'Start...' state (inv13 rule), else '(kind N)'"""
    if not _CBS:
        _CBS.update({k.rsplit(".", 1)[0].lower(): k.rsplit(".", 1)[0] for k in L.files if k.lower().endswith(".cbs")})
    for x in e["strs"]:
        if x.lower() in _CBS and not x.lower().startswith("start"):
            return _CBS[x.lower()]
    for x in e["strs"]:
        if not x.lower().startswith("start") and re.fullmatch(r"[A-Z][A-Za-z0-9_]+", x):
            return x
    for x in e["strs"]:
        if x.lower() in _CBS:
            return _CBS[x.lower()]
    return "(kind %d)" % struct.unpack_from("<I", e["raw"], 12)[0]


HDR_WORDS = set(range(0, 13))       # id, size, ?, kind, pos xyzw, quat, volume (w11 / w12): flcore + flscene.volume


def bpd(f, member, b, L):
    sec = L.bpd_sections()
    own = Owner(len(b))
    own.claim(0, 16 + 8 * 12, "header")
    # section 2: the particle sprites (SHPX images embedded in the .bpd, offsets in the table)
    o2, n2 = sec[2]
    spr = list(struct.unpack_from("<%dI" % n2, b, o2)) if n2 else []
    tiks = " ".join(PAK.read(n).decode("latin-1") for n in PAK.namelist() if n.startswith("models/emitters/") or
                    n.startswith("models/fx/") or n.endswith(".tik") and "fx" in n)
    tex_hits = set(int(x) for x in re.findall(r"fl%s_pfx(\d+)" % LV, tiks))
    spr_dec = anchor(r"bpd_sections\(\)\[2\]", T_)
    for s in spr:
        if b[s:s + 4] == b"SHPX":
            own.claim(s, s + struct.unpack_from("<I", b, s + 4)[0], ("spr", s))
    ents = L.entities()
    for e in ents:
        own.claim(e["off"], e["off"] + e["size"], ("rec", e["i"]))
    # section 4: effect templates (240 B each), named through section 8 (flpfx.templates)
    import flpfx
    tpl = {}
    o4, n4 = sec[4]
    named = {struct.unpack_from("<I", raw, 0x48)[0]: nm for _h, (nm, raw) in flpfx.templates(L).items()}
    for k in range(n4):
        o = o4 + 240 * k
        h = struct.unpack_from("<I", b, o + 0x48)[0]
        own.claim(o, o + 240, ("tpl", o))
        tpl[o] = (h, named.get(h, "?"))
    pt = set(int(x, 16) for x in re.findall(r"fl_%s_pt_([0-9a-f]{8})" % LEVEL, " ".join(PAK.namelist())))
    # [flanvil 2026-12-02] O: the native effects flnativefx writes (models/fx/fl_<level>_*.tik, discfx) carry the disc
    # templates they are made of in their header note ("native blast 0x96fe0: GrenadeShrap + ..."); count those too
    _nat = set()
    for _n in PAK.namelist():
        if _n.lower().startswith("models/fx/fl_%s_" % LEVEL) and _n.lower().endswith(".tik"):
            _m = re.search(r"native [^:)]*: *(?:material template )?([A-Za-z0-9_ +]+)", PAK.read(_n).decode("latin-1"))
            if _m:
                _nat |= {x.strip() for x in _m.group(1).split("+") if x.strip()}
    NATFX[:] = sorted(_nat)
    starts = sorted(o for o, c in sec if c and o)
    names = {0: "paths", 1: "navpoints", 2: "sprite table", 3: "entity records", 4: "particle / effect templates",
             5: "light templates", 6: "lighting volumes", 7: "particle name table", 8: "template name table"}
    for i, (o, c) in enumerate(sec):
        if not c or not o:
            continue
        nxt = min([s for s in starts if s > o] + [len(b)])
        own.claim(o, nxt, ("sec", i))
    parts, rest = own.parts()
    # records: by class with field coverage
    by = collections.defaultdict(list)
    for e in ents:
        by[rec_class(e, L)].append(e)
    widx = {int(k): set(v) for k, v in TR.get("wordidx", {}).items()}
    nh = sum(len(v) for k, v in by.items() if k.startswith("Health"))
    na = sum(len(v) for k, v in by.items() if k.endswith("Ammo"))
    for cls_, es in sorted(by.items()):
        nw = max(len(e["raw"]) // 4 for e in es)
        informative = set()
        for e in es:
            w = struct.unpack_from("<%dI" % (len(e["raw"]) // 4), e["raw"])
            informative |= {k for k, x in enumerate(w) if x}
        read = set(HDR_WORDS)
        for e in es:
            read |= widx.get(e["i"], set()) | strings_words(e["raw"])
        fr = len(informative & read) / max(1, len(informative))
        emitted = [e for e in es if e["i"] in REC_EMIT]
        traced = [e for e in es if TR["recwords"].get(str(e["i"]))]
        kind = struct.unpack_from("<I", es[0]["raw"], 12)[0]
        vis = 0 if kind == 0 else 1
        for e in es:
            nb = parts.get(("rec", e["i"]), 0)
            em = e["i"] in REC_EMIT
            tr = bool(TR["recwords"].get(str(e["i"])))
            if kind == 0:
                c, imp, ev, note = "NA", "", "K CODE_FINDINGS audit: kind-0 = zone/streaming selectors", \
                    "kind-0 zone selector: decides which art zones stay loaded; a full-map conversion needs none"
            elif em:
                c = "C" if fr >= 0.95 else "P"
                imp = "" if c == "C" else ("M" if kind == 3 else "L")     # kind 3 = actors (AI attributes)
                ev = "O data " + ",".join(sorted(REC_EMIT[e["i"]]))
                note = "emitted; %d/%d informative words read by the converter" % (len(informative & read),
                                                                                    len(informative))
            elif tr and class_ev(cls_, nh, na):
                c, imp, ev = "P", ("M" if kind == 3 else "L"), "T words read; " + class_ev(cls_, nh, na)
                note = "reaches the game through a class-level list / rule (no per-record rec array); %d/%d " \
                       "informative words read" % (len(informative & read), len(informative))
            elif tr:
                c, imp, ev = "D", "M", "T words read (flscene.words); no output evidence"
                note = "read by the converter, but nothing of it is found in the output (used to compute or skip)"
            elif class_ev(cls_, nh, na):
                c, imp, ev = "D", "M", class_ev(cls_, nh, na)
                note = "class known to the converter / map script, but this record is never read"
            else:
                c, imp, ev, note = "U", "M", "", "never read by the converter; no output evidence"
            add(f, member, "record", "bpd." + cls_, e["i"], nb, c, vis, imp, ev, note,
                frac=(round(fr, 3) if c == "P" else ""))
    # effect templates
    # [flgaps 2026-12-01] static proof (flgaps/tpl_refs.py -> flgaps/tpl_unref.json): a template whose CRC32 is in no
    # file of the level (scripts, collision db, records - its own .bpd entry excepted) and neither its hash nor its
    # name is in DEFAULT.XBE is never created on this level (another mission's set shipped in the shared table) -> NA
    _unref = json.load(open(os.path.join(HERE, "flgaps", "tpl_unref.json"))).get(LEVEL, {})         if os.path.exists(os.path.join(HERE, "flgaps", "tpl_unref.json")) else {}
    for o, (h, nm) in sorted(tpl.items()):
        hit = h in pt or nm in NATFX
        if not hit and nm in ("GrenadeBlastALT", "GrenadeShrapALT", "GrenadeSmokeALT", "GrenadeExplosionALT", "Photon"):
            add(f, member, "record", "bpd.effect_template", "%08x %s" % (h, nm), parts.get(("tpl", o), 0), "NA", 1, "-",
                "K FIDELITY FX3 / flnativefx (DEFAULT.XBE 0x96fe0, 0x9603d, 0x7ba60)",
                "the bonus-menu cheat's look: alt byte 0x2fa363 is written only by the cheat switch 0x7ba60, never in normal play")
            continue
        if not hit and ("%08x" % h) in _unref:
            add(f, member, "record", "bpd.effect_template", "%08x %s" % (h, nm), parts.get(("tpl", o), 0), "NA", 1,
                "-", "K flgaps/tpl_refs.py (hash / name in no level file and not in DEFAULT.XBE)",
                "effect template never created on this level: no script, collision material, record or native "
                "code names it")
            continue
        add(f, member, "record", "bpd.effect_template", "%08x %s" % (h, nm), parts.get(("tpl", o), 0),
            "C" if hit else "D", 1, "" if hit else "M", (("O models/emitters/fl_%s_pt_%08x*.tik" % (LEVEL, h)) if h in pt else "O models/fx/fl_%s_*.tik (flnativefx note)" % LEVEL) if hit
            else "K codedecode part 2 (rates, sprite, life decoded); no emitter tik built for it",
            "effect template (particle system by type: weapon / impact / explosion / ambient)")
    # sprites
    for s in spr:
        if ("spr", s) in parts:
            hit = s in tex_hits
            add(f, member, "texture", "bpd.particle_sprite", "%x" % s, parts[("spr", s)], "C" if hit else "D", 1,
                "" if hit else "L", "O emitter tik uses fl%s_pfx%d" % (LV, s) if hit else "decoded and written to the pak "
                "(flpfx.write_sprites), but no converted emitter uses it", "particle sprite (smoke / spark / fire image)")
    for (lab, n) in parts.items():
        if lab[0] != "sec":
            continue
        i = lab[1]
        nm = names.get(i, "section %d" % i)
        cls_, vis, imp, ev, note = {
            0: ("C", 1, "", "A " + anchor(r"bpd_sections\(\)\[0\]", T_), "named paths (tank / patrol routes)"),
            1: ("C", 1, "", "A " + anchor(r"bpd_sections\(\)\[1\]", T_) + "; O info_pathnode",
                "navpoint graph -> pathnodes + cover"),
            2: ("C", 0, "", "A " + spr_dec, "offset table of the embedded sprites"),
            3: ("C", 0, "", "A " + anchor(r"bpd_sections\(\)\[3\]", T_), "record table bytes not inside a record"),
            4: ("C", 0, "", "A " + anchor(r"def templates", T_), "section-4 bytes outside the 240-byte templates "
                "(alignment); the templates are their own rows (bpd.effect_template)"),
            5: ("C", 1, "", "A " + anchor(r"bpd_sections\(\)\[5\]", T_), "light templates (flashes) -> byofx"),
            6: (("C", 1, "", "A " + anchor(r"def light_volumes", T_) + "; fl_levels model_light",
                 "lighting volumes -> BSP light grid for characters / props (flglass.light_volumes)")
                if (SPEC.get("model_light") or {}).get("enabled") and anchor(r"def light_volumes", T_) else
                ("D", 1, "L", "K CODE_FINDINGS audit section 6", "lighting volumes; not converted")),
            7: ("NA", 0, "", "K CODE_FINDINGS audit section 7", "name table of named particle records (lookup only)"),
            8: ("C", 0, "", "A " + anchor(r"section 8|sec\[8\]|bpd_sections\(\)\[8\]", T_) or "flpfx.templates",
                "template name table (names the section-4 templates)"),
        }.get(i, ("U", 1, "L", "", "section %d: not decoded" % i))
        add(f, member, "section", "bpd.sec%d" % i, nm, n, cls_, vis, imp, ev, note,
            frac=(0.5 if cls_ == "P" else ""))
    add(f, member, "rest", "bpd.header", "", parts.get("header", 0) + rest, "C", 0, ev="flcore.bpd_sections",
        note="section table + alignment")


def shpx_size(b, o):
    return struct.unpack_from("<I", b, o + 4)[0] if b[o:o + 4] == b"SHPX" else 0


def cpt(f, member, b, cell):
    """an art chunk: SHPX textures (record word 28) + drawn geometry + the rest"""
    own = Owner(len(b))
    h = struct.unpack_from("<14I", b, 0)
    tex_hits = set(int(k.rsplit("@", 1)[1], 16) for k in TR["tex"] if k.startswith(LEVEL + "/" + member + "@"))
    texs = []
    for so, sn in ((h[3], h[4]), (h[5], h[6])):
        for i in range(sn if so else 0):
            rec = struct.unpack_from("<32I", b, so + 128 * i)
            if rec[28] and b[rec[28]:rec[28] + 4] == b"SHPX":
                own.claim(rec[28], rec[28] + shpx_size(b, rec[28]), ("tex", rec[28]))
                texs.append(rec[28])
    ndraw = 0
    npane = 0
    if not cell.endswith("_ART.cpt") and h[12] and h[11]:
        o, n = h[11], h[12]
        own_tab = []
        for i in range(n):
            pp = struct.unpack_from("<I", b, o + 4 * i)[0]
            w = struct.unpack_from("<12I", b, pp)
            vb, ib, nv, ni = struct.unpack_from("<IIHH", b, w[3] + 12)
            own.claim(vb, vb + 28 * nv, "pane")
            own.claim(ib, ib + 2 * ni, "pane")
            own.claim(w[3], w[3] + 24, "pane")
            own.claim(pp, pp + 48, "pane")
            npane += 1
        own.claim(o, o + 4 * n, "pane")
    if not cell.endswith("_ART.cpt"):
        DR, nd = h[7], h[8]
        for i in range(nd):
            node, _z, tptr, gptr, _n = struct.unpack_from("<5I", b, DR + 20 * i)
            vb, ib, nv, ni = struct.unpack_from("<IIHH", b, gptr + 12)
            own.claim(vb, vb + nv * 28, "geom")
            own.claim(ib, ib + 2 * ni, "geom")
            own.claim(gptr, gptr + 24, "geom")
            ndraw += 1
        own.claim(DR, DR + 20 * nd, "drawrec")
    parts, rest = own.parts()
    for t in sorted(set(texs)):
        hit = t in tex_hits
        add(f, member, "texture", "cpt.texture", "%s@%x" % (member, t), parts[("tex", t)], "C" if hit else "D", 1,
            "" if hit else "L", "T Level._tex_from" if hit else "decodes (shpx) but no draw / mesh resolves to it",
            "world texture")
    if ndraw:
        add(f, member, "mesh", "cpt.geometry", member, parts["geom"], "C", 1, ev="A " + anchor(r"def meshes", T_) +
            "; O maps bsp", note="%d drawn surfaces (vertices, colours, uvs, strips)" % ndraw, inst=ndraw)
        add(f, member, "section", "cpt.drawrec", member, parts["drawrec"], "C", 0, ev="flcore.meshes",
            note="draw records (node / texture / geometry pointers)")
    if npane:
        g = SPEC.get("glass", {})
        ok = g.get("source") == "art" and g.get("enabled", True) and anchor(r"def art_panes", T_)
        add(f, member, "mesh", "cpt.pane_objects", member, parts["pane"], "C" if ok else "D", 1, "" if ok else "M",
            ("A " + anchor(r"def art_panes", T_) + "; O script_object fl_pane_f*") if ok else "",
            "animated window-pane objects (intact / cracked / broken frames; = cdb surface ids)", inst=npane)
    add(f, member, "rest", "cpt.rest", member, rest, "P", 0, "L", "flcore header words 3-8 / record words 25-31",
        "texture-record words other than 25/26/28/31, per-vertex packed normals, node ids, alignment", frac=0.5)


def cdb(f, member, b):
    h = struct.unpack_from("<13I", b, 0)
    if h[0] != 7:
        add(f, member, "member", "cdb.material_table", member, len(b), "C", 1, ev="A " + anchor(
            r"cdb_step_surfaces\(|_decal_table\(|clip_noshot", T_), note="per-level material table (footstep "
            "surface, decal id, clip classes)")
        return
    own = Owner(len(b))
    own.claim(h[3], h[3] + 12 * h[2], "verts")
    own.claim(h[9], h[9] + 16 * h[4], "tris")
    parts, rest = own.parts()
    add(f, member, "mesh", "cdb.collision", member, parts["verts"] + parts["tris"], "C", 1, "",
        "A " + anchor(r"def collision", T_), "collision triangles + material word (bits 0-10 material, 22/23 volume / "
        "special); bits 11-21 (breakable surface id) are not read, the same panes come from the cell art objects "
        "(cpt.pane_objects)", inst=h[4])
    add(f, member, "rest", "cdb.rest", member, rest, "U", 0, "L", "", "collision spatial index / cell tree "
        "(not decoded; the engine builds its own BSP)")


def emt(f, member, b):
    """clips (header + SKEL + event stream, up to the next clip) and the shared pose pool: a pose counts as converted
    when a converted clip plays it (its events reference it), decoded-only when only unconverted clips do"""
    e = flanim.Emt(b)
    used = set()
    for k in TR["clips"]:
        fn, ci = k.split(":")
        used.add(int(ci))
    own = Owner(len(b))
    pose_by = collections.defaultdict(set)
    bad = 0
    lipc = set()
    for ci in range(len(e.clips)):
        try:
            for kk, v, _t in e.events(ci):
                if kk == "pose":
                    pose_by[v].add(ci)
        except Exception:
            # [lipsync] class-1010 lip stream: no SKEL, pose indices up to 0xc000 (fllip.lip_frames)
            co = e.clips[ci]
            if struct.unpack_from("<I", b, co + 4)[0] == 0:
                lipc.add(ci)
                o = co + 8
                for _w in range(4096):
                    w = struct.unpack_from("<H", b, o)[0]
                    o += 2
                    if w in (0xc000, 0xc001):
                        break
                    if (w & 0xc000) != 0xc000:
                        pose_by[w].add(ci)
            else:
                bad += 1
    lip_named = set()      # lip clips some voiced sample of this level names (LSYN)
    try:
        import fllip
        idx = {}
        for aid, a_ in e.anims.items():
            if a_["cls"] == 1010 and a_["variants"]:
                idx[aid] = a_["variants"][0][0]
        lv = LEVEL.replace("_", "")
        for nm in ["%sScrBnk.abk" % lv] + ["%sLoad%d.abk" % (lv, k_) for k_ in range(1, 13)]:
            try:
                bb = disc.read("DATA/%s/%s/%s" % (LEVEL.split("_")[0], LEVEL, nm))
            except KeyError:
                continue
            for lid in fllip.bank_lsyn(bb).values():
                if lid in idx:
                    lip_named.add(idx[lid])
    except Exception as e_:
        print("lip LSYN scan failed", e_)
    pofs = sorted(set(e.poses))
    for pi, o in enumerate(e.poses):
        nxt = pofs[pofs.index(o) + 1] if pofs.index(o) + 1 < len(pofs) else None
        if nxt is None:
            nxt = min([x for x in e.clips if x > o] + [len(b)])
        lab = ("pc" if pose_by[pi] & used else "pn" if pose_by[pi] and pose_by[pi] <= (lipc - lip_named) else
               "pd" if pose_by[pi] else "pn")
        own.claim(o, nxt, lab)
    offs = sorted(set(e.clips) | set(e.poses))
    for ci, o in enumerate(e.clips):
        nxt = min([x for x in offs if x > o] + [len(b)])
        own.claim(o, nxt, ("clip", ci))
    parts, rest = own.parts()
    for ci in range(len(e.clips)):
        hit = ci in used
        if ci in lipc:      # [lipsync]
            if hit:
                add(f, member, "clip", "emt.lipclip", ci, parts.get(("clip", ci), 0), "C", 1, "",
                    "T fllip.lip_frames (LSYN of a voiced sample)", "lip-sync stream (head mouth morphs, class 1010)")
            elif ci in lip_named:
                add(f, member, "clip", "emt.lipclip", ci, parts.get(("clip", ci), 0), "D", 1, "M",
                    "named by a sample's LSYN, not converted", "lip-sync stream (head mouth morphs, class 1010)")
            else:
                add(f, member, "clip", "emt.lipclip", ci, parts.get(("clip", ci), 0), "NA", 0, "",
                    "no voiced sample of this level names it (LSYN): never played", "lip-sync stream, unused here")
            continue
        add(f, member, "clip", "emt.clip", ci, parts.get(("clip", ci), 0), "C" if hit else "D", 1,
            "" if hit else "M", "T flanim.Emt sampled" if hit else "decodes (flanim) but never sampled: a stock MOHAA "
            "clip plays", "character animation clip (header, SKEL, event stream)")
    n_c = sum(1 for pi in range(len(e.poses)) if pose_by[pi] & used)
    n_d = sum(1 for pi in range(len(e.poses)) if pose_by[pi] and not pose_by[pi] & used)
    n_n = len(e.poses) - n_c - n_d
    add(f, member, "clip", "emt.pose", "poses of converted clips", parts.get("pc", 0), "C", 1, ev="T flanim.pose via "
        "converted clips", note="keyframe poses", inst=n_c)
    add(f, member, "clip", "emt.pose", "poses of unconverted clips", parts.get("pd", 0), "D", 1, "M",
        "decodes (flanim.pose)", "keyframe poses only unconverted clips play", inst=n_d)
    if parts.get("pn"):
        add(f, member, "clip", "emt.pose.unref", "poses no clip plays", parts["pn"], "NA", 0, ev="flanim events",
            note="poses referenced by no clip event stream (%d clips failed to walk)" % bad, inst=n_n)
    add(f, member, "rest", "emt.tables", member, rest, "P", 0, "L", "flanim.Emt anim / variant / pose tables",
        "anim-id -> clip variant tables (weights / params partly decoded) + pose offset table", frac=0.7)


def tpk(f, member, b):
    n, no, to = struct.unpack_from("<3I", b, 4)
    own = Owner(len(b))
    ent = []
    for i in range(n):
        nm = b[no + 16 * i:no + 16 * i + 16].split(b"\0")[0].decode("latin-1")
        e = struct.unpack_from("<I", b, to + 4 * i)[0]
        pix, pal, _c, _a, _b, fmt = struct.unpack_from("<6I", b, e)
        w, h = 1 << ((fmt >> 20) & 15), 1 << ((fmt >> 24) & 15)
        own.claim(pix, pix + w * h, nm)
        own.claim(pal, pal + 1024, nm)
        own.claim(e, e + 24, nm)
        ent.append(nm)
    parts, rest = own.parts()
    chr_tex = set(os.path.splitext(os.path.basename(x))[0].lower() for x in PAKN if "_chr/" in x or "fl_%s_props" %
                  LEVEL in x)
    gun_tex = set(os.path.splitext(os.path.basename(x))[0].lower() for x in GUNS.get("names", []) if x.endswith(".tga"))
    for nm in ent:
        base = os.path.splitext(nm)[0].lower()
        hit = any(base in x for x in chr_tex)
        gun = base in gun_tex
        add(f, member, "texture", "tpk.texture", nm, parts.get(nm, 0), "C" if hit or gun else "D", 1,
            "" if hit or gun else "L", ("O textures/fl_%s_chr|props/%s" % (LEVEL, base)) if hit else
            ("O guns pak textures/byo_guns/*/%s.tga (7_1 copy)" % base) if gun else
            "palettised texture; no converted model uses it", "character / prop / weapon texture")
    add(f, member, "rest", "tpk.rest", member, rest, "C", 0, ev="flchar.read_tpk", note="name + offset tables")


def mpk(f, member, b):
    n = struct.unpack_from("<I", b, 12)[0]
    offs = list(struct.unpack_from("<%dI" % n, b, 0x20)) if n else []
    own = Owner(len(b))
    so = sorted(offs)
    for k, o in enumerate(offs):
        own.claim(o, min([x for x in so if x > o] + [len(b)]), k)
    parts, rest = own.parts()
    for k in range(n):
        key = "%s/%s#%d" % (LEVEL, member, k)
        hit = TR["meshes"].get(key, 0) > 0
        add(f, member, "mesh", "mpk.mesh", "%s#%d" % (member, k), parts.get(k, 0), "C" if hit else "D", 1,
            "" if hit else "L", "T Level.mesh draws=%d" % TR["meshes"].get(key, 0) if hit else
            "pack mesh never built", "swap object part (0 intact, 1+ destroyed)")
    add(f, member, "rest", "mpk.header", member, rest, "C", 0, ev="flcore.mesh pack header")


# ------------------------------------------------------------------ member rules (by name / extension)
GUNS = TR.get("guns") or json.load(open(os.path.join(HERE, "trace_fl_1_1.json"))).get("guns", {})   # level-independent
import flguns  # noqa: E402
GUN_DMF = set(v.lower() for v in flguns.DMF.values())
GUN_SHA = {}
if os.path.exists(GUNPAK):
    pass


def gun_identical(member, b):
    """the guns pak reads level 7_1's copies; the mission's own copy counts as converted when byte-identical"""
    try:
        o = disc.viv_members("DATA/7/7_1/level.viv").get(member)
    except KeyError:
        o = None
    return o is not None and hashlib.sha1(o).digest() == hashlib.sha1(b).digest()


SKY = SPEC.get("sky_xsh")


def _head_targets_out():
    """the head morph targets the converted heads carry (models/human/fl_<level>/*_head.skd morph names flmNN)"""
    out = set()
    for n in PAK.namelist():
        if n.lower().startswith("models/human/fl_%s/" % LEVEL) and n.lower().endswith("_head.skd"):
            hb = PAK.read(n)
            nm, om = struct.unpack_from("<2i", hb, 4 + 4 + 64 + 20 + 40 + 8)
            for t in hb[om:om + 16 * nm].split(b"\0")[:nm]:
                if t.startswith(b"flm"):
                    out.add(int(t[3:]))
            break
    return out


def uhm_split(f, m, b, L, T):
    """[lipsync] the head: base shape, 37 morph targets (1-10 mouth = lip-sync, 11 empty, 12-27 eyes / brows /
    expressions, 28-37 head shapes); each target's position / uv / palette blocks are its own unit"""
    W = lambda o: struct.unpack_from("<I", b, o)[0]
    own = Owner(len(b))
    for i in range(W(0x28)):
        ws = struct.unpack_from("<15I", b, W(0x2c) + 0x3c * i)
        for j in range(ws[13]):
            npal, pp, nv, vp, up = struct.unpack_from("<5I", b, W(ws[14] + 4 * j))
            own.claim(vp, vp + 12 + 24 * nv, i)
            own.claim(up, up + 12 + 12 * nv, i)
            own.claim(pp, pp + npal, i)
    parts, rest = own.parts()
    lip = _head_targets_out()
    shapes = set()
    try:
        import flchar
        defs = flchar.chardefs(L.files["levelfile.lfc"])
        for h in flchar.actor_chars(L):
            d_ = defs.get(h)
            if d_ and d_.get("ints") and d_.get("head", "").lower() == m.lower():
                shapes.add(28 + d_["ints"][0])
    except Exception as e_:
        print("uhm shapes", e_)
    d = flchar.read_dmf(b)
    for i in range(len(d["meshes"])):
        nb_ = parts.get(i, 0)
        if i == 0:
            add(f, m, "mesh", "dmf.head", "%s base" % m, nb_, "C", 1, "", T, "head base shape")
            continue
        P = [p for _pal, P_, _U in d["meshes"][i]["batches"] for p in P_]
        empty = not any(max(abs(c) for c in p[:6]) > 1e-6 for p in P)
        if empty:
            add(f, m, "mesh", "dmf.morph", "%s t%d" % (m, i), nb_, "NA", 0, "", "all-zero deltas", "empty morph target")
        elif 1 <= i <= 10:
            hit = i in lip
            add(f, m, "mesh", "dmf.morph.mouth", "%s t%d" % (m, i), nb_, "C" if hit else "D", 1, "" if hit else "M",
                "O head .skd morph flm%02d" % i if hit else "", "mouth shape (lip-sync); positions only - the disc also "
                "morphs the normals")
        elif 28 <= i <= 37:
            hit = i in shapes
            add(f, m, "mesh", "dmf.morph.shape", "%s t%d" % (m, i), nb_, "C" if hit else "NA", 1 if hit else 0, "",
                "flchar HEAD_SHAPES (a placed definition's int0)" if hit else "no placed character uses this shape",
                "head shape")
        else:
            # [flface] the character code writes w[11 + e] (expressions), w[13] (blink): flface.targets() is the set
            # every writer (XBE 0x58a70 / 0x66a15 + builtins 0xe0 / 0xe1) can reach; the rest are never shown
            try:
                import flface
                used = set(flface.targets())
            except Exception:
                used = None
            face_clips = any(n.lower().startswith("models/human/fl_%s/face/flf" % LEVEL) for n in PAK.namelist())
            tiny = max(max(abs(c) for c in p[:3]) for p in P) < 1e-5
            if tiny:
                add(f, m, "mesh", "dmf.morph.face", "%s t%d" % (m, i), nb_, "NA", 0, "", "position deltas under 1e-5 m "
                    "(numerical noise): expression 0 = SetExpression(0) shows nothing (flface.py)", "empty expression target")
            elif used is not None and i not in used:
                add(f, m, "mesh", "dmf.morph.face", "%s t%d" % (m, i), nb_, "NA", 0, "", "flface.targets(): no writer "
                    "of the morph array (XBE 0x37a90 callers 0x58b1a..0x58d3b / 0x66a15..0x66c3b, builtins 0xe0 / 0xe1 "
                    "/ 0xe2) reaches this target", "expression target the game never shows")
            elif i in lip and face_clips:
                add(f, m, "mesh", "dmf.morph.face", "%s t%d" % (m, i), nb_, "C", 1, "", "O head .skd morph flm%02d + "
                    "face clips flf* (flface.py; maps/coop_fl_face.scr)" % i, "eyes / brows / expression target")
            else:
                add(f, m, "mesh", "dmf.morph.face", "%s t%d" % (m, i), nb_, "D", 1, "M", "decoded (XBE 0x58b1f: expression "
                    "w[11 + e] cross-faded by the character code), not converted", "eyes / brows / expression target")
    add(f, m, "rest", "dmf.head.rest", m, rest, "C", 1, "", T, "head header, weights, bones, texture names")
    return None


def member_rule(f, m, b, L):
    ext = m.rsplit(".", 1)[-1].lower()
    acc = MEMB.get(m, 0)
    T = "T member read x%d" % acc if acc else ""
    if ext == "bpd":
        return bpd(f, m, b, L)
    if ext == "cpt":
        return cpt(f, m, b, m)
    if ext == "cdb":
        return cdb(f, m, b)
    if ext == "emt":
        return emt(f, m, b)
    if ext == "tpk":
        return tpk(f, m, b)
    if ext == "mpk":
        return mpk(f, m, b)
    if ext == "msh":
        key = "%s/%s" % (LEVEL, m)
        hit = TR["meshes"].get(key, 0) > 0
        return add(f, m, "mesh", "msh", m, len(b), "C" if hit else ("D" if key in TR["meshes"] else "D"), 1,
                   "" if hit else "L", ("T Level.mesh draws=%d" % TR["meshes"][key]) if hit else
                   ("T built, 0 draws" if key in TR["meshes"] else "object mesh never built (MOHAA stock model or not "
                                                                    "placed)"), "object mesh")
    if ext == "dmf":
        if "_weapon" in m.lower():
            same = gun_identical(m, b)
            hit = same and m.lower() in GUN_DMF and not GUNS.get("error") and len(GUNS.get("names", [])) > 0
            return add(f, m, "mesh", "dmf.weapon", m, len(b), "C" if hit else "D", 1, "" if hit else "L",
                       "T flguns built from 7_1's byte-identical copy" if hit else "weapon model not taken by the guns "
                       "pak", "first-person weapon model")
        if m.upper().startswith("UHM") and acc:
            return uhm_split(f, m, b, L, T)
        if not acc:
            # [flface] a body / head only an UNPLACED character definition names (1_1 / 1_3: adba9dd8 BM37_20L + UHM02,
            # the low-detail set): no actor record (word 18), no behaviour script and no XBE constant names that
            # definition, so the original never draws it
            try:
                import flchar
                defs = flchar.chardefs(L.files["levelfile.lfc"])
                placed = set(flchar.actor_chars(L))
                named = [h for h, d_ in defs.items() if m.lower() in (d_.get("body", "").lower(), d_.get("head", "").lower())]
                if named and not any(h in placed for h in named):
                    return add(f, m, "mesh", "dmf.character", m, len(b), "NA", 0, "", "flchar.chardefs: named only by "
                               "definition(s) %s, which no placed actor record, behaviour script or XBE constant names "
                               "(flface scan)" % ",".join(named), "character model of an unplaced definition: never drawn")
            except Exception as e_:
                print("unplaced def check", e_)
        return add(f, m, "mesh", "dmf.character", m, len(b), "C" if acc else "D", 1, "" if acc else "M",
                   T + "; O models/human" if acc else "", "character body / head model (37 morph targets of the "
                   "head = facial shapes: base shape only)" if m.upper().startswith("UHM") else "character body model")
    if ext == "skl":
        if "_weapon" in m.lower():
            same = gun_identical(m, b) and (m.lower().replace(".skl", ".dmf") in GUN_DMF)
            return add(f, m, "member", "skl.weapon", m, len(b), "C" if same else "D", 1, "" if same else "L",
                       "T flguns (7_1 identical copy)" if same else "", "weapon skeleton")
        return add(f, m, "member", "skl", m, len(b), "C" if acc else "D", 1, "" if acc else "L", T, "skeleton")
    if ext == "cls":
        return add(f, m, "member", "cls.hitshapes", m, len(b), "D", 1, "M", "K CODE_FINDINGS audit 1b; A " + (
            anchor(r"\.cls", T_) or "none"), "24 hit boxes per bone (easier on easy/medium); decoded, not converted: "
            "MOHAA's own hit locations; difficulty mapping unproven")
    if ext == "som":
        return add(f, m, "member", "som", m, len(b), "C" if acc else "D", 1, "" if acc else "L", T,
                   "sound map (prop sounds SOMI / anim sounds SOMA)")
    if ext == "mpf":
        return add(f, m, "member", "mpf.musicmap", m, len(b), "C" if acc else "D", 1, "" if acc else "M", T,
                   "music path map (PathFinder xDFP)")
    if ext == "mvd":
        return add(f, m, "member", "mvd.motion", m, len(b), "C" if acc else "D", 1, "" if acc else "M",
                   T + "; O fl_mot / fl_path_*" if acc else "recorded motion never read (set piece not played)",
                   "set-piece motion")
    if ext == "lfc":
        return add(f, m, "member", "lfc.levelfile", m, len(b), "P", 1, "L", T + "; A " + anchor(r"def chardefs", T_),
                   "character definitions + impact-decal table read; the other typed pairs (~half) not identified",
                   frac=0.5)
    if ext == "dat":
        if "weapbul_medium" in m.lower():
            return add(f, m, "member", "dat.weapbul", m, len(b), "P", 1, "M", T + "; A " + anchor(r"weapbul_medium", T_),
                       "weapon / bullet sheet: entry names -> AI guns; damage / spread / rate per entry not applied",
                       frac=0.4)
        if "weapbul_mp" in m.lower():
            return add(f, m, "member", "dat.weapbul", m, len(b), "NA", 0, note="multiplayer weapon sheet (unused in "
                       "the campaign)")
        if "weapbul" in m.lower():
            return add(f, m, "member", "dat.weapbul", m, len(b), "D", 1, "L", "K fl_weapbul_1_1.txt",
                       "easy / hard weapon sheets: same layout as medium; the mod uses its own skill scaling")
        return add(f, m, "member", "dat.other", m, len(b), "U", 0, "L", "", "%s: not decoded (behaviour-script "
                   "builtin function table?)" % m)
    if ext in ("cbs", "sin"):
        cls_ = m.rsplit(".", 1)[0]
        n_inst = sum(1 for e in L.entities() if rec_class(e, L) == cls_)
        emitted = sum(1 for e in L.entities() if rec_class(e, L) == cls_ and e["i"] in REC_EMIT)
        if not emitted and class_ev(cls_, N_HEALTH, N_AMMO):     # class-level output (lists, pickups, role keys)
            emitted = n_inst
        what = "behaviour script bytecode" if ext == "cbs" else "behaviour script instance / symbol data"
        if n_inst == 0:
            return add(f, m, "member", ext + ".behaviour", cls_, len(b), "NA", 0,
                       note=what + "; no placed record of this class on the level (never runs)")
        if emitted:
            return add(f, m, "member", ext + ".behaviour", cls_, len(b), "P", 1, "M",
                       "K flpolish/cbs_decode listings; O %d/%d records emitted" % (emitted, n_inst),
                       what + " decoded (disassembled); its logic is re-implemented by hand in the map script / "
                       "data, not translated - fidelity of the port per class is partial", frac=0.6)
        return add(f, m, "member", ext + ".behaviour", cls_, len(b), "D", 1, "M",
                   "K cbs listings; 0/%d records emitted" % n_inst, what + " decoded; the class is not ported")
    if ext == "xsh":
        n = m.lower()
        if (SKY and n.startswith(SKY.lower())) or (re.fullmatch(r"\w+_(rt|lf|up|dn|bk|fr)\.xsh", n) and
                                                    not n.startswith("dpad")):
            return add(f, m, "texture", "xsh.sky", m, len(b), "C" if acc else "D", 1, "" if acc else "M", T,
                       "sky face")
        if any(k in n for k in ("hole", "divot", "puncture", "dent", "spiderweb", "splinter")):
            hit = any(os.path.splitext(n)[0] in x for x in PAKN)
            return add(f, m, "texture", "xsh.decal", m, len(b), "C" if hit else "D", 1, "" if hit else "L",
                       "O textures/fl_%s_decals" % LEVEL if hit else "impact decal (MOHAA marks used)", "impact decal")
        if any(k in n for k in ("shell", "grenade.xsh", "stickgrenade")):
            return add(f, m, "texture", "xsh.hud_ammo", m, len(b), "D", 1, "L", "", "HUD ammo icon: MOHAA HUD")
        if any(k in n for k in ("button", "dpad", "pause", "checkbox", "popup", "blkbkgrnd", "compass", "meter",
                                "crosshair", "fakeid", "hitmeter")):
            return add(f, m, "texture", "xsh.hud", m, len(b), "D", 1, "L", "", "HUD / pause / controller image: "
                       "MOHAA's own HUD and menus (pad prompts are console-only)")
        hit = acc > 0
        return add(f, m, "texture", "xsh.fx", m, len(b), "C" if hit else "D", 1, "" if hit else "L", T,
                   "effect sprite (muzzle flash / tracer / shadow / star ...)")
    if ext == "xfn":
        if any(k in m.lower() for k in ("debug", "smallmp")):
            return add(f, m, "member", "xfn.font", m, len(b), "NA", 0, note="debug / multiplayer font")
        return add(f, m, "member", "xfn.font", m, len(b), "D", 1, "L", "", "bitmap font (subtitles / objectives / "
                   "pause): MOHAA's fonts draw the converted text")
    if ext == "psp":
        return add(f, m, "member", "psp.pvs", m, len(b), "NA", 0, ev="K CODE_FINDINGS audit (PBSP_HEADER)",
                   note="2D BSP / visibility + streaming zones: culling only, safe to ignore in a full-map conversion")
    if ext == "scr":
        return add(f, m, "member", "scr.pause", m, len(b), "NA", 0, note="pause-screen UI script (MOHAA menus)")
    if ext == "aem":
        return add(f, m, "member", "aem.eventsystem", m, len(b), "D", 0, "L",
                   "K CODE_FINDINGS part 4 (module table); A " + (anchor(r"EventSystem\.aem", T_) or "not read"),
                   "AEMS module / parameter table: decoded, the converter hard-codes the module numbers it needs")
    return add(f, m, "member", ext, m, len(b), "U", 1, "L", T, "not classified")


def level_viv(f, b, L, which):
    toc = viv.parse_toc(b)
    own = Owner(len(b))
    for name, off, size in toc:
        own.claim(off, off + size, name)
    parts, rest = own.parts()
    add(f, "", "rest", "viv.toc", os.path.basename(f), rest, "C", 0, ev="viv.parse_toc", note="archive directory")
    mem = L.files if which == "level" else L.comp
    for name, off, size in toc:
        before = len(ROWS)
        member_rule(f, name, mem[name], L)
        got = sum(r["bytes"] for r in ROWS[before:])
        assert got == size, (name, got, size)


def main():
    L = flcore.Level(disc, LEVEL)
    files = sorted(p for p in disc.index if p.startswith(D.upper()))
    for f in files:
        b = disc.read(f)
        before = len(ROWS)
        n = os.path.basename(f).lower()
        if n == "level.viv":
            level_viv(f, b, L, "level")
        elif n == "comp.viv":
            level_viv(f, b, L, "comp")
        elif n.endswith(".abk"):
            bank(f, b)
        elif n.endswith(".ast"):
            schl_file(f, b, "ast.stream", "streamed ambience bed")
        elif n.endswith(".mus"):
            schl_file(f, b, "mus.segment", "music segment")
        else:
            add(f, "", "file", n.rsplit(".", 1)[-1], n, len(b), "U", 1, "L", "", "not classified")
        got = sum(r["bytes"] for r in ROWS[before:])
        assert got == len(b), (f, got, len(b))
    # shared files the mission uses
    jv = "DATA/SHELL/%s_BLOG.VIV" % LEVEL.upper()
    for k in disc.index:
        if k == jv:
            jn = SPEC.get("journal")
            hit = any("journal" in x or "fl_%s_j" % LEVEL in x for x in PAKN) or "fl_journal" in DATA
            add(k, "", "file", "blog.journal", k, disc.index[k][0], "C" if hit else "D", 1, "" if hit else "L",
                "O fl_journal" if hit else "", "mission journal pages shown before the level")
    ld = "DATA/LOADING/LOAD%s.XSH" % LEVEL.upper()
    if ld in disc.index:
        add(ld, "", "file", "xsh.loading", ld, disc.index[ld][0], "D", 1, "L", "A " + (anchor(r"LOADING/", T_) or
            "not read"), "loading-screen image: MOHAA's loading screen shows instead")
    if LEVEL == "1_1":
        bf = "DATA/MOVIES/BRIEF11.MPC"
        add(bf, "", "file", "mpc.film", bf, disc.index[bf][0], "C", 1, "", "A " + anchor(r"brief%d", T_) +
            "; O zzzz_coop_fl_m1_brief.pk3 (opt-in --films)", "mission-1 briefing film (shared with 1_3; counted here)")
    add("DEFAULT.XBE", "", "file", "XBE", "DEFAULT.XBE", disc.index["DEFAULT.XBE"][0], "NA", 0,
        note="engine code: behaviour is re-implemented, not converted (excluded from the percentages)")
    # [neverclean 2026-12-03, user-approved 2026-12-03] never-shown reclassification (common.reclass): rows an earlier
    # round already proved (cls NA with a static proof in evidence / note) but left counted as visible. Precedent:
    # UHM02 / BM37_20L (user 2026-12-02). NOT moved: the bonus-menu cheat's effect looks (a player can turn them on).
    _ev = lambda r, k: r["cls"] == "NA" and str(r["visible"]) == "1" and str(r["evidence"]).startswith(k)  # noqa: E731
    # [movproof 2026-12-03, Job 2 escalation] MovBnk action-set samples no sender reaches: the only module-4 senders are
    # the player code (actions 0 / 6 / 9 / 0x12) and the anim-op sender 0x80190 (action = op + arg - 0xca01, trace-
    # confirmed); every clip of the level's EMT scanned; slot counted reached under either set-index base
    sys.path.insert(0, os.path.join(HERE, "neverproof"))
    import movproof
    _mb = "DATA/1/%s/%sMovBnk.abk" % (LEVEL, LEVEL.replace("_", ""))
    _MOV = movproof.never_sent(disc.read(_mb), disc.viv_members("DATA/1/%s/level.viv" % LEVEL)["emt_%s.emt" % LEVEL])
    _movnum = lambda r: int(r["uid"].split("#")[1]) if "MOVBNK" in r["file"].upper() and r["type"] == "abk.sample"         and "#" in r["uid"] else None  # noqa: E731
    # [flsnd 2026-12-05] surface-keyed samples no material of the level reaches (neverproof/surfproof.py, computed from
    # the level's _C.cdb material table and the bank graphs): MovBnk step classes, ImpBnk bullet body-set indices
    import surfproof
    _cdb = flcore.Level(disc, LEVEL).files[LEVEL + "_C.cdb"]
    _pre = "DATA/1/%s/%s" % (LEVEL, LEVEL.replace("_", ""))
    _SURF = {}
    for _bk, _fn in (("MOVBNK", surfproof.mov_never), ("IMPBNK", surfproof.imp_never)):
        for _st, _why in _fn(disc.read(_pre + _bk.capitalize().replace("bnk", "Bnk") + ".abk"), _cdb).items():
            _SURF[(_bk, _st)] = _why
    _gb = disc.read(_pre + "GunBnk.abk")
    _L = flcore.Level(disc, LEVEL)
    for _st, _why in surfproof.weapon_never(_gb, _L.files, _L.comp, disc.read("DEFAULT.XBE")).items():
        _SURF[("GUNBNK", _st)] = _why
    _MOT = surfproof.motion_never(_L)
    _TRL = surfproof.trail_never(_L)
    _bank_of = lambda r: next((k for k in ("MOVBNK", "IMPBNK", "GUNBNK") if k in r["file"].upper()), None)         if r["type"] == "abk.sample" else None  # noqa: E731
    _snum = lambda r: int(str(r["uid"]).split("#")[1]) if "#" in str(r["uid"]) else None  # noqa: E731
    NC = common.reclass(ROWS, [
        ("duplicate_take", lambda r: r["note"] if _ev(r, "byte-identical to a converted stream") else None),
        ("never_played", lambda r: r["note"] if r["type"] == "abk.unloaded" and _ev(r, "K snd round 3") else None),
        ("never_played", lambda r: r["note"] if r["type"] == "abk.sample" and (
            _ev(r, "K snd/scr_class.json") or _ev(r, "K flgaps load_static") or _ev(r, "K fl_levels _vehicle_engines"))
         else None),
        ("never_played", lambda r: r["note"] if r["type"] == "bpd.effect_template" and _ev(r, "K flgaps/tpl_refs.py")
         else None),
        ("never_played", lambda r: _MOV.get(_movnum(r)) if r["cls"] == "D" and _movnum(r) in _MOV else None),
        ("never_played", lambda r: _SURF.get((_bank_of(r), _snum(r))) if r["cls"] == "D" else None),
        ("never_played", lambda r: _MOT.get(str(r["uid"])) if r["cls"] == "D" and r["type"] == "mvd.motion" else None),
        ("never_played", lambda r: _TRL.get(str(r["uid"])) if r["cls"] == "D" and r["type"] == "bpd.effect_template" else None),
        ("never_played", lambda r: r["note"] if r["type"] == "abk.sample" and _ev(r, "K flsnd decoded silence")
         else None),
    ])
    for r in ROWS:
        if r["cls"] == "NA" and str(r["visible"]) == "0" and not r.get("reason") and \
                str(r["evidence"]).startswith("flchar.chardefs: named only by"):
            r["reason"] = "unplaced_def: " + r["evidence"]
    print("neverclean", NC)
    common.write_tsv(os.path.join(HERE, "units_fl_%s.tsv" % LEVEL), ROWS)
    json.dump(CACHE, open(CACHE_P, "w"))
    tot = collections.Counter()
    for r in ROWS:
        if r["type"] != "XBE":
            tot[r["cls"]] += r["bytes"]
    s = sum(tot.values())
    print(LEVEL, len(ROWS), "rows", s, "bytes", {k: "%.2f%%" % (100.0 * v / s) for k, v in tot.items()})


if __name__ == "__main__":
    main()
