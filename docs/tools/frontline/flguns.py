"""[flguns] Frontline disc guns - the converter stage (runs on the PLAYER's PC, after the level loop of `hzmconv add`).

The player's own disc gives the first-person gun meshes, their textures and the gun clips; the player's MOHAA install
gives the base guns (bone blocks, rows, wavs). Everything that is computed from the disc is computed HERE, never
shipped: the cut (level 7_1 level.viv weapon DMFs), the sight solve (flgunsight + the ship-safe spec table
discguns_sights.json), the sound decode (7_1GunBnk.abk through the converter's own vgmstream), the fit (flgunfit + the
ship-safe discguns_baserows.json) and the upscale (flgunup, the converter's own realesrgan).

Output: ONE pak in the home, zzzzzzzzzzzzzzzzzzzz_byo_guns_fl.pk3 (models, sounds, shaders, textures and
scripts/hzm_adssights_byo_fl.txt - the sight rows, which are also the ownership marker the engine looks for). The
level paks are never touched. Entries are sorted with a fixed timestamp, so the same disc and install give the same
pak bytes. A gun whose base is missing from the install (an older mod build) is skipped, never a failed conversion;
no gun at all -> no pak (an old one is removed).

    convert(image, home, mohaa, progress, opts) -> [pak path] or []
    opts: vgm (vgmstream-cli.exe), esrgan (realesrgan-ncnn-vulkan.exe), upscale (default True), keys"""
import math
import os
import shutil
import struct
import tempfile
import zipfile

import numpy as np

PAK = "zzzzzzzzzzzzzzzzzzzz_byo_guns_fl.pk3"
ROWS_FILE = "scripts/hzm_adssights_byo_fl.txt"
KEYS = ["fl_th", "fl_bar", "fl_mp40", "fl_stg44", "fl_sg",                      # batch 1
        "fl_m1", "fl_colt", "fl_p38", "fl_silpis",                                  # batch 2 (2026-11-16)
        "fl_spring", "fl_g43",                                                      # batch 3: scoped
        "fl_bazooka", "fl_panzer",                                                  # batch 4: launchers
        "fl_markIIgrenade", "fl_stickgrenade",                                      # batch 5: grenades
        "fl_kar98",                                                                 # batch 6: the AI-held Kar98 mesh
        "fl_mg42p", "fl_r713", "fl_sten", "fl_enfield"]                                                      # batch 7: AI-only guns (flgerguns)
import flgunfit as _fgf
if not _fgf.KAR98_PLAYER:           # [user 2026-11-29: "Stock"] the player's Kar98 is the stock one: batch 6 is not built
    KEYS.remove("fl_kar98")
LEVEL = "7_1"                       # the level whose level.viv carries every Frontline first-person gun + GunBnk
ZIP_TIME = (2026, 1, 1, 0, 0, 0)
DMF = {"th": "th_weapon.dmf", "bar": "bar_weapon.dmf", "mp40": "mp40_weapon.dmf", "stg44": "stg44_weapon.dmf",
       "sg": "sg_weapon.dmf", "m1": "m1_weapon.dmf", "colt": "colt_weapon.dmf", "p38": "p38_weapon.dmf",
       "silpis": "silpis_weapon.dmf", "spring": "spring_weapon.dmf", "g43": "g43_weapon.dmf",
       "bazooka": "bazooka_weapon.dmf", "panzer": "panzer_weapon.dmf",
       "markIIgrenade": "markIIgrenade_weapon.dmf", "stickgrenade": "stickgrenade_weapon.dmf"}
GUNBONES = ("weapon", "bolt", "mag", "clip", "hammer", "handgrip", "bipod", "weapon_0")
# [standins 2026-11-24] a gun with no first-person mesh on the disc: the AI-held object mesh of a level (flcore.Level.mesh:
# metres, +y = muzzle, z up, one rigid piece). bolt = the box [y0, y1, x0, x1, z0, z1] (mesh metres) whose whole triangles
# go onto the base bolt bone (the Kar98 handle: it sticks out right of the receiver, x > 0.012)
# [flgerguns 2026-12-20] hq = a flgunloft.RECIPES key: the AI mesh is rebuilt for the eye distance at conversion time
# (rounded lofts, a swept trigger guard, added sights, a new 2048 atlas baked from the disc texture); the recipe gives
# the bolt pieces their bones, so the bolt box is not used then
MSH = {"kar98": dict(level="1_1", msh="KAR98.msh", bolt=(-0.175, -0.125, 0.012, 0.05, -0.06, 0.06), hq="kar98"),
       # [flgerguns 2026-12-20] the mounted MG42's AI mesh as the portable gun: muzzle -y on the disc (flip); its bipod
       # stands splayed under the jacket - closed (each leg turned in about its hinge) and folded back along the jacket
       "r713": dict(level="5_3", msh="EnemyMauserR713.msh", hq="r713"),
       "sten": dict(level="3_3", msh="enemysten.msh", hq="sten"),
       "enfield": dict(level="3_3", msh="enemyleeenfield.msh", hq="enfield"),
       "mg42p": dict(level="1_1", msh="mg42gun.msh", flip=True, hq="mg42", fold=[
           {"box": [0.0, 0.3, -0.05, 0.05, -0.01, 0.236], "steps": [("y", 50, [0.02, 0, 0.237]), ("x", -90, [0, 0, 0.237]), ("t", [0.027, 0, 0.032])]},
           {"box": [-0.3, 0.0, -0.05, 0.05, -0.01, 0.236], "steps": [("y", -50, [-0.02, 0, 0.237]), ("x", -90, [0, 0, 0.237]), ("t", [-0.025, 0, 0.032])]}])}


