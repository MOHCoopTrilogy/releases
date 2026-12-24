#!/usr/bin/env python3
"""Frontline PROP models (Sealed Orders 1_1): the original's own Panzer IV - intact (live tank + its parked copy) and
destroyed - on the STOCK MOHAA entities, the European Assault recipe (docs/tools/ea/eaprops.py, user-approved Panzer
2026-11-15). Our own code, stdlib only; runs on the PLAYER's PC inside the converter, and its output (mesh, textures)
goes only into the player's own converted pak. Nothing disc-derived is shipped. Each prop is used by the mission script
only once the user approved it: fl_levels.json "props" per level (off or absent = nothing built, the pak unchanged).

Reverse-engineered 2026-11-15 on the user's own Xbox USA disc (1_1, level.viv):
  - the tank is a set of object meshes (.msh, flcore.Level.mesh): Tank_PIV_Body, _Turret01, _Cannon01, _Mg01,
    _Tread01 / _Tread02 (.mpk: the track's animation frames, #0 drawn), and the _Destroyed set;
  - each .msh carries its ATTACH POINTS: header word 10 = table offset, word 11 = count, 0x50 bytes each (a row-major
    4x4 with the translation at +0x30, then 16 bytes). Body: 0 hull MG (0.561 1.408 1.269), 1 right track
    (0.7785 -2.0727 0.5025), 2 left track (-0.7823 -2.0727 0.5025), 3 turret ring (0 -0.0005 1.508); Turret: 0 the gun
    (0 0.74 0.293); Cannon: 0 the muzzle (0 1.023 0); Mg01: 0 its muzzle (0 0.29 0). Metres, z up, forward +y.
Fitting (as eaprops): the soldiers' scale (52 u/m, flchar's), MOHAA axes; the hull moved so the ring lands on the
stock turret0 tag; turret + gun in the cannon model with our own SKAN (pitch at the gun's attach point, tag_barrel at
the muzzle, a short recoil on fire); the parked copy and the wreck as one model each on their stock skeletons.
Stock bone frames measured in the engine 2026-11-16 (gettagposition / gettagangles, world units at the tik scale).
"""
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, "..", "ea"), os.path.join(HERE, "ea")):     # source tree / frozen _internal/ea
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)
eaprops = None   # imported in build(), after the key check: a key-off run never needs the EA modules

SCALE = 52.0      # the converted soldiers' scale (u/m)

STOCK = {
    "vehicles/panzer_tank_europe.tik": {"scale": 0.52, "bones": {
        "panzer_IV": ((-12.30, 6.39, 6.16), (0.0, 90.0, 90.0)),
        "turret0": ((-0.61, 1.44, 102.02), (0.0, 0.0, 0.0))}},
    "vehicles/panzer_cannon_europe.tik": {"scale": 0.52, "bones": {
        "connect": ((-0.61, 1.44, 1.37), (0.0, 90.0, 0.0)),
        "pitch": ((45.87, 2.96, 17.70), (0.0, 90.0, 0.0)),
        "recoil": ((104.63, 1.54, 17.70), (0.0, 90.0, 0.0)),
        "tag_barrel": ((195.07, 1.54, 17.70), (0.0, 0.0, 0.0)),
        "Object03": ((53.72, -14.56, 18.55), (0.0, 90.0, 90.0)),
        "Object02": ((53.72, -14.56, 18.55), (0.0, 90.0, 90.0)),
        "Box01": ((1.52, 3.85, -1.02), (0.0, 90.0, 0.0))}},
    "vehicles/Panzer_destroyed_lowpoly_base.tik": {"scale": 0.52, "bones": {
        "origin": ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        "panzer": ((53.09, -6.66, -0.17), (0.0, 90.0, 0.0)),
        "turret0": ((4.61, 0.0, 98.88), (0.0, 0.0, 0.0))}},
    "static/vehicle_panzer_iv_europe.tik": {"scale": 0.52, "bones": {
        "Box01": ((0.0, 0.0, 0.0), (0.0, 90.0, 0.0))}},
}
CANNON_PARENTS = {"connect": None, "pitch": "connect", "recoil": "pitch", "tag_barrel": "recoil", "Object03": "connect",
                  "Object02": "connect", "Box01": None}
INTACT = {"body": "Tank_PIV_Body.msh", "turret": "Tank_PIV_Turret01.msh", "cannon": "Tank_PIV_Cannon01.msh",
          "mg": "Tank_PIV_Mg01.msh", "tread_r": "Tank_PIV_Tread01.mpk#0", "tread_l": "Tank_PIV_Tread02.mpk#0"}
WRECK = {"body": "Tank_PIV_Body_Destroyed.msh", "turret": "Tank_PIV_Turret01_Destroyed.msh",
         "cannon": "Tank_PIV_Cannon01_Destroyed.msh", "tread_r": "Tank_PIV_Tread01_Destroyed.msh",
         "tread_l": "Tank_PIV_Tread02_Destroyed.msh"}
RECOIL = (0.0, -9.0, -6.0, -3.5, -1.5, 0.0)      # the gun's travel back along its axis on a shot (u), 0.05 s frames


def attach_points(buf):
    """the .msh attach table: [(x, y, z)] translations (metres)"""
    if not buf or len(buf) < 48:
        return []
    h = struct.unpack_from("<12I", buf, 0)
    out = []
    for i in range(h[11]):
        o = h[10] + 0x50 * i
        if o + 0x40 > len(buf):
            break
        out.append(struct.unpack_from("<3f", buf, o + 0x30))
    return out


def _file_of(L, name):
    return L.files.get(name.split("#")[0])


def to_map(p, off=(0.0, 0.0, 0.0)):
    return ((p[1] + off[1]) * SCALE, -(p[0] + off[0]) * SCALE, (p[2] + off[2]) * SCALE)


def to_map_w(p, off=(0.0, 0.0, 0.0)):
    """the hand-held / small objects (mg42gun, MG42GunTripod, the pickups, the phone) face -y on the disc (the tank +y):
    turned 180 degrees about z, then to_map"""
    return to_map((-(p[0] + off[0]), -(p[1] + off[1]), p[2] + off[2]))


def _alpha_mode(rgba):
    """False = opaque, True = cut-out (alpha ~0/255), "blend" = soft alpha (the pickups' drop-shadow cards)"""
    a = rgba[3::4]
    if min(a) >= 250:
        return False
    soft = sum(1 for v in a if 16 <= v <= 239)
    return "blend" if soft > len(a) * 0.15 else True


def _mesh(L, name, off, texkey, files, tdir, xf=None, small=False):
    """a disc object mesh as eaprops 'meshes' entries [(pos, uv, tris, shape)] (pos already in MOHAA map space, units),
    textures written as TGA under tdir (keyed by the decoded image's hash: the same image in two meshes is one file).
    small: the small-prop rules - untextured sub-meshes dropped (they would draw as the engine's notexture grid),
    soft-alpha cards marked "blend" """
    import hashlib
    out = []
    for d in L.mesh(name):
        if not d["tris"]:
            continue
        shape = None
        t = L.texture(d["tex"]) if d["tex"] else None
        if t and t.get("rgba") is not None:
            shape = hashlib.md5(bytes(t["rgba"])).hexdigest()[:8]
            tp = "%s/%s.tga" % (tdir, shape)
            if tp not in files:
                files[tp] = eaprops._tga(t)
            rgba = bytes(t["rgba"])
            texkey[shape] = (tp, _alpha_mode(rgba) if small else min(rgba[3::4]) < 250)
        elif small:
            continue
        pos = [(xf or to_map)(v, off) for v in d["verts"]]
        out.append((pos, d["uvs"], list(d["tris"]), shape))
    return out


def enabled(level, prop):
    """fl_levels.json "props": {"<prop>": true} - flipped by the SO fixer only once the user approved the model. Off or
    absent: nothing is written, and the converted pak is byte-identical to a build without this module"""
    try:
        import flpack
        return bool((flpack.spec(level).get("props") or {}).get(prop))
    except Exception:
        return False


PROPS = ("panzer", "mg42", "health", "phone", "pickups", "throb", "chair")     # the fl_levels.json "props" keys, one per approval


def build(L, level, mohaa_base, files, log=print):
    """write the props' models into the converted pak; returns data-script lines (level.fl_prop_tik / fl_prop_own)"""
    lines = []
    want = [p for p in PROPS if enabled(level, p)]
    if not mohaa_base or not want:
        return lines
    global eaprops
    import eaprops as _ep      # write_skd / write_skc / local_channels / axes / surfaces_for / effective_file
    eaprops = _ep
    for p in want:
        try:
            if p == "panzer":
                _panzer(L, level, mohaa_base, files, lines, log)
            elif p == "mg42":
                _mg42(L, level, mohaa_base, files, lines, log)
            elif p == "pickups":
                _pickups(L, level, mohaa_base, files, lines, log)
            elif p == "chair":
                _chair(L, level, mohaa_base, files, lines, log)
            else:
                for kind, spec in SMALL.items():
                    if spec["prop"] == p:
                        _small(L, level, mohaa_base, files, lines, log, kind, spec)
        except Exception as e:      # never fail the conversion: that prop keeps the stock model
            log("flprops: %s skipped (%s)" % (p, e))
    return lines


def _shader_text(pre, texkey, flat=False):
    """the stock tank's / items' lighting (lightingSpherical; flat: none, full brightness); cut-outs alpha-tested, soft
    cards blended"""
    sh = []
    for key, (tp, mode) in sorted(texkey.items()):
        if mode == "blend":
            st = "\t\tblendFunc blend\n"
            head = "\tcull none\n\tpolygonOffset\n"
        else:
            st = "\t\talphaFunc GE128\n" if mode else ""
            # [sofix 2026-12-24] a soldier's gun: its trigger guard is a cut-out ring two or three pixels wide, which the
            # smaller mip levels average below the alpha test: gone from two metres on
            head = "\tcull none\n" + ("\tnomipmaps\n" if mode and "_ai" in pre else "")
        sh.append("%s_%s\n{\n%s\t{\n\t\tmap %s\n%s\t\trgbGen %s\n\t}\n}\n" % (pre, key, head, tp, st, "identity" if flat else "lightingSpherical"))
    return "\n".join(sh)


def _add_shaders(files, level, text):
    sp = "scripts/fl_%s_props.shader" % level
    old = files.get(sp, b"")
    files[sp] = (old + b"\n" + text.encode()) if old else text.encode()


def _surf_lines(ss, pre):
    seen, out = set(), []
    for s in ss:
        if s[0] not in seen and s[3]:
            seen.add(s[0])
            out.append("\tsurface %s shader %s_%s" % (s[0], pre, s[3]))
    return out


