"""gen_smallfix_pak.py - small assets that a released pak left out, in a pak of their own (v1.10.113).

    python docs/tools/gen_smallfix_pak.py build    # write hzm-mohaa-coop-mod/zzzzzzzzzz_coop_smallfix.pk3
    python docs/tools/gen_smallfix_pak.py check    # exit 1 unless the pak on disk equals a rebuild and every tik gate holds

WHY A PAK OF ITS OWN. A file under models/ or textures/ of the mod tree lands in the 1.3 GB assets_tex pak, and the big
out-of-band paks (fixes2 165 MB, wpnfix 72 MB) are re-downloaded whole for one changed member. Sources: docs/tools/assets/smallfix/<relpath>.

WHAT IS IN IT
  models/projectiles/coop_panzerfaust/projectile_bazooka.skc   both Panzerfaust projectile tiks name it in that folder and
        it was never there: the engine refused the model and the shot vanished. Made here: one frame, bone `origin` at rest.
  textures/hud/loot/coop_act_mgpack.tga   the icon of Man / Dismantle on a left machine gun.
  models/weapons/garand/garand_scoped_coop.skd, garand_silenced_coop.skd   the two Garands with the back of the action whole
        again (bug-14026); written by weapon_hd/garand_wrist.py, over the copies in the assets_tey pak.
  textures/hzm/t50/   the drum Thompson's two pictures in the tone of the normal Thompson (bug-14028); weapon_hd/thompson50_tone.py
  textures/hzm/garand/  the pictures of the scoped and the silenced M1 Garand in the tone of the normal one (bug-14082); weapon_hd/garand_tone.py
  textures/hzm/east/   stock and blued steel receiver of the SMLE Scoped and the M1903 (bug-14036); weapon_hd/smle_steel.py
        smle_stock.jpg = the stock's picture of both, bright enough to survive compression (bug-14139); weapon_hd/smle_stock_top.py
        and the pictures of the Gewehr 98, G98 Scoped, C96 (trench) and Webley Mk VI; weapon_hd/east_paint.py
  models/weapons/coop_{smlescope,m1903,g98,g98scope,p14,c96trench,colt1911w}/   the meshes of those guns without the triangles folded
        the wrong way round (a bright line on the SMLE and the M1903, bug-14036); weapon_hd/east_flip.py, over the copies in the assets_tex pak.
  textures/hzm/decal/fin_*.tga   the emblems that come with a finish (bug-14037); written by engrave/gen_engrave_decals.py.

  MODFILES: new and changed files under models/ and textures/ of the mod repo since v1.10.112. split_tex.py would move them into the
        165 MB assets_tey pak and every player would download all of it again; it skips the names listed here. They are read
        from the mod repo's HEAD, so a stripped tree does not matter. A file that a higher pak also carries does NOT belong
        here (anims_shared.txt: coop_stress wins over this pak, see gen_stress_members.py).

THE BUILD-MODE PROPS (switch PROPS below, off; HZM_SMALLFIX_PROPS=1 turns them on for a test pak). 64 props of the build-mode
catalogue came out of the MOHAARU map packs without their clips, so none can be placed (bug-13925), and there is no clearance
note for the packs. NOTHING of those packs is in this folder: with the switch on, 46 one-bone props of the 64 get a rest
pose written here (one frame, the bone at the origin, assets/smallfix_props/props.json = bone name and bounds read from the
meshes the paks already ship) and the seven tiks whose `setup` block never closes are closed. The other 12 (palms, the jeep, the C-47) have
several bones whose places are known only from the original clips; they stay out. Do not turn it on without the user's word.
NEVER, whatever the answer: cod_boxcar_c, cod_boxcar_o, cod_flatcar, waw_bed, waw_bush, waw_stove, cubus_jurassic_jeep_top. Their
names point to other commercial products (coordinator 2026-12-23); BARRED refuses them.

docs/tools/tik_sweep.py checks that every tik in our paks finds its mesh and clips.
Deterministic: members sorted, fixed timestamp, deflate 9 for .tga and .dds only.
"""
import io, json, os, re, struct, subprocess, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "docs", "tools", "assets", "smallfix")
PAK = os.path.join(ROOT, "hzm-mohaa-coop-mod", "zzzzzzzzzz_coop_smallfix.pk3")
STAMP = (2026, 12, 23, 0, 0, 0)
PROPS = os.environ.get("HZM_SMALLFIX_PROPS", "0") == "1"      # shipped builds: off
PROPSRC = os.path.join(ROOT, "docs", "tools", "assets", "smallfix_props", "props.json")
MOD = os.path.join(ROOT, "hzm-mohaa-coop-mod")
OPEN_SETUP = ("ammobox3", "ammobox4", "bookshelf_shortdoor", "bookshelf_wide", "common_table", "dining_table_sq", "w_barrel_5")
BARRED = ("cod_", "waw_", "cubus_jurassic")
NEEDED = ("models/projectiles/coop_panzerfaust/projectile_bazooka.skc", "textures/hud/loot/coop_act_mgpack.tga",
          "models/weapons/garand/garand_scoped_coop.skd", "models/weapons/garand/garand_silenced_coop.skd",
          "textures/hzm/decal/fin_ab82.tga", "textures/hzm/decal/fin_ab101.tga", "textures/hzm/decal/fin_crest.tga", "textures/hzm/decal/fin_plaque.tga",
          "textures/hzm/t50/s93_thompson.jpg", "textures/hzm/t50/clip50.jpg", "textures/hzm/garand/s93_garand.jpg", "textures/hzm/garand/m1d2.jpg", "textures/hzm/east/smle_steel.jpg", "textures/hzm/east/smle_body.jpg", "textures/hzm/east/smle_stock.jpg",
          *("textures/hzm/east/%s.jpg" % n for n in ("g98_body", "g98_steel", "g98_sleeve", "g98_bolt", "g98_scope", "c96t_body", "c96t_grip", "c96t_back", "webley6_body", "webley6_parts", "webley6_guard", "webley6_barrel", "webley6_cylinder")),
          *("models/weapons/%s" % n for n in ("coop_c96trench/c96.skd", "coop_colt1911w/colt45.skd", "coop_g98/KAR98.skd", "coop_g98scope/kar98sniper.skd", "coop_m1903/springfield.skd", "coop_p14/p14.skd", "coop_smlescope/SMLEscope.skd")))

