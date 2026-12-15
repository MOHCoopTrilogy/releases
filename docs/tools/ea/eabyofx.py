"""eabyofx.py: the disc's OWN muzzle flashes, muzzle lights and impact decals for a converted European Assault level
[standins r8 2026-11-29, user "I don't want stand ins"]. Our own code, stdlib only; runs on the PLAYER's PC inside the
converter (eapack.build), output stays local: everything goes into the level pak under level-private names.

Decoded 2026-11-29 from the user's own Xbox USA disc (1_11; scratch H:\\hzm_work\\standins\\r8ea):
  DynamicLightTuning (object DB, words 15-24): colour A rgb w15-17 (0-255), colour B rgb w18-20, w21 (0 on all three),
      time s w22, radius m w23, Name w24.  Deagle_muzzle_light 200 160 100 / 150 110 50, 0.03 s, 4 m - named by every
      PlayerWeaponType except the M1 bazooka (field 46f0535d = CRC32 of the name); NPC_Muzzle_Light 100 80 50 / 75 50 25,
      0.03 s, 3 m (no record names it: the game code's); Grenade_Stick_Light 255 240 230 / 0 0 0, 0.01 s, 17 m.
  PlayerWeaponType efdceefd: the weapon's flash StaticObjectType (CRC32 of e.g. "PPSHMuzzleFlash"; its art part
      <name>_Art_1): ONE quad in the disc x-z plane (it faces down the barrel), uv on the first 64x64 cell of a 256x64
      sheet of 4 cells. e1b3ec4f = the display name ("PPSh", "Gewehr", "MP40 SMG", "MG42").
  EnemyWeaponType 458c50d3 (twice): ProcParticleType refs (CRC32 of the .xdd base name, original case). The rifles and
      SMGs: MuzzlePuff (camera-facing, 4 cells, 0.26 m, 0.06 s, additive, colour 128 128 66 of 128) + MuzzlePuff02 (a
      flame tongue along the shot, 0.276 m x 0.06-0.16 m). The MG42 crew: MG42MuzzlePuff / MG42MuzzlePuff02. No NPC
      weapon names a flash mesh; muzzleNPC_Art_0's texture is fully transparent (16x16, alpha 0) and nothing on 1_11
      references it (FIDELITY C89).
  DecalType (chunk records, class CRC32 "DecalType", the eadefs layout): Name e9915eb8 (CRC32), width f54de50f / height
      8c1a452f (m), texture d41b234d (a texture chunk id, eafx.parse). [r8b, DEFAULT.XBE: field handler 0xab800 -> struct
      +0x10..+0x20, decal placement 0xaad50] 970fc046 / 5b02bb49 = the min / max of a random scale (0xab07e: size =
      width / height x random(min, max)); 30b1419e = a random spin in degrees (0xab013: random(-A, +A)); 7ab84f80 /
      94c51280 (absent here, default 1) = the texture's cells across / down (a random cell). NO life: a placed decal
      (0x44 bytes: 4 corners + uvs + next) has no time and is drawn at full alpha until the pool of 100 (manager +0x120)
      is full, when the oldest decal of the type with the most decals goes (0xaa8b3) - as MOHAA's never-fading holes.
  The .cdb type table (sec8; header word 7 = 12 entries of 16 bytes; flconvert's footstep surfaces come from it):
      +6 u16 engine surface, +8 the impact decal (a DecalType Name, 0 = none), +12 the impact particle (RUS_Wood01,
      RUS_Stone02, RUS_Spark02, RUS_Sand01, RUS_Concrete01, RUS_Snow01 by CRC32).

What it writes (only for LEVELS): the decals' and flashes' tgas under textures/ea_<l>_byofx/, their shaders in
scripts/ea_<l>_byofx.shader (names ea_<l>_byofx_*: a level pak never overrides a stock name, TRAPS T6), the NPC flame
tongue as a mesh on the stock flash skeleton (models/fx/ea_<l>_byofx_*.tik), the AI gun copies' and the mounted MG42s'
flash blocks retargeted to the disc look, and fx/byo/coop_ea_<l>.fxmap - the per-map table the client reads
(cg_hzm_byofx.c, engine standins8-eng: player-gun flash, muzzle lights, impact decals). A client without that engine
ignores the file; nothing else changes.
"""
import re
import struct
import zlib

