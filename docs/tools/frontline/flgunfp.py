"""[S27, 2026-11-30] Frontline's own first-person fire for the Hi-Standard (runs on the PLAYER's PC inside the guns converter;
output only into the player's own converted pak - nothing Frontline-derived is shipped).

The user: "the Frontline pistol should not handle like mohaas. In Frontline you don't manually cock it, the slide operates
on its own." MOHAA's silenced pistol fire (viewmodel/pistol/fire_hp.skc, 32 frames at 30 fps, firedelay 1.0) lowers the gun
out of view and racks the slide by hand. The disc's fire is emt_7_1.emt anim 8004, the variant of param 812 (flguns
STAGE_P): 7 poses at 4 ticks (60 ticks / s) = 0.47 s - the slide (rig bones Bolt -> Bolt_01 -> Bolt_02) runs back 7.8 cm
on the first pose step and home by the third, the gun kicks up to 6.9 degrees and 5 cm back and settles, no hand on the
slide. Opcodes: c804 + c80b (11 1) at tick 4 (the shot), c803 1 at tick 8 (the case out), c900 at tick 20.

Written here, from that clip:
  * the gun's own fire / fire_ads (the weapon TIKI's animation, its bone block = the base gun's): MOHAA's coop_slide moved
    back by the disc slide's travel along the barrel (the fit's 52.49 u / m), every other channel at the idle pose; the
    disc's forward overshoot of the slide (1.2 cm, a rotation-chain artefact) is clamped at rest [PROV]
  * the hands' fire (models/human/animation/viewmodel/pistol/coop_histandardfl_fire.skc): MOHAA's Hi-Standard hold pose
    (coltpose.skc) with the disc gun's own recoil (the disc Weapon bone's camera-space delta from its first pose; disc
    +y forward, +x right, +z up) put on the hand(s) holding the gun, the arms re-solved to follow (hands_skc)
  * the fire blocks of the shared body, the same commands (shot, sound, kick, flash, case) at the disc's case time
  * firedelay = the clip's length
The cgame plays the hands' clip for this gun alone (prefix histandardfl, cg_viewmodelanim.c, engine branch anim-eng);
the stock MOHAA Hi-Standard is unchanged. FIDELITY S27."""
import math
import re

import mohskel