# the small props: the disc mesh on the stock entity's own (single) bone, frames measured in engine
# (gettagposition / gettagangles, probe_flitems 2026-11-16). prop = the fl_levels.json "props" key that switches it on.
# health10 / health25 / health50: Frontline's Health10 (MedicinalCanteen), Health25 and Health50 (both MedicalKit) on
# the map's stand-ins (amount < 50 -> item_25_healthbox, >= 50 -> item_50_healthbox). The class scripts name a powerup
# id, not a mesh: Health25 = the medkit case from the original (ref_xemu so_fx/health/h25_sheet, rec 333, 2026-11-17);
# Health10 = the canteen, the level's only other health mesh
SMALL = {
    "health10": {"prop": "health", "mesh": "MedicinalCanteen.msh",
                 "tik": "items/item_25_healthbox.tik", "bone": ("Box01", (0.0, 90.0, 90.0))},
    "health25": {"prop": "health", "mesh": "MedicalKit.msh",
                 "tik": "items/item_25_healthbox.tik", "bone": ("Box01", (0.0, 90.0, 90.0))},
    "health50": {"prop": "health", "mesh": "MedicalKit.msh",
                 "tik": "items/item_50_healthbox.tik", "bone": ("Box01", (0.0, 90.0, 0.0))},
    "phone": {"prop": "phone", "mesh": "Field_Phone_1_1.msh",
              "tik": "miscobj/phone_squarebase.tik", "bone": ("Box03", (0.0, 90.0, 90.0))},
    # [fl-scenes 2026-12-12] 1_3's plant marker (ThrobbingBox recs 165 / 166 / 169 / 171): a 0.25 m cube with red corner
    # brackets (cut-out texture). LIT like every object, not full bright: filmed in the original its front face is dark red
    # (48..80 of 255) and only the faces turned to the light reach 200+. Its pulse is a uniform scale
    # change (builtin 110), which a brush model cannot do: a model on the phone's one-bone skeleton, scaled by the map
    "throb": {"prop": "throb", "mesh": "throbbingbox.msh",
              "tik": "miscobj/phone_squarebase.tik", "bone": ("Box03", (0.0, 90.0, 90.0))},
}


# [standins 2026-11-24] the disc's own pickup mesh, PER RECORD: a StartPowerup record's word at byte 72 is zlib.crc32 of
# the mesh's base name (decoded 2026-11-24 on both levels: 1_1 Health10 / 25 / 50 = MedicinalCanteen / MedicalKit /
# FieldSurgeonPack; 1_3 Health10 = MedicinalCanteen_German, MP40Ammo 16 / 32 = smg_ammo_sml, 64 = smg_ammo_lrg, one
# 32 = smg_ammo_med, Springfield03Ammo = rifle_ammo_med / _lrg, StickGrenadeAmmo 10 = grenades_ger_lrg). A hash no
# .msh of the level matches names a mesh the disc does not carry (1_1: all four ammo names; 1_3: grenades_ger_sml):
# that record keeps the stock box (FIDELITY: needs a reference still of what the original draws there).
# kind -> (stock tik, its single bone, the bone frame measured in engine: probe 2026-11-24, every ammo box (0 90 90))
PICK_STOCK = {"grenade": ("items/item_grenade_ammobox.tik", "grenades", (0.0, 90.0, 90.0)),
              "pistol": ("items/item_pistol_ammobox.tik", "pistol ammo", (0.0, 90.0, 90.0)),
              "rifle": ("items/item_rifle_ammobox.tik", "rifle ammo", (0.0, 90.0, 90.0)),
              "smg": ("items/item_smg_ammobox.tik", "smg ammo", (0.0, 90.0, 90.0)),
              "mg": ("items/item_mg_ammobox.tik", "mg ammo", (0.0, 90.0, 90.0)),
              "h25": ("items/item_25_healthbox.tik", "Box01", (0.0, 90.0, 90.0)),
              "h50": ("items/item_50_healthbox.tik", "Box01", (0.0, 90.0, 0.0))}


# [fl-pass 2026-12-14] fl_levels props "pickups_rec": a level that runs its compiled logic (3_1) makes a pickup by
# CREATECHILD, so the map script needs the model per RECORD: level.fl_pk_rec[<record + 1>]. The weapon / ammo classes
# draw their record's own mesh (disc: a SilencedPistolWeapon is a box of pistol rounds) on the stock ammo item of the
# same ammunition. Not here: GewehrSniperWeapon 402 (its rifle is object record 524, attr 5 Gewehr43Rifle.msh)
VM_PICK = {"SilencedPistolWeapon": "pistol", "GewehrSniperAmmo": "rifle", "MP40Weapon": "smg"}


def pickup_mesh(L, e):
    """the .msh a StartPowerup record names, or None (not a powerup record / a mesh this level does not carry)"""
    if "StartPowerup" not in e.get("strs", ()) or len(e.get("raw", b"")) < 76:
        return None
    import zlib
    tab = getattr(L, "_pick_tab", None)
    if tab is None:
        tab = {zlib.crc32(n.rsplit(".", 1)[0].encode("latin-1")) & 0xffffffff: n
               for n in L.files if n.lower().endswith(".msh")}
        L._pick_tab = tab
    return tab.get(struct.unpack_from("<I", e["raw"], 72)[0])


def pickup_key(kind, msh):
    """the fl_prop_tik key of one (stock kind, disc mesh) pickup model"""
    return "pk_%s_%s" % (kind, msh.rsplit(".", 1)[0].lower())


def _pickups(L, level, mohaa_base, files, lines, log):
    """one model per (kind, mesh) the level's powerup records name (the kind from flpack's AMMO / HEALTH tables)"""
    import flpack
    want, drop = {}, {}
    vm = bool((flpack.spec(level).get("props") or {}).get("pickups_rec"))
    recs = []
    for e in L.entities():
        msh = pickup_mesh(L, e)
        cls = e["strs"][-1] if e.get("strs") else ""
        if not msh:
            continue
        if cls in flpack.AMMO:
            kind = flpack.AMMO[cls]
        elif cls in flpack.HEALTH:
            kind = "h50" if flpack.HEALTH[cls] >= 50 else "h25"
        elif vm and cls in VM_PICK:
            kind = VM_PICK[cls]
        else:
            continue
        if vm:
            recs.append((e["i"], pickup_key(kind, msh)))
        want[(kind, msh)] = want.get((kind, msh), 0) + 1
    for i_, k_ in recs:
        lines.append('\tlevel.fl_pk_rec[%d] = "%s"' % (i_ + 1, k_))
    for (kind, msh), n in sorted(want.items()):
        tik, bone, ang = PICK_STOCK[kind]
        k = pickup_key(kind, msh)
        _small(L, level, mohaa_base, files, lines, log, k, {"mesh": msh, "tik": tik, "bone": (bone, ang)})
        dk = "health" if kind in ("h25", "h50") else kind
        if dk == "health" and kind == "h50":
            continue        # a soldier's dropped health is the small kind (25)
        if n > drop.get(dk, ("", 0))[1]:
            drop[dk] = (k, n)
    # [flwire99 2026-12-03, exact audit gap msh MedicinalCanteen.msh (1_3); FL FIDELITY S38] a soldier's dropped health
    # is the pickup his record's death-drop hash names (attr 23, u32 at 0x90: 0x598e4105 = zlib.crc32("MedicinalCanteen"),
    # flpack.DEATH_DROP), the same name -> mesh rule as a StartPowerup record (pickup_mesh): MedicinalCanteen.msh on both
    # levels. It was the level's most-placed small health pickup (1_3: MedicinalCanteen_German, the Health10 records;
    # 1_1: the most-placed of canteen / medkit). FL_DROPMESH=0: the old pick
    if os.environ.get("FL_DROPMESH", "1") == "1":
        import zlib
        names = {zlib.crc32(n_.rsplit(".", 1)[0].encode("latin-1")) & 0xffffffff: n_
                 for n_ in L.files if n_.lower().endswith(".msh")}
        hk = {h: names[h] for h, kd in flpack.DEATH_DROP.items() if kd == "health" and h in names}
        cnt = {}
        for e in L.entities():
            r_ = e.get("raw", b"")
            if len(r_) >= 0x94 and struct.unpack_from("<I", r_, 0x90)[0] in hk:
                h_ = struct.unpack_from("<I", r_, 0x90)[0]
                cnt[h_] = cnt.get(h_, 0) + 1
        if cnt:
            h_ = max(cnt, key=cnt.get)
            msh = hk[h_]
            k = pickup_key("h25", msh)
            if ("h25", msh) not in want:
                tik, bone, ang = PICK_STOCK["h25"]
                _small(L, level, mohaa_base, files, lines, log, k, {"mesh": msh, "tik": tik, "bone": (bone, ang)})
            drop["health"] = (k, cnt[h_])
            log("flprops: death-drop health = %s (%d soldier records)" % (msh, cnt[h_]))
    for dk, (k, n) in sorted(drop.items()):
        lines.append('\tlevel.fl_pk_drop["%s"] = "%s"' % (dk, k))


def _stock(mohaa_base, tik):
    t = eaprops.effective_file(mohaa_base, "models/" + tik)
    if not t:
        return None, None, None
    t = t.decode("latin-1")
    path = re.search(r"(?im)^\s*path\s+(\S+)", t).group(1)
    skd = re.search(r"(?im)^\s*skelmodel\s+(\S+)", t).group(1)
    sk = eaprops.effective_file(mohaa_base, path + "/" + skd)
    return (t,) + (eaprops.skd_bones(sk) if sk else (None, None))


def _seat_back(tris):
    """(seat centre xy, the way from the seat to the back, floor z) of a chair's triangles (entity space, units)"""
    lo = min(v[2] for t in tris for v in t)
    sx = sy = sa = 0.0
    for t in tris:
        n = eaprops._cross(eaprops._sub(t[1], t[0]), eaprops._sub(t[2], t[0]))
        a = math.sqrt(eaprops._dot(n, n)) / 2
        z = sum(v[2] for v in t) / 3 - lo
        if a > 0 and abs(n[2]) / (2 * a) > 0.9 and 18 < z < 30:
            sx, sy, sa = sx + a * sum(v[0] for v in t) / 3, sy + a * sum(v[1] for v in t) / 3, sa + a
    c = (sx / sa, sy / sa)
    top = [v for t in tris for v in t if v[2] - lo > 36]
    return c, math.atan2(sum(v[1] for v in top) / len(top) - c[1], sum(v[0] for v in top) / len(top) - c[0]), lo