import eadb
import eafx
import eaprops
import shpx

LEVELS = ("1_11",)
ANIM_FPS = 15           # the 4 flash cells: the disc picks one per shot (code, not traced) - a sprite cycles them [PROV]

# the mod's player guns (shared bodies under models/weapons/byo/) per disc PlayerWeaponType display name (e1b3ec4f)
PLAYER_GUNS = {"PPSh": ("byo/ppsh_smg_ea",), "Gewehr": ("byo/g43_ea", "byo/coop_g43_irons_ea"), "MP40 SMG": ("byo/mp40_ea",)}
# guns the level has a flash for by NAME only (no player weapon of that kind on the level) [PROV]
PLAYER_BY_NAME = {"byo/kar98_ea": "Karabiner98MuzzleFlash", "byo/thompsonsmg_ea": "thompson_muzzle"}
# [standins r8b] a disc PlayerWeaponType whose light field 46f0535d is 0 has NO muzzle light: the tiki-path substring of
# every mod gun of that kind (the player's byo/bazooka_ea / _ea2 and the soldiers' coop_ea111_bazooka copy) -> fxmap
# "dlightoff", written before every other dlight line (the client takes the first matching line)
NO_LIGHT = {"M1 Bazooka": "bazooka"}
# the stock impact marks per engine surface the converted collision carries (flconvert 0.7.40: .cdb type -> surfaceparm)
CDB_SURF = {8: "snow", 11: "snow", 1: "wood", 5: "wood", 3: "stone", 7: "stone", 6: None, 4: "metal", 10: "metal",
            9: "glass"}     # 6 = sand: the engine draws no mark on sand, and the disc has no decal there either
STOCK_RADIUS = {"metal": 1.75}  # CG_MakeBulletHole: 2 units, metal 2 - 0.25
BLOOD = ("blood_splat", "blood_splat2")      # the bullet-hit blood marks (bh_human_uniform_*.tik decalshader)
# the grenade blast effects that carry the blast's one light (cg_specialfx: SFX_EXP_GREN_BASE / _SNOW / _PUDDLE)
GRENADE_FX = ("grenexp_base", "grenexp_snow", "grenexp_water")

F_NAME, F_W, F_H, F_TEX = 0xe9915eb8, 0xf54de50f, 0x8c1a452f, 0xd41b234d
F_SMIN, F_SMAX = 0x970fc046, 0x5b02bb49      # DecalType random scale min / max (0x30b1419e = random spin, degrees)
F_PW_FLASH, F_PW_NAME, F_EW_PFX = 0xefdceefd, 0xe1b3ec4f, 0x458c50d3


def crc(s):
    return zlib.crc32(s.encode("latin-1")) & 0xffffffff


def records(stream, cls):
    """[(id, [(field, type, raw bytes)])] of every chunk record of class `cls` (every field kept: a ref field may repeat)"""
    c, out, seen = crc(cls), [], set()
    for m in re.finditer(re.escape(struct.pack("<I", c)), stream):
        o = m.start() - 4
        if o < 0 or o % 4:
            continue
        try:
            ident, cl, size, _u, n = struct.unpack_from("<5I", stream, o)
        except struct.error:
            continue
        if cl != c or not (0 < n < 200 and 20 < size < 0x10000) or ident in seen:
            continue
        p, fs = o + 20, []
        for _i in range(n):
            h, t, s = struct.unpack_from("<3I", stream, p)
            if t > 16 or s > 4096:
                break
            fs.append((h, t, stream[p + 12:p + 12 + s]))
            p += 12 + s
        else:
            seen.add(ident)
            out.append((ident, fs))
    return out


