"""Instrumented Frontline conversion (decode audit, LOCAL only): runs the CURRENT converter from
C:\\mohaa-coop-dev\\docs\\tools\\frontline read-only and logs what it actually uses -> trace_fl_<level>.json:
  files    disc paths read (flcore.Disc.read / viv_members)
  members  level.viv / comp.viv members looked up (Level.files / Level.comp item access; iteration is not counted)
  tex      textures decoded: (container member, SHPX offset) via Level._tex_from
  meshes   Level.mesh(name) calls -> number of draws returned
  vgm      every vgmstream call: source (matched by sha1 to a disc file / BNKl tail / SCHl stream), subsong, rc
  clips    flanim.Emt clips sampled (frames / pose)
  recwords .bpd records whose words were read (flscene.words), by record index
  guns     the same, for flguns.build_files (the Frontline guns pak; upscale off)
usage: python -I -B fl_trace.py <level> [--guns]   (~4 min per level; take heavy.lock + screen_slot first)"""
import collections
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time

LEVEL = sys.argv[1]
GUNS = "--guns" in sys.argv
sys.path.insert(0, os.environ.get("HZM_DEV_ROOT", r"C:\mohaa-coop-dev") + r"\docs\tools\frontline")
sys.path.append(r"C:\Users\curry\AppData\Roaming\Python\Python314\site-packages")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(1, HERE)
import common  # noqa: E402
import flcore  # noqa: E402
import flaudio  # noqa: E402
import flanim  # noqa: E402
import flscene  # noqa: E402

T = {"files": collections.Counter(), "members": collections.Counter(), "tex": collections.Counter(),
     "meshes": {}, "vgm": [], "clips": collections.Counter(), "recwords": collections.Counter(),
     "wordidx": {}, "wordscan": collections.Counter()}
SHA = {}
_real_read = flcore.Disc.read


def _sha_index(path, b):
    SHA.setdefault(hashlib.sha1(b).hexdigest(), (path, "file", 0))
    o = b.find(b"BNKl")
    if o >= 0:
        SHA.setdefault(hashlib.sha1(b[o:]).hexdigest(), (path, "BNKl", o))
    if path.upper().endswith((".AST", ".MUS")):
        p = 0
        segs = flaudio.split_schl(b)
        for k, s in enumerate(segs):
            p2 = b.find(s[:64], p)
            SHA.setdefault(hashlib.sha1(s).hexdigest(), (path, "SCHl", p2))
            if p2 >= 0:
                p = p2 + 1


def _read(self, path):
    b = _real_read(self, path)
    if path.upper() not in T["files"]:
        try:
            _sha_index(path.upper(), b)
        except Exception:
            pass
    T["files"][path.upper()] += 1
    return b


flcore.Disc.read = _read


class TrackDict(dict):
    tag = ""

    def __getitem__(self, k):
        T["members"][self.tag + k] += 1
        return dict.__getitem__(self, k)

    def get(self, k, d=None):
        if dict.__contains__(self, k):
            T["members"][self.tag + k] += 1
        return dict.get(self, k, d)


def _td(d, tag):
    t = TrackDict(d)
    t.tag = tag
    return t


_real_init = flcore.Level.__init__


def _linit(self, disc, level):
    _real_init(self, disc, level)
    self.files = _td(self.files, level + "/level.viv:")
    self.comp = _td(self.comp, level + "/comp.viv:")


flcore.Level.__init__ = _linit
_real_tex = flcore.Level._tex_from


def _tex(self, chunk_name, buf, rec):
    if rec[28]:
        T["tex"]["%s/%s@%x" % (self.level, chunk_name, rec[28])] += 1
    return _real_tex(self, chunk_name, buf, rec)


flcore.Level._tex_from = _tex
_real_mesh = flcore.Level.mesh


def _mesh(self, name):
    r = _real_mesh(self, name)
    T["meshes"]["%s/%s" % (self.level, name)] = len(r)
    return r


flcore.Level.mesh = _mesh
for fn in ("frames", "pose", "clip_info", "events"):
    if hasattr(flanim.Emt, fn):
        _r = getattr(flanim.Emt, fn)

        def _w(self, ci, *a, _r=_r, _fn=fn, **k):
            T["clips"]["%s:%d" % (_fn, ci)] += 1
            return _r(self, ci, *a, **k)
        setattr(flanim.Emt, fn, _w)
