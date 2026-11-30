"""gen_eafire_tiks.py - every mod fire rebuilt on the European Assault fire recipe (smoke & fire "fire-smooth", PLAN.md
section 6c; user 2026-11-24: "the euro assault fire should be the standard for all fires").

    python gen_eafire_tiks.py          # writes docs/tools/assets/fx/pak_fire/{scripts,models/emitters}
    then: python docs/tools/gen_fx_pak.py build --layer p1 --layer fire

The recipe = EA's own particle systems, decoded from the converted 1_11 packages (docs/tools/ea/eafx.py) and kept as
NUMBERS ONLY in ../eafire/ea_1_11_fire_decoded.json (no disc texture, no disc file). Each emitter block is carried over
verbatim - rate, life, size range and end scale, emit box, launch velocity, acceleration, start roll, spin, fade-in /
fade-out, and the `convfx` colour-over-life / alpha curve / velocity end ratios (the cgame takes convfx on every map
since cg_hzmConvFxAll, smokefire-eng). Only the sprite changes: EA's 32 px flame sheet / glow / smoke puffs are replaced
by our own procedural textures (gen_eafire_tex.py), sized with `spritescale` so a scale value means the same world size.

What makes EA's fire smooth, and is therefore kept exactly: MANY small particles (20-60 flames a second, each 0.5-2.3 s)
that overlap, each rolled to a random start angle and spinning slowly, shrinking as they rise, fading in over the first
fifth and out over the last fifth of their life, with a 16-frame flame loop played at 30-52 fps (cross-faded in gl2,
r_hzmFlipBlend, at a random start frame per particle, r_hzmFlipRandPhase). Nothing is born or dies at full strength.

Axes: the blocks keep EA's `offsetalongaxis` / `randvelaxis` / `accel` as converted, so a tik placed at angles 0 0 0
behaves exactly like the converted original placed the same way.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DEC = json.load(open(os.path.join(HERE, "..", "eafire", "ea_1_11_fire_decoded.json")))
FX = os.path.normpath(os.path.join(HERE, "..", "..", "..", "tools", "assets", "fx"))
OUT = os.path.join(FX, "pak_fire")
BASE_EMIT = os.path.join(FX, "pak", "models", "emitters")

# ------------------------------------------------------------------------------------------- shaders
FL = " ".join("textures/coop_fx/ea/flame%02d.tga" % i for i in range(0, 32, 2))
FLW = " ".join("textures/coop_fx/ea/flamew%02d.tga" % i for i in range(0, 32, 2))
FLT = " ".join("textures/coop_fx/ea/flamet%02d.tga" % i for i in range(0, 32, 2))
# [round 6] NATIVE tall tongues (128x256 since round 10, spritescale 0.125 = EA's 16x32 world size; a real Mantaflow flame, mk_flametongue.py -> gen_eafire_tex.py tongue): EA's
# beam / roof-edge fire draws its 16x32 cut of the flame sheet; ours is the same shape at 4x the resolution, every frame
# drawn tall (never a stretched square). 32 frames = 1.07 s of the simulation at its own 30 fps, cross-faded into a loop
FLN_N = 32
FLN = " ".join("textures/coop_fx/ea/flamen%02d.tga" % i for i in range(FLN_N))
# [round 11] three different simulated tongues (mk_flametongue --var A / B / C), one picked per particle
TONGUE_VARS = ("", "b", "c")
NATIVE_TONGUES = True    # block(): every flame layer on the native tall tongues (False = the round-5 sheet cuts)
# [round 41] REPLICA: the clean-room rebuild of EA's flame (PLAN 6c). Every flame-sheet layer keeps its OWN decoded cut
# (32x32 / 32x16 / 16x32) and fps and draws OUR replica flipbook for that cut (ea_replica.py cuts: flamer{s,w,t}NN,
# twice EA's pixels, spritescale 0.5 = EA's world size, nomipmaps like EA); no size / rate / look changes. Wins over
# NATIVE_TONGUES.
# [round 45-46] REPLICA_COL = (high end of convfx color, of convfx colorend) for the flame-sheet layers; None = EA's own
REPLICA_COL = ("1 0.62 0.48", "1 0.5 0.2")   # round 49 X1: G at EA's low end (no green spread) - R/G 1.28, G/B 1.90, crisp 0.75
REPLICA = True    # [round 45] ON: the replica cuts are in pak_fire (ea_replica.py cuts, LOOK cut 0.12); REPLICA_COL = round 46
# [round 27 adoption] the gable's look on every converted NATIVE flame layer of every fire type: EA's fade-in share
# halved (the tongue peaks mid-life, not as it dies: brighter) and the slow 0.75 Hz breathing (smokefire-eng
# `convfx pulse`). fire_beam takes its own values (BEAM). {} = the round-11 layers unchanged.
NATIVE_LOOK = dict(fin=0.5, pulse=0.5)
# [round 27 adoption] coop_fire_beam = rounds 25-27's NV re-tune under the smokefire-eng fire mask (no bloom halo):
# size 0.7, rate 2 (round 18's 3 drew ~14 separate licks a row once the halo stopped merging them), bursts x4,
# world-up launch x5, breathing 0.5, fade-in share 0.5. eag24 V1 on the 1_11 gable: crisp 0.66, tongue width 0.025
# (xemu 0.024), R/G 1.33, G/B 1.90 (1.34 / 1.83); core luma 120 vs 159 still open
BEAM = dict(size=0.7, rate=2.0, lump=4.0, vup=5.0, pulse=0.5, fin=0.5)
if REPLICA:
    # [round 41] the replica's beam = EA RoofFire_01 with converter 0.7.66's compensation for our engine (ea_levels
    # fire_tune 1_11: size 0.52 of decoded, rate 2, vup 5, pulse 0.5, fin 0.5, lump 4) - the E3 system of round 31
    BEAM = dict(size=0.52, rate=2.0, lump=4.0, vup=5.0, pulse=0.5, fin=0.5)


# [round 24] qer_hzmFireMask (smokefire-eng renderer, r_hzmFireMask): every flame and glow sprite is drawn into the fire
# mask, which keeps it out of the bloom (the halo that softened every tongue) and out of FXAA (bug-11705). Smoke never is.
# [round 26] DARKEN: the daytime washout (an additive flame over a bright wall / sky adds up to a pale white, it1) - a
# flame shader first darkens what is behind it by its own alpha (stage blend GL_ZERO GL_ONE_MINUS_SRC_ALPHA,
# soft-particle faded by smokefire-eng), then adds its light. On a night map the background is near black, so the
# darkening changes little there. All-or-nothing: no stage keyword scales an alpha. False = the additive flame alone.
DARKEN = False


def _sh(name, stage, blend, scale, soft, alt=False, fire=False):
    under = ""
    if fire and blend == "a" and DARKEN and "glow" not in name:   # flames only: a darkened glow disc reads as a stain
        # alphaGen vertex carries the particle's fade (life curve), the texture alpha the tongue's shape
        under = "\t{\n\t\t%s\n\t\tblendFunc GL_ZERO GL_ONE_MINUS_SRC_ALPHA\n\t\trgbGen identity\n\t\talphaGen vertex\n\t}\n" % stage
    return ("%s\n{\n%s%s\tqer_hzmSoftEdge %d\n\tcull none\n\tspriteGen parallel_oriented\n\tspritescale %s\n%s\t{\n\t\t%s\n"
            "\t\t%s\n\t\trgbGen vertex\n\t\talphaGen vertex\n\t}\n}\n\n"
            % (name, "\tqer_hzmVolSmokeAlt\n" if alt else "", "\tqer_hzmFireMask\n" if fire else "", soft, scale, under, stage,
               "blendFunc GL_SRC_ALPHA GL_ONE" if blend == "a" else "blendFunc blend"))


USED_FPS = set()     # (shape suffix, EA fps) of every flame block written: one shader each (EA plays 4 to 52 fps); our
                     # loop uses EVERY OTHER of its 32 frames = 16, at EA's own rate: with the gl2 cross-fade a 16-frame loop at
                     # 31 fps moves LINEARLY between frames (motion step 1.30 like EA); 32 frames at 62 fps gave a new,
                     # differently-directed shape every render frame (step 1.57-1.70, eaf5 / eaf6)


def shaders():
    s = ["// GENERATED by docs/proposals/smokefire_2026-11-24/tools/gen_eafire_tiks.py - do not edit.\n"
         "// [smoke&fire fire-smooth] the European Assault fire recipe on our own textures (gen_eafire_tex.py).\n"
         "// spritescale makes one scale unit the world size EA's own sprite had (flame 32 px, glow 32 px, puff 64 px).\n\n"]
    for sw, fps in sorted(USED_FPS, key=lambda x: (x[0], float(x[1]))):
        if sw in ("rs", "rw", "rt"):
            # the replica: EA's own sprite settings - nomipmaps, its fps, one flipbook (ea_replica.py cuts)
            fr = " ".join("textures/coop_fx/ea/flamer%s%02d.tga" % (sw[1], i) for i in range(16))
            s.append(("cfxe_flamer%s%s\n{\n\tqer_hzmFireMask\n\tqer_hzmSoftEdge 12\n\tcull none\n\tnomipmaps\n"
                      "\tspriteGen parallel_oriented\n\tspritescale 0.5\n\t{\n\t\tanimMap %g %s\n"
                      "\t\tblendFunc GL_SRC_ALPHA GL_ONE\n\t\trgbGen vertex\n\t\talphaGen vertex\n\t}\n}\n\n")
                     % (sw, ("%g" % fps).replace(".", "_"), fps, fr))
            continue
        if sw == "n":
            for v in TONGUE_VARS:
                fr = " ".join("textures/coop_fx/ea/flamen%s%02d.tga" % (v, i) for i in range(FLN_N))
                s.append(_sh("cfxe_flamen%s%d" % (v, fps), "animMap %d %s" % (fps, fr), "a", "0.125", 12, fire=True))
            continue
        frames, sc = {"": (FL, "0.5"), "w": (FLW, "0.5"), "t": (FLT, "1")}[sw]
        s.append(_sh("cfxe_flame%s%d" % (sw, fps), "animMap %d %s" % (fps, frames), "a", sc, 12, fire=True))
    s.append(_sh("cfxe_glow_a", "clampmap textures/coop_fx/ea/glow.tga", "a", "1", 8, fire=True))
    s.append(_sh("cfxe_glow_b", "clampmap textures/coop_fx/ea/glow.tga", "b", "1", 8, fire=True))
    for k in "abc":
        s.append(_sh("cfxe_puff_%s" % k, "clampmap textures/coop_fx/ea/puff_%s.tga" % k, "b", "1", 40))
        s.append(_sh("cfxe_puff_%s_alt" % k, "clampmap textures/coop_fx/ea/puff_%s.tga" % k, "b", "1", 40, alt=True))
    s.append(_sh("cfxe_wisp", "clampmap textures/coop_fx/ea/wisp_a.tga", "b", "1", 30))
    # EA's tank-fire fireball sheet (64 px): our fx_1025 fireball frame (512 px, own render) at 1/8
    s.append(_sh("cfxe_fireball", "clampmap textures/coop_fx/fx/fire_fb012.jpg", "a", "0.125", 16))
    return "".join(s)


def model_for(b, alt_smoke=False):
    tex, shape, fps = b["tex"], b.get("force_shape") or b["shape"], None
    if tex == "285a1ff7" and REPLICA and shape != "n":      # the flame sheet, clean-room replica (round 41)
        sw = {"32x32": "rs", "32x16": "rw", "64x32": "rw", "16x32": "rt", "32x64": "rt"}.get(shape, "rs")
        fps = round(float(b.get("fps", 30)), 2)
        USED_FPS.add((sw, fps))
        return "cfxe_flamer%s%s.spr" % (sw, ("%g" % fps).replace(".", "_"))
    if tex == "285a1ff7":                                   # the flame sheet
        sw = {"32x32": "", "32x16": "w", "64x32": "w", "16x32": "t", "32x64": "t", "n": "n"}.get(shape, "")
        fps = int(round(float(b.get("fps", 30))))
        USED_FPS.add((sw, fps))
        if sw == "n":
            return " ".join("cfxe_flamen%s%d.spr" % (v, fps) for v in TONGUE_VARS)
        return "cfxe_flame%s%d.spr" % (sw, fps)
    if tex == "b21c49a2" or tex == "8f984f8e":              # radial glow (additive) / its blended twin
        return "cfxe_glow_%s.spr" % ("a" if b["blend"] == "a" else "b")
    if tex == "1b219982":
        return "cfxe_fireball.spr"
    if tex == "071abae4":
        return "cfxe_wisp.spr"
    # smoke puff: three of our puffs as random variants (one model line, three names)
    suf = "_alt" if alt_smoke else ""
    return " ".join("cfxe_puff_%s%s.spr" % (k, suf) for k in "abc")


# ------------------------------------------------------------------------------------------- one block
def _rng_mul(text, k):
    """multiply every number of a MOHAA value list ('range lo span' / plain) by k"""
    return re.sub(r"-?\d+(?:\.\d+)?", lambda m: "%.4g" % (float(m.group(0)) * k), text)


def _lift(text, dz):
    """add dz to the third (up) component of an offsetalongaxis value list"""
    tok = text.split()
    comps, i = [], 0
    while i < len(tok):
        if tok[i] == "range":
            comps.append(["range", float(tok[i + 1]), float(tok[i + 2])]); i += 3
        elif tok[i] in ("crandom", "random"):
            comps.append([tok[i], float(tok[i + 1])]); i += 2
        else:
            comps.append([float(tok[i])]); i += 1
    c = comps[2]
    if c[0] == "range":
        c[1] += dz
    elif isinstance(c[0], float):
        c[0] += dz
    else:
        comps[2] = ["range", -c[1] + dz, 2 * c[1]] if c[0] == "crandom" else ["range", dz, c[1]]
    return " ".join(" ".join(x if isinstance(x, str) else "%.4g" % x for x in cc) for cc in comps)


def _comps(text):
    tok, out, i = text.split(), [], 0
    while i < len(tok):
        n = 3 if tok[i] == "range" else (2 if tok[i] in ("crandom", "random") else 1)
        out.append(" ".join(tok[i:i + n])); i += n
    return out


def _yup(text):
    """tankFire reads as authored Y-up (acceleration 50 along Y, launch speed 41 along Y): swap the 2nd and 3rd
    components so Y becomes MOHAA's up. (Tried on SmallFire_03 too and REJECTED by eaf4: the converted original, unswapped,
    already draws a tall rising flame at night; swapped, ours went round.)"""
    c = _comps(text)
    if len(c) == 3:
        c[1], c[2] = c[2], c[1]
    return " ".join(c)


def block(pkg, eid, name, rate=1.0, size=1.0, spread=1.0, vel=1.0, alpha=1.0, alt_smoke=False, fps=None, lift=0.0,
          yup=False, shape=None):
    b = dict(DEC[pkg][eid])
    if NATIVE_TONGUES and not REPLICA and b["tex"] == "285a1ff7" and shape != "n":
        # [round 11] every flame layer of every fire type draws the native tall tongues (thin licks with gaps, the
        # building-fire look) instead of the square / wide / stretched cuts of the procedural sheet. World size kept:
        # the stretched tall cut "t" was 32x64 at scale 1, "n" is 16x32 -> x2; the square / wide cuts keep their
        # height. The thin tongues cover about 0.55 of the old area, so 1.6x the particles (fill and brightness)
        old = shape or b["shape"]
        size *= 2.0 if old in ("16x32", "32x64") else 1.0
        rate *= 1.6
        shape = "n"
        looked = True
    else:
        looked = False
    if shape:
        b["force_shape"] = shape
    if fps:
        b["fps"] = fps
    L = ["originemitter %s" % name, "\t\t("]
    A = L.append
    for k, v in b.items():
        if k in ("tex", "shape", "blend", "fps", "force_shape"):
            continue
        if k == "spawnrate":
            v = "%.4g" % (float(v) * rate)
        if k in ("scalemin", "scalemax"):
            v = "%.4g" % (float(v) * size)
        if yup and k in ("offsetalongaxis", "randvelaxis", "accel", "convfx velend", "convfx accelend"):
            v = _yup(v)
        if k == "spawnrate":
            pass
        elif k == "offsetalongaxis":
            v = _rng_mul(v, spread)
            if lift:
                v = _lift(v, lift)
        elif k in ("randvelaxis", "accel"):
            v = _rng_mul(v, vel)
        elif k == "alpha":
            v = "%.4g" % min(1.0, float(v) * alpha)
        elif k == "convfx alpha":
            p = [float(x) for x in v.split()]
            v = " ".join("%.4g" % x for x in [min(1.0, p[0] * alpha), min(1.0, p[1] * alpha), min(1.0, p[2] * alpha)] + p[3:])
        elif k == "convfx emit":
            p = v.split()
            v = "%.4g %s" % (float(p[0]) * rate, p[1])
        elif k == "convfx dist":
            continue                                     # EA's 1-2 m near fade / far clip: our fires keep MOHAA's culling
        elif k in ("convfx color", "convfx colorend") and REPLICA and b["tex"] == "285a1ff7" and REPLICA_COL:
            # [round 45-46] the xemu colour pass: the HIGH end of EA's per-particle colour range (1 1 1 at birth made
            # many near-white particles; 1 0.60 0.48 at death read blue-grey on the dim edges) - low ends kept
            hi = REPLICA_COL[0 if k == "convfx color" else 1]
            v = " ".join(v.split()[:3]) + " " + hi
        if k == "spawnrate":
            A("\t\t\tspawnrate %s" % v)
            A("\t\t\tmodel %s" % model_for(b, alt_smoke))
            continue
        A("\t\t\t%s%s" % (k, (" " + v) if v else ""))
    if looked and NATIVE_LOOK.get("pulse", 0.0) > 0:
        A("\t\t\tconvfx pulse 0.75 %.3g" % NATIVE_LOOK["pulse"])
    A("\t\t)")
    t = "\n".join(L) + "\n"
    if looked and NATIVE_LOOK.get("fin", 1.0) != 1.0:
        t = _fin(t, NATIVE_LOOK["fin"])
    return t, name


def _fin(b, fin):
    """[round 17] EA's fade-in share (convfx alpha p[3] and the stock fadein line) x fin"""
    def _fa(m):
        p = [float(x) for x in m.group(1).split()]
        p[3] *= fin
        return "convfx alpha " + " ".join("%.4g" % x for x in p)
    b = re.sub(r"convfx alpha ([-0-9. ]+)", _fa, b)
    return re.sub(r"(\n\s*fadein )(\S+)", lambda m: m.group(1) + "%.4g" % (float(m.group(2)) * fin), b)