# ------------------------------------------------------------------ the disc cut (private fldisc.py / fl_gunpart.py)
def read_dmf(b):
    """flchar.read_dmf with the bind rotations at their real offset: right after the bone names, 16-aligned
    (0x5c + 16 * bones). flchar reads 0x4c0, which is that offset only for the 70-bone character bodies; a weapon
    .dmf has 47-55 bones (bug-11285, the floating Thompson magazine)."""
    import flchar
    d = flchar.read_dmf(b)
    nb = struct.unpack_from("<I", b, 0x48)[0]
    o = (0x5c + 16 * nb + 15) & ~15
    d["rot"] = [struct.unpack_from("<3h", b, o + 6 * i) for i in range(nb)]
    return d


def is_gun(b):
    b = b.lower()
    return any(b.startswith(g) for g in GUNBONES)


def _rot(axis, deg):
    a = math.radians(deg)
    c, s_ = math.cos(a), math.sin(a)
    i = "xyz".index(axis)
    R = np.eye(3)
    j, k = (i + 1) % 3, (i + 2) % 3
    R[j, j], R[j, k], R[k, j], R[k, k] = c, -s_, s_, c
    return R


def xform_msh(V, m):
    """[flgerguns 2026-12-20] MSH[key] "flip": the mesh's muzzle is -y (mg42gun.msh): turned 180 deg about z so +y = muzzle
    as for every other gun. "fold": [{"box": [x0, x1, y0, y1, z0, z1], "steps": [(axis, deg, pivot), ...]}] - the
    vertices in the box (after the flip) turn about each pivot in order (the MG42's bipod legs, splayed and down on the
    AI mesh, closed and folded back under the jacket for a carried gun)"""
    if m.get("flip"):
        V = V * np.array([-1.0, -1.0, 1.0])
    for f in m.get("fold", ()):
        x0, x1, y0, y1, z0, z1 = f["box"]
        sel = (V[:, 0] >= x0) & (V[:, 0] <= x1) & (V[:, 1] >= y0) & (V[:, 1] <= y1) & (V[:, 2] >= z0) & (V[:, 2] <= z1)
        P = V[sel]
        for st in f["steps"]:
            if st[0] == "t":                    # ("t", [dx, dy, dz]): a move (the folded legs in under the jacket)
                P = P + np.asarray(st[1], float)
                continue
            axis, deg, piv = st
            piv = np.asarray(piv, float)
            P = (P - piv) @ _rot(axis, deg).T + piv
        V = V.copy()
        V[sel] = P
    return V