import fllip  # noqa: E402
_real_lip = fllip.lip_frames


def _lip(E, aid, _r=_real_lip):
    """[lipsync] a class-1010 lip clip the converter decoded (credited as its clip index, like flanim's clips)"""
    r = _r(E, aid)
    a_ = E.anims.get(aid)
    if r and a_ and a_["variants"]:
        T["clips"]["lip:%d" % a_["variants"][0][0]] += 1
    return r


fllip.lip_frames = _lip
_real_words = flscene.words


class TrackW(tuple):
    """the record's words; logs every index read (slices log each covered index)"""
    __slots__ = ()

    def __getitem__(self, k):
        r = _WREC.get(id(self))
        if r is not None:
            if isinstance(k, slice):
                js = range(*k.indices(len(self)))
                if len(js) > 8:            # an open slice that is then searched: a scan, not a per-word read
                    T["wordscan"][r] += 1
                else:
                    T["wordidx"].setdefault(r, set()).update(js)
            else:
                T["wordidx"].setdefault(r, set()).add(k if k >= 0 else len(self) + k)
        return tuple.__getitem__(self, k)

    def __iter__(self):
        r = _WREC.get(id(self))
        if r is not None:
            T["wordscan"][r] += 1      # a whole-record scan (ids(), message search): not credited per word
        return tuple.__iter__(self)


_WREC, _KEEP = {}, []


def _words(e):
    T["recwords"][e.get("i", -1)] += 1
    w = TrackW(_real_words(e))
    _WREC[id(w)] = e.get("i", -1)
    _KEEP.append(w)
    return w


flscene.words = _words
_real_run = subprocess.run


def _run(args, *a, **k):
    r = _real_run(args, *a, **k)
    try:
        if isinstance(args, (list, tuple)) and args and "vgmstream" in str(args[0]).lower():
            sub = int(args[args.index("-s") + 1]) if "-s" in args else None
            src = args[-1]
            h = hashlib.sha1(open(src, "rb").read()).hexdigest() if os.path.exists(src) else None
            T["vgm"].append({"src": SHA.get(h, ("?", "?%d" % os.path.getsize(src) if h else "?", 0)), "sub": sub,
                             "rc": r.returncode})
    except Exception as e:
        T["vgm"].append({"err": str(e)})
    return r


subprocess.run = _run
import flconvert  # noqa: E402
# modules that did `from flscene import words` keep the old binding: rebind it where present
for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith("fl") and getattr(m, "words", None) is _real_words:
        m.words = _words

GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
VGM = r"H:\hzm_work\frontline_tools\hzmconv_release\dist\hzmconv\tools\vgmstream\vgmstream-cli.exe"
out = os.path.join(HERE, "trace", "zzzz_coop_fl_%s.pk3" % LEVEL)
os.makedirs(os.path.dirname(out), exist_ok=True)
t = time.time()
err = None
try:
    flconvert.convert(common.FL_ISO, LEVEL, out, mirror=False, vgm=VGM, mohaa_base=GOG, report=out + ".json")
except Exception:
    import traceback
    err = traceback.format_exc()
res = {"level": LEVEL, "seconds": round(time.time() - t), "error": err}
T["wordidx"] = {k: sorted(v) for k, v in T["wordidx"].items()}
res.update({k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in T.items()})
if GUNS:
    T2 = {k: (collections.Counter() if isinstance(v, collections.Counter) else type(v)()) for k, v in T.items()}
    T.clear()
    T.update(T2)
    import flguns
    gerr = None
    try:
        files, _rep = flguns.build_files(common.FL_ISO, tempfile.mkdtemp(prefix="flg_"), GOG,
                                         opts={"upscale": False, "vgm": VGM})
        gnames = sorted(files)
    except Exception:
        import traceback
        gerr, gnames = traceback.format_exc(), []
    res["guns"] = {"error": gerr, "names": gnames}
    res["guns"].update({k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in T.items()})
json.dump(res, open(os.path.join(HERE, "trace_fl_%s.json" % LEVEL), "w"), indent=0, default=list)
print("TRACED", LEVEL, res["seconds"], "s", "error" if err else "ok", len(res["vgm"]), "vgm calls")