def _chair(L, level, mohaa_base, files, lines, log):
    """[fl-pass 2026-12-14] 1_1's interrogation chair: the disc draws it as part of the map (fl_levels "chair": cell, texture).
    Our scene (user: "I want to keep ours") stages the prisoner on the stock chair's tags, turned to the officer, so the
    map's copy stays hidden and its mesh goes onto the stock chair's own skeleton: same tags, same poses, the disc's
    chair. Lined up on the seat's centre, the back's side and the floor"""
    import flpack
    spec = flpack.spec(level)["chair"]
    stock = "furniture/interrogationchair.tik"
    tik, bb, bn = _stock(mohaa_base, stock)
    path = re.search(r"(?im)^\s*path\s+(\S+)", tik).group(1)
    skc = eaprops.effective_file(mohaa_base, path + "/" + re.search(r"(?im)^\s*idle\s+(\S+)", tik).group(1))
    skd = eaprops.effective_file(mohaa_base, path + "/" + re.search(r"(?im)^\s*skelmodel\s+(\S+)", tik).group(1))
    scale = float(re.search(r"(?im)^\s*scale\s+([\d.]+)", tik).group(1))
    fr0 = __import__("mohskel").read_skc(skc)["frames"][0]
    q, bp = fr0[bn[0] + " rot"], [v * scale for v in fr0[bn[0] + " pos"][:3]]
    x, y, z, w = -q[0], -q[1], -q[2], q[3]
    # rows = the bone's axes in entity space (the engine's QuatToMat)
    ax = [[1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)],
          [2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)],
          [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)]]
    # the stock chair's triangles in entity space
    st = []
    ns, _nb, _ob, o = struct.unpack_from("<4i", skd, 72)
    for _ in range(ns):
        nt, nv, _s, ot, ov, _oc, oe = struct.unpack_from("<7i", skd, o + 68)
        vs, p = [], o + ov
        for _v in range(nv):
            nw, nm = struct.unpack_from("<2i", skd, p + 20)
            p += 28 + nm * 16
            off = struct.unpack_from("<3f", skd, p + 8)
            p += 20 * nw
            vs.append(tuple(bp[k] + scale * sum(off[j] * ax[j][k] for j in range(3)) for k in range(3)))
        st += [tuple(vs[i] for i in struct.unpack_from("<3i", skd, o + ot + 12 * t)) for t in range(nt)]
        o += oe
    texkey, ms, tdir = {}, [], "textures/fl_%s_props" % level
    import hashlib
    for d in L.meshes():
        if d["cell"] != spec["cell"] or not (d["tex"] or "").endswith("@" + spec["tex"]) or not d["tris"]:
            continue
        t = L.texture(d["tex"])
        shape = hashlib.md5(bytes(t["rgba"])).hexdigest()[:8]
        files.setdefault("%s/%s.tga" % (tdir, shape), eaprops._tga(t))
        texkey[shape] = ("%s/%s.tga" % (tdir, shape), False)
        ms.append([[to_map(v) for v in d["verts"]], d["uvs"], list(d["tris"]), shape])
    (cx, cy), a, lo = _seat_back([tuple(m[0][i] for i in t) for m in ms for t in m[2]])
    (sx, sy), b, so = _seat_back(st)
    c, s = math.cos(b - a), math.sin(b - a)
    for m in ms:
        m[0] = [(sx + (v[0] - cx) * c - (v[1] - cy) * s, sy + (v[0] - cx) * s + (v[1] - cy) * c, v[2] - lo + so) for v in m[0]]
    ss = _surf_tris([tuple(m) for m in ms], "flchair", lambda k, j: (0, (tuple(bp), ax), scale))
    mdir, pre = "models/furniture/fl_%s" % level, "fl_%s_chair" % level
    files[mdir + "/chair.skd"] = eaprops.write_skd("fl_chair", bb, len(bn), [x_[:3] for x_ in ss])
    files[mdir + "/chair.skc"] = skc
    _add_shaders(files, level, _shader_text(pre, texkey))
    t = eaprops._retarget_tik(tik, mdir, "chair.skd", _surf_lines(ss, pre))
    t = re.sub(r"(?im)^(\s*idle\s+)\S+\.skc", lambda mm: mm.group(1) + "chair.skc", t)
    files["models/furniture/fl_%s_chair.tik" % level] = t.encode("latin-1")
    lines.append('\tlevel.fl_prop_tik["chair"] = "models/furniture/fl_%s_chair.tik"' % level)
    lines.append('\tlevel.fl_prop_own["chair"] = 1')
    log("flprops: the map's chair %s@%s on the stock chair's skeleton (%d surfaces, turned %.0f, stock seat %s back %.0f floor %.1f)" % (
        spec["cell"], spec["tex"], len(ss), math.degrees(b - a), (round(sx, 1), round(sy, 1)), math.degrees(b), so))
    return st, ms


def _bounds(surfs, scale, pad=0.0):
    allv = [v[0] for s in surfs for v in s[1]]
    lo = tuple(min(v[i] for v in allv) / scale - pad for i in range(3))
    hi = tuple(max(v[i] for v in allv) / scale + pad for i in range(3))
    return lo, hi, math.sqrt(max(eaprops._dot(lo, lo), eaprops._dot(hi, hi)))


def _small(L, level, mohaa_base, files, lines, log, kind, spec):
    if spec["mesh"] not in L.files:
        log("flprops: %s not on this level; %s keeps the stock model" % (spec["mesh"], kind))
        return
    tik, bb, bn = _stock(mohaa_base, spec["tik"])
    if not tik or not bn or spec["bone"][0] not in bn:
        log("flprops: stock %s not found; %s keeps the stock model" % (spec["tik"], kind))
        return
    scale = float(re.search(r"(?im)^\s*scale\s+([\d.]+)", tik).group(1))
    sub = spec["tik"].split("/")[0]
    mdir = "models/%s/fl_%s" % (sub, level)
    tdir = "textures/fl_%s_props" % level
    pre = "fl_%s_%s" % (level, kind)
    texkey = {}
    ms = _mesh(L, spec["mesh"], (0, 0, 0), texkey, files, tdir, xf=to_map_w, small=True)
    bone, ang = spec["bone"]
    fr = ((0.0, 0.0, 0.0), eaprops.axes(ang))
    ib = bn.index(bone)
    # a .skd surface name holds 31 characters: a long pickup key (pk_h25_medicinalcanteen_german) was cut there while
    # the tik named it in full ('could not find surface', untextured) - long keys get a short hashed label
    lab = "fl%s" % kind
    if len(lab) > 26:
        import zlib
        lab = "flpk%08x" % (zlib.crc32(kind.encode()) & 0xffffffff)
    ss = _surf_tris(ms, lab, lambda k, j: (ib, fr, scale))
    files["%s/%s.skd" % (mdir, kind)] = eaprops.write_skd("fl_" + kind, bb, len(bn), [s[:3] for s in ss])
    lo, hi, rad = _bounds(ss, scale)
    ch = eaprops.local_channels([bone], {bone: None}, {bone: fr}, scale)
    files["%s/%s.skc" % (mdir, kind)] = eaprops.write_skc(0.05, [bone + " pos", bone + " rot"], [ch], (lo, hi), rad)
    _add_shaders(files, level, _shader_text(pre, texkey, spec.get("flat", False)))
    t = eaprops._retarget_tik(tik, mdir, "%s.skd" % kind, _surf_lines(ss, pre))
    t = re.sub(r"(?im)^(\s*idle\s+)\S+\.skc", lambda mm: mm.group(1) + "%s.skc" % kind, t)
    name = "models/%s/fl_%s_%s.tik" % (sub, level, kind)
    files[name] = t.encode("latin-1")
    lines.append('\tlevel.fl_prop_tik["%s"] = "%s"' % (kind, name))
    lines.append('\tlevel.fl_prop_own["%s"] = 1' % kind)
    log("flprops: %s -> %s (%d surfaces, %d textures, %.0f x %.0f x %.0f u)" % (
        spec["mesh"], name, len(ss), len(texkey), (hi[0] - lo[0]) * scale, (hi[1] - lo[1]) * scale, (hi[2] - lo[2]) * scale))


# the nest guns: the disc's tripod-mount gun (MG42GunTripod.msh: no bipod, pivot at its origin in the receiver; attach
# point 0 = muzzle, 2 = ejection port) on the stock statweapons/mg42_gun.tik (TurretGun: seat, clips, cone unchanged).
# Its pistol grip goes where the stock gunner's hands are (eaprops STOCK grip, the EA 'grip' recipe), on the centreline
MG_MESH = "MG42GunTripod.msh"
# [standins r5] 1_3 has no MG42GunTripod.msh: its mounted guns are mg42gun.msh (fl_levels props "mg42_mesh"), the same gun
# (attach points match) moved by about (0, 0.49, 0.235) m and standing on its bipod. The grip window below is in
# MG42GunTripod's frame: another mesh is shifted by its muzzle attach point minus this one's
MG_REF_MUZZLE = (-0.003, -0.765, 0.069)
MG_REF_EJECT = (-0.039, 0.058, 0.065)