TIK = """TIKI
// GENERATED by docs/proposals/smokefire_2026-11-24/tools/gen_eafire_tiks.py - do not edit.
// [smoke&fire fire-smooth] %s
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


def extra_blocks(src):
    """the mod's own non-particle emitters of a base tik (firelight, hazespot, a wreck's smoke column): kept as they are"""
    s = open(os.path.join(BASE_EMIT, src), encoding="utf-8").read()
    out = []
    for m in re.finditer(r"originemitter (\w+)\s*\((.*?)\n\s*\)", s, re.S):
        body = m.group(2)
        if "firelight" in body or "hazespot" in body or m.group(1) == "col":
            out.append(("originemitter %s\n\t\t(%s\n\t\t)\n" % (m.group(1), body), m.group(1)))
    return out


def _write(path, txt):
    """[round 45] write with retries: on this machine an open-for-write in pak_fire intermittently fails with EINVAL
    (Errno 22) while another process scans the folder; a short retry always got through"""
    import time
    for k in range(20):
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(txt)
            return
        except OSError:
            if k == 19:
                raise
            time.sleep(0.25)


def tik(dst, note, blocks, keep_from=None, light=None, skel="dummy3.skd", head=None, out=None, sub="emitters"):
    parts = list(blocks)
    if keep_from:
        for txt, nm in extra_blocks(keep_from):
            if light is not None and "firelight" in txt:
                txt = re.sub(r"firelight ([0-9.]+) ([0-9.]+) ([0-9.]+) ([0-9.]+)", lambda m: "firelight %s %s %s %d" % (
                    m.group(1), m.group(2), m.group(3), light), txt)
            parts.append((txt, nm))
    body = "".join(t for t, _n in parts)
    on = "".join("\t\t\tenter emitteron %s\n" % n for _t, n in parts)
    off = "".join("\t\t\tenter emitteroff %s\n" % n for _t, n in parts)
    txt = TIK % (note, body, on, off)
    if skel != "dummy3.skd":
        txt = txt.replace("skelmodel dummy3.skd", "skelmodel " + skel)
        # the animations must be the skeleton's own clips (eaf5: tehao_Fire on cube_CampFire.skd with dummy3.skc never
        # ran `start`, so no emitter came on)
        if head is not None:
            ms = re.search(r"\n\s*start (\S+\.skc)", head)
            if ms:
                txt = txt.replace("dummy3.skc", ms.group(1))
    if head is not None:
        # keep the original setup / server block (path, scale, a drawn model such as tehao_Fire's campfire logs)
        hs = re.search(r"setup\s*\{.*?\n\}", head, re.S)
        if hs:
            txt = re.sub(r"setup\s*\{.*?\n\}", lambda m: hs.group(0), txt, count=1, flags=re.S)
        sv = re.search(r"server\s*\{.*?\n\t\}", head, re.S)
        if sv:
            txt = re.sub(r"server\s*\{.*?\n\t\}", lambda m: sv.group(0), txt, count=1, flags=re.S)
    out = out or OUT
    os.makedirs(os.path.join(out, "models", sub), exist_ok=True)
    _write(os.path.join(out, "models", sub, dst), txt)
    print("gen_eafire_tiks:", dst, len(parts), "emitters")


def _wrap(name, body):
    return "originemitter %s\n\t\t(%s\n\t\t)\n" % (name, body), name


# ------------------------------------------------------------------------------------------- the fires
def fire_s(alt=False, k=1.0):
    """EA RUS1_SmallFire_03: two flame layers, a white heat core, a faint ground glow + a thin smoke of RoofFire D"""
    # lift: EA placed these on roofs and debris; on open ground a sprite centred at z 0 is half under the floor (cut and
    # soft-faded), so the flames are raised by about half their own size
    return [block("smallfire_03", "e0", "fl0", size=k, spread=k, lift=9 * k),
            block("smallfire_03", "e3", "fl1", size=k, spread=k, lift=11 * k),
            block("smallfire_03", "e1", "core", size=k, spread=k),
            block("smallfire_03", "e2", "gl", size=k),
            block("strawrooffired", "e1", "sm", rate=0.18 * k, size=0.8 * k, spread=0.4 * k, alt_smoke=alt)]


def fire_m(alt=False):
    return fire_s(alt, k=2.1)     # eaf5 before/after: k 1.6 read much smaller than the old medium fire


def fire_big(alt=False, f=1.0, smoke=True):
    """EA RUS1_StrawRoofFireA_01 (the building fires the user rates "top tier"), its footprint drawn in to a ground
    fire; f scales size, footprint and rate together"""
    # eaf3 QA against the xemu roof fire: EA's building fire is MANY thin tongues spread along the burning edge, never a
    # stack. Squeezing its emit box to a ground spot (spread 0.45) piled the same flames into one white-hot ball, so the
    # tongues are now smaller (size 0.72) and keep most of EA's spread (0.85)
    # it2 (xemu vs EA's own system in our engine vs ours): the original's roof flames are TALL thin tongues; drawn as
    # square quads, even EA's own texture made a broad blob here. The tall cut (1:2) and a lower alpha keep the gaps
    out = [block("strawrooffirea", "e2", "fl0", rate=0.75 * f, size=0.72 * f, spread=0.85 * f, lift=40 * f, alpha=0.7,
                 shape="16x32"),
           block("strawrooffirea", "e3", "fl1", rate=0.6 * f, spread=0.85 * f, lift=8 * f),
           # (no white "core": SmallFire's blended white heat blob, scaled up, read as a white-hot ball - eaf3 QA)
           block("smallfire_03", "e2", "gl", size=1.5 * f)]
    if smoke:
        out += [block("strawrooffirea", "e1", "sm", rate=0.30 * f, spread=0.45 * f, alt_smoke=alt),
                block("strawrooffirea", "e0", "smk", rate=0.15 * f, spread=0.3 * f, alt_smoke=alt)]
    return out


def fire_l(alt=False):
    return fire_big(alt)


def wreck(lo=False):
    """EA RUS1_tankFire_01: fireball licks, flames, a ground heat glow, brown low smoke (the black column stays the
    mod's own `col`, which the volumetric smoke replaces on gl2)"""
    r = 0.6 if lo else 1.0
    return [block("tankfire", "e0", "fb", yup=True, rate=r, size=1.3, spread=1.3),
            block("tankfire", "e1", "fl0", yup=True, rate=r, size=1.9, spread=1.6),   # eaf5: bigger, closer to the old wreck flames,
            block("tankfire", "e2", "gl", yup=True),
            block("tankfire", "e3", "sm", yup=True, rate=0.5 * r, spread=1.3),
            # the building-fire body (StrawRoofFireA flames) so a wreck burns like the roofs the user rates "top tier"
            block("strawrooffirea", "e2", "fl1", rate=0.35 * r, size=0.7, spread=0.35, lift=24)]


def fire_beam(rate=1.0, size=1.0, length=1.0, alpha=1.0, lump=1.0, shrink=1.0, vup=1.0, pulse=0.0, fin=1.0, cluster=0.0):
    """[round 6] the BEAM / roof-edge fire = EA RUS1_RoofFire_01 (the burning gable of 1_11 the user rates "top tier"):
    120 small tall tongues a second, 0.8 s each, born along an 80 u LINE on the entity's own up axis (offsetalongaxis z
    -40..+40) and shrinking as they rise. Place it with the beam's angles (pitch / roll turn the line onto the beam; EA's
    gable rafters are pitch -33); the tongues are camera-facing sprites, so they always stand upright.
    length scales the line (and the rate with it, so the tongue density per unit of beam stays EA's)."""
    b, nm = block("rooffire", "e0", "fl", rate=rate * length, size=size, shape=None if REPLICA else "n", alpha=alpha)
    # the emit line follows the ENTITY's angles (smokefire-eng cgame `convfx entityaxis`; without it a tagless
    # emitter's offsetalongaxis is world-aligned and the line stands vertical whatever the beam's angles - eag3 probe)
    b = b.replace("\t\t\tconvfx preroll", "\t\t\tconvfx entityaxis\n\t\t\tconvfx preroll")
    if shrink != 1.0:
        # [round 12] EA's flames at 1:1 width filled 1/3 of xemu's area in our engine (eag8 EAX04 fill 0.049 vs 0.154):
        # suspect the end-scale reading (scalerate -0.91/s takes a tongue to 27 % in its 0.8 s life) - test a gentler one
        b = re.sub(r"scalerate (\S+)", lambda m: "scalerate %.4g" % (float(m.group(1)) * shrink), b)
    if lump != 1.0:
        # [round 11] lumpier emission = more flicker (xemu 0.066 vs ours 0.052): the same particles a second in fewer,
        # bigger bursts (EA's own `emit 30 4` -> 30 / lump bursts of 4 * lump)
        b = re.sub(r"convfx emit (\S+) (\d+)", lambda m: "convfx emit %.4g %d" % (
            float(m.group(1)) / lump, int(round(int(m.group(2)) * lump))), b)
    if vup != 1.0:
        # [round 14] the launch along z (EA's own 1..13 u/s): with smokefire-eng's entityaxis the launch is WORLD-up (only
        # the emit box turns with the beam), so this lifts the tongues off the rafter as xemu's stand off it
        b = re.sub(r"(randvelaxis \S+ \S+ range )(\S+) (\S+)",
                   lambda m: m.group(1) + "%.4g %.4g" % (float(m.group(2)) * vup, float(m.group(3)) * vup), b)
    if fin != 1.0:
        # [round 17] EA's fade-in runs over 73 % of the 0.8 s life, so a tongue is brightest only as it dies; in our engine
        # the gable read dim (core luma 106 vs xemu 159): fin scales the fade-in share (the stock fadein line with it)
        b = _fin(b, fin)
    if pulse > 0:
        # [round 17] the slow breathing of xemu's gable (flicker 0.75 Hz, amplitude 0.066; ours 0.03): smokefire-eng
        # `convfx pulse <hz> <depth>` lets each burst's size follow a smooth noise (an engine without it ignores the line)
        b = b.replace("\t\t\tconvfx entityaxis", "\t\t\tconvfx pulse 0.75 %.3g\n\t\t\tconvfx entityaxis" % pulse)
    if cluster > 0:
        # [round 36] smokefire-eng cgame `convfx cluster <frac>`: one burst's particles share a centre on the line and
        # spread <frac> of it around that - a burst is one flame body, not lump x separate strands (xemu: fewer,
        # solid flames). An engine without it ignores the line
        b = b.replace("\t\t\tconvfx entityaxis", "\t\t\tconvfx cluster %.3g\n\t\t\tconvfx entityaxis" % cluster)
    if length != 1.0:
        b = re.sub(r"(offsetalongaxis range \S+ \S+ range \S+ \S+ range )(\S+) (\S+)",
                   lambda m: m.group(1) + "%.4g %.4g" % (float(m.group(2)) * length, float(m.group(3)) * length), b)
    return [(b, nm)]


# ------------------------------------------------------------------------------------------- every other mod fire / smoke
# The fx_1025 map fires share one template (flame / embers / smoke + light + haze), differing only in the flame scale
# S. They inherit the shared system: S >= 1.6 -> the large (building) fire scaled S / 2.05, else the small fire at
# k = 2.1 * S / 1.15 (coop_fire_m S 1.15 = k 2.1). Light and haze spot kept as they were. Smoke-only tiks keep their
# counts and sizes (the user found gun / impact smoke "way too much" twice) and only change sprite: our soft puffs, a
# random start roll and a slow spin, and EA's alpha curve, instead of a 5 fps flipbook.
MAP_FIRES = ("fire", "firegood", "fancyfire", "inferno", "residual_fire", "t2l4_fire", "tehao_Fire", "tehao_cheapFire",
             "firefill", "fireandsmoke")
SMOKE_ONLY = ("firesmoke", "tehao_fireSmoke", "tehao_fireSmoke_long", "tehao_fireSmoke_superlong", "tehao_thickSmoke",
              "norbigstacksmoke")
PUFF_K = 256.0 / 64.0 * 1.15      # cfx_puff is 256 px, ours 64 px; ours fills a little less of its frame


def _num(body, key, dflt=None):
    m = re.search(r"\n\s*%s ([-0-9.]+)" % key, body)
    return float(m.group(1)) if m else dflt


def smoke_block(name, body):
    """an old cfx_puff block, same density, life, motion and size, on the EA puff recipe"""
    life = _num(body, "life", 5.0)
    alpha = _num(body, "alpha", 0.5)
    fin = (_num(body, "fadein", 0.0) or 0.0) / life
    fout = (_num(body, "fadedelay", life * 0.7)) / life
    col = re.search(r"\n\s*color ([-0-9.]+) ([-0-9.]+) ([-0-9.]+)", body)
    c = [float(col.group(i)) for i in (1, 2, 3)] if col else [0.3, 0.3, 0.3]
    b = re.sub(r"model cfx_puff(_alt)?\.spr", lambda m: "model " + " ".join(
        "cfxe_puff_%s%s.spr" % (k, m.group(1) or "") for k in "abc"), body)
    for key in ("scale", "scalemin", "scalemax"):
        b = re.sub(r"(\n\s*%s )([-0-9.]+)" % key, lambda m: m.group(1) + "%.4g" % (float(m.group(2)) * PUFF_K), b)
    b += "\n\t\t\tangles 0 0 range -180 360\n\t\t\tavelocity 0 0 range -14 28"
    b += ("\n\t\t\tconvfx color %s\n\t\t\tconvfx colorend %s\n\t\t\tconvfx alpha %.3g %.3g %.3g %.3g %.3g"
          % (" ".join("%.3g" % v for v in c * 2), " ".join("%.3g" % (v * 0.8) for v in c * 2),
             alpha, alpha, alpha * 0.6, max(0.08, min(0.45, fin)), max(0.5, min(0.85, fout))))
    return _wrap(name, b)


def blocks_of(src):
    s = open(os.path.join(BASE_EMIT, src + ".tik"), encoding="utf-8").read()
    return s, [(m.group(1), m.group(2)) for m in re.finditer(r"originemitter (\w+)\s*\((.*?)\n\s*\)", s, re.S)]


def map_fires():
    for src in MAP_FIRES:
        s, bl = blocks_of(src)
        S = _num(dict(bl)["flame"], "scale", 1.0)
        fire = fire_big(f=S / 2.05, smoke=False) if S >= 1.6 else fire_s(k=2.1 * S / 1.15)[:4]
        keep = []
        for nm, body in bl:
            if nm in ("lt", "hz"):
                keep.append(_wrap(nm, body))
            elif "cfx_puff" in body:
                keep.append(smoke_block(nm, body))
        # the skelmodel of the original (tehao_Fire draws a campfire log model, fireandsmoke a fire.skd)
        skel = re.search(r"skelmodel (\S+)", s).group(1)
        tik(src + ".tik", "map fire %s (flame scale %.2f) on the shared EA fire system" % (src, S), fire + keep, None,
            skel=skel, head=s)


# [round 45] the game-wide roll-out (PLAN 6c, eafire/fire_inventory_full.json): the mod's fx/ copies of the same
# fx_1025 template (sustainedFire, t2l4_fire under models/fx - the map fires above are models/emitters only)
MAP_FIRES_FX = ("sustainedFire", "t2l4_fire")


def map_fires_fx():
    global BASE_EMIT
    keep_base = BASE_EMIT
    BASE_EMIT = os.path.join(FX, "pak", "models", "fx")
    try:
        for src in MAP_FIRES_FX:
            s, bl = blocks_of(src)
            S = _num(dict(bl)["flame"], "scale", 1.0)
            fire = fire_big(f=S / 2.05, smoke=False) if S >= 1.6 else fire_s(k=2.1 * S / 1.15)[:4]
            keep = [_wrap(nm, body) if nm in ("lt", "hz") else smoke_block(nm, body) for nm, body in bl
                    if nm in ("lt", "hz") or "cfx_puff" in body]
            tik(src + ".tik", "fx fire %s (flame scale %.2f) on the shared EA fire system" % (src, S), fire + keep, None,
                skel=re.search(r"skelmodel (\S+)", s).group(1), head=s, sub="fx")
    finally:
        BASE_EMIT = keep_base


# [round 45] STOCK fires (retail Pak0 / pak1, never overridden by the mod before): the flame emitters of each tik are
# replaced IN PLACE by the shared EA system (same emitter kind, tag and name, so the tik's own animations still switch
# them on) and its flat base-glow blob (bridgeCharge) goes with them - EA's own glow / core layers replace it. Embers,
# smoke and everything else stay the stock blocks. Kind "s" = fire_s(k) flame layers (fl0 / fl1 / core / gl), "big" =
# fire_big(f) without its smoke. k / f sized from the stock flame's world height (image px x scale) against fire_s's
# 18-44 u tongues; checked by eye in the all-types clips (round 47+).
GOG = r"G:/GOG/Medal of Honor - Allied Assault War Chest"
MOD = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "hzm-mohaa-coop-mod"))
STOCK_FIRES = [
    # (tik path, pak, kind, size) - map users in fire_inventory_full.json
    ("models/miscobj/cube_CampFire.tik", "maintt/pak1.pk3", "s", 1.0),            # e2l1 camp fire (flames 38-64 u x 0.52)
    ("models/vehicles/CG4Aglider_Bombed_fire.tik", "maintt/pak1.pk3", "big", 0.55),  # e2l1 crashed glider
    ("models/animate/adam-firefill.tik", "main/Pak0.pk3", "s", 1.6),              # m6l3c / e fill fires
    ("models/animate/inferno.tik", "main/Pak0.pk3", "s", 1.2),                    # m6l3c
    ("models/animate/inferno_nosmoke.tik", "main/Pak0.pk3", "s", 1.2),            # m6l3c
    ("models/emitters/firescreen.tik", "main/Pak0.pk3", "s", 1.4),                # a screen of fire (fire_ring)
    # the m2l3 Norway finale's hole fires (finale_m2l3_cine.scr cin_fx; loose in the mod tree = pinned shadows in
    # docs/tools/assets/fx/fx_pak_manifest.json - the coop_fx pak copy wins)
    ("models/emitters/coop_fin_fire_big.tik", "mod:", "big", 1.0),
    ("models/emitters/coop_fin_fire_m.tik", "mod:", "big", 0.7),
    ("models/emitters/coop_fin_fire_s.tik", "mod:", "s", 2.0),
    # C47_Collision_fireSpare: one-shot originspawn bursts of the crash (an explosion, Phase 2's), not a sustained fire
]
STOCK_FLAME = re.compile(r"\bmodel\s+(cfx_fin_flame\w*|campfire_0\d|senn_fire1|sharpflame|fire_ring2?|c47skytrain_fiery|c47_fire2smoke\w*|"
                         r"grenadefire)\.spr", re.I)
