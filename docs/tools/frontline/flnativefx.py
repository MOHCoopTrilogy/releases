#!/usr/bin/env python3
"""flnativefx.py - the Frontline effects the GAME EXECUTABLE plays itself (no level record names them), drawn with the
disc's own particle templates on a converted disc map only [discfx 2026-12-01, FIDELITY FX2]. Our code, stdlib only;
runs on the PLAYER's PC inside the converter, output only into the player's own converted level pak.

Decoded from the player's own DEFAULT.XBE (H:/hzm_work/discfx/tools: hashrefs.py, callers.py; FIDELITY FX2 / FX3):
  * Grenade / rocket blast: one native function 0x96fe0(pos, ground, alt), called twice from the projectile update
    0x97110 (one projectile class, vtable 0x138e40, serves the grenade and the Panzerschreck rocket). It spawns
        alt == 0: GrenadeShrap, GrenadeSmoke, GrenadeExplosion, and GrenadeBlast only when `ground` is set
        alt != 0: GrenadeShrapALT, GrenadeSmokeALT, GrenadeExplosionALT, GrenadeBlastALT (always)
    then the light template 9bce1511 (0x970ce). `alt` = the byte 0x2fa363, written only by the bonus-menu cheat
    switch 0x7ba60 (cheat slot 0, `== 2` = on); the same byte turns every bullet into the Photon template (0x9603d).
    So in normal play the plain set plays and *ALT / Photon never do: they are the cheat's look (red / yellow / blue
    colours). `ground` = projectile flag bit 0 (+0x208; the physics step 0x96ba0 zeroes the velocity when it is set,
    i.e. resting / touching the ground) at the first call, the +0x90 timer still above 0 at the second. GrenadeBlast
    is a dirt throw (33 particles, gravity -11.7 m/s^2) - the ground part of the blast.
    MOHAA's blast (cg_parsemsg CG_MakeExplosionEffect) plays the base effect always and a surface effect only when the
    ground is within 64 u (in water the water effect alone, on snow the snow effect alone) - the same split: base =
    Shrap + Smoke + Explosion, each ground surface = Blast, water = base, snow = base + Blast. Each twin keeps the
    stock tik's own sound lines (the blast sound is not this decode's) and the base twins one light block for the
    fxmap's fxlight line (the 9bce1511 light) to take over.
  * Bullet impact on the world: 0x6f6d0. A hit triangle's collision material m (the .cdb material record, 12 bytes:
    +0 flags, +2 s16 decal class, +4 u16, +8 u32 the IMPACT TEMPLATE = CRC32 of its name, 0 = none) spawns that
    template at the hit, turned to the surface (z = the normal), when the shooter is the player (vtable slot 0x138,
    non-zero only on the player class) or material flag bit 0 is set (0xa9a30). -> fxmap hitsfx per material, keyed
    on the converted collision shader textures/common/fl_coll_m<m>* (flconvert). DEVIATION (listed, FIDELITY FX3):
    MOHAA plays an impact for every bullet, the disc only for the player's (and for bit-0 materials).
  * Muzzle puff: 0x655af, the firing gun's own template (+0x3524), MuzzlePuff when it has none, every shot unless
    the byte 0x1b9635 is set. -> fxmap muzzlesfx (every volley; OFF since FX3e, MUZZLE_DISC). MuzzlePuff_MG (0x64221, the mounted MG42 when its
    user is not the player) is not split out: MOHAA's bullet event does not tell a turret from a hand gun.
  * Not wired (FIDELITY FX3): BulletHit / Bullet_Sparks_One / _Two (0x6de40: a player bullet on an object of that
    class - 30 % BulletHit, then twice 65 % One else Two), EnemyHit (0x58657, a player bullet on a soldier: the mod's
    blood stays, user ruling), Sparks (0x59f6c, a player bullet on another object class), BazookaTrail (the rocket's
    trail, 0x9845a). A MOHAA bullet hit on a model reports no disc material, so none of these has a key yet.
"""
import struct
import zlib

import flpfx
import shpx

