"""eanativefx.py - European Assault bullet impacts per collision type, drawn with the disc's own particle systems on a
converted disc map only [discfx 2026-12-01, EA FIDELITY FX1]. Our code, stdlib only; runs on the PLAYER's PC inside the
converter (eabyofx.build), output only into the player's own level pak.

Decoded from the user's own disc (H:/hzm_work/discfx/tools/ea_hits.py, ea_xbe.py):
  * The .cdb type table (sec8, 16-byte entries; eabyofx._cdb_types) names each collision type's impact particle at
    +12 (CRC32 of the ProcParticleType name, original case). 1_11: 1 / 5 WoodSolid / WoodHollow RUS_Wood01, 3 Concrete
    RUS_Stone02, 7 Concrete RUS_Concrete01, 4 / 10 Metal RUS_Spark02, 6 SandDry RUS_Sand01, 8 / 11 Snow RUS_Snow01,
    9 GlassShatter RUS_Wood01 (as on the disc), 0 / 2 none. None of these systems is placed by any package: the game
    code plays them, at the hit, turned to the surface (their launch velocity is +z only: z = the normal).
  * flconvert (0.7.40) gives each step surface ONE collision shader, textures/common/fl_collision_<surface>, so two
    types of one surface share a key. Wood, metal and snow pairs name the same system; rock does not (3 Stone02 /
    7 Concrete01): the type with the larger collision area keys the rock shader (as eabyofx elects the rock decal) and
    the other is listed as a deviation (FIDELITY FX1). Glass keeps the disc's Wood01.
  * The trigger rule (whose bullets make an impact) is not decoded for EA; MOHAA plays one for every bullet.
  * The stick grenade's blast is not here: it is the RUS_grenade_02 package its ThrownBulletType names, played by the
    map script on the engine's projectile delegate (eapack 0.7.59). The XBE also fills an 8-slot table with grenade_1..7
    (0x186545, CRC32 immediates) for a class not traced here; grenade_1, 2, 4-7 stay unplaced (listed, FX1).
"""
import re
import zlib

import eafx

CDB_FAMILY = {1: "wood", 5: "wood", 3: "rock", 7: "rock", 4: "metal", 10: "metal", 6: "sand", 8: "snow", 11: "snow",
              9: "glass"}      # flconvert 0.7.40 _sf: the step surface each .cdb type's collision shader carries


class _X:
    def __init__(self, s):
        self.s, self.m = s, 1.0


def _args3(rest):
    """'a range b c d' -> ['a', 'range b c', 'd'] (an eafx axis argument is a number or 'range lo span')"""
    t = rest.split()
    out, i = [], 0
    while i < len(t) and len(out) < 3:
        if t[i] == "range" and i + 2 < len(t):
            out.append(" ".join(t[i:i + 3]))
            i += 3
        else:
            out.append(t[i])
            i += 1
    return out if len(out) == 3 else None


def spawn_block(txt, count, name):
    """an eafx originemitter block -> the lines of an "sfx originspawn" burst: the same stock commands and convfx life
    curves, the emit-rate / preroll / placement-axis lines dropped (a one-shot has none), the disc's z (the surface
    normal) on the effect's forward axis (MakeEffect_Normal hands the normal as axis 0)"""
    out = ["\t\t// %s" % name, "\t\tsfx originspawn", "\t\t(", "\t\t\tcount %d" % max(1, int(count))]
    for ln in txt.split("\n"):
        s = ln.strip()
        if not s or s.startswith("originemitter") or s in ("(", ")"):
            continue
        if s.startswith(("spawnrate", "convfx emit", "convfx preroll", "convfx entityaxis")):
            continue
        for key in ("offsetalongaxis ", "randvelaxis "):
            if s.startswith(key):
                a = _args3(s[len(key):])
                if a:
                    s = key + " ".join((a[2], a[0], a[1]))
        out.append("\t\t\t" + s)
    out.append("\t\t)")
    return out


def build(L, level, files, scale, log=print):
    """-> fxmap lines (hitsfx) for fx/byo/coop_ea_<level>.fxmap; writes models/fx/ea_<level>_hit_<name>.tik and the
    sprites' shader file scripts/ea_<level>_nativefx.shader"""
    try:
        import eabyofx
        table, area = eabyofx._cdb_types(L)
        defs, tex = eafx.parse(L.stream)
    except Exception as e:      # noqa: BLE001 - never fails the conversion: the stock impacts stay
        log("eanativefx: not read (%s); stock impacts stay" % e)
        return []
    by_crc = {}
    for dn, d in defs.items():
        for v in {dn, getattr(d, "name", dn)}:
            by_crc[zlib.crc32(v.encode()) & 0xffffffff] = dn
    for dn in defs:          # original case: RUS_Wood01 (the table stores the CRC32 of the cased name)
        if dn.startswith("rus_"):
            by_crc.setdefault(zlib.crc32(("RUS_" + dn[4:].title()).encode()) & 0xffffffff, dn)
    fam = {}
    for k, (_dc, pc) in sorted(table.items()):
        f = CDB_FAMILY.get(k)
        if not f:
            continue
        cur = fam.get(f)
        if cur is None or area.get(k, 0.0) > cur[2]:
            if cur is not None and cur[1] != pc:
                log("eanativefx: %s impacts: type %d's system over type %d's (larger area; FIDELITY FX1)" % (f, k, cur[0]))
            fam[f] = (k, pc, area.get(k, 0.0))
        elif cur[1] != pc:
            log("eanativefx: %s impacts keep type %d's system; type %d's is not used (FIDELITY FX1)" % (f, cur[0], k))
    sprites = eafx.Sprites(L.stream, tex, "%s_nfx" % level, files)
    X = _X(scale)
    lines = ["// [discfx] bullet impacts per collision type (eanativefx): the .cdb type table's own particle system"]
    made = {}
    for f, (k, pc, _a) in sorted(fam.items()):
        key = "textures/common/fl_collision_%s" % f
        if not pc:
            lines.append("hitsfx %s -" % key)
            continue
        dn = by_crc.get(pc)
        if dn not in made:
            made[dn] = None
            d = defs.get(dn) if dn else None
            if d is not None:
                txt, _on, _life, live = eafx.emitter(d, 0, X, sprites)
                if txt:
                    rel = "models/fx/ea_%s_hit_%s.tik" % (level, re.sub(r"[^a-z0-9_]", "_", dn))
                    body = spawn_block(txt, live, "%s (type %d, .cdb +12 %08x)" % (dn, k, pc))
                    files[rel] = "\n".join(
                        ["TIKI", "// GENERATED on this PC by docs/tools/ea/eanativefx.py from the player's own disc",
                         "setup", "{", "\tscale 1.0", "\tpath models/fx/dummy", "\tskelmodel dummy2.skd", "}", "",
                         "init", "{", "\tserver", "\t{", "\t}", "\tclient", "\t{"] + body + ["\t}", "}", ""]).encode("latin-1")
                    made[dn] = rel
        if made[dn]:
            lines.append("hitsfx %s %s" % (key, made[dn]))
        else:
            log("eanativefx: %s impact system %08x not converted; the stock impact stays" % (f, pc))
    if sprites.order:
        files["scripts/ea_%s_nativefx.shader" % level] = ("// GENERATED on this PC by the European Assault converter "
                                                          "(eanativefx)\n\n" + "".join(sprites.order)).encode("latin-1")
    log("eanativefx: %d surface impacts from the disc" % len([v for v in made.values() if v]))
    return lines