def _mg42(L, level, mohaa_base, files, lines, log):
    import flpack as _fp
    msh = (_fp.spec(level).get("props") or {}).get("mg42_mesh") or MG_MESH
    if msh not in L.files:
        log("flprops: %s not on this level; the nest guns keep the stock model" % msh)
        return
    tik, bb, bn = _stock(mohaa_base, "statweapons/mg42_gun.tik")
    if not tik or not bn:
        log("flprops: stock MG42 turret not found; the nest guns keep the stock model")
        return
    SG = eaprops.STOCK["statweapons/mg42_gun.tik"]
    ap = attach_points(L.files.get(msh))
    verts = [v for d in L.mesh(msh) for v in d["verts"]]
    if msh == MG_MESH:
        gv = [v for v in verts if 0.12 < v[1] < 0.27 and v[2] < 0.0]
    else:
        sh = tuple(ap[0][k] - MG_REF_MUZZLE[k] for k in range(3)) if ap else (0.0, 0.0, 0.0)
        # the pistol grip only (|x| < 6 cm keeps the spread bipod legs out of the window)
        gv = [v for v in verts if 0.12 < v[1] - sh[1] < 0.27 and v[2] - sh[2] < 0.0 and abs(v[0] - sh[0]) < 0.06]
    if len(ap) < 3 or not gv:
        log("flprops: MG42 grip / attach points not found; the nest guns keep the stock model")
        return
    if msh == MG_MESH:
        grip = (sum(v[0] for v in gv) / len(gv), sum(v[1] for v in gv) / len(gv), min(v[2] for v in gv) / 2)
        ej = ap[2]
    else:
        grip = (sum(v[0] for v in gv) / len(gv), sum(v[1] for v in gv) / len(gv),
                sh[2] + min(v[2] - sh[2] for v in gv) / 2)
        ej = min(ap[1:], key=lambda a: sum((a[k] - MG_REF_EJECT[k] - sh[k]) ** 2 for k in range(3)))
    g = to_map_w(grip)
    off = (SG["grip"][0] - g[0], 0.0, SG["grip"][2] - g[2])
    mdir = "models/statweapons/fl_%s" % level
    tdir = "textures/fl_%s_props" % level
    pre = "fl_%s_mg" % level
    texkey = {}
    ms = [([eaprops._add(p, off) for p in pos], uv, tris, sh) for pos, uv, tris, sh in
          _mesh(L, msh, (0, 0, 0), texkey, files, tdir, xf=to_map_w, small=True)]

    def frame(b):
        p, a = SG["bones"][b]
        return p, eaprops.axes(a)
    ib = bn.index("MG42")
    ss = _surf_tris(ms, "flmg", lambda k, j: (ib, frame("MG42"), SG["scale"]))
    files["%s/mg42.skd" % mdir] = eaprops.write_skd("fl_mg42", bb, len(bn), [s[:3] for s in ss])
    w = {b: frame(b) for b in SG["bones"]}
    w["tag_barrel"] = (eaprops._add(to_map_w(ap[0]), off), w["tag_barrel"][1])
    w["tag_eject"] = (eaprops._add(to_map_w(ej), off), w["tag_eject"][1])
    par = {"origin": None, "tag_barrel": "origin", "MG42": "origin", "tag_eject": "origin"}
    names = list(SG["bones"])
    ch = eaprops.local_channels(names, par, w, SG["scale"])
    lo, hi, rad = _bounds(ss, SG["scale"])
    chans = [c for b in names for c in (b + " pos", b + " rot")]
    files["%s/mg42.skc" % mdir] = eaprops.write_skc(0.05, chans, [ch], (lo, hi), rad)
    nf = max(1, int(round(SG["fire_len"] / 0.05)))
    files["%s/mg42fire.skc" % mdir] = eaprops.write_skc(0.05, chans, [ch] * nf, (lo, hi), rad)
    _add_shaders(files, level, _shader_text(pre, texkey))
    t = eaprops._retarget_tik(tik, mdir, "mg42.skd", _surf_lines(ss, pre))
    name = "models/statweapons/fl_%s_mg42.tik" % level
    files[name] = t.encode("latin-1")
    lines.append('\tlevel.fl_prop_tik["mg42"] = "%s"' % name)
    lines.append('\tlevel.fl_prop_own["mg42"] = 1')
    # [sofix 2026-12-23, bug-13998] where the disc gun's pivot (the mesh origin, what the MountedMachineGun record places)
    # lies from the turret origin, along the barrel and up
    pv = eaprops._add(to_map_w((0.0, 0.0, 0.0)), off)
    lines.append('\tlevel.fl_mg_pivoff = ( %.1f %.1f %.1f )' % tuple(pv))
    # [fl110 2026-12-20, bug-13540] the mesh's lowest point under the turret origin (its feet / legs), map units: the maps
    # set the gun on its support by it (feet on the bags) instead of the stock turret's +19 (1_3: 13.5 -> the legs hung
    # 5.5u over the bags)
    foot = -min(q[2] for pos, uv, tris, sh in ms for q in pos)
    lines.append('\tlevel.fl_mg_foot = %.1f' % foot)
    log("flprops: %s -> %s (%d surfaces; grip %s -> offset %s; muzzle %s)" % (
        msh, name, len(ss), tuple(round(v, 1) for v in g), tuple(round(v, 1) for v in off),
        tuple(round(v, 1) for v in w["tag_barrel"][0])))


def _normals(pos, tris):
    """vertex normals from the faces, turned outward: the disc's strips are wound one way and the map conversion
    mirrors y, so the sign is decided per mesh by the faces' facing against the mesh centre"""
    n = [[0.0, 0.0, 0.0] for _ in pos]
    c = [sum(p[i] for p in pos) / max(1, len(pos)) for i in range(3)]
    score = 0.0
    for a, b, cc in tris:
        f = eaprops._cross(eaprops._sub(pos[b], pos[a]), eaprops._sub(pos[cc], pos[a]))
        mid = [(pos[a][i] + pos[b][i] + pos[cc][i]) / 3 - c[i] for i in range(3)]
        score += eaprops._dot(f, mid)
        for x in (a, b, cc):
            for i in range(3):
                n[x][i] += f[i]
    s = 1.0 if score >= 0 else -1.0
    return [eaprops._norm((v[0] * s, v[1] * s, v[2] * s)) if any(v) else (0.0, 0.0, 1.0) for v in n]


def _surf_tris(meshes, label, bone_of):
    m = {"meshes": meshes, "skin": [{"nrm": [_mirror_n(v) for v in _normals(pos, tris)]}
                                    for pos, uv, tris, sh in meshes]}
    return eaprops.surfaces_for(m, range(len(meshes)), lambda k, j, p: p, bone_of, label)


def _mirror_n(n):
    """surfaces_for maps disc normals to map space (x, y) -> (y, -x); ours are already map space: pre-invert that"""
    return (-n[1], n[0], n[2])


# [1_1 tracks 2026-12-14] THE PANZER'S TRACKS MOVE. Tank_PIV_Tread01 / 02.mpk hold 6 frames each (road wheels, drive
# sprocket and idler turned, the band's u moved 0.192 a frame). TankVehicle behaviour 4: state 1 = native 0xe7 (part 5 /
# 6, rate 1, frames 0..0) = run, state 2 = rate 0 = hold. Default.xbe 0x6ae80 stores the rate at +0x240, 0x698f4 counts
# 60 Hz ticks and steps the frame each time they reach it, wrapping at the frame count: one frame a tick, 10 loops a second.
# A model surface cannot change its mesh by itself, so every frame is its own surface: skin 0 shows frame 0 only (the hold),
# skin 1 shows frame i in its own sixth of the loop (two square waves move it under the ground the rest of the time).
# The map script sets skin 1 while the tank drives
TREAD_FRAMES = 6
TREAD_HZ = 60.0
_HIDE = "0 0 -4096"


def _tread_parts(L, name):
    """[[sub-mesh indices that differ between the frames]] - read from the meshes themselves"""
    fr = [L.mesh("%s#%d" % (name, k)) for k in range(TREAD_FRAMES)]

    def soup(m):        # the drawn triangles, not the vertex order (one frame lists a still part in another order)
        c = [tuple(round(x, 3) for x in m["verts"][i]) + tuple(round(x, 3) for x in m["uvs"][i])
             for i in range(len(m["verts"]))]
        return sorted(tuple(sorted(c[i] for i in t)) for t in m["tris"])
    mov = []
    for j, a in enumerate(fr[0]):
        if any(soup(a) != soup(f[j]) for f in fr[1:]):
            mov.append(j)
    return mov


def _merged(ms):
    """sub-meshes with the same texture joined (an entity carries at most 32 surface states)"""
    by = {}
    for pos, uv, tris, sh in ms:
        g = by.setdefault(sh, ([], [], []))
        b = len(g[0])
        g[0].extend(pos)
        g[1].extend(uv)
        g[2].extend(tuple(x + b for x in t) for t in tris)
    return [(g[0], g[1], g[2], sh) for sh, g in by.items()]