GRENADE_BASE = ("GrenadeShrap", "GrenadeSmoke", "GrenadeExplosion")
GRENADE_GROUND = ("GrenadeBlast",)
# MOHAA's blast effects -> the disc parts each one stands for (CG_MakeExplosionEffect, see the docstring)
GROUND_SURFS = ("paper", "wood", "metal", "stone", "dirt", "grass", "mud", "gravel", "sand", "foliage", "carpet")
BLAST_MAP = dict([("grenexp_base", GRENADE_BASE), ("bazookaexp_base", GRENADE_BASE),
                  ("grenexp_water", GRENADE_BASE), ("grenexp_snow", GRENADE_BASE + GRENADE_GROUND),
                  ("bazookaexp_dirt", GRENADE_GROUND), ("bazookaexp_stone", GRENADE_GROUND),
                  ("bazookaexp_snow", GRENADE_GROUND)]
                 + [("grenexp_" + s, GRENADE_GROUND) for s in GROUND_SURFS])
# [post95 2026-12-02] impact templates held back (their materials keep the stock MOHAA impact: no hitsfx line), each a
# look the user's QA rule rejects and no reference frame settles yet (FIDELITY FX3, listed deviation):
#   SmallPlume_A / SmallPlume_B - the dirt / grass plume (1_1 m5 / m6 and the same templates on 1_3): its sprite is an
#   opaque dirt clod, 42-57 of them start on one point at the template's colour (0-67 / 255, near black) and full
#   opacity, up to ~1 m wide under the size reading the placed smoke settled -> a dark, nearly solid ball at night
#   (discfx stills coop_fl_1_1 zoom_muzzle.jpg). Needs the emulator's frame of a bullet in dirt before it comes back.
HIT_OFF = ("SmallPlume_A", "SmallPlume_B")
HIT_DISC = False    # [user 2026-12-02] the disc's bullet impacts off, the mod's own everywhere (FX3d)
MUZZLE_DISC = False  # [user 2026-12-03] the disc's muzzle puff off for EVERY shooter (enemies too), the mod's own smoke (FX3e)
X = None        # flpack.build sets the world transform here (flconvert.Xform: .s units per metre, .m mirror)
LIGHT_STUB = ["\t\tsfx blockdlight 300 0.3", "\t\t(", "\t\t\tcolor 1.0 0.8 0.6", "\t\t)"]


def _sprites(L, level):
    """{sprite offset: (shader base, width)} - the names flpfx.write_sprites gives (it runs earlier in the same pack)"""
    d = L._bpd()
    o2, n2 = L.bpd_sections()[2]
    out = {}
    for off in struct.unpack_from("<%dI" % n2, d, o2):
        try:
            im = next(shpx.decode(d, off))
        except Exception:      # noqa: BLE001 - flpfx left it out as well
            continue
        out[off] = ("fl%s_pfx%d" % (level.replace("_", ""), off), im["w"])
    return out


