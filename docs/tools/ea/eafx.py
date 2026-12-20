"""European Assault particle systems -> MOHAA emitters, built on the player's PC from their own disc.

The level stream carries one property bag per particle system (class ProcParticleType) and one sprite sheet
per texture; the object DB says which systems make up each effects package (Action_CreateParticle) and where
the packages stand (EffectsPackage, placed by eavm). This module turns every package the level uses into
emitter .tik files, a sprite shader file and the sprite images, all written into the converted pak.

What the stock emitter can say is said with stock commands (emit box, velocity ranges, acceleration, life,
rate, size range and end scale, roll and spin, additive or blended sprites, sheet animation). What it cannot
(start and end colour ranges, the alpha curve, velocity and acceleration end ratios, distance and height
fades, preroll, bursts) rides on the engine's "convfx" emitter command, which only acts on converted maps;
an engine without it ignores the command and still shows the stock part.

Our reading of the numbers (not documented anywhere; from the values themselves):
  metres, Z up; EmitRate particles every EmitDelay ticks of 1/30 s; lifetimes in seconds; colours and
  alpha 0..255 with 128 = 1.0; angles in radians, spin in radians per second; sizes are full width/height.
Not carried over: a different end scale for width and height (their mean is used), DepthBias, noise
diffusion, trails, FogMultiplier.

Nothing here is stored in the repository except this code: every output is derived at convert time.
"""
import math
import os
import re
import struct
import zlib

import shpx

T_PARTICLE = 0x472c4c34
T_TEXTURE = 0x1c1d93ac
TICK = 30.0
# [ea-scenes] a system with a limited life counts its EmitDelay in 60 Hz ticks: the bridge blast's spark system (4 a tick,
# 0.479 s) shows 94 sparks at once in the original with part of the blast out of view; 30 Hz makes 57 in all. The
# always-on fires and smokes keep the 30 they were matched to footage with
TICK_SHOT = 60.0
ONE_SHOT_S = 0.1         # a system that emits for no longer is one burst; anything longer runs for its own time
SIZE_K = float(__import__("os").environ.get("EA_FX_SIZEK", "2.0"))   # stored sizes are half extents
BURST_ON = 0.25          # seconds the script keeps a one-burst part switched on
BURST_MAX = 160
# [0.7.67] the original's flame sheet and fire glow (the texture ids of every 1_11 fire system, smoke&fire PLAN 6c):
# their additive sprite shaders carry qer_hzmFireMask, so the smokefire-eng renderer keeps them out of OUR bloom and
# FXAA (the halo and smear that softened the original's crisp tongues, bug-11705). Engine-difference compensation, not
# a change of the original's numbers; an engine without the mask skips qer* lines. EA_FX_FIREMASK=0 = old.
FIRE_MASK_TEX = (0x285a1ff7, 0xb21c49a2)


def _k(name):
    return zlib.crc32(name.encode()) & 0xffffffff


K_FILE = 0x654f240d
K_TEX = 0x81728b86
K_ACC = (0x36356113, 0x41325185, 0xd83b003f)
# [ea-scenes] the original draws these sparks stretched along their flight (flag, factor); our sprites cannot, so the round
# spark is given the stretched one's area: 57 px against 10-14 px, scaled to the same view (bridge blast, film10 / xemu)
K_STRETCH = (0x5081a8fe, 0xdee8da06)
SPARK_K = 1.7
K_SPIN = (0x8edb31ba, 0xcbd97238)


def _chunks(d):
    n = struct.unpack_from("<I", d, 0x14)[0]
    p = 0x18 + 8 * n
    while p + 16 <= len(d):
        cid, typ, sz, _x = struct.unpack_from("<4I", d, p)
        if sz < 16:
            break
        yield p, cid, typ, sz
        p += sz