class DiscGuns:
    """the 7_1 level.viv of the player's disc, opened once: load(key) -> {"parts": [...], "tex": {name: (w, h, rgba)}}"""

    def __init__(self, disc, lv=LEVEL):
        import flcore
        import flchar
        self.disc = disc
        self.files = disc.viv_members(flcore.level_dir(lv) + "level.viv")
        self.tpk = {}
        for k in self.files:
            if k.lower().endswith(".tpk"):
                self.tpk.update(flchar.read_tpk(self.files[k]))

    def load_msh(self, key):
        """[standins] MSH[key] -> {"parts", "tex"} in the shape load() gives (one part per textured draw, bone "weapon" or
        "bolt"; texture names made path-safe: <key>_<n>)"""
        import flcore
        m = MSH[key]
        L = flcore.Level(self.disc, m["level"])
        parts, texs = [], {}
        y0, y1, x0, x1, z0, z1 = m.get("bolt") or (0, 0, 0, 0, 0, 0)
        for dd in L.mesh(m["msh"]):
            t = L.texture(dd["tex"]) if dd["tex"] else None
            if not dd["tris"] or not t or t.get("rgba") is None:
                continue
            tn = "%s_%d" % (key, len(texs))
            texs[tn] = (t["w"], t["h"], bytes(t["rgba"]))
            V = xform_msh(np.array(dd["verts"], dtype=float)[:, :3], m)
            inb = (V[:, 1] >= y0) & (V[:, 1] <= y1) & (V[:, 0] >= x0) & (V[:, 0] <= x1) & (V[:, 2] >= z0) & (V[:, 2] <= z1)
            T = np.array(dd["tris"], dtype=int)
            bolt = np.zeros(len(V), bool)
            bolt[np.unique(T[inb[T].all(1)])] = True     # whole triangles only
            parts.append({"tex": tn, "V": V, "UV": np.array(dd["uvs"], dtype=float)[:, :2], "T": T,
                          "bone": ["bolt" if b else "weapon" for b in bolt]})
        if not parts:
            raise KeyError("%s: %s has no textured draw on %s" % (key, m["msh"], m["level"]))
        d = {"parts": parts, "tex": texs}
        if m.get("hq") and os.environ.get("FL_GUNHQ", "1") == "1":
            import flgunloft
            up = None
            if getattr(self, "esrgan", None):
                import flgunup
                up = lambda img: flgunup.upscale_rgba(self.esrgan, img)
            d = flgunloft.rebuild(d, flgunloft.RECIPES[m["hq"]], up)
            self.hq_report = getattr(self, "hq_report", {})
            self.hq_report[key] = d.pop("report")
        return d

    def load(self, key):
        import flchar
        if key in MSH:
            return self.load_msh(key)
        dmf = DMF[key]
        d = read_dmf(self.files[dmf])
        skl = flchar.read_skl(self.files[dmf.split("_weapon")[0] + "_weapon.skl"])
        B = flchar.bind(skl, d)
        parts, texs = [], {}
        for me in d["meshes"]:
            if not me["tex"] or me["tex"].upper() not in self.tpk:
                continue
            V, UV, T, BN = [], [], [], []
            for pal, P, U in me["batches"]:
                base = len(V)
                for p, u in zip(P, U):
                    a, b, w = d["wts"][pal[min(int(round(u[2] / 3.0)), len(pal) - 1)]]
                    J, R = B[d["names"][a]]
                    V.append(flchar._add(flchar._mv(R, p[:3]), J))
                    UV.append((u[0], u[1]))
                    BN.append(d["names"][a])
                T += [(base + x, base + y, base + z) for x, y, z in flchar.strip_tris([tuple(p[:3]) for p in P])]
            keep = [t for t in T if all(is_gun(BN[i]) for i in t)]
            if not keep:
                continue
            used = sorted({i for t in keep for i in t})
            remap = {i: k for k, i in enumerate(used)}
            tn = me["tex"]
            texs[tn] = self.tpk[tn.upper()]
            parts.append({"tex": tn, "V": np.array([V[i] for i in used]), "UV": np.array([UV[i] for i in used]),
                          "T": np.array([[remap[i] for i in t] for t in keep]), "bone": [BN[i] for i in used]})
        return {"parts": parts, "tex": texs}


# ------------------------------------------------------------------ the rocket (standins r7 2026-11-29)
# The disc's generic launcher projectile, bazookashell.msh (in every Frontline level.viv: 167 verts, 1.29 m with its tail rod,
# nose +y, metres, z up). It goes onto the stock shell's skeleton (projectile_bazooka.skd: one bone, Box01; the stock mesh
# lies along bone y with its NOSE at -y, so the disc's +y nose is turned 180 degrees about z), at the converted soldiers'
# 52 u/m. Written as the setup the mod's shipped projectile stubs `$include` (gen_disc_stubs.PROJ): only this player's
# client draws it, the stubs' init (speed, damage, trail, fly sound) and the stock shell's own idle clip stay.
SHELL = {"key": "fl_bazooka", "level": "1_1", "msh": "bazookashell.msh", "stub": "bazookashell_fl",
         "skd": "models/ammo/bazooka_shell/projectile_bazooka.skd", "bone": "Box01", "scale": 52.0}