def _block(f, spr, X, axis, name):
    """one template -> the lines of an "sfx originspawn ( ... )" burst (flpfx's readings and numbers). axis: False =
    world axes (a blast: MOHAA hands it the up vector), True = the effect's own axes with the disc's z along the
    effect's forward (the surface normal / the shot) and x, y across it"""
    s, m = X.s, (-1.0 if X.m < 0 else 1.0)
    shader, px = spr
    if flpfx.is_fire(name, f):
        shader += "_addfire" if f["blend"] == 1 else "_fire"
    elif f["blend"] == 1:
        shader += "_add"
    opt = flpfx.TEMPLATE_READING.get(name)
    life = f["life"] if f["life"] > 0 else 1.0
    k = dict(flpfx.READING, **(opt or {}))["size"]
    s0 = [v * k * s / float(px) for v in f["size0"]]
    s1 = [v * k * s / float(px) for v in f["size1"]]
    a0, a1 = sum(s0) / 2.0, sum(s1) / 2.0
    srate = (a1 / a0 - 1.0) / life if a0 > 0 else 0.0
    rgb, alpha, fd, rate = flpfx.look(f, opt)
    dur = f["dur"] if f["dur"] > 0 else 0.1
    count = max(1, int(round(max(0.1, rate) * dur)))

    def ax(rng, i):
        lo, hi = rng[i]
        if i == 1 and m < 0:
            lo, hi = -hi, -lo
        return flpfx._rv(lo, hi, s)
    order = (2, 0, 1) if axis else (0, 1, 2)
    em = ["count %d" % count, "model %s.spr" % shader, "color %.2f %.2f %.2f" % tuple(rgb), "alpha %.2f" % alpha,
          "life %.2f" % life, "scalemin %.3f" % max(0.001, min(s0)), "scalemax %.3f" % max(0.001, max(s0))]
    if abs(srate) > 0.0005:
        em.append("scalerate %.4f" % srate)
    em.append(("offsetalongaxis " if axis else "offset ") + " ".join(ax(f["box"], i) for i in order))
    em.append(("randvelaxis " if axis else "randvel ") + " ".join(ax(f["vel"], i) for i in order))
    acc = (f["acc"][0] * s, f["acc"][1] * s * m, f["acc"][2] * s)
    if any(abs(c) > 0.05 for c in acc):
        em.append("accel %.1f %.1f %.1f" % acc)
    spin = max(abs(f["spin"][0]), abs(f["spin"][1])) * 57.2958
    if spin > 0.5:
        em.append("avelocity 0 0 crandom %.0f" % spin)
    if fd < 0.999:
        em.append("fadedelay %.2f" % (fd * life))
    return shader, ["\t\t// %s (%08x)" % (name, f["hash"]), "\t\tsfx originspawn", "\t\t("] + \
        ["\t\t\t" + x for x in em] + ["\t\t)"]


def _sfx_tik(parts, note, extra=()):
    """parts: [(shader, block lines)] -> an effect tiki in the stock special-effect form (models/fx/bh_wood_lite.tik)"""
    caches = sorted({"\t\tcache %s.spr" % sh for sh, _b in parts})
    body = [ln for _sh, b in parts for ln in b]
    return "\n".join(["TIKI",
                      "// GENERATED on this PC by docs/tools/frontline/flnativefx.py from the particle templates on the",
                      "// player's own disc (%s). Regenerated by the converter." % note,
                      "setup", "{", "\tscale 1.0", "\tpath models/fx/dummy", "\tskelmodel dummy2.skd", "}", "",
                      "init", "{", "\tserver", "\t{", "\t}", "\tclient", "\t{"] + caches + list(extra) + body +
                     ["\t}", "}", ""])


def _stock_sounds(mohaa_base, stock):
    """the live "sfx sound" / "sfx stopsound" lines of the effective stock tik (the blast sound stays the map's own)"""
    try:
        import eaprops
        b = eaprops.effective_file(mohaa_base, stock) if mohaa_base else None
    except Exception:      # noqa: BLE001
        b = None
    out = []
    for ln in (b or b"").decode("latin-1").split("\n"):
        live = ln.split("//")[0].strip()
        if live.lower().startswith(("sfx sound", "delayedsfx")) and " sound " in (" " + live.lower() + " "):
            out.append("\t\t" + live)
    return out


