"""Exact decode-completeness audit, European Assault 1_11 "Their Dying Breath" (LOCAL analysis, read only).

  python -I -B ea_audit.py          -> units_ea_1_11.tsv (+ ea_cache.json: vgmstream metadata cache)

Every disc file the level loads is partitioned into unit rows (common.COLS). Evidence, strongest first:
  T  the instrumented conversion trace_ea_1_11.json (ea_trace.py: what the CURRENT converter actually read / decoded)
  O  output: the traced pak trace\\zzzz_coop_ea_1_11.pk3 (+ r103 guns / hd paks, the film pak)
  A  anchor(): converter code with comments / docstrings stripped
  K  prior decode knowledge (EA_PROGRESS / EA_NAV / FIDELITY C-rows), quoted in the note
Chunk TYPE rules are in RULES below; every rule names its anchor regex and the row is downgraded to U when the anchor
is missing from the code (so a hash in a comment never credits a type)."""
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
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("HZM_DEV_ROOT", r"C:\mohaa-coop-dev") + r"\docs\tools\ea")
sys.path.insert(1, HERE)
import common  # noqa: E402
from common import row  # noqa: E402


def anchor(rx, tools, **kw):
    """common.anchor with token spacing: common.code_lines joins a line's tokens with ' ' ("easob . placed ("), so a
    dotted name or a call in the pattern must allow the spaces, else a real call never matches (an UNDER-credit)"""
    rx = rx.replace(r"\.", r"\s*\.\s*").replace(r"\(", r"\s*\(")
    return common.anchor(rx, tools, **kw)
import rez  # noqa: E402
import viv  # noqa: E402
import eavoice  # noqa: E402
import eadb  # noqa: E402
import eafx  # noqa: E402
import shpx  # noqa: E402
import eadefs  # noqa: E402
import eastrings  # noqa: E402
from flcore import Disc  # noqa: E402

T = common.EA_TOOLS
G, LV = "ea", "1_11"
LD = "DATA/1/1_11/"
VGM = r"H:\hzm_work\frontline_tools\hzmconv_release\dist\hzmconv\tools\vgmstream\vgmstream-cli.exe"
PAKS = [os.path.join(HERE, "trace", "zzzz_coop_ea_1_11.pk3")] + [
    os.path.join(r"H:\hzm_work\decodeaudit\fl\r103\full\paks", n) for n in
    ("zzzz_ea_hdtex_1_11.pk3", "zzzz_ea_hdchr_1_11.pk3", "zzzz_ea_hdprops_1_11.pk3", "zzzzzzzzzzzzzzzzzzzz_byo_guns_ea.pk3")]
FILM_PAK = r"G:\mohaa-gl2\home\maintt\zzzz_coop_ea_1_11_film.pk3"
TR = json.load(open(os.path.join(HERE, "trace_ea_1_11.json")))
CRCN = None
try:
    import pickle
    CRCN = pickle.load(open(r"H:\hzm_work\decodeaudit\ea\nav\crc.pkl", "rb"))
except Exception:
    CRCN = {}
PROPN = json.load(open(r"H:\hzm_work\codedecode\propnames_1_11.json"))
sys.path.insert(0, r"H:\hzm_work\codedecode\tools")
import easchema  # noqa: E402
# [post95 2026-12-02, port of the ealeft fix] easchema's helpers can put another checkout's converter first on sys.path
# (codedecode): the converter under audit (common.EA_TOOLS) goes first again, every other docs/tools/ea copy out
sys.path = [x for x in sys.path if not x.replace(chr(92), '/').rstrip('/').lower().endswith('docs/tools/ea')]
sys.path.insert(0, common.EA_TOOLS)

rows = []


def add(file, member, kind, typ, uid, nbytes, cls, vis, imp="", ev="", note="", inst=1, frac=""):
    rows.append(row(game=G, level=LV, file=file, member=member, kind=kind, type=typ, uid=uid, bytes=int(nbytes),
                    instances=inst, cls=cls, frac=frac, visible=vis, impact=imp, evidence=ev, note=note))


# ------------------------------------------------------------------ code vocabulary (non-comment) for CRC anchors
def code_vocab():
    hexes, crcs = set(), set()
    for f, lines in common.code_lines(T).items():
        for _ln, txt in lines:
            for h in re.findall(r"0x([0-9a-fA-F]{8})\b", txt):
                hexes.add(int(h, 16))
            for h in re.findall(r"[\"']([0-9a-fA-F]{8})[\"']", txt):
                hexes.add(int(h, 16))
            for s in re.findall(r"\"([^\"\n]{1,80})\"|'([^'\n]{1,80})'", txt):
                s = s[0] or s[1]
                crcs.add(zlib.crc32(s.encode()) & 0xffffffff)
                crcs.add(zlib.crc32(s.lower().encode()) & 0xffffffff)
    return hexes | crcs


VOCAB = code_vocab()

# ------------------------------------------------------------------ output evidence
PAKN = []
for p in PAKS:
    if os.path.exists(p):
        PAKN += zipfile.ZipFile(p).namelist()
TEXTOK = set()
for n in PAKN:
    if n.lower().startswith(("textures/", "env/")):
        b = os.path.splitext(n.rsplit("/", 1)[-1])[0]
        for t in [b] + b.split("_"):
            TEXTOK.add(t)
            TEXTOK.add(t.lower())
FXTEX = set(re.findall(r"textures/ea/1_11/fx/([0-9a-f]{8})_", "\n".join(PAKN)))
EMIT = set(re.sub(r"_\d+$", "", n[len("models/emitters/ea_1_11_"):-4]).lower() for n in PAKN
           if n.startswith("models/emitters/ea_1_11_") and n.endswith(".tik"))
z0 = zipfile.ZipFile(PAKS[0])
DATA_SCR = z0.read("maps/coop_ea_1_11_data.scr").decode("latin-1")
ALLTXT = DATA_SCR + "\n".join(z0.read(n).decode("latin-1") for n in z0.namelist()
                             if n.endswith((".scr", ".shader", ".tik", ".txt")) and n != "maps/coop_ea_1_11_data.scr")


def norm(s):
    s = "".join(c if 32 <= ord(c) < 127 else " " for c in s.replace('"', "'"))
    return re.sub(r"\s+", " ", s).strip()


ALLN = norm(ALLTXT)
PAKFILES = "\n".join(PAKN).lower()
sys.path.append(r"C:\Users\curry\AppData\Roaming\Python\Python314\site-packages")
import eaguns  # noqa: E402
GUNS = {v["model"] for v in eaguns.G.values() if v.get("level") == LV}
GUN_OTHER = {v["model"]: v.get("level") for v in eaguns.G.values() if v.get("level") != LV}


def mesh_used(name):
    """an object / smart-object mesh reaches the game: its base name is in the pak (file names / scripts / shaders,
    lower case: the converters write pk_ / ob_ / pf_ <name>), or the converter names it in a string literal"""
    # [verify10] only pak FILE names count (a script mention can be a weapon-table key: 'NpcWpn_Gewehr' damage), and
    # only a code literal of the PART name itself ('XP_Canteen_Art_0'); a bare 'MG42' literal was a bone tag
    b = re.sub(r"_Art_\d+$", "", name)
    if len(b) > 4 and b.lower() in PAKFILES:
        return "O pak file name contains %s" % b.lower()
    a = anchor(r"[\"']%s_Art_\d+[\"']" % re.escape(b), T)
    return ("A " + a) if a else ""


def _gun_samples(o, out):
    """(level, [[(sample index, ms), ...] per pull]) entries of eaguns' layer tables -> SCR.ABK subsongs (index + 1)"""
    if isinstance(o, tuple) and len(o) == 2 and o[0] == LV and isinstance(o[1], list):
        for pull in o[1]:
            for it in (pull if isinstance(pull, list) else []):
                if isinstance(it, tuple) and it and isinstance(it[0], int):
                    out.add(it[0] + 1)
    elif isinstance(o, dict):
        for v in o.values():
            _gun_samples(v, out)
    elif isinstance(o, (list, tuple)):
        for v in o:
            _gun_samples(v, out)


GUNSND = set()
for _v in list(vars(eaguns).values()):
    if isinstance(_v, dict):
        _gun_samples(_v, GUNSND)

# ------------------------------------------------------------------ disc
D = Disc(common.EA_ISO)
# [post95 2026-12-02, port of the ealeft fix] the samples the guns converter derives at conversion (not in its static
# tables): the casing layer of every shot (eaguns.add_casings) and the player hands' events (eaguns.hand_refs), run on
# this disc as the converter does. An older eaguns without them: skipped, the static tables only (as before)
try:
    if hasattr(eaguns, "add_casings"):
        eaguns.add_casings(D)
        _gun_samples(eaguns.SOUNDS, GUNSND)
    if hasattr(eaguns, "hand_refs"):
        for _k, _sts in eaguns.hand_refs(D).items():
            for _rs in _sts.values():
                for _r in _rs:
                    _lv, _ev, _body = _r.split('|')
                    if _lv == LV:
                        GUNSND.update(int(t.split('@')[0]) + 1 for t in _body.split('+'))
except Exception as _e:
    print('guns derive skipped', _e, eaguns.__file__)
FILES = sorted(p for p in D.index if p.startswith(LD.upper()))
SHARED = ["DATA/SHARED/STRINGS.VIV", "DATA/SHARED/MOVIES/RUSMINTR.VP6", "DEFAULT.XBE"]
CACHE_P = os.path.join(HERE, "ea_cache.json")
CACHE = json.load(open(CACHE_P)) if os.path.exists(CACHE_P) else {}