MODFILES = (
    "models/coop/sqbags_ghost.tik",
    "models/coop/sqbags_ghost_atk.tik",
    "models/coop_t1l1/legbag_ground.tik",
    "models/fx/coop_t1l1_drip.tik",
    "models/human/animation/scripted/level_t1l1.tik",
    "models/human/animation/viewmodel/coop_reload/mg42_reload_ads.skc",
    "models/human/coop_t1l1_wmpara.tik",
    "models/static/coop_gl/coop_gl_waco_wreck.skc",
    "models/static/coop_gl/coop_gl_waco_wreck.skd",
    "models/static/coop_gl/coop_gl_wacofab1.skc",
    "models/static/coop_gl/coop_gl_wacofab1.skd",
    "models/static/coop_gl/coop_gl_wacofab2.skc",
    "models/static/coop_gl/coop_gl_wacofab2.skd",
    "models/static/coop_gl/coop_gl_wacofab3.skc",
    "models/static/coop_gl/coop_gl_wacofab3.skd",
    "models/static/coop_gl/coop_gl_wacotip.skc",
    "models/static/coop_gl/coop_gl_wacotip.skd",
    "models/static/coop_gl_waco_wreck.tik",
    "models/static/coop_gl_wacofab1.tik",
    "models/static/coop_gl_wacofab2.tik",
    "models/static/coop_gl_wacofab3.tik",
    "models/weapons/byo/body/enfield.txt",
    "models/weapons/byo/body/mauser_c96_r713_fl.txt",
    "models/weapons/byo/body/mg42portable.txt",
    "models/weapons/byo/body/sten.txt",
    "models/weapons/byo/enfield_fl.tik",
    "models/weapons/byo/mauser_c96_r713_fl.tik",
    "models/weapons/byo/mg42portable_fl.tik",
    "models/weapons/byo/setup/enfield_fl.txt",
    "models/weapons/byo/setup/mauser_c96_r713_fl.txt",
    "models/weapons/byo/setup/mg42portable_fl.txt",
    "models/weapons/byo/setup/sten_fl.txt",
    "models/weapons/byo/sten_fl.tik",
    "textures/coop_fpv/fl/coop_fpv_fl_enfield.dds",
    "textures/coop_fpv/fl/coop_fpv_fl_enfield.tga",
    "textures/coop_fpv/fl/coop_fpv_fl_kar98.dds",
    "textures/coop_fpv/fl/coop_fpv_fl_kar98.tga",
    "textures/coop_fpv/fl/coop_fpv_fl_mg42.dds",
    "textures/coop_fpv/fl/coop_fpv_fl_mg42.tga",
    "textures/coop_fpv/fl/coop_fpv_fl_sten_smg.dds",
    "textures/coop_fpv/fl/coop_fpv_fl_sten_smg.tga",
    "textures/coop_t1l1_wm/coat_a.jpg",
    "textures/coop_t1l1_wm/coat_b.jpg",
    "textures/coop_t1l1_wm/face_a.jpg",
    "textures/coop_t1l1_wm/face_b.jpg",
    "textures/coop_t1l1_wm/hand_a.jpg",
    "textures/coop_t1l1_wm/hand_b.jpg",
    "textures/coop_t1l1_wm/pants_a.jpg",
    "textures/coop_t1l1_wm/pants_b.jpg",
)
STRESSFILES = ("models/player/base/anims_shared.txt",)       # shipped by gen_stress_members.py; split_tex.py skips them too