def _u32(raw):
    return struct.unpack_from("<I", raw)[0] if len(raw) >= 4 else 0


def _f32(raw):
    return struct.unpack_from("<f", raw)[0] if len(raw) >= 4 else 0.0


def _get(fs, h, all_=False):
    v = [raw for f, _t, raw in fs if f == h]
    return v if all_ else (v[0] if v else None)


def lights(db):
    """{name: {"a": (r, g, b) 0-1, "b": (r, g, b), "life": s, "radius_m": m}}"""
    out = {}
    for r in db.of("DynamicLightTuning"):
        out[r.name] = {"a": tuple(round((r.u(15 + i) or 0) / 255.0, 3) for i in range(3)),
                       "b": tuple(round((r.u(18 + i) or 0) / 255.0, 3) for i in range(3)),
                       "life": round(r.f(22) or 0.0, 3), "radius_m": r.f(23) or 0.0}
    return out


def _cells(im, n):
    """the n equal cells of a horizontal sheet -> [(w, h, rgba)]"""
    cw = im["w"] // max(1, n)
    return [(cw, im["h"], eafx._crop(im["rgba"], im["w"], k * cw, 0, cw, im["h"])) for k in range(n)]


def _tint(rgba, rgb):
    if all(abs(c - 1.0) < 1e-3 for c in rgb):
        return bytes(rgba)
    b = bytearray(rgba)
    for i in range(3):
        b[i::4] = bytes(min(255, int(v * rgb[i] + 0.5)) for v in b[i::4])
    return bytes(b)


