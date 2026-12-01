"""gen_p2_tiks.py - smoke & fire Phase 2 blast and wreck tiks (PLAN.md Phase 2 design P2-B / P2-D), from ONE class table.

    python gen_p2_tiks.py            -> docs/tools/assets/fx/pak_p2/models/fx/coop2/*.tik + models/emitters/coop2_wreck.tik

New names only (models/fx/coop2/...): the shipped tiks are never overridden, so a map nobody routes (Omaha) keeps its look.
Two output forms of the same one-shot recipe:
  sfx   init { client { sfx ... / delayedsfx <t> ... } }  - the cgame special-effects table (explosion messages),
        loaded through cg_hzmFxSet 1 (models/fx/coop2/<retail name>)
  anim  animations { start { client { enter ... / enter commanddelay <t> ... } } }  - a script_model carrier
        (`spawn script_model model ...; anim start`): a carrier renders only emitters + animation frame commands (TRAPS)
Counts are authored for cg_effectdetail 1.0 (the mod's setting; retail is 0.2). Every originspawn is MULTI-LINE (bug-11595).
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
LAYER = os.path.normpath(os.path.join(HERE, "..", "..", "..", "tools", "assets", "fx", "pak_p2"))

# class table. sizes in tik `scale` units (fireball card 256 u at scale 1; flash 256 u; ring 256 u; dust / soot 256 u)
# FIRE LAYERS ARE SWAPPABLE (coordinator 2026-11-24: every fire moves to the Euro Assault recipe the motion-quality agent
# is rebuilding). Every fire sprite these tiks draw is named here and only here; when the EA fire lands, point these at
# its shaders (or set P2_FIRESET='{"flame": "...", ...}') and regenerate. ball = the blast fireball's fire card (%s = set).
import json as _json
FIRE = {"ball": "cfx2_%sf", "flame": "cfx_flame", "ember": "cfx_ember"}
FIRE.update(_json.loads(os.environ.get("P2_FIRESET", "{}")))

C = {
    "s":   dict(fb="fb", fbs=1.00, fblife=1.6, flash=0.55, dl=(600, 0.10, 300, 1.2), ring=(0.35, 6.0, 0.45, 0.55), dust=6,
                dusts=0.45, clods=14, streaks=10, linger=3, lings=0.65, linglife=9, scorch=70, shake=(0.9, 900, 0.45),
                haze=(130, 0.9, 2.0), col=0, cookoff=(), stint=(1.0, 0.95, 0.88)),
    "m":   dict(fb="fb", fbs=1.40, fblife=1.6, flash=0.75, dl=(750, 0.12, 360, 1.4), ring=(0.45, 6.5, 0.50, 0.6), dust=8,
                dusts=0.55, clods=18, streaks=14, linger=4, lings=0.8, linglife=11, scorch=90, shake=(1.3, 1300, 0.6),
                haze=(170, 0.9, 2.4), col=0, cookoff=(), stint=(0.95, 0.90, 0.84)),
    "l":   dict(fb="bb", fbs=2.00, fblife=2.0, flash=0.95, dl=(900, 0.14, 420, 1.6), ring=(0.55, 7.0, 0.55, 0.65), dust=10,
                dusts=0.7, clods=24, streaks=16, linger=5, lings=1.0, linglife=15, scorch=120, shake=(1.8, 1800, 0.8),
                haze=(220, 0.9, 2.8), col=4, cookoff=()),
    "xl":  dict(fb="bb", fbs=2.30, fblife=2.0, flash=1.25, dl=(1100, 0.16, 520, 2.0), ring=(0.7, 7.0, 0.6, 0.6), dust=10,
                dusts=0.8, clods=20, streaks=18, linger=5, lings=1.2, linglife=16, scorch=140, shake=(1.4, 2400, 1.0),
                haze=(270, 0.9, 3.0), col=3, shards=10, cookoff=((0.7, 1.1, (0, 0, 70)), (1.6, 0.9, (40, -30, 50)))),
    "air": dict(fb="fb", fbs=0.80, fblife=1.6, flash=0.5, dl=(500, 0.08, 0, 0), ring=None, dust=0, dusts=0, clods=0,
                streaks=8, linger=2, lings=0.7, linglife=8, scorch=0, shake=(0.4, 700, 0.3), haze=(0, 0, 0), col=0, cookoff=()),
}
DIRT = (0.50, 0.46, 0.41)
SNOW = (0.86, 0.88, 0.92)
SOOT = (0.30, 0.29, 0.28)


def ospawn(lines):
    return "originspawn\n\t\t(\n" + "".join("\t\t\t%s\n" % l for l in lines) + "\t\t)"


_FLIP = os.path.join(LAYER, "scripts", "coop_fx_p2_flip.shader")


def sets(fb):
    """the fireball render plus its --jit variants that exist (cfx2_<fb><n>f / s): each card picks one at random, so no
    two blasts match. Fire and soot may pick different variants - both are centred on the burst, the core stays inside"""
    txt = open(_FLIP, encoding="latin-1").read() if os.path.isfile(_FLIP) else ""
    return [fb] + [fb + str(n) for n in (1, 2, 3) if ("cfx2_%s%df\n" % (fb, n)) in txt and ("cfx2_%s%ds\n" % (fb, n)) in txt]


def blast(k, snow=False):
    """[(delay, command text)] for class k"""
    c = C[k]
    tint = SNOW if snow else DIRT
    soot = (0.78, 0.79, 0.82) if snow else SOOT
    out = []
    add = lambda t, s: out.append((t, s))   # noqa: E731
    r1, l1, r2, l2 = c["dl"]
    add(0, "blockdlight %d %.2f\n\t\t(\n\t\t\tcolor 1.0 0.9 0.75\n\t\t\tcolorvelocity -6 -6 -6\n\t\t\toffset 0 0 30\n\t\t)" % (r1, l1))
    if r2:
        add(0, "blockdlight %d %.2f\n\t\t(\n\t\t\tcolor 1.0 0.52 0.2\n\t\t\tcolorvelocity -0.6 -0.38 -0.14\n\t\t\tscalerate -0.4\n"
               "\t\t\toffset 0 0 44\n\t\t)" % (r2, l2))
    add(0, ospawn(["model cfx2_flash.spr", "count 1", "alpha 1", "life 0.14", "scale %.2f" % c["flash"], "offset 0 0 34"]))
    fb, s, life = c["fb"], c["fbs"], c["fblife"]

    # the hllball render fills ~35 % of its card, hllbig ~55 % (same 512 px crop rule): size the CARD so the ball reads
    sc_card = {"fb": 2.2, "bb": 1.0}[fb]

    def fireball(t, sc, off):
        sc = sc * sc_card
        # fire + soot cards share age, so the flipbooks stay registered; the soot shell is drawn a touch bigger
        add(t, ospawn(["model " + " ".join("%s.spr" % (FIRE["ball"] % v) for v in sets(fb)), "count 1", "alpha 1", "life %.2f" % life, "scale %.2f" % sc,
                       "offset %d %d %d" % off]))
        add(t, ospawn(["model " + " ".join("cfx2_%ss.spr" % v for v in sets(fb)), "count 1", "alpha 1", "color %.2f %.2f %.2f" % c.get("stint", (0.80, 0.76, 0.72)) if not snow
                       else "color 0.85 0.85 0.86", "life %.2f" % life, "scale %.2f" % (sc * 1.08),
                       "offset %d %d %d" % (off[0], off[1], off[2] + 6), "fadein %.2f" % (life * 0.25), "fadedelay %.2f" % (life * 0.7)]))
    fireball(0, s, (0, 0, int(40 * s)))
    for t, sc, off in c.get("cookoff", ()):
        fireball(t, s * sc * 0.6, off)
        add(t, "blockdlight %d 0.25\n\t\t(\n\t\t\tcolor 1.0 0.6 0.25\n\t\t\tcolorvelocity -3 -2 -1\n\t\t\toffset %d %d %d\n\t\t)" % (
            int(r1 * 0.6), off[0], off[1], off[2]))
        add(t, "blastshake %.2f %d %.2f" % (c["shake"][0] * 0.35, int(c["shake"][1] * 0.7), 0.5))
    if c["ring"]:
        s0, rate, rl, ra = c["ring"]
        add(0.02, ospawn(["model cfx2_ring.spr", "count 1", "angles 90 0 random 360", "alpha %.2f" % ra,
                          "color %.2f %.2f %.2f" % tint, "life %.2f" % rl, "scale %.2f" % s0, "scalerate %.1f" % rate,
                          "offset 0 0 10", "fadedelay 0.08", "fade"]))
    if c["dust"]:
        add(0.04, ospawn(["model cfx2_dust.spr", "count %d" % c["dust"], "alpha 0.6", "color %.2f %.2f %.2f" % tint,
                          "life 3.2 1.4", "scale %.2f" % c["dusts"], "scalerate 0.7", "offset crandom 24 crandom 24 22",
                          "randvel crandom %d crandom %d range 8 40" % (int(260 * c["fbs"]), int(260 * c["fbs"])),
                          "friction 2.2", "accel 0 0 6", "fadein 0.15", "fadedelay 1.4", "randomroll", "spritegridlighting"]))
    if c["col"]:
        add(0.03, ospawn(["model cfx2_dust.spr", "count %d" % c["col"], "alpha 0.75", "color %.2f %.2f %.2f" % tint,
                          "life 2.6 0.8", "scale %.2f" % (c["dusts"] * 0.7), "scalerate 0.5", "offset crandom 16 crandom 16 30",
                          "randvel crandom 60 crandom 60 range 380 720", "accel 0 0 -420", "friction 0.6", "fadein 0.05",
                          "fadedelay 1.0", "randomroll", "spritegridlighting"]))
    if c["clods"]:
        add(0, ospawn(["model bh_dirt_piece.spr", "count %d" % c["clods"], "color %.2f %.2f %.2f" % tuple(x * 0.7 for x in tint),
                       "alpha 1", "offset crandom 16 crandom 16 24", "randvel crandom 330 crandom 330 range 260 720",
                       "accel 0 0 -1150", "life 1.8 0.7", "scalemin 0.35", "scalemax 0.8", "randomroll", "collision",
                       "bouncefactor 0.15", "fadedelay 1.2", "fade"]))
    if c.get("shards"):
        add(0, ospawn(["model models/fx/ibeam_piece.tik", "count %d" % c["shards"], "collision", "bouncefactor 0.3",
                       "life 2.4 0.6", "offset crandom 30 crandom 30 40", "randvel crandom 380 crandom 380 range 300 760",
                       "accel 0 0 -900", "avelocity crandom 400 crandom 400 crandom 300", "scalemin 0.25", "scalemax 0.5",
                       "fadedelay 1.8", "fade"]))
    if c["streaks"]:
        add(0, ospawn(["model cfx2_streak.spr", "count %d" % c["streaks"], "color 1 0.72 0.38", "alpha 1",
                       "offset 0 0 30", "randvel crandom 760 crandom 760 range 150 900", "accel 0 0 -700",
                       "life 0.45 0.3", "scale 0.16", "alignstretch 0.05", "fade"]))
    if c["linger"]:
        # round 1b QA: at 0.55 the lingering puffs read as separate dark discs ("clones") - thinner, bigger, slower growth
        add(0.5 if k != "air" else 0.25, ospawn(["model cfx2_soot.spr", "count %d" % c["linger"], "alpha 0.32",
                       "color %.2f %.2f %.2f" % soot, "life %d %d" % (c["linglife"], c["linglife"] // 3),
                       "scale %.2f" % (c["lings"] * 1.3), "scalerate 0.3", "offset crandom %d crandom %d range 24 %d" % (
                           int(30 * c["fbs"]), int(30 * c["fbs"]), int(80 * c["fbs"])),
                       "randvel crandom 14 crandom 14 range 8 26", "accel 0 0 5", "fadein 0.9",
                       "fadedelay %d" % (c["linglife"] // 2), "randomroll", "spritegridlighting", "wind"]))
    if c["scorch"]:
        add(0, ospawn(["model bh_dirt_piece.spr", "count 1", "offset 0 0 24", "velocity 0 0 -600", "life 0.3", "alpha 0.01",
                       "collision", "bouncedecal 1 0", "decalshader coop_scorch", "decalradius %d" % c["scorch"], "dietouch"]))
    if c["haze"][0]:
        add(0.10, "hazeburst %d %.2f %.1f" % c["haze"])
    add(0, "blastshake %.2f %d %.2f" % c["shake"])
    # emitted in time order: the cgame sorts an effect's commands with an incomplete bubble pass (cg_specialfx.cpp
    # LoadEffects), and in round 1 the heavy shell's blastshake (t 0, after 0.02 / 0.04 / 0.03) never ran
    return sorted(out, key=lambda x: x[0])


def write(rel, txt):
    p = os.path.join(LAYER, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", newline="\n").write(txt)
    # balanced-paren / brace check (parse killers): a tik with an unbalanced block half-loads silently
    assert txt.count("(") == txt.count(")") and txt.count("{") == txt.count("}"), rel
    print("wrote", rel)


HEAD = "TIKI\n// GENERATED by docs/proposals/smokefire_2026-11-24/tools/gen_p2_tiks.py - smoke & fire Phase 2 (%s). Do not edit.\nsetup\n{\n\tscale 1.0\n\tpath models/fx/dummy\n\tskelmodel dummy2.skd\n}\n\n"
CACHE = ["cfx2_flash.spr", "cfx2_ring.spr", "cfx2_streak.spr", "cfx2_fbf.spr", "cfx2_fbs.spr", "cfx2_bbf.spr", "cfx2_bbs.spr",
         "cfx2_dust.spr", "cfx2_soot.spr", "bh_dirt_piece.spr"]


def sfx_form(name, k, sound=None, snow=False):
    L = [HEAD % ("class %s, sfx form" % k), "init\n{\n\tclient\n\t{\n"]
    L += ["\t\tcache %s\n" % x for x in CACHE]
    if sound:
        L.append("\t\tsfx sound %s\n" % sound)
    for t, cmd in blast(k, snow):
        L.append(("\t\tsfx %s\n" % cmd) if t == 0 else ("\t\tdelayedsfx %.2f %s\n" % (t, cmd)))
    L.append("\t}\n}\n\nanimations\n{\n\tidle dummy2.skc\n}\n")
    write("models/fx/coop2/" + name, "".join(L))


def anim_form(name, k, sound=None):
    L = [HEAD % ("class %s, carrier form" % k),
         "init\n{\n\tserver\n\t{\n\t\tclassname Animate\n\t\tnotsolid\n\t\trendereffects +dontdraw\n\t}\n\tclient\n\t{\n"]
    L += ["\t\tcache %s\n" % x for x in CACHE]
    L.append("\t}\n}\n\nanimations\n{\n\tidle dummy2.skc\n\tstart dummy2.skc\n\t{\n\t\tserver\n\t\t{\n\t\t\tlast commanddelay 1 anim idle\n"
             "\t\t}\n\t\tclient\n\t\t{\n")
    if sound:
        L.append("\t\tenter sound %s\n" % sound)
    for t, cmd in blast(k):
        L.append(("\t\tenter %s\n" % cmd) if t == 0 else ("\t\tenter commanddelay %.2f %s\n" % (t, cmd)))
    L.append("\t\t}\n\t}\n}\n")
    write("models/fx/coop2/" + name, "".join(L))


# SFX table (cg_hzmFxSet 1): the base blasts. grenade on snow: the base is skipped there (cg_parsemsg), grenexp_snow carries it
sfx_form("grenexp_base.tik", "s", "grenade_explode")
sfx_form("grenexp_snow.tik", "s", "grenade_explode", snow=True)
sfx_form("bazookaexp_base.tik", "m", "bazooka_exp")
sfx_form("heavyshellexp_base.tik", "l")
sfx_form("tankexp_base.tik", "l")
# carriers (coop_fx2 1, staged scripts): vehicle death, airburst
anim_form("vehdeath.tik", "xl")
anim_form("blast_air.tik", "air")


# ---- the burning wreck (fxwreck.scr rank 1..3 "full" wrecks, coop_fx2 1): the shipped coop_wreck.tik + the volumetric
# column (kind 0, VOLUMETRIC.md section 16 values; the marker shader hzm_volsmoke_wreck2) + the sprite column on an
# Alt-marked shader (drawn wherever the volume did not run) + two smaller hull flames, so a wreck burns in three places.
SRC_WRECK = os.path.normpath(os.path.join(HERE, "..", "..", "..", "tools", "assets", "fx", "pak", "models", "emitters", "coop_wreck.tik"))


def wreck():
    s = open(SRC_WRECK, encoding="latin-1").read()
    assert s.count("model cfx_puff.spr") == 1
    s = s.replace("model cfx_puff.spr", "model cfx2_wreckcol_alt.spr")
    extra = """originemitter flame2
		(
			spawnrate 4.2
			model cfx_flame.spr
			fadein 0.12
			fadedelay 0.5
			alpha 0.85
			life 0.9
			scale 0.75
			scalemin 0.8
			scalemax 1.1
			offset range 78 96 crandom 12 20
			randvel crandom 3 crandom 3 range 0 8
		)