def shell_files(disc, vfs):
    """-> {pak path: bytes} the disc rocket's setup / skd / textures / shader; {} when the install lacks the stub (an older
    mod build) or the stock skeleton, or the level lacks the mesh"""
    import hashlib
    import flcore
    import flprops
    import eaprops
    from PIL import Image
    s = SHELL
    setup = "models/projectiles/byo/setup/%s.txt" % s["stub"]
    sk = vfs.read(s["skd"])
    if vfs.read(setup) is None or sk is None:
        return {}
    bb, bn = eaprops.skd_bones(sk)
    if s["bone"] not in bn:
        return {}
    L = flcore.Level(disc, s["level"])
    if s["msh"] not in L.files:
        return {}
    k = s["scale"]
    files, meshes, texs = {}, [], {}
    tdir = "textures/byo_guns/%s" % s["stub"]        # flgunup upscales every textures/byo_guns/*/*.tga
    for d in L.mesh(s["msh"]):
        t = L.texture(d["tex"]) if d["tex"] else None
        if not d["tris"] or not t or t.get("rgba") is None:
            continue
        rgba = bytes(t["rgba"])
        key = hashlib.md5(rgba).hexdigest()[:8]
        if key not in texs:
            files["%s/%s.tga" % (tdir, key)] = _tga_rgba(t["w"], t["h"], rgba)
            texs[key] = min(rgba[3::4]) < 250
        meshes.append(([(-v[0] * k, -v[1] * k, v[2] * k) for v in d["verts"]], d["uvs"], list(d["tris"]), key))
    if not meshes:
        return {}
    flprops.eaprops = eaprops
    ib, fr = bn.index(s["bone"]), ((0.0, 0.0, 0.0), eaprops.axes((0.0, 0.0, 0.0)))
    ss = flprops._surf_tris(meshes, "flshell", lambda kk, j: (ib, fr, 1.0))
    mdir = "models/byo/%s" % s["stub"]
    files["%s/%s.skd" % (mdir, s["stub"])] = eaprops.write_skd("byo_" + s["stub"], bb, len(bn), [x[:3] for x in ss])
    sh = []
    for key, cut in sorted(texs.items()):
        sh.append("byo_%s_%s\n{\n\tcull none\n\t{\n\t\tmap %s/%s.tga\n%s\t\trgbGen lightingSpherical\n\t}\n}\n" % (
            s["stub"], key, tdir, key, "\t\talphaFunc GE128\n\t\tdepthWrite\n" if cut else ""))
    files["scripts/byo_guns_%s.shader" % s["stub"]] = "\n".join(sh).encode()
    seen, sl = set(), []
    for x in ss:
        if x[0] not in seen:
            seen.add(x[0])
            sl.append("\tsurface %s shader byo_%s_%s" % (x[0], s["stub"], x[3]))
    files[setup] = "\n".join(
        ["// HZM coop discguns: CONVERTED on this PC from the player's own disc (never shipped): the disc's %s on the" % s["msh"],
         "// stock shell skeleton. Overrides the shipped setup of the rocket stubs (gen_disc_stubs.PROJ).",
         "setup", "{", "\tscale 1.0", "\tlod_scale 30", "\tpath %s" % mdir, "\tskelmodel %s.skd" % s["stub"]] + sl
        + ["}", ""]).encode()
    return files


def _tga_rgba(w, h, rgba):
    hdr = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 8)
    a = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)
    return hdr + a[::-1, :, [2, 1, 0, 3]].tobytes()


# ------------------------------------------------------------------ the gun clips (private snd_from_disc.py)
def decode_sounds(disc, streams, tmp, vgm, lv=LEVEL):
    """-> {stream: wav path} decoded from <lv>GunBnk.abk with the converter's vgmstream; {} without one"""
    import flcore
    import flaudio
    if not vgm or not os.path.exists(vgm):
        return {}
    ab = disc.read(flcore.level_dir(lv) + lv.replace("_", "") + "GunBnk.abk")
    bnk, ents = flaudio.bnk_entries(ab)
    src = os.path.join(tmp, "gun.bnk")
    open(src, "wb").write(bnk)
    have = {e["stream"] for e in ents}
    out = {}
    for s in streams:
        if s not in have:
            continue
        dst = os.path.join(tmp, "%s_%03d.wav" % (lv, s))
        if flaudio.vgm_decode(vgm, src, dst, s):
            out[s] = dst
    return out


# ------------------------------------------------------------------ the guns' animation sounds (snd round 3, 2026-11-30)
# The first-person clips of emt_7_1.emt carry the handling sounds as c806 n opcodes: anim 8002 = reload, 8004 = fire,
# 8011 = the last shot; each anim has one variant per gun, keyed by param 820 (the values below). c806 n = GunBnk module 6
# event n + 0x65: its selector table sends events 102 / 106 / 119 (n 1 / 5 / 18) to a random range of the small pool set
# (M1 ping 2, shotgun shell 3, Springfield round 3), every other n to the big set's entry n - 1. Proof, across all 26
# Frontline levels: each level's GunBnk keeps exactly the entries of the player guns that level has (Sealed Orders: Colt
# 35-37, M1 2, Springfield 14-17; 3_1: MP40 8-10, G43 22-24, Hi-Standard 32-34; 4_2: P38 29-31, StG 26-28 ...), which is
# also how each param value was tied to its gun (2026-11-30, buglog).
STAGE_ANIMS = {"reload": 8002, "fire": 8004, "fire_last": 8011}
STAGE_P = {804: "fl_m1", 388: "fl_sg", 796: "fl_th", 756: "fl_mp40", 764: "fl_spring", 1152: "fl_bar", 728: "fl_g43",
           32: "fl_bazooka", 40: "fl_stg44", 1160: "fl_p38", 812: "fl_silpis", 48: "fl_colt", 788: "fl_panzer"}