def build(L, X, files, level, mohaa_base, log=print):
    """-> fxmap lines (sfx / hitsfx / muzzlesfx) for fx/byo/coop_fl_<level>.fxmap, [] when the level has no templates.
    Writes models/fx/fl_<level>_*.tik into files."""
    try:
        tpl = flpfx.templates(L)
        spr = _sprites(L, level)
    except Exception as e:      # noqa: BLE001 - never fails the conversion: the stock effects stay
        log("flnativefx: templates not read (%s); stock effects stay" % e)
        return []
    byname = {nm: (h, raw) for h, (nm, raw) in tpl.items()}
    lines = ["// [discfx] effects the disc's game code plays itself (flnativefx): blasts, bullet impacts per collision",
             "// material, the muzzle puff"]

    def part(name, axis):
        if name not in byname:
            return None
        f = flpfx.fields(byname[name][1])
        if f["sprite"] not in spr:
            return None
        return _block(f, spr[f["sprite"]], X, axis, name)

    # blasts
    nb = 0
    for stock, names in sorted(BLAST_MAP.items()):
        parts = [p for p in (part(n, False) for n in names) if p]
        if len(parts) != len(names):
            log("flnativefx: %s keeps the stock look (a template of %s is not on this level)" % (stock, "/".join(names)))
            continue
        extra = _stock_sounds(mohaa_base, "models/fx/%s.tik" % stock)
        if names[0] == GRENADE_BASE[0]:
            extra += LIGHT_STUB
        rel = "models/fx/fl_%s_%s.tik" % (level, stock)
        files[rel] = _sfx_tik(parts, "native blast 0x96fe0: " + " + ".join(names), extra).encode("latin-1")
        lines.append("sfx %s.tik %s" % (stock, rel))
        nb += 1

    # bullet impacts per collision material (.cdb material record +8)
    nh = 0
    cdb = L.files.get("%s_C.cdb" % level)
    # [user 2026-12-02 "the smoke when you hit shit with your gun on frontline also looks awful, lets leave that out and
    # default to the mods"] no hitsfx lines at all: every surface keeps the mod's own bullet impact (FL FIDELITY FX3d,
    # user ruling). HIT_DISC = True brings the disc's per-material impacts back.
    if not HIT_DISC:
        cdb = None
    if cdb and len(cdb) >= 0x38:
        n, off = struct.unpack_from("<I", cdb, 32)[0], struct.unpack_from("<I", cdb, 52)[0]
        made = {}
        for i in range(n):
            if off + 12 * i + 12 > len(cdb):
                break
            h = struct.unpack_from("<I", cdb, off + 12 * i + 8)[0]
            key = "textures/common/fl_coll_m%d" % i
            if h == 0:
                lines.append("hitsfx %s -" % key)
                continue
            if tpl.get(h, (None,))[0] in HIT_OFF:
                if h not in made:
                    made[h] = None
                    log("flnativefx: material %d's impact %s held back (HIT_OFF); the stock impact stays" % (i, tpl[h][0]))
                continue
            if h not in made:
                made[h] = None
                nm = tpl.get(h, (None,))[0]
                p = part(nm, True) if nm else None
                if p:
                    rel = "models/fx/fl_%s_hit_%08x.tik" % (level, h)
                    files[rel] = _sfx_tik([p], "native bullet impact 0x6f6d0: material template " + nm).encode("latin-1")
                    made[h] = rel
            if made[h]:
                lines.append("hitsfx %s %s" % (key, made[h]))
                nh += 1
            else:
                log("flnativefx: material %d's impact template %08x has no sprite here; the stock impact stays" % (i, h))

    # the muzzle puff
    # [user 2026-12-03 "it appears that they still fire obnoxious smoke"] no muzzlesfx line: every shooter (own first-person
    # shots already skipped it, FX3c) keeps the mod's own muzzle smoke (cgame CG_HzmByoMuzzleSfx -2), as FX3d did for the
    # impacts (FL FIDELITY FX3e, user ruling). MUZZLE_DISC = True brings the disc's MuzzlePuff back.
    p = part("MuzzlePuff", True) if MUZZLE_DISC else None
    if p:
        rel = "models/fx/fl_%s_muzzlepuff.tik" % level
        files[rel] = _sfx_tik([p], "native muzzle puff 0x655af: MuzzlePuff").encode("latin-1")
        lines.append("muzzlesfx %s" % rel)
    log("flnativefx: %d blast twins, %d material impacts, muzzle puff %s" % (nb, nh, "yes" if p else "no"))
    return lines


if __name__ == "__main__":      # offline check: python flnativefx.py <iso> <level> -> prints the fxmap lines
    import sys
    import flcore
    import flpack
    D = flcore.Disc(sys.argv[1])
    Lv = flcore.Level(D, sys.argv[2])
    out = {}

    class _X:
        s, m = 52.0, -1.0
    for ln in build(Lv, _X, out, sys.argv[2], None):
        print(ln)
    for k in sorted(out):
        print(k, len(out[k]))
    _ = (zlib, flpack)