def _panzer(L, level, mohaa_base, files, lines, log):
    body_ap = attach_points(_file_of(L, INTACT["body"]))
    tur_ap = attach_points(_file_of(L, INTACT["turret"]))
    can_ap = attach_points(_file_of(L, INTACT["cannon"]))
    if len(body_ap) < 4 or not tur_ap or not can_ap:
        log("flprops: Panzer IV attach points not found; the tank keeps the stock model")
        return
    mg_at, tr_r, tr_l, ring = body_ap[0], body_ap[1], body_ap[2], body_ap[3]
    gun_at = tuple(ring[i] + tur_ap[0][i] for i in range(3))
    muzzle = tuple(gun_at[i] + can_ap[0][i] for i in range(3))
    tiks = {k: eaprops.effective_file(mohaa_base, "models/" + k) for k in STOCK}
    if not all(tiks.values()):
        log("flprops: stock Panzer IV (europe) files not found; the tank keeps the stock model")
        return
    tiks = {k: v.decode("latin-1") for k, v in tiks.items()}

    def skd_of(tik):
        t = tiks[tik]
        path = re.search(r"(?im)^\s*path\s+(\S+)", t).group(1)
        skd = re.search(r"(?im)^\s*skelmodel\s+(\S+)", t).group(1)
        return eaprops.skd_bones(eaprops.effective_file(mohaa_base, path + "/" + skd))
    mdir = "models/vehicles/fl_%s" % level
    tdir = "textures/fl_%s_props" % level
    pre = "fl_%s_pz" % level
    texkey = {}
    SB, SC = STOCK["vehicles/panzer_tank_europe.tik"], STOCK["vehicles/panzer_cannon_europe.tik"]
    SD, SS = STOCK["vehicles/Panzer_destroyed_lowpoly_base.tik"], STOCK["static/vehicle_panzer_iv_europe.tik"]

    def frame(spec, b):
        p, a = spec["bones"][b]
        return p, eaprops.axes(a)
    t0 = SB["bones"]["turret0"][0]
    rmap = to_map(ring)
    shift = (t0[0] - rmap[0], t0[1] - rmap[1], 0.0)        # the hull moves so the ring lands on turret0

    def shifted(ms):
        return [([eaprops._add(p, shift) for p in pos], uv, tris, sh) for pos, uv, tris, sh in ms]
    hull = shifted(_mesh(L, INTACT["body"], (0, 0, 0), texkey, files, tdir)
                   + _mesh(L, INTACT["tread_r"], tr_r, texkey, files, tdir)
                   + _mesh(L, INTACT["tread_l"], tr_l, texkey, files, tdir)
                   + _mesh(L, INTACT["mg"], mg_at, texkey, files, tdir))
    turret = _mesh(L, INTACT["turret"], ring, texkey, files, tdir)
    gun = _mesh(L, INTACT["cannon"], gun_at, texkey, files, tdir)
    # 1. hull on 'panzer_IV' (the lean animations move it; turret0 rides it)
    bb, bn = skd_of("vehicles/panzer_tank_europe.tik")
    ib = bn.index("panzer_IV")
    hull_s = _surf_tris(hull, "flpz_hull", lambda k, j: (ib, frame(SB, "panzer_IV"), SB["scale"]))
    # the live tank: the still parts joined per texture, then the moving parts of both tracks, one surface per frame
    still, frames = [], []
    still += _mesh(L, INTACT["body"], (0, 0, 0), texkey, files, tdir)
    for part, at in (("tread_r", tr_r), ("tread_l", tr_l)):
        mpk = INTACT[part].split("#")[0]
        mov = _tread_parts(L, mpk)
        for k in range(TREAD_FRAMES):
            ms = _mesh(L, "%s#%d" % (mpk, k), at, texkey, files, tdir)
            if k == 0:
                still += [m for j, m in enumerate(ms) if j not in mov]
            while len(frames) <= k:
                frames.append([])
            frames[k] += [ms[j] for j in mov]
    still += _mesh(L, INTACT["mg"], mg_at, texkey, files, tdir)
    live = _merged(shifted(still))
    lframe = [None] * len(live)
    for k, ms in enumerate(frames):
        mm = _merged(shifted(ms))
        live += mm
        lframe += [k] * len(mm)
    live_s = _surf_tris(live, "flpz_hull", lambda k, j: (ib, frame(SB, "panzer_IV"), SB["scale"]))
    if len(live_s) == len(live) and len(live_s) <= 32:
        base_s = live_s
    else:
        log("flprops: Panzer IV tracks: %d surfaces do not fit an entity's 32; they stay still" % len(live_s))
        base_s, lframe = hull_s, None
    files["%s/panzer_base.skd" % mdir] = eaprops.write_skd("fl_panzer_base", bb, len(bn), [s[:3] for s in base_s])
    # 2. turret + gun: the cannon entity's own space = map space - turret0 (after the hull shift)
    cb, cn = skd_of("vehicles/panzer_cannon_europe.tik")
    off = (shift[0] - t0[0], shift[1] - t0[1], -t0[2])

    def to_can(ms):
        return [([eaprops._add(p, off) for p in pos], uv, tris, sh) for pos, uv, tris, sh in ms]
    cw = {b: frame(SC, b) for b in SC["bones"]}
    trn = eaprops._add(to_map(gun_at), off)
    muz = eaprops._add(to_map(muzzle), off)
    cw["pitch"] = (trn, cw["pitch"][1])
    cw["recoil"] = (trn, cw["recoil"][1])
    cw["tag_barrel"] = (muz, cw["tag_barrel"][1])
    ic, ir = cn.index("connect"), cn.index("recoil")
    tur_s = _surf_tris(to_can(turret), "flpz_turret", lambda k, j: (ic, cw["connect"], SC["scale"]))
    gun_s = _surf_tris(to_can(gun), "flpz_gun", lambda k, j: (ir, cw["recoil"], SC["scale"]))
    can_s = tur_s + gun_s
    files["%s/panzer_cannon.skd" % mdir] = eaprops.write_skd("fl_panzer_cannon", cb, len(cn), [s[:3] for s in can_s])
    names = list(SC["bones"])
    chans = [c for b in names for c in (b + " pos", b + " rot")]
    allv = [v[0] for s in can_s for v in s[1]]
    lo = tuple(min(v[i] for v in allv) / SC["scale"] - 10 for i in range(3))
    hi = tuple(max(v[i] for v in allv) / SC["scale"] + 10 for i in range(3))
    rad = math.sqrt(max(eaprops._dot(lo, lo), eaprops._dot(hi, hi)))
    idle = eaprops.local_channels(names, CANNON_PARENTS, cw, SC["scale"])
    files["%s/panzer_cannon.skc" % mdir] = eaprops.write_skc(0.05, chans, [idle], (lo, hi), rad)
    fr = []
    fwd = cw["tag_barrel"][1][0]              # the gun's own forward axis (the barrel tag's x row)
    for d in RECOIL:
        w = dict(cw)
        p, a = cw["recoil"]
        w["recoil"] = (tuple(p[i] + fwd[i] * d for i in range(3)), a)
        bp, ba = cw["tag_barrel"]
        w["tag_barrel"] = (tuple(bp[i] + fwd[i] * d for i in range(3)), ba)
        fr.append(eaprops.local_channels(names, CANNON_PARENTS, w, SC["scale"]))
    files["%s/panzer_cannon_fire.skc" % mdir] = eaprops.write_skc(0.05, chans, fr, (lo, hi), rad)
    # 3. the parked copy (static/vehicle_panzer_iv_europe): the whole intact tank on Box01, the same placement
    sb, sn = skd_of("static/vehicle_panzer_iv_europe.tik")
    whole = hull + shifted(turret) + shifted(gun)
    st_s = _surf_tris(whole, "flpz_static", lambda k, j: (sn.index("Box01"), frame(SS, "Box01"), SS["scale"]))
    files["%s/panzer_static.skd" % mdir] = eaprops.write_skd("fl_panzer_static", sb, len(sn), [s[:3] for s in st_s])
    # 4. the wreck: the destroyed set on 'panzer', the ring on the stock wreck's turret0 (its smoke rises there)
    wb, wn = skd_of("vehicles/Panzer_destroyed_lowpoly_base.tik")
    tw = SD["bones"]["turret0"][0]
    wshift = (tw[0] - rmap[0], tw[1] - rmap[1], 0.0)
    wreck = [([eaprops._add(p, wshift) for p in pos], uv, tris, sh) for pos, uv, tris, sh in
             _mesh(L, WRECK["body"], (0, 0, 0), texkey, files, tdir)
             + _mesh(L, WRECK["tread_r"], tr_r, texkey, files, tdir)
             + _mesh(L, WRECK["tread_l"], tr_l, texkey, files, tdir)
             + _mesh(L, WRECK["turret"], ring, texkey, files, tdir)
             + _mesh(L, WRECK["cannon"], gun_at, texkey, files, tdir)]
    wr_s = _surf_tris(wreck, "flpz_wreck", lambda k, j: (wn.index("panzer"), frame(SD, "panzer"), SD["scale"]))
    files["%s/panzer_wreck.skd" % mdir] = eaprops.write_skd("fl_panzer_wreck", wb, len(wn), [s[:3] for s in wr_s])
    # shaders: the stock tank's own lighting (lightingSpherical, mainta Tanks.shader); cut-outs alpha-tested
    sh = []
    for key, (tp, cut) in sorted(texkey.items()):
        sh.append("%s_%s\n{\n\tcull none\n\t{\n\t\tmap %s\n%s\t\trgbGen lightingSpherical\n\t}\n}\n" % (
            pre, key, tp, "\t\talphaFunc GE128\n" if cut else ""))
    if lframe:
        half = 1.0 / TREAD_FRAMES
        for key in sorted({s[3] for s, k in zip(base_s, lframe) if k is not None and s[3]}):
            tp, cut = texkey[key]
            for k in range(TREAD_FRAMES):
                df = "".join("\tdeformVertexes move %s square 1 1 %.6f %g\n" % (_HIDE, ph, TREAD_HZ / TREAD_FRAMES)
                             for ph in (1.5 - k * half - 1.0 * (k < 3), 1.0 - (k + 1) * half))
                sh.append("%s_%s_t%d\n{\n\tcull none\n%s\t{\n\t\tmap %s\n%s\t\trgbGen lightingSpherical\n\t}\n}\n" % (
                    pre, key, k, df, tp, "\t\talphaFunc GE128\n" if cut else ""))
        sh.append("%s_tnone\n{\n\tcull none\n\tdeformVertexes move %s sin 1 0 0 0\n\t{\n\t\tmap %s\n\t\trgbGen "
                  "lightingSpherical\n\t}\n}\n" % (pre, _HIDE, texkey[base_s[-1][3]][0]))
    _add_shaders(files, level, "\n".join(sh))

    def live_lines():
        out = []
        for s, k in zip(base_s, lframe):
            if k is None:
                out.append("\tsurface %s shader %s_%s" % (s[0], pre, s[3]))
                continue
            out.append("\tsurface %s shader %s" % (s[0], "%s_%s" % (pre, s[3]) if k == 0 else pre + "_tnone"))
            out.append("\tsurface %s shader %s_%s_t%d" % (s[0], pre, s[3], k))
        return out

    def surf_lines(ss):
        seen, out = set(), []
        for s in ss:
            if s[0] not in seen and s[3]:
                seen.add(s[0])
                out.append("\tsurface %s shader %s_%s" % (s[0], pre, s[3]))
        return out
    tank = eaprops._retarget_tik(tiks["vehicles/panzer_tank_europe.tik"], mdir, "panzer_base.skd",
                                 live_lines() if lframe else surf_lines(base_s),
                                 "models/vehicles/panzer_iv",
                                 replace=(("vehicles/panzer_cannon_europe.tik", "vehicles/fl_%s_panzer_cannon.tik" % level),))
    can = eaprops._retarget_tik(tiks["vehicles/panzer_cannon_europe.tik"], mdir, "panzer_cannon.skd", surf_lines(can_s))
    can = re.sub(r"(?im)^(\s*idle\s+)\S+\.skc", lambda mm: mm.group(1) + "panzer_cannon.skc", can)
    can = re.sub(r"(?im)^(\s*fire\s+)\S+\.skc", lambda mm: mm.group(1) + "panzer_cannon_fire.skc", can)
    stat = eaprops._retarget_tik(tiks["static/vehicle_panzer_iv_europe.tik"], mdir, "panzer_static.skd",
                                 surf_lines(st_s), "models/vehicles/panzer_iv")
    wr = eaprops._retarget_tik(tiks["vehicles/Panzer_destroyed_lowpoly_base.tik"], mdir, "panzer_wreck.skd",
                               surf_lines(wr_s), "models/vehicles/Panzer_destroyed_lowpoly")
    # the stock wreck's skin swaps (surface X +skin1) name the stock surfaces: harmless, they match nothing
    for k, t in (("", tank), ("_cannon", can), ("_static", stat), ("_wreck", wr)):
        files["models/vehicles/fl_%s_panzer%s.tik" % (level, k)] = t.encode("latin-1")
    lines.append('\tlevel.fl_prop_tik["panzer"] = "models/vehicles/fl_%s_panzer.tik"' % level)
    lines.append('\tlevel.fl_prop_tik["panzer_static"] = "models/vehicles/fl_%s_panzer_static.tik"' % level)
    lines.append('\tlevel.fl_prop_tik["panzer_wreck"] = "models/vehicles/fl_%s_panzer_wreck.tik"' % level)
    lines.append('\tlevel.fl_prop_own["panzer"] = 1')     # built only once approved (the fl_levels key)
    if lframe:
        lines.append('\tlevel.fl_tank_tread = 1')
    log("flprops: Panzer IV -> fl_%s_panzer.tik (hull %d / turret+gun %d / static %d / wreck %d surfaces, %d textures; "
        "ring shift %.1f %.1f; trunnion %s muzzle %s)" % (level, len(base_s), len(can_s), len(st_s), len(wr_s),
                                                           len(texkey), shift[0], shift[1],
                                                           tuple(round(v, 1) for v in trn), tuple(round(v, 1) for v in muz)))