# base alias -> (anim, the c806 events it takes (None = all), "keep" = the disc's timing from the anim start, else the
# first event at 0 - the stock anim plays that alias at its own entry). A mag gun's one disc reload serves both the
# stock empty and loaded reloads (Frontline has one reload clip per gun).
_RL = ("reload", None, "keep")
STAGE_SLOTS = {
    "fl_th": {"thompson_snd_reload": _RL, "coop_thompson_snd_reload_loaded": _RL},
    "fl_mp40": {"mp40_snd_reload": _RL, "coop_mp40_snd_reload_loaded": _RL},
    "fl_stg44": {"mp44_snd_reload": _RL, "mp44_snd_reload_loaded": _RL},
    "fl_bar": {"bar_snd_reload": _RL, "bar_snd_reload_loaded": _RL},
    "fl_g43": {"gewehr43_snd_reload": _RL, "coop_gewehr43_snd_reload_loaded": _RL},
    "fl_m1": {"m1_snd_reload": _RL, "snd_ping": ("fire_last", [1], "keep")},
    "fl_colt": {"colt45_snd_reload": _RL, "colt45_snd_reload_loaded": _RL},
    "fl_p38": {"P38_snd_reload": _RL, "P38_snd_reload_loaded": _RL},
    "fl_silpis": {"silencer_snd_reload": _RL},
    "fl_sg": {"shotgun_snd_reload_start": ("reload", [4], ""), "shotgun_snd_reload_single": ("reload", [5], ""),
              "shotgun_snd_reload_end": ("reload", [6], ""), "shotgun_snd_rechamber": ("fire", [7], "keep")},
    "fl_spring": {"springfield_snd_bolt": ("fire", None, ""), "springfield_snd_reload_start": ("reload", [14, 15], ""),
                  "springfield_snd_reload_single": ("reload", [18], ""), "springfield_snd_reload_end": ("reload", [16, 17], "")},
    "fl_bazooka": {"bazooka_snd_reload": _RL},
    "fl_panzer": {"panzerschreck_snd_reload": _RL},
}


# [rlsync 2026-12-01] what each reload stage IS (c806 event n -> magazine out / in / bolt or slide), in the order the disc
# clip plays them; flgunrl.retime moves each onto the base reload anim's own frame. The single-stage reloads (M1 clip,
# bazooka / Panzerschreck rocket) keep their disc time from the anim start.
STAGE_LABELS = {"fl_th": {11: "out", 12: "in", 13: "bolt"}, "fl_mp40": {8: "out", 9: "in", 10: "bolt"},
                "fl_stg44": {26: "out", 27: "in", 28: "bolt"}, "fl_bar": {19: "out", 20: "in", 21: "bolt"},
                "fl_g43": {22: "out", 23: "in", 24: "bolt"}, "fl_colt": {35: "out", 36: "in", 37: "bolt"},
                "fl_p38": {29: "out", 30: "in", 31: "bolt"}, "fl_silpis": {32: "out", 33: "in", 34: "bolt"}}
REF_LABELS = {}     # stage ref -> [label per part] (filled by stage_sounds for the labelled whole reloads)


def stage_slots(abk):
    """GunBnk (7_1) module 6 -> fn(n) = [BNK slot, ...] the c806 n opcode picks from (one slot, or a random range)"""
    import flaudio
    g = flaudio.aems_graph(abk, 6)
    sets = sorted((k for k, v in g.items() if v["type"] == (4, 11)), key=lambda k: -len(flaudio.aems_set_slots(abk, g[k])))
    if len(sets) < 2:
        return lambda n: []
    main, pool = (flaudio.aems_set_slots(abk, g[k]) for k in sets[:2])
    sw = next((k for k, v in g.items() if v["type"] == (9, 5)), None)
    outs = lambda v: v["out"][0] if v["out"] else []
    rng = {p: (v["inl"][0], v["inl"][1]) for v in g.values() if v["type"] == (8, 1) for p, nd in outs(v) if nd == sw}
    sel = next((k for k, v in g.items() if v["type"] == (30, 1) and any(nd == sw for _p, nd in outs(v))), None)
    tab = flaudio.aems_table(abk, g[sel]) if sel else {}

    def slots(n):
        port = tab.get(n + 0x65)
        if port in rng:
            return pool[rng[port][0]:rng[port][1] + 1]
        return [main[n - 1]] if 0 < n <= len(main) else []
    return slots