originemitter flame3
		(
			spawnrate 3.6
			model cfx_flame.spr
			fadein 0.12
			fadedelay 0.45
			alpha 0.8
			life 0.85
			scale 0.65
			scalemin 0.8
			scalemax 1.1
			offset range -98 -80 crandom 14 26
			randvel crandom 3 crandom 3 range 0 8
		)
originemitter vol
		(
			spawnrate 0.5
			model hzm_volsmoke_wreck2.spr
			color 0.21 0.20 0.18
			alpha 1
			life 12
			scale 1
			offset 0 0 0
			fadein 2
			fadedelay 10
			fade
		)
"""
    anchor = "originemitter embers"
    assert s.count(anchor) == 1
    s = s.replace(anchor, extra + anchor)
    for on in ("on", "off"):
        a = "\t\t\tenter emitter%s col\n" % on
        assert s.count(a) == 1
        s = s.replace(a, a + "".join("\t\t\tenter emitter%s %s\n" % (on, e) for e in ("flame2", "flame3", "vol")))
    assert s.startswith("TIKI")
    s = "TIKI\n// GENERATED by docs/proposals/smokefire_2026-11-24/tools/gen_p2_tiks.py from the shipped coop_wreck.tik - smoke & fire Phase 2. Do not edit." + s[4:]
    s = s.replace("model cfx_flame.spr", "model %s.spr" % FIRE["flame"]).replace("model cfx_ember.spr", "model %s.spr" % FIRE["ember"])
    write("models/emitters/coop2_wreck.tik", s)


# [2026-11-30] the REPLICA fire (6c, shipped v1.10.93 in pak_fire): the Phase 2 wreck is built on pak_fire's coop_wreck.tik
# (EA tankFire + building-fire body) instead of the old cfx_flame wreck, and every fireball FIRE card carries the
# fire-mask keyword, so the r_hzmFireTone / r_hzmFireMask grade that the replica fires get also lands on the blasts.
SRC_WRECK_EA = os.path.normpath(os.path.join(HERE, "..", "..", "..", "tools", "assets", "fx", "pak_fire", "models", "emitters", "coop_wreck.tik"))


def _shift_axis(block, dx, k):
    """a copy of a replica flame emitter moved dx along the hull axis and scaled k"""
    def off(m):
        v = m.group(1).split()
        # offsetalongaxis range a b range ... : shift the first range
        if v[0] == "range":
            v[1] = "%.3f" % (float(v[1]) + dx)
            v[2] = "%.3f" % (float(v[2]) + dx)
        else:
            v[0] = "%.3f" % (float(v[0]) + dx)
        return "offsetalongaxis " + " ".join(v)
    block = re.sub(r"offsetalongaxis ([^\n]+)", off, block, count=1)
    for key in ("scalemin", "scalemax"):
        block = re.sub(r"(%s) ([0-9.]+)" % key, lambda m: "%s %.3f" % (m.group(1), float(m.group(2)) * k), block, count=1)
    block = re.sub(r"convfx emit ([0-9.]+) ([0-9]+)", lambda m: "convfx emit %.2f %s" % (float(m.group(1)) * 0.8, m.group(2)), block)
    return block


def wreck_ea():
    s = open(SRC_WRECK_EA, encoding="latin-1").read()
    assert s.count("model cfx_puff.spr") == 1
    s = s.replace("model cfx_puff.spr", "model cfx2_wreckcol_alt.spr")
    m = re.search(r"originemitter fl0\n\t\t\(.*?\n\t\t\)\n", s, re.S)
    assert m, "replica wreck: no fl0 block"
    fl0 = m.group(0)
    extra = (_shift_axis(fl0.replace("originemitter fl0", "originemitter flame2"), 88, 0.8)
             + _shift_axis(fl0.replace("originemitter fl0", "originemitter flame3"), -92, 0.7)
             + """originemitter vol
		(
			spawnrate 0.5
			model hzm_volsmoke_wreck2.spr
			color 0.21 0.20 0.18
			alpha 1
			life 12
			scale 1
			offset 0 0 0
			fadein 2
			fadedelay 10
			fade
		)