def vgm_meta(path_on_disc, data, sub=None, extra=None):
    key = "%s#%s" % (path_on_disc, sub)
    if key in CACHE:
        return CACHE[key]
    tmp = tempfile.mkdtemp(prefix="eaaud_")
    nm = os.path.basename(path_on_disc).lower()
    p = os.path.join(tmp, nm)
    open(p, "wb").write(data)
    for en, eb in (extra or {}).items():
        open(os.path.join(tmp, en), "wb").write(eb)
    args = [VGM, "-m"] + (["-s", str(sub)] if sub else []) + [p]
    out = subprocess.run(args, capture_output=True, text=True, creationflags=0x08000000).stdout
    m = {}
    for k, rx in (("samples", r"stream total samples: (\d+)"), ("rate", r"sample rate: (\d+)"),
                  ("ch", r"channels: (\d+)"), ("count", r"stream count: (\d+)"), ("kbps", r"bitrate: (\d+)"),
                  ("enc", r"encoding: (.*)"), ("name", r"stream name: (.*)")):
        mm = re.search(rx, out)
        m[k] = (int(mm.group(1)) if k not in ("enc", "name") else mm.group(1).strip()) if mm else None
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    CACHE[key] = m
    return m


import eadiscsfx  # noqa: E402
_BANKF = {0x40000000: "SCR.ABK", 0x80000000: "STR.AST", 1: "L1.ABK", 2: "L2.ABK", 4: "L3.ABK", 8: "L4.ABK",
          16: "L5.ABK", 32: "L6.ABK"}
UALIAS = collections.defaultdict(set)      # (file, subsong / ast index) -> alias crcs of the UBER events using it
for _a, _rs in eadiscsfx.ubr_events(D.read(LD + "SOUND/AUDIO.UBR")).items():
    for _r in _rs:
        # [sndround8b] the bank field is a MASK of bank slots (DEFAULT.XBE 0x1b1840 takes the first loaded slot of the
        # mask, 0x1b17d0 tests any): a record 0xa (L2 | L4) reaches both banks - the exact match missed 15 L4 samples
        for _bit, _bf in _BANKF.items():
            if _r["bank"] & _bit:
                UALIAS[(LD + "SOUND/" + _bf, _r["idx"] + (0 if _bf == "STR.AST" else 1))].add(_a)
_dbtmp = eadb.DB(D.read(LD + "LEVEL_A.STR"))
RECVALS = set()
for _r in _dbtmp.recs:
    RECVALS.update(_r.w[15:])


# [sndround7, user 2026-11-30 "No adrenaline mode"] str.ast streams the user excluded from the port (FIDELITY C80 / C81)
USER_OUT_AST = {185: "user-decided: left out - the player's adrenaline line (alias 8c865bea, DEFAULT.XBE 0x1286e0 in the "
                     "adrenaline start); the mod has no adrenaline mode (EA events 9 / 10 likewise)"}


# [sndround8b] AI voice pools no soldier of this level can speak (eabarks.char_voices: the character definitions'
# VoiceType through the XBE's voice switch 0x2d969) and the adrenaline rally cry RALY (user-decided out with adrenaline)
import eabarks  # noqa: E402
_chars = {(r.npc()["character"] or "").replace("\\", "/").split("/")[-1].rsplit(".", 1)[0]
          for r in _dbtmp.of("NPCSpawnPoint")}
_reach = {v for v in eabarks.char_voices(D.read(LD + "LEVEL_A.STR"), _chars).values() if v}
UNSPOKEN, RALY = set(), set()
for _v in eabarks.VOICES:
    for _c in eabarks.CODES:
        if _v not in _reach:
            UNSPOKEN.add(eabarks.crc(_v + "_" + _c))
        elif _c == "RALY":
            RALY.add(eabarks.crc(_v + "_" + _c))
print("audit: voices spoken on this level", sorted(_reach))


# [easpeech 2026-12-02] three speech-category str.ast streams no data on the disc can start (H:/hzm_work/easpeech:
# gapid.py, names_try.py, fmtbrute.py, speech.py): the event id is in no LEVEL_A.STR of any level (records, gag steps, ICS
# cue tables and SoundDialogueTriggers all hold the id itself), no other level's Audio.ubr, no DEFAULT.XBE immediate, and
# no name from the XBE's sound-name builders or any disc string CRCs to it. Transcribed offline: #27 the plunger partisan's
# hand-over line, no subtitle; #280 a partisan speech about slipping into the city, no subtitle; #407 the leader's
# battle cry, subtitle 10258_1_RUPRL_Let'sGo exists but its key CRCs to no Audio.ubr event and no record names it
NEVER_AST = {27: "0d128b31", 280: "b25f1c1e", 407: "fbcda2f2"}


# [sndcap] events no record / XBE code plays (H:/hzm_work/decodeaudit/snd/sndcap, tank callout)
NEVER_EV = {0x71b6f57b, 0x6e970b60}


def unspoken(key):
    """an NA note when every Audio.ubr event using this sample / stream is a voice pool nobody speaks, else None"""
    al = UALIAS.get(key)
    # [sndround8c] a level-bank sample no Audio.ubr record points at: the last open path was the Apt UI's native sound
    # callback (0x16e670, slot 0x53446c, installed 0x17031b; Apt's button-state sounds 0x2a76ca ...). The Apt movies
    # (DATA/SHARED/UI/FE/MOHFE.VIV) play sound only by NAME: main.big `_global.playMenuSound` -> FSCommand "playSound"
    # szSndAlias (MM_Navigate1/2/4/6, MM_Select1/2), resolved through Audio.ubr like any event (1_11: MM_Navigate1 =
    # SCR #283, MM_Select1 = SCR #182, both record-backed); the movies are level-independent and carry no bank index
    # into a level's L2..L6 section banks (H:/hzm_work/decodeaudit/snd/xemu8/aptsnd*.py, FL_PROGRESS sound round 8c)
    if not al and key[0].upper().endswith(".ABK") and not key[0].upper().endswith("SCR.ABK"):
        return ("never played by the original: no Audio.ubr record names this sample, and the only other sample path, "
                "the Apt UI callback 0x16e670, is fed by movies that play sound by alias name only (FSCommand "
                "playSound MM_Navigate* / MM_Select* -> Audio.ubr; sound round 8c aptsnd*.py)")
    if al and al <= UNSPOKEN:
        return ("never played by the original: an AI voice pool of a VoiceType no character of this level has (the "
                "8 character definitions: GE_OFC / RU_PAR / UK_OFC, the woman RU_PARF bails out of AIDialogue's voice "
                "switch 0x2d969; VoiceType is written only from the definition, 0xe9c69); no level record, no XBE "
                "immediate names the alias (H:/hzm_work/decodeaudit/snd/xemu8/vt.py, vpools.py)")
    if al and al <= NEVER_EV:
        return ("never played by the original: the partisan's Panzer lines 10267 DestroyPanzer / 10267a PanzerInBuilding "
                "(events 71b6f57b / 6e970b60) - no LEVEL_A.STR record and no DEFAULT.XBE immediate names either event "
                "(their sibling 10267b RailGunAhead is named by its gag); the mod's stand-in callout was removed (sndcap)")
    if al and al <= (UNSPOKEN | RALY) and al & RALY:
        return ("user-decided: left out - the squad's rally cry RALY, sent only by the adrenaline start (0x1284b8 in "
                "0x1282d0); the mod has no adrenaline mode")
    return None


def snd_note(key):
    al = UALIAS.get(key)
    if not al:
        return "no Audio.ubr event uses it"
    if al & RECVALS:
        return "its Audio.ubr event is named by a level record, but nothing converted plays it"
    return "its Audio.ubr event is named by no level record (engine / AI / weapon / UI driven)"


VG = collections.Counter((v.get("src"), v.get("sub")) for v in TR["vgm"] if "src" in v)
VSIZE = collections.Counter(int(v["src"][1:]) for v in TR["vgm"] if v.get("src", "").startswith("?"))