def stage_sounds(disc, lv=LEVEL):
    """-> {key: {alias: ref or [ref, ...]}}, ref = "<lv>|<stream>@<ms>+..." (baked by bake_stage); a list = random variants"""
    import flcore
    import flaudio
    import flanim
    d = flcore.level_dir(lv)
    abk = disc.read(d + lv.replace("_", "") + "GunBnk.abk")
    emt = flanim.Emt(disc.viv_members(d + "level.viv")["emt_%s.emt" % lv])
    slots, live = stage_slots(abk), flaudio.bnk_live_streams(abk)
    ev = {}
    for anim, aid in STAGE_ANIMS.items():
        for ci, _w, p in emt.anims.get(aid, {}).get("variants", []):
            if p in STAGE_P:
                ev[(STAGE_P[p], anim)] = [(v[1], t) for k, v, t in emt.events(ci) if k == "op" and v[0] == 0xc806]
    out = {}
    for key, rows in STAGE_SLOTS.items():
        for alias, (anim, want, timing) in rows.items():
            es = [(n, t) for n, t in ev.get((key, anim), []) if want is None or n in want]
            pools = {n for n, _t in es if len(slots(n)) > 1}
            if not es or len(pools) > 1:
                continue
            if pools and len({n for n, _t in es}) == 1:
                es = es[:1]                      # the round / shell pool: one take per play (the anim repeats the alias)
            t0 = 0 if timing == "keep" else es[0][1]
            npool = max([len(slots(n)) for n in pools] or [1])
            refs = []
            for k in range(npool):
                parts = []
                for n, t in es:
                    sl = slots(n)
                    s = live.get(sl[k] if len(sl) > 1 else sl[0]) if sl else None
                    if s is None:
                        parts = None
                        break
                    parts.append("%d@%d" % (s, round((t - t0) * 1000.0 / flanim.TICKS_PER_SECOND)))
                if parts:
                    refs.append("%s|%s" % (lv, "+".join(parts)))
            if refs:
                if timing == "keep" and key in STAGE_LABELS and len(refs) == 1 and                         all(n in STAGE_LABELS[key] for n, _t in es):
                    REF_LABELS[refs[0]] = [STAGE_LABELS[key][n] for n, _t in es]
                out.setdefault(key, {})[alias] = refs[0] if len(refs) == 1 else refs
    return out


# [flsnd 2026-12-05] the full-rate takes: 7_1 (the level the guns pak reads, which has every gun) keeps some handling
# clips at 22050 Hz, while the level whose player carries the gun keeps the same recording at 44100 Hz (Sealed Orders'
# Colt reload: 11GunBnk module 6 set 0x86a entries 34..36 = streams 34..36, 7_1 the same set entries at half the rate;
# normalised correlation 0.85..0.94 after resampling, the same take). Each 7_1 stream of these guns' refs is replaced by
# the stream at the SAME module-6 set position of HIQ_LEVELS[key], when that level has it at a higher sample rate.
HIQ_LEVELS = {"fl_colt": "1_1", "fl_mp40": "1_3"}    # 1_3: the MP40 out / in / bolt (0x86a 7..9) at 44100 Hz


def _set_pos(abk, module=6):
    """-> {bnk slot: (set id, index)} for every 04.0b set of the module"""
    import flaudio
    g = flaudio.aems_graph(abk, module)
    out = {}
    for nd in g.values():
        if nd["type"] == (4, 11):
            for i, sl in enumerate(flaudio.aems_set_slots(abk, nd)):
                out.setdefault(sl, (nd["id"], i))
    return out


def hiq_refs(disc, sounds, vgm=None, src=LEVEL):
    """{key: {alias: ref or [ref]}} -> the same with HIQ_LEVELS' refs moved onto the higher-rate level's streams"""
    import flcore
    import flaudio
    import struct as _st
    banks = {}

    def bank(lv):
        if lv not in banks:
            abk = disc.read(flcore.level_dir(lv) + lv.replace("_", "") + "GunBnk.abk")
            live = flaudio.bnk_live_streams(abk)
            pos = _set_pos(abk)
            banks[lv] = ({s: pos.get(sl) for sl, s in live.items()}, {pos.get(sl): s for sl, s in live.items()},
                         flaudio.bnk_stream_rates(abk) if hasattr(flaudio, "bnk_stream_rates") else {})
        return banks[lv]

    def move(ref, lv):
        if not isinstance(ref, str) or not ref.startswith(src + "|"):
            return ref
        s_pos, _p, s_rate = bank(src)
        _s, d_by_pos, d_rate = bank(lv)
        parts = []
        for tok in ref.split("|")[1].split("+"):
            s, ms = (int(x) for x in tok.split("@"))
            d = d_by_pos.get(s_pos.get(s))
            if d is None or (s_rate and d_rate and d_rate.get(d, 0) <= s_rate.get(s, 0)):
                return ref
            parts.append("%d@%d" % (d, ms))
        return "%s|%s" % (lv, "+".join(parts))
    for key, lv in HIQ_LEVELS.items():
        for alias, ref in list(sounds.get(key, {}).items()):
            new = [move(r, lv) for r in ref] if isinstance(ref, list) else move(ref, lv)
            sounds[key][alias] = new
            if isinstance(ref, str) and new != ref and ref in REF_LABELS:
                REF_LABELS[new] = REF_LABELS[ref]
    return sounds