# [standins 2026-11-24] the AI-held Kar98: no first-person Kar98 exists on the disc (flguns), but each level carries the
# gun its soldiers hold (1_1 level.viv KAR98.msh: metres, +y = muzzle, z up - the WaltherP38.msh grip sits at the origin
# with its barrel along +y). It goes onto the stock kar98.skd bone block as the first-person guns do (flgunfit.fit_center:
# disc +y -> the gun's +X, true scale, bounding-box centre on the base mesh's), every vertex on the gun bone. The stock
# anims' clip surfaces (material7 / material8, the stripper clip of the reload) are kept as empty surfaces: the disc gun
# has no separate clip, the original's reload shows none. -> the AI copy's tik text (stats / anims / fire as given), None
def ai_msh_gun(L, level, mohaa_base, files, stock_text, g, log):
    import numpy as np
    import flgunfit
    import flgunvfs
    global eaprops
    import eaprops as _ep
    eaprops = _ep
    msh = g["msh"]
    if msh not in L.files:
        log("ai guns: %s not on this level; %s keeps the stock mesh" % (msh, g["tik"]))
        return None
    flgunvfs.setup(mohaa_base, None)
    stem = g["tik"].split("/")[-1][:-4]
    base = flgunfit.base_gun(stem)
    tdir = "textures/fl_%s_props" % level
    pre = "fl_%s_ai%s" % (level, g["key"])
    texkey, parts, shape_of = {}, [], {}
    import hashlib
    for dd in L.mesh(msh):
        t = L.texture(dd["tex"]) if dd["tex"] else None
        if not dd["tris"] or not t or t.get("rgba") is None:
            continue
        shape = hashlib.md5(bytes(t["rgba"])).hexdigest()[:8]
        tp = "%s/%s.tga" % (tdir, shape)
        if tp not in files:
            files[tp] = eaprops._tga(t)
        texkey[shape] = (tp, _alpha_mode(bytes(t["rgba"])))
        shape_of[dd["tex"]] = shape
        V = np.array(dd["verts"], dtype=float)[:, :3]
        parts.append({"tex": dd["tex"], "V": V, "UV": np.array(dd["uvs"], dtype=float)[:, :2],
                      "T": np.array(dd["tris"], dtype=int), "bone": ["weapon"] * len(V)})
    if not parts:
        log("ai guns: %s has no textured draw; %s keeps the stock mesh" % (msh, g["tik"]))
        return None
    fr = {"M": np.eye(3).tolist()}
    T, t, M, _f, _r, info = flgunfit.fit_center(fr, base, {"parts": parts})
    # [fl110 2026-12-22 bug-13692, option A] "grip" (a record hash): the mesh stays in this frame (the bounding-box fit,
    # where the stock gun's own tags sit); the disc hold is carried by the gun's "origin" bone in a second tik's anims
    # (below), so mesh, tag_barrel and tag_eject move together: model = old x X, X putting the record's point on the
    # origin, turned R_ref^T R_own (tag-local = (v - p) R_own^T R_ref: the drawn gun is hand x S x E_own^-1, the disc's).
    # Replaces nij31 9u's mesh shift, which left tag_barrel (flash, bullets) 17-19 u ahead of the Kar98 / G43 muzzle
    dh = None
    import flanimconv
    if g.get("grip") and flanimconv.hold_on(level):
        rec = flanimconv.msh_record(L.files.get(msh), g["grip"])
        ref = flanimconv.ref_rot(L.files, g["grip"])
        dt = flanimconv.disc_tag_for(g["grip"])
        if rec and ref is not None and dt:
            Mg = np.array(ref).T @ np.array(rec[0])
            t1 = -(np.array(rec[1]) @ Mg.T) @ T
            Rx = np.linalg.inv(T) @ Mg.T @ T
            px = t1 - t @ Rx
            mz = flanimconv.msh_record(L.files.get(msh), 0xe6e804d5)
            # the fit frame is TIKI-scaled (game units, flgunfit.build_surfaces); the skc channels are the model's cm
            sc = float(base["scale"]) or 1.0
            dh = {"level": level, "tag": dt[0], "Rx": Rx, "px": px / sc, "muzzle": ((np.array(mz[1]) @ T + t) / sc) if mz else None,
                  "gun": base["roles"]["gun"], "Mb0": np.array(base["mats"][base["roles"]["gun"]], float)}
            info["grip"] = [round(v, 4) for v in rec[1]]
            info["grip_turn"] = round(float(np.degrees(np.arccos(np.clip((np.trace(Mg) - 1) / 2, -1, 1)))), 2)
    surfs = flgunfit.build_surfaces(base, {"parts": parts}, T, t, M, None, "disc")
    gb = base["roles"]["gun"]
    for nm in sorted(set(n for n in flgunfit.CLIP_RX.findall(base["eff"]) if n.lower() != "all")):
        z = (0.0, 0.0, 0.0)
        surfs.append((nm, [(z, (0.0, 0.0, 1.0), (0.0, 0.0), [(gb, 1.0, z)])] * 3, [(0, 1, 2)], None))
    mdir = "models/weapons/fl_%s" % level
    skd = "ai_%s.skd" % g["key"]
    files["%s/%s" % (mdir, skd)] = flgunfit.write_skd("fl_ai_" + g["key"], base["block"], len(base["names"]),
                                                      [(s[0], s[1], s[2]) for s in surfs])
    _add_shaders(files, level, _shader_text(pre, texkey))
    sl = ["\tsurface %s shader %s_%s" % (s[0], pre, shape_of[s[3]]) for s in surfs if s[3] in shape_of]
    sl += ["\tsurface %s shader %s_%s" % (s[0], pre, sorted(texkey)[0]) for s in surfs if s[3] is None]
    out = eaprops._retarget_tik(stock_text, mdir, skd, sl, anim_path=base["path"])
    log("ai guns: %s -> %s/%s (%d surfaces, size disc %s / base %s)" % (msh, mdir, skd, len(surfs), info["size_disc"],
                                                                     info["size_base"]))
    out_d = _disc_hold_tik(out, stock_text, mdir, skd, sl, base, g, dh, files, log) if dh else None
    return out, out_d


def _q_axis(a):
    """q_math AnglesToAxis: rows forward, left, up of (pitch, yaw, roll) degrees"""
    import math
    import numpy as np
    p, y, r = (math.radians(v) for v in a)
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    fw = [cp * cy, cp * sy, -sp]
    rt = [-sr * sp * cy + cr * sy, -sr * sp * sy - cr * cy, -sr * cp]
    up = [cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp]
    return np.array([fw, [-v for v in rt], up])


def _q_euler(m):
    """q_math MatrixToEulerAngles"""
    import math
    sp = max(-1.0, min(1.0, float(m[0][2])))
    th = -math.asin(sp)
    if math.cos(th) > 8192 * 1.1920929e-07:
        return (math.degrees(th), math.degrees(math.atan2(m[0][1], m[0][0])), math.degrees(math.atan2(m[1][2], m[2][2])))
    return (math.degrees(th), -math.degrees(math.atan2(m[1][0], m[1][1])), 0.0)


def _holster_comp(od, Rx, px, log, key):
    """[fl110 option A] the copy's holster pose with the origin bone X cancelled (A' = Rx^T A, off' = off - sc px Rx^T A):
    a holstered disc-hold gun hangs exactly where the plain gun does"""
    import re
    import numpy as np
    mo = re.search(r'(?im)^(\s*holsteroffset\s+)"([^"]+)"', od)
    ma = re.search(r'(?im)^(\s*holsterangles\s+)"([^"]+)"', od)
    ms = re.search(r'(?im)^\s*scale\s+([\d.]+)', od)
    mh = re.search(r'(?im)^\s*holsterscale\s+([\d.]+)', od)
    if not mo or not ma:
        return od
    sc = (float(ms.group(1)) if ms else 1.0) * (float(mh.group(1)) if mh else 1.0)
    off = np.array([float(v) for v in mo.group(2).split()])
    A = _q_axis([float(v) for v in ma.group(2).split()])
    A2 = Rx.T @ A
    off2 = off - sc * (px @ A2)
    an2 = _q_euler(A2)
    if np.abs(_q_axis(an2) - A2).max() > 1e-4:
        log("ai guns: %s: holster angles do not round-trip; holster pose left stock" % key)
        return od
    od = od[:ma.start(2)] + "%.3f %.3f %.3f" % an2 + od[ma.end(2):]
    mo = re.search(r'(?im)^(\s*holsteroffset\s+)"([^"]+)"', od)
    od = od[:mo.start(2)] + "%.3f %.3f %.3f" % tuple(off2) + od[mo.end(2):]
    log("ai guns: %s holster pose for the disc hold: offset %s -> %s, angles %s -> %s" % (
        key, mo.group(2), "%.2f %.2f %.2f" % tuple(off2), ma.group(2), "%.2f %.2f %.2f" % an2))
    return od