""")
    anchor = "originemitter col"
    assert s.count(anchor) == 1
    s = s.replace(anchor, extra + anchor)
    for on in ("on", "off"):
        a = "\t\t\tenter emitter%s col\n" % on
        assert s.count(a) == 1
        s = s.replace(a, a + "".join("\t\t\tenter emitter%s %s\n" % (on, e) for e in ("flame2", "flame3", "vol")))
    assert s.startswith("TIKI")
    s = "TIKI\n// GENERATED by docs/proposals/smokefire_2026-11-24/tools/gen_p2_tiks.py from pak_fire's replica coop_wreck.tik - smoke & fire Phase 2. Do not edit." + s[4:]
    write("models/emitters/coop2_wreck.tik", s)


def fire_mask_fireballs():
    if not os.path.isfile(_FLIP):
        return
    t = open(_FLIP, encoding="latin-1").read()
    n = 0
    for nm in re.findall(r"^(cfx2_\w+f)\n\{", t, re.M):
        blk = "%s\n{\n" % nm
        if (blk + "\tqer_hzmFireMask\n") in t:
            continue
        t = t.replace(blk, blk + "\tqer_hzmFireMask\n", 1)
        n += 1
    open(_FLIP, "w", encoding="latin-1", newline="\n").write(t)
    print("fire mask on", n, "fireball shaders")


if os.environ.get("P2_OLDWRECK") == "1" or not os.path.isfile(SRC_WRECK_EA):
    wreck()
else:
    wreck_ea()
# OFF (2026-12-01 p2r QA): with qer_hzmFireMask on the fireball cards the heavy shell drew a dark translucent SQUARE the
# size of the card for its whole life (runs/p2r/qa/AB_03_heavyshell.jpg). P2_FIREMASK=1 to retry.
if os.environ.get("P2_FIREMASK") == "1":
    fire_mask_fireballs()


# a truck's SECOND blast (autotruck / vehicles_thinkers explosion2, 0.4 s after the first): the big fireball without the
# ground parts - the first blast already threw the dirt
C["ck"] = dict(C["l"], fbs=1.2, ring=None, dust=0, col=0, clods=0, scorch=0, linger=2, shake=(0.6, 1600, 0.5), cookoff=())
anim_form("cookoff.tik", "ck")