def _bag(b):
    cnt = struct.unpack_from("<I", b, 0x10)[0]
    o, out = 0x14, {}
    for _ in range(cnt):
        if o + 12 > len(b):
            break
        k, t, n = struct.unpack_from("<3I", b, o)
        v = b[o + 12:o + 12 + n]
        if t == 1 and n == 4:
            out[k] = struct.unpack("<f", v)[0]
        elif t == 0 and n == 4:
            out[k] = struct.unpack("<i", v)[0]
        elif t == 2:
            out[k] = v.split(b"\0")[0].decode("latin-1")
        else:
            out[k] = tuple(struct.unpack("<%dI" % (n // 4), v[:n & ~3]))
        o += 12 + ((n + 3) & ~3)
    return out


def _base(path):
    return re.split(r"[\\/]", path)[-1].rsplit(".", 1)[0].lower()


class Def:
    def __init__(self, bag):
        self.b = bag
        self.name = _base(bag.get(K_FILE, "") or "")

    def g(self, name, dflt=0.0):
        v = self.b.get(name if isinstance(name, int) else _k(name), dflt)
        return dflt if isinstance(v, (tuple, str)) else v

    def tex(self):
        v = self.b.get(K_TEX)
        return v[0] if isinstance(v, tuple) and v else None


def parse(stream):
    """-> ({def name: Def}, {texture chunk id: (offset, size)})"""
    defs, tex = {}, {}
    for p, cid, typ, sz in _chunks(stream):
        if typ == T_PARTICLE:
            try:
                d = Def(_bag(stream[p:p + sz]))
            except struct.error:
                continue
            if d.name:
                defs.setdefault(d.name, d)
        elif typ == T_TEXTURE:
            tex[cid] = (p, sz)
    return defs, tex


def packages(db):
    """{package (lower-case .xpd base name): [def name, ...] in package order}"""
    out = {}
    for r in db.of("Action_CreateParticle"):
        pkg, xdd = r.s(16), r.s(17)
        if not pkg or not xdd:
            continue
        pkg = _base(pkg).replace("ru1s_", "rus1_")       # two records of one package carry a transposed name
        out.setdefault(pkg, []).append((r.u(15) or 0, _base(xdd)))
    return {k: [n for _i, n in sorted(v)] for k, v in out.items()}


def _halo(txt, i, h):
    """a copy of emitter block e<i> as e<i>h: sizes x h['scale'], alpha x h['alpha'], rate x h['rate']"""
    t = txt.replace("originemitter e%d\n" % i, "originemitter e%dh\n" % i, 1)

    def mul(key, k, cap=None):
        def f(m):
            v = float(m.group(2)) * k
            return m.group(1) + _f(min(cap, v) if cap else v)
        return re.sub(r"(\t%s )([-0-9.]+)" % key, f, t)
    for key, k, cap in (("scalemin", float(h.get("scale", 3.0)), None), ("scalemax", float(h.get("scale", 3.0)), None),
                        ("alpha", float(h.get("alpha", 0.4)), 1.0), ("spawnrate", float(h.get("rate", 0.5)), None)):
        t = mul(key, k, cap)
    # the convfx alpha curve carries the per-particle alpha on converted maps: scale its three levels as well
    def fa(m):
        v = [float(x) for x in m.group(1).split()]
        ka = float(h.get("alpha", 0.4))
        return "convfx alpha " + " ".join(_f(min(1.0, x * ka)) for x in v[:3]) + " " + " ".join(_f(x) for x in v[3:])
    t = re.sub(r"convfx alpha ([-0-9. ]+)", fa, t)
    return t


def fire_look(t, rate=1.0, vup=1.0, pulse=0.0, fin=1.0, lump=1.0):
    """[0.7.66] engine-difference compensation for a converted flame system, so the ORIGINAL's look comes back in our
    engine (FIDELITY: the target is the xemu footage). Measured on the 1_11 gable (smoke&fire PLAN 6c rounds 14-21):
    our engine draws ~1/3 of the live tongue area from the same numbers (rate), its tongues peak only as they die
    (fin = the fade-in share), they hug the rafter instead of rising off it (vup = world-up launch, smokefire-eng draws
    the launch in world axes under `convfx entityaxis`) and the fire is steady where the original breathes at ~0.75 Hz
    (pulse = smokefire-eng `convfx pulse`; an engine without it ignores the line). lump = fewer, bigger bursts."""
    if rate != 1.0:
        t = re.sub(r"spawnrate (\S+)", lambda m: "spawnrate " + _f(float(m.group(1)) * rate), t)
    if lump != 1.0 or rate != 1.0:
        t = re.sub(r"convfx emit (\S+) (\d+)", lambda m: "convfx emit %s %d" % (
            _f(float(m.group(1)) * rate / lump), max(1, int(round(int(m.group(2)) * lump)))), t)
    if vup != 1.0:
        def fv(m):
            lo, w = float(m.group(2)), float(m.group(3))
            return m.group(1) + _rng(lo * vup, (lo + w) * vup)
        t = re.sub(r"(randvelaxis \S+ (?:range \S+ \S+|\S+) )range (\S+) (\S+)", fv, t)
    if fin != 1.0:
        def fa(m):
            p = [float(x) for x in m.group(1).split()]
            p[3] *= fin
            return "convfx alpha " + " ".join(_f(x) for x in p)
        t = re.sub(r"convfx alpha ([-0-9. ]+)", fa, t)
        t = re.sub(r"(\n\s*fadein )(\S+)", lambda m: m.group(1) + _f(float(m.group(2)) * fin), t)
    if pulse > 0:
        line = "\t\t\tconvfx pulse 0.75 %s\n" % _f(pulse)
        # each emitter block ends "\t\t)": the pulse goes in as its last line
        t = re.sub(r"(\n)(\t\t\)\n)", lambda m: m.group(1) + line + m.group(2), t)
    return t


def _fire_tune(level, low, dn):
    """(size, colour gain, alpha gain) for a flame system of a village fire package, from ea_levels.json "fire_tune"
    {"match": [package name parts], "system": part of the system name, "size", "gain", "alpha_gain"}; None otherwise.
    The original's roof fires (ref_xemu atmo roof_fires2 / corners_before, from disc (-11, 53)) are tall, bright open
    flames standing well above the rooflines; converted 1:1 they came out as thin licks on the timbers."""
    import json, os
    try:
        ft = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ea_levels.json"))).get(level, {}).get("fire_tune")
    except (OSError, ValueError):
        ft = None
    if not ft or os.environ.get("EA_NO_FIRETUNE"):
        return None
    if not any(m in low for m in ft.get("match", ())) or ft.get("system", "flame") not in dn.lower():
        return None
    # [0.7.32] "per": {package name part: size multiplier} on top of the common size, for one package the emulator
    # frames show larger than the rest (1_11: StrawRoofFireD_01, the corners_before gable fire)
    size = float(ft.get("size", 1.0))
    for k, m in (ft.get("per") or {}).items():
        if k in low:
            size *= float(m)
    # [0.7.66] engine-difference compensation (fire_look): rate / vup / pulse / fin / lump, 1 / 0 = none
    look = {k: float(ft[k]) for k in ("rate", "vup", "pulse", "fin", "lump") if k in ft}
    if not any(m in low for m in ft.get("look_match", ft.get("match", ()))):
        look = {}       # only the packages the compensation was measured on (1_11: RoofFire_01..03, the gable)
    return (size, float(ft.get("gain", 1.0)), float(ft.get("alpha_gain", 1.0)), look)


class _Scaled:
    """the level transform with its unit scale times k (a pulled-in distant package keeps its size on screen)"""
    def __init__(self, X, k):
        self.s, self.m = X.s * k, X.m


def _distant_pull(db, X, level):
    """{package name (lower): (k, offset in the placement's axes, colour gain)} for the distant fire and glow
    packages. The original draws its effects in a pass of their own with fog off; ours sit beyond the far plane
    and are clipped. With ea_levels.json "distant_fx_pull" approved (or EA_DISTPULL=1), each one is drawn on the
    line from the nearest place the AI and players use (spawn, objective, trigger, player start) out to it, at
    `dist` units from that place, everything scaled by the same factor so it covers the same part of the view."""
    import json, os
    try:
        spec = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ea_levels.json"))).get(level, {})
    except (OSError, ValueError):
        spec = {}
    dp = spec.get("distant_fx_pull")
    if not dp or not (dp.get("approved") or os.environ.get("EA_DISTPULL")):
        return {}
    anch = [X(r.pos) for r in db.recs if r.cls in ("NPCSpawnPoint", "SquadObjective_New", "BasicTrigger", "Player",
                                                   "ICSPoint", "MMGPoint") and r.pos != (0.0, 0.0, 0.0)]
    if not anch:
        return {}
    D = float(dp.get("dist", 2400.0))
    out = {}
    for r in db.of("EffectsPackage"):
        xp = [t for _k, t in r.strings() if t.lower().endswith(".xpd")]
        if not xp or "distant" not in xp[0].lower() or r.pos == (0.0, 0.0, 0.0):
            continue
        low = _base(xp[0]).lower()
        P = X(r.pos)
        # with an "eye" (the vantage the original's horizon frames are taken from) every distant package is placed from
        # there, behind the pulled-in skyline (flconvert skyline_pull uses the same eye); else from the nearest AI place
        A = tuple(dp["eye"]) if dp.get("eye") else min(anch, key=lambda a: (a[0] - P[0]) ** 2 + (a[1] - P[1]) ** 2)
        d = math.sqrt((A[0] - P[0]) ** 2 + (A[1] - P[1]) ** 2 + (A[2] - P[2]) ** 2)
        # glow_dist: the horizon glow drawn in front of the pulled skyline (whose near cards reach ~3,000u), so the
        # band lights the haze over the ruins instead of hiding behind them (trial 2026-11-15: no band at 4,300u)
        D_ = float(dp.get("glow_dist", D)) if "glow" in low else D
        if d <= D_ or low in out:
            continue
        k = D_ / d
        W = tuple((A[i] + (P[i] - A[i]) * k) - P[i] for i in range(3))       # world shift, our units
        f0, l0, u0 = r.rot[0:3], r.rot[3:6], r.rot[6:9]
        fw = (f0[0], f0[1] * X.m, f0[2]); lw = (l0[0], l0[1] * X.m, l0[2]); uw = (u0[0], u0[1] * X.m, u0[2])
        off = tuple(sum(W[i] * ax[i] for i in range(3)) for ax in (fw, lw, uw))
        out[low] = (k, off, float(dp.get("gain", 1.0)), float(dp.get("alpha_gain", 1.0)), dp.get("halo"))
    return out


def mist_key(stream, X, level):
    """the engine's hzm_mist worldspawn value ("x0 y0 x1 y1 zcore ztop density edge r g b") from the level's always-on
    low mist package (a package whose name holds 'fog', placed with no group: on from the start - Dying Breath's
    creek, RUS1_Fog_02). The box is the package's own emit volume around its placement, grown by the cards' half
    width; the layer is dense at the placement height and thins to nothing at the top of its cards; the colour is
    the cards' own start colour. Density and a colour gain come from ea_levels.json "mist" (user-approved
    2026-11-13: the same layout as the original's mist cards, drawn by the engine as height mist - no hard lines at
    walls, no popping, no cards seen edge-on, no mist indoors). None when the level has none or "mist" is off."""
    import json, os
    import eadb, eavm
    try:
        spec = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ea_levels.json"))).get(level, {})
    except (OSError, ValueError):
        spec = {}
    ms = spec.get("mist")
    if not ms or not ms.get("enabled", True) or os.environ.get("EA_NO_MIST"):
        return None
    db = eadb.DB(stream)
    defs, _tex = parse(stream)
    pk = packages(db)
    best = None
    for r in db.of("EffectsPackage"):
        xp = [t for _k, t in r.strings() if t.lower().endswith(".xpd")]
        if not xp or "fog" not in xp[0].lower() or r.pos == (0.0, 0.0, 0.0):
            continue
        if [x for k, v in eavm.lists(r, 15) if k == "g" for x in v]:
            continue                                    # switched on by the mission: not the standing mist
        ds = [defs[n] for n in pk.get(_base(xp[0]).lower(), ()) if n in defs]
        if not ds:
            continue
        u, m = X.s, X.m
        P = X(r.pos)
        xs = [v * u for d in ds for v in (d.g("LocMinX", 0.0), d.g("LocMaxX", 0.0))]
        ys = sorted(v * u * m for d in ds for v in (d.g("LocMinY", 0.0), d.g("LocMaxY", 0.0)))
        zt = max(d.g("LocMaxZ", 0.0) + abs(d.g("SizeMaxHeight", 1.0)) for d in ds) * u
        edge = max(abs(d.g("SizeMaxWidth", 1.0)) for d in ds) * u
        area = (max(xs) - min(xs)) * (ys[-1] - ys[0])
        c = [sum(_c(d.g("ColorStart" + k, 128)) for d in ds) / len(ds) for k in "RGB"]
        if best is None or area > best[0]:
            best = (area, P[0] + min(xs), P[1] + ys[0], P[0] + max(xs), P[1] + ys[-1], P[2], P[2] + zt, edge, c)
    if best is None:
        return None
    _a, x0, y0, x1, y1, zc, ztop, edge, c = best
    g = float(ms.get("gain", 1.0))
    # desat: pulled toward the cards' own grey (the user remembers the mist as white against the blue night)
    dsat = float(ms.get("desat", 0.0))
    gy = sum(c) / 3.0
    c = [v * (1.0 - dsat) + gy * dsat for v in c]
    # tint: per-channel multiplier (the original's creek band reads 59:73:89, bluer than the cards' start colour)
    c = [v * float(t) for v, t in zip(c, ms.get("tint", (1.0, 1.0, 1.0)))]
    return "%.0f %.0f %.0f %.0f %.0f %.0f %.6f %.0f %.3f %.3f %.3f" % (
        x0, y0, x1, y1, zc, ztop, float(ms.get("density", 0.001)), edge, *(min(1.0, v * g) for v in c))


# ------------------------------------------------------------------ sprites
def _resample(rgba, w, h, tw, th):
    if (tw, th) == (w, h):
        return rgba
    out = bytearray(tw * th * 4)
    for y in range(th):
        fy = (y + 0.5) * h / th - 0.5
        y0 = min(h - 1, max(0, int(math.floor(fy))))
        y1 = min(h - 1, y0 + 1)
        wy = min(1.0, max(0.0, fy - y0))
        for x in range(tw):
            fx = (x + 0.5) * w / tw - 0.5
            x0 = min(w - 1, max(0, int(math.floor(fx))))
            x1 = min(w - 1, x0 + 1)
            wx = min(1.0, max(0.0, fx - x0))
            a, b, c, d = (y0 * w + x0) * 4, (y0 * w + x1) * 4, (y1 * w + x0) * 4, (y1 * w + x1) * 4
            o = (y * tw + x) * 4
            for k in range(4):
                top = rgba[a + k] + (rgba[b + k] - rgba[a + k]) * wx
                bot = rgba[c + k] + (rgba[d + k] - rgba[c + k]) * wx
                out[o + k] = int(top + (bot - top) * wy + 0.5)
    return bytes(out)


def tga_bytes(w, h, rgba):
    """uncompressed 32-bit TGA, bottom-up rows"""
    hdr = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 8)
    rows = []
    for y in range(h - 1, -1, -1):
        b = bytearray(rgba[y * w * 4:(y + 1) * w * 4])
        b[0::4], b[2::4] = b[2::4], b[0::4]
        rows.append(bytes(b))
    return hdr + b"".join(rows)


def _crop(rgba, w, x0, y0, cw, ch):
    return b"".join(rgba[((y0 + y) * w + x0) * 4:((y0 + y) * w + x0 + cw) * 4] for y in range(ch))


def _pow2(v):
    return max(4, 1 << int(round(math.log(max(1.0, v), 2))))


class Sprites:
    def __init__(self, stream, tex, level, files):
        self.stream, self.tex, self.level, self.files, self.tga = stream, tex, level, files, tga_bytes
        self.img, self.shaders, self.order = {}, {}, []

    def image(self, cid):
        if cid not in self.img:
            im = None
            if cid in self.tex:
                p, sz = self.tex[cid]
                o = self.stream.find(b"SHPX", p, p + sz)
                if o >= 0:
                    try:
                        for x in shpx.decode(self.stream, o):
                            if x["rgba"] is not None:
                                im = x
                                break
                    except (struct.error, IndexError, ValueError, AssertionError):
                        im = None
            self.img[cid] = im
        return self.img[cid]

    def shader(self, cid, cols, rows, fps, aspect, additive, nofog=False):
        """shader name of a sprite whose image is `aspect` (width / height) wide, and its image width in pixels"""
        im = self.image(cid)
        if im is None:
            return None, 0
        cols, rows = max(1, cols), max(1, rows)
        fw, fh = im["w"] // cols, im["h"] // rows
        if fw < 1 or fh < 1:
            return None, 0
        # keep the longer side, squeeze the other to the particle's own width : height
        if aspect >= 1.0:
            tw, th = _pow2(max(fw, fh)), _pow2(max(fw, fh) / aspect)
        else:
            tw, th = _pow2(max(fw, fh) * aspect), _pow2(max(fw, fh))
        key = (cid, cols, rows, round(fps, 1) if cols * rows > 1 else 0, tw, th, bool(additive), bool(nofog))
        if key not in self.shaders:
            name = "ea_%s_fx_%08x_%dx%d_%s%s%d" % (self.level, cid, tw, th, "a" if additive else "b", "n" if nofog else "",
                                                   len(self.shaders))
            paths = []
            for fr in range(cols * rows):
                rel = "textures/ea/%s/fx/%08x_%dx%d_%02d.tga" % (self.level, cid, tw, th, fr)
                if rel not in self.files:
                    cell = _crop(im["rgba"], im["w"], (fr % cols) * fw, (fr // cols) * fh, fw, fh)
                    self.files[rel] = self.tga(tw, th, _resample(cell, fw, fh, tw, th))
                paths.append(rel)
            stage = ("animMap %.2f %s" % (max(0.5, fps), " ".join(paths))) if len(paths) > 1 else ("clampmap " + paths[0])
            blend = "blendFunc GL_SRC_ALPHA GL_ONE" if additive else "blendFunc blend"
            self.shaders[key] = name
            # nofog: a distant system drawn the way the original draws its effects, in a pass with fog off. It is a STAGE
            # keyword in both MOHAA renderers (gl1 and gl2 ParseStage); at shader level gl2 rejects the whole shader
            # (unknown general shader parameter) and nothing of the system is drawn
            fire = additive and cid in FIRE_MASK_TEX and os.environ.get("EA_FX_FIREMASK") != "0"
            self.order.append("%s\n{\n%s\tcull none\n\tnomipmaps\n\tspriteGen parallel_oriented\n\t{\n\t\t%s\n\t\t%s\n"
                              "\t\trgbGen vertex\n\t\talphaGen vertex\n%s\t}\n}\n\n" % (name, "\tqer_hzmFireMask\n" if fire else "",
                                                                                stage, blend, "\t\tnofog\n" if nofog else ""))
        return self.shaders[key], tw


# ------------------------------------------------------------------ one system -> one emitter block
def _f(v):
    s = "%.4f" % v
    s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _rng(lo, hi):
    lo, hi = min(lo, hi), max(lo, hi)
    return ("range %s %s" % (_f(lo), _f(hi - lo))) if hi - lo > 1e-6 else _f(lo)


def _c(v):
    return min(1.0, max(0.0, v / 128.0))


def _lim(v):
    return max(-1.0e6, min(1.0e6, v))


# [eawire 108] systems whose particles die with their placement: {def name lower: ms}. The weather triggers' systems
# (eapack: WeatherExteriorTrigger word 24 TransitionTime) fade out over that time when the map script drops the
# player's copy, instead of living out their 13 s (FIDELITY C53). Engine: cgame "convfx ownerfade <ms>"
OWNERFADE = {}


def emitter(d, idx, X, sprites, rate_scale=1.0, gain=1.0, off=(0.0, 0.0, 0.0), alpha_gain=1.0, size_k=1.0):
    """-> (text of the originemitter block, on-time class, particle life, live particles)"""
    u, m = X.s, X.m
    g = d.g
    life = max(0.02, g("PartLifetime", 1.0))
    n = max(1, int(g("EmitRate", 1)))
    delay = max(1, int(g("EmitDelay", 1)))
    sys = max(0.0, g("SysLifetime", 0.0))
    tick = TICK_SHOT if sys > 0 else TICK
    eps = tick / delay
    if sys > 0 and sys <= ONE_SHOT_S:               # one burst
        burst = min(BURST_MAX, max(1, int(round(sys * tick / delay))) * n)
        stock_rate, emit, on, live = burst / BURST_ON, (0.001, burst), BURST_ON, burst
    else:
        eps *= rate_scale
        stock_rate, emit, on = eps * n, ((eps, n) if n > 1 else None), (max(0.1, round(sys * 20) / 20.0) if sys > 0 else 0.0)
        live = eps * n * (min(life, sys + 0.1) if sys > 0 else life)
    w0, w1 = abs(g("SizeMinWidth", 1.0)), abs(g("SizeMaxWidth", 1.0))
    h0, h1 = abs(g("SizeMinHeight", 1.0)), abs(g("SizeMaxHeight", 1.0))
    # A particle's size is the half width and half height of its quad (corners at +-size). Read as the full
    # width, every fire was a scatter of specks and every smoke column a string of beads; against footage of
    # the level the flame masses and plumes are about twice that. EA_FX_SIZEK overrides for an A/B.
    w0, w1, h0, h1 = (v * SIZE_K * size_k for v in (w0, w1, h0, h1))
    if int(g(K_STRETCH[0], 0)) == 1 and g(K_STRETCH[1], 1.0) < 1.0 and int(g("RenderType", 0)) == 0:
        w0, w1, h0, h1 = (v * SPARK_K for v in (w0, w1, h0, h1))
    w0, w1 = min(w0, w1), max(w0, w1)
    wm, hm = max(1e-3, (w0 + w1) / 2), max(1e-3, (h0 + h1) / 2)
    # Width and height each have their own end scale. A MOHAA sprite has one scale, so the picture is cut to the
    # shape the particle has on average over its life and the one scale carries the growth of its area
    # (exact when the two end scales are equal, which is most systems).
    esx, esy = max(0.0, g("SizeEndScale", 1.0)), max(0.0, g("SizeEndScaleY", 1.0))
    es = (esx + esy) / 2
    if abs(esx - esy) > 0.15 * max(esx, esy, 1e-3):
        asp0 = wm / hm
        asp = (wm * (1.0 + esx)) / max(1e-3, hm * (1.0 + esy))
        k = math.sqrt(asp / asp0)                  # width that keeps the starting area at the mean shape
        w0, w1, wm = w0 * k, w1 * k, wm * k
        hm = wm / asp
        es = math.sqrt(max(1e-4, esx * esy))
    additive = int(g("RenderType", 0)) == 0
    shader, tw = sprites.shader(d.tex(), int(g("HorizCount", 1)), int(g("VertCount", 1)), g("UVAnimRate", 0.0),
                                min(16.0, max(1 / 16.0, wm / hm)), additive,
                                # the pulled-in distant systems are drawn fog-free (EA_FX_FOGGED=1: with the global fog, as v1.10.80)
                                nofog=any(abs(v) > 1e-6 for v in off) and os.environ.get("EA_FX_FOGGED") != "1")
    if shader is None:
        return None, on, life, 0
    L = ["originemitter e%d" % idx, "\t\t("]
    A = L.append
    A("\t\t\tspawnrate %s" % _f(max(0.001, stock_rate)))
    A("\t\t\tmodel %s.spr" % shader)
    c0 = [_c(g("ColorStart" + x, 128)) for x in "RGB"] + [_c(g("ColorStartMax" + x, 128)) for x in "RGB"]
    c1 = [_c(g("ColorEnd" + x, 128)) for x in "RGB"] + [_c(g("ColorEndMax" + x, 128)) for x in "RGB"]
    a0, a1, ae = _c(g("AlphaStart", 128)), _c(g("AlphaStartMax", 128)), _c(g("AlphaEnd", 128))
    if additive and gain != 1.0 and alpha_gain != 1.0:
        # a pulled-in distant fire (distant_fx_pull): brightened without bleaching - every colour of the system is
        # scaled by one factor, held where its brightest channel reaches 1, so the orange stays orange
        top = max(c0 + c1 + [1e-3])
        f_ = min(gain, 1.0 / top)
        c0 = [v * f_ for v in c0]
        c1 = [v * f_ for v in c1]
        a0, a1, ae = (min(1.0, v * alpha_gain) for v in (a0, a1, ae))
    elif additive and gain != 1.0:
        # a far glow sits beyond the fog's far end: the mod's screen fog pass lays the level's most-fog share over it
        # (the disc fogs geometry per vertex, a glow sprite over the sky keeps its light), so that share is given back
        c0 = [min(1.0, v * gain) for v in c0]
        c1 = [min(1.0, v * gain) for v in c1]
    fin, fout = min(1.0, max(0.0, g("FadeInStop", 0.0))), min(1.0, max(0.0, g("FadeOutStart", 1.0)))
    A("\t\t\tcolor %s %s %s" % tuple(_f((c0[i] + c0[i + 3] + c1[i] + c1[i + 3]) / 4) for i in range(3)))
    A("\t\t\talpha %s" % _f(max(0.02, (a0 + a1 + ae) / 3)))
    A("\t\t\tlife %s" % _f(life))
    A("\t\t\tscalemin %s" % _f(w0 * u / tw))
    A("\t\t\tscalemax %s" % _f(max(w1, w0 + 1e-4) * u / tw))
    if abs(es - 1.0) > 1e-3:
        A("\t\t\tscalerate %s" % _f((es - 1.0) / life))
    ylo, yhi = sorted((g("LocMinY") * m, g("LocMaxY") * m))
    # off: a constant shift in the placement's own axes (a distant package drawn nearer, distant_fx_pull)
    A("\t\t\toffsetalongaxis %s %s %s" % (_rng(g("LocMinX") * u + off[0], g("LocMaxX") * u + off[0]),
                                 _rng(ylo * u + off[1], yhi * u + off[1]),
                                 _rng(g("LocMinZ") * u + off[2], g("LocMaxZ") * u + off[2])))
    vlo, vhi = sorted((g("VelMinY") * m, g("VelMaxY") * m))
    vel = (g("VelMinX"), g("VelMaxX"), vlo, vhi, g("VelMinZ"), g("VelMaxZ"))
    if any(abs(v) > 1e-6 for v in vel):
        A("\t\t\trandvelaxis %s %s %s" % (_rng(vel[0] * u, vel[1] * u), _rng(vel[2] * u, vel[3] * u), _rng(vel[4] * u, vel[5] * u)))
    acc = (g(K_ACC[0]) * u, g(K_ACC[1]) * u * m, g(K_ACC[2]) * u)
    if any(abs(v) > 1e-6 for v in acc):
        A("\t\t\taccel %s %s %s" % tuple(_f(v) for v in acc))
    r0, r1 = math.degrees(g("RotOffsetMin")), math.degrees(g("RotOffsetMax"))
    if abs(r0) > 1e-3 or abs(r1) > 1e-3:
        A("\t\t\tangles 0 0 %s" % _rng(r0, r1))
    s0, s1 = math.degrees(g(K_SPIN[0])), math.degrees(g(K_SPIN[1]))
    if abs(s0) > 0.5 or abs(s1) > 0.5:
        A("\t\t\tavelocity 0 0 %s" % _rng(s0, s1))
    if fin > 0.01:
        A("\t\t\tfadein %s" % _f(fin * life))
    if fout < 0.99:
        A("\t\t\tfadedelay %s" % _f(fout * life))
    A("\t\t\tfade")
    # ---- the converted-map life curves (engine "convfx"; an engine without it skips these lines) ----
    A("\t\t\tconvfx color " + " ".join(_f(v) for v in c0))
    A("\t\t\tconvfx colorend " + " ".join(_f(v) for v in c1))
    A("\t\t\tconvfx alpha %s %s %s %s %s" % (_f(a0), _f(a1), _f(ae), _f(fin), _f(fout)))
    ve = [g("VelEndRatio" + x, 1.0) for x in "XYZ"]
    ac = [g("AccelEndRatio" + x, 1.0) for x in "XYZ"]
    if any(abs(v - 1.0) > 1e-3 for v in ve):
        A("\t\t\tconvfx velend %s %s %s" % tuple(_f(v) for v in ve))
    if any(abs(v - 1.0) > 1e-3 for v in ac) and any(abs(v) > 1e-6 for v in acc):
        A("\t\t\tconvfx accelend %s %s %s" % tuple(_f(v) for v in ac))
    dist = [_lim(g(x, dv) * u) for x, dv in (("NearClip", 0.0), ("NearFade", 0.0), ("FarFade", 1e9), ("FarClip", 1e9))]
    if dist[1] > 1.0 or 0.0 < dist[3] < 9.0e5:
        A("\t\t\tconvfx dist %s %s %s %s" % tuple(_f(max(0.0, v)) for v in dist))
    hgt = [_lim(g(x, dv) * u) for x, dv in (("HeightMinClip", -1e30), ("HeightMinFade", -1e30),
                                             ("HeightMaxFade", 1e30), ("HeightMaxClip", 1e30))]
    if hgt[1] > -9.0e5 or hgt[2] < 9.0e5:
        A("\t\t\tconvfx height %s %s %s %s" % tuple(_f(v) for v in hgt))
    if emit:
        A("\t\t\tconvfx emit %s %d" % (_f(emit[0]), emit[1]))
    if int(g("PreRoll", 0)) and not sys:
        A("\t\t\tconvfx preroll")
    if os.environ.get("EA_FX_ENTAXIS") != "0":
        # [0.7.65] the emit box and launch velocity turn with the PLACEMENT's angles, as the original's do: a tagless
        # emitter ran offsetalongaxis / randvelaxis on an identity axis, so every package placed tilted drew world-
        # aligned - the 1_11 gable's RoofFire lines stood as vertical columns instead of lying on the rafters
        # (bug-11686). Needs the smokefire-eng cgame; an engine without it ignores the line (convfx sub-options are
        # matched by name). The distant-pull `off` (a shift in the placement's axes) now lands in those axes too.
        A("\t\t\tconvfx entityaxis")
    if (d.name or "").lower() in OWNERFADE and OWNERFADE[(d.name or "").lower()] > 0:
        A("\t\t\tconvfx ownerfade %d" % OWNERFADE[(d.name or "").lower()])
    A("\t\t)")
    return "\n".join(L) + "\n", on, life, live


TIK = """TIKI
// GENERATED on this PC by the European Assault converter from the player's own disc
setup
{
	scale 1.0
	path models/fx/dummy
	skelmodel dummy3.skd
}

init
{
	server
	{
		classname effectentity
		notsolid
		rendereffects +dontdraw
	}
	client
	{
%s	}
}

animations
{
	idle dummy3.skc
	start dummy3.skc
	{
		client
		{
%s		}
	}
	stop dummy3.skc
	{
		client
		{
%s		}
	}
}
"""


def _one_shot(txt, burst):
    """an originemitter block of a one-burst system -> an "enter originspawn" block for the start animation.
    [ea-scenes] `emitteron` stamps the emitter's clock with the current time (cgame EmitterOn / GetEmitTime), so the
    engine's "a bursting system emits the moment it starts" branch, which wants an unset clock, never ran, and the next
    emission of `convfx emit 0.001` is 1000 s away: no one-shot burst of any package was ever drawn (the bridge's
    fireball, planks and glow; only its timed smoke showed). originspawn fires the whole burst on the animation's frame"""
    out = []
    for ln in txt.split("\n"):
        s = ln.strip()
        if s.startswith("originemitter"):
            out.append("\t\t\tenter originspawn")
        elif s.startswith("spawnrate"):
            out.append("\t\t\t\tcount %d" % burst)
        elif s.startswith(("convfx emit", "convfx preroll")):
            continue
        elif s in ("(", ")"):
            out.append("\t\t\t" + s)
        elif s:
            out.append("\t\t\t\t" + s)
    return "\n".join(out) + "\n"


def build(stream, db, X, level, files, lines, used=None, log=print, budget=2600, far_gain=1.0, extra=None):
    """Write the emitters of every effects package into `files`; append the script table to `lines`.
    used: {package name as the script knows it: number of always-on placements} (None = every package once)
    extra: {package name: [def name, ...]} systems named outside the effects packages (0.7.52: the weather triggers'
    .xdd, a package of its own name)"""
    defs, tex = parse(stream)
    pk = packages(db)
    for k_, v_ in (extra or {}).items():
        pk.setdefault(k_.lower(), [x.lower() for x in v_])
    sprites = Sprites(stream, tex, level, files)
    want = {n.lower(): (n, c) for n, c in (used or {k: 1 for k in pk}).items()}
    # live particles of everything that burns all the time, to hold the client's particle budget
    total = 0.0
    for low, (_n, cnt) in want.items():
        for dn in pk.get(low, ()):
            d = defs.get(dn)
            if d is not None and not d.g("SysLifetime", 0.0):
                # a system with a far clip stops emitting past it (engine), so it rarely counts in full
                far = d.g("FarClip", 0.0)
                total += ((0.5 if 0.0 < far < 1.0e4 else 1.0) * cnt * max(1, int(d.g("EmitRate", 1))) * TICK
                          / max(1, int(d.g("EmitDelay", 1))) * d.g("PartLifetime", 1.0))
    rate_scale = min(1.0, budget / total) if total > 0 else 1.0
    pull = _distant_pull(db, X, level)
    made, missing = 0, []
    lines.append("\t// ---- particle systems converted from the disc (eafx): parts of each package, on-time, tail ----")
    for low in sorted(want):
        name = want[low][0]
        parts = {}
        for i, dn in enumerate(pk.get(low, ())):
            d = defs.get(dn)
            if d is None:
                continue
            if low in pull:
                k_, off_, g_, ag_, halo_ = pull[low]
                # glow_size: the horizon glow systems drawn wider (the original's glow runs the width of the horizon)
                _gs = float((halo_ or {}).get("glow_size", 1.0)) if "glow" in dn.lower() and "distantglow" in low else 1.0
                txt, on, life, _live = emitter(d, i, _Scaled(X, k_), sprites, rate_scale, g_, off_, ag_, _gs)
                if txt is not None and halo_ and "glow" in dn.lower():
                    # the halo: the system's own glow again, wider and fainter, lighting the fog round the fire
                    p = parts.setdefault(on, {"txt": [], "names": [], "tail": 0.0})
                    p["txt"].append(_halo(txt, i, halo_))
                    p["names"].append("e%dh" % i)
            else:
                ft_ = _fire_tune(level, low, dn)
                if ft_:
                    # a village fire's flame system matched to the original's roof fires (tall bright open flames)
                    txt, on, life, _live = emitter(d, i, X, sprites, rate_scale, ft_[1], (0.0, 0.0, 0.0), ft_[2], ft_[0])
                    if txt is not None and ft_[3]:
                        txt = fire_look(txt, **ft_[3])
                else:
                    txt, on, life, _live = emitter(d, i, X, sprites, rate_scale, far_gain if "distant" in low else 1.0)
            if txt is None:
                continue
            p = parts.setdefault(on, {"txt": [], "names": [], "tail": 0.0})
            p["txt"].append(txt)
            p["names"].append("e%d" % i)
            p["tail"] = max(p["tail"], life)
        if not parts:
            missing.append(name)
            continue
        safe = re.sub(r"[^a-z0-9_]", "_", low)
        # an animation holds 256 client commands (engine), a one-shot system is ~25 of them: at most 8 systems a file
        split = [(on, {"txt": parts[on]["txt"][j:j + 8], "names": parts[on]["names"][j:j + 8], "tail": parts[on]["tail"]})
                 for on in sorted(parts) for j in range(0, len(parts[on]["txt"]), 8)]
        for k, (on, p) in enumerate(split, 1):
            rel = "models/emitters/ea_%s_%s_%d.tik" % (level, safe, k)
            emits, start, stop = [], [], []
            for t_, e_ in zip(p["txt"], p["names"]):
                m_ = re.search(r"convfx emit 0\.001 (\d+)", t_)
                if m_:
                    start.append(_one_shot(t_, int(m_.group(1))))
                else:
                    emits.append(t_)
                    start.append("\t\t\tenter emitteron %s\n" % e_)
                    stop.append("\t\t\tenter emitteroff %s\n" % e_)
            files[rel] = (TIK % ("".join(emits), "".join(start), "".join(stop))).encode("latin-1")
            lines.append('\tlevel.ea_fxg_mdl["%s_%d"] = "emitters/ea_%s_%s_%d.tik"' % (name, k, level, safe, k))
            lines.append('\tlevel.ea_fxg_on["%s_%d"] = %s' % (name, k, _f(on)))
            lines.append('\tlevel.ea_fxg_tail["%s_%d"] = %s' % (name, k, _f(p["tail"])))
            made += 1
        lines.append('\tlevel.ea_fxg["%s"] = %d' % (name, len(split)))
    files["scripts/ea_%s_fx.shader" % level] = ("// GENERATED on this PC by the European Assault converter\n\n"
                                                + "".join(sprites.order)).encode("latin-1")
    log("eafx: %d packages -> %d emitter files, %d sprite shaders, always-on load %.0f particles (rate x%.2f)%s"
        % (len(want) - len(missing), made, len(sprites.order), total, rate_scale,
           ("; no systems for " + ", ".join(missing)) if missing else ""))
    return {"packages": len(want) - len(missing), "tiks": made, "shaders": len(sprites.order),
            "load": round(total), "rate_scale": round(rate_scale, 3), "missing": missing}