FIRE_ANIM, PARAM = 8004, 812
TRUE = 16.0 / 0.3048            # MOHAA units per metre (flgunfit.TRUE)
CASE_TICK = 8                   # c803 1: the case leaves
VM_DIR = "models/human/animation/viewmodel/pistol"
VM_SKD = "models/player/US_Army/USarmyplyr.skd"     # the first-person skeleton every *_fps.tik uses
HANDS = "coop_histandardfl_fire.skc"
GUN_FIRE, GUN_FIRE_ADS = "coop_histandardfl_fire.skc", "coop_histandardfl_fire_ads.skc"
A = [[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]       # disc (x right, y fwd, z up) -> MOHAA (x fwd, y left, z up)


def _mm(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _tr(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def _mv(a, v):
    return [sum(a[i][k] * v[k] for k in range(3)) for i in range(3)]


def disc_fire(emt, skl):
    """-> (frame time s, [slide travel back (m)], [(R column 3x3, t (m)) gun delta in camera space], case time s)"""
    import flanim
    import flanimconv
    ci = next(c for c, _w, p in emt.anims[FIRE_ANIM]["variants"] if p == PARAM)
    info = emt.clip_info(ci)
    names = skl["names"]
    iw2, ib, ig = names.index("Weapon_02"), names.index("Bolt_02"), names.index("Weapon")
    slide, delta, ref = [], [], None
    for _t, root, ang in emt.frames(ci):
        G = flanimconv.fl_globals(skl, ang, root)
        Rw, tw = G[iw2]
        loc = _mv(_tr(Rw), [G[ib][1][k] - tw[k] for k in range(3)])     # Bolt_02 in Weapon_02's frame
        Rg, tg = G[ig]
        if ref is None:
            ref = (loc, Rg, tg)
        slide.append(max(0.0, -(loc[2] - ref[0][2])))                    # Weapon_02 +z = the muzzle way
        Rd = _mm(Rg, _tr(ref[1]))
        td = [tg[k] - _mv(Rd, ref[2])[k] for k in range(3)]
        delta.append((Rd, td))
    ft = info["frame_time"] / flanim.TICKS_PER_SECOND
    return ft, slide, delta, CASE_TICK / flanim.TICKS_PER_SECOND


def gun_skc(base_fire, ft, slide, scale_k=1.0):
    """the weapon's fire clip on its base bone block: base_fire = mohskel.read_skc of the base gun's fire (its channels
    and idle values); coop_slide pos y = the disc travel back"""
    chans = base_fire["channels"]
    f0 = base_fire["frames"][0]
    frames = []
    for s in slide:
        fr = dict(f0)
        if "coop_slide pos" in fr:
            p = f0["coop_slide pos"]
            fr["coop_slide pos"] = (p[0], p[1] + s * TRUE * scale_k, p[2], p[3])
        frames.append(fr)
    return mohskel.write_skc(ft, chans, frames)


def _rot_between(u, v):
    """column rotation taking unit u onto unit v (the shortest turn)"""
    c = sum(u[k] * v[k] for k in range(3))
    w = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    s = math.sqrt(sum(x * x for x in w))
    if s < 1e-9:
        return [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
    k = [x / s for x in w]
    K = [[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]]
    K2 = _mm(K, K)
    return [[(1.0 if i == j else 0.0) + s * K[i][j] + (1 - c) * K2[i][j] for j in range(3)] for i in range(3)]


def _unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _turn_rows(Q, G):
    """a global rows transform turned by the column rotation Q (axes only)"""
    return [_mv(Q, G[0]), _mv(Q, G[1]), _mv(Q, G[2]), list(G[3])]


def hands_skc(pose, ft, delta, bones):
    """the hands' fire: pose = mohskel.read_skc of coltpose.skc, bones = mohskel.read_skd_bones of the first-person
    skeleton. The view stays on the eyes bone, so the recoil goes into the ARMS: each hand on the gun is moved by the
    disc gun's camera-space delta (pivot = the eyes bone, view axes = the model's), the upper arm and forearm re-aimed
    by a two-bone solve that keeps the elbow on its own side; clavicles, spine and head untouched"""
    f0 = pose["frames"][0]
    G0 = mohskel.fk(bones, f0)
    eye = G0["eyes bone"][3] if "eyes bone" in G0 else [0.0, 0.0, 0.0]
    gun = G0["Bip01 R Hand"][3]
    sides = ["R"] + (["L"] if math.dist(G0["Bip01 L Hand"][3], gun) < 12.0 else [])
    frames = []
    for Rd, td in delta:
        Rm = _mm(_mm(A, Rd), _tr(A))
        tm = [x * TRUE for x in _mv(A, td)]
        fr = dict(f0)
        for sd in sides:
            ua, fa, ha = ("Bip01 %s UpperArm" % sd, "Bip01 %s Forearm" % sd, "Bip01 %s Hand" % sd)
            S, E, W = G0[ua][3], G0[fa][3], G0[ha][3]
            w2 = [eye[k] + _mv(Rm, [W[j] - eye[j] for j in range(3)])[k] + tm[k] for k in range(3)]
            la, lb = math.dist(S, E), math.dist(E, W)
            d = min(math.dist(S, w2), la + lb - 1e-3)
            ax = _unit([w2[k] - S[k] for k in range(3)])
            pole = [E[k] - S[k] for k in range(3)]                       # the old elbow's side
            pp = [pole[k] - sum(pole[j] * ax[j] for j in range(3)) * ax[k] for k in range(3)]
            pp = _unit(pp)
            x = (la * la - lb * lb + d * d) / (2 * d)
            h = math.sqrt(max(la * la - x * x, 0.0))
            e2 = [S[k] + ax[k] * x + pp[k] * h for k in range(3)]
            Qu = _rot_between(_unit([E[k] - S[k] for k in range(3)]), _unit([e2[k] - S[k] for k in range(3)]))
            Gu = _turn_rows(Qu, G0[ua])
            Gu[3] = list(S)
            fdir = _unit([W[k] - E[k] for k in range(3)])
            Qf = _rot_between(_mv(Qu, fdir), _unit([w2[k] - e2[k] for k in range(3)]))
            Gf = _turn_rows(_mm(Qf, Qu), G0[fa])
            Gf[3] = e2
            Gh = _turn_rows(Rm, G0[ha])
            Gh[3] = w2
            par = mohskel.inv(G0[[b[1] for b in bones if b[0] == ua][0]])
            fr[ua + " rot"] = mohskel.rows_to_quat(mohskel.mul(Gu, par)[:3])
            fr[fa + " rot"] = mohskel.rows_to_quat(mohskel.mul(Gf, mohskel.inv(Gu))[:3])
            fr[ha + " rot"] = mohskel.rows_to_quat(mohskel.mul(Gh, mohskel.inv(Gf))[:3])
        frames.append(fr)
    return mohskel.write_skc(ft, pose["channels"], frames)


def fire_blocks(body_text, case_s):
    """the body's `fire` and `fire_ads` animation blocks, on the disc clips, the case at the disc's time"""
    out = []
    for name, skc in (("fire_ads", GUN_FIRE_ADS), ("fire", GUN_FIRE)):
        m = re.search(r"^\t%s\s+\S+\.skc\s*\n\t\{" % name, body_text, re.M)
        if not m:
            raise ValueError("body has no %s block" % name)
        i, depth = m.end() - 1, 0
        for j in range(i, len(body_text)):
            if body_text[j] == "{":
                depth += 1
            elif body_text[j] == "}":
                depth -= 1
                if depth == 0:
                    break
        blk = body_text[m.start():j + 1]
        blk = re.sub(r"^\t%s\s+\S+\.skc" % name, "\t%s    %s" % (name, skc), blk, count=1, flags=re.M)
        blk = re.sub(r"commanddelay [0-9.]+ tagspawn tag_eject", "commanddelay %.2f tagspawn tag_eject" % case_s, blk)
        out.append(blk)
    return "\n".join(out)


def files(disc_emt, skl, vfs, body_text, gun_dir, scale_k=1.0):
    """-> ({pak path: bytes}, tik animations text to sit BEFORE the body's $include (first definition wins), firedelay)"""
    ft, slide, delta, case_s = disc_fire(disc_emt, skl)
    base_fire = mohskel.read_skc(vfs.read("models/weapons/highstandard/coop_histandard_fire.skc"))
    pose = mohskel.read_skc(vfs.read(VM_DIR + "/coltpose.skc"))
    out = {"%s/%s" % (gun_dir, GUN_FIRE): gun_skc(base_fire, ft, slide, scale_k),
           "%s/%s" % (gun_dir, GUN_FIRE_ADS): gun_skc(base_fire, ft, slide, scale_k),
           "%s/%s" % (VM_DIR, HANDS): hands_skc(pose, ft, delta, mohskel.read_skd_bones(vfs.read(VM_SKD)))}
    delay = round(ft * (len(slide)), 3)
    return out, fire_blocks(body_text, case_s), delay, {"slide_max_u": round(max(slide) * TRUE * scale_k, 2),
                                                         "frames": len(slide), "ft": ft, "firedelay": delay}


def patch(key, files_, info, guns, vfs, stub="silencedpistol_fl", body="silencedpistol"):
    """flguns.build_files hook for the Hi-Standard: add the disc fire clips to the converted files and put the fire
    blocks (before the body's $include: the first definition wins) and the clip-length firedelay (an init block after
    it: the later firedelay wins) into its tik. Never raises: on any failure the stock body's fire stays."""
    import flanim
    import flchar
    import flguns
    try:
        emt = flanim.Emt(guns.files["emt_%s.emt" % flguns.LEVEL])
        dmf = flguns.DMF[key[3:]]
        skl = flchar.read_skl(guns.files[dmf.split("_weapon")[0] + "_weapon.skl"])
        btxt = vfs.read("models/weapons/byo/body/%s.txt" % body).decode("latin-1")
        out, blocks, delay, rep = files(emt, skl, vfs, btxt, "models/weapons/highstandard", info.get("scale_k", 1.0))
        tp = "models/weapons/byo/%s.tik" % stub
        tik = files_[tp].decode("latin-1")
        inc = "$include models/weapons/byo/body/%s.txt" % body
        if inc not in tik:
            raise ValueError("no body include in " + tp)
        pre = ("// [S27] Frontline's own fire (flgunfp.py): the slide cycles by itself, no hand on it\n"
               "animations\n{\n\t$path models/weapons/highstandard\n%s\n}\n" % blocks)
        post = ("// [S27] the disc fire clip's length\ninit\n{\n\tserver\n\t{\n"
                "\t\tsp firedelay %.3f\n\t\tdm firedelay %.3f\n\t\trealism firedelay %.3f\n\t}\n}\n" % (delay, delay, delay))
        files_[tp] = tik.replace(inc, pre + inc + "\n" + post).encode("latin-1")
        files_.update(out)
        info["fp_fire"] = rep
    except Exception as e:          # the conversion goes on with the stock fire
        info["fp_fire"] = "skipped: %s" % e
    return files_, info