# ================================================================== per file
for f in FILES + SHARED:
    data = D.read(f)
    size = len(data)
    fl = f.lower()
    if f == "DEFAULT.XBE":
        add(f, "", "file", "XBE", "", size, "NA", 0, ev="", note="engine code: behaviour reimplemented in the mod "
            "scripts, not converted; excluded from the percentages")
        continue
    if fl.endswith("rusmintr.vp6"):
        ok = os.path.exists(FILM_PAK) and any(n.startswith("video/") for n in zipfile.ZipFile(FILM_PAK).namelist())
        add(f, "", "file", "film.vp6", "RusMIntr", size, "C" if ok else "D", 1, "M" if not ok else "",
            "O film pak video/*; A " + anchor(r"RusMIntr", T), "mission intro film (optional --films)")
        continue
    if fl.endswith("asyncstr.rez"):
        es = rez.entries(data)
        used = TR["rez"]
        acc = 0
        for e in es:
            key = e[0].split("/data/", 1)[-1].split("/", 2)[-1]
            ext = os.path.splitext(key)[1]
            hit = used.get(key, 0) > 0
            if ext == ".cpt":
                cls, vis, ev, note = ("C" if hit else "D"), 1, "T rez read; A " + anchor(r"eacpt\.meshes", T), \
                    "render cell (objects 0+1: opaque + cut-out pass), textured by the .rtc"
            elif ext == ".rtc":
                cls, vis, ev, note = ("C" if hit else "D"), 1, "T rez read; A " + anchor(r"eartc\.Cell", T), \
                    "cell symbols / relocations: mesh -> texture shape, render state"
            elif ext == ".cdb":
                cls, vis, ev, note = ("C" if hit else "D"), 1, "T rez read; A " + anchor(r"eacdb\.read", T), \
                    "world collision (triangles + collision type table)"
            else:
                cls, vis, ev, note = "NA", 0, "not read (T)", "build-time stream layout XML (engine streaming)"
            add(f, key, "member", "rez" + ext, key, e[3], cls, vis, "" if cls == "C" else "L", ev, note)
            acc += e[3]
        add(f, "(header/toc/padding)", "rest", "rez.rest", "", size - acc, "NA", 0, ev="rez.entries", note="BRGR toc")
        continue
    if fl.endswith(("loading.viv",)):
        toc = viv.parse_toc(data)
        for n, o, s in toc:
            add(f, n, "texture", "loading.xsh", n, s, "D", 1, "L", "A " + (anchor(r"loadimg", T) or "none"),
                "loading-screen image (SHPX, decodable by shpx.py); MOHAA shows its own loading screen")
        add(f, "(toc)", "rest", "viv.rest", "", size - sum(t[2] for t in toc), "NA", 0, note="viv toc")
        continue
    if fl.endswith("strings.viv"):
        shared = "shared" in fl
        n, o, s = viv.parse_toc(data)[0]
        blob = data[o:o + s]
        txt = blob.decode("utf-16")
        acc = 0
        used_e = unused_e = 0
        for m in eastrings.STR_RE.finditer(txt):
            key, body = m.group(1), m.group(2)
            tot = len(m.group(0).encode("utf-16-le"))
            en = eastrings.EN_RE.search(body)
            eb = len(en.group(0).encode("utf-16-le")) if en else 0
            entext = norm(en.group(1)) if en else ""
            hit = bool(entext) and (entext in ALLN or (len(entext) > 40 and entext[:40] in ALLN))
            if hit:
                cls, vis, imp, note = "C", 1, "", "English text in the converted scripts"
                used_e += 1
            elif shared:
                cls, vis, imp, note = "NA", 0, "", "shared table: other missions / menus (not this mission)"
            else:
                cls, vis, imp, note = "D", 1, "L", "English line decoded (eastrings) but not in any converted script"
                unused_e += 1
            add(f, n, "string", "string.en", key, eb, cls, vis, imp, "O text match" if hit else "", note)
            add(f, n, "string", "string.other_lang", key, tot - eb, "NA", 0, ev="", note="non-English translations")
            acc += tot
        add(f, "(xml/toc)", "rest", "strings.rest", "", size - acc, "NA", 0, note="XML scaffolding, BOM, viv toc")
        continue
    if fl.endswith(".abk"):
        m0 = vgm_meta(f, data)
        n = m0.get("count") or (1 if m0.get("samples") else 0)
        est = []
        for s in range(1, n + 1):
            mi = vgm_meta(f, data, s)
            sm, ch = mi.get("samples") or 0, mi.get("ch") or 1
            est.append(((sm + 63) // 64) * 36 * ch)     # XBOX IMA ADPCM block = 36 bytes / 64 samples / channel
        tot = sum(est)
        scale = min(1.0, (size * 0.999) / tot) if tot else 1.0
        acc = 0
        for s, e in enumerate(est, 1):
            b = int(e * scale)
            acc += b
            hit = VG.get((f, s), 0) > 0
            gun = f.endswith("SCR.ABK") and s in GUNSND and not hit
            hit = hit or gun
            _un = None if hit else unspoken((f, s))
            if _un:
                add(f, "BNKl", "sample", "bank.sample", "%s:%d" % (os.path.basename(f), s), b, "NA", 0 if _un.startswith("never") else 1, "",
                    "never played (proof in note)" if _un.startswith("never") else "user-decided: left out", _un)
                continue
            add(f, "BNKl", "sample", "bank.sample", "%s:%d" % (os.path.basename(f), s), b, "C" if hit else "D", 1,
                "" if hit else "M", ("O guns pak (eaguns layer tables)" if gun else "T vgmstream subsong") if hit else
                "decodable (vgmstream); never decoded by the converter",
                "" if hit else "sample not decoded: " + snd_note((f, s)))
        hdr = size - acc
        used_any = any(k[0] == f for k in VG)
        add(f, "(AEMS/BNK headers)", "rest", "bank.header", os.path.basename(f), hdr, "P", 0, ev="vgmstream BNK header",
            frac=0.5, note="BNK sample headers parsed (vgmstream); bank event tables are indexed via Audio.ubr" +
            ("" if used_any else "; bank never opened by the converter"))
        continue
    if fl.endswith("str.ast"):
        mem = eavoice.ast_members(data)
        left = dict(VSIZE)
        ubr_ = D.read(LD + "SOUND/AUDIO.UBR")
        UREF = set(eavoice.ubr_index(ubr_).values())
        # ambience beds: the converter's own lookup (eapack.ambience): event type 0xF645799C -> str.ast index
        AMBI = {}
        mk = struct.pack("<I", 0xF645799C)
        o_ = ubr_.find(mk)
        while o_ >= 0:
            if o_ >= 12:
                i_, fl_, ev_ = struct.unpack_from("<III", ubr_, o_ - 12)
                if fl_ == 0x80000000 and ev_ == struct.unpack_from("<I", ubr_, o_ + 4)[0] and i_ < 100000:
                    AMBI[ev_] = i_
            o_ = ubr_.find(mk, o_ + 4)
        _db = eadb.DB(D.read(LD + "LEVEL_A.STR"))
        AMB_USED = {AMBI.get(zlib.crc32(r.s(33).encode()) & 0xffffffff) for r in _db.of("AmbienceTrigger")
                    if r.pos != (0.0, 0.0, 0.0) and r.s(33)}
        for i_ in AMB_USED:
            if i_ is not None and i_ < len(mem) and left.get(mem[i_][1], 0) > 0:
                left[mem[i_][1]] -= 1
        acc = 0
        for i, (o, s, nm) in enumerate(mem):
            if s == 0:
                # [eagaps] the BIG4 table's two empty entries ('>' and 'str.ast.glumpout'): the packer's own markers
                add(f, nm, "stream", "ast.stream", i, 0, "NA", 0, "", "empty entry", "zero-length table entry (packer marker)")
                continue
            if i in AMB_USED:
                hit = True
            elif (nm.endswith("_1.hab") and left.get(s, 0) > 0 and
                  any(j in AMB_USED and mem[j][2] == nm[:-6] + "_0.hab" for j in range(len(mem)))):
                hit = True           # [easpeech] the bed's second take, decoded by eapack.ambience after take _0
                left[s] -= 1
                add(f, nm, "stream", "ast.stream", i, s, "C", 1, "", "T vgmstream on the member (matched by size)",
                    "ambience bed take _1 (eapack.ambience loops take _0 then take _1)")
                acc += s
                continue
            elif i in NEVER_AST and UALIAS.get((f, i)) == {int(NEVER_AST[i], 16)}:
                add(f, nm, "stream", "ast.stream", i, s, "NA", 0, "", "never played (proof in note)",
                    "never played by the original: speech stream %s named by nothing on the disc (no LEVEL_A.STR of any "
                    "level, no other Audio.ubr, no DEFAULT.XBE immediate, no XBE name builder or disc string CRCs to it; "
                    "easpeech gapid / fmtbrute / speech.py)" % NEVER_AST[i])
                acc += s
                continue
            elif unspoken((f, i)):
                hit = False           # [sndround8b] a pool nobody speaks: never matched by size (it would take a twin's decode)
            else:
                hit = left.get(s, 0) > 0 and (i in UREF or (f, i) in UALIAS)
                if hit:
                    left[s] -= 1
            # [sndround8] ambience members the original never plays (H:/hzm_work/decodeaudit/snd/xemu8/amb1.py, amb2.py)
            if not hit and i not in USER_OUT_AST:
                _sh = hashlib.sha1(data[o:o + s]).digest()
                _tw = [j for j in AMB_USED if j is not None and j < len(mem) and j != i and mem[j][1] == s and
                       hashlib.sha1(data[mem[j][0]:mem[j][0] + mem[j][1]]).digest() == _sh]
                if _tw:
                    add(f, nm, "stream", "ast.stream", i, s, "NA", 1, "", "byte-identical copy",
                        "ambience take _1 byte-identical to the converted take %s (sha1): its bytes reach the game as that take" % mem[_tw[0]][2])
                    acc += s
                    continue
                if nm.startswith("_F0C33B_"):
                    add(f, nm, "stream", "ast.stream", i, s, "NA", 1, "", "never played by the original",
                        "the 4th ambience (alias 5e2e2553): no level record holds it, no string in LEVEL_A.STR / STRINGS.VIV / "
                        "the XBE CRCs to it, and the XBE starts an ambient stream only from an AmbienceTrigger's name "
                        "(AmbientStreamSoundEvent 0x143be0); _1 is byte-identical to _0")
                    acc += s
                    continue
            _un = None if hit else unspoken((f, i))
            if _un:
                add(f, nm, "stream", "ast.stream", i, s, "NA", 0 if _un.startswith("never") else 1, "",
                    "never played (proof in note)" if _un.startswith("never") else "user-decided: left out", _un)
                acc += s
                continue
            if not hit and i in USER_OUT_AST:
                add(f, nm, "stream", "ast.stream", i, s, "NA", 1, "", "user-decided: left out", USER_OUT_AST[i])
                acc += s
                continue
            add(f, nm, "stream", "ast.stream", i, s, "C" if hit else "D", 1, "" if hit else "M",
                "T vgmstream on the member (matched by size)" if hit else "SCHl stream, decodable; not converted",
                ("ambience bed (eapack.ambience)" if i in AMB_USED else "voice line (eavoice, matched by size + UBER "
                 "speech event)") if hit else
                ("ambience bed variant _1 (same event, alternate 2nd take); the converter loops take _0 only"
                 if nm.endswith("_1.hab") and any(j in AMB_USED and mem[j][2] == nm[:-6] + "_0.hab" for j in range(len(mem)))
                 else "ambience stream with an Audio.ubr event no placed AmbienceTrigger uses"
                 if (i in AMBI.values() or any(j in AMBI.values() and mem[j][2] == nm[:-6] + "_0.hab"
                                               for j in range(len(mem)))) else
                 "streamed speech / sound not converted: " + snd_note((f, i))))
            acc += s
        add(f, "(toc)", "rest", "ast.rest", "", size - acc, "NA", 0, note="member table")
        print("str.ast: ambience used", sorted(x for x in AMB_USED if x is not None), "of", len(set(AMBI.values())),
              "| traced decodes not matched to a member:", {k: v for k, v in left.items() if v})
        continue
    if fl.endswith("mus_str.mus"):
        mpf = D.read(LD + "SOUND/MUS_CTRL.MPF")
        m0 = vgm_meta(LD + "SOUND/MUS_CTRL.MPF", mpf, None, {"mus_ctrl.mus": data})
        n = m0.get("count") or 0
        est = []
        for s in range(1, n + 1):
            mi = vgm_meta(LD + "SOUND/MUS_CTRL.MPF", mpf, s, {"mus_ctrl.mus": data})
            est.append((mi.get("samples") or 0) / float(mi.get("rate") or 32000) * (mi.get("kbps") or 0) * 125)
        tot = sum(est) or 1
        acc = 0
        # [eagaps 2026-12-01] which events can reach each segment (the .mpf's own graph: an event's play-node actions,
        # then the node chain incl. loops), and which events the original ever sends on 1_11: the level's
        # SoundMusicTriggers (field 32) and the XBE natives 5 / 6 (shell shock) and 9 / 10 (adrenaline). The XBE's
        # music-event function 0x147df0 has exactly 8 call sites and no pointer (eagaps xref.py): SoundMusicTrigger
        # 0xa05bf, shell shock 0x1294ea / 0x129570, adrenaline 0x128560 / 0x128651, re-issue 0x148321, restore
        # 0x177d4c and the random 1..50 picker 0x148f21 inside 0x148e60, which nothing calls or points at
        import eamusic
        _nodes, _evs = eamusic.parse(mpf)
        _reach = collections.defaultdict(set)
        for _ei, _e in enumerate(_evs):
            for _a in _e["acts"]:
                if _a[0] == 0x04 and _a[1] == 0x03 and _a[2] < len(_nodes):
                    _k, _seen = _a[2], set()
                    while _k is not None and _k < len(_nodes) and _k not in _seen:
                        _seen.add(_k)
                        if _nodes[_k]["sample"] not in (0, 0xffff, 0xfffd):
                            _reach[_nodes[_k]["sample"]].add(_ei)
                        _k = _nodes[_k]["next"]
        _sent = {r.w[32] for r in eadb.DB(D.read(LD + "LEVEL_A.STR")).of("SoundMusicTrigger")} | {5, 6, 9, 10}
        for s, e in enumerate(est, 1):
            b = int(e / tot * size * 0.999)
            acc += b
            hit = VG.get((LD + "SOUND/MUS_CTRL.MPF", s), 0) > 0
            if not hit and _reach.get(s) and not (_reach[s] & _sent):
                add(f, "segment", "stream", "music.segment", s, b, "NA", 0, "", "never played (proof in note)",
                    "never played by the original: segment %d is reached only by music event(s) %s (the .mpf graph), and "
                    "no 1_11 SoundMusicTrigger names them (%s) and none of the 8 XBE call sites of the music-event "
                    "function 0x147df0 sends them (the random 1..50 picker 0x148e60 is dead code: no caller, no pointer)"
                    % (s, sorted(_reach[s]), sorted(x for x in _sent if x not in (5, 6, 9, 10))))
                continue
            add(f, "segment", "stream", "music.segment", s, b, "C" if hit else "D", 1, "" if hit else "M",
                "T vgmstream mpf subsong" if hit else "segment of the interactive score, not converted",
                "" if hit else "music segment not placed in the converted event -> section table")
        add(f, "(remainder)", "rest", "music.rest", "", size - acc, "P", 0, frac=0.5,
            note="segment headers / size-estimate remainder (sizes from vgmstream duration x bitrate)")
        continue
    if fl.endswith("mus_ctrl.mpf"):
        add(f, "", "file", "music.map", "", size, "C", 1, "", "T read; A " + anchor(r"eamusic\.table", T),
            "xDFP v5 path map -> event / section table (eamusic)")
        continue
    if fl.endswith("audio.bus"):
        add(f, "", "file", "mix.bus", "", size, "C", 1, "", "T read; A " + anchor(r"read_bus\(", T),
            "mix snapshots -> zone volumes (eazones)")
        continue
    if fl.endswith("audiofx0.fx"):
        add(f, "", "file", "dsp.fx", "", size, "D", 1, "L", "A " + (anchor(r"audiofx", T) or "none"),
            "two DSP chains (delay + reverb) decoded in EA_PROGRESS #20, not ported: MOHAA reverb = EAX presets, "
            "coop_autoReverb sets the environment [PROV]")
        continue
    if fl.endswith("audio.ubr"):
        nf, nr, st = struct.unpack_from("<III", data, 16)
        tab = [struct.unpack_from("<III", data, 32 + 12 * i) for i in range(nf)]
        used = sum(1 for c, t, o in tab if c in VOCAB)
        base = 32 + 12 * nf
        add(f, "records", "record", "ubr.record", "%d x %d fields" % (nr, nf), nr * st, "P", 1, "M",
            "T read; field CRCs matched against code literals: %d of %d" % (used, nf),
            "UBER sound-event table: alias / sample / bank / volume / pitch / falloff read by name; other fields "
            "unknown", inst=nr, frac=round(used / float(nf), 3))
        add(f, "(header/field table)", "rest", "ubr.header", "", size - nr * st, "C", 0, "", "eadiscsfx.ubr_events",
            "self-describing field table")
        continue
    if fl.endswith("level_a.str"):
        LEVEL_A = (f, data)
        continue
    add(f, "", "file", "unknown", "", size, "U", 1, "M", "", "file not handled by the audit")

# ================================================================== level_a.str
f, d = LEVEL_A
n = struct.unpack_from("<I", d, 0x14)[0]
add(f, "(header)", "rest", "str.header", "", 0x18 + 8 * n, "NA", 0, note="type census header")
chunks = []
p = 0x18 + 8 * n
while p + 16 <= len(d):
    cid, typ, sz, _x = struct.unpack_from("<4I", d, p)
    if sz < 16:
        break
    chunks.append((p, cid, typ, sz))
    p += sz
assert p == len(d), (p, len(d))


def tname(t):
    return CRCN.get(t) or "%08x" % t


# ---- textures: per SHPX image (name = the 4-char directory name the converter keys by)
def shpx_rows(p, cid, typ, sz, label, emitted, vis, imp_d, note_c, note_d, by_chunk=False):
    c0 = d[p:p + sz]
    acc = 0
    for m in re.finditer(b"SHPX", c0):
        o = m.start()
        ssz, cnt = struct.unpack_from("<II", c0, o + 4)
        if not (16 < ssz < 16 << 20 and 0 < cnt < 64) or o + ssz > len(c0):
            continue
        try:
            ims = list(shpx.decode(d, p + o))
        except Exception:
            ims = []
        names = [im["name"] for im in ims] or [c0[o + 16:o + 20].decode("latin-1")]
        hit = emitted(names, cid)
        add(f, "%s@%x" % (label, p), "texture", label, ",".join(names)[:60], ssz, "C" if hit else "D", vis,
            "" if hit else imp_d, "O pak texture" if hit else "SHPX decodes (shpx.py); not in the pak",
            note_c if hit else next((REPLACED[x] for x in names if x in REPLACED), note_d), inst=max(1, len(names)))
        acc += ssz
    return acc


TEXMAP = json.load(open(os.path.join(T, "ea_texmap.json"), encoding="utf-8")).get(LV, {})
_et = json.load(open(os.path.join(T, "ea_extratrees.json"), encoding="utf-8"))
XTREES = set(re.findall(r"\"([^\"]{4})\"", json.dumps(_et)))
REPLACED = {}


def tex_emitted(names, cid):
    for nm in names:
        k = nm.strip("_")      # flconvert's texture key: .strip("_") (a leading / trailing '_' is dropped)
        if nm in TEXTOK or k in TEXTOK or k.lower() in TEXTOK:
            return True
        if nm in TEXMAP or k in TEXMAP:
            REPLACED[nm] = "replaced by a stock / mod texture (ea_texmap.json, user-approved look change)"
        elif nm in XTREES:
            REPLACED[nm] = "card tree replaced by a 3D tree model (ea_extratrees.json)"
    return False


def fx_emitted(names, cid):
    return ("%08x" % cid) in FXTEX or tex_emitted(names, cid)


# ---- models: per ELF chunk by its __Model symbol names
MODEL_READ = set(k.split(":", 1)[1] for k in TR["models"])
DBS = None


def model_names(c0):
    return sorted(set(x.decode("latin-1") for x in re.findall(rb"__Model:::([A-Za-z0-9_]+)\.mesh", c0)))


# ---- rule table for chunk TYPES without per-instance evidence
#  type -> (cls, vis, impact, anchor regex or None, note)
RULES = {
    "RuntimeRigInstanceType": ("C", 1, "", r"RIG_TYPE", "cover rigs -> cover nodes (EA_NAV; FIDELITY C57)"),
    "99503409": ("C", 1, "", r"NAV_TYPE", "AREA NAVMESH -> portal/lattice path nodes (eanav; trailing 2D BSP unused)"),
    "FileTypeRelocationTable": ("C", 1, "", r"RTC_TYPE_MARK", "RTC tails of the smart-object mesh parts (easob)"),
    "0bcfa9ed": ("C", 1, "", r"CHUNK_SKEL", "human skeleton (easkin)"),
    "9a5872d8": ("C", 1, "", r"SKY_CHUNK", "sky meshes (easky.disc_parts)"),
    "FileTypeXML": ("C", 1, "", r"treadedVehicle", "Panzer behaviour XML -> tank sheet (C48)"),
    "e9548fd5": ("C", 1, "", r"0xe9548fd5", "Panzer IV model (eaprops)"),
    "SOBStateType": ("P", 1, "L", r"BREAKABLE\.add|in BREAKABLE", "smart-object states: destroyed variants / hinges ported via eavm "
                     "messages; state fields not decoded"),
    "SOBStateTransitionType": ("P", 1, "L", r"BREAKABLE\.add|in BREAKABLE", "state transitions: only the destroy / open transitions ported"),
    "SOBHitPointThresholdType": ("P", 1, "L", r"SOBMinimumHits", "damage thresholds; SOBMinimumHits ported"),
    "SOBLODLevelType": ("NA", 0, "", None, "level-of-detail switch distances (MOHAA LODs its own)"),
    "SmartObjectType": ("P", 1, "L", r"easob\.placed", "smart-object definitions: .sob path / breakable used; other "
                        "fields unknown"),
    "BoxCollisionType": ("U", 1, "L", None, "per-object physics collision; world .cdb + mesh clips stand in"),
    "ConvexHullCollisionType": ("U", 1, "L", None, "per-object physics collision; not decoded"),
    "CustomCollisionType": ("U", 1, "L", None, "per-object physics collision; not decoded"),
    "FileTypeAnimationGraph": ("U", 1, "M", None, "animation state graphs (which clip when); MOHAA's AI state "
                               "machine picks clips; graph ids named only"),
    "RuntimeRigDefinitionType": ("P", 1, "L", r"COVER_STAND", "rig definitions: cover entries named "
                                 "(EA_NAV); ICS / scene rig definitions not decoded"),
    "RuntimeRigEntryDefinitionType": ("U", 1, "L", None, "rig entry animations: type name only (CRC), layout not decoded"),
    "RuntimeRigExitDefinitionType": ("U", 1, "L", None, "rig exit animations: type name only (CRC), layout not decoded"),
    "RuntimeRigTemplateType": ("U", 1, "L", None, "rig templates: not decoded"),
    "RuntimeRigCollectionType": ("NA", 0, "", None, "rig collections (index of the rig instances)"),
    "TacticsListType": ("C", 1, "", r"def tactics|F_TACTICLIST", "AI tactics lists: decoded (eadefs.tactics: the tactic "
                        "names in priority order, 8 lists); level.ea_tl / ea_ar_tl / ea_so_tl, read by eatactic.scr "
                        "(cover / agony by list; FIDELITY C115)"),
    "RagdollConstraintInfoType": ("U", 1, "L", None, "ragdoll physics; MOHAA death animations instead"),
    "RagdollRigidBodyInfoType": ("U", 1, "L", None, "ragdoll physics; MOHAA death animations instead"),
    "RagdollDefinitionType": ("U", 1, "L", None, "ragdoll physics"),
    "AnimObjectType": ("U", 1, "L", None, "skeletal anim objects, not identified (EA_PROGRESS #20)"),
    "DecalType": ("D", 1, "L", None, "impact decals (size 4-30 cm, texture ids) decoded; MOHAA's own marks kept"),
    "ControllerConfigType": ("NA", 0, "", None, "pad configuration"),
    "ControllerTuningType": ("NA", 0, "", None, "pad tuning"),
    "NameTableType": ("NA", 0, "", None, "debug name table"),
    "SphericalCardOccluderType": ("NA", 0, "", None, "occlusion culling helper"),
    "CommonDataType": ("U", 0, "", None, "engine common data, not identified"),
    "PlayerArmsType": ("U", 1, "L", None, "first-person arms definition; MOHAA view arms"),
    "SpriteType": ("U", 1, "L", None, "HUD sprites; MOHAA HUD"),
    "StripType": ("U", 1, "L", None, "HUD strip; MOHAA HUD"),
    "FontType": ("U", 1, "L", None, "fonts; MOHAA fonts"),
    "ProjectorType": ("U", 1, "L", None, "npcshadow projector (blob shadows); not ported"),
    "LevelSpecificDataType": ("P", 1, "L", r"Walther Neumann", "nemesis name used; Amb1_2a.asf + ~50 tuning "
                              "numbers unidentified"),
    "MMGDefinitionType": ("U", 1, "L", None, "mounted-gun definition: refs only"),
    # unnamed types, identified by their contents (bone names / tags) only
    "7935ddec": ("U", 1, "L", None, "per-object skeletons (gun rigs JO_bolt/JO_mag, a player-arms rig, a grenade, a "
                 "flag): layout not decoded; guns use the skin-weight bone ids instead"),
    "8bf31679": ("U", 1, "L", None, "skeleton-like joint table (JO_head .. JO_ankle): not decoded"),
    # [eafull r9] EA FIDELITY C334: the 20 wheel / sprocket joints and the tread loops wired (rotation bones + per-radius
    # clips + tread scroll by distance driven); the track-dust / track-mark / suspension joints are not
    "97d07bbc": ("P", 1, "L", None, "Panzer wheel / track rig (JO_WHEEL_*, JO_FX_TRACKDUST_*): wheels turn and treads "
                 "scroll by distance driven (C334); track dust / marks / suspension sag not ported"),
    "c2089615": ("U", 1, "L", None, "PBSP_HEADER block (a BSP of some kind), not identified"),
    "f1b3b91f": ("U", 1, "L", None, "EAGL64 attachments without SHPX (runtime texture data?), not identified"),
    "37ccaad6": ("U", 0, "", None, "small unnamed records, not identified"),
    "d959fa75": ("U", 0, "", None, "small unnamed record, not identified"),
    "03239871": ("U", 0, "", None, "small unnamed record, not identified"),
    "c31fe89d": ("U", 0, "", None, "small unnamed record, not identified"),
    "e46c194b": ("U", 1, "L", None, "'Locomotion' tag record, not identified"),
}
# definition-block types: field coverage by CRC (eadefs layout), fields matched against code literals
DEF_TYPES = {"ArchetypeType", "EnemyWeaponType", "PlayerWeaponType", "ProjectileBulletType", "ThrownBulletType",
             "DropItemTableType", "StaticObjectType", "VehicleType", "MMGDefinitionType", "ProcParticleType"}
fx_defs, _fx_tex = eafx.parse(d)
FX_USED = set(EMIT)
NEVER_FX = {"pls_impactconcrete01", "pls_dustball04", "pls_fieryblast07", "pls_blastshrap09", "rus_brick01"}
# [eafull r7] smart-object meshes never shown (proof): muzzleNPC (mesh abb94290, StaticObjectType b095be01) - in all 27
# LEVEL_A.STR files its name occurs only in its own mesh chunk and the level's FileTypeRelocationTable, its definition id
# and the CRC32 of its name only in that definition; no other disc file (2179 incl. VIV / REZ members) and not DEFAULT.XBE
# (tools/muzzle7.py, discscan7.py; EA FIDELITY C333)
NEVER_SOB = {"muzzleNPC"}
for _pkg, _dl in eafx.packages(eadb.DB(d)).items():
    if _pkg.lower() in EMIT:
        FX_USED.update(x.lower() for x in _dl)
# [eafull r6] the game-code particles the converter wires as fxmap swaps, not as placed emitters: the bullet impact
# systems (eanativefx hitsfx -> models/fx/ea_1_11_hit_<system>.tik, FIDELITY FX1) and the converted muzzle puffs
# (eabyofx -> models/fx/ea_1_11_byofx_<gun>_<system>.tik). They reach the game when a bullet lands / a gun fires
for _n in PAKN:
    _m = (re.match(r"models/fx/ea_1_11_hit_(.+)\.tik$", _n.lower())
          or re.match(r"models/fx/ea_1_11_byofx_[a-z0-9]+_(.+)\.tik$", _n.lower()))
    if _m:
        FX_USED.add(_m.group(1))
fx_by_off = {}
for nm, df in fx_defs.items():
    fx_by_off[nm.lower()] = df

clip_used = set(int(h, 16) for h in TR["clips"])
RIGC = {}      # [eafull r7] rig entry / exit decode cache
for (p, cid, typ, sz) in chunks:
    tn = tname(typ)
    hx = "%08x" % typ
    c0 = d[p:p + sz]
    uid = "%08x@%x" % (cid, p)
    # --- textures
    if hx in ("ee14bfd7", "759d0305", "0c3ddc52", "1c1d93ac", "43c522d2", "49ac1b7a"):
        lab = {"ee14bfd7": "tex.world", "759d0305": "tex.object", "0c3ddc52": "tex.character", "1c1d93ac": "tex.particle",
               "43c522d2": "tex.hud", "49ac1b7a": "tex.decal"}[hx]
        if hx == "43c522d2":
            acc = shpx_rows(p, cid, typ, sz, lab, lambda a, b: False, 1, "L", "", "HUD / menu image (decodable); MOHAA HUD")
        elif hx == "0c3ddc52":
            # the character textures are written under the character's name (partisan_body ...), never the shape name:
            # a character texture chunk counts as emitted when its model's character was converted (6 bodies read)
            nchar = sum(1 for k in TR["models"] if k.startswith("eachar.read_model:Body_"))
            acc = shpx_rows(p, cid, typ, sz, lab, lambda a, b: nchar > 0, 1, "M", "character skin (eachar)",
                            "character skin not converted")
        elif hx == "1c1d93ac":
            acc = shpx_rows(p, cid, typ, sz, lab, fx_emitted, 1, "L", "particle sprite sheet (eafx)",
                            "particle texture of a definition never placed")
        else:
            acc = shpx_rows(p, cid, typ, sz, lab, tex_emitted, 1, "L", "texture in the pak",
                            "texture no converted draw uses (or an unused LOD / variant)")
        add(f, uid, "rest", lab + ".chunkhdr", uid, sz - acc, "NA", 0, note="chunk header / EAGL attachment")
        continue
    # --- the object database chunk
    if hx == "ec5d66b5":
        DB = eadb.DB(d)
        S = easchema.schemas(DB)
        recs_by = collections.defaultdict(list)
        for r in DB.recs:
            recs_by[r.cls].append(r)
        acc = 0
        for cls, rs in sorted(recs_by.items(), key=lambda kv: -len(kv[1])):
            ch, cc = [], cls
            while cc and cc in S:
                ch.append(cc)
                cc = S[cc]["parent"]
            props = [(h, t, o) for k in ch for (h, t, o) in S[k]["props"]]
            fr = TR["fields"].get(cls, {})
            readw = {int(k) for k in fr if int(k) >= 15}
            # group-id fields: read by the generic group scan (membership / targets) = decoded links
            gw = set()
            for r in rs:
                for k, x in r.group_fields():
                    gw.add(k)
            nbytes = sum(4 * len(r.w) for r in rs)
            if props:
                wis = sorted({15 + o // 4 for h, t, o in props})
                hit = [w for w in wis if w in readw or w in gw]
                frac = round(len(hit) / float(len(wis)), 3)
                named = sum(1 for h, t, o in props if "%08x" % h in PROPN)
                info = "fields %d, read/linked %d, named %d" % (len(wis), len(hit), named)
            else:
                maxw = max(len(r.w) for r in rs)
                wis = list(range(15, maxw))
                hit = [w for w in wis if w in readw or w in gw]
                frac = round(len(hit) / float(len(wis)), 3) if wis else 0.0
                info = "no schema; words %d, read/linked %d" % (len(wis), len(hit))
            if frac >= 0.999:
                k = "C"
            elif frac > 0:
                k = "P"
            else:
                k = "U"
            vis = 0 if cls in ("Player", "CameraAttachNode", "SquadDefinition") and frac == 0 else 1
            add(f, "objectDB", "record", "db." + cls, cls, nbytes, k, vis, "" if k == "C" else "L",
                "T field reads; " + info, "records of class %s" % cls, inst=len(rs), frac=frac)
            acc += nbytes
        st = DB.c.find(b"STRING TABLE START\0")
        pool = 0
        o = st
        for s_ in DB.strs:
            pool += len(s_.encode("latin-1")) + 1
        add(f, "objectDB", "section", "db.strings", "%d strings" % len(DB.strs), pool, "C", 1, "",
            "eadb string pool", "names / paths the records index", inst=len(DB.strs))
        acc += pool
        add(f, "objectDB", "rest", "db.header+schemas+irradiance", uid, sz - acc, "P", 1, "L",
            "A " + anchor(r"0x90|_chunk\(stream\)", T, files=["eairrad.py"]),
            "DB header, class schemas (easchema: decoded), SH9 irradiance probes (eairrad: converted), rest unparsed",
            frac=0.6)
        continue
    # --- the animation bank: per clip
    if hx == "7c5686d5":
        P0 = p + 0x20
        nn = struct.unpack_from("<I", d, p + 0x28)[0]
        cl = [struct.unpack_from("<II", d, p + 0x2c + 8 * i) for i in range(nn)]
        offs = sorted(set(o for h, o in cl))
        nxt = {o: (offs[i + 1] if i + 1 < len(offs) else sz - 0x20) for i, o in enumerate(offs)}
        acc = 0
        for h, o in cl:
            b = nxt[o] - o
            hit = h in clip_used
            add(f, "animbank", "clip", "anim.clip", "%08x" % h, b, "C" if hit else "D", 1, "" if hit else "L",
                "T eaanim.Bank.clip" if hit else "clip format decoded (eaanim); clip never sampled by the converter",
                "" if hit else "clip not mapped to any MOHAA animation (stock clip plays instead)")
            acc += b
        add(f, "animbank", "rest", "anim.header", uid, sz - acc, "C", 0, note="bank header + clip index")
        continue
    # --- particle definitions
    if hx == "472c4c34":
        try:
            df = eafx.Def(eafx._bag(c0))
            nm = (df.name or "").lower()
        except Exception:
            nm = ""
        hit = bool(nm) and nm in FX_USED
        # [eafull r6] never shown (proof): five systems whose chunk id, name string and CRC32 of the name (as is / lower /
        # upper) occur in NO disc file but their own definition chunk (all 394 files on the disc scanned, LEVEL_A.STR of every
        # level included) and not in DEFAULT.XBE: no record, package, weapon, vehicle, character, impact table or code
        # path can create them (EA FIDELITY C328)
        if nm in NEVER_FX:
            add(f, uid, "chunk", "ProcParticleType", nm, sz, "NA", 0, "", "never shown (proof in note)",
                "never created by the original: its id / name / name CRC32 occur in no disc file but its own definition "
                "chunk and not in DEFAULT.XBE (eafull r6 discscan, FIDELITY C328)")
            continue
        add(f, uid, "chunk", "ProcParticleType", nm or uid, sz, "C" if hit else "D", 1, "" if hit else "L",
            "O emitter tik of its effects package (eafx.packages)" if hit else "definition parsed (eafx); no emitter placed",
            "particle definition" if hit else "particle system never placed by the converter (event/package only)")
        continue
    # --- model ELF chunks
    mn = model_names(c0) if c0.find(b"\x7fELF") >= 0 else []
    if hx in ("88c9c893", "9f300526", "c602c263", "6b6e6d02") or (mn and hx not in ("42161ecc",)):
        hit = [x for x in mn if x in MODEL_READ or x in GUNS]
        ev2 = ("T read_model / guns pak %s" % hit[:3]) if hit else ""
        if not mn:      # NPC-held weapon chunks: SOB-style parts (<name>_Art_0)
            mn = sorted(set(x.decode("latin-1") for x in re.findall(rb"([A-Za-z0-9_]+_Art_\d+)_\d+_RM", c0)))
            for x in mn:
                e_ = mesh_used(x)
                if e_:
                    hit, ev2 = [x], e_
        other = [x for x in mn if x in GUN_OTHER]
        cls = "C" if hit else ("D" if mn else "U")
        add(f, uid, "mesh", "model." + tn, ",".join(mn)[:80] or uid, sz, cls, 1, "" if cls == "C" else "L",
            ev2 or ("models " + ",".join(mn)[:60] if mn else "no __Model symbol"),
            "model converted (characters / Panzer / MG42 / guns pak / held prop)" if hit else
            (("gun: the guns pak takes level %s's copy of this gun" % GUN_OTHER[other[0]]) if other else
             "model decodable but not converted (LOD / unused variant / third-person NPC weapon)" if mn else
             "ELF chunk, not identified"))
        continue
    if hx == "42161ecc":
        if DBS is None:
            DBS = set(s.lower() for s in eadb.DB(d).strs)
        parts = sorted(set(x.decode("latin-1") for x in re.findall(rb"([A-Za-z0-9_]+)_Art_\d+", c0)))
        hit = [x for x in parts if any(re.sub(r"_d$", "", x.lower()) in s_ for s_ in DBS)]
        ev2 = "A easob.placed (+ <sob>_d destroyed variants): part named by a placed record" if hit else ""
        if not hit:
            for x in parts:
                e_ = mesh_used(x)
                if e_:
                    hit, ev2 = [x], e_
                    break
        if not hit and parts and set(parts) <= NEVER_SOB:
            add(f, uid, "mesh", "sob.mesh", ",".join(parts)[:80], sz, "NA", 0, "", "never shown (proof in note)",
                "never placed by the original: name / definition id / name CRC32 occur in no disc file but its own "
                "definition, mesh and the relocation table, and not in DEFAULT.XBE (eafull r7 discscan, FIDELITY C333)")
            continue
        add(f, uid, "mesh", "sob.mesh", ",".join(parts)[:80] or uid, sz, "C" if hit else "D", 1,
            "" if hit else "L", ev2 or "parts named by no record, pak name or code literal",
            "smart-object mesh (world / brush model)" if hit else "smart-object mesh no record places")
        continue
    # --- definition blocks: field coverage by CRC
    if tn in DEF_TYPES:
        r = eadefs._parse(d, p + 16) if True else None
        if not r:
            r = eadefs._parse(d, p)
        if r:
            fields = list(r[2].keys())
            hitf = [h for h in fields if h in VOCAB]
            frac = round(len(hitf) / float(len(fields)), 3) if fields else 0
            k = "C" if frac >= 0.999 else ("P" if frac > 0 else "U")
            add(f, uid, "chunk", tn, "%08x" % cid, sz, k, 1, "" if k == "C" else "L",
                "field CRCs in code: %d of %d" % (len(hitf), len(fields)), "definition block (eadefs layout)", frac=frac)
            continue
    # [eaanim 2026-12-02, gap 3] an animation state graph, one row per graph: its decoded structure (eagraph.Graph.coverage:
    # header, state / transition tables, every reachable node's decoded fields) times the share of its states the
    # converter takes a clip from (P, frac = both), D when it takes none (player rigs: first-person arms and guns)
    if tn == "FileTypeAnimationGraph":
        import eagraph
        g_ = eagraph.Graph(d, p, sz, cid)
        cvb_, _sz = g_.coverage()
        st_ = [st for st in g_.states if st["tree"]]
        used_ = [st for st in st_ if any(c_ in clip_used for c_ in eagraph.clips_of(g_.node(st["tree"])))]
        m_ = re.search(rb"([ -~]{3,120}\.aso)", c0)
        gn_ = m_.group(1).decode().replace(chr(92), "/").split("/")[-1] if m_ else "%08x" % cid
        ev_ = anchor(r"def coverage|def core_poses|cover_reactions\(", T)
        if used_ and ev_:
            fr_ = round((cvb_ / float(sz)) * (len(used_) / float(len(st_))), 3)
            add(f, uid, "chunk", tn, "%08x" % cid, sz, "P", 1, "M", "A " + ev_,
                "%s: decoded %d of %d bytes (eagraph.coverage); the converter carries clips of %d of %d states" % (
                    gn_, cvb_, sz, len(used_), len(st_)), frac=fr_)
        else:
            add(f, uid, "chunk", tn, "%08x" % cid, sz, "D", 1, "M", "A " + ev_ if ev_ else "K",
                "%s: decoded %d of %d bytes (eagraph.coverage); no clip of it is converted (%s)" % (
                    gn_, cvb_, sz, "player rig: MOHAA view arms" if "Hands" in gn_ or gn_ in (
                        "MP40.aso", "PPSH.aso", "Gewehr.aso", "M1Bazooka.aso", "Stick.aso", "MG42.aso", "Spine.aso")
                    else "state graph not used on this level"))
        continue
    # [eafull r7] (EA FIDELITY C330 / C331) rig entry / exit definitions, per instance: {e4b5ae33 crc32 of a state name of the
    # rig's graph, 276d2c08 -> the RuntimeRigDefinitionType (id = crc32 of the rig name, its 6452bcfe = the graph)}
    if tn in ("RuntimeRigEntryDefinitionType", "RuntimeRigExitDefinitionType"):
        import eanav, eagraph  # noqa: E401
        if not RIGC:
            RIGC["st"] = {gid: {(zlib.crc32(nm_.encode()) & 0xffffffff): nm_ for _s, nm_, _c, _l in rows_ if nm_}
                          for gid, rows_ in eagraph.state_clips(d).items()}
            RIGC["g"] = {}
            for p_, cid_, typ_, sz_ in eanav.chunks(d):
                if typ_ == (zlib.crc32(b"RuntimeRigDefinitionType") & 0xffffffff):
                    g_ = eanav._tlv(d, p_).get(0x6452bcfe, (0, b""))[1]
                    RIGC["g"][cid_] = struct.unpack_from("<I", g_, 0)[0] if len(g_) >= 4 else None
            RIGC["nm"] = {zlib.crc32(x_) & 0xffffffff: x_.decode() for x_ in set(re.findall(rb"(?:amb_ics|RTR)_[A-Za-z0-9_]+", d))}
        f_ = eanav._tlv(d, p)
        st_ = struct.unpack("<I", f_[0xe4b5ae33][1][:4])[0] if 0xe4b5ae33 in f_ else None
        rd_ = struct.unpack_from("<I", f_[0x276d2c08][1], 0)[0] if 0x276d2c08 in f_ else None
        gid_ = RIGC["g"].get(rd_)
        sn_ = RIGC["st"].get(gid_, {}).get(st_, "%08x" % (st_ or 0))
        rn_ = RIGC["nm"].get(rd_, "%08x" % (rd_ or 0))
        kind_ = "entry" if "Entry" in tn else "exit"
        ev_ = anchor(r"RIG_IO_OUT", T)
        if rn_.startswith("amb_ics_") and ev_:
            k_, n_ = "C", "ICS scene %s %s %s: played through level.ea_rigIo (maps/coop_ea_1_11.scr ea_rig_in / ea_rig_out)" % (
                rn_, kind_, sn_)
        elif gid_ in (0x02bea96a, 0xae13bfa3):
            # [eafull r8] played: maps/coop_ea_1_11.scr ea_mmg_io (mount before the gun is his, dismount when it is vanished)
            k_, n_ = "C", "mounted gun %s %s: played (ea_mmg(p)_%s, maps/coop_ea_1_11.scr ea_mmg_io, C331)" % (
                kind_, sn_, "enter" if kind_ == "entry" else "exit")
        elif gid_ == 0x6c9b378b and sn_ in ("COVER_STAND_ENTER_CENTER", "COVER_STAND_ENTER_LEFT", "COVER_STAND_ENTER_RIGHT",
                                            "COVER_STAND_ENTER_STAND", "COVER_STAND_EXIT_CENTER", "COVER_STAND_EXIT_LEFT",
                                            "COVER_STAND_EXIT_RIGHT", "COVER_STAND_EXIT_STAND"):
            k_, n_ = "C", "cover point %s %s: anim/ea_cover.scr run-ins / stand entry / exits (C78b, C120, C169, C335)" % (kind_, sn_)
        elif gid_ == 0xcf90d793:
            k_, n_ = "C", "grenade reaction %s %s: anim/grenadekick.scr / grenadereturn.scr (C153, C167)" % (kind_, sn_)
        elif gid_ == 0x9ccf1b09:
            k_, n_ = "NA", "prone rig %s %s: the Prone graph is never started on the disc (neverclean prone proof)" % (kind_, sn_)
        elif gid_ == 0xec116c43:
            k_, n_ = "NA", ("melee rig entry %s: registered with the Melee rig, but the arrival's entry name (the NPC property "
                            "0x734b1c3e, default 0x6f4b9bee) is never this state's crc (C168 search proof)" % sn_)
        elif gid_ == 0x9930d76b:
            k_, n_ = "C", "base rig %s %s: the plain stand state = the soldier's own stand (no clip of its own)" % (kind_, sn_)
        else:
            k_, n_ = "D", "%s %s %s: decoded, not wired (cover CROUCH: no crouched arrival / leave in our cover path, C335)" % (rn_, kind_, sn_)
        add(f, uid, "chunk", tn, "%08x" % cid, sz, k_, 0 if k_ == "NA" else 1, "" if k_ in ("C", "NA") else "L",
            ("A " + ev_) if (ev_ and k_ == "C") else "K", n_)
        continue
    rule = RULES.get(tn) or RULES.get(hx)
    if rule:
        k, vis, imp, rx, note = rule
        ev = anchor(rx, T) if rx else ""
        if rx and not ev and k in ("C", "P"):
            k, note = "U", "RULE ANCHOR MISSING -> U: " + note
        add(f, uid, "chunk", tn, "%08x" % cid, sz, k, vis, imp if k != "C" else "", ("A " + ev) if ev else "K",
            note + (" [frac 0.5 = estimate, fields not enumerated]" if k == "P" else ""),
            frac=(0.5 if k == "P" else ""))
        continue
    # unidentified
    sig = [t.decode() for t in (b"\x7fELF", b"PBSP_HEADER", b"JO_", b"Locomotion", b"ERTS") if t in c0]
    add(f, uid, "chunk", tn, "%08x" % cid, sz, "U", 1, "L", "no anchor for %s" % hx,
        "unidentified chunk type (signatures: %s)" % (",".join(sig) or "none"))

json.dump(CACHE, open(CACHE_P, "w"))
# ---- [neverclean 2026-12-03, user-approved 2026-12-03] never-shown reclassification (common.reclass), with the proof
# computed from the disc here, not typed in. Precedent: UHM02 / BM37_20L (user 2026-12-02).
def _never_prone():
    """the prone-soldier graph's clips: (set of clip hashes, proof) or (set(), why not). Proof chain: a shared graph is
    started by its runtime-rig definition (class 0x5a854577, id = CRC32('RTR_' + graph stem); every started one -
    FixedFire, Melee, HitReactions, GrenadeReactions, CoverPoint - has its id as a DEFAULT.XBE immediate, the MMG ones a
    record ref, the ICS ones are CRC32 of a name an ICS record holds); Prone's RTR id must be in no XBE immediate, no
    record outside the two per-graph load blocks (b9557464 / 48b5ece1, which every graph has), and CRC32 of no disc
    string; the clips must be in no other graph, no other chunk but the clip bank index, and not in the XBE."""
    import eagraph, eachar  # noqa: E401
    xbe = D.read("DEFAULT.XBE")
    G_ = eagraph.graphs(d)
    pid = None
    for gid_, g_ in G_.items():
        m_ = re.search(rb"([ -~]{3,120}\.aso)", d[g_.p:g_.p + g_.size])
        if m_ and m_.group(1).decode().split("\\")[-1].lower() == "prone.aso":
            pid = gid_
    if pid is None:
        return set(), "no Prone.aso graph"
    rtr = zlib.crc32(b"RTR_Prone") & 0xffffffff
    ch_ = list(eachar._chunks(d))
    def owner(o):
        for p_, c_, t_, z_ in ch_:
            if p_ <= o < p_ + z_:
                return t_, c_
        return None, None
    pk = struct.pack("<I", rtr)
    if pk in xbe:
        return set(), "RTR_Prone id is an XBE immediate"
    wr = [owner(m_.start()) for m_ in re.finditer(re.escape(pk), d)]
    if any(t_ not in (0x5a854577, 0xb9557464, 0x48b5ece1) for t_, c_ in wr):
        return set(), "RTR_Prone referenced by a record"
    gref = [owner(m_.start()) for m_ in re.finditer(re.escape(struct.pack("<I", pid)), d)]
    if any(not (t_ == 0x5a854577 and c_ == rtr) for t_, c_ in gref if c_ != pid):
        return set(), "Prone graph id referenced outside its RTR definition"
    for b_ in (d, xbe):
        for m_ in re.finditer(rb"[ -~]{4,}", b_):
            v_ = m_.group()
            if b"rtr_prone" in v_.lower():
                return set(), "an RTR_Prone string exists"
    uses = {}
    for gid_, g_ in G_.items():
        for st_ in g_.states:
            for c_ in eagraph.clips_of(g_.node(st_["tree"])):
                uses.setdefault(c_, set()).add(gid_)
    only = set()
    for c_, gs_ in uses.items():
        if gs_ != {pid}:
            continue
        k_ = struct.pack("<I", c_)
        if k_ in xbe:
            continue
        locs = {owner(m_.start())[0] for m_ in re.finditer(re.escape(k_), d)}
        if locs <= {0x4f888d9c, 0x7c5686d5}:      # its own graph + the clip bank index
            only.add(c_)
    return only, ("clip of Prone.aso (graph %08x) only; its runtime-rig definition RTR_Prone (%08x) is in no DEFAULT.XBE "
                  "immediate (the started graphs' are), no record but the per-graph load blocks, no disc string; the clip "
                  "is in no other graph, chunk or XBE immediate (no 1_11 archetype runs the prone graph)" % (pid, rtr))


PRONE, PRONE_WHY = _never_prone()
print("neverclean prone clips", len(PRONE), PRONE_WHY[:80])
_conv_models = {r["uid"] for r in rows if r["type"].startswith("model.") and r["cls"] == "C"}


def _lod(r):
    if not (r["type"].startswith("model.") and r["cls"] == "D"):
        return None
    m_ = re.fullmatch(r"(Body_[A-Za-z0-9]+)_LOD([2-9])", r["uid"])
    if not m_:
        return None
    hi = [u for u in _conv_models if re.search(r"\b%s_LOD[01]\b" % m_.group(1), u)]
    return ("LOD%s of %s, whose %s is converted (the same body at full detail); the original swaps to it only by "
            "distance, MOHAA has no LOD switch" % (m_.group(2), m_.group(1), hi[0])) if hi else None


# [trace101 2026-12-04, EA FIDELITY C126 (a)] English lines whose voice the level HAS (an Audio.ubr event whose crc is
# CRC32 of the line's STRINGS key) but that nothing on the disc ever sends: the event crc is in no record word, gag
# step, ICS cue table or dialogue trigger of ANY level's LEVEL_A.STR (they all hold the event crc itself), and is no
# immediate in DEFAULT.XBE. Checked here against the disc, not listed by hand: a line a later decode finds a sender for
# drops out of the rule on its own. C126 (b) / (c) / (d) (no event at all, front-end lines, CSA prompts) are not touched.
_NS_UBR = set(eadiscsfx.ubr_events(D.read(LD + "SOUND/AUDIO.UBR")))
_NS_LVL = [D.read(p) for p in D.index if p.upper().endswith("/LEVEL_A.STR")]
_NS_XBE = D.read("DEFAULT.XBE")


def _never_sent_line(r):
    if r["type"] != "string.en" or r["cls"] != "D" or os.environ.get("EA_NEVER_SENT_LINES") == "0":
        return None
    c = zlib.crc32(r["uid"].encode("latin-1")) & 0xffffffff
    if c not in _NS_UBR:
        return None
    k = struct.pack("<I", c)
    if any(k in d for d in _NS_LVL) or k in _NS_XBE:
        return None
    return ("the line's voice event %08x (CRC32 of its key) is in this level's Audio.ubr, but no sender exists on the "
            "disc: the crc is in none of the %d LEVEL_A.STR files (records, gag steps, ICS cue tables, dialogue triggers "
            "all carry the event crc) and is no DEFAULT.XBE immediate - a cut / unused line (EA FIDELITY C126 (a))"
            % (c, len(_NS_LVL)))


# [eafull 2026-12-05] a 1_11 bank sample whose decoded PCM is identical (sha1 over the vgmstream frames) to a sample of
# ANOTHER level that the guns pak plays (eaguns layer tables: a gun built from its best copy on that level, e.g. the player
# MP40 from 1_1): the same sound reaches the game through that take. Computed here from the disc, cached by bank sha1.
def _gun_refs_other(o, out):
    if isinstance(o, tuple) and len(o) == 2 and isinstance(o[0], str) and isinstance(o[1], list):
        for pull in o[1]:
            for it in (pull if isinstance(pull, list) else []):
                if isinstance(it, tuple) and it and isinstance(it[0], int) and o[0] != LV:
                    out.add((o[0], it[0] + 1))
    elif isinstance(o, dict):
        for v in o.values():
            _gun_refs_other(v, out)
    elif isinstance(o, (list, tuple)):
        for v in o:
            _gun_refs_other(v, out)


_DUP_REFS = set()
for _v in list(vars(eaguns).values()):
    if isinstance(_v, dict):
        _gun_refs_other(_v, _DUP_REFS)
_DUP_TMP = tempfile.mkdtemp(prefix="eadup_")
_DUP_BANK = {}


def _pcm_sha(level, sub):
    path = "DATA/1/%s/SOUND/SCR.ABK" % level
    if path not in D.index:
        return None
    raw = D.read(path)
    key = "pcm|%s|%s|%d" % (path, hashlib.sha1(raw).hexdigest()[:16], sub)
    if key in CACHE:
        return CACHE[key]
    if level not in _DUP_BANK:
        _DUP_BANK[level] = os.path.join(_DUP_TMP, "scr_%s.abk" % level)
        open(_DUP_BANK[level], "wb").write(raw)
    o = os.path.join(_DUP_TMP, "%s_%d.wav" % (level, sub))
    subprocess.run([VGM, "-s", str(sub), "-o", o, _DUP_BANK[level]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    h = None
    if os.path.exists(o):
        import wave
        w = wave.open(o)
        h = hashlib.sha1(w.readframes(w.getnframes())).hexdigest()
        w.close()
    CACHE[key] = h
    return h


_DUP_IDX = None


def _dup_sample(r):
    global _DUP_IDX
    if r["type"] != "bank.sample" or r["cls"] != "D" or not r["uid"].startswith("SCR.ABK:"):
        return None
    if _DUP_IDX is None:
        _DUP_IDX = {}
        for l_, s_ in sorted(_DUP_REFS):
            h_ = _pcm_sha(l_, s_)
            if h_:
                _DUP_IDX.setdefault(h_, "%s SCR.ABK:%d" % (l_, s_))
    h = _pcm_sha(LV, int(r["uid"].split(":")[1]))
    if h and h in _DUP_IDX:
        return ("decoded PCM identical (sha1 %s) to %s, which the guns pak plays (eaguns layer tables: the gun is built "
                "from that level's copy): the same take reaches the game" % (h[:12], _DUP_IDX[h]))
    return None


# [eafull 2026-12-05, user-approved 2026-12-05 'Yes covered', EA FIDELITY C302] a one- to three-frame POSE clip (<= 0.1 s:
# the graph's rig entry / exit holds, ICS enter poses, fire-start holds) whose pose is the first or last frame of a clip
# the converter DOES write, from the same graph: the max joint rotation difference (all joints but the root, quaternion
# angle) under POSE_TOL degrees. That pose is on screen as that frame. EA_DUP_POSE=0 = rule off.
POSE_TOL = 1.0
_PD = None


def _dup_pose(r):
    global _PD
    if r["type"] != "anim.clip" or r["cls"] != "D" or os.environ.get("EA_DUP_POSE", "1") == "0":
        return None
    import math
    import eaanim
    import eagraph
    if _PD is None:
        B_ = eaanim.Bank(d)
        gof = {}
        for gid_, g_ in eagraph.graphs(d).items():
            for st_ in g_.states:
                if st_["tree"]:
                    for c_ in eagraph.clips_of(g_.node(st_["tree"])):
                        gof.setdefault(c_, gid_)
        conv = {int(x["uid"], 16) for x in rows if x["type"] == "anim.clip" and x["cls"] == "C"}
        roots = {eaanim.eahash(n) for n in ("character_root", "JO_root", "root", "JO_character_root")}
        ends = {}

        def pz(h, t):
            c_ = B_.clip(h)
            return B_.sample(c_, min(max(0.0, t), c_["duration"])), c_["duration"]

        def ang(a, b):
            dot = abs(sum(x * y for x, y in zip(a, b)))
            n_ = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b)) or 1.0
            return math.degrees(2 * math.acos(min(1.0, dot / n_)))
        _PD = (B_, gof, conv, roots, ends, pz, ang)
    B_, gof, conv, roots, ends, pz, ang = _PD
    h = int(r["uid"], 16)
    if h not in gof:
        return None
    p0, dur = pz(h, 0.0)
    if dur > 0.1:
        return None
    best = (999.0, None)
    for v in conv:
        if gof.get(v) != gof[h]:
            continue
        if v not in ends:
            a_, dv = pz(v, 0.0)
            ends[v] = (a_, pz(v, dv)[0])
        for which, q in zip(("first", "last"), ends[v]):
            js = [j for j in p0 if j in q and j not in roots]
            if len(js) < 10:
                continue
            m_ = max(ang(p0[j][0], q[j][0]) for j in js)
            if m_ < best[0]:
                best = (m_, "%08x %s" % (v, which))
    if best[0] <= POSE_TOL:
        return ("%.2f s pose clip: its pose is the %s frame of the converted clip %s of the same graph %08x (max joint "
                "rotation difference %.2f deg over every joint but the root, tolerance %.1f): that pose is on screen as "
                "that frame" % (dur, best[1].split()[1], best[1].split()[0], gof[h], best[0], POSE_TOL))
    return None


NEVERCLEAN = common.reclass(rows, [
    ("duplicate_pose", _dup_pose),
    ("duplicate_take", _dup_sample),
    ("never_sent_line", _never_sent_line),
    ("duplicate_take", lambda r: r["note"] if r["type"] == "ast.stream" and r["cls"] == "NA" and
     r["evidence"] == "byte-identical copy" else None),
    ("never_played", lambda r: r["note"] if r["type"] == "ast.stream" and r["cls"] == "NA" and
     r["evidence"] == "never played by the original" else None),
    ("never_played", lambda r: PRONE_WHY if r["type"] == "anim.clip" and r["cls"] == "D" and
     int(r["uid"], 16) in PRONE else None),
    ("lod", _lod),
])
# rows earlier rounds already proved never played (cls NA, visible 0, proof in the note): reason column only
for r in rows:
    if r["cls"] == "NA" and str(r["visible"]) == "0" and not r.get("reason") and \
            str(r["evidence"]).startswith("never played"):
        r["reason"] = "never_played: " + r["note"]
print("neverclean", NEVERCLEAN)
# ---- partition check
tot = collections.Counter()
for r in rows:
    tot[r["file"]] += int(r["bytes"])
for fpath in FILES + SHARED:
    assert tot[fpath] == D.index[fpath][0], (fpath, tot[fpath], D.index[fpath][0])
json.dump(CACHE, open(CACHE_P, "w"))
common.write_tsv(os.path.join(HERE, "units_ea_1_11.tsv"), rows)
print(len(rows), "rows;", sum(tot.values()), "bytes")