class Out:
    def __init__(self, level, files):
        self.level, self.files, self.sh = level, files, []
        self.pre = "ea_%s_byofx" % level
        self.tdir = "textures/ea_%s_byofx" % level

    def tga(self, name, w, h, rgba):
        rel = "%s/%s.tga" % (self.tdir, name)
        self.files[rel] = eafx.tga_bytes(w, h, rgba)
        return rel

    def sprite(self, key, cells, size_units, tint=(1.0, 1.0, 1.0)):
        """a camera-facing sprite of `size_units` width (sprite world size = image width x spriteScale, tr_sprite.c)"""
        paths = [self.tga("%s_%d" % (key, k), w, h, _tint(px, tint)) for k, (w, h, px) in enumerate(cells)]
        stage = ("animMap %d %s" % (ANIM_FPS, " ".join(paths))) if len(paths) > 1 else ("clampmap " + paths[0])
        name = "%s_%s" % (self.pre, key)
        self.sh.append("%s\n{\n\tsort nearest\n\tcull none\n\tnomipmaps\n\tspriteGen parallel_oriented\n\tspriteScale %.4f\n"
                       "\t{\n\t\t%s\n\t\tblendFunc GL_SRC_ALPHA GL_ONE\n\t\trgbGen vertex\n\t\talphaGen vertex\n\t}\n}\n"
                       % (name, size_units / float(cells[0][0]), stage))
        return name + ".spr"

    def decal(self, key, im):
        path = self.tga(key, im["w"], im["h"], bytes(im["rgba"]))
        name = "%s_%s" % (self.pre, key)
        self.sh.append("%s\n{\n\tpolygonOffset\n\t{\n\t\tclampmap %s\n\t\tblendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA\n"
                       "\t\trgbGen vertex\n\t\talphaGen vertex\n\t}\n}\n" % (name, path))
        return name

    def streak(self, key, im, length_m, height_m, tint, mohaa_base):
        """the flame tongue along the shot: two crossed quads from the muzzle forward on the stock flash skeleton
        (models/fx/muzflash/muzzleflash.skd, bone Box01: forward = bone -y, the flprops.muzzle_npc convention), its
        texture's left edge at the muzzle. Vertices at the disc size after the tik scale: spawned at scale 1"""
        tik = eaprops.effective_file(mohaa_base, "models/fx/muzflash.tik")
        if not tik:
            return None
        tik = tik.decode("latin-1")
        path = re.search(r"(?im)^\s*path\s+(\S+)", tik).group(1)
        skd = re.search(r"(?im)^\s*skelmodel\s+(\S+)", tik).group(1)
        sk = eaprops.effective_file(mohaa_base, path + "/" + skd)
        if not sk:
            return None
        bb, bn = eaprops.skd_bones(sk)
        if "Box01" not in bn:
            return None
        k = eaprops.WORLD_SCALE / float(re.search(r"(?im)^\s*scale\s+([\d.]+)", tik).group(1))
        ib, L_, h = bn.index("Box01"), length_m * k, height_m * k / 2.0
        quads = (((0, 0, h), (0, -L_, h), (0, 0, -h), (0, -L_, -h), (1.0, 0.0, 0.0)),
                 ((h, 0, 0), (h, -L_, 0), (-h, 0, 0), (-h, -L_, 0), (0.0, 0.0, 1.0)))
        verts = []
        for q in quads:
            for p, uv in zip(q[:4], ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1.0))):
                verts.append((p, q[4], uv, [(ib, 1.0, p)]))
        tris = [(0, 1, 2), (2, 1, 3), (4, 5, 6), (6, 5, 7)]
        mdir = "models/fx/%s" % self.pre
        self.files["%s/%s.skd" % (mdir, key)] = eaprops.write_skd(self.pre + "_" + key, bb, len(bn), [(key, verts, tris)])
        tp = self.tga(key, im["w"], im["h"], _tint(im["rgba"], tint))
        name = "%s_%s" % (self.pre, key)
        self.sh.append("%s\n{\n\tsort nearest\n\tcull none\n\t{\n\t\tclampmap %s\n\t\tblendFunc GL_SRC_ALPHA GL_ONE\n"
                       "\t\talphaGen vertex\n\t}\n}\n" % (name, tp))
        t = eaprops._retarget_tik(tik, mdir, key + ".skd", ["\tsurface %s shader %s" % (key, name)], anim_path=path)
        rel = "models/fx/%s_%s.tik" % (self.pre, key)
        hd, nl_, rest = t.partition("\n")      # the TIKI header stays the first line
        self.files[rel] = (hd + nl_ + "// GENERATED on this PC by the European Assault converter (eabyofx): the disc's "
                           "muzzle flame tongue\n" + rest).encode("latin-1")
        return rel


_FLASH_RX = re.compile(r"muzflash\.tik|muzsprite\.spr", re.I)


def retarget_flash(t, blocks):
    """every run of flash blocks in a gun tik (models/fx/muzflash.tik / muzsprite.spr; the FL _disc_flash rule) becomes
    the disc's flash ONCE per shot: the first block of a run is replaced by `blocks` (each (model, life)) under its own
    entry kind and tag, the rest of the run and the live corona_util glows are commented. -> (text, runs, commented)"""
    lines = t.split("\n")
    out, i, n_set, n_off, prev = [], 0, 0, 0, False
    while i < len(lines):
        ln = lines[i]
        code = ln.split("//")[0]
        m = re.match(r"(\s*)entry\s+(tagspawn(?:linked)?)\s+(\S+)\s*$", code)
        if m and i + 1 < len(lines) and lines[i + 1].split("//")[0].strip() == "(":
            j = i + 1
            while j < len(lines) and lines[j].split("//")[0].strip() != ")":
                j += 1
            block = lines[i:j + 1]
            live = [b.split("//")[0] for b in block]
            fl = any(_FLASH_RX.search(b) for b in live)
            if fl or any("corona_util" in b for b in live):
                if prev or not fl:
                    out += ["//" + b for b in block]
                    n_off += 1
                else:
                    ind = m.group(1)
                    for model, life in blocks:
                        out += ["%sentry %s %s" % (ind, m.group(2), m.group(3)), ind + "(", ind + "\tcount 1",
                                ind + "\tmodel " + model, ind + "\tcolor 1.00 1.00 1.00", ind + "\talpha 1.00",
                                ind + "\tscale 1.00", ind + "\tlife %.3f" % life, ind + ")"]
                    out += ["//" + b for b in block]
                    n_set += 1
                prev = True
                i = j + 1
                continue
        if code.strip():
            prev = False
        out.append(ln)
        i += 1
    return "\n".join(out), n_set, n_off