def _disc_hold_tik(out, stock_text, mdir, skd, sl, base, g, dh, files, log):
    """[fl110 option A] the disc-frame copy: every anim the tik names, copied with the "origin" bone = X (after the
    anim's own) and tag_barrel on the disc muzzle; main / offhand pinned to the record's hand tag. None (logged) when an
    anim cannot be read: the man then keeps the plain copy"""
    import re
    import mohskel
    import flgunfit
    import numpy as np
    adir = "%s/ai_%s_anim" % (mdir, g["key"])
    X = [list(r) for r in dh["Rx"]] + [list(dh["px"])]
    import flanimconv
    pin_to = dh["tag"]
    if flanimconv.pin_mode() == "hand":
        # [fl110 option A, pin] the copy hangs on the record's hand bone: X then the constant hand -> grip transform the
        # clips were measured with (flanimconv.GUN_LOCAL; body and gun tiki scales are both 0.52, so body cm = gun cm)
        gl = flanimconv.gun_local(dh["level"], dh["tag"])
        if gl is None:
            log("ai guns: %s: no hand -> grip transform recorded for %s; the disc hold is not built" % (g["key"], dh["tag"]))
            return None
        X = mohskel.mul(X, mohskel.quat_to_rows(gl[1]) + [list(gl[0])])
        pin_to = flanimconv.DISC_HAND_BONE[dh["tag"]]
        log("ai guns: %s pinned to %s (hand -> grip %s, constant over %d clip frames: spread %.4f cm, %.4f deg)" % (
            g["key"], pin_to, [round(v, 2) for v in gl[0]], gl[4], gl[2], gl[3]))
    bones = mohskel.read_skd_bones(files["%s/%s" % (mdir, skd)])
    names = [b[0] for b in bones]
    par = {b[0]: b[1] for b in bones}
    gname = base["names"][dh["gun"]]
    mz_g = None      # the disc muzzle in the gun body bone (the mesh's own bone, at the fit's reference frame)
    if dh["muzzle"] is not None and "tag_barrel" in names and gname in names:
        Mb0 = dh["Mb0"]
        mz_g = (np.asarray(dh["muzzle"], float) - Mb0[3]) @ Mb0[:3].T
    # [fix 3] the engine drops bone 0's pose (root motion), so X sits on every bone hanging from it (and on a second
    # root under worldbone): loc' = loc x X
    root = names[0]
    kids = [b[0] for b in bones[1:] if b[1] == root or b[1] not in names]
    for fn in sorted(set(re.findall(r"(?m)^\s*\S+\s+(\S+\.skc)\b", out))):
        raw = flgunfit.vfs.read("%s/%s" % (base["path"], fn))
        a = None
        try:
            a = mohskel.read_skc(raw) if raw else None
        except AssertionError:
            try:            # a compressed SKAN v14 (the G43's): decoded to v13 frames
                import flgunskc14
                k14 = flgunskc14.read_skc14(raw)
                a = {"flags": k14.flags, "frametime": k14.frameTime, "channels": list(k14.channels),
                     "frames": [{c: flgunskc14.skc_channel14(k14, fi, ci) for ci, c in enumerate(k14.channels)}
                                for fi in range(k14.numFrames)]}
                log("ai guns: %s: anim %s read as SKAN v14 (%d frames)" % (g["key"], fn, k14.numFrames))
            except Exception as e:
                a = None
                log("ai guns: %s: anim %s: %s" % (g["key"], fn, e))
        if a is None:
            log("ai guns: %s: anim %s not readable; the disc hold is not built (plain copy for every man)" % (g["key"], fn))
            return None
        chans = list(a["channels"])
        for c in kids:
            for suf in (" pos", " rot"):
                if c + suf not in chans:
                    chans.append(c + suf)
        fr = []
        for f in a["frames"]:
            f = dict(f)
            for c in kids:
                Lc = mohskel.quat_to_rows(f.get(c + " rot", (0, 0, 0, 1))) + [list(f.get(c + " pos", (0, 0, 0, 0))[:3])]
                N = mohskel.mul(Lc, X)
                f[c + " rot"] = mohskel.rows_to_quat(N[:3])
                f[c + " pos"] = tuple(N[3]) + (0.0,)
            if mz_g is not None and "tag_barrel pos" in f:
                G = mohskel.fk(bones, dict(f, **{root + " rot": (0.0, 0.0, 0.0, 1.0), root + " pos": (0.0, 0.0, 0.0, 0.0)}))
                Gg, Pw = np.array(G[gname], float), np.array(G[par["tag_barrel"]], float)
                w = mz_g @ Gg[:3] + Gg[3]
                f["tag_barrel pos"] = tuple(float(v) for v in ((w - Pw[3]) @ Pw[:3].T)) + (0.0,)
            fr.append(f)
        files["%s/%s" % (adir, fn)] = mohskel.write_skc(a["frametime"], chans, fr, flags=a["flags"])
    od = eaprops._retarget_tik(stock_text, mdir, skd, sl, anim_path=adir)
    od = _holster_comp(od, np.array(X[:3], float), np.array(X[3], float), log, g["key"])
    pin = '\n\t\tmainattachtotag "%s"\n\t\toffhandattachtotag "%s"' % (pin_to, pin_to)
    od, n = re.subn(r"(?i)(\ninit\s*\{\s*server\s*\{)", lambda m: m.group(1) + pin, od, count=1)
    if not n:
        log("ai guns: %s: no init / server block to pin the hand; the disc hold is not built" % g["key"])
        return None
    log("ai guns: %s disc hold on %s (origin bone turn %.2f deg, shift %s, muzzle %s)" % (
        g["key"], dh["tag"], float(np.degrees(np.arccos(np.clip((np.trace(dh["Rx"]) - 1) / 2, -1, 1)))),
        [round(float(v), 2) for v in dh["px"]], None if dh["muzzle"] is None else [round(float(v), 2) for v in dh["muzzle"]]))
    return od


# [standins r7 2026-11-29] the AI MUZZLE FLASH: the level's muzzleNPC.msh (every Frontline level.viv: a 4-quad star at the
# muzzle + two crossed side cards 0.43 m forward, nose +y, textures 128x128 / 128x64 with alpha) on the stock flash's
# skeleton (models/fx/muzflash/muzzleflash.skd: one bone Box01, its two crossed quads run along bone -y = forward, the same
# convention as the shell, so the disc +y is turned 180 degrees about z). Vertices are written at the disc size in world
# units AFTER the tik scale (0.52), so the AI copies spawn it at scale 1 (flpack MUZZLE_BLOCK). Shader as the stock
# muzmodel: additive by the texture's alpha, alpha from the spawn (the fade).
MUZ_NPC = "muzzleNPC.msh"
MUZ_PLAYER = "muzzlePlayer.msh"
MUZ_STOCK = "fx/muzflash.tik"


def muzzle_npc(L, level, mohaa_base, files, log=print):
    """-> the level's AI muzzle flash tik path, or None (stock flash: mesh or stock tik missing)"""
    return _muzzle(L, level, mohaa_base, files, log, MUZ_NPC, "npc", "flmuz", "the AI keeps the stock flash")


# [standins r8 2026-11-29] the PLAYER's flash: muzzlePlayer.msh (every Frontline level: one 0.2 m quad facing down the
# barrel, the disc +y), built exactly as the AI one (stock flash skeleton, same 180-degree turn, additive). Drawn only on
# the first-person view gun through the per-map table byofx() writes (the client's cgame swaps the stock flash).
def muzzle_player(L, level, mohaa_base, files, log=print):
    """-> the level's player muzzle flash tik path, or None"""
    return _muzzle(L, level, mohaa_base, files, log, MUZ_PLAYER, "player", "flmuzp", "the player keeps the stock flash")


def _muzzle(L, level, mohaa_base, files, log, msh, kind, label, fallback):
    global eaprops
    import eaprops as _ep
    import hashlib
    eaprops = _ep
    if msh not in L.files:
        log("flprops: %s not on this level; %s" % (msh, fallback))
        return None
    tik, bb, bn = _stock(mohaa_base, MUZ_STOCK)
    if not tik or not bn or "Box01" not in bn:
        log("flprops: stock %s not found; %s" % (MUZ_STOCK, fallback))
        return None
    scale = float(re.search(r"(?im)^\s*scale\s+([\d.]+)", tik).group(1))
    k = SCALE / scale
    tdir = "textures/fl_%s_props" % level
    pre = "fl_%s_muz" % level
    meshes, sh = [], []
    for d in L.mesh(msh):
        t = L.texture(d["tex"]) if d["tex"] else None
        if not d["tris"] or not t or t.get("rgba") is None:
            continue
        key = hashlib.md5(bytes(t["rgba"])).hexdigest()[:8]
        tp = "%s/%s.tga" % (tdir, key)
        if tp not in files:
            files[tp] = eaprops._tga(t)
            sh.append("%s_%s\n{\n\tsort nearest\n\tcull none\n\t{\n\t\tmap %s\n\t\tblendFunc GL_SRC_ALPHA GL_ONE\n"
                      "\t\talphaGen vertex\n\t}\n}\n" % (pre, key, tp))
        meshes.append(([(-v[0] * k, -v[1] * k, v[2] * k) for v in d["verts"]], d["uvs"], list(d["tris"]), key))
    if not meshes:
        return None
    ib, fr = bn.index("Box01"), ((0.0, 0.0, 0.0), eaprops.axes((0.0, 0.0, 0.0)))
    ss = _surf_tris(meshes, label, lambda kk, j: (ib, fr, 1.0))
    mdir = "models/fx/fl_%s" % level
    files["%s/muzzle_%s.skd" % (mdir, kind)] = eaprops.write_skd("fl_muzzle_" + kind, bb, len(bn), [s[:3] for s in ss])
    if sh:
        _add_shaders(files, level, "\n".join(sh))
    path = re.search(r"(?im)^\s*path\s+(\S+)", tik).group(1)
    t = eaprops._retarget_tik(tik, mdir, "muzzle_%s.skd" % kind, _surf_lines(ss, pre), anim_path=path)
    name = "models/fx/fl_%s_muzzle_%s.tik" % (level, kind)
    files[name] = t.encode("latin-1")
    log("flprops: %s -> %s (%d surfaces)" % (msh, name, len(ss)))
    return name


# [standins r8 2026-11-29] THE PER-MAP EFFECT TABLE fx/byo/coop_fl_<l>.fxmap (read by the client's cgame, engine
# standins8-eng cg_hzm_byofx.c; a client without that engine or without this conversion ignores it / never has it, so
# every other map and every other player keeps the stock look - a level pak cannot override a stock name, TRAPS T6).
#
# Decoded from the user's own disc (standins r8):
#  * Impact decals: levelfile.lfc carries a 13-entry table of 48-byte records {u32 -> name.xsh, 2, f 0.1, 2, f 0.1, 2,
#    f a, 2, f b, 2, f c, pad} two words after its count word (1_3: the last pad word is not 0); the entry index is the IMPACT CLASS a collision material carries
#    (<l>_C.cdb material record +2 s16, -1 = no decal: every dirt material and the glass panes). 1_1: metal 7 / 9 dent,
#    8 Puncture; wood Splintered_hole; rock 0 Divot_A, 2 Divot_B, 10 SpiderWeb, 3 / 13 none; dirt none.
#    [PROV] 0.1 / 0.1 = the decal's width / height in metres and a..b its random scale (5-16 cm holes); c (10 s, 180 s
#    for Bullethole) = its life - not applied (the engine's marks keep their own fade).
#    MOHAA picks a bullet hole by the hit brush's SURFACE (bhole_<surf>); the converted collision carries the disc's
#    footstep family per material (fl_levels "footsteps"), so each family takes the decal of the material class that
#    covers the most collision area (several disc decals share one family: FIDELITY S14).
#  * The Panzerschreck rocket's light (bpd section 5 template a2401755: radius w11 hi / 16 = 10 m, 30 steps, playback
#    byte 0x70 = 2 ping-pong, xBGR colours, f32 intensities) -> entlight on the rocket stub; the blast flash (template
#    9bce1511, native user 0x970ce, 8.06 m, 15 steps once, white to orange) -> fxlight on the bazooka explosion effect.
#    [PROV] the step time (1/30 s: the game's frame) and that 9bce1511 is the rocket's blast.
# The flash lines: the player's own (first-person) view gun shows muzzlePlayer.msh; the same guns seen by the other
# players show the soldiers' muzzleNPC.msh (the disc has no third-person player flash). One flash per shot as in
# flpack._disc_flash; the stock corona_util glows are dropped. Guns = the disc guns pak bodies (models/weapons/byo/*_fl).
DECAL_FAMILY = {"rock": "stone", "dirt": "dirt", "metal": "metal", "wood": "wood", "glass": "glass", "gravel": "gravel", "sand": "sand"}
STOCK_HOLE_DIAMETER = {"metal": 3.5}           # CG_MakeBulletHole: radius 2 (metal 1.75), the mark spans 2 x radius
ROCKET_STUB = "models/projectiles/byo/bazookashell_fl"
# [standins r8b, user "yes to match"] no gun has a muzzle light (bpd section 5 holds no gun template). Blood marks stay: the user
# wants the mod's wall blood spatter on every map, Frontline included (decision held 2026-11-29)
LIGHT_ROCKET, LIGHT_BLAST = 0xa2401755, 0x9bce1511
LIGHT_STEP_S = 1.0 / 30.0                      # [PROV]