def modfile(rel):
    """the committed bytes, text files with the line ends the tree has on Windows (what every other pak ships)"""
    b = subprocess.run(["git", "-C", MOD, "show", "HEAD:" + rel], capture_output=True, check=True).stdout
    if rel.endswith((".tik", ".txt")):
        b = b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    return b


def rest_clip(bone, bounds=(-1, -1, -1, 1, 1, 1), lift=0.0, radius=None):
    """a raw .skc (version 13) of one frame: `bone` at (0 0 lift), not turned"""
    if radius is None:
        radius = sum(max(abs(bounds[i]), abs(bounds[i + 3])) ** 2 for i in range(3)) ** 0.5
    name = lambda t: t.encode().ljust(32, b"\0")
    b = list(bounds)
    b[2] += lift
    b[5] += lift
    head = struct.pack("<4s3i f 3f f 3i", b"SKAN", 13, 0, 192, 1 / 30.0, 0, 0, 0, 0, 2, 128, 1)
    frame = struct.pack("<6f f 3f f i", *b, radius + abs(lift), 0, 0, 0, 0, 96)
    return head + frame + struct.pack("<8f", 0, 0, lift, 0, 0, 0, 0, 1) + name(bone + " pos") + name(bone + " rot")


def props():
    out = [(k, rest_clip(v["bone"], v["bounds"], v["lift"])) for k, v in json.load(open(PROPSRC, encoding="utf-8")).items()]
    bad = [k for k, _b in out if k.split("/")[-1].startswith(BARRED)]
    if bad:
        raise SystemExit("gen_smallfix_pak FAIL: never to be switched on: " + ", ".join(bad))
    for n in OPEN_SETUP:
        t = open(os.path.join(MOD, "models", n + ".tik"), "rb").read().decode("latin1")
        i = re.search(r"^init", t, re.M).start()
        if t[:i].count("{") == t[:i].count("}") + 1:
            nl = "\r\n" if "\r\n" in t else "\n"
            t = t[:i].rstrip() + nl + "}" + nl + nl + t[i:]
        out.append(("models/%s.tik" % n, t.encode("latin1")))
    return out


def render():
    out, fails = [(NEEDED[0], rest_clip("origin", radius=1.75))], []
    if PROPS:
        out += props()
    out += [(n, modfile(n)) for n in MODFILES]
    for dp, _dn, fn in os.walk(SRC):
        for f in fn:
            p = os.path.join(dp, f)
            out.append((os.path.relpath(p, SRC).replace(os.sep, "/"), open(p, "rb").read()))
    out.sort()
    have = {n for n, _b in out}
    fails += ["missing source " + n for n in NEEDED if n not in have]
    for n, b in out:
        if n.endswith(".skc") and b[:4] != b"SKAN":
            fails.append("not a clip: " + n)
        if n.endswith(".tik") and b.count(b"{") != b.count(b"}"):
            fails.append("braces do not balance: " + n)
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w") as z:
        for n, b in out:
            i = zipfile.ZipInfo(n, STAMP)
            i.external_attr = 0
            i.compress_type = zipfile.ZIP_DEFLATED if n.endswith((".tga", ".dds")) else zipfile.ZIP_STORED
            z.writestr(i, b, compresslevel=9)
    return bio.getvalue(), fails, len(out)


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("build", "check"):
        print(__doc__)
        return 2
    data, fails, n = render()
    for f in fails:
        print("gen_smallfix_pak FAIL:", f)
    if fails:
        return 1
    if sys.argv[1] == "build":
        if not os.path.exists(PAK) or open(PAK, "rb").read() != data:
            open(PAK, "wb").write(data)
        print("smallfix pak: %d files, %d bytes, build-mode props %s" % (n, len(data), "ON" if PROPS else "off"))
        return 0
    if not os.path.exists(PAK) or open(PAK, "rb").read() != data:
        print("gen_smallfix_pak FAIL: the pak is missing or differs, run: python docs/tools/gen_smallfix_pak.py build")
        return 1
    print("smallfix pak ok (%d files)" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