STOCK_BASEGLOW = re.compile(r"\bmodel\s+bridgecharge\.spr", re.I)


def _emitter_spans(t):
    """(start, end, kind, args) of every tagemitter / originemitter block of a tik's text; // comments ignored"""
    out = []
    for m in re.finditer(r"(?im)^[ \t]*(tagemitter|originemitter)[ \t]+([^\n(]*)", t):
        i = t.find("(", m.end())
        if i < 0:
            continue
        depth, j = 0, i
        while j < len(t):
            c = t[j]
            if c == "/" and t[j:j + 2] == "//":
                j = t.find("\n", j)
                if j < 0:
                    break
                continue
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        args = re.sub(r"//.*", "", m.group(2)).split()
        out.append((m.start(), j + 1, m.group(1).lower(), args))
    return out


def stock_fires():
    import zipfile
    for path, pak, kind, size in STOCK_FIRES:
        if pak == "mod:":
            t = open(os.path.join(MOD, *path.split("/")), encoding="latin-1").read().replace("\r\n", "\n")
        else:
            t = zipfile.ZipFile(os.path.join(GOG, pak)).read(path).decode("latin-1").replace("\r\n", "\n")
        new = fire_s(k=size)[:4] if kind == "s" else fire_big(f=size, smoke=False)
        done, parts, last = set(), [], 0
        for a, b, k, args in _emitter_spans(t):
            body = t[a:b]
            if not (STOCK_FLAME.search(body) or STOCK_BASEGLOW.search(body)):
                continue
            parts.append(t[last:a])
            last = b
            # ONE EA system per tik (per tag of a tagemitter), at its first flame block: the glider names its base, two
            # flame layers separately (fireBase / Flame01 / Flame03) and one system per name tripled the fire
            key = (k, args[0] if k == "tagemitter" and args else "")
            if key in done:
                continue
            done.add(key)
            hdr = "%s %s" % (k, " ".join(args))
            for txt, _nm in new:
                parts.append(re.sub(r"^originemitter \S+", hdr, txt, count=1) + "\n\t\t")
        parts.append(t[last:])
        out = ("// GENERATED by docs/proposals/smokefire_2026-11-24/tools/gen_eafire_tiks.py stock_fires - do not edit.\n"
               "// [smoke&fire replica roll-out] %s: its flame layers on the shared EA fire system (%s %.2f), rest stock\n"
               % (path, kind, size)) + "".join(parts)
        caches = sorted({m.group(1) for m in re.finditer(r"\bmodel\s+(cfxe_\S+\.spr)", out)})
        out = re.sub(r"(\n[ \t]*client[ \t]*\n[ \t]*\{)", lambda m: m.group(1) + "".join(
            "\n\t\tcache %s" % c for c in caches), out, count=1)
        if not done:
            raise SystemExit("stock_fires: no flame emitter replaced in " + path)
        dst = os.path.join(OUT, *path.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        _write(dst, out)
        print("gen_eafire_tiks: stock", path, len(done), "emitter group(s) on EA", kind, size)


# [round 57] SPREAD fires hug the fuel (coordinator on it50: "separate flame pillars standing on bare cobbles"): a GROUND
# fire is the small fire's flame layers in a WIDE, LOW emit box - x / y spread by `wide`, the box's height x0.3, the
# tongues smaller (size) and more of them (rate x wide), no lift - a creeping band of short flames on grass / leaves.
# Wood builds up (the s -> m -> l tiks); grass stays a ground fire (g_s small patch, g_m the grown band).
GROUND = {"s": dict(k=0.8, wide=2.2, size=0.7), "m": dict(k=1.1, wide=3.4, size=0.75)}


def _xyz_mul(v, kx, kz):
    """scale the x / y fields of an `offsetalongaxis` value by kx and the z field by kz"""
    toks = v.split()
    out, f = [], 0
    i = 0
    while i < len(toks):
        k = kx if f < 2 else kz
        if toks[i] == "range":
            out += ["range", "%.4g" % (float(toks[i + 1]) * k), "%.4g" % (float(toks[i + 2]) * k)]
            i += 3
        else:
            out.append("%.4g" % (float(toks[i]) * k))
            i += 1
        f += 1
    return " ".join(out)


def ground_fire(k, wide, size):
    out = []
    for txt, nm in fire_s(k=k)[:4]:
        if nm in ("fl0", "fl1"):
            txt = re.sub(r"(offsetalongaxis )([^\n]+)", lambda m: m.group(1) + _xyz_mul(m.group(2), wide, 0.3), txt)
            txt = re.sub(r"(scalem(?:in|ax) )(\S+)", lambda m: m.group(1) + "%.4g" % (float(m.group(2)) * size), txt)
            txt = re.sub(r"spawnrate (\S+)", lambda m: "spawnrate %.4g" % (float(m.group(1)) * wide), txt)
            txt = re.sub(r"convfx emit (\S+) (\d+)", lambda m: "convfx emit %.4g %s" % (float(m.group(1)) * wide, m.group(2)), txt)
            txt = re.sub(r"\n\s*offset [^\n]*", "", txt)          # no lift: the band sits on the fuel
        elif nm == "gl":
            txt = re.sub(r"(scalem(?:in|ax) )(\S+)", lambda m: m.group(1) + "%.4g" % (float(m.group(2)) * wide * 0.8), txt)
        out.append((txt, nm))
    return out


def ground_fires():
    for st, g in GROUND.items():
        tik("coop_fs_fire_g_%s.tik" % st, "firespread GROUND fire %s (grass / leaves: low, wide band; unlit)" % st,
            ground_fire(**g))


# [round 45] the retail MESH fire (models/animate/fire.tik: fire.skd = three crossed animated planes, ~144 u wide x
# 128 u tall; m5l1a, m6l3c / e "Fire needed for end of Schmertzen") becomes the shared EA large fire on a dummy, with
# the emitters switched on by its own idle animation (an animate entity never plays `start`)
MESH_FIRES = [("models/animate/fire.tik", "big", 0.9)]
MESH_TIK = """TIKI
// GENERATED by docs/proposals/smokefire_2026-11-24/tools/gen_eafire_tiks.py mesh_fires - do not edit.
// [smoke&fire replica roll-out] %s: the retail fire mesh replaced by the shared EA fire system (%s %.2f)
setup
{
	scale 1
	path models/fx/dummy
	skelmodel dummy3.skd
}

init
{
	server
	{
		classname animate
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
	{
		client
		{
%s		}
	}
}
"""


def mesh_fires():
    for path, kind, size in MESH_FIRES:
        bl = fire_s(k=size)[:4] if kind == "s" else fire_big(f=size)
        body = "".join(t for t, _n in bl)
        on = "".join("\t\t\tentry emitteron %s\n" % n for _t, n in bl)
        dst = os.path.join(OUT, *path.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        _write(dst, MESH_TIK % (path, kind, size, body, on))
        print("gen_eafire_tiks: mesh", path, len(bl), "emitters")


def smoke_tiks():
    for src in SMOKE_ONLY:
        s, bl = blocks_of(src)
        parts = [smoke_block(nm, body) if "cfx_puff" in body else _wrap(nm, body) for nm, body in bl]
        tik(src + ".tik", "smoke %s: our soft puffs, rolled and spun, EA alpha curve (counts unchanged)" % src, parts,
            None, skel=re.search(r"skelmodel (\S+)", s).group(1), head=s)


def body_fire(k=1.0, rate=0.8):     # k 1 = the small fire size: 18-44 u tongues (the old torso flames were 28-49 u)
    """a burning man (burning.scr): the small fire's flame layers at body size, a thin smoke - no ground glow"""
    return [block("smallfire_03", "e3", "fl1", size=k, spread=k, rate=rate),
            block("smallfire_03", "e0", "fl0", size=k * 1.2, spread=k, rate=rate * 0.7),
            block("smallfire_03", "e1", "core", size=k * 1.3, spread=k, rate=rate * 0.6),
            block("strawrooffired", "e1", "sm", rate=0.08, size=0.5, spread=0.15)]


# [round 36] the burning man's torso read faint at 280 u (rounds 11 / 28): TORSO sets its body flames (body_fire k /
# rate) and its short vertical beam line (rate / size / cluster); the beam keeps BEAM's lump / vup / pulse / fin
# round 37 (burn36, m6l2b night, still burn36_T1_01_torso_6000.jpg): "c" adopted - reads as a burning body at 280 u
TORSO = dict(k=1.5, rate=1.75, beam_rate=1.2, beam_size=1.1, cluster=0.3)


def torso(**kw):
    t = dict(TORSO, **kw)
    return (body_fire(k=t["k"], rate=t["rate"])
            + fire_beam(rate=t["beam_rate"], size=t["beam_size"], length=0.6, lump=BEAM["lump"], vup=BEAM["vup"],
                        pulse=BEAM["pulse"], fin=BEAM["fin"], cluster=t["cluster"])
            + [_wrap("lt", "\n\t\t\tfirelight 1.0 0.5 0.18 260 0.22\n\t\t\toffset 0 0 10")])


def ea_ab(out, size=1.0, rate=1.0, alpha=1.0, lump=1.0, shrink=1.0, vup=1.0, pulse=0.0, fin=1.0, cluster=0.0):
    """TEST ONLY (never in pak_fire): our beam fire under the converted 1_11 RoofFire package names, so the A/B on
    coop_ea_1_11 draws ours on the very gable the xemu reference shows (a later pak replaces the converted tik)"""
    for k in (1, 2, 3):
        tik("ea_1_11_rus1_rooffire_%02d_1.tik" % k, "A/B: coop_fire_beam under the EA RoofFire_%02d name" % k,
            fire_beam(rate=rate, size=size, alpha=alpha, lump=lump, shrink=shrink, vup=vup, pulse=pulse, fin=fin,
                      cluster=cluster), out=out)


def main():
    import sys
    if "--ea-ab" in sys.argv:
        i = sys.argv.index("--ea-ab")
        ea_ab(sys.argv[i + 1], *[float(x) for x in sys.argv[i + 2:i + 11]])
    tik("coop_fire_beam.tik", "beam / roof-edge fire = EA RoofFire_01 (a line of tall tongues; angles = the beam)",
        fire_beam(**BEAM))
    tik("coop_fire_s.tik", "small fire = EA SmallFire_03", fire_s(), "coop_fire_s.tik")
    tik("coop_fire_m.tik", "medium fire = EA SmallFire_03 x1.6", fire_m(), "coop_fire_m.tik")
    tik("coop_fire_l.tik", "large fire = EA StrawRoofFireA (footprint x0.45)", fire_l(), "coop_fire_l.tik")
    tik("coop_wreck.tik", "burning wreck = EA tankFire + building-fire body", wreck(), "coop_wreck.tik")
    tik("coop_wreck_lo.tik", "burning wreck, distant LOD = EA tankFire x0.6 rate", wreck(lo=True), "coop_wreck_lo.tik")
    # firespread copies (PLAN 6b rules, gen_fs_fire.py): smoke on the *_alt puffs (hidden where the fire-smoke volume
    # runs), light radius per stage, unlit copies, indoor = fainter and fewer flames
    for stage, mk, rad in (("m", fire_m, (240, 180)), ("l", fire_l, (320, 260))):
        for suf, r in (("", rad[0]), ("_in", rad[1])):
            bl = mk(alt=True)
            if suf:
                bl = [(re.sub(r"spawnrate ([0-9.]+)", lambda m: "spawnrate %.4g" % (float(m.group(1)) * 0.6), t), n)
                      if n.startswith("fl") else (t, n) for t, n in bl]
            src = "coop_fire_%s.tik" % stage
            tik("coop_fs_fire_%s%s.tik" % (stage, suf), "firespread %s%s (smoke on *_alt)" % (stage, suf), bl, src, light=r)
            hz = [(t, n) for t, n in extra_blocks(src) if n == "hz"]          # unlit keeps the haze spot
            tik("coop_fs_fire_%s%s_nl.tik" % (stage, suf), "firespread %s%s UNLIT" % (stage, suf), bl + hz, None)
    map_fires()
    map_fires_fx()
    stock_fires()
    mesh_fires()
    ground_fires()
    smoke_tiks()
    # burning soldiers: the shared body fire (burning.scr spawns coop_burn_torso / coop_burn_limb). No light here: the
    # torso carries burn_p0_pak.py's own light; burn_p0_pak.py ships these two files when they exist (PLAN 6c hand-off)
    tik("coop_burn_torso.tik", "burning man, torso = shared EA fire at body size (light = burn_p0_pak.py's)", torso())
    tik("coop_burn_limb.tik", "burning man, limb = shared EA fire, smaller", body_fire(k=0.6, rate=0.5)[:3])
    os.makedirs(os.path.join(OUT, "scripts"), exist_ok=True)
    _write(os.path.join(OUT, "scripts", "coop_fx_eafire.shader"), shaders())
    char_assets()


# [6c stage 4] CHARRING: what a fire leaves behind. coop_fs_char.tik drops ONE burnt-ground decal (coop_char: the
# smokefire-eng cgame picks one of gen_char.py's four variants, rotates / sizes it, keeps it coop_charTime 300 s, at
# most coop_charMax 24); coop_fs_charlt.tik is a CHAR LIGHT - a dynamic light of NEGATIVE colour (gl2 lights add
# albedo x colour x falloff, so it subtracts): every surface within its radius - ground, walls, crates, hay, a wreck,
# a corpse - reads soot-darkened toward the burnt spot. firespread.scr spawns both when a fire burns out.
CHAR_DECAL = ("TIKI\n// GENERATED by docs/proposals/smokefire_2026-11-24/tools/gen_eafire_tiks.py char_assets - do not edit.\n"
              "// [smoke&fire 6c stage 4] burnt ground: one decal drop (coop_char*, %d u)\nsetup\n{\n\tscale 1.0\n"
              "\tpath models/fx/dummy\n\tskelmodel dummy3.skd\n}\n\ninit\n{\n\tserver\n\t{\n\t\tclassname effectentity\n"
              "\t\tnotsolid\n\t\trendereffects +dontdraw\n\t}\n}\n\nanimations\n{\n\tidle dummy3.skc\n\tstart dummy3.skc\n\t{\n"
              "\t\tclient\n\t\t{\n\t\t\tenter originspawn\n\t\t\t(\n\t\t\t\tmodel cfxe_glow_a.spr\n\t\t\t\tcount 1\n"
              "\t\t\t\toffset 0 0 24\n\t\t\t\trandvel 0 0 -600\n\t\t\t\taccel 0 0 -800\n\t\t\t\tlife 0.6\n\t\t\t\tscale 0.01\n\t\t\t\talpha 1\n\t\t\t\tcollision\n"
              "\t\t\t\tbouncedecal 1 0\n\t\t\t\tdecalshader coop_char\n\t\t\t\tdecalradius %d\n\t\t\t\tdietouch\n\t\t\t)\n"
              "\t\t}\n\t}\n}\n")
# round 53: -0.3 / 170 u darkened a bench 15 % at night, -0.55 / 200 u 10 % over the spot; round 54 -0.9 / 210 u.
# The dropped particle's alpha becomes the DECAL's alpha: alpha 0.01 drew an invisible mark (round 53) -> alpha 1, scale 0.01
# round 58: with the engine CHAR pass the colour's mean is the multiply strength (0.6 = 60 % darker at the centre)
CHAR_LIGHT = dict(rgb=(-0.55, -0.55, -0.55), radius=200)   # round 66: objects full, ground 35 % (char pass v2)


def char_assets():
    import subprocess
    import sys
    tex = os.path.join(OUT, "textures", "coop_fx", "fire")
    subprocess.run([sys.executable, os.path.join(HERE, "gen_char.py"), tex, "--px", "512", "--n", "4"], check=True)
    sheet = os.path.join(tex, "char_sheet.jpg")
    if os.path.isfile(sheet):
        os.remove(sheet)                                  # QA sheet: not shipped
    sh = ["// GENERATED by docs/proposals/smokefire_2026-11-24/tools/gen_eafire_tiks.py char_assets - do not edit.\n"
          "// [smoke&fire 6c stage 4] burnt-ground decals (gen_char.py, our own procedural art); same blend as coop_scorch.\n"
          "// coop_char = the name a tik drops (smokefire-eng cgame swaps in a random coop_char_a..d).\n\n"]
    for nm, t in [("coop_char", "a")] + [("coop_char_%s" % k, k) for k in "abcd"]:
        sh.append("%s\n{\n\tpolygonOffset\n\t{\n\t\tmap textures/coop_fx/fire/char_%s.tga\n\t\tblendFunc blend\n"
                  "\t\trgbGen vertex\n\t\talphaGen vertex\n\t}\n}\n\n" % (nm, t))
    _write(os.path.join(OUT, "scripts", "coop_fx_char.shader"), "".join(sh))
    os.makedirs(os.path.join(OUT, "models", "emitters"), exist_ok=True)
    for suf, r in (("", 110), ("_s", 70)):
        _write(os.path.join(OUT, "models", "emitters", "coop_fs_char%s.tik" % suf), CHAR_DECAL % (r, r))
    c = CHAR_LIGHT
    tik("coop_fs_charlt.tik", "char light: a NEGATIVE dynamic light soot-darkens everything near a burnt-out fire",
        [_wrap("cl", "\n\t\t\tdlight %.2f %.2f %.2f %d\n\t\t\toffset 0 0 24" % (c["rgb"] + (c["radius"],)))])
    print("gen_eafire_tiks: char assets (4 decals, coop_fs_char / _s, coop_fs_charlt)")


if __name__ == "__main__":
    main()