def retime_stages(sounds, vfs, report=None):
    """[rlsync] {key: {alias: ref}} -> the same with every labelled whole-reload ref moved onto the base reload anim's
    frames (flgunrl), measured from the body this install has. A ref that cannot be anchored stays as it was."""
    import flgunrl
    import flgunfit
    for key, rows in sounds.items():
        g = flgunfit.GUNS.get(key)
        if not g:
            continue
        bt = vfs.read("models/weapons/byo/body/%s.txt" % g["base"])
        if not bt:
            continue
        body = bt.decode("latin-1")
        # [gunsync] one clip per reload row, from the disc's own parts (a body that names a sound per row; an older body
        # has none, and the calm pass below is all there is)
        for alias, ref in list(rows.items()):
            if not isinstance(ref, str) or "|" not in ref:
                continue
            lv, b = ref.split("|")
            parts = [tuple(int(x) for x in tok.split("@")) for tok in b.split("+")]
            rep = {} if report is not None else None
            for ra, (_row, new, how) in flgunrl.per_row(vfs, body, alias, [parts], REF_LABELS.get(ref), report=rep).items():
                rows[ra] = "%s|%s" % (lv, "+".join("%d@%d" % p for p in new[0]))
                flgunfit.ROW_BASE[ra] = alias
                if how != "calm":
                    flgunfit.TIMED.add((key, ra))
            if rep:
                report.setdefault("_gunsync", {}).update({"%s %s" % (key, k): v for k, v in rep.items()})
        for alias, ref in list(rows.items()):
            if alias in flgunfit.ROW_BASE or not isinstance(ref, str) or ref not in REF_LABELS:
                continue
            lv, b = ref.split("|")
            parts = [tuple(int(x) for x in tok.split("@")) for tok in b.split("+")]
            ev = flgunrl.events(vfs, body, alias)
            new = flgunrl.retime(parts, REF_LABELS[ref], ev)
            if not new:
                continue
            nref = "%s|%s" % (lv, "+".join("%d@%d" % p for p in new))
            rows[alias] = nref
            flgunfit.TIMED.add((key, alias))
            if report is not None:
                report.setdefault("_rlsync", {})["%s %s" % (key, alias)] = {
                    "disc": b, "base": "+".join("%d@%d" % p for p in new), "rows": ev.get("rows"),
                    "events_s": {k: round(v, 3) for k, v in ev.items() if k != "rows"}}
    return sounds


def bake_stage(disc, refs, tmp, vgm):
    """{"<lv>|<stream>@<ms>+..."} -> {ref: wav path}: the streams decoded (decode_sounds) and laid at their offsets, mono"""
    import wave
    want = {}
    for r in refs:
        lv, body = r.split("|")
        want.setdefault(lv, set()).update(int(x.split("@")[0]) for x in body.split("+"))
    dec = {lv: decode_sounds(disc, sorted(ss), tmp, vgm, lv) for lv, ss in want.items()}
    out = {}
    for i, r in enumerate(sorted(refs)):
        lv, body = r.split("|")
        parts = []
        for tok in body.split("+"):
            s, ms = (int(x) for x in tok.split("@"))
            if s not in dec[lv]:
                parts = None
                break
            w = wave.open(dec[lv][s])
            ch, sw, sr, nf = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            a = np.frombuffer(w.readframes(nf), "<i2" if sw == 2 else np.uint8).astype(np.float64)
            w.close()
            a = ((a - 128) * 256 if sw == 1 else a).reshape(-1, ch).mean(1)
            parts.append((a, sr, ms))
        if not parts:
            continue
        sr = max(p[1] for p in parts)            # the bank mixes 22 / 44 kHz takes: all at the highest rate
        rs = []
        for a, r_, ms in parts:
            if r_ != sr:
                a = np.interp(np.arange(int(len(a) * sr / r_)) * (r_ / sr), np.arange(len(a)), a)
            rs.append((a, int(round(ms * sr / 1000.0))))
        mix = np.zeros(max(len(a) + o for a, o in rs))
        for a, o in rs:
            mix[o:o + len(a)] += a
        dst = os.path.join(tmp, "stage_%d.wav" % i)
        w = wave.open(dst, "wb")
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.clip(mix, -32768, 32767).astype("<i2").tobytes())
        w.close()
        out[r] = dst
    return out