def _cdb_types(L):
    """{collision type: (decal name CRC, particle CRC)} and {type: area m2} from the level's .cdb"""
    import eacdb
    table, area = {}, {}
    for name in sorted(k for k in L.rez if k.endswith(".cdb")):
        d = L.rez[name]
        h = struct.unpack_from("<12I", d, 0)
        for k in range(min(h[7], 64)):
            if not table.get(k, (0, 0))[0]:
                table[k] = struct.unpack_from("<2I", d, h[8] + 16 * k + 8)
        vs, ts, surf = eacdb.read(d)
        for (a, b, c), (f, _s) in zip(ts, surf):
            u = [vs[b][i] - vs[a][i] for i in range(3)]
            v = [vs[c][i] - vs[a][i] for i in range(3)]
            x = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            area[f] = area.get(f, 0.0) + 0.5 * sum(e * e for e in x) ** 0.5
    return table, area


def _decal_radius(mohaa_base, shader):
    """the mean decalradius of the tiks that spawn `shader` as a decal (bh_human_uniform_*), None if no tik does"""
    rs = []
    for tik in ("models/fx/bh_human_uniform_hard.tik", "models/fx/bh_human_uniform_lite.tik"):
        b = eaprops.effective_file(mohaa_base, tik)
        if not b:
            continue
        live = "\n".join(x.split("//")[0] for x in b.decode("latin-1").split("\n"))
        for m in re.finditer(r"(?mi)^\s*decalshader\s+(\S+)\s*\n\s*decalradius\s+([\d.]+)", live):
            if m.group(1).lower() == shader:
                rs.append(float(m.group(2)))
    return sum(rs) / len(rs) if rs else None


