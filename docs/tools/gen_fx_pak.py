#!/usr/bin/env python3
"""gen_fx_pak.py - builds zzzzzzzzzzzzz_coop_fx.pk3, the smoke & fire pak, from tracked sources (smoke & fire update,
docs/proposals/smokefire_2026-11-24/PLAN.md, Phase 0 D0/D1).

    python docs/tools/gen_fx_pak.py build    # write hzm-mohaa-coop-mod/zzzzzzzzzzzzz_coop_fx.pk3
    python docs/tools/gen_fx_pak.py check    # exit 1 on drift (pak vs sources, base pin, shadow copies)

WHY THIS PAK HOLDS THE EFFECT TIKS. fx_1025 (v1.10.37) shipped its 64 effect tiks in the mod tree, so build.ps1 put
them in zzzzzz_co-op_hzm_mod_assets_tex/_tey.pk3 (six z). Retail-named ones (grenexp_base, bazookaexp_base and the
mod's grenexp_snow) LOST to zzzzzz_hd_fx / zzzzzzzz_hd_fxfix ("co-op" < "hd", eight z), so hand-grenade and bazooka
blasts stayed retail for nine releases. split_tex.py then stripped every added models/ file from the tree at release,
and mod commit 1a4cddf50 committed the stripped tree: the sources existed only inside the tey pak. Here they are
tracked again (docs/tools/assets/fx/pak/, restored byte-for-byte from mod e61c056de) and ship in a pak that sorts
after every HD fx pak (13 z > 8 z). `fx_coverage.py check` verifies the winner over the shipped set.

MEMBERS = the pinned base pak (docs/tools/assets/fx/base/, the v1.10.37..v1.10.91 release copy: the fx_1025 flipbooks
plus 4 unrelated files) + every file under docs/tools/assets/fx/pak/ (overrides a base member of the same name).
Deterministic: members sorted, ZIP_DEFLATED, fixed timestamp.

⚠ TRAP: a lower-priority SHADOW copy (mod tree models/fx/grenexp_snow.tik, the tey pak) is NOT what the game loads.
Edit docs/tools/assets/fx/pak/<relpath>. `check` fails when a mod-tree shadow differs from its pin in
fx_pak_manifest.json, so an edit in the wrong place cannot pass silently.
"""
import hashlib, io, json, os, re, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(HERE, "assets", "fx", "pak")
BASE = os.path.join(HERE, "assets", "fx", "base", "zzzzzzzzzzzzz_coop_fx_v11037.pk3")
BASE_SHA256 = "9edb5e1b701f97cde71eeadf593fd6755b93630eba323188ab41c0e027ef3167"   # = manifests v1.10.91 entry
MANIFEST = os.path.join(HERE, "assets", "fx", "fx_pak_manifest.json")
MOD = os.path.join(ROOT, "hzm-mohaa-coop-mod")
PAK = os.path.join(MOD, "zzzzzzzzzzzzz_coop_fx.pk3")
# [2026-11-24] Phase 0 approved (coordinator, after v1.10.92): `build` writes the mod-tree pak, build.ps1 runs `check`,
# the 3 D1 rules in fx_coverage.json are "upgraded". It ships with the smoke & fire update, not alone.
STAGE = None
# [2026-11-24] LAYERS: assets/fx/pak = the approved content (Phase 0, approved as staged). Later phases sit in their own
# folder (assets/fx/pak_p1, ...) and are built ONLY with `--layer p1` into a separate staging copy, so unapproved art can
# never ride along when the approved pak goes into the mod tree. Sign-off of a phase = move its folder's files into pak/.
LAYERS = [a.split("=", 1)[1] if a.startswith("--layer=") else None for a in sys.argv]
LAYERS = [x for x in LAYERS if x] + [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--layer"]
if LAYERS:
    STAGE = r"H:/hzm_work/smokefire/paks/%s/zzzzzzzzzzzzz_coop_fx.pk3" % "_".join(LAYERS)
# [v1.10.93, user 2026-11-29 "Ship with .93"] layers p1 (soft-edge sprites, cfx textures) and fire (the EA fire replica
# on every fire type + burnt-ground char decals) are SIGNED OFF: they are part of the mod-tree pak and of its build.ps1
# check, and ride along under every staging build. p2 (HLL blasts / wreck columns) stays staged (no look sign-off).
SHIP_LAYERS = ["p1", "fire"]
LAYERS = SHIP_LAYERS + [l for l in LAYERS if l not in SHIP_LAYERS]
STAGE_LAYERS = [l for l in LAYERS if l not in SHIP_LAYERS]
if not STAGE_LAYERS:
    STAGE = None
if STAGE:
    PAK = STAGE
STAMP = (2026, 11, 24, 0, 0, 0)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def members():
    fails = []
    base = open(BASE, "rb").read()
    if sha(base) != BASE_SHA256:
        fails.append("base pak %s sha256 %s != pinned %s" % (BASE, sha(base), BASE_SHA256))
    out = {}
    with zipfile.ZipFile(io.BytesIO(base)) as z:
        for n in z.namelist():
            if not n.endswith("/"):
                out[n] = z.read(n)
    lower = {k.lower(): k for k in out}
    overlay = set()
    for src in [SRC] + [os.path.join(HERE, "assets", "fx", "pak_" + l) for l in LAYERS]:
        if not os.path.isdir(src):
            fails.append("layer folder %s missing" % src)
            continue
        for dp, _dn, fn in os.walk(src):
            for f in fn:
                rel = os.path.relpath(os.path.join(dp, f), src).replace(os.sep, "/")
                lower = {k.lower(): k for k in out}
                if rel.lower() in lower:
                    del out[lower[rel.lower()]]
                out[rel] = open(os.path.join(dp, f), "rb").read()
                overlay.add(rel)
    return out, fails, overlay


#  [PLAN D3/D4] line-exact repairs of parse-broken effect tiks. The source member is pinned by md5 in its own pak (we
#  never edit a third-party or retail pak); each edit asserts the old line, so a changed source fails loudly.
_P = "\t\t)"
REPAIRS = [
    # zzzzzzzz_hd_fxfix (bug-1190's hand-built density pak) commented out a lingering-smoke block TOGETHER WITH the ")"
    # that closes the emitter before it: the live emitter never closes and swallows the rest of the file.
    ("models/fx/bh_dirt_hard.tik", "zzzzzzzz_hd_fxfix.pk3", "5885b40948c842105374ca66572353e7", [(109, "//" + _P, _P)]),
    ("models/fx/bh_dirt_lite.tik", "zzzzzzzz_hd_fxfix.pk3", "fd66be5f93ddc905c06d51bf0f16f9e7", [(109, "//" + _P, _P)]),
    ("models/fx/bh_mud_hard.tik", "zzzzzzzz_hd_fxfix.pk3", "866355cd7d43ac7b27992aba5bead05d", [(108, "//" + _P, _P)]),
    ("models/fx/bh_mud_lite.tik", "zzzzzzzz_hd_fxfix.pk3", "4e8c9b2ebb3964ebbc869875864c717c", [(108, "//" + _P, _P)]),
    ("models/fx/bh_wood_hard.tik", "zzzzzzzz_hd_fxfix.pk3", "650d53b83bc2cda2e2bffa102583193a", [(101, "//" + _P, _P)]),
    ("models/fx/bh_wood_lite.tik", "zzzzzzzz_hd_fxfix.pk3", "1b5a36b1c2732f2eefbb92566d941f32", [(101, "//" + _P, _P)]),
    # retail: the mushroom-cloud emitter "test" ends with "(" instead of ")" (m2l3 finale, e2l1 glider ride)
    ("models/emitters/barracks_explosion.tik", "Pak0.pk3", "478eaa4af3decb668eb37c98042b6c89", [(127, "\t\t(", "\t\t)")]),
    # retail: a stray ")" after the third originspawn closes the animation's frame block early (e2l1 glider flak)
    ("models/fx/exp_flak_near_moving.tik", "pak1.pk3", "cde66d987cad17f89770b08a3b8a79dc", [(67, "\t\t\t)", "")]),
    # [bug-12101] zzzzzzzz_hd_fxfix blew the three bh_water_ring.spr ripples of the water hit up 8-18x (lite 0.15/0.12/0.09
    # -> 1.15/2.12/0.9, hard 0.3/0.27/0.24 -> the same) and doubled them. The ring art is 32x32 and touches its border, so
    # at that size the additive quad's cut-off ring and edge bleed read as hard square edges from close above (every map's
    # water, first seen in the coop_fl_1_3 sub pen). Restore the retail Pak0 ring count and scales; the HD plume stays
    ("models/fx/bh_water_lite.tik", "zzzzzzzz_hd_fxfix.pk3", "7b361de0f6bd78192187ca9bac729d92",
     [(68, "\t\t\tcount 2", "\t\t\tcount 1"), (70, "\t\t\tscale 1.15", "\t\t\tscale 0.15"),
      (82, "\t\t\tcount 2", "\t\t\tcount 1"), (84, "\t\t\tscale 2.12", "\t\t\tscale 0.12"),
      (96, "\t\t\tcount 2", "\t\t\tcount 1"), (98, "\t\t\tscale 0.9", "\t\t\tscale 0.09")]),
    ("models/fx/bh_water_hard.tik", "zzzzzzzz_hd_fxfix.pk3", "bee5decaafaa161c721ba2dca97e4240",
     [(68, "\t\t\tcount 2", "\t\t\tcount 1"), (70, "\t\t\tscale 1.15", "\t\t\tscale 0.3"),
      (82, "\t\t\tcount 2", "\t\t\tcount 1"), (84, "\t\t\tscale 2.12", "\t\t\tscale 0.27"),
      (96, "\t\t\tcount 2", "\t\t\tcount 1"), (98, "\t\t\tscale 0.9", "\t\t\tscale 0.24")]),
]


def repaired(vfs):
    """{rel: bytes} for REPAIRS, from the pinned source members; fails on any pin or line mismatch"""
    out, fails = {}, []
    for rel, srcpak, md5, edits in REPAIRS:
        ents = [e for e in vfs.all(rel) if os.path.basename(e[1]).lower() == srcpak.lower()]
        if not ents:
            fails.append("repair %s: source pak %s not in the shipped set" % (rel, srcpak))
            continue
        raw = vfs.read(ents[-1])
        if hashlib.md5(raw).hexdigest() != md5:
            fails.append("repair %s: %s copy md5 %s != pinned %s" % (rel, srcpak, hashlib.md5(raw).hexdigest(), md5))
            continue
        nl = "\r\n" if b"\r\n" in raw else "\n"
        lines = raw.decode("latin-1").split(nl)
        for ln, old, new in edits:
            if lines[ln - 1].rstrip() != old:
                fails.append("repair %s:%d expected %r, found %r" % (rel, ln, old, lines[ln - 1]))
            else:
                lines[ln - 1] = new + "  // [smoke&fire D3/D4] repaired by gen_fx_pak.py, was: " + old.strip()
        out[rel] = nl.join(lines).encode("latin-1")
    return out, fails


SPRITESIZE = "scripts/coop_fx_spritesize.shader"
SPRITESIZE_SKIP = {
    # bug-2946: the lightglow corona of ~6,000 lamps, every muzzle glow and the headlights, restored under an Omaha
    # byte-identical rule - its 2x is left for the headlight owner to A/B (PLAN D2)
    "corona_util",
    # the only effect user of sandstorm02 is the mod's own weather dust veil (coop_dustveil_*), tuned in game at the
    # 4x size it has drawn at since the discstock upscale - shrinking it would retune the weather, not fix a retail effect
    "sandstorm02",
}


def shipped_vfs():
    """the shipped set WITHOUT this pak, so generated members never feed on their own output"""
    sys.path.insert(0, HERE)
    import fx_coverage as fc
    paks, _ver, _miss = fc.shipped_paks()
    paks = [p for p in paks if os.path.basename(p).lower() != "zzzzzzzzzzzzz_coop_fx.pk3"]
    return fc.PakVFS(paks)


def spritesize_shader(vfs):
    """[PLAN D2, bug-11244 class] retail spritegen shaders whose stage-0 image now loads LARGER from one of OUR paks
    (zzzzzzzzzz_coop_hd_discstock upscales a texture for its own shader and every other retail shader sharing that
    texture grows with it - puffystuff_light 4x, generalfireball_01 4x, sandstorm02 4x, snowplume_k5 4x) get
    spritescale * retail_w / loaded_w, so the particle keeps its retail world size (tr_sprite.c: width x spritescale)."""
    import fx_coverage as fc
    import discstock_vfs as dv
    sh = dv.Shaders(vfs)
    retail = fc.PakVFS(fc.retail_paks())
    out = []
    for n, (prio, fname, pak, name, body) in sorted(sh.defs.items()):
        if n in SPRITESIZE_SKIP or fc.kind(pak) != "retail" or not re.search(r"(?i)\bspritegen\b", body):
            continue
        imgs = dv.shader_images(body)
        if not imgs:
            continue
        im = imgs[0][1]
        _f, e = vfs.resolve_image(im)
        if not e or fc.kind(e[1]) != "ours":
            continue
        _rf, re_ = retail.resolve_image(im)
        now, ret = vfs.image_size(e), (retail.image_size(re_) if re_ else None)
        if not now or not ret or now[0] <= ret[0]:
            continue
        old = dv.shader_spritescale(body) or 1.0
        new = old * ret[0] / float(now[0])
        if re.search(r"(?im)^\s*spritescale\s+[-\d.]+", body):
            body2 = re.sub(r"(?im)^(\s*spritescale\s+)[-\d.]+", lambda m: m.group(1) + "%.5f" % new, body, count=1)
        else:
            body2 = re.sub(r"(?i)(\bspritegen\b[^\n]*\n)", lambda m: m.group(1) + "\tspritescale %.5f\n" % new, body, count=1)
        out.append("// %s (%s @ %s): stage-0 %s loads %dx%d from %s, retail %dx%d -> spritescale %.4f -> %.5f\n%s\n%s\n"
                   % (name, fname, os.path.basename(pak), im, now[0], now[1], os.path.basename(e[1]), ret[0], ret[1],
                      old, new, name, body2.strip()))
    head = ("// GENERATED by docs/tools/gen_fx_pak.py (spritesize_shader) - do not edit. Keeps retail sprites at their\n"
            "// retail world size where one of our HD paks enlarged their texture (PLAN D2). %d shaders.\n\n" % len(out))
    return (head + "\n".join(out)).replace("\r\n", "\n").encode("latin-1")


SOFTEDGE = "scripts/coop_aa_softedge.shader"   # sorts BEFORE coop_fx*.shader: inside one pak the first file wins


def softedge_shader(vfs, mem):
    """[smoke&fire Phase 1, layer p1] every smoke / fire / dust / blast SPRITE shader the game draws gets
    `qer_hzmSoftEdge <d>` (read by the gl2 renderer when r_hzmSpriteSoftPer is 1; gl1 skips qer_ keywords), d = 0.4 x
    the sprite's world size, clamped 16..128u: measured 2026-11-24, a 24-40u fade still shows a straight cut where a big
    fire meets the ground, 128u blends it. Re-emits the definition that WINS today - from this pak's own members first
    (cfx_* incl. the D6 fades, the D2 sprite sizes), else the shipped set - with only the keyword added."""
    import fx_coverage as fc
    import discstock_vfs as dv
    assets, _v, _m, _p = fc.build(False, ())
    fc.classify(assets)
    names = sorted(a["id"].split(":", 1)[1] for a in assets if a["kind"] == "sprite shader" and a["status"] != "excluded")
    own = {}
    for rel in sorted(mem):
        if rel.startswith("scripts/") and rel.endswith(".shader") and rel != SOFTEDGE:
            for ln, (nm, body) in dv.parse_shader_file(mem[rel].decode("latin-1")).items():
                own.setdefault(ln, (nm, body, rel))
    sh = dv.Shaders(vfs)
    out = []
    for n in names:
        if n in own:
            nm, body, src = own[n]
        else:
            d = sh.get(n)
            if d is None:
                continue
            nm, body, src = d[3], d[4], d[1]
        if not re.search(r"(?i)\bspritegen\b", body) or re.search(r"(?i)qer_hzmSoftEdge", body):
            continue
        size = fc.sprite_size(vfs, sh, n)[0] or 64.0
        sc = dv.shader_spritescale(body)
        w = fc.sprite_size(vfs, sh, n)[1]
        if n in own and w:
            size = w * (sc if sc else 1.0)
        dist = max(16.0, min(128.0, 0.4 * size))
        body2 = re.sub(r"\{", "{\n\tqer_hzmSoftEdge %.0f" % dist, body, count=1)
        out.append("// %s (from %s): world size %.0fu -> soft edge %.0fu\n%s\n%s\n" % (nm, src, size, dist, nm, body2.strip()))
    head = ("// GENERATED by docs/tools/gen_fx_pak.py (softedge_shader, layer p1) - do not edit. Per-sprite soft-particle\n"
            "// distances for smoke / fire / dust / blast sprites (r_hzmSpriteSoftPer 1). %d shaders.\n\n" % len(out))
    return (head + "\n".join(out)).replace("\r\n", "\n").encode("latin-1")


def shadows(overlay):
    """mod-tree copies of overlay files must stay at their pin (they ship lower and lose)"""
    man = json.load(open(MANIFEST, encoding="utf-8")) if os.path.isfile(MANIFEST) else {}
    fails = []
    for rel in sorted(overlay):
        p = os.path.join(MOD, *rel.split("/"))
        if os.path.isfile(p):
            m = hashlib.md5(open(p, "rb").read()).hexdigest()
            pin = man.get(rel, {}).get("shadow_md5")
            if pin is None:
                fails.append("%s: a mod-tree shadow exists and is not pinned in %s" % (rel, os.path.relpath(MANIFEST, ROOT)))
            elif m != pin:
                fails.append("%s: the MOD-TREE copy changed (md5 %s, pinned %s) - it does not ship (this pak wins); "
                             "edit docs/tools/assets/fx/pak/%s instead" % (rel, m, pin, rel))
    return fails


def render(mem):
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w") as z:
        for name in sorted(mem, key=lambda s: s.lower()):
            zi = zipfile.ZipInfo(name, STAMP)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, mem[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return bio.getvalue()


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "check"
    mem, fails, overlay = members()
    fails += shadows(overlay)
    sys.path.insert(0, HERE)
    import gen_blast_smoke
    if gen_blast_smoke.main("check"):
        fails.append("night blast files differ from docs/tools/gen_blast_smoke.py")
    vfs = shipped_vfs()
    mem[SPRITESIZE] = spritesize_shader(vfs)
    rep, rf = repaired(vfs)
    fails += rf
    for rel, data in rep.items():
        if rel in mem:
            fails.append("repair %s collides with an overlay/base member" % rel)
        mem[rel] = data
    if "p1" in LAYERS:
        mem[SOFTEDGE] = softedge_shader(vfs, mem)
    data = render(mem)
    if cmd == "build":
        if fails:
            print("gen_fx_pak: NOT built:\n  " + "\n  ".join(fails))
            return 1
        os.makedirs(os.path.dirname(PAK), exist_ok=True)
        open(PAK, "wb").write(data)
        print("gen_fx_pak: wrote %s (%d members, %d bytes, sha256 %s)" % (PAK, len(mem), len(data), sha(data)))
        return 0
    cur = open(PAK, "rb").read() if os.path.isfile(PAK) else b""
    if cur != data:
        fails.append("%s differs from its sources - run: python docs/tools/gen_fx_pak.py build" % os.path.relpath(PAK, ROOT))
    for f in fails:
        print("gen_fx_pak FAIL: " + f)
    print("gen_fx_pak: %s (%d members)" % ("OK" if not fails else "%d FAIL" % len(fails), len(mem)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