# ------------------------------------------------------------------ the stage
def build_files(image, home, mohaa, progress=lambda **kv: None, opts=None):
    """-> ({pak path: bytes}, {key: fit info}) - everything the guns pak holds, nothing written yet"""
    import flcore
    import flgunvfs
    import flgunfit
    import flgunsight
    opts = opts or {}
    flgunvfs.setup(mohaa, home)
    disc = flcore.Disc(image)
    guns = DiscGuns(disc)
    guns.esrgan = opts.get("esrgan") if opts.get("upscale", True) else None     # [flgerguns] the hq rebuild's source upscale
    specs = flgunsight.load_specs(opts.get("specs"))
    tmp = tempfile.mkdtemp(prefix="flguns_")
    files, rows, report = {}, [], {}
    fp_rows = []                        # [flgerguns] first-person stand-in rows, written LAST (flgunfpv.py)
    try:
        keys = opts.get("keys", KEYS)
        # [snd round 3] the disc's own handling sounds (reload stages, bolt, pump, ping) over the stock slots
        try:
            st = stage_sounds(disc)
            st = hiq_refs(disc, st)          # [flsnd] the full-rate takes where a level keeps them
            try:                        # [rlsync] the reload stages onto the base anim's frames
                st = retime_stages(st, flgunvfs, report)
            except Exception as e:      # never fails the conversion: the disc timing stays
                progress(step="guns_sounds", skipped="reload retime: %s" % e)
            for k, slots_ in st.items():
                flgunfit.SOUNDS.setdefault(k, {}).update(slots_)
        except Exception as e:          # never fails the conversion: those slots keep the base sounds
            progress(step="guns_sounds", skipped="stage sounds: %s" % e)
        refs = {r for k in keys for i in flgunfit.SOUNDS.get(k, {}).values() for r in (i if isinstance(i, list) else [i])}
        streams = sorted(i for i in refs if isinstance(i, int))
        snd = decode_sounds(disc, streams, tmp, opts.get("vgm"))
        # [standins] "<level>:<stream>" = a stream of another level's GunBnk (the Kar98: 1_1's AI fire)
        cross = {r for r in refs if isinstance(r, str) and ":" in r}
        for lv in sorted({r.split(":")[0] for r in cross}):
            got = decode_sounds(disc, sorted(int(r.split(":")[1]) for r in cross if r.startswith(lv + ":")),
                                tmp, opts.get("vgm"), lv)
            snd.update({"%s:%d" % (lv, s): p for s, p in got.items()})
        snd.update(bake_stage(disc, {r for r in refs if isinstance(r, str) and "|" in r}, tmp, opts.get("vgm")))
        if streams and not snd:
            progress(step="guns_sounds", skipped="no vgmstream: the base sounds stay")
        for k in keys:
            progress(step="guns", gun=k)
            try:
                d = guns.load(k[3:])
                fr = flgunsight.solve_key(k, d, specs[k])
                f, info = flgunfit.write_gun(k, d, fr, snd, opts.get("rows"))
                if k == "fl_silpis":     # [S27] the disc's own fire: the slide cycles by itself (flgunfp.py)
                    import flgunfp
                    f, info = flgunfp.patch(k, f, info, guns, flgunvfs)
            except flgunfit.MissingBase as e:
                progress(step="guns", gun=k, skipped="not in this mod build: %s" % e)
                continue
            try:                             # [flgerguns option B] the stock mesh in first person
                import flgunfpv
                f, fr_rows = flgunfpv.patch(k, flgunfit.GUNS[k], f, flgunvfs)
                fp_rows += fr_rows
                if fr_rows:
                    info["fpv"] = "models/weapons/byo/%s_fpv.tik" % flgunfit.GUNS[k]["stub"]
            except Exception as e:           # never fails the conversion: the disc mesh stays in first person too
                progress(step="guns", gun=k, skipped="first-person stand-in: %s" % e)
            if "_row" in f:                  # a grenade has no sight row
                rows.append(f.pop("_row").decode())
            files.update(f)
            report[k] = info
            if k[3:] in getattr(guns, "hq_report", {}):
                info["hq"] = guns.hq_report[k[3:]]
        if SHELL["key"] in report:      # [standins r7] the converted bazooka fires the disc's own rocket
            try:
                sf = shell_files(disc, flgunvfs)
            except Exception as e:      # never fails the conversion: the stub keeps the stock rocket
                sf, report["_shell"] = {}, "skipped: %s" % e
            files.update(sf)
            report.setdefault("_shell", "%d files" % len(sf))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not files:                       # nothing converted (a grenade-only key list still writes the marker)
        return {}, report
    files[ROWS_FILE] = ("// HZM coop discguns: converted on this PC (sight rows of the fitted disc meshes)\n"
                        + "\n".join(sorted(rows, key=lambda r: r.split()[1])) + "\n"
                        # [flgerguns] after every sight row: an older cgame stops reading the file at `fpmodel`
                        + "".join(r + "\n" for r in sorted(fp_rows, key=lambda r: (r.split()[0] != "alias", r)))).encode()
    if opts.get("upscale", True):
        try:
            import flgunup
            report["_upscale"] = flgunup.upscale_files(files, opts.get("esrgan"), progress)
        except Exception as e:           # never fails the conversion: the disc originals stay
            progress(step="guns_upscale", skipped=str(e))
    return files, report


def write_pak(files, out):
    tmp = out + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(files):
            zi = zipfile.ZipInfo(n, ZIP_TIME)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, files[n])
    os.replace(tmp, out)
    return out


def convert(image, home, mohaa, progress=lambda **kv: None, opts=None):
    out = os.path.join(home, PAK)
    try:
        files, report = build_files(image, home, mohaa, progress, opts)
    finally:
        if os.path.exists(out + ".tmp"):
            os.remove(out + ".tmp")
    if not files:
        if os.path.exists(out):
            os.remove(out)
        return []
    return [write_pak(files, out)]