def build(L, level, mohaa_base, files, lines, log=print, db=None):
    """-> summary dict (empty when the level is not in LEVELS)"""
    if level not in LEVELS or not mohaa_base:
        return {}
    st = L.stream
    db = db or eadb.DB(st)
    O = Out(level, files)
    U = eaprops.WORLD_SCALE
    fx = ["// GENERATED on this PC by the European Assault converter (eabyofx.py): the disc's own muzzle flashes, muzzle",
          "// lights and impact decals for coop_ea_%s. Read by the client (cg_hzm_byofx.c) on this map only; a client" % level,
          "// without that engine ignores it. First matching line wins: gun-specific lines first.", ""]
    summary = {"flash": 0, "ai": 0, "dlight": 0, "decal": 0}

    # ---- the level's art: StaticObject flash quads (player) and ProcParticle systems (NPC) ----
    S = eaprops._sob_store(st)
    parts = {}
    for p in S.models:
        parts.setdefault(crc(re.sub(r"_Art_\d+$", "", p)), p)
    defs, tex = eafx.parse(st)
    sprites = eafx.Sprites(st, tex, level, {})
    by_crc = {}
    for d in defs.values():
        fn = d.b.get(eafx.K_FILE) or ""
        by_crc[crc(re.split(r"[\\/]", fn)[-1].rsplit(".", 1)[0])] = d

    qc = {}

    def quad(part):
        if part not in qc:
            qc[part] = _quad(part)
        return qc[part]

    def _quad(part):
        ms = S.mesh(part) or []
        if len(ms) != 1 or not ms[0]["tris"]:
            return None
        m = ms[0]
        shp = eaprops._shapes(st, {(m["tex"] or "").split("+")[0]})
        im = next(iter(shp.values()), None)
        if im is None or im.get("rgba") is None:
            return None
        xs = [v[0] for v in m["pos"]]
        us = [uv[0] for uv in m["uv"] or [(0.0, 0.0)]]
        n = max(1, int(round(1.0 / max(1e-3, max(us) - min(us)))))     # the quad shows 1 cell of n
        return im, n, max(xs) - min(xs)

    # ---- player guns: the disc's first-person flash quad (as a camera-facing sprite: one cell faces the camera in
    # first person; a quad along the barrel would vanish edge-on for the other players), one per shot ----
    lt = lights(db)
    pl = lt.get("Deagle_muzzle_light")
    pw = {}
    for ident, fs in records(st, "PlayerWeaponType"):
        nm = (_get(fs, F_PW_NAME) or b"").split(b"\0")[0].decode("latin-1")
        fr = _get(fs, F_PW_FLASH)
        lr = _get(fs, 0x46f0535d)
        pw[nm] = (parts.get(_u32(fr)) if fr else None, _u32(lr) if lr else 0)
    for nm, sub in sorted(NO_LIGHT.items()):
        if nm in pw and not pw[nm][1]:
            fx.append("// %s: no DynamicLightTuning on the disc (PlayerWeaponType 46f0535d = 0): no muzzle light, player or AI" % nm)
            fx.append("dlightoff %s" % sub)
            summary["dlight"] += 1
    if len(fx) > 4:
        fx.append("")
    guns = []
    for nm, gl in sorted(PLAYER_GUNS.items()):
        part, light = pw.get(nm, (None, 0))
        if part:
            guns += [(g, part, light) for g in gl]
        else:
            log("eabyofx: the disc has no", nm, "player flash; stock for", ", ".join(gl))
    for g, base in sorted(PLAYER_BY_NAME.items()):
        part = parts.get(crc(base))
        if part:
            guns.append((g, part, crc("Deagle_muzzle_light")))
    made = {}
    for g, part, light in guns:
        if part not in made:
            q = quad(part)
            made[part] = O.sprite("pf_" + re.sub(r"_Art_\d+$", "", part).lower(), _cells(q[0], q[1]), q[2] * U) if q else None
        spr = made[part]
        if not spr:
            log("eabyofx: no quad in", part, "; stock flash for", g)
            continue
        fx.append("// %s: %s (%.2f m)" % (g, part, quad(part)[2]))
        fx.append("flash muzflash.tik %s 1 1 %s" % (spr, g))
        fx.append("flash muzsprite.spr %s 1 1 %s" % (spr, g))
        fx.append("flashoff corona_util.spr %s" % g)
        summary["flash"] += 1
        if pl and light == crc("Deagle_muzzle_light"):
            fx.append("dlight %.3f %.3f %.3f %.0f %.3f %s" % (pl["a"] + (pl["radius_m"] * U, pl["life"], g)))
            summary["dlight"] += 1
    fx.append("")

    # ---- the soldiers' guns: MuzzlePuff (sprite) + MuzzlePuff02 (flame tongue) from their EnemyWeaponType ----
    npc = {}
    for ident, fs in records(st, "EnemyWeaponType"):
        ds = [by_crc.get(_u32(x)) for x in _get(fs, F_EW_PFX, True)]
        ds = [d for d in ds if d is not None]
        if ds:
            key = "mg42" if any("mg42" in d.name for d in ds) else ("tank" if any("tank" in d.name for d in ds) else "npc")
            npc.setdefault(key, ds)

    def npc_blocks(key):
        ds = npc.get(key)
        if not ds:
            return None
        out = []
        for d in sorted(ds, key=lambda d: d.name):     # MuzzlePuff (the flash) before MuzzlePuff02 (the tongue)
            im = sprites.image(d.tex())
            if im is None:
                continue
            tint = tuple(max(0.0, d.g("ColorStart" + c, 128)) / 128.0 for c in "RGB")
            life = max(0.02, d.g("PartLifetime", 0.06))
            w, hmin, hmax = abs(d.g("SizeMinWidth", 0.1)), abs(d.g("SizeMinHeight", 0.1)), abs(d.g("SizeMaxHeight", 0.1))
            if d.g("SizeMinWidth", 0.1) < 0:       # negative width: the particle stretched along the shot
                rel = O.streak("%s_%s" % (key, d.name), im, 2 * w, hmin + hmax, tint, mohaa_base)
            else:
                rel = O.sprite("%s_%s" % (key, d.name), _cells(im, max(1, int(d.g("HorizCount", 1)))), 2 * w * U, tint)
            if rel:
                out.append((rel, life))
        return out or None

    blk = {"npc": npc_blocks("npc"), "mg42": npc_blocks("mg42"), "tank": npc_blocks("tank")}
    nl = lt.get("NPC_Muzzle_Light")
    for rel in sorted(files):
        if re.match(r"models/weapons/coop_ea%s_\w+\.tik$" % level.replace("_", ""), rel):
            b = blk["npc"]
        elif re.match(r"models/statweapons/ea_%s_mg42\w*\.tik$" % level, rel):
            b = blk["mg42"]
        elif rel == "models/vehicles/ea_%s_panzer_mg.tik" % level:
            b = blk["tank"]     # [eapass 2026-12-14] TankMuzzlePuff / 02 = the weapon of Veh_Panzer_IV: its hull MG (20 rounds a burst)
        else:
            continue
        if not b:
            continue
        t, ns, nc = retarget_flash(files[rel].decode("latin-1"), b)
        # cache the disc models beside the stock flash's own cache line (no load on the first shot)
        t = re.sub(r"(?m)^([ \t]*)cache[ \t]+(?:models/fx/muzflash\.tik|muzsprite\.spr)[ \t]*$",
                   lambda m: "\n".join(m.group(1) + "cache " + x for x, _l in b) + "\n" + m.group(0), t, count=1)
        if ns:
            files[rel] = t.encode("latin-1")
            summary["ai"] += 1
            log("eabyofx:", rel, "flash runs", ns, "commented", nc)
    if nl:
        fx.append("// the soldiers' guns and the mounted MG42s: NPC_Muzzle_Light (colour A; B %.3f %.3f %.3f not used)" % nl["b"])
        for g in ("coop_ea%s_" % level.replace("_", ""), "ea_%s_mg42" % level):
            fx.append("dlight %.3f %.3f %.3f %.0f %.3f %s" % (nl["a"] + (nl["radius_m"] * U, nl["life"], g)))
            summary["dlight"] += 1
        fx.append("")
    # [standins r8b, user "as disc"] the stick grenade's blast light: Grenade_Stick_Light (named by no record - the game
    # code's, as NPC_Muzzle_Light). The client plays grenexp_base + a surface effect per blast (cg_parsemsg
    # CG_MakeExplosionEffect; on snow grenexp_snow alone, in water grenexp_water alone): the one effect that always plays
    # takes the disc light, every other grenexp_* light is dropped - one light per blast, as the disc
    gl = lt.get("Grenade_Stick_Light")
    if gl:
        fx.append("// the stick grenade's blast: Grenade_Stick_Light (colour A; B %.3f %.3f %.3f not used), %.0f m, %.3f s"
                  % (gl["b"] + (gl["radius_m"], gl["life"])))
        for t in GRENADE_FX:
            fx.append("fxlight %s %.3f %.3f %.3f %.0f %.3f" % ((t,) + gl["a"] + (gl["radius_m"] * U, gl["life"])))
            summary["dlight"] += 1
        fx.append("fxlightoff grenexp_")
        fx.append("")

    # ---- impact decals: the .cdb type table names each collision type's decal ----
    decals = {}
    for ident, fs in records(st, "DecalType"):
        nm, tx = _get(fs, F_NAME), _get(fs, F_TEX)
        if nm and tx:
            sc = [_f32(_get(fs, f) or b"") for f in (F_SMIN, F_SMAX)]
            decals[_u32(nm)] = {"w": _f32(_get(fs, F_W) or b""), "tex": _u32(tx), "id": ident,
                                "s": (sc[0] + sc[1]) / 2.0 if all(sc) else 1.0}     # the mean of the random scale
    table, area = _cdb_types(L)
    pick, used = {}, set()
    for k, (dc, _pc) in sorted(table.items()):
        surf = CDB_SURF.get(k)
        if not surf or dc not in decals:
            continue
        used.add(dc)
        cur = pick.get(surf)
        if cur is None or area.get(k, 0.0) > cur[1]:
            if cur is not None and cur[0] != dc:
                log("eabyofx: %s marks: type %d's decal (%.0f m2) over type %d's (%.0f m2)" % (surf, k, area.get(k, 0.0),
                                                                                              cur[2], cur[1]))
            pick[surf] = (dc, area.get(k, 0.0), k)
        elif cur[0] != dc:
            log("eabyofx: %s marks keep type %d's decal; type %d's (%.0f m2) is not used" % (surf, cur[2], k, area.get(k, 0.0)))

    def dshader(dc):
        dd = decals[dc]
        if "sh" not in dd:
            dd["sh"] = None
            if dd["tex"] in tex:
                p, sz = tex[dd["tex"]]
                o = st.find(b"SHPX", p, p + sz)
                for im in (shpx.decode(st, o) if o >= 0 else ()):
                    if im.get("rgba") is not None:
                        dd["sh"] = O.decal("dec_%08x" % dd["id"], im)
                        break
        return dd["sh"]

    fx.append("// impact marks: the decal the disc's collision type table names for the surface (width m x the mean of its")
    fx.append("// random scale -> radius); no life: the disc's decals never fade (a pool of 100 recycles the oldest)")
    for surf, (dc, a, k) in sorted(pick.items()):
        sh = dshader(dc)
        if not sh:
            continue
        mult = decals[dc]["w"] * decals[dc]["s"] * U / 2.0 / STOCK_RADIUS.get(surf, 2.0)
        fx.append("decal bhole_%s %s %.3f" % (surf, sh, mult))
        summary["decal"] += 1
    # the one DecalType no collision type names: read as the blood mark [PROV: by its look, dark red-brown, 8 cm]
    left = [dc for dc in decals if dc not in used]
    if len(left) == 1 and dshader(left[0]):
        for b in BLOOD:
            r = _decal_radius(mohaa_base, b)
            if r:
                fx.append("decal %s %s %.3f" % (b, decals[left[0]]["sh"], decals[left[0]]["w"] * decals[left[0]]["s"] * U / 2.0 / r))
                summary["decal"] += 1
    elif left:
        log("eabyofx: %d decal types no surface names; blood stays stock" % len(left))
    fx.append("")
    files["scripts/%s.shader" % O.pre] = ("// GENERATED on this PC by the European Assault converter (eabyofx)\n\n"
                                          + "\n".join(O.sh)).encode("latin-1")
    # [discfx 2026-12-01, FIDELITY FX1] bullet impacts: the .cdb type table's own particle system per surface (eanativefx)
    try:
        import eanativefx
        fx += eanativefx.build(L, level, files, U, log)
    except Exception as e:      # never fails the conversion: the stock impacts stay
        log("eanativefx: skipped (%s)" % e)
    files["fx/byo/coop_ea_%s.fxmap" % level] = ("\n".join(fx) + "\n").encode("latin-1")
    log("eabyofx: %d player flashes, %d AI tiks, %d lights, %d decals -> fx/byo/coop_ea_%s.fxmap" % (
        summary["flash"], summary["ai"], summary["dlight"], summary["decal"], level))
    return summary