def _decal_table(L):
    """-> [(name.xsh, w, h, a, b, c)] in impact-class order, or []"""
    d = L.files.get("levelfile.lfc")
    if not d:
        return []

    def name_at(o):
        if not (0 <= o < len(d)):
            return None
        e = d.find(b"\0", o)
        n = d[o:e].decode("latin-1", "replace") if e > o else ""
        return n if n.lower().endswith(".xsh") and n.isprintable() else None
    best = []
    p = 0
    while p + 48 <= len(d):
        run, q = [], p
        while q + 48 <= len(d):
            w = struct.unpack_from("<12I", d, q)
            n = name_at(w[0])
            if not n or w[1] != 2 or w[3] != 2 or w[5] != 2 or w[7] != 2 or w[9] != 2:
                break
            f = struct.unpack_from("<12f", d, q)
            run.append((n, f[2], f[4], f[6], f[8], f[10]))
            q += 48
        if len(run) > len(best) and struct.unpack_from("<I", d, p - 8)[0] == len(run) if p >= 8 else False:
            best = run
        p += 4
    return best


def _impact_classes(L, level):
    cdb = L.files.get("%s_C.cdb" % level)
    if not cdb or len(cdb) < 0x38:
        return {}
    n, off = struct.unpack_from("<I", cdb, 32)[0], struct.unpack_from("<I", cdb, 52)[0]
    return {i: struct.unpack_from("<h", cdb, off + 12 * i + 2)[0] for i in range(n) if off + 12 * i + 12 <= len(cdb)}


def _material_area(L):
    import numpy as np
    area = {}
    for _name, verts, tris in L.collision():
        V = np.array(verts, dtype=float)[:, :3] if len(verts) else None
        for a, b, c, f in tris:
            if (f & 0x7FFFF000) == 0x7FFFF000:
                continue
            m = f & 0x7FF
            area[m] = area.get(m, 0.0) + 0.5 * float(np.linalg.norm(np.cross(V[b] - V[a], V[c] - V[a])))
    return area


def _light_template(L, h):
    """bpd section 5 -> (radius m, mode, [(r, g, b)], [intensity]) of the template whose word 18 = h, or None"""
    d = L._bpd()
    off, cnt = L.bpd_sections()[5]
    for i in range(cnt):
        o = off + 124 * i
        w = struct.unpack_from("<31I", d, o)
        if w[18] != h:
            continue
        radius = (w[11] >> 16) / 16.0
        mode, steps = d[o + 0x70], struct.unpack_from("<h", d, o + 0x72)[0]
        cols = [((c & 255) / 255.0, ((c >> 8) & 255) / 255.0, ((c >> 16) & 255) / 255.0)
                for c in struct.unpack_from("<%dI" % steps, d, w[29])]
        ints = list(struct.unpack_from("<%df" % steps, d, w[30]))
        return radius, mode, cols, ints
    return None


def byofx(L, level, mohaa_base, files, npc_flash, spec=None, log=print):
    """write fx/byo/coop_fl_<level>.fxmap (+ the player flash tik, the decal tgas / shaders) -> the path or None"""
    global eaprops
    import eaprops as _ep
    import shpx
    eaprops = _ep
    lines = ["// GENERATED on this PC by the Frontline converter (flprops.byofx): the disc's own muzzle flash, lights and",
             "// impact decals on coop_fl_%s, for the client's cgame (cg_hzm_byofx.c). Local only, like every disc file." % level]
    player = muzzle_player(L, level, mohaa_base, files, log)
    for stock in ("muzsprite.spr", "muzflash.tik"):
        if player:
            lines.append("flash %s %s 1 0.9 1p:_fl" % (stock, player))
        if npc_flash:
            lines.append("flash %s %s 1 0.9 3p:_fl" % (stock, npc_flash))
    if player or npc_flash:
        lines.append("flashoff corona_util _fl")
    lines.append("dlightoff")

    # decals
    table = _decal_table(L)
    cls = _impact_classes(L, level)
    steps = (spec or {}).get("footsteps") or {}
    if table and cls and steps:
        area = _material_area(L)
        vote = {}
        for m, fam in steps.items():
            m = int(m)
            surf = DECAL_FAMILY.get(fam)
            if surf is None or m not in cls:
                continue
            k = cls[m] if 0 <= cls[m] < len(table) else -1
            vote.setdefault(surf, {}).setdefault(k, 0.0)
            vote[surf][k] += area.get(m, 0.0)
        tdir = "textures/fl_%s_decals" % level
        sh = []
        jobs = []
        for surf in sorted(vote):
            k = max(sorted(vote[surf]), key=lambda x: vote[surf][x])
            if vote[surf][k] > 0:
                jobs.append((surf, k, None))
        # [collide6 2026-11-30, FIDELITY K4, coordinator decision 1] fl_levels "shot_mark_decal" [material, ...]: a
        # shot-mark material whose own impact class lost its family's vote (1_3 m5: class 10 Bullethole under rock's
        # Divot_A) keeps its family's surface (the impact puff and sound) and gets the disc's own decal by the SHADER its
        # mark brushes carry (flconvert: textures/common/fl_coll_m<m>[s]_mark): a byofx "markshader" line, which the
        # cgame (collide-eng CG_HzmByoSetHitShader) applies to a bullet hole whose trace hit that shader
        for m in sorted(int(x) for x in ((spec or {}).get("shot_mark_decal") or [])):
            if m in cls and 0 <= cls[m] < len(table):
                jobs.append((None, cls[m], ["textures/common/fl_coll_m%d%s_mark" % (m, s_) for s_ in ("", "s")]))
        for surf, k, hits in jobs:
            if k < 0:
                lines.append("decal bhole_%s -" % surf)
                log("flprops: decals %s -> none (disc impact class -1)" % surf)
                continue
            n, w_, h_, a_, b_, life = table[k]
            base = re.sub(r"(?i)\.xsh$", "", n).lower()
            sname = "fl_%s_dec_%s" % (level, base)
            tp = "%s/%s.tga" % (tdir, base)
            if tp not in files:
                img = next(iter(shpx.decode(L.files[n])), None) if n in L.files else None
                if not img or img.get("rgba") is None:
                    log("flprops: decal %s not decodable; %s keeps the stock hole" % (n, surf))
                    continue
                files[tp] = eaprops._tga(img)
                sh.append("%s\n{\n\tpolygonOffset\n\t{\n\t\tmap %s\n\t\tblendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA\n"
                          "\t\trgbGen vertex\n\t\talphaGen vertex\n\t}\n}\n" % (sname, tp))
            diam = max(w_, h_) * 0.5 * (a_ + b_) * SCALE
            if hits:
                # the cgame's bullet hole is 4u across (fRadius 2) before the mult, as the stock stone hole
                # [fidsmall 2026-11-30, bug-11905] "unlit": the disc's m5 star reads light grey on the dark glass (xfl2/m5_full);
                # lit by our night grid the same decal was drawn (1 fragment, BYOMARK) but invisible. An older cgame reads
                # the line and ignores the extra word (line-based parser)
                for h_ in hits:
                    lines.append("markshader %s %s %.3f %g unlit" % (h_, sname, diam / 4.0, life))
                log("flprops: decals %s -> %s (class %d, %.1f u across, by hit shader)" % (hits[0], n, k, diam))
                continue
            mult = diam / STOCK_HOLE_DIAMETER.get(surf, 4.0)
            lines.append("decal bhole_%s %s %.3f %g" % (surf, sname, mult, life))     # life: the disc decal's own [PROV]
            log("flprops: decals %s -> %s (class %d, %.1f u across)" % (surf, n, k, diam))
        if sh:
            _add_shaders(files, level, "\n".join(sh))
    else:
        log("flprops: no decal table / impact classes / footsteps on this level; the stock holes stay")

    # lights
    try:
        rk = _light_template(L, LIGHT_ROCKET)
        if rk and rk[3]:
            rad, mode, cols, ints = rk
            c = [sum(x[i] for x in cols) / len(cols) for i in range(3)]
            lines.append("entlight %s %.3f %.3f %.3f %.0f %.4f %d %s" % (
                ROCKET_STUB, c[0], c[1], c[2], rad * SCALE, LIGHT_STEP_S, mode, " ".join("%.3f" % x for x in ints)))
        bl = _light_template(L, LIGHT_BLAST)
        if bl and bl[2]:
            rad, mode, cols, ints = bl
            half = cols[:max(1, len(cols) // 2)]
            c = [sum(x[i] for x in half) / len(half) for i in range(3)]
            # [discfx 2026-12-01] 9bce1511 is spawned by the blast function 0x96fe0 itself (0x970c9), which the grenade
            # and the rocket share (one projectile class, vtable 0x138e40): the grenade's blast takes the same light
            for blast_ in ("bazookaexp_base", "grenexp_base"):
                lines.append("fxlight %s %.3f %.3f %.3f %.0f %.3f" % (blast_, c[0], c[1], c[2], rad * SCALE,
                                                                     len(cols) * LIGHT_STEP_S))
    except Exception as e:      # never fails the conversion: the stock lights stay
        log("flprops: light templates skipped (%s)" % e)

    # [discfx 2026-12-01, FIDELITY FX2] the effects the disc's game code plays itself: blasts, per-material bullet impacts,
    # the muzzle puff (flnativefx; X = flpack's world transform, set when flpfx ran)
    try:
        import flnativefx
        if flnativefx.X is not None:
            lines += flnativefx.build(L, flnativefx.X, files, level, mohaa_base, log)
    except Exception as e:      # never fails the conversion: the stock effects stay
        log("flnativefx: skipped (%s)" % e)

    name = "fx/byo/coop_fl_%s.fxmap" % level
    files[name] = ("\n".join(lines) + "\n").encode("latin-1")
    log("flprops: %s (%d lines)" % (name, len(lines) - 2))
    return name
