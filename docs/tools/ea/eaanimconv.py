#!/usr/bin/env python3
"""European Assault clips -> MOHAA .skc for the converted disc characters. Our own code, stdlib only; runs on the
PLAYER's PC inside the converter, output only into the player's own converted pak.

Retargeting (2026-11-15): eachar.repose() carries each EA bone group ('piece') from the EA bind pose onto the stock
standing pose P by a rotation R (and the skin's offsets are expressed in the stock bones' frames in P). An EA clip
moves an EA joint by D(t) = G(t) G(bind)^-1. The stock bone that carries that joint's vertices therefore has to turn
by D'(t) R^-1 (D' = D in MOHAA's axes) from its P frame (undo the re-pose, then the clip's own turn, so a limb points
where the clip points it - R D' R^-1 turned the A-posed arms by the re-pose too): its rows at t are that rotation
applied to its P rows.
From those global frames the channels are written the way the engine reads them (mohskel: row-vector, local =
global * parent^-1; the legs as their foot IK target in model space). Positions come from the stock skeleton's
own lengths; only the pelvis moves by the EA pelvis' own translation (root motion), in the skin's scale.
"""
import math
import os
import re

import eaanim
import eachar
import mohskel

# stock bone <- the EA joint whose motion it carries (the 'primary' joint of eachar's piece)
PRIMARY = {"Bip01 Pelvis": "JO_pelvis", "Bip01 Spine": "JO_lumbar1", "Bip01 Spine1": "JO_lumbar2",
           "Bip01 Spine2": "JO_thoracic", "Bip01 Neck": "JO_neck", "Bip01 Head": "JO_head"}
for _s in "LR":
    PRIMARY.update({"Bip01 %s Clavicle" % _s: "JO_clavicleScapula_" + _s, "Bip01 %s UpperArm" % _s: "JO_shoulder_" + _s,
                    "Bip01 %s Forearm" % _s: "JO_elbow_" + _s, "Bip01 %s Hand" % _s: "JO_wrist_" + _s,
                    "Bip01 %s Thigh" % _s: "JO_hip_" + _s, "Bip01 %s Calf" % _s: "JO_knee_" + _s,
                    "Bip01 %s Foot" % _s: "JO_ankle_" + _s, "Bip01 %s Toe0" % _s: "JO_ball_" + _s})

C3 = [[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]      # EA model axes -> MOHAA's ((x, y, z) -> (y, -x, z))
# [gunfix 2026-12-06] every converted clip writes tag_weapon_right from the EA object joint (convert_clip; EA FIDELITY
# C338). EA_GUNTAG=0 = no tag channel (the v1.10.101 clips: the gun took another slot's grip or the identity)
GUN_TAG = os.environ.get("EA_GUNTAG", "1") != "0"
# the stock rifle hold (pak0 weapon_rifle; frontline/flanimconv.TAG_HOLD "rifle"): (pos, quat) against the hand
GUN_HOLD_R = ((10.5207, 2.6147, 1.5787), (0.979, 0.127, 0.155, -0.03))
GUN_HOLD_L = ((10.487, 2.751, -1.567), (-0.02, -0.153, -0.127, 0.98))
GUN_TAG_FAR = 8.0       # model units from the stock grip: farther = the original's gun is not in the right hand
# [tagqa 2026-12-06] both weapon tags follow the joint when the original's gun is in EITHER hand (EA FIDELITY C339);
# EA_GUNLEFT=0 = the gunfix clips (right tag on the stock grip whenever the joint leaves the right hand, left tag stock)
GUN_LEFT = os.environ.get("EA_GUNLEFT", "1") != "0"
GUN_TAG_NEAR_L = 30.0   # model units from the left hand's origin: nearer = the original's gun is in the left hand


def _mm(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _tr(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def _mv(a, v):
    return [sum(a[i][k] * v[k] for k in range(3)) for i in range(3)]


def _cols(axes):
    """EA bind axes (3 model-space vectors) as a column-vector rotation matrix"""
    return [[axes[j][i] for j in range(3)] for i in range(3)]


def ea_globals(skel, sample):
    """[(rotation (column-vector 3x3), position)] per EA bone for one sampled frame {joint hash: (q, t)}"""
    G = [None] * len(skel)
    for i, b in enumerate(skel):
        p = b["parent"]
        if b["hash"] in sample:
            q, t = sample[b["hash"]]
            Rl, tl = eaanim.qmat(q), list(t)
        elif p >= 0:
            Rp, Rb = _cols(skel[p]["axes"]), _cols(b["axes"])
            Rl = _mm(_tr(Rp), Rb)
            tl = _mv(_tr(Rp), [b["pos"][k] - skel[p]["pos"][k] for k in range(3)])
        else:
            Rl, tl = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]], list(b["pos"])
        if p < 0:
            G[i] = (Rl, tl)
        else:
            Rp, tp = G[p]
            G[i] = (_mm(Rp, Rl), [tp[k] + _mv(Rp, tl)[k] for k in range(3)])
    return G


def clip_heading(bank, clip, skel, t):
    """the clip's body heading at t (degrees, + = turned left): the hip axis, right hip -> left hip"""
    byname = {b["name"]: i for i, b in enumerate(skel)}
    G = ea_globals(skel, bank.sample(clip, min(clip["duration"], t)))
    a, b = G[byname["JO_hip_L"]][1], G[byname["JO_hip_R"]][1]
    return math.degrees(math.atan2(a[1] - b[1], a[0] - b[0]))


# [sofix 2026-12-24] the stock arms are shorter than the original's while the clips carry its joint TURNS: with the gun held
# exactly in one hand the other one stood 8.7 cm (median of 76 two-hand clips, up to 11.9) short of its place on the gun.
# Both arms are bent, half the way each, until hand to hand is the original's own vector (mohskel.two_hands; the Frontline
# clips the same, flanimconv.arm_ik). Weight 1 while the gun joint is within 20 cm of the right wrist and the left one within
# 16 cm of the barrel's line, 0 from 30 / 26 cm on (one-handed poses, a throw, a put-down). EA_ARMIK=0: the old arms
ARM_IK = os.environ.get("EA_ARMIK", "1") != "0"


def _two_hands(G, byname, Rz, bmap, rows, glob):
    Ro, po = G[byname["JO_object_R"]]
    pr, pl = G[byname["JO_wrist_R"]][1], G[byname["JO_wrist_L"]][1]
    bar = [Ro[k][1] for k in range(3)]
    d = [pl[k] - po[k] for k in range(3)]
    t = sum(d[k] * bar[k] for k in range(3))
    off = 100.0 * math.dist(d, [t * x for x in bar])
    held = 100.0 * math.dist(po, pr)
    w = max(0.0, min(1.0, (26.0 - off) / 10.0)) * max(0.0, min(1.0, (30.0 - held) / 10.0))
    if w > 0.0:
        mohskel.two_hands(rows, glob, bmap, _mv(Rz, _mv(C3, [(pr[k] - pl[k]) * 100.0 for k in range(3)])), w)


def convert_clip(bank, clip, skel, bones, fps=30.0, root_motion=True, yaw=0.0, fwd=0.0, lat=0.0, objtag=None,
                 unturn=False, yaw_end=None):
    """MOHAA .skc bytes of one EA clip for the stock human skeleton (bones = mohskel.read_skd_bones of the stock skd);
    yaw (degrees, about the model origin) turns the whole clip - the gunner clips are turned so the gun hands point
    straight ahead, since the engine yaws a gunner with his turret (actor_machinegunner.cpp ThinkHoldGun_TurretGun).
    objtag: an EA object joint (JO_object_R) whose frame the clip writes onto tag_weapon_right, so a prop attached to
    that tag sits where the original's held object does (see ICS_PROP).
    unturn: a turn-in-place clip for the engine's own turn (coop_mod/eatactic.scr TURNS): the clip's net turn comes out
    at an even rate (the engine turns the actor at that rate over the clip, so the body follows the original's own
    turn profile and ends square on the entity: no pop), and its pelvis drift over the ground comes out the same way"""
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    Rz = [[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]]
    turn = 0.0
    if unturn:
        h0 = clip_heading(bank, clip, skel, 0.0)
        turn = (clip_heading(bank, clip, skel, clip["duration"]) - h0 + 540.0) % 360.0 - 180.0
        if abs(abs(turn) - 180.0) < 2.0:      # a half turn reads +-180: take the way the clip goes through
            turn = math.copysign(180.0, (clip_heading(bank, clip, skel, clip["duration"] * 0.5) - h0 + 540.0) % 360.0 - 180.0)
    J = {nm: (p, eachar._axes(*a)) for nm, (p, a) in eachar.POSE.items()}
    T, s = eachar.repose(skel, J)
    byname = {b["name"]: i for i, b in enumerate(skel)}
    bind = [(_cols(b["axes"]), list(b["pos"])) for b in skel]
    bmap = {b[0]: b for b in bones}
    nf = max(1, int(round(clip["duration"] * fps)) + 1)
    pel = byname["JO_pelvis"]
    p0 = bind[pel][1]
    frames = []
    pend = None
    if unturn:
        Ge = ea_globals(skel, bank.sample(clip, clip["duration"]))
        pend = [Ge[pel][1][k] - p0[k] for k in range(3)]
    for f in range(nf):
        G = ea_globals(skel, bank.sample(clip, min(clip["duration"], f / fps)))
        if unturn:
            k_ = min(1.0, f / float(nf - 1)) if nf > 1 else 1.0
            a_ = math.radians(yaw - turn * k_)
            Rz = [[math.cos(a_), -math.sin(a_), 0.0], [math.sin(a_), math.cos(a_), 0.0], [0.0, 0.0, 1.0]]
        elif yaw_end is not None:
            # [ealoco] the turn taken out at an even rate (as unturn) but by a given angle, and NO pelvis drift removed:
            # the caller moves the travel into the frame deltas (_loco_moves)
            k_ = min(1.0, f / float(nf - 1)) if nf > 1 else 1.0
            a_ = math.radians(yaw + (yaw_end - yaw) * k_)
            Rz = [[math.cos(a_), -math.sin(a_), 0.0], [math.sin(a_), math.cos(a_), 0.0], [0.0, 0.0, 1.0]]
        rows = {}
        for m, e in PRIMARY.items():
            if e not in byname or m not in J:
                continue
            i = byname[e]
            D = _mm(G[i][0], _tr(bind[i][0]))                 # EA delta from bind (column-vector)
            Dm = _mm(_mm(C3, D), _tr(C3))
            R = T[i][2] if i in T else [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
            Q = _mm(Dm, _tr(R))                               # back to the EA bind direction, then the clip's turn
            rows[m] = [_mv(Rz, _mv(Q, ax)) for ax in J[m][1]]   # the P rows turned by Q (and the clip's yaw)
        ch = {}
        # pelvis: Bip01 carries its origin, Pelvis its rows
        dp = [G[pel][1][k] - p0[k] for k in range(3)] if root_motion else [0.0, 0.0, 0.0]
        if pend is not None:
            dp = [dp[0] - pend[0] * k_, dp[1] - pend[1] * k_, dp[2]]
        dpm = [dp[1] * 100.0 * s, -dp[0] * 100.0 * s, dp[2] * 100.0 * s]
        porg = _mv(Rz, [J["Bip01 Pelvis"][0][k] + dpm[k] for k in range(3)])
        porg[0] += fwd                                  # after the turn: along the actor's forward (+X), model units
        porg[1] += lat                                  # and to his left (+Y)
        ch["Bip01 pos"] = (porg[0], porg[1], porg[2], 0.0)
        ch["Bip01 rot"] = (0.0, 0.0, 0.0, 1.0)
        ch["Bip01 Pelvis pos"] = (0.0, 0.0, 0.0, 0.0)
        ch["Bip01 Pelvis rot"] = mohskel.rows_to_quat(rows["Bip01 Pelvis"])
        glob = {"Bip01": [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0], porg],
                "Bip01 Pelvis": rows["Bip01 Pelvis"] + [porg]}
        if ARM_IK and not objtag and all(q in byname for q in ("JO_object_R", "JO_wrist_R", "JO_wrist_L")):
            _two_hands(G, byname, Rz, bmap, rows, glob)
        # rotation bones down the hierarchy (file order: parents first)
        for nm, par, jt, v in bones:
            if nm in glob or par not in glob:
                continue
            P = glob[par]
            if jt == 0 and nm in rows:
                loc = _mm(rows[nm], _tr(P[:3]))                # local = global * parent^-1 (rows)
                ch[nm + " rot"] = mohskel.rows_to_quat(loc)
                glob[nm] = mohskel.mul(mohskel.quat_to_rows(ch[nm + " rot"]) + [list(v[0:3])], P)
            elif jt == 1 and nm in J and par in J:
                # a carried tag (eyes, weapon tags): its P frame relative to its parent, unchanged
                Jl = mohskel.mul([list(r) for r in J[nm][1]] + [list(J[nm][0])],
                                 mohskel.inv([list(r) for r in J[par][1]] + [list(J[par][0])]))
                ch[nm + " rot"] = mohskel.rows_to_quat(Jl[:3])
                ch[nm + " pos"] = tuple(Jl[3]) + (0.0,)
                glob[nm] = mohskel.mul(Jl, P)
            elif jt == 2:      # thigh (IK shoulder): solve the leg forward, the foot target is its result
                side = nm.split(" ")[1]
                th, ca, fo = nm, "Bip01 %s Calf" % side, "Bip01 %s Foot" % side
                off = v[4:7]
                o = [P[3][j] + off[0] * P[0][j] + off[1] * P[1][j] + off[2] * P[2][j] for j in range(3)]
                up, lo = bmap[ca][3][0], bmap[fo][3][0]
                knee = [o[j] + rows[th][0][j] * up for j in range(3)]
                ank = [knee[j] + rows[ca][0][j] * lo for j in range(3)]
                ch[fo + " pos"] = (ank[0], ank[1], ank[2], 0.0)
                ch[fo + " rot"] = mohskel.rows_to_quat(rows[fo])
                glob[th] = rows[th] + [o]
                glob[ca] = rows[ca] + [knee]
                glob[fo] = rows[fo] + [ank]
        for side in "LR":
            fo, toe = "Bip01 %s Foot" % side, "Bip01 %s Toe0" % side
            if fo in glob and toe in rows:
                ch[toe + " rot"] = mohskel.rows_to_quat(_mm(rows[toe], _tr(glob[fo][:3])))
        if objtag and objtag in byname and "Bip01 R Hand" in glob:
            # the held object: the EA object joint's axes (MOHAA axes, the clip's yaw) as the tag's rows, at the stock
            # hand plus the joint's own offset from the EA wrist (the hand piece is rigid: 100 x s model units / m)
            Ro, po = G[byname[objtag]]
            pw = G[byname["JO_wrist_R"]][1]
            trow = [_mv(Rz, _mv(C3, [Ro[k][c] for k in range(3)])) for c in range(3)]
            off = _mv(Rz, _mv(C3, [(po[k] - pw[k]) * 100.0 * s for k in range(3)]))
            hand = glob["Bip01 R Hand"]
            Tl = mohskel.mul(trow + [[hand[3][k] + off[k] for k in range(3)]], mohskel.inv(hand))
            ch["tag_weapon_right rot"] = mohskel.rows_to_quat(Tl[:3])
            ch["tag_weapon_right pos"] = tuple(Tl[3]) + (0.0,)
        elif GUN_TAG and "JO_object_R" in byname and "Bip01 R Hand" in glob:
            # [gunfix 2026-12-06, user "these ai in dying light hold their guns upside down"] the soldier's own gun
            # goes where the original holds it: on the EA object joint, as the disc attaches its NPC weapons there
            # unturned (eachar.HELD). Without the channel no clip set tag_weapon_right: the engine took it from
            # whatever other slot carried it (a stock clip's grip against the disc-posed hand) or, with none, the
            # identity - the gun along the fingers, hanging, rolled or upside down (skeletorbones GetSlerpValue).
            # The NPC meshes (NpcWpn_PPSH / mp40 / gewehr) lie barrel +y, top +z, the grip at the joint. A MOHAA gun
            # on its tag: +x muzzle, +z DOWN (the Frontline converter's recipe, flanimconv.disc_gun_rot / FL AN8), so
            # the tag's rows are the joint's +y / +x / -z. EA FIDELITY C338
            Ro, po = G[byname["JO_object_R"]]
            pw = G[byname["JO_wrist_R"]][1]
            ax = [_mv(Rz, _mv(C3, [Ro[k][c] for k in range(3)])) for c in range(3)]
            trow = [ax[1], ax[0], [-v for v in ax[2]]]
            off = _mv(Rz, _mv(C3, [(po[k] - pw[k]) * 100.0 * s for k in range(3)]))
            hand = glob["Bip01 R Hand"]
            Tl = mohskel.mul(trow + [[hand[3][k] + off[k] for k in range(3)]], mohskel.inv(hand))
            # checked on the 1_11 bank: on a held pose the joint lands 0.5-2u from the stock rifle grip with the
            # stock turn give or take ~10 deg. Where the original's gun leaves the right hand (the joint 15-300u off:
            # a throw, a hand swap, a scene's put-down) the gun stays on the stock grip, as the Frontline clips
            # (flanimconv.TAG_HOLD) - a MOHAA actor's gun never leaves its tag
            # [tagqa 2026-12-06] the joint in the LEFT hand's frame: the original moves its gun to the left hand on 93
            # of the bank's clips (SMG reloads 70250ac8 / c6742c45 / 0f4e75f5 / 4a6d6b5d: the joint rides 19-24u off
            # the left hand, rigid, while the right hand fetches the magazine; the left-side wall / corner fire
            # 4141f9d4 / e93cee74 / c4eb6f81 is shot left-handed; grenade pullouts / transfers). EA FIDELITY C339
            hl = glob.get("Bip01 L Hand")
            Tll = mohskel.mul(trow + [[hand[3][k] + off[k] for k in range(3)]], mohskel.inv(hl)) if hl else None
            near_r = sum((Tl[3][k] - GUN_HOLD_R[0][k]) ** 2 for k in range(3)) <= GUN_TAG_FAR ** 2
            near_l = GUN_LEFT and Tll is not None and sum(v * v for v in Tll[3]) <= GUN_TAG_NEAR_L ** 2
            if not (near_r or near_l):
                ch["tag_weapon_right rot"], ch["tag_weapon_right pos"] = GUN_HOLD_R[1], GUN_HOLD_R[0] + (0.0,)
            else:
                # near_l alone: the gun stays on the right-hand tag but sits where the original's left hand holds it
                # (before: on the stock right grip - it travelled with the reloading right hand, or the left-side
                # corner fire was shot from the wrong shoulder)
                ch["tag_weapon_right rot"] = mohskel.rows_to_quat(Tl[:3])
                ch["tag_weapon_right pos"] = tuple(Tl[3]) + (0.0,)
            if "tag_weapon_left" in bmap:
                if GUN_LEFT and Tll is not None and (near_r or near_l):
                    # [tagqa] the off-hand tag carries the original's gun too: every clip whose block puts the gun in
                    # the off hand (the stock rifle reload's 'attachtohand offhand' on kar98_reload / crl_rifle /
                    # srl_rifle2 / srl_inj, grenade_pullout, the cover throws) showed it on the stock LEFT hold - on
                    # the rifle reloads 6-58u from the original, which keeps the rifle in the RIGHT hand throughout
                    ch["tag_weapon_left rot"] = mohskel.rows_to_quat(Tll[:3])
                    ch["tag_weapon_left pos"] = tuple(Tll[3]) + (0.0,)
                else:
                    # the joint in neither hand (a scene put-down, a clip with no gun): the stock hold, as Frontline
                    ch["tag_weapon_left rot"], ch["tag_weapon_left pos"] = GUN_HOLD_L[1], GUN_HOLD_L[0] + (0.0,)
        ch["ORIGIN pos"], ch["ORIGIN rot"] = (0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.7071068, 0.7071068)
        frames.append(ch)
    chans = sorted(frames[0], key=lambda c: [b[0] for b in bones].index(c.rsplit(" ", 1)[0])
                   if c.rsplit(" ", 1)[0] in [b[0] for b in bones] else 999)
    return mohskel.write_skc(1.0 / fps, chans, frames), frames


def convert_loco(bank, clip, skel, bones, target_speed, fps=30.0, tik_scale=0.52, yaw=0.0):
    """a locomotion LOOP for the actor: the clip's travel over one cycle comes out of the body channels (Bip01 pos and
    the model-space foot IK targets) and goes into the frame deltas, as the stock walk/run files carry it, so the
    engine moves the actor. The cycle is time-scaled so the actor keeps MOHAA's own speed (target_speed, world u/s,
    read from the stock clip the alias replaces): the feet stay planted, the cadence changes instead.
    Returns (skc bytes, info {ea_speed, target, rate})"""
    _, frames = convert_clip(bank, clip, skel, bones, fps=fps, root_motion=True, yaw=yaw)
    if len(frames) < 3:
        return None, None
    p0, p1 = frames[0]["Bip01 pos"], frames[-1]["Bip01 pos"]
    tr = (p1[0] - p0[0], p1[1] - p0[1])                  # model units over the whole clip (= one cycle)
    frames = frames[:-1]                                  # the last sample is the first pose one cycle on
    nf = len(frames)
    out = []
    for f, ch in enumerate(frames):
        k = f / float(nf)
        c2 = dict(ch)
        for name, v in ch.items():
            if name == "Bip01 pos" or (name.endswith(" Foot pos")):
                c2[name] = (v[0] - tr[0] * k, v[1] - tr[1] * k, v[2], v[3])
        out.append(c2)
    dur = clip["duration"]
    ea_speed = math.hypot(*tr) * tik_scale / dur if dur > 0 else 0.0
    rate = ea_speed / target_speed if target_speed > 1e-3 and ea_speed > 1e-3 else 1.0
    ft = (dur / nf) * rate                                # slower playback when the original moves faster
    deltas = [(tr[0] / nf, tr[1] / nf, 0.0)] * nf
    chans = list(out[0].keys())
    order = [b[0] for b in bones]
    chans.sort(key=lambda c: order.index(c.rsplit(" ", 1)[0]) if c.rsplit(" ", 1)[0] in order else 999)
    skc = mohskel.write_skc(ft, chans, out, flags=0x20, deltas=deltas)
    return skc, {"ea_speed": ea_speed, "target": target_speed, "rate": rate, "cycle": nf * ft}


# ---- the clip sets the converter writes (1_11's own clip names are hashes; these are read from its state graphs) ----
# MG gunner (state graph 'MMG'): an 11-point traverse / elevation grid per state; the grid points are named by the
# clip's own aim (hands' yaw in degrees right / left of the chest's forward, hands' height in cm): r<deg>_z<cm>
MMG_GRID = {
    "idle": ("46d13d0f 67203735 51f46f11 9d382f04 98a35c90 6a189054 9bb576e4 4e953bf4 573c7193 d76d4239 b27037e7", True),
    "aim": ("20eec3c6 85fe72df 11c9ba32 3f1f63a3 4b0d3c70 aca888b7 a270753e ecb27753 1f2c6094 35b307d3 f24de2c4", True),
    "fire": ("74933e1a 07d0c0de 7bd00209 8361c23c acd05c0d 958e4d39 a556acdf b99e9086 4ad27270 e4812e32 86831a5b", True),
    "hit": ("dfe9bcc3 f56b812f ac04dddd 0f17512d b40a4375 d4e07cfa dcba45dd 151cc681 4526f423 4f80852b", False),
}
MMG_CENTRE = "51f46f11"     # l9_z124: the idle point that needs the least turn; the one-shots (enter, exit, deaths) take its yaw
# the engine seats a gunner 62.4u flat behind and 71.8u under the gun pivot (stock seat; dbx test 27 measured 62-64).
# Offsets here are in MODEL units: the character tiks scale 0.52 (eachar), so world / 0.52
MMG_FWD = 0.0
# Where the MG42's grip really is: the stock gunner (MG42_stand_idle_a, FK, x0.52) holds it 22.7u ahead, 8.6u to his
# RIGHT and 68.7u up from his origin at the stock seat 62.4 back / 71.8 down, i.e. 39.7 behind, 8.6 right of and 3.1 below
# the pivot. Our centre cell has its hands 23.0 ahead and 68.9 up on the centreline: on the STOCK seat it only needs the
# 8.6u to the right (an earlier "13u behind the pivot" grip estimate led to the 27u shift and to turretseat 36 74: wrong)
MMG_SIDE = -8.6 / 0.52
# the disc's own MG42 on its pintle pole (eaprops, user's "pole" pick 2026-11-15): its grip is 8.8 behind, 2.3 right and
# 1.8 under the pivot; seated with turretseat 31.8 70.7 the ea_mmgp_* set holds the hands 2.3u right
MMG_SIDE_POLE = -2.3 / 0.52
MMG_CROUCH = 0x327c561f      # NONCOVER_CROUCH_IDLE aim loop (graph 9930d76b): the crouched gunner at a low gun
# [eafull r7 2026-12-06] enter / exit by MMG.aso's (02bea96a) own state names (eagraph.state_clips: ENTER = 647c2159, EXIT =
# 58f52873; MMGTower.aso ae13bfa3 the same two) - they were swapped here (unplayed until C331): 647c2159 brings the gunner
# 0.58 m in onto the grip pose of the idle grid, 58f52873 takes him back out. EA FIDELITY C331
MMG_ONE = {"enter": "647c2159", "exit": "58f52873", "death": "7a12045e", "death_explosion": "573a6031"}
# [ea100 2026-12-04] the tower gunner's own death (MMGTower.aso ae13bfa3, DEATH_REACT and DEATH_REACT_EXPLOSION both
# play 8c579fcd): the MMG points whose definition is MountedMachineGun_MG42Tower.xdd (level.ea_mg_tower, the church
# loft and both railgun decks). FIDELITY C135. EA_MMGTOWER=0 = not written
MMG_TOWER_DEATH = "8c579fcd"
# [trace101 2026-12-04] the tower death cut at the real floor (FIDELITY C138): the clip drops the pelvis 286u (7 m) and
# the original's ragdoll takes over; our loft / decks stand 3-4 m up, so the full clip buries him. death_tower_h<H> = the
# clip to the frame the pelvis reaches a floor H under his feet, then TOWER_SETTLE frames in which it lies on that floor
# and the legs (the clip holds them 60 cm over the pelvis: a jackknife) come down in line with the body (his own
# standing legs at frame 0, turned with the pelvis). maps/coop_ea_1_11.scr::ea_mmg_killed traces the floor and picks one.
TOWER_DROPS = (96, 128, 160, 192, 224, 256)
TOWER_SETTLE = 8
TOWER_LIE = 8.0             # pelvis over the floor when lying (world units)
TOWER_SCALE = 0.52          # clip units -> world (DEATH_TRAVEL)


def tower_landings(frs, lie=None, fps=30.0):
    """(H, frames) for each TOWER_DROPS floor the clip passes; frames = convert_clip frames (dicts of channels).
    lie: the last frame of the MMG death (a man lying on the ground): his arms' local rotations are the settle's arms
    (the fall holds them stretched over his head, which on the ground reads as hands in the air)"""
    def _nl(a, b_, t):
        if sum(a[i] * b_[i] for i in range(4)) < 0:
            b_ = [-x for x in b_]
        q = [a[i] + (b_[i] - a[i]) * t for i in range(4)]
        n = math.sqrt(sum(x * x for x in q)) or 1.0
        return tuple(x / n for x in q)
    r0 = mohskel.quat_to_rows(frs[0]["Bip01 Pelvis rot"])
    p0 = frs[0]["Bip01 pos"]
    out = []
    for H in TOWER_DROPS:
        zl = (TOWER_LIE - H) / TOWER_SCALE
        k = next((i for i, f in enumerate(frs) if f["Bip01 pos"][2] <= zl), None)
        if k is None or k < 2:
            continue
        last = dict(frs[k])
        pk = list(last["Bip01 pos"])
        pk[2] = zl
        last["Bip01 pos"] = tuple(pk)
        rk = mohskel.quat_to_rows(last["Bip01 Pelvis rot"])
        tgt = {}
        for sd in "LR":
            fo = "Bip01 %s Foot" % sd
            if fo + " pos" not in frs[0]:
                continue
            d = [frs[0][fo + " pos"][j] - p0[j] for j in range(3)]
            loc = [sum(d[j] * r0[i][j] for j in range(3)) for i in range(3)]
            gp = [pk[j] + sum(loc[i] * rk[i][j] for i in range(3)) for j in range(3)]
            fz = -H / TOWER_SCALE                                         # the floor, clip units
            gp[2] = min(max(gp[2], fz + 3.0 / TOWER_SCALE), fz + 6.0 / TOWER_SCALE)   # the heels on the floor
            f0 = mohskel.quat_to_rows(frs[0][fo + " rot"])
            fl = [[sum(f0[a][j] * r0[i][j] for j in range(3)) for i in range(3)] for a in range(3)]
            gr = [[sum(fl[a][i] * rk[i][j] for i in range(3)) for j in range(3)] for a in range(3)]
            tgt[fo] = (tuple(gp) + (0.0,), mohskel.rows_to_quat(gr))
        fr = [dict(f) for f in frs[:k]] + [last]
        for n in range(1, TOWER_SETTLE + 1):
            t = n / float(TOWER_SETTLE)
            t = t * t * (3.0 - 2.0 * t)
            f = dict(last)
            for fo, (gp, gq) in tgt.items():
                a = last[fo + " pos"]
                f[fo + " pos"] = tuple(a[j] + (gp[j] - a[j]) * t for j in range(3)) + (0.0,)
                f[fo + " rot"] = _nl(last[fo + " rot"], gq, t)
            if lie:
                for ch in lie:
                    if ch.endswith(" rot") and any(w in ch for w in ("Clavicle", "UpperArm", "Forearm", "Hand")) and ch in last:
                        f[ch] = _nl(last[ch], lie[ch], t)
            fr.append(f)
        out.append((H, fr))
    return out
# ambient / scripted scenes, by the rig the level's ICS points name (level.ea_ps_rig / ea_sc_rig): the clips of that
# rig's state graph that have length (single-frame state poses left out), longest first. Alias ea_ics_<rig>_<n>.
# Each clip's root is the rig point on the floor, facing the point's yaw: the clip already carries the original's own
# root turn (ExplainsPlan and PolishingWeapon play turned 180, TyingBootLaces 80, GuardIdling 90) and seat heights
# (PolishingWeapon's pelvis 43 cm, TyingBootLaces' 51 cm over the root: the bench must be there).
# scene rigs whose clip carries the original's held object on tag_weapon_right (eachar.held_props converts the
# object; the scene attaches it to that tag at offset 0 / angles 0 and hides the actor's own weapon). ExplainsPlan: the
# leader's PPSh (his spawn point's NpcWpn_PPSH, mesh NpcWpn_PPSH_Art_0) on JO_object_R - two grips, before and after
# he stands at 11.7 s
ICS_PROP = {"explainsplan": "JO_object_R"}
# scene clips whose root facing does not come out as the original shows it: a turn (degrees, counter-clockwise from
# above) applied to the whole clip. Filled from emulator frames only (ref_xemu leader_facing).
# ExplainsPlan: the clip's character_root is turned 180 and its body came out facing the point's yaw + 180 (east,
# into the cellar wall: user 2026-11-22 "body faces the wrong way"); the original's leader faces NORTH through the
# speech (leader_00..06, leader_retry_centre_down at ~17 s: profile facing north from an east-looking camera; he
# stands on ICS_03 - two retry cameras triangulate him 0.35 m from it). +90 brings the body to north
ICS_TURN = {"explainsplan": 90.0}
# An ACTOR does not take the clip's tag_weapon_right channels (discbot v220 + server tag dumps 2026-11-17: on the
# scene actor the tag keeps the stock weapon grip against the hand whatever the clip writes, while a script_model of
# the same tik follows them): the held prop therefore rides "Bip01 R Hand" and carries the object joint's frame
# against the hand as its own clip, frame for frame with the scene clip. {scene alias: [(pos, rot) per 30 fps frame]}
# in MODEL units (eachar.held_props scales the positions by the characters' 0.52)
HELD_CLIPS = {}
# [eagaps 2026-12-01] the level's Audio.ubr events ({crc: [records]}, eadiscsfx.ubr_events), set by eapack before the
# characters are built when the disc sounds are converted (vgm + EA_DISC_SFX): a converted clip whose original
# AnimationOperation plays sound events (eagraph.clip_sounds) carries them as client frame events, and a stock reload's
# own foley (entry sound <gun>_reload_npc) is replaced by them. None = no anim sounds (EA_ANIM_SND=0 likewise)
SND_EVENTS = None
SCENES = {
    "partisanidling": "d4f7a161 0a84ccf5 982e0d67",
    "crouchedpartisanfemale": "ad30af0a 614ca96c 29619877",
    "explainsplan": "cfebf641 936dea29 db40db32",
    "partisanleadersaysgofight": "e5e54e87 23edf3ec",
    "polishingweapon": "3ae7a727 72ca963c",
    "tyingbootlaces": "fca8bb38 b4858a23",
    "callsplayer": "d933ab7c 22c28d69 428633ce 0aab02d5",
    "guardidling": "8b9bc128 c3b6f033 7a4c26b6",
    "guardatpost": "1926945c 2a1ead82 510ba547",
    "guardstopsplayer": "cfe6595e fdfda7cd 87cb6845",
}


# [eafull r3 2026-12-06] (EA FIDELITY C316) the single-frame state poses of the SCENES rigs (one 0.02 s clip is the whole
# state: amb_ics_*.aso states ENTER / ACTION / IDLE / EXIT, each one clip, nT 0). Each differs from the scene clips it
# meets by 6.5-92 deg, so it is the pose the next clip blends out of. Written held (looping) as ea_ics_<rig>_p<state>,
# yawed as the rig's clips (ICS_TURN); the map script plays the ENTER pose at a scene's start and the IDLE pose as the
# hold after the ACTION clip (level.ea_icsPose["ea_ics_<rig>|<state>"]). EA_ICSPOSE=0: none
SCENE_POSES = {
    "explainsplan": {"enter": "9650f5b6"},
    "polishingweapon": {"enter": "714152fc"},
    "guardatpost": {"enter": "b6b53b7b"},
    "tyingbootlaces": {"enter": "fc8f1015", "action": "805edbf6"},
    "partisanidling": {"action": "41797f25", "exit": "6443cd8c"},
    "partisanleadersaysgofight": {"idle": "6bc0c2f7"},
}
SCENE_POSE_OUT = {}     # level -> {"ea_ics_<rig>|<state>": alias} for the map data script (level.ea_icsPose)
# [eafull r7 2026-12-06] (EA FIDELITY C330) the rig entry / exit definitions. LEVEL_A.STR chunk types
# RuntimeRigEntryDefinitionType (crc32 of the name, 45 on 1_11) and RuntimeRigExitDefinitionType (37): TLV records (as
# eanav._tlv) of two fields, e4b5ae33 = crc32 of a state name of the rig's graph, 276d2c08 = [u32 chunk id] the rig
# definition (RuntimeRigDefinitionType, chunk id = crc32 of the rig name; its field 6452bcfe = [u32 graph id]). Nothing in
# the level references them by id: each registers itself with its rig (the rig's entry / exit tables, looked up by name
# at an arrival request, 0x2cf50). Per rig: the ICS scenes ENTER / EXIT (+ OW_ENTER on HideJumpOver01-03 and
# HidingInCover01 / 2: the stand-alert bridge cover_stand_enter_stand_TO_crouch_hide / _TO_stand_hide, then ENTER's
# single-frame hide pose - the entry for a man who arrives standing; ENTER alone fits one already in the hide), MMG /
# MMGTower ENTER / EXIT, CoverPoint COVER_STAND_ENTER_CENTER / LEFT / RIGHT / STAND + CROUCH and the four
# COVER_STAND_EXIT_* + CROUCH, Prone CROUCH-ENTRY / CROUCH-EXIT-TO-CROUCH-RUN, the base graph NONCOVER-STAND,
# GrenadeReactions GRENADE_ENTER_RUN_A / _ALERT_A / GRENADE_EXIT_ALERT_A, Melee MELEE_ENTER_AIM_A / _CLOSE_AIM_A.
# RIG_IO_OUT[level] = data-script lines: level.ea_rigIo["<ics>|<state>"] = n clips, then "#k" alias, "T#k" seconds,
# "F#k" / "L#k" the pelvis travel over the clip and "EF#k" / "EL#k" where the pelvis ends against the rig point (world
# units, forward / left; the clips are in the rig's frame). EA_RIGIO=0 = none
RIG_IO_OUT = {}


def rig_io(stream):
    """{rig definition id: {"graph": graph id, "entry": [state names], "exit": [state names]}}, in level order"""
    import struct
    import zlib
    import eanav
    t_en = zlib.crc32(b"RuntimeRigEntryDefinitionType") & 0xffffffff
    t_ex = zlib.crc32(b"RuntimeRigExitDefinitionType") & 0xffffffff
    t_rd = zlib.crc32(b"RuntimeRigDefinitionType") & 0xffffffff
    rigs, io = {}, []
    for p, cid, typ, sz in eanav.chunks(stream):
        if typ == t_rd:
            f = eanav._tlv(stream, p)
            g = f.get(0x6452bcfe, (0, b""))[1]
            rigs[cid] = struct.unpack_from("<I", g, 0)[0] if len(g) >= 4 else None
        elif typ in (t_en, t_ex):
            f = eanav._tlv(stream, p)
            if 0xe4b5ae33 in f and 0x276d2c08 in f:
                io.append(("entry" if typ == t_en else "exit", struct.unpack("<I", f[0xe4b5ae33][1][:4])[0],
                           struct.unpack_from("<I", f[0x276d2c08][1], 0)[0]))
    out = {}
    for kind, st, rd in io:
        r = out.setdefault(rd, {"graph": rigs.get(rd), "entry": [], "exit": []})
        r[kind].append(st)
    return out


# More ICS rigs (2026-11-15), each with its clips in its graph's order and the state the graph names after them
# (rig record: crc32 of the rig name, its graph id 0x50-0x94 bytes on; in these graphs a state's name FOLLOWS its
# clips). Aliases ea_ics_<rig>_<n> in this order; *IDLE states loop. 0.02 s clips are held poses.
SCENES_STATES = {
    "blockingdoor": "813863af:ACTION 41464f54:ENTER c028d7d3:EXIT 8805e6c8:IDLE",
    "kickopengate": "bab2f9da:ACTION a5fcf274:ENTER 745afc5f:EXIT 3c77cd44:IDLE",
    "speakingintomike": "046ccf4a:ACTION 70da7206:ENTER 329b6a7d:EXIT 7ab65b66:IDLE",
    "nemesisorders": "2e44b951:ACTION 3787fdfd:ENTER dddbee93:EXIT 95f6df88:IDLE",
    "placingcharge": "79bbcd75:ACTION a046fc89:ENTER ce031298:EXIT 862e2383:IDLE",
    "jumpoverwall": "be47778b:ACTION 8b54b6f2:ENTER 6813fb22:EXIT 203eca39:IDLE",
    "jumpintochurch01": "fac93a47:ACTION 0134099e:ENTER 6d657b39:EXIT 25484a22:IDLE",
    "jumpintochurch02": "74463da4:ACTION 30dc1303:ENTER ebf10997:EXIT a3dc388c:IDLE",
    "hidingincover01": "203259a9:ACTION 9aef37f5:ENTER d299a0f9:EXIT 5b396449:EXIT 87d7bf5f:IDLE 3a457e3f:IDLE 7c477b13:OW_ENTER",
    "hidingincover2": "76b5211c:ACTION ae53a1c0:ENTER 00d66990:EXIT ba780615:EXIT dfc09831:IDLE 052e963c:IDLE 9a60458d:OW_ENTER",
    "hidejumpover01": "d9629448:ACTION 73fdb969:ENTER a3b209ff:EXIT eb9f38e4:IDLE 7c477b13:OW_ENTER",
    "hidejumpover02": "57ed93ab:ACTION 4215a3f4:ENTER 25267b51:EXIT 6d0b4a4a:IDLE 7c477b13:OW_ENTER",
    "hidejumpover03": "9b479335:ACTION e462a840:ENTER ee7aa8f4:EXIT a65799ef:IDLE 7c477b13:OW_ENTER",
    "cheering01": "477b1caa:ACTION 0ee0f86e:ENTER b96dbf70:EXIT f1408e6b:IDLE",
    "cheering02": "c9f41b49:ACTION 3f08e2f3:ENTER 3ff9cdde:EXIT 77d4fcc5:IDLE",
    "cheering03": "055e1bd7:ACTION 997fe947:ENTER f4a51e7b:EXIT bc882f60:IDLE",
    "deadposeflatonground01": "6fc63309:IDLE",
    # DeathFromAbove.aso (graph 68afb9d4): the sniper on a tower - aim over cover, hide, hit and the fall (DEATH_REACT)
    "deathfromabove": "58be6869:AIM_OVER_FIRE_RELEASE 2e333b5d:AIM_OVER_FIRE_RELEASE ee885d30:AIM_OVER_FIRE_START "
                      "276ae269:AIM_OVER_IDLE 78773183:AIM_OVER_PEEK 240c8be0:AIM_STAND_IDLE 0ee947c9:DEATH_REACT "
                      "94fd1126:DEATH_REACT b5806981:DEATH_REACT 87d7bf5f:HIDE_IDLE d33345f8:HIT_REACT 8c4a6495:HIT_REACT",
}


# Live-AI locomotion (2026-11-15, user-approved): the original's walk and run cycles under the STOCK alias names in the
# disc character tiks, so every anim script (runto_*, motionblend) plays them. Needs the engine's "first definition of a
# non-random alias wins" (our animations block precedes the $include of new_generic_human.tik); without it the engine
# picks either definition. Weapon groups of the disc crews: mp40 (MP40), thompson (PPSh), rifle (Kar98k), unarmed.
# The stock clip each alias replaces sets the speed (convert_loco keeps it); its line's flags (autosteps_*) are kept.
LOCO_GROUPS = ("mp40", "thompson", "rifle", "unarmed")
LOCO = {
    "run_forward": "34691ee9",          # RUN (graph abebe588): 0.67 s cycle, the original moves ~275 u/s
    "walk_alert_forward": "997a78cf",   # WALK: 0.60 s cycle, ~176 u/s - the original's walk is a brisk patrol walk
}
# Non-lethal hit reactions (graph 9930d76b, ChooseHitReaction -> GetHitLocation; 0.2 s full-body flinches): the
# stand tree (@0df0) and the crouch tree (@1890), by the original's own hit zones (see ANIM_NOTES: zone = hit joint)
# Idles and reloads (graph 9930d76b): {stock alias: (clip, loop)}; the stock alias's event block (reload sound, the
# hand swap of the rifle reload) is copied with its frame numbers moved to the same point of our clip
STATIC = {
    # STAND IDLE (37f69f45 and the ChooseNewAimPose variants) is NOT put on <group>_aim: the stock aim_up / aim_down /
    # shoot clips blend against the stock aim pose, and the idle aliases (stand_alert01/02, bored) are 'random' groups
    "mp40_crouch_alert": ("327c561f", True), "thompson_crouch_alert": ("327c561f", True),
    "rifle_crouch_alert": ("327c561f", True),                                                   # NONCOVER_CROUCH_IDLE
    "mp40_reload": ("70250ac8", False), "thompson_reload": ("70250ac8", False),                # STAND RELOAD, SMG
    "kar98_reload": ("d427e00d", False),                                                        # STAND RELOAD, rifle
    # standing corner cover (graph 6c9b378b): STAND PEEK LEFT / RIGHT, STAND LEFT FIRE START (fire events copied and
    # moved). The right-corner shoot is left stock: the stock intro / shoot move the gun to the off hand
    "mp40_wall_peek_left": ("699c3539", False), "thompson_wall_peek_left": ("699c3539", False),
    "rifle_wall_peek_left": ("699c3539", False),
    "mp40_wall_peek_right": ("dec320dd", False), "thompson_wall_peek_right": ("dec320dd", False),
    "rifle_wall_peek_right": ("dec320dd", False),
    "mp40_wall_left_shoot": ("4141f9d4", False), "thompson_wall_left_shoot": ("4141f9d4", False),
    "rifle_wall_left_shoot": ("4141f9d4", False),
}
# [animgaps 2026-11-30] more of the fixed-fire / melee graphs, state names read by eagraph.py (no longer guessed):
# 9930d76b NONCOVER-STAND-THROW-START a68c9ccc (0.63 s: grenade out, wind-up) and -RELEASE 797b12c5 (1.20 s, the
# healthy branch of CheckHealthState(); the injured 655d342b is not used) - the original splits the throw exactly where
# MOHAA's anim/grenadethrow.scr splits pullout / throw. Toss (short range) plays the same release: the original has one
# throw. ec116c43 MELEE_RELEASE 8ba0d304 (0.83 s, the swing; MELEE_START 0.40 s is the lift) -> the <group>_butt strike
# that anim/attack.scr plays on the upper body. Weapon rearm stays stock (the release ends with the gun back up).
# Not mapped: grenade_kick / grenade_return (cf90d793 GRENADE_REACTION_*): no stock alias of that name is defined in
# human_*.tik, so the stock rig has nothing to override [PROV].
STATIC_MORE = {
    "grenade_pullout": ("a68c9ccc", False), "grenade_throw": ("797b12c5", False), "grenade_toss": ("797b12c5", False),
    "mp40_butt": ("8ba0d304", False), "thompson_butt": ("8ba0d304", False), "rifle_butt": ("8ba0d304", False),
}
# event blocks that replace the scaled stock block: the release clip's throwing wrist is fastest at frame 1 (5.5 m/s,
# coming down past the shoulder: H:/hzm_work/animgaps/tools/ea_release.py), so the grenade leaves the hand there
STATIC_EVENTS = {a: "\t{\n\t\tserver\n\t\t{\n\t\t\t1\tfire_grenade\n\t\t}\n\t}" for a in ("grenade_throw", "grenade_toss")}
# EA_LOCO_SPEED=disc: the walk / run cycles keep the original's own speed (run 275 u/s, walk 176 u/s) instead of being
# time-scaled to MOHAA's (rifle run 195 u/s = the legs at 0.71x: the cadence looks slow). [animgaps-2 2026-11-30] the
# coordinator's decision under the user's rule (disc missions match the original): "disc" is the default; the men cover
# ground ~1.4x faster than stock MOHAA soldiers (FIDELITY C74). EA_LOCO_SPEED=stock = the 0.7.33..0.7.64 output.
LOCO_SPEED = os.environ.get("EA_LOCO_SPEED", "disc")
# [animgaps-2 2026-11-30] running while aiming off the travel line (graph abebe588 RUN_AIM_LEFT 96323bfc / RUN_AIM_RIGHT
# 1e099808): the legs run straight ahead, the chest and gun turn to the side. Measured on the converted clips (the
# hands' direction about the chest, H:/hzm_work/animgaps/tools/ea_aimdir.py): RUN_AIM_FORWARD d5cb8d5e -23 deg (the gun
# sits right of the chest line), AIM_LEFT +63, AIM_RIGHT -121: the gun 86 deg left / 98 deg right of the travel line -
# the original's answer to MOHAA's strafes. Each is written turned so its gun points where AIM_FORWARD's does (the
# actor's forward) and its legs run off to the side: ea_<group>_aimrun_left = travel LEFT of the facing (= the
# original's RUN_AIM_RIGHT, turned +98), _right = travel right (RUN_AIM_LEFT, turned -86). anim/motionblend.scr blends
# one of them against <group>_run_forward by the travel angle instead of MOHAA's strafe (flag ea_aim, level.ea_anim
# "aimrun"). WALK_AIM_LEFT / RIGHT (74aabae6 / fc911912) [eafull r2] AIMWALK below (motionblend.scr blends them for a walk, FIDELITY C311).
AIMRUN = {"left": "1e099808", "right": "96323bfc"}
# [eafull 2026-12-05] (EA FIDELITY C308) RUN_VAR1-4 (graph abebe588): the run cycle's variants. The original's bank lists
# them under RUN (kind 0, RUN itself first) and every plan segment picks one: RUN 90 %, each VAR 2.5 % (DEFAULT.XBE
# GetVariant 0x5de10). Written as ea_lo_runvar1-4 at the run's own speed rule; game.dll G_CoopRunVariant (actor.cpp,
# coop_eaRunVar) swaps a disc soldier's <group>_run_forward for one by that roll. EA_RUNVAR=0 = not written
RUNVAR = ("d7cd3741", "67816306", "5ef3e7ce", "d6c8443a")
AIMRUN_REF = "d5cb8d5e"         # RUN_AIM_FORWARD: the gun direction the turned clips are matched to
AIMRUN_GROUPS = ("mp40", "thompson", "rifle")
AIMWALK = {"left": "fc911912", "right": "74aabae6"}     # [eafull r2] WALK_AIM_RIGHT / WALK_AIM_LEFT (as AIMRUN)
AIMWALK_REF = "37530c44"        # WALK_AIM_FORWARD
# [animgaps-2 2026-11-30] grenade reactions (graph cf90d793): the original's kick and throw-back are chains of short
# states, each clip starting with its pelvis back on the root (root motion = the pelvis travel; the heading carries on
# from clip to clip: 111 -> 132 -> 142 -> 111 deg). Written as ONE clip per reaction with the travel in the frame
# deltas (the engine moves the actor by them in ANIM_MODE_NORMAL, actor.cpp 4142), for anim/grenadekick.scr /
# grenadereturn.scr (flag ea_gr, level.ea_anim "gr"):
#   kick  = grenade_enter_alert_a_TO_grenade_reaction_kick ea2b2638 (a step left, 0.23 s) + GRENADE_REACTION_KICK
#           69b58f4a (wind-up, 0.13 s) + GRENADE_REACTION_KICK_RELEASE 1ec60389 (1.87 s: the right ankle is fastest,
#           12.1 m/s, at its frame 1 = the kick) -> detachgrenade there (H:/hzm_work/animgaps/tools/ea_limbs.py)
#   throw = grenade_enter_alert_a_TO_grenade_reaction_throw ef17cf05 (lunge and stoop, turning 96 deg, 0.43 s) +
#           GRENADE_REACTION_THROW f66ddad1 (pick-up and wind-up, 0.43 s; the pelvis lowest at its frame 0) +
#           GRENADE_REACTION_THROW_RELEASE 5bbae521 (1.07 s; the LEFT wrist 11.6-12 m/s from THROW frame 13 to RELEASE
#           frame 1 = the throw) -> attachgrenade at THROW 0, detachgrenade at RELEASE 1
# GRENADE_ENTER_ALERT_A / GRENADE_EXIT_ALERT_A are single-pose states (0.02 / 0.07 s); the run-entry variants
# (GRENADE_ENTER_RUN_A, 820006e7, d2d95e36) are left out: the engine stops the man 16u from the grenade before the
# reaction (actor_grenade.cpp Grenade_Acquire), so the alert entry is the one that applies.
# {alias: ([clips in order], {event: (clip index, frame in that clip)})}
GRENADE_REACT = {
    "gr_kick": (["ea2b2638", "69b58f4a", "1ec60389"], {"detachgrenade": (2, 1)}),
    "gr_throw": (["ef17cf05", "f66ddad1", "5bbae521"], {"attachgrenade": (1, 0), "detachgrenade": (2, 1)}),
}
# [eaanim101 2026-12-04] both releases go on into GRENADE_EXIT_ALERT_A (grenade_reaction_*_release_TO_grenade_exit_alert_a:
# 9e961959, 0.07 s, the stand alert pose each release ends in, 0.1u): appended as the chain's last clip. GRENADE_ENTER_ALERT_A
# (218db4a4, 0.02 s) stays out: it holds the stand aim A pose while both entries start in the alert pose (A <-> alert
# ~30u at the hands): the original blends state to state, a chained clip would pop. EA_GR_EXIT=0 = the old chains (EA FIDELITY C153)
# [eaclips102 2026-12-05] the run entry too (EA FIDELITY C167): the original enters a state at an arrival through the
# rig entry the arriving soldier's core pose fits (the arrival request 0x2cc10 / 0x2cad8 carries the entry state and its
# start pose; xemu, H:/hzm_work/eaclips102/gtrace: a cover point is entered by ENTER_STAND from the stand alert 51 and by
# ENTER_CENTER from the run 721). GRENADE_ENTER_RUN_A starts on the run (721 -> 904) and goes on by its own transitions
# (grenade_enter_run_a_TO_grenade_reaction_kick 820006e7 / _throw d2d95e36), so a man who ran to the grenade
# (Grenade_Acquire runs him there) takes the run entry: f5b85fe4 + the run transition + the same wind-up and release.
# anim/grenadekick.scr / grenadereturn.scr pick it by his speed. EA_GR_RUN=0: not written
if os.environ.get("EA_GR_RUN", "1") == "1":
    GRENADE_REACT["gr_kick_run"] = (["f5b85fe4", "820006e7", "69b58f4a", "1ec60389"], {"detachgrenade": (3, 1)})
    GRENADE_REACT["gr_throw_run"] = (["f5b85fe4", "d2d95e36", "f66ddad1", "5bbae521"], {"attachgrenade": (2, 0), "detachgrenade": (3, 1)})
if os.environ.get("EA_GR_EXIT", "1") == "1":
    for _k in GRENADE_REACT:
        GRENADE_REACT[_k][0].append("9e961959")
HITS = {
    "stand_hit_head": "579d6c72", "stand_hit_larm": "140c7011", "stand_hit_rarm": "33bfbb81",
    "stand_hit_leg": "140c7011", "stand_hit_lowertorso": "b5072b4f", "stand_hit_back": "513dbf63",
    "crouch_hit_head": "94855a6c", "crouch_hit_Larm": "896ede4b", "crouch_hit_Rarm": "f8e6559a",
    "crouch_hit_leg": "896ede4b", "crouch_hit_lowertorso": "98dae79a", "crouch_hit_back": "a8412f50",
    "crouch_hit_uppertorso01": "a8412f50", "crouch_hit_uppertorso02": "a8412f50",
}


# Ordinary soldier deaths: graph 84033c53 (HitReactions.aso). Its states pick by core pose (ChooseDeathPose), hit
# type and hit location; the named states that follow are DEATH_REACT (low/prone), DEATH_REACT_EXPLOSION (by
# GetHitDirection) and DEATH_REACT_HIT_BY_VEHICLE_BACK / _FRONT. The tree keys (which location takes which clip) are
# not decoded: the clips are named by what they do, measured on the clip (facing +Y: a fall to -Y is a hit from the
# FRONT, a fall to +X - the man's right - a hit from his LEFT). <side> = where the hit came from.
DEATHS = {
    "stand_front": "f70d21c3 8767d54c 10b50cc4 6d90c4aa 7275489a 9648062a 0f415790 17067651 b11393d6",
    "stand_back": "88878a56 e622f2a5 73462e17 600146c7 6ca1f415 36d6a6d8 c83d990b",
    "stand_left": "f060e5da d7d8153b c21f76c8",
    "stand_right": "118edbec",
    "stand_back_flung": "4b8f3976 6838e0ee",
    "crouch_front": "ff247e71 5734ad48 81199f57 138f9b31",
    "crouch_back": "0b05852a",
    "crouch_right": "6140ebd2",
    "prone": "ad7d9333 4fc34180 26e83893",
    "explosion_front": "d5bce6d2",
    "explosion_back": "6ca484ca",
    "explosion_left": "a766919c",
    "explosion_right": "2f5d3268",
    "vehicle_front": "9125c233",
    "vehicle_back": "9a258b22",
}


# [eatactic 2026-11-24] the original's cover-point and turn clips for the Dying Breath stand-in of its CoverPointTactic /
# FixedFireTactic (coop_mod/eatactic.scr, anim/ea_cover.scr; FIDELITY C70). From the cover graph 6c9b378b
# (CoverPoint.aso) and the fixed-fire graph 9930d76b (FixedFire.aso), names read off each graph's own state strings
# (graphdump + gdcollapse, H:/hzm_work/eacast/run/gd_cover_c.txt). A state with two or three clips picks by
# GetWeaponType: the first is the SMG's (its fire clip 0.33 s = a 3-4 round burst at the NPC MP40 / PPSh's 0.1 s shot
# interval), the second the rifle's (0.97 s: the shot and the bolt) [PROV: the selector's keys are not decoded].
# Aliases ea_cv_<group>_<what> for the MOHAA weapon groups the disc crews carry (eatactic: mp40 = MP40, thompson = PPSh,
# rifle = Kar98k / G 43). {what: (smg clip, rifle clip, loop)}; one clip for both = the same hash twice.
COVER = {
    "crouch_hide": ("87d7bf5f", "3a457e3f", True),          # CROUCH (low cover, ducked)
    "crouch_hide2aim": ("945c9772", "945c9772", False),     # crouch_hide_TO_crouch_aim_over
    # [animgaps-2] CROUCH-OVER-FIRE-START picks one of two by ChooseFireAnim(): f1f20d6b is a 0.02 s pose whose hips
    # face 90 deg off the rest of the over set (heading -118 vs 152 for hide2aim's end and every fire clip), aa21d88f
    # (1.0 s) sits on them - the hold the transitions and fire clips join (was f1f20d6b: a 90 deg snap each way)
    "crouch_aim": ("aa21d88f", "aa21d88f", True),           # CROUCH-OVER-FIRE-START hold (raised over the cover)
    "crouch_fire": ("955ecce3", "652fda80", False),         # CROUCH-OVER-FIRE-SINGLESHOT
    "crouch_aim2hide": ("e4ff7ccf", "e4ff7ccf", False),     # crouch_aim_over_TO_crouch_hide
    "crouch_peek": ("60e4e648", "397a6287", False),         # CROUCH-PEEK-OVER
    "crouch_hide2peek": ("9c446586", "9c446586", False),    # crouch_hide_TO_crouch_peek_over
    "crouch_peek2hide": ("691319b2", "691319b2", False),    # crouch_peek_over_TO_crouch_hide
    "crouch_reload": ("c6742c45", "8857171c", False),       # CROUCH-RELOAD
    "stand_hide": ("dfc09831", "052e963c", True),           # STAND (corner / high cover)
    "stand_hide2left": ("8443b55e", "8443b55e", False),     # stand_hide_TO_stand_aim_left
    "stand_left": ("cdf5cd51", "cdf5cd51", True),           # STAND-LEFT-FIRE-START hold
    "stand_leftfire": ("e93cee74", "c4eb6f81", False),      # STAND-LEFT-FIRE-SINGLESHOT
    "stand_left2hide": ("fdad470d", "fdad470d", False),     # stand_aim_left_TO_stand_hide
    "stand_hide2right": ("0c7816aa", "0c7816aa", False),    # stand_hide_TO_stand_aim_right
    "stand_right": ("f4fb9515", "f4fb9515", True),          # STAND-RIGHT-FIRE-START hold
    "stand_rightfire": ("0b75310a", "ef3dbfc1", False),     # STAND-RIGHT-FIRE-SINGLESHOT
    "stand_right2hide": ("8b07f10a", "8b07f10a", False),    # stand_aim_right_TO_stand_hide
    "stand_reload": ("9e630b2b", "d0403072", False),        # STAND-RELOAD
}
# [animgaps-2 2026-11-30] the corner PEEK (STAND-PEEK-LEFT / RIGHT and their transitions from / to STAND): a man at a
# corner with no line to his enemy looks round it instead of stepping out to an empty aim (anim/ea_cover.scr corner,
# level.ea_anim "cv2"). Same (smg, rifle, loop) layout; files cv2_* so an older pak (no cv2) keeps the old corner
COVER2 = {
    "stand_hide2peekleft": ("c5899a86", "c5899a86", False),     # stand_hide_TO_stand_peek_left (0.90 s)
    "stand_peekleft": ("91fb82fb", "3aa690ff", False),          # STAND-PEEK-LEFT
    "stand_peekleft2hide": ("2bafd3d7", "2bafd3d7", False),     # stand_peek_left_TO_stand_hide
    "stand_hide2peekright": ("7fd19720", "7fd19720", False),    # stand_hide_TO_stand_peek_right (0.83 s)
    "stand_peekright": ("c634e7a7", "ca8eb070", False),         # STAND-PEEK-RIGHT
    "stand_peekright2hide": ("b5bdecc2", "b5bdecc2", False),    # stand_peek_right_TO_stand_hide
}
# [animgaps-2 2026-11-30] the transitions between cover poses move the pelvis 11-37u over the ground (the original's root
# motion: each clip starts with its pelvis back on the root), while the holds and fire clips stand on the root: written
# with that travel in the frame deltas (convert_chain), the man steps out with the clip and the next hold starts where
# he stands (was: the travel in the pelvis channel, a 11-37u snap back at every hold). EA_COVER_TRAVEL=0 = the old way
COVER_TRAVEL = os.environ.get("EA_COVER_TRAVEL", "1") == "1"
COVER_GROUPS = {"mp40": 0, "thompson": 0, "rifle": 1}
# shots per fire clip (frames at 30 fps, as the stock crate_shoot event blocks): NPC MP40 3 / PPSh 4 rounds, 0.1 s apart
# (EnemyWeaponType fields dd5c06d9 / 50eb9816 [PROV]); the rifle one shot at the start
COVER_SHOTS = {"mp40": (0, 3, 6), "thompson": (0, 3, 6, 9), "rifle": (0,)}
# [animgaps-14 2026-12-01] cover-point enter / exit and the crouch corners (cover graph 6c9b378b, names read off its own
# state table, H:/hzm_work/animgaps/out/ea_graphs.txt; FIDELITY C78's open items). Files cv3_* (an older pak: no cv3, the
# 0.7.67 cover). {what: (smg clip, rifle clip, loop, turn)}: turn "hide" = written turned so its FIRST frame is the hide
# pose of that stance (the exits start in the hide pose seen from the run they leave on); None = as the clip is.
#  enter: COVER_STAND_ENTER_CENTER / LEFT / RIGHT -> cover_stand_enter_<x>_TO_crouch_hide / _TO_stand_hide (the run-in:
#         a run pose, 1.0-1.6 s, 49-65u of travel, the turn into the hide: center 164-170 deg, the cover dead ahead of the
#         run; left: cover 90 deg to the left of the run; right: to the right). Played on the path's end (anim/idle.scr
#         through the engine's stop envelope coop_flstop: the travel in the frame deltas; level.ea_cv3d / ea_cv3t)
#  exit:  crouch_hide_TO_cover_stand_exit_center / left / right (= CROUCH-EXIT-TO-CROUCH-RUN 8940155e for center) and
#         stand_hide_approach-free stand_hide_TO_... (9a767c30 / 7289f174 / 4b87a930): hide -> the first run strides away
#         from the cover (center = straight back from it), left / right = off along it; played at the head of the leg
#  crouch corners: crouch_hide_TO_crouch_aim_left / right, CROUCH-LEFT / RIGHT-FIRE-START (ChooseFireAnim's 0.83 s hold
#         of the two: the 0.02 s one is the same pose), CROUCH-LEFT / RIGHT-FIRE-SINGLESHOT (SMG / rifle),
#         crouch_aim_left / right_TO_crouch_hide; CROUCH-PEEK-LEFT / RIGHT with their transitions
COVER3 = {
    "enter_c_crouch": ("1bef0e50", "1bef0e50", False, None),
    "enter_l_crouch": ("bf24b32d", "bf24b32d", False, None),
    "enter_r_crouch": ("6ce304e4", "6ce304e4", False, None),
    "enter_c_stand": ("500b1cbc", "500b1cbc", False, None),
    "enter_l_stand": ("f4c0a1c1", "f4c0a1c1", False, None),
    "enter_r_stand": ("8c25afc1", "8c25afc1", False, None),
    "exit_c_crouch": ("8940155e", "8940155e", False, "crouch"),
    "exit_l_crouch": ("2878c96c", "2878c96c", False, "crouch"),
    "exit_r_crouch": ("11769128", "11769128", False, "crouch"),
    "exit_c_stand": ("9a767c30", "9a767c30", False, "stand"),
    "exit_l_stand": ("7289f174", "7289f174", False, "stand"),
    "exit_r_stand": ("4b87a930", "4b87a930", False, "stand"),
    "crouch_hide2left": ("15f20a27", "15f20a27", False, None),
    "crouch_left": ("5a1e2804", "5a1e2804", True, None),
    "crouch_leftfire": ("436eb50c", "2a95e291", False, None),
    "crouch_left2hide": ("ffb5df46", "ffb5df46", False, None),
    "crouch_hide2right": ("9dc9a9d3", "9dc9a9d3", False, None),
    "crouch_right": ("fdce5170", "fdce5170", True, None),
    "crouch_rightfire": ("a1276a72", "014332d1", False, None),
    "crouch_right2hide": ("891f6941", "891f6941", False, None),
    "crouch_hide2peekleft": ("9bfd31d3", "9bfd31d3", False, None),
    "crouch_peekleft": ("8aa4532b", "8f146392", False, None),
    "crouch_peekleft2hide": ("29b74b9c", "29b74b9c", False, None),
    "crouch_hide2peekright": ("21a53c75", "21a53c75", False, None),
    "crouch_peekright": ("dd6b3677", "7f3c431d", False, None),
    "crouch_peekright2hide": ("b7a57489", "b7a57489", False, None),
}
# [ealeft 2026-12-01] what the cover graph's operators really are (H:/hzm_work/ealeft/tools/statedump.py: the tree of
# each state; the Lua selectors by luasel.py). The tables above read every two- / three-clip state as "SMG clip, rifle
# clip" [PROV]; for these states that was wrong:
#  * CROUCH / STAND (the hide holds) and the peeks (CROUCH-PEEK-OVER / LEFT / RIGHT, STAND-PEEK-LEFT / RIGHT) are a
#    RandomOperator over 3-4 clips for every man (incl. 0.17 s glances and, for the stand peeks, the 1.27 s look the
#    STATIC wall_peek rows use): written as a MOHAA 'random' alias group ea_cv[3]_<group>_<what>01..0N (the COVER2 peeks
#    keep their ea_cv_ alias names), so the stem the cover script plays picks one each time. TWO digits: the tik's alias
#    table is sorted by the written names and searched by the digit-stripped ones, so members <what>1..3 sorted round
#    <what>2aim / <what>2peek and made those siblings 'unknown animation' (ealeft game_g2); <what>01..03 sort ahead of
#    every <what>1.. / <what>2.. name. The WeightedOperand weights read 0.0 for all: an equal pick [PROV].
#  * the *-FIRE-SINGLESHOT states are Sel:GetWeaponType() -> operand 1 = a SEQUENCE of two clips (the 0.33 s burst, then
#    a 0.97 s follow-through), operand 2 = one 0.10 s clip. GetWeaponType 1 = SMG: the same selector's operand 1 in
#    CROUCH-RELOAD / NONCOVER-STAND-RELOAD is the reload with the PPSh drum samples (event c48b56a3 = SCR #342, between the
#    player PPSh reload's #341 / #343) and the 3.30 s SMG length. So the SMG plays burst + follow-through (its shots on the
#    burst's frames, COVER_SHOTS), the rifle the 0.10 s shot (one shot); the old rows gave the rifle the SMG's
#    follow-through. EA_COVERFIX=0 = the old rows.
COVER_FIX_ON = os.environ.get("EA_COVERFIX", "1") == "1"
COVER_RAND = {    # what: (family, [clips], loop)
    "crouch_hide": ("cv", ["87d7bf5f", "3a457e3f", "bdbe97ea"], True),
    "stand_hide": ("cv", ["dfc09831", "052e963c", "bccc11a6"], True),
    "crouch_peek": ("cv", ["60e4e648", "397a6287", "5045db0f"], False),
    "stand_peekleft": ("cv", ["91fb82fb", "3aa690ff", "1cd53577", "699c3539"], False),
    "stand_peekright": ("cv", ["c634e7a7", "ca8eb070", "7196c3a3", "dec320dd"], False),
    "crouch_peekleft": ("cv3", ["8aa4532b", "8f146392", "39632cd4"], False),
    "crouch_peekright": ("cv3", ["dd6b3677", "7f3c431d", "5420da00"], False),
}
COVER_FIXFIRE = {  # what: (family, [SMG sequence], rifle clip)
    "crouch_fire": ("cv", ["955ecce3", "652fda80"], "37a54b9d"),
    "stand_leftfire": ("cv", ["e93cee74", "c4eb6f81"], "6941ec8f"),
    "stand_rightfire": ("cv", ["0b75310a", "ef3dbfc1"], "d8cbd6fe"),
    "crouch_leftfire": ("cv3", ["436eb50c", "2a95e291"], "0b7db032"),
    "crouch_rightfire": ("cv3", ["a1276a72", "014332d1"], "baf78a43"),
}
# [ea100 2026-12-04] the fixed-fire graph 9930d76b's AIM POSES (FIDELITY C133): what the eawire99 round left open - the
# switches between aim poses and the single-shot fire clips. Every pose clip was put in its pose by the descriptor match
# of H:/hzm_work/ea100/tools/poses*.py (hands + head over the pelvis, first / last frame; each transition's ends 0.1-3.6u
# from the hold it names, the next pose 20-90u away):
#   stand aim A / C / D / E (NONCOVER-STAND-FIRE-START: ChooseNewAimPose = A, or Random(A, C, D, E); the SMG always A),
#   stand alert "sal" (the NONCOVER-STAND-IDLE second set: ChooseNewAimPose's other operand - the gun lowered),
#   crouch aim cA / cB and crouch alert "cal", injured stand iA / iB / iC (CheckHealthState operand 2).
# Stand aim B is crouch aim A (aimB-from-aimA = noncover_crouch_aim_A_from_stand_aim_A, the same clip 6bcaf061); aim F
# is not reachable from any fire / idle state (only its two transitions) and is not written.
# FS_HOLD: the pose's 0.02 s hold (the FIRE-START operand), FS_SHOT: NONCOVER(-STAND / _CROUCH)-FIRE-SINGLESHOT =
# CheckHealthState() -> GetWeaponType(): SMG a SEQUENCE (the burst, then the follow-through; shots COVER_SHOTS), rifle
# ChooseSameAimPose() = the shot of the pose he holds. FS_MOVE: the graph's transition states between two poses.
FS_ON = os.environ.get("EA_FIXSHOT", "1") == "1"
FS_HOLD = {"A": "23dbdf72", "C": "6e137e79", "D": "73164ec1", "E": "b84a9d64", "iA": "edd9e281", "iB": "e98e9ba1",
           "iC": "22d24804", "cA": "3099e478", "cB": "b60d96d6"}
FS_SHOT = {"rifle": {"A": ["90ffeed9"], "C": ["5a319855"], "D": ["bb753ec6"], "E": ["de120580"], "iA": ["da33831d"],
                     "iB": ["8092f116"], "iC": ["e5f5ca50"], "cA": ["4934ed6b"], "cB": ["e69da0a1"]},
           "smg": {"A": ["eb6b1fcb", "3363db31"], "iA": ["b9c904d1", "cc5a3254"], "cA": ["429c558a", "6d177064"]}}
FS_MOVE = {("A", "C"): "043c526e", ("A", "D"): "9a58c7cd", ("A", "E"): "ed5ff75b", ("C", "A"): "a817343f",
           ("D", "A"): "a2d23d26", ("E", "A"): "6e783db8", ("A", "sal"): "50ae9063", ("sal", "A"): "a52aa706",
           ("A", "cA"): "6bcaf061", ("cA", "A"): "3ece631b", ("cA", "cB"): "2d4fc9ad", ("cB", "cA"): "3ac99ff4",
           ("cA", "cal"): "1f1936f4", ("cal", "cA"): "e8ab872b", ("sal", "cal"): "9315b559", ("cal", "sal"): "885182ff",
           ("A", "iA"): "c5ef0cd1", ("iA", "A"): "2b8985c8", ("iA", "iB"): "f3b8efb8", ("iA", "iC"): "84bfdf2e",
           ("iB", "iA"): "e43eb9e1", ("iC", "iA"): "2894b97f", ("cA", "iA"): "63e0eb14", ("iA", "cA"): "73396462"}
# [eaanim101 2026-12-04] the alert sets' holds and the second crouch-aim hold: the 0.02 s operand 2 of each idle set's
# ChooseNewAimPose (NONCOVER-STAND-IDLE aim set 10f27641 = the stand alert pose, NONCOVER_CROUCH_IDLE aim set 5b1664ad =
# the crouch alert pose, its alert set 376879ba = the crouch aim pose; matched on hands + head, 0.0-0.2u, tools/pmatch.py; EA FIDELITY C150)
FS_HOLD_MORE = {"sal": "10f27641", "cal": "5b1664ad", "cA2": "376879ba"}
if os.environ.get("EA_FS101", "1") == "1":
    FS_HOLD.update(FS_HOLD_MORE)
# [eaanim101] the way back from a hit (the graph's *_from_stand_hit / _from_crouch_hit, "hs" / "hc" = the pose a stand /
# crouch HIT_REACT clip ends in) to the crouch aim or the injured stand; there is no clip to the stand aim A (the stand
# hit clips end in it), and the throws from an aim pose (noncover_stand_throw_from_<pose>: the family's first pose to the
# THROW-START pose a68c9ccc, matched 0.1-0.6u; the other poses reach it through their first pose, as the graph's own
# sequences do). Written as ea_fpt_<from>_<to> like FS_MOVE, never routed through (anim/ea_fire.scr plays them directly)
FS_RECOVER = {("hs", "cA"): "a93c54ea", ("hc", "cA"): "1c8ea787", ("hs", "iA"): "7bab3dcf", ("hc", "iA"): "481d92d9",
              ("A", "thr"): "1a71cfd1", ("cA", "thr"): "6a9df3d3", ("iA", "thr"): "04e1181f"}
FS_NEXT = {}        # filled by build(): level -> {"from|to": next pose} (shortest route over FS_MOVE), for the map data
FS_LEN = {}         # filled by build(): level -> {alias: seconds} of the transitions and shots
# [ea100] the cover point's GRENADE THROWS (cover graph 6c9b378b): <side>-THROW-START (the pull, ending at the wrist's
# speed peak) then <side>-THROW-RELEASE (the grenade leaves at its frame 1, as the open-ground release 797b12c5 has it:
# STATIC_EVENTS). The left-side throws are made with the LEFT hand (left wrist 17.7-19.7 m/s at the end of the start,
# the right 0.3-2.7), the over / right ones with the right. Written as one clip (the pull's last frame dropped); events: the gun to the off
# hand at start frame 3 (stock grenade_pullout) for a right-hand throw, fire_grenade on release frame 1, the gun back on
# the last frame (stock grenade_weapon_rearm). Aliases ea_cvt_<what>; played by anim/ea_cover.scr::trythrow for a disc
# soldier at a cover point when the engine's own toss test (calcgrenadetoss) says a throw reaches his enemy
CVT = {"crouch_over": ("0c842ad5", "8fee4705", "R"), "crouch_left": ("54e77d29", "475b68c7", "L"),
       "crouch_right": ("b53f8488", "3b8380f2", "R"), "stand_left": ("ed3f75ef", "2bc79c37", "L"),
       "stand_right": ("fea19a74", "ace9780f", "R")}
# [ea100] the cover aims' FIRE-START: ChooseFireAnim() = the 0.02 s pose, or Random(that pose, a 0.83 s settle on it).
# The settles of the stand / crouch corners stand in the same pose (descriptor 0.0-0.1u, same heading) and join COVER_RAND
# below; the crouch OVER pair stays out (f1f20d6b faces 111u / 90 deg off its settle: the animgaps-2 note above)
COVER_RAND_EA100 = {
    "stand_left": ("cv", ["cdf5cd51", "4141f9d4"], True),
    "stand_right": ("cv", ["f4fb9515", "e69180a0"], True),
    "crouch_left": ("cv3", ["cc874b1d", "5a1e2804"], True),
    "crouch_right": ("cv3", ["f5891359", "fdce5170"], True),
}
if os.environ.get("EA_CVFS", "1") == "1":
    COVER_RAND.update(COVER_RAND_EA100)
# [eaclips102 2026-12-05] the stand arrival (EA FIDELITY C169): the original enters a cover point through the rig entry
# its arrival request names (0x2cc10 -> 0x2cad8: struct +0x94 state, +0x98 its start pose; xemu,
# H:/hzm_work/eaclips102/gtrace): COVER_STAND_ENTER_STAND (a6981e4f, one pose 51 -> 810) for a man who arrives in the
# stand alert, ENTER_CENTER for one who arrives running (721). Its bridges into the hides: cover_stand_enter_stand_TO_
# crouch_hide 7c477b13 (0.73 s) / _TO_stand_hide 9a60458d (0.60 s) - the man faces the cover and turns his back to it, the
# same start and end facing as the center run-in (hips +111 -> -4 vs the run's -174 -> -4; the alert's +111 is the run's
# -174 facing, RUN_TRANS_FROM_STAND_ALERT). anim/ea_cover.scr::enterstand plays them; EA_CV_ENTERSTAND=0: not written
if os.environ.get("EA_CV_ENTERSTAND", "1") == "1":
    COVER3["enter_s_crouch"] = ("7c477b13", "7c477b13", False, None)
    COVER3["enter_s_stand"] = ("9a60458d", "9a60458d", False, None)
COVER3_HIDE = {"crouch": "87d7bf5f", "stand": "dfc09831"}   # the hide pose an exit is turned to start in
COVER3_MOVE = {}    # level -> {what: (travel units, seconds)} of the enter / exit clips, for the map data script

# turn in place (FixedFire.aso NONCOVER-STAND/CROUCH-TURN-LEFT/RIGHT-45/90/180-AIM, the healthy clip of each pair;
# angles measured on the clips: 45 / 90 / 180, + = left). Picked by the angle at 30 / 60 / 120 degrees (DEFAULT.XBE
# 0x29118-0x291bb). Written unturned (convert_clip unturn): the engine turns the actor over the clip
TURNS = {
    "stand_l45": "80380036", "stand_l90": "45fc8af4", "stand_l180": "8884ce1e",
    "stand_r45": "06d4ddbc", "stand_r90": "c310577e", "stand_r180": "856f48fd",
    "crouch_l45": "d82f2758", "crouch_l90": "1debad9a", "crouch_l180": "22d69566",
    "crouch_r45": "5ec3fad2", "crouch_r90": "9b077010", "crouch_r180": "2f3d1385",
}

# [ealeft 2026-12-01] the INJURED turns. Each NONCOVER-STAND-TURN-*-AIM state picks by CheckHealthState(): its Lua
# (H:/hzm_work/ealeft/tools/luasel.py) returns 1 when GetHealthState() == 1, else 2. Operand 1 is the healthy set (the idle
# tree's operand 2 holds the states named noncover-injured-stand-*: FS3), so operand 2 = injured. The health update
# (DEFAULT.XBE 0x16be0, EA_PROGRESS AGONY): above 70 % of his health a man is state 0, at or under it 1 (or agony 2 under
# 30 %) [PROV: the GetHealthState native's mapping is not traced; injured = at or under 70 % of the health he had a second
# after his spawn, as eatactic.scr reads it]. The crouch turns have one clip each (no injured branch). One clip serves the
# 90 and the 180 of a side on the disc (as here: the engine turns him the whole way over the clip).
TURNS_INJ = {"stand_l45": "00672f9c", "stand_l90": "c5a3a55e", "stand_l180": "c5a3a55e",
             "stand_r45": "868bf216", "stand_r90": "434f78d4", "stand_r180": "434f78d4"}
# [ealeft] NONCOVER_CROUCH_RELOAD (fixed-fire graph 9930d76b): by GetWeaponType, operand 1 = SMG (0f4e75f5, 3.30 s, the SMG
# stand reload's length and its e28f188f event), 2 = rifle (a4cbdc0f, 2.77 s, the rifle's 92e5ec00): a crouched man reloads
# crouched (anim/reload.scr, flag ea_crl). Their own sound events ride along (_anim_sounds).
CROUCH_RELOAD = {"smg": "0f4e75f5", "rifle": "a4cbdc0f"}
# [ealeft] the injured grenade release: NONCOVER-STAND-THROW-RELEASE / NONCOVER_CROUCH_THROW_RELEASE operand 2 (655d342b,
# 1.33 s; operand 1 797b12c5 is grenade_throw). The grenade leaves at frame 1, as STATIC_EVENTS has it for the healthy
# release: the two share the wrist profile (right wrist 5.7 / 5.6 m/s at frames 0 / 1 here, 6.7 / 5.4 on the healthy one,
# the next peak the rearm at frame 19-20; H:/hzm_work/ealeft/tools/wrist.py).
THROW_INJ = "655d342b"
# [ealeft] the MELEE LIFT (item 3): the Melee graph ec116c43 plays MELEE_START (babcdfea, 0.40 s: the gun drawn back, its
# sound event 4c15eb56 at frame 6) and then MELEE_RELEASE (8ba0d304, the swing) - the old <group>_butt row was the swing
# alone. ea_melee = the two chained (convert_chain: the lift's last frame dropped), its sound on the lift's frame; played by
# anim/attack.scr for a disc soldier (flag ea_mel), the blow at the lift's length + the swing's old 0.38 s
# (level.ea_meleet). MELEE_ENTER_AIM_A / _CLOSE_AIM_A (0.07 / 0.43 s entries from the aim pose) are not used: what picks
# them (the distance to the target?) is not decoded.
MELEE_CHAIN = ["babcdfea", "8ba0d304"]
MELEE_LIFT_S = 0.0      # filled by build(): the lift's length in the chained clip (s), for the map data script
LAST_BANK_CLIPS = {}    # filled by build(): {clip: seconds} of the TURNS_INJ clips, for the map data script
CVR_ALIASES = []        # [eaanim] filled by build(): the cover-reaction stems written (level.ea_cvr: the script plays only these)
CVR_TRAVEL = {}         # [eaanim r2] stem -> ((end x, y), (furthest x, y)): the pelvis position over the ground (from the model origin) of a cover
#                         death in world units, x = the man's forward, y = his left (level.ea_cvrd / ea_cvrm: the script
#                         plays it only when a trace from his cover spot to both points is clear - FIDELITY C116 (e))
DEATH_TRAVEL = {}       # [eaanim r3] the same for every open-ground death (ea_death_<kind>_<n>): maps/coop_ea_1_11.scr::
#                         ea_death_pick plays a death only when its pelvis path is clear from where he stands, else another
#                         of its family that is clear, else the family's shortest (the disc's bodies are ragdolls and never
#                         pass through a crate - FIDELITY C118)


# [eatactic round 2] the Agony tactic (agony_tactic.cpp, DEFAULT.XBE 0x281f0; health state 0x16be0): a man hit at or
# under 30 % of his health falls into agony and lies there (AGONY_IDLE) until a hit kills him. Clips from the fixed-fire
# graph 9930d76b: the falls agony_b_FROM_crouch_aim_a / _FROM_stand_injured_aim_a, the AGONY_IDLE pair
# (ChooseAgonyIdle), the hit while down (ChooseAgonyHitReact), and the get-up noncover_injured_stand_from_agonyB
AGONY = {
    "drop_crouch": ("d38e62a8", False), "drop_stand": ("b1b23e15", False),
    "idle1": ("4f4ae434", True), "idle2": ("dfe928d6", True),
    "hit": ("7e4aef91", False), "getup": ("12726837", False),
}

# [eawire99 2026-12-03] the rest of the fixed-fire graph 9930d76b's open-ground set (FIDELITY C127-C129; trees read by
# eagraph, H:/hzm_work/eawire99/tools/tree2.py):
# FI_IDLE: the IDLE STEP between two shots (anim/attack.scr::EaShotPause already waits one clip's length; this plays the
# clip). NONCOVER-STAND-IDLE = CheckHealthState(): operand 1 (healthy) ChooseNewAimPose() of two Random sets, the 5th
# member of each a ChooseNewAimPose (keep the set's first clip / a 0.02 s pose hold: the first clip is taken, as
# EaShotPause has it); operand 2 (injured) Random(1e44ea75, a913220c). NONCOVER_CROUCH_IDLE = ChooseNewAimPose() of
# two sets the same way. Order = EaShotPause's duration lists (each clip's own length matches its slot).
# Written as MOHAA's setactionanim triple ea_fi_<clip> / _up / _down: the original's idles carry no vertical aim (the
# disc aims the spine procedurally: not decoded), so _up / _down are the same clip with the spine pitched +-FI_PITCH
# degrees (FI_SPINE: 10 / 30 / 100 % at the three spine bones) - the engine blends them by the target's pitch over -60..60
FI_IDLE = {
    "stand": [["240c8be0", "5ff14307", "c84253b5", "6a039512", "240c8be0"],
              ["982e0d67", "ab33cbe4", "37f69f45", "1ae050d1", "982e0d67"]],
    "injured": [["1e44ea75", "a913220c"]],
    "crouch": [["5b67f4dd", "209a3c3a", "5b67f4dd"],
               ["327c561f", "ab9cde5c", "0161909c", "11db1d25", "327c561f"]],
}
FI_PITCH = 60.0
# FRX: the open-ground hit reactions HITS left out. HIT_REACT = ChooseHitReaction(): operand 1 (stand) and 3 (crouch)
# by GetHitLocation() over 21 bands, bands 2-3 = 09b76935 (stand) / fc9327c4 (crouch), the two the old map had no
# MOHAA location for (band 1 = the head clip 579d6c72 / 94855a6c: bands 2-3 = the neck, as C116 (a) reads 1-3 as head /
# helmet / neck); operand 2 = Random(c7b52273, 5ebc73c9) 0.50 s, no location: the injured stand (the operand order of
# CheckHealthState(), agony = operand 4) [PROV: ChooseHitReaction's Lua is not decoded]
FRX = {"neck_stand": "09b76935", "neck_crouch": "fc9327c4", "inj": ["c7b52273", "5ebc73c9"]}
# SRL: NONCOVER-STAND-RELOAD = CheckHealthState(): healthy GetWeaponType() 1 (SMG) 70250ac8 (STATIC mp40_reload),
# 2 (rifle) Random(d427e00d (STATIC kar98_reload), 0b9b327a 1.67 s); injured 4a6d6b5d (3.10 s) for both
SRL = {"rifle2": ("0b9b327a", "kar98_reload"), "inj_smg": ("4a6d6b5d", "mp40_reload"),
       "inj_rifle": ("4a6d6b5d", "kar98_reload")}
FI_SPINE = (("Bip01 Spine", 0.1), ("Bip01 Spine1", 0.3), ("Bip01 Spine2", 1.0))   # model-space shares: the chest takes
#   most of it (the stock aim_up60 / _down60 move the head 11-14u; these 20-25u at the clip scale)


_RW = {}


def _rand_weights(stream, clips):
    """[eaanim101 2026-12-04] {clip: u32 weight} of the level's first RandomOperator whose operands are exactly these
    clips, one each (eagraph.random_weights), or None (not found, or every weight 0 = an equal pick); EA FIDELITY C151"""
    import eagraph
    key = id(stream)
    if key not in _RW:
        sets = []
        for g in eagraph.graphs(stream).values():
            for st in g.states:
                if st["tree"]:
                    sets.extend(eagraph.random_weights(g.node(st["tree"])))
        _RW.clear()
        _RW[key] = sets
    want = set(int(h, 16) for h in clips)
    for ops in _RW[key]:
        if all(len(c) == 1 for c, _ in ops) and set(c[0] for c, _ in ops) == want and any(w for _, w in ops):
            return {"%08x" % c[0]: max(1, w) for c, w in ops}
    return None


def pitch_frames(frames, bones, deg, fps=30.0):
    """[eawire99] .skc bytes of converted frames with the upper body pitched deg about the model's lateral axis (+ = the
    chest and gun up): each spine bone's model-space rotation turned by its share of deg, its children unchanged locally"""
    a_ = math.radians(deg)
    order = [b[0] for b in bones]
    out = []
    for ch in frames:
        G = mohskel.fk(bones, ch)
        nch = dict(ch)
        newg = {}
        by = {b[0]: b for b in bones}
        for nm, share in FI_SPINE:
            if nm + " rot" not in ch or nm not in by:
                continue
            c, s = math.cos(a_ * share), math.sin(a_ * share)
            R = [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]     # row vectors: x (forward) tips towards z (up)
            g = _mm(G[nm][:3], R)
            newg[nm] = g
            par = by[nm][1]
            P = newg.get(par, G[par][:3] if par in G else [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]])
            nch[nm + " rot"] = mohskel.rows_to_quat(_mm(g, _tr(P)))
        out.append(nch)
    chans = sorted(out[0], key=lambda c: order.index(c.rsplit(" ", 1)[0]) if c.rsplit(" ", 1)[0] in order else 999)
    return mohskel.write_skc(1.0 / fps, chans, out)


def aim_label(bank, skel, h):
    """'r<deg>_z<cm>' / 'l<deg>_z<cm>' of a gunner clip's first frame: the hands' yaw about the chest and their height"""
    bn = {b["name"]: i for i, b in enumerate(skel)}
    G = ea_globals(skel, bank.sample(bank.clip(h), 0.0))
    wl, wr, th = G[bn["JO_wrist_L"]][1], G[bn["JO_wrist_R"]][1], G[bn["JO_thoracic"]][1]
    mid = [(wl[k] + wr[k]) / 2 for k in range(3)]
    yaw = math.degrees(math.atan2(mid[0] - th[0], mid[1] - th[1]))
    return "%s%d_z%d" % ("r" if yaw >= 0 else "l", round(abs(yaw)), round(mid[2] * 100))


def hands(bank, skel, bones, h, yaw=0.0, t=0.0):
    """(right hand, left hand) origins of a converted clip at time t, MOHAA model space (x forward, y left, z up)"""
    _, frames = convert_clip(bank, bank.clip(h), skel, bones, yaw=yaw)
    T = mohskel.fk(bones, frames[min(len(frames) - 1, int(round(t * 30)))])
    return T["Bip01 R Hand"][3], T["Bip01 L Hand"][3]


def gun_yaw(bank, skel, bones, h):
    """the yaw that turns a gunner clip so the midpoint of his hands lies straight ahead of the model origin"""
    r, l = hands(bank, skel, bones, h)
    return -math.degrees(math.atan2((r[1] + l[1]) / 2, (r[0] + l[0]) / 2))


def _stock_alias(stock, alias):
    """(skc path under models/human/animation, flags) of a stock alias, from the player's own human_*.tik files"""
    for tik in ("human_%s.tik" % alias.split("_")[0], "human_rifle.tik", "human_unarmed.tik"):
        t = stock("models/human/animation/" + tik)
        if not t:
            continue
        m = re.search(r"^\s*%s\s+(\S+\.skc)([^\n{/]*)" % re.escape(alias), t.decode("latin-1"), re.M | re.I)
        if m:
            return m.group(1), m.group(2).strip()
    return None, ""


def _stock_block(stock, alias, scale=1.0):
    """the { server / client } event block under a stock alias line (weapon hand swaps, reload sounds), or "".
    Frame-numbered events are moved to the same fraction of our clip (scale = our frames / stock frames);
    entry / exit / last events are kept as they are."""
    for tik in ("human_%s.tik" % alias.split("_")[0], "human_rifle.tik", "human_unarmed.tik"):
        t = stock("models/human/animation/" + tik)
        if not t:
            continue
        t = t.decode("latin-1")
        m = re.search(r"^\s*%s\s+\S+\.skc[^\n]*\n\s*\{" % re.escape(alias), t, re.M | re.I)
        if not m:
            continue
        i, depth = m.end() - 1, 0
        for j in range(i, len(t)):
            if t[j] == "{":
                depth += 1
            elif t[j] == "}":
                depth -= 1
                if depth == 0:
                    blk = t[i:j + 1].replace("\r", "")
                    return re.sub(r"(?m)^(\s*)(\d+)(\s)", lambda q: "%s%d%s" % (
                        q.group(1), int(round(int(q.group(2)) * scale)), q.group(3)), blk)
        return ""
    return ""


def _stock_frames(skc):
    import struct
    return struct.unpack_from("<i", skc, 44)[0] if skc and len(skc) > 48 else 0


def _stock_speed(skc):
    import struct
    h = struct.unpack_from("<4s3if3ff3i", skc, 0)
    nf, ft = h[11], h[4]
    tx = sum(struct.unpack_from("<f", skc, 48 + 48 * f + 28)[0] for f in range(nf))
    ty = sum(struct.unpack_from("<f", skc, 48 + 48 * f + 32)[0] for f in range(nf))
    return math.hypot(tx, ty) * 0.52 / (nf * ft) if nf and ft else 0.0


def convert_chain(bank, hashes, skel, bones, fps=30.0, yaw=0.0):
    """one clip from a chain of the original's states (GRENADE_REACT): each clip's pelvis travel over the ground goes
    into the frame deltas (the pelvis and the feet stay over the root in x / y), the last frame of every clip but the
    final one is dropped (the next clip starts on that pose). Returns (skc bytes, [first frame index of each clip])"""
    out, travel, starts = [], [], []
    for n, hx in enumerate(hashes):
        _, frs = convert_clip(bank, bank.clip(int(hx, 16)), skel, bones, fps=fps, root_motion=True, yaw=yaw)
        if n < len(hashes) - 1 and len(frs) > 1:
            frs = frs[:-1]
        starts.append(len(out))
        x0, y0 = frs[0]["Bip01 pos"][0], frs[0]["Bip01 pos"][1]
        for ch in frs:
            dx, dy = ch["Bip01 pos"][0] - x0, ch["Bip01 pos"][1] - y0
            travel.append((n, dx, dy))
            c2 = dict(ch)
            for name, v in ch.items():
                if name == "Bip01 pos" or name.endswith(" Foot pos"):
                    c2[name] = (v[0] - dx, v[1] - dy, v[2], v[3])
            out.append(c2)
    # frame k's delta = the travel from frame k to k + 1 (convert_loco's layout); none across a clip boundary (the next
    # clip starts where the last one stopped)
    deltas = []
    for k in range(len(travel)):
        if k + 1 < len(travel) and travel[k + 1][0] == travel[k][0]:
            deltas.append((travel[k + 1][1] - travel[k][1], travel[k + 1][2] - travel[k][2], 0.0))
        else:
            deltas.append((0.0, 0.0, 0.0))
    chans = list(out[0].keys())
    order = [b[0] for b in bones]
    chans.sort(key=lambda c: order.index(c.rsplit(" ", 1)[0]) if c.rsplit(" ", 1)[0] in order else 999)
    return mohskel.write_skc(1.0 / fps, chans, out, deltas=deltas), starts


def hands_dir(bank, skel, bones, h, yaw=0.0):
    """mean direction (deg, model space, + = left) of the midpoint of the hands about the chest over a converted clip"""
    _, frs = convert_clip(bank, bank.clip(h), skel, bones, yaw=yaw)
    a = []
    for fr in frs[:-1]:
        T = mohskel.fk(bones, fr)
        r, l = T["Bip01 R Hand"][3], T["Bip01 L Hand"][3]
        p = T["Bip01 Spine2"][3] if "Bip01 Spine2" in T else T["Bip01 Pelvis"][3]
        a.append(math.atan2((r[1] + l[1]) / 2 - p[1], (r[0] + l[0]) / 2 - p[0]))
    return math.degrees(math.atan2(sum(math.sin(x) for x in a), sum(math.cos(x) for x in a))) if a else 0.0


def _anim_sounds(stream, level, rows, rowclip, log=print):
    """[eagaps 2026-12-01] the original's animation sound events on our clips: each converted clip whose
    AnimationOperation carries sound records (eagraph.clip_sounds: frame at 30 fps = our clip's frame) gets them as
    client frame events naming ea<lvl>_as_<crc> (eadiscsfx bakes the event: ANIM_NEEDED). A stock block's own 'sound'
    lines (the stock reload foley, a stand-in for the disc's) go; its server events (hand swaps, fire) stay."""
    if not SND_EVENTS or os.environ.get("EA_ANIM_SND", "1") == "0":
        return 0
    import eadiscsfx
    import eagraph
    try:
        cs = eagraph.clip_sounds(stream)
    except Exception as e:
        log("eaanimconv: anim sounds not read (%s)" % e)
        return 0
    lv, n = level.replace("_", ""), 0
    for i, h in sorted(rowclip.items()):
        # [ealeft] a chained row: [(clip, first frame of that clip in the chain), ...] - each clip's events moved by its start
        parts = h if isinstance(h, list) else [(h, 0)]
        evs = [(fr + off, c) for hh, off in parts for fr, c in cs.get(hh, ())
               if eadiscsfx.anim_event_ok(SND_EVENTS.get(c))]
        if not evs:
            continue
        cmd = ""
        for fr, c in evs:
            an = "ea%s_as_%08x" % (lv, c)
            eadiscsfx.ANIM_NEEDED[c] = an
            cmd += "\t\t\t%d\tsound %s\n" % (fr, an)
        r = rows[i]
        if "\n" not in r:
            r += "\n\t{\n\t\tclient\n\t\t{\n" + cmd + "\t\t}\n\t}"
        else:
            r = re.sub(r"(?m)^[ \t]*(?:entry|exit|last|\d+)[ \t]+sound[ \t]+\S+[ \t]*\n", "", r)
            m = re.search(r"client\s*\n?\s*\{[ \t]*\n", r)
            if m:
                r = r[:m.end()] + cmd + r[m.end():]
            else:
                k = r.rstrip().rfind("}")
                r = r[:k] + "\tclient\n\t{\n" + cmd + "\t}\n" + r[k:]
        rows[i] = r
        n += 1
    log("eaanimconv: %d clips carry the original's animation sounds (%d events)" % (n, len(eadiscsfx.ANIM_NEEDED)))
    return n


# [ealoco 2026-12-03] the Locomotion graph (abebe588, Locomotion.aso): its 94 states have NO transition table (nT = 0,
# unlike CoverPoint.aso) and no selector - the engine's locomotion planner (DEFAULT.XBE HighResLocomotionPlanning.cpp /
# LocomotionBank.cpp; state names CRC-hashed, no string in the XBE) asks for a state by name. What each state is, is read
# off the graph's own entries instead: every clip carries SET CORE POSE (c811) at frame 0 and where it changes - 51 =
# stand alert, 21 = stand aim, 722 = run / walk, 721 = run / walk aiming forward (e.g. RUN_TRANS_FROM_STAND_ALERT 51 ->
# 722 at frame 10, RUN_TRANS_TO_STAND_ALERT 722 -> 51 at frame 8) - and off the clips themselves (H:/hzm_work/ealoco/
# tools/locomeasure.py: body facing = hip heading less the stance's own twist, read off the reference clips below; the
# pelvis travel): *_LINEAR_START_TRANS_FROM_STAND_* = from standing, the first strides of a leg that leaves 0 / 90 /
# 180 degrees off his facing, turning into it (L90: +90 deg, 57u, 0.73 s); *_LINEAR_END_TRANS_TO_STAND_* = the last
# strides of a leg, ending turned 0 / 90 / 180 off the run (R90: -90 deg, 68u, 0.60 s); STAND_*_STEP_* = a 27-38u step
# with no turn; WALK_TRANS_TO_RUN / FROM_RUN = the switch between the two cycles. {state: (family, what)}; the alias is
# ea_lo_<family>_<what> (files lo_*). Kinds: start = written unturned (the engine turns him over the clip, as TURNS),
# stop = written with its turn (the man's yaw takes it at the end: anim/ea_loco.scr, as the cover run-ins), step = no
# turn (his yaw held), switch = unturned, turn = a turn in motion at a path corner (below). Not mapped here: RUN_AIM_LEFT /
# RIGHT_TURN_*, the *_LINEAR_*_TRANS_FROM_RUN / _TO_RUN pairs, RUN_VAR1-4 and the *_PHASE_ADJUST states (what picks them
# is the planner's native code, not decoded) - FIDELITY C121
LOCO_REF = {"alert": ("RUN_TRANS_FROM_STAND_ALERT", 0.0), "aim": ("RUN_AIM_FORWARD_TRANS_FROM_STAND_AIM", 0.0),
            "run": ("RUN", 0.0), "runaim": ("RUN_AIM_FORWARD", 0.0), "walk": ("WALK", 0.0),
            "walkaim": ("WALK_AIM_FORWARD", 0.0)}
_LB = (("c", ""), ("l90", "TURN_LEFT_90_LINEAR_"), ("r90", "TURN_RIGHT_90_LINEAR_"), ("l180", "TURN_LEFT_180_LINEAR_"),
       ("r180", "TURN_RIGHT_180_LINEAR_"))
LOCO_MOVES = {}     # state name -> (kind, alias stem, start pose, end pose)
for _fam, _mvn, _st, _pose in (("run", "RUN", "ALERT", "alert"), ("runaim", "RUN_AIM_FORWARD", "AIM", "aim"),
                              ("walk", "WALK", "ALERT", "alert"), ("walkaim", "WALK_AIM_FORWARD", "AIM", "aim")):
    for _b, _t in _LB:
        if _b == "c":
            LOCO_MOVES["%s_TRANS_FROM_STAND_%s" % (_mvn, _st)] = ("start", "%s_start_c" % _fam, _pose, _fam)
            LOCO_MOVES["%s_TRANS_TO_STAND_%s" % (_mvn, _st)] = ("stop", "%s_stop_c" % _fam, _fam, _pose)
        else:
            LOCO_MOVES["%s_%sSTART_TRANS_FROM_STAND_%s" % (_mvn, _t, _st)] = ("start", "%s_start_%s" % (_fam, _b), _pose, _fam)
            LOCO_MOVES["%s_%sEND_TRANS_TO_STAND_%s" % (_mvn, _t, _st)] = ("stop", "%s_stop_%s" % (_fam, _b), _fam, _pose)
for _st, _pose in (("ALERT", "alert"), ("AIM", "aim")):
    for _d, _w in (("FWD", "f"), ("BCK", "b"), ("LFT", "l"), ("RHT", "r")):
        LOCO_MOVES["STAND_%s_STEP_%s" % (_st, _d)] = ("step", "%s_step_%s" % (_pose, _w), _pose, _pose)
LOCO_MOVES["WALK_TRANS_TO_RUN"] = ("switch", "walk2run", "walk", "run")
LOCO_MOVES["WALK_TRANS_FROM_RUN"] = ("switch", "run2walk", "run", "walk")
# [ealoco-eng 2026-12-03] the turns in motion at a path corner (FIDELITY C121): kind turn = written WITH its turn (his
# yaw held over it, then it takes the turn: the stop recipe), the travel laid on an L - straight on to the corner, then
# off to the side - since the engine carries him along the path's sharp corner (MovePath), not the original's arc.
# anim/ea_loco.scr::turnwatch starts one level.ea_lopre (the L's first leg) before the corner (game.dll nextcorner)
for _fam, _mvn in (("run", "RUN"), ("runaim", "RUN_AIM_FORWARD")):
    LOCO_MOVES["%s_TURN_LEFT_90" % _mvn] = ("turn", "%s_turn_l90" % _fam, _fam, _fam)
    LOCO_MOVES["%s_TURN_RIGHT_90" % _mvn] = ("turn", "%s_turn_r90" % _fam, _fam, _fam)
# [eafull r2 2026-12-06] (EA FIDELITY C309) DEFAULT.XBE's planner decoded (HighResLocomotionPlanning 0x59d60, its
# segments 0x59e00-0x5a3b8; the bank 0x5ec50-0x5fe00 = 0x5ebb0(state CRC, graph, kind, gait, side, angle, from/to) and
# each entry's variants (slot 1 aim forward, 3 aim left, 4 aim right)): a plan starts FROM THE RUN when he is already
# running (no stance on the plan's start: 0x5cfde reads his core pose, 722 = run) and its first leg leaves more than
# 45 deg (pi/4) off his facing -> RUN[_AIM_FORWARD]_TURN_<side>_<90|180>_LINEAR_START_TRANS_FROM_RUN (180 past 135 deg,
# 3pi/4). Written as the stand starts are (kind start: unturned, the engine turns him over the clip):
# ea_lo_<run|runaim>_startrun_<l90|r90|l180|r180>, played by anim/ea_loco.scr::repath on a new path while he runs.
# EA_LOCO3=0: none of the r2 moves
LOCO_CYC = {}       # state name -> (alias stem, gun-reference state or None): one-shot cycle pieces (convert_loco)
LOCO_AYAW = {}      # family -> (gun reference state, the family's own stance state): written turned gun-ahead (aimrun)
if os.environ.get("EA_LOCO3", "1") == "1":
    # (EA FIDELITY C312) the turns in motion while he runs aiming aside: the bank's RUN_TURN_LEFT / RIGHT_90 entries
    # carry RUN_AIM_LEFT_TURN_* (slot 3) / RUN_AIM_RIGHT_TURN_* (slot 4) beside RUN_AIM_FORWARD_TURN_* (slot 1).
    # ea_lo_runaim<l|r>_turn_<l90|r90> (l = travel left of his facing = the original's AIM_RIGHT, as AIMRUN): the L of
    # kind turn is laid in the legs' frame (the stance's own hip heading, LOCO_REF) and the whole clip then turned so
    # the gun points ahead (the aimrun clips' recipe): his yaw = his aim, the L leaves it at the aimrun angle
    LOCO_REF["runaiml"] = ("RUN_AIM_RIGHT", 0.0)
    LOCO_REF["runaimr"] = ("RUN_AIM_LEFT", 0.0)
    LOCO_AYAW.update({"runaiml": ("RUN_AIM_FORWARD", "RUN_AIM_RIGHT"), "runaimr": ("RUN_AIM_FORWARD", "RUN_AIM_LEFT")})
    for _fam, _mvn in (("runaiml", "RUN_AIM_RIGHT"), ("runaimr", "RUN_AIM_LEFT")):
        LOCO_MOVES["%s_TURN_LEFT_90" % _mvn] = ("turn", "%s_turn_l90" % _fam, _fam, _fam)
        LOCO_MOVES["%s_TURN_RIGHT_90" % _mvn] = ("turn", "%s_turn_r90" % _fam, _fam, _fam)
    for _fam, _mvn in (("run", "RUN"), ("runaim", "RUN_AIM_FORWARD")):
        for _b, _t in _LB[1:]:
            LOCO_MOVES["%s_%sSTART_TRANS_FROM_RUN" % (_mvn, _t)] = ("start", "%s_startrun_%s" % (_fam, _b), _fam, _fam)
    # (EA FIDELITY C310) PHASE_ADJUST (bank kind 5, its own aim variants): the planner's pass 0x57e30 flags the FIRST
    # cycle segment after any transition (start, turn, switch) or at a plan's head, and that segment plays the
    # gait's PHASE_ADJUST (0x5cc94) - a half stride (0.30-0.33 s) that puts the feet back in the cycle's phase - before
    # the cycle itself (kind 4, 0x5cc9b). ea_lo_<run|runaim|walk|walkaim>_phase; the aim-aside ones turned so the gun
    # points ahead as the aimrun clips: ea_lo_<run|walk>aim<l|r>_phase (l = travel left of his facing = the original's
    # AIM_RIGHT, as AIMRUN)
    LOCO_CYC.update({"RUN_PHASE_ADJUST": ("run_phase", None), "RUN_PHASE_ADJUST_AIM_FORWARD": ("runaim_phase", None),
                     "WALK_PHASE_ADJUST": ("walk_phase", None),
                     "WALK_PHASE_ADJUST_AIM_FORWARD": ("walkaim_phase", None),
                     "RUN_PHASE_ADJUST_AIM_RIGHT": ("runaiml_phase", "RUN_AIM_FORWARD"),
                     "RUN_PHASE_ADJUST_AIM_LEFT": ("runaimr_phase", "RUN_AIM_FORWARD"),
                     "WALK_PHASE_ADJUST_AIM_RIGHT": ("walkaiml_phase", "WALK_AIM_FORWARD"),
                     "WALK_PHASE_ADJUST_AIM_LEFT": ("walkaimr_phase", "WALK_AIM_FORWARD")})
    # (EA FIDELITY C313 a / C314) the end of a plan whose end pose is not a stand / run state (a crouch or cover pose:
    # 0x59da1 -> 0x55fd0) and whose end facing is more than 45 deg off the last leg: RUN_TURN_<side>_<90|180>_LINEAR_END_
    # TRANS_TO_RUN - the last strides turning into the end facing, still running - then the pose graph's own run-in.
    # Written as the stops are (kind stop: with its turn, his yaw takes it at the end; the _hold in the run pose):
    # ea_lo_run_endrun_<l90|r90|l180|r180>, played by anim/ea_cover.scr::enterplay before the cover run-in
    for _b, _t in _LB[1:]:
        LOCO_MOVES["RUN_%sEND_TRANS_TO_RUN" % _t] = ("stop", "run_endrun_%s" % _b, "run", "run")
LOCO_MOVE = {}      # level -> {alias: (travel world units, seconds, turn deg)} for the map data script (level.ea_lod / lotm / lotn)
LOCO_PRE = {}       # level -> {alias: world units straight on before the corner} (kind turn: level.ea_lopre)


def _wrap(a):
    return (a + 540.0) % 360.0 - 180.0


def _loco_moves(stream, level, bank, skel, bones, files, rows, log=print):
    """[ealoco] write LOCO_MOVES from the level's Locomotion graph (states looked up by NAME, their clip from the graph)"""
    import struct
    import eagraph
    g = None
    for gid, gg in eagraph.graphs(stream).items():
        if any(s["name"] == "RUN_TRANS_FROM_STAND_ALERT" for s in gg.states):
            g = gg
            break
    if g is None:
        return
    clip = {}
    for s in g.states:
        cl = eagraph.clips_of(g.node(s["tree"]))
        if len(cl) == 1 and cl[0] in bank.clips:
            clip[s["name"]] = cl[0]
    off = {}
    for k, (st, t) in LOCO_REF.items():
        if st not in clip:
            return
        off[k] = clip_heading(bank, bank.clip(clip[st]), skel, t)
    mv = LOCO_MOVE.setdefault(level, {})
    n0 = len(rows)
    for st, (kind, what, p0, p1) in sorted(LOCO_MOVES.items()):
        if st not in clip:
            continue
        cl = bank.clip(clip[st])
        du = cl["duration"]
        f0 = _wrap(clip_heading(bank, cl, skel, 0.0) - off[p0])        # his facing at the first frame (+ = left)
        f1 = _wrap(clip_heading(bank, cl, skel, du) - off[p1])         # and at the last
        turn = _wrap(f1 - f0)
        if what.endswith("l180") and turn < 0:
            turn += 360.0
        if what.endswith("r180") and turn > 0:
            turn -= 360.0
        if kind == "step":
            turn = 0.0
        rot = -f0           # the first frame square on the actor's forward
        yaw_end = rot - turn if kind in ("start", "switch") else rot
        _, frs = convert_clip(bank, cl, skel, bones, root_motion=True, yaw=rot, yaw_end=yaw_end)
        ay = 0.0
        if p0 in LOCO_AYAW and all(x in clip for x in LOCO_AYAW[p0]):
            ay = hands_dir(bank, skel, bones, clip[LOCO_AYAW[p0][0]]) - hands_dir(bank, skel, bones, clip[LOCO_AYAW[p0][1]])
        frs_o = frs if not ay else convert_clip(bank, cl, skel, bones, root_motion=True, yaw=rot + ay, yaw_end=yaw_end + ay)[1]
        if len(frs) < 2:
            continue
        # the travel into the frame deltas. The engine moves an actor on a path ALONG the path by each delta's length
        # (MovePath), never back or sideways, so the delta is the clip's pelvis travel projected on its own net
        # travel line (clamped at 0: a man pivoting back before he runs off stands his ground instead of sliding on);
        # the pelvis and the feet keep the rest (the sway, the step aside) over the moving root. With the turn taken
        # out at an even rate (start / switch), the root line turns with the model frame: un-turned first.
        nf = len(frs)
        kk = [min(1.0, f / float(nf - 1)) for f in range(nf)]

        def _rz(v, a):
            c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
            return (v[0] * c - v[1] * s_, v[0] * s_ + v[1] * c)
        tdel = (yaw_end - rot) if kind in ("start", "switch") else 0.0      # = -turn for those, 0 for the rest
        pf = [_rz((ch["Bip01 pos"][0], ch["Bip01 pos"][1]), -tdel * kk[f]) for f, ch in enumerate(frs)]
        ux, uy = pf[-1][0] - pf[0][0], pf[-1][1] - pf[0][1]
        ul = math.hypot(ux, uy)
        ux, uy = (ux / ul, uy / ul) if ul > 1e-3 else (1.0, 0.0)
        sc = [0.0]
        if kind == "turn":
            # the L: forward (the first frame's facing, +x) for the net forward travel, then to the turn's side; the
            # travel along it frame by frame (each step projected on the L's leg it is on)
            lf = max(0.0, pf[-1][0] - pf[0][0])
            ls = 1.0 if turn > 0 else -1.0

            def _lpt(s_):
                return (min(s_, lf), ls * max(0.0, s_ - lf))
            for f in range(1, nf):
                # the nearest point of the L (relative to the first frame), never going back along it
                qx, qy = pf[f][0] - pf[0][0], (pf[f][1] - pf[0][1]) * ls
                s1, e1 = min(max(qx, 0.0), lf), (qx - min(max(qx, 0.0), lf)) ** 2 + qy ** 2
                s2, e2 = lf + max(qy, 0.0), (qx - lf) ** 2 + (qy - max(qy, 0.0)) ** 2
                sc.append(max(sc[-1], s1 if e1 <= e2 else s2))
            LOCO_PRE.setdefault(level, {})["ea_lo_" + what] = lf * 0.52
        else:
            for f in range(1, nf):
                sc.append(sc[-1] + max(0.0, (pf[f][0] - pf[f - 1][0]) * ux + (pf[f][1] - pf[f - 1][1]) * uy))
        out, deltas = [], []
        for f, ch in enumerate(frs_o):
            if kind == "turn":
                dx, dy = _rz(_lpt(sc[f]), ay)
            else:
                dx, dy = _rz((ux * sc[f], uy * sc[f]), tdel * kk[f])
            c2 = dict(ch)
            for name, v in ch.items():
                if name == "Bip01 pos" or name.endswith(" Foot pos"):
                    c2[name] = (v[0] - dx, v[1] - dy, v[2], v[3])
            out.append(c2)
            if f + 1 < nf:
                if kind == "turn":
                    p0_, p1_ = _rz(_lpt(sc[f]), ay), _rz(_lpt(sc[f + 1]), ay)
                    deltas.append((p1_[0] - p0_[0], p1_[1] - p0_[1], 0.0))
                    continue
                mx, my = _rz((ux, uy), tdel * kk[f])
                deltas.append((mx * (sc[f + 1] - sc[f]), my * (sc[f + 1] - sc[f]), 0.0))
        deltas.append((0.0, 0.0, 0.0))
        dist = sc[-1] * 0.52
        chans = list(out[0].keys())
        order = [b[0] for b in bones]
        chans.sort(key=lambda c: order.index(c.rsplit(" ", 1)[0]) if c.rsplit(" ", 1)[0] in order else 999)
        fn = "lo_%s" % what
        files["models/human/ea_%s/anim/%s.skc" % (level, fn)] = mohskel.write_skc(1.0 / 30.0, chans, out, deltas=deltas)
        steps = "\tautosteps_walk" if what.startswith(("walk", "run2walk", "alert_step", "aim_step")) else "\tautosteps_run"
        # [bug-12103] one-shots: without dontrepeate (TAF_NOREPEAT) a start/stop/step/turn clip LOOPS, so an ended stop
        # restarts during idle's 0.5 s blend and slides him 31-76u past his path end (the coop stop envelope only
        # zeroes the motion of non-repeat clips). The _hold rows stay looping (a held pose).
        rows.append("ea_%s\t\tanim/%s.skc%s\tdontrepeate" % (fn, fn, steps))
        mv["ea_" + fn] = (dist, du, turn)
        if kind in ("stop", "turn") and abs(turn) > 1.0:
            # the stop's last pose seen from his NEW yaw (= rotated back by the turn): played with no blend right after the
            # yaw takes the turn (anim/ea_loco.scr::stopplay), so nothing moves on screen at the switch
            _, fh = convert_clip(bank, cl, skel, bones, root_motion=True, yaw=rot - turn + ay)
            last = dict(fh[-1])
            ex, ey = _rz((ux * sc[-1], uy * sc[-1]), -turn)    # the root's travel, seen from his new yaw (rot - turn)
            if kind == "turn":
                ex, ey = _lpt(sc[-1])
                ex, ey = _rz((ex, ey), ay - turn)
            for name, v in fh[-1].items():
                if name == "Bip01 pos" or name.endswith(" Foot pos"):
                    last[name] = (v[0] - ex, v[1] - ey, v[2], v[3])
            hn = "lo_%s_hold" % what
            files["models/human/ea_%s/anim/%s.skc" % (level, hn)] = mohskel.write_skc(1.0 / 30.0, chans, [last, last])
            rows.append("ea_%s\t\tanim/%s.skc" % (hn, hn))
        log("eaanimconv: ealoco %-58s -> ea_%s: facing %+.0f -> %+.0f, turn %+.0f, %.0fu in %.2f s" % (
            st, fn, f0, f1, turn, dist, du))
    for st, (what, ref) in sorted(LOCO_CYC.items()):
        if st not in clip:
            continue
        yaw = 0.0
        if ref and ref in clip:
            yaw = hands_dir(bank, skel, bones, clip[ref]) - hands_dir(bank, skel, bones, clip[st])
        skc, info = convert_loco(bank, bank.clip(clip[st]), skel, bones, 0.0, yaw=yaw)
        if not skc:
            continue
        fn = "lo_%s" % what
        files["models/human/ea_%s/anim/%s.skc" % (level, fn)] = skc
        steps = "\tautosteps_walk" if what.startswith("walk") else "\tautosteps_run"
        rows.append("ea_%s\t\tanim/%s.skc%s\tdontrepeate" % (fn, fn, steps))
        du = bank.clip(clip[st])["duration"]
        mv["ea_" + fn] = (info["ea_speed"] * du, du, 0.0)
        log("eaanimconv: ealoco %-58s -> ea_%s: cycle piece %.2f s, %.0f u/s, turned %+.0f" % (st, fn, du, info["ea_speed"], yaw))
    log("eaanimconv: ealoco locomotion moves: %d aliases" % (len(rows) - n0))


# [ealoco 2026-12-03] the cover graph's DIRECT moves (CoverPoint.aso 6c9b378b transition table: from core pose, to core
# pose, CRC32 of the state that plays it; eagraph.Graph.core_poses names them). The table holds a move for EVERY pair of
# poses; our cover script (anim/ea_cover.scr) plays the ones it has a decision for: leaving cover from whatever pose he
# holds (<pose>_TO_cover_stand_exit_center / left / right, the exit picked as COVER3's by the run's direction), the
# run-in straight into the aim when he arrives with a line (cover_stand_enter_<c/l/r>_TO_crouch_aim_over at a low
# node, _TO_stand_aim_left / right at a corner), and the peek that finds a line going straight into the aim on that
# side, the aim that loses it straight into the peek (crouch_peek_over <-> crouch_aim_over, crouch / stand
# peek_left <-> aim_left, peek_right <-> aim_right). Each state's tree (a sequence of clips) is written as ONE clip
# (convert_chain: the travel in the frame deltas), turned so its first frame sits on the hold clip our script plays
# for the pose it leaves (as the COVER3 exits; a run-in is written as it is, as the COVER3 run-ins). Aliases
# ea_cvd_<from>_<to> (core pose numbers), the pair in level.ea_cvd["<from>|<to>"] (the graph's own pose names).
CVD_HOLD = {"crouch_hide": "87d7bf5f", "stand_hide": "dfc09831", "crouch_aim_over": "aa21d88f",
            "stand_aim_left": "cdf5cd51", "stand_aim_right": "f4fb9515", "crouch_aim_left": "5a1e2804",
            "crouch_aim_right": "fdce5170", "crouch_peek_over": "60e4e648", "stand_peek_left": "91fb82fb",
            "stand_peek_right": "c634e7a7", "crouch_peek_left": "8aa4532b", "crouch_peek_right": "dd6b3677"}
CVD_SIDE = (("crouch_peek_over", "crouch_aim_over"), ("crouch_peek_left", "crouch_aim_left"),
            ("crouch_peek_right", "crouch_aim_right"), ("stand_peek_left", "stand_aim_left"),
            ("stand_peek_right", "stand_aim_right"))
CVD_MOVE = {}       # level -> {"from|to": (alias, travel world units, seconds, end-pose mismatch deg)}


CVD_APPROACH = ("stand_hide_approach_left", "stand_hide_approach_right", "crouch_hide_approach_left",
                "crouch_hide_approach_right")
CVD_ENTER = ("cover_stand_enter_center", "cover_stand_enter_left", "cover_stand_enter_right", "cover_stand_enter_stand")


def _cvd_want(a, b):
    # [eafull 2026-12-05] (EA FIDELITY C307) the CoverPointTactic's first decision on arrival (DEFAULT.XBE 0x2a380: fire
    # 0x2a000 -> the aim of the side the rig's bits pick, else the peek 0x2a310 -> that side's peek, else the idle hide
    # by the rig's HighCenter bit) played as the original's run-in straight into that pose; the stand arrival's own
    # set (cover_stand_enter_stand_TO_*); and the side-step (MOVE-LEFT / RIGHT 0x29680) from the hide or an aim into
    # the approach pose and from it back into the hide. anim/ea_cover.scr plays them (enteraim, sidestep)
    if os.environ.get("EA_CVD106", "1") == "1":
        if a in CVD_ENTER and b in CVD_HOLD and "_hide" not in b:
            return True
        if a in ("crouch_hide", "stand_hide") and b in CVD_APPROACH and a.split("_")[0] == b.split("_")[0]:
            return True
        if a in CVD_APPROACH and b in ("crouch_hide", "stand_hide") and a.split("_")[0] == b.split("_")[0]:
            return True
    # [eaanim101 2026-12-04] the low cover's raised crouch straight round a side (crouch_aim_over_TO_crouch_aim_left /
    # right): anim/ea_cover.scr plays it when the line over the top is gone after his bursts and a side has one (the
    # crouchside test; EA FIDELITY C152). EA_CVD101=0 = not written
    if a == "crouch_aim_over" and b in ("crouch_aim_left", "crouch_aim_right") and os.environ.get("EA_CVD101", "1") == "1":
        return True
    # [eafull r8 2026-12-06] (EA FIDELITY C335) the cover rig's exit COVER_STAND_EXIT_STAND (RuntimeRigExitDefinitionType
    # 27bb84c5): from the pose he holds straight up into the stand alert, for a man who leaves the spot without a run
    # (anim/ea_cover.scr::exitstand; core pose 811, named stand_exit_stand off the table). EA_CVDXS=0 = not written
    if a in CVD_HOLD and b == "stand_exit_stand" and os.environ.get("EA_CVDXS", "1") == "1":
        return True
    if a in CVD_HOLD and a not in ("crouch_hide", "stand_hide") and b in ("cover_stand_exit_center", "cover_stand_exit_left",
                                                                          "cover_stand_exit_right"):
        return True
    if a in ("cover_stand_enter_center", "cover_stand_enter_left", "cover_stand_enter_right") and b in (
            "crouch_aim_over", "stand_aim_left", "stand_aim_right"):
        return True
    # [eawire 2026-12-17] (EA FIDELITY C345, D2 = A) the CoverPointTactic never hides between two picks: each think asks
    # for the state its pick names and the graph moves him straight there - aim to aim (the target crossing over, the
    # HighCenter rig's low sides after 2 s), a failed fire from the aim into the peek / the idle hide of the rig's
    # height, the hide or a peek straight into an aim, any pose into a side-step's approach. EA_CVD345=0 = not written
    if os.environ.get("EA_CVD345", "1") == "1":
        aims = ("stand_aim_left", "stand_aim_right", "crouch_aim_left", "crouch_aim_right", "crouch_aim_over")
        hides = ("crouch_hide", "stand_hide")
        peeks = ("crouch_peek_over", "crouch_peek_left", "crouch_peek_right", "stand_peek_left", "stand_peek_right")
        if a in aims and (b in aims or b in hides or b in peeks):
            return True
        if (a in hides or a in peeks) and b in aims:
            return True
        if a in peeks and b in hides:       # the peek of a failed fire, down into the idle hide of the rig's height
            return True
        if (a in CVD_HOLD or a in CVD_ENTER) and b in CVD_APPROACH:
            return True
    return (a, b) in CVD_SIDE or (b, a) in CVD_SIDE


_HD = {}


def _hand_dir(bank, skel, bones, h, yaw, last):
    """direction (deg, model space) of the hands' midpoint about the chest on a clip's first / last frame"""
    k = (h, yaw, last)
    if k not in _HD:
        _, frs = convert_clip(bank, bank.clip(h), skel, bones, yaw=yaw)
        T = mohskel.fk(bones, frs[-1] if last else frs[0])
        r, l = T["Bip01 R Hand"][3], T["Bip01 L Hand"][3]
        p = T["Bip01 Spine2"][3] if "Bip01 Spine2" in T else T["Bip01 Pelvis"][3]
        _HD[k] = math.degrees(math.atan2((r[1] + l[1]) / 2 - p[1], (r[0] + l[0]) / 2 - p[0]))
    return _HD[k]


def _cover_direct(stream, level, bank, skel, bones, files, rows, log=print):
    import zlib
    import eagraph
    g = None
    for gid, gg in eagraph.graphs(stream).items():
        cp = gg.core_poses()
        if 101 in cp and 1 in cp:
            g = gg
            break
    if g is None:
        return
    byh = {zlib.crc32(st["name"].encode("latin-1")) & 0xffffffff: st for st in g.states if st["name"]}
    mv = CVD_MOVE.setdefault(level, {})
    hold = {k: int(v, 16) for k, v in CVD_HOLD.items() if int(v, 16) in bank.clips}
    skipped = []
    for fr, to, h, _z in g.transitions:
        a, b = cp.get(fr), cp.get(to)
        if not a or not b or not _cvd_want(a, b) or h not in byh:
            continue
        t = g.node(byh[h]["tree"])
        op = (t or {}).get("op") or {}
        if eagraph.selectors_of(t) or op.get("kind") not in (None, "SequenceOperator"):
            if (t or {}).get("kind") != "AnimationOperation":
                skipped.append(byh[h]["name"])
                continue
        hs = [c for c in eagraph.clips_of(t)]
        if not hs or any(c not in bank.clips for c in hs):
            skipped.append(byh[h]["name"])
            continue
        # the turn: of 0 / +-90 / 180, the one that puts the hands' direction (about the chest, frame 0) on the hold of the
        # pose it leaves, and the last frame's on the hold of the pose it reaches (the hips read a crouched twist as a
        # turn: crouch_aim_over_TO_crouch_peek_over +62 by the hips, 0 by the hands). A run-in stays as it is (COVER3)
        yaw, err = 0.0, 0.0
        if a in hold:
            best = None
            for y in (0.0, 90.0, -90.0, 180.0):
                e0 = abs(_wrap(_hand_dir(bank, skel, bones, hs[0], y, False) - _hand_dir(bank, skel, bones, hold[a], 0.0, False)))
                e1 = abs(_wrap(_hand_dir(bank, skel, bones, hs[-1], y, True) - _hand_dir(bank, skel, bones, hold[b], 0.0, False))) if b in hold else 0.0
                if best is None or e0 + e1 < best[0]:
                    best = (e0 + e1, y)
            yaw = best[1]
        if b in hold:
            err = _wrap(_hand_dir(bank, skel, bones, hs[-1], yaw, True) - _hand_dir(bank, skel, bones, hold[b], 0.0, False))
        alias = "ea_cvd_%d_%d" % (fr, to)
        skc, _ = convert_chain(bank, ["%08x" % c for c in hs], skel, bones, yaw=yaw)
        files["models/human/ea_%s/anim/cvd_%d_%d.skc" % (level, fr, to)] = skc
        rows.append("%s		anim/cvd_%d_%d.skc" % (alias, fr, to))
        dist, du = 0.0, 0.0
        for c in hs:
            _, frs = convert_clip(bank, bank.clip(c), skel, bones, yaw=yaw)
            p0, p1 = frs[0]["Bip01 pos"], frs[-1]["Bip01 pos"]
            dist += math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * 0.52
            du += bank.clip(c)["duration"]
        mv["%s|%s" % (a, b)] = (alias, dist, du, err)
        log("eaanimconv: ealoco cover %-58s -> %s: %d clip(s), turned %+.0f, end off the %s hold %+.0f deg, %.0fu %.2f s" % (
            byh[h]["name"], alias, len(hs), yaw, b, err, dist, du))
    if skipped:
        log("eaanimconv: ealoco cover direct moves not written (a selector / random operand or a clip not in the bank): %s"
            % ", ".join(sorted(skipped)))


def build(stream, level, skd_bytes, files, log=print, stock=None):
    """write the clip sets as models/human/ea_<level>/anim/*.skc; returns the tik 'animations' block text"""
    import struct
    import easkin
    try:
        bank = eaanim.Bank(stream)
    except ValueError:
        return ""
    skel = easkin.skeleton(stream)
    bones = mohskel.read_skd_bones(skd_bytes)
    rows = []
    HELD_CLIPS.clear()
    rowclip = {}           # [eagaps] row index -> the clip it plays (the anim sound events are added at the end)
    clipinfo = {}          # [eafull r7] alias -> (seconds, travel forward, travel left)

    def put(alias, h, loop, yaw=0.0, objtag=None):
        if h not in bank.clips:
            return
        mmg = alias.startswith(("mmg_", "mmgp_", "mmgc_"))
        lat = (MMG_SIDE_POLE if alias.startswith(("mmgp_", "mmgc_")) else MMG_SIDE) if mmg else 0.0
        skc, frs = convert_clip(bank, bank.clip(h), skel, bones, yaw=yaw, fwd=MMG_FWD if mmg else 0.0, lat=lat,
                                objtag=objtag)
        if objtag and frs and "tag_weapon_right rot" in frs[0]:
            # the held object's frame relative to the hand, per frame, for the prop's own clip (HELD_CLIPS)
            HELD_CLIPS["ea_" + alias] = [(fr["tag_weapon_right pos"], fr["tag_weapon_right rot"]) for fr in frs]
        if loop:
            skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
        files["models/human/ea_%s/anim/%s.skc" % (level, alias)] = skc
        rows.append("ea_%s\t\tanim/%s.skc" % (alias, alias))
        rowclip[len(rows) - 1] = h
        if frs and "Bip01 pos" in frs[0]:
            # [eafull r7] length and pelvis travel (world units: the tiks' 0.52) for the rig entries / exits (RIG_IO_OUT)
            # [eafull r7] the clips stand in the rig's own frame (root motion against the bind pelvis, not re-based per
            # clip): +3 / +4 = where the pelvis ENDS against the model origin (the stand pelvis' -1.1 / 0.08 taken off)
            clipinfo[alias] = (bank.clip(h)["duration"], (frs[-1]["Bip01 pos"][0] - frs[0]["Bip01 pos"][0]) * 0.52,
                               (frs[-1]["Bip01 pos"][1] - frs[0]["Bip01 pos"][1]) * 0.52,
                               (frs[-1]["Bip01 pos"][0] + 1.1) * 0.52, (frs[-1]["Bip01 pos"][1] - 0.08) * 0.52)
        if alias.startswith("death_") and frs:
            # [eaanim r3] the pelvis over the ground from the model origin (as CVR_TRAVEL): end and furthest point
            d = [(f["Bip01 pos"][0] * 0.52, f["Bip01 pos"][1] * 0.52) for f in frs]
            DEATH_TRAVEL["ea_" + alias] = (d[-1], max(d, key=lambda v: v[0] * v[0] + v[1] * v[1]))
    # the idle, aim and fire grids list their points in the same order: all three take the idle clip's label
    idle = [int(x, 16) for x in MMG_GRID["idle"][0].split()]
    lab = [aim_label(bank, skel, h) if h in bank.clips else None for h in idle]
    centre = gun_yaw(bank, skel, bones, int(MMG_CENTRE, 16))
    for pre in ("mmg_", "mmgp_"):          # mmgp_: the disc's own MG42 on its pintle pole (eaprops), grip 2.3u right
        for state, (hs, loop) in MMG_GRID.items():
            for i, hx in enumerate(hs.split()):
                h = int(hx, 16)
                if h in bank.clips:
                    tag = lab[i] if state != "hit" and i < len(lab) and lab[i] else aim_label(bank, skel, h)
                    put("%s%s_%s" % (pre, state, tag), h, loop, gun_yaw(bank, skel, bones, h))
        for nm, hx in MMG_ONE.items():
            put(pre + nm, int(hx, 16), False, centre)
        if os.environ.get("EA_MMGTOWER", "1") == "1":
            put(pre + "death_tower", int(MMG_TOWER_DEATH, 16), False, centre)
            if int(MMG_TOWER_DEATH, 16) in bank.clips:
                _skc, _frs = convert_clip(bank, bank.clip(int(MMG_TOWER_DEATH, 16)), skel, bones, yaw=centre, fwd=MMG_FWD,
                                          lat=MMG_SIDE_POLE if pre == "mmgp_" else MMG_SIDE)
                _ch = sorted(_frs[0], key=lambda c: [b[0] for b in bones].index(c.rsplit(" ", 1)[0])
                             if c.rsplit(" ", 1)[0] in [b[0] for b in bones] else 999)
                _lie = None
                if int(MMG_ONE["death"], 16) in bank.clips:
                    _lie = convert_clip(bank, bank.clip(int(MMG_ONE["death"], 16)), skel, bones, yaw=centre, fwd=MMG_FWD)[1][-1]
                for _h, _fr in tower_landings(_frs, _lie):
                    _al = "%sdeath_tower_h%d" % (pre, _h)
                    files["models/human/ea_%s/anim/%s.skc" % (level, _al)] = mohskel.write_skc(1.0 / 30.0, _ch, _fr)
                    rows.append("ea_%s\t\tanim/%s.skc" % (_al, _al))
    # ea_mmgc_idle (the original's crouched aim pose) - written but NOT the original's MG crouch: the emulator's
    # crouched gunner at the church's nest 1 is the standing grid's aim-UP cells (z111/z113: the gunner drops the grip
    # to raise the muzzle; grid Y = pitch/40 with EA's sign, positive = up). Kept for a gun that truly sits too low.
    if MMG_CROUCH in bank.clips:
        put("mmgc_idle", MMG_CROUCH, True, gun_yaw(bank, skel, bones, MMG_CROUCH))
    for rig, hs in SCENES.items():
        for n, hx in enumerate(hs.split()):
            # [ea-scenes] the scene rigs' IDLE clips loop: their actor holds them until the Play (rig graph state IDLE)
            put("ics_%s_%d" % (rig, n + 1), int(hx, 16), (n == 0 and rig not in ("explainsplan", "partisanleadersaysgofight", "callsplayer"))
                or (rig, n) in (("explainsplan", 1), ("callsplayer", 3)),
                objtag=ICS_PROP.get(rig), yaw=ICS_TURN.get(rig, 0.0))
    if os.environ.get("EA_ICSPOSE", "1") == "1":
        for rig, sts in sorted(SCENE_POSES.items()):
            for st, hx in sorted(sts.items()):
                if int(hx, 16) in bank.clips:
                    put("ics_%s_p%s" % (rig, st), int(hx, 16), True, yaw=ICS_TURN.get(rig, 0.0))
                    SCENE_POSE_OUT.setdefault(level, {})["ea_ics_%s|%s" % (rig, st)] = "ea_ics_%s_p%s" % (rig, st)
    for rig, hs in SCENES_STATES.items():
        for n, hs_ in enumerate(hs.split()):
            hx, st = hs_.split(":")
            put("ics_%s_%d" % (rig, n + 1), int(hx, 16), st.endswith("IDLE"))
    # [eafull r7] (EA FIDELITY C330 / C331) the rig entry / exit definitions -> the clips of each named state, by the alias
    # that already plays that clip for that rig (a state clip not converted yet is written as ics_<rig>_x<clip>, held when
    # it is a single-frame pose); MMG / MMGTower -> ea_mmg_enter / exit
    if os.environ.get("EA_RIGIO", "1") == "1":
        try:
            import zlib
            import eagraph
            # the rig names (chunk id = crc32 of the name) stand in the level file's own name strings
            names = {zlib.crc32(s_) & 0xffffffff: s_.decode("latin-1")
                     for s_ in set(re.findall(rb"(?:amb_ics|RTR)_[A-Za-z0-9_]+", stream))}
            sc = eagraph.state_clips(stream)
            have = {}
            for i_, h_ in rowclip.items():
                have.setdefault(rows[i_].split("\t")[0][3:], h_)
            lines, done = [], set()
            for rd, r in rig_io(stream).items():
                nm = names.get(rd)
                states = {}
                for sid, sname, cl, sel in sc.get(r["graph"], []):
                    if sname:
                        states.setdefault(sname, cl)
                if nm and (nm.startswith("amb_ics_") or nm.startswith("RTR_")):
                    rig = nm.split("_")[-1].lower()
                    pre, key = "ics_%s_" % rig, "ea_ics_%s" % rig
                elif any(st_ == "ENTER" for st_ in [n_ for n_ in states]) and r["graph"] in (0x02bea96a, 0xae13bfa3):
                    pre, key = "mmg_", "ea_mmg"
                else:
                    continue        # cover / prone / grenade / melee / noncover: their entries are wired by their own code
                # [ea-scenes] the ACTION state too (|action): a point that holds its IDLE until Play goes ACTION, EXIT
                r["action"] = [zlib.crc32(b"ACTION") & 0xffffffff] if pre.startswith("ics_") else []
                for kind in ("entry", "exit", "action"):
                    for st in r[kind]:
                        sname = next((n_ for n_ in states if (zlib.crc32(n_.encode()) & 0xffffffff) == st), None)
                        if not sname:
                            continue
                        seq = []
                        for h_ in states[sname]:
                            al = next((a_ for a_, hh in have.items() if hh == h_ and a_.startswith(pre)), None)
                            if al is None and pre.startswith("ics_") and h_ in bank.clips:
                                al = "%sx%08x" % (pre, h_)
                                put(al, h_, bank.clip(h_)["duration"] < 0.05, yaw=ICS_TURN.get(key[7:], 0.0))
                                have[al] = h_
                            if al is None or al not in clipinfo:
                                seq = None
                                break
                            seq.append(al)
                        if not seq:
                            log("eaanimconv: rig %s %s %s: a clip is not converted, left out" % (nm, kind, sname))
                            continue
                        k_ = "%s|%s" % (key, sname.lower())
                        if k_ in done:
                            continue
                        done.add(k_)
                        lines.append('\tlevel.ea_rigIo["%s"] = %d' % (k_, len(seq)))
                        for j_, al in enumerate(seq):
                            t_, f_, l_, ef_, el_ = clipinfo[al]
                            lines.append('\tlevel.ea_rigIo["%s#%d"] = "ea_%s"\n\tlevel.ea_rigIo["%sT#%d"] = %.3f\n'
                                         '\tlevel.ea_rigIo["%sF#%d"] = %.1f\n\tlevel.ea_rigIo["%sL#%d"] = %.1f'
                                         % (k_, j_ + 1, al, k_, j_ + 1, t_, k_, j_ + 1, f_, k_, j_ + 1, l_))
                            lines.append('\tlevel.ea_rigIo["%sEF#%d"] = %.1f\n\tlevel.ea_rigIo["%sEL#%d"] = %.1f'
                                         % (k_, j_ + 1, ef_, k_, j_ + 1, el_))
            RIG_IO_OUT[level] = lines
            log("eaanimconv: rig entries / exits: %d data lines" % len(lines))
        except Exception as e_:
            log("eaanimconv: rig entries / exits not written: %r" % (e_,))
    # opt-in (EA_LOCO=1) until the engine build with "first definition wins" ships, then default on
    if stock is not None and os.environ.get("EA_LOCO", "1") == "1":
        for grp in LOCO_GROUPS:
            for suffix, hx in LOCO.items():
                alias = "%s_%s" % (grp, suffix)
                path, flags = _stock_alias(stock, alias)
                if not path or int(hx, 16) not in bank.clips:
                    continue
                sb = stock("models/human/animation/" + path)
                tgt = (_stock_speed(sb) if sb else 0.0) if LOCO_SPEED != "disc" else 0.0   # 0: the original speed
                skc, info = convert_loco(bank, bank.clip(int(hx, 16)), skel, bones, tgt)
                if not skc:
                    continue
                fn = "loco_%s" % alias
                files["models/human/ea_%s/anim/%s.skc" % (level, fn)] = skc
                rows.append("%s\t\tanim/%s.skc%s" % (alias, fn, ("\t" + flags) if flags else ""))
                log("eaanimconv: %s <- %s: original %.0f u/s, MOHAA %.0f u/s, played at %.2fx" % (
                    alias, hx, info["ea_speed"], info["target"], 1.0 / info["rate"]))
        if os.environ.get("EA_RUNVAR", "1") == "1":
            path, flags = _stock_alias(stock, "mp40_run_forward")
            sb = stock("models/human/animation/" + path) if path else None
            tgt = (_stock_speed(sb) if sb else 0.0) if LOCO_SPEED != "disc" else 0.0
            for k, hx in enumerate(RUNVAR):
                if int(hx, 16) not in bank.clips:
                    continue
                skc, info = convert_loco(bank, bank.clip(int(hx, 16)), skel, bones, tgt)
                if not skc:
                    continue
                fn = "loco_runvar%d" % (k + 1)
                files["models/human/ea_%s/anim/%s.skc" % (level, fn)] = skc
                rows.append("ea_lo_runvar%d\t\tanim/%s.skc%s" % (k + 1, fn, ("\t" + flags) if flags else ""))
                log("eaanimconv: ea_lo_runvar%d <- %s (RUN_VAR%d): original %.0f u/s" % (k + 1, hx, k + 1, info["ea_speed"]))
        # [animgaps-2] the original's run-while-aiming-aside clips (AIMRUN), turned so the gun points ahead; the same
        # speed rule as <group>_run_forward (they blend against it). EA_AIMRUN=0: none
        if os.environ.get("EA_AIMRUN", "1") == "1" and int(AIMRUN_REF, 16) in bank.clips:
            ref = hands_dir(bank, skel, bones, int(AIMRUN_REF, 16))
            for side, hx in AIMRUN.items():
                h = int(hx, 16)
                if h not in bank.clips:
                    continue
                yaw = ref - hands_dir(bank, skel, bones, h)
                for grp in AIMRUN_GROUPS:
                    path, _ = _stock_alias(stock, "%s_run_forward" % grp)
                    sb = stock("models/human/animation/" + path) if path else None
                    tgt = (_stock_speed(sb) if sb else 0.0) if LOCO_SPEED != "disc" else 0.0
                    skc, info = convert_loco(bank, bank.clip(h), skel, bones, tgt, yaw=yaw)
                    if not skc:
                        continue
                    fn = "aimrun_%s_%s" % (grp, side)
                    files["models/human/ea_%s/anim/%s.skc" % (level, fn)] = skc
                    rows.append("ea_%s_aimrun_%s\t\tanim/%s.skc\tautosteps_run" % (grp, side, fn))
                log("eaanimconv: aimrun_%s <- %s turned %+.0f deg (gun ahead, legs %+.0f deg off)" % (side, hx, yaw, yaw))
        # [eafull r2 2026-12-06] (EA FIDELITY C311) the walk's own aim-aside clips (bank: WALK's variants slot 3 WALK_AIM_LEFT
        # 74aabae6 / slot 4 WALK_AIM_RIGHT fc911912, as RUN_AIM_LEFT / RIGHT are RUN's): ea_<group>_aimwalk_<left|right>,
        # turned to WALK_AIM_FORWARD 37530c44's gun as the aimrun ones; anim/motionblend.scr blends them for a walk
        if os.environ.get("EA_LOCO3", "1") == "1" and int(AIMWALK_REF, 16) in bank.clips:
            ref = hands_dir(bank, skel, bones, int(AIMWALK_REF, 16))
            for side, hx in AIMWALK.items():
                h = int(hx, 16)
                if h not in bank.clips:
                    continue
                yaw = ref - hands_dir(bank, skel, bones, h)
                skc, info = convert_loco(bank, bank.clip(h), skel, bones, 0.0, yaw=yaw)
                if not skc:
                    continue
                for grp in AIMRUN_GROUPS:
                    fn = "aimwalk_%s_%s" % (grp, side)
                    files["models/human/ea_%s/anim/%s.skc" % (level, fn)] = skc
                    rows.append("ea_%s_aimwalk_%s\t\tanim/%s.skc\tautosteps_walk" % (grp, side, fn))
                log("eaanimconv: aimwalk_%s <- %s turned %+.0f deg" % (side, hx, yaw))
        for alias, (hx, loop) in list(STATIC.items()) + (list(STATIC_MORE.items()) if os.environ.get("EA_MORE", "1") == "1" else []):
            path, flags = _stock_alias(stock, alias)
            if not path or "random" in flags.lower() or int(hx, 16) not in bank.clips:
                continue
            skc, _ = convert_clip(bank, bank.clip(int(hx, 16)), skel, bones)   # root height kept: a crouch idle sits low
            if loop:
                skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
            sb = stock("models/human/animation/" + path)
            nf0 = _stock_frames(sb)
            blk = _stock_block(stock, alias, _stock_frames(skc) / float(nf0) if nf0 else 1.0)
            blk = STATIC_EVENTS.get(alias, blk)
            fn = "st_%s" % alias.lower()
            files["models/human/ea_%s/anim/%s.skc" % (level, fn)] = skc
            rows.append("%s\t\tanim/%s.skc%s%s" % (alias, fn, ("\t" + flags) if flags else "",
                                                   ("\n" + blk) if blk else ""))
            rowclip[len(rows) - 1] = int(hx, 16)
        # non-lethal hit reactions by location (same opt-in); stock aliases flagged 'random' keep the stock clips
        # (a random alias pools every definition, so ours would only be mixed in)
        for grp in LOCO_GROUPS:
            for suffix, hx in HITS.items():
                alias = "%s_%s" % (grp, suffix)
                path, flags = _stock_alias(stock, alias)
                if not path or "random" in flags.lower() or int(hx, 16) not in bank.clips:
                    continue
                skc, _ = convert_clip(bank, bank.clip(int(hx, 16)), skel, bones)
                fn = "hit_%s" % alias.lower()
                files["models/human/ea_%s/anim/%s.skc" % (level, fn)] = skc
                rows.append("%s\t\tanim/%s.skc%s" % (alias, fn, ("\t" + flags) if flags else ""))
    DEATH_TRAVEL.clear()
    for kind, hs in DEATHS.items():
        for n, hx in enumerate(hs.split()):
            put("death_%s_%d" % (kind, n + 1), int(hx, 16), False)
    # [animgaps-2] the original's grenade kick / throw-back (GRENADE_REACT), one chained clip each. EA_GR=0: none
    if os.environ.get("EA_GR", "1") == "1":
        for alias, (hs, evs) in GRENADE_REACT.items():
            if any(int(hx, 16) not in bank.clips for hx in hs):
                continue
            skc, starts = convert_chain(bank, hs, skel, bones)
            ev = sorted((starts[ci] + fr, cmd) for cmd, (ci, fr) in evs.items())
            blk = "\n\t{\n\t\tserver\n\t\t{\n" + "".join("\t\t\t%d\t%s\n" % (k, c) for k, c in ev) + "\t\t}\n\t}"
            files["models/human/ea_%s/anim/%s.skc" % (level, alias)] = skc
            rows.append("ea_%s\t\tanim/%s.skc%s" % (alias, alias, blk))
        # [eaclips102 2026-12-05] GRENADE_ENTER_ALERT_A (218db4a4, the stand aim A pose, 0.02 s) as its own clip: the
        # original enters the reaction through it, state to state, and the chains above start in the alert pose, so
        # anim/grenadekick.scr / grenadereturn.scr play it first and let the engine blend on into the chain (no in-clip
        # pop). Flag level.ea_anim["gre"] (eapack). EA_GR_ENTER=0: not written (EA FIDELITY C167)
        if os.environ.get("EA_GR_ENTER", "1") == "1" and 0x218db4a4 in bank.clips:
            skc, _ = convert_clip(bank, bank.clip(0x218db4a4), skel, bones)
            files["models/human/ea_%s/anim/gr_enter.skc" % level] = skc
            rows.append("ea_gr_enter\t\tanim/gr_enter.skc")
    # [eatactic] cover-point and turn clips (EA_COVER=0: none, the 0.7.62 output)
    if os.environ.get("EA_COVER", "1") == "1":
        done = {}
        for grp, wi in COVER_GROUPS.items():
            for what, (hs, hr, loop) in list(COVER.items()) + [(k, v) for k, v in COVER2.items() if os.environ.get("EA_COVER2", "1") == "1"]:
                if COVER_FIX_ON and (what in COVER_FIXFIRE or what in COVER_RAND):
                    continue                    # [ealeft] written below, from the graph's own operators
                h = int((hs, hr)[wi], 16)
                if h not in bank.clips:
                    continue
                key = (h, loop)
                if key not in done:
                    if COVER_TRAVEL and "2" in what and not loop:
                        skc, _ = convert_chain(bank, [(hs, hr)[wi]], skel, bones)
                    else:
                        skc, _ = convert_clip(bank, bank.clip(h), skel, bones)
                    if loop:
                        skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
                    fn = ("cv2_%s" if what in COVER2 else "cv_%s") % (what if hs == hr else "%s_%s" % (what, ("smg", "rifle")[wi]))
                    files["models/human/ea_%s/anim/%s.skc" % (level, fn)] = skc
                    done[key] = fn
                fn = done[key]
                blk = ""
                if what.endswith("fire"):
                    blk = "\n\t{\n\t\tserver\n\t\t{\n" + "".join("\t\t\t%d fire\n" % fr for fr in COVER_SHOTS[grp]) + "\t\t}\n\t}"
                rows.append("ea_cv_%s_%s\t\tanim/%s.skc%s" % (grp, what, fn, blk))
                rowclip[len(rows) - 1] = h
        # [animgaps-14] cover enter / exit and crouch corners (EA_COVER3=0: none)
        if os.environ.get("EA_COVER3", "1") == "1":
            mv = COVER3_MOVE.setdefault(level, {})
            for grp, wi in COVER_GROUPS.items():
                for what, (hs, hr, loop, turn) in COVER3.items():
                    if COVER_FIX_ON and (what in COVER_FIXFIRE or what in COVER_RAND):
                        continue                # [ealeft] written below
                    hx = (hs, hr)[wi]
                    h = int(hx, 16)
                    if h not in bank.clips:
                        continue
                    fn = "cv3_%s" % (what if hs == hr else "%s_%s" % (what, ("smg", "rifle")[wi]))
                    path = "models/human/ea_%s/anim/%s.skc" % (level, fn)
                    if path not in files:
                        yaw = 0.0
                        if turn:
                            hh = int(COVER3_HIDE[turn], 16)
                            yaw = (clip_heading(bank, bank.clip(hh), skel, 0.0) - clip_heading(bank, bank.clip(h), skel, 0.0) + 540.0) % 360.0 - 180.0
                        if loop:
                            skc, _ = convert_clip(bank, bank.clip(h), skel, bones)
                            skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
                        else:
                            skc, _ = convert_chain(bank, [hx], skel, bones, yaw=yaw)
                        files[path] = skc
                        if what.startswith(("enter", "exit")):
                            _, frs = convert_clip(bank, bank.clip(h), skel, bones, yaw=yaw)
                            a_, b_ = frs[0]["Bip01 pos"], frs[-1]["Bip01 pos"]
                            mv[what] = (math.hypot(b_[0] - a_[0], b_[1] - a_[1]), bank.clip(h)["duration"])
                    blk = ""
                    if what.endswith("fire"):
                        blk = "\n\t{\n\t\tserver\n\t\t{\n" + "".join("\t\t\t%d fire\n" % fr for fr in COVER_SHOTS[grp]) + "\t\t}\n\t}"
                    rows.append("ea_cv3_%s_%s\t\tanim/%s.skc%s" % (grp, what, fn, blk))
        # [ealeft] the cover states whose operator the old tables misread (COVER_FIXFIRE / COVER_RAND)
        if COVER_FIX_ON:
            def _cvfile(hx, loop):
                path = "models/human/ea_%s/anim/cvx_%s.skc" % (level, hx)
                if path not in files:
                    skc, _ = convert_clip(bank, bank.clip(int(hx, 16)), skel, bones)
                    if loop:
                        skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
                    files[path] = skc
                return "cvx_%s" % hx
            for grp, wi in COVER_GROUPS.items():
                for what, (fam, clips, loop) in COVER_RAND.items():
                    if fam == "cv3" and os.environ.get("EA_COVER3", "1") != "1":
                        continue
                    ok = [hx for hx in clips if int(hx, 16) in bank.clips]
                    wts = _rand_weights(stream, ok) if os.environ.get("EA_RANDW", "1") == "1" else None
                    for n, hx in enumerate(ok):
                        # [eaanim101] the graph's own weight (TIKI 'weight' = a weighted random alias), else an equal pick
                        fl_ = ("weight %d" % wts[hx]) if wts else "random"
                        rows.append("ea_%s_%s_%s%02d\t\tanim/%s.skc\t%s" % (fam, grp, what, n + 1, _cvfile(hx, loop), fl_))
                        rowclip[len(rows) - 1] = int(hx, 16)
                for what, (fam, smg, rifle) in COVER_FIXFIRE.items():
                    if fam == "cv3" and os.environ.get("EA_COVER3", "1") != "1":
                        continue
                    if wi == 0:
                        if any(int(hx, 16) not in bank.clips for hx in smg):
                            continue
                        fn = "cvx_%s" % "_".join(smg)
                        path = "models/human/ea_%s/anim/%s.skc" % (level, fn)
                        if path not in files:
                            files[path], _ = convert_chain(bank, smg, skel, bones)
                        shots = COVER_SHOTS[grp]
                    else:
                        if int(rifle, 16) not in bank.clips:
                            continue
                        fn = _cvfile(rifle, False)
                        shots = (0,)
                    blk = "\n\t{\n\t\tserver\n\t\t{\n" + "".join("\t\t\t%d fire\n" % fr for fr in shots) + "\t\t}\n\t}"
                    rows.append("ea_%s_%s_%s\t\tanim/%s.skc%s" % (fam, grp, what, fn, blk))
        for what, hx in TURNS.items():
            h = int(hx, 16)
            if h not in bank.clips:
                continue
            skc, _ = convert_clip(bank, bank.clip(h), skel, bones, unturn=True)
            files["models/human/ea_%s/anim/turn_%s.skc" % (level, what)] = skc
            rows.append("ea_turn_%s\t\tanim/turn_%s.skc" % (what, what))
        for what, (hx, loop) in (AGONY.items() if os.environ.get("EA_AGONY", "1") == "1" else ()):
            h = int(hx, 16)
            if h not in bank.clips:
                continue
            skc, _ = convert_clip(bank, bank.clip(h), skel, bones)
            if loop:
                skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
            files["models/human/ea_%s/anim/ag_%s.skc" % (level, what)] = skc
            rows.append("ea_ag_%s\t\tanim/ag_%s.skc" % (what, what))
    # [ealeft 2026-12-01] injured turns, crouch reloads, the injured throw release, the melee lift (EA_EALEFT=0: none)
    global MELEE_LIFT_S
    MELEE_LIFT_S = 0.0
    LAST_BANK_CLIPS.clear()
    if os.environ.get("EA_EALEFT", "1") == "1":
        for hx in TURNS_INJ.values():
            if int(hx, 16) in bank.clips:
                LAST_BANK_CLIPS[int(hx, 16)] = bank.clip(int(hx, 16))["duration"]
        for what, hx in TURNS_INJ.items():
            h = int(hx, 16)
            if h not in bank.clips:
                continue
            fn = "turni_%s" % hx
            path = "models/human/ea_%s/anim/%s.skc" % (level, fn)
            if path not in files:
                files[path], _ = convert_clip(bank, bank.clip(h), skel, bones, unturn=True)
            rows.append("ea_turni_%s\t\tanim/%s.skc" % (what, fn))
        for grp, hx in CROUCH_RELOAD.items():
            h = int(hx, 16)
            if h not in bank.clips:
                continue
            skc, _ = convert_clip(bank, bank.clip(h), skel, bones)
            files["models/human/ea_%s/anim/crl_%s.skc" % (level, grp)] = skc
            # the stand reload's stock event block (the rifle's hand swap), moved to the same point of this clip, as the
            # STATIC stand reloads have it; its stock 'sound' line goes in _anim_sounds (the disc's events replace it)
            blk = ""
            if stock is not None:
                st_alias = "kar98_reload" if grp == "rifle" else "mp40_reload"
                path, _f = _stock_alias(stock, st_alias)
                nf0 = _stock_frames(stock("models/human/animation/" + path)) if path else 0
                blk = _stock_block(stock, st_alias, _stock_frames(skc) / float(nf0) if nf0 else 1.0)
            rows.append("ea_crl_%s\t\tanim/crl_%s.skc%s" % (grp, grp, ("\n" + blk) if blk else ""))
            rowclip[len(rows) - 1] = h
        h = int(THROW_INJ, 16)
        if h in bank.clips:
            skc, _ = convert_clip(bank, bank.clip(h), skel, bones)
            files["models/human/ea_%s/anim/thri_release.skc" % level] = skc
            rows.append("ea_thri_release\t\tanim/thri_release.skc\n" + STATIC_EVENTS["grenade_throw"])
            rowclip[len(rows) - 1] = h
        if all(int(hx, 16) in bank.clips for hx in MELEE_CHAIN):
            skc, starts = convert_chain(bank, MELEE_CHAIN, skel, bones)
            files["models/human/ea_%s/anim/mel_chain.skc" % level] = skc
            rows.append("ea_melee\t\tanim/mel_chain.skc")
            rowclip[len(rows) - 1] = [(int(hx, 16), starts[i]) for i, hx in enumerate(MELEE_CHAIN)]
            MELEE_LIFT_S = starts[1] / 30.0
    # [eawire99 2026-12-03] the fixed-fire idle steps (fi_), the neck / injured hit reactions (frx_) and the stand reload
    # variants (srl_): FI_IDLE / FRX / SRL (FIDELITY C127-C129). EA_FIXEDFIRE=0: none
    if os.environ.get("EA_FIXEDFIRE", "1") == "1":
        nfi = 0
        for sets in FI_IDLE.values():
            for st in sets:
                for hx in st:
                    h = int(hx, 16)
                    fn = "fi_%s" % hx
                    path = "models/human/ea_%s/anim/%s.skc" % (level, fn)
                    if h not in bank.clips or path in files:
                        continue
                    skc, frs = convert_clip(bank, bank.clip(h), skel, bones)
                    files[path] = skc
                    rows.append("ea_fi_%s\t\tanim/%s.skc" % (hx, fn))
                    rowclip[len(rows) - 1] = h
                    for sfx, sg in (("_up", 1.0), ("_down", -1.0)):
                        files["models/human/ea_%s/anim/%s%s.skc" % (level, fn, sfx)] = pitch_frames(frs, bones, sg * FI_PITCH)
                        rows.append("ea_fi_%s%s\t\tanim/%s%s.skc" % (hx, sfx, fn, sfx))
                    nfi += 1
        for what, hx in FRX.items():
            for k, h_ in enumerate(hx if isinstance(hx, list) else [hx]):
                h = int(h_, 16)
                if h not in bank.clips:
                    continue
                fn = "frx_%s" % h_
                path = "models/human/ea_%s/anim/%s.skc" % (level, fn)
                if path not in files:
                    files[path], _ = convert_clip(bank, bank.clip(h), skel, bones)
                if isinstance(hx, list):
                    rows.append("ea_frx_%s%02d\t\tanim/%s.skc\trandom" % (what, k + 1, fn))
                else:
                    rows.append("ea_frx_%s\t\tanim/%s.skc" % (what, fn))
                rowclip[len(rows) - 1] = h
        for what, (hx, st_alias) in SRL.items():
            h = int(hx, 16)
            if h not in bank.clips:
                continue
            fn = "srl_%s" % hx
            path = "models/human/ea_%s/anim/%s.skc" % (level, fn)
            if path not in files:
                files[path], _ = convert_clip(bank, bank.clip(h), skel, bones)
            skc = files[path]
            # the stock reload's event block (sound, the rifle's hand swap) moved to the same point of this clip, as the
            # STATIC and crouch reloads have it; the disc's own sound events go in _anim_sounds
            blk = ""
            if stock is not None:
                sp, _f = _stock_alias(stock, st_alias)
                nf0 = _stock_frames(stock("models/human/animation/" + sp)) if sp else 0
                blk = _stock_block(stock, st_alias, _stock_frames(skc) / float(nf0) if nf0 else 1.0)
            rows.append("ea_srl_%s\t\tanim/%s.skc%s" % (what, fn, ("\n" + blk) if blk else ""))
            rowclip[len(rows) - 1] = h
        log("eaanimconv: fixed-fire idle steps %d (+ _up / _down at %+.0f deg), reactions %d, stand reloads %d" % (
            nfi, FI_PITCH, len([k for k in files if "/anim/frx_" in k]), len([k for k in files if "/anim/srl_" in k])))
    # [ea100 2026-12-04] the open-ground aim poses, their switches and the single shots (FS_*; FIDELITY C133) and the
    # cover throws (CVT; C134). EA_FIXSHOT=0 / EA_CVT=0: none
    FS_NEXT.pop(level, None)
    FS_LEN.pop(level, None)
    if FS_ON:
        def _frames(hxs):
            out = []
            for n, hx in enumerate(hxs):
                _, frs = convert_clip(bank, bank.clip(int(hx, 16)), skel, bones)
                if n < len(hxs) - 1 and len(frs) > 1:
                    frs = frs[:-1]
                out.extend(frs)
            return out

        def _skc(frs):
            order = [b[0] for b in bones]
            chans = sorted(frs[0], key=lambda c: order.index(c.rsplit(" ", 1)[0]) if c.rsplit(" ", 1)[0] in order else 999)
            return mohskel.write_skc(1.0 / 30.0, chans, frs)

        def _triple(alias, fn, frs, blk="", loop=False, rc=None):
            for sfx, sg in (("", 0.0), ("_up", 1.0), ("_down", -1.0)):
                skc = _skc(frs) if sg == 0.0 else pitch_frames(frs, bones, sg * FI_PITCH)
                if loop:
                    skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
                files["models/human/ea_%s/anim/%s%s.skc" % (level, fn, sfx)] = skc
                rows.append("%s%s\t\tanim/%s%s.skc%s" % (alias, sfx, fn, sfx, blk if sg == 0.0 else ""))
                if sg == 0.0 and rc is not None:
                    rowclip[len(rows) - 1] = rc
        fl = FS_LEN.setdefault(level, {})
        poses = set()
        for pose, hx in FS_HOLD.items():
            if int(hx, 16) in bank.clips:
                _triple("ea_fh_%s" % pose, "fh_%s" % hx, _frames([hx]), loop=True)
                poses.add(pose)
                if pose in FS_HOLD_MORE:        # [eaanim101] the script plays these holds only when they exist
                    fl["ea_fh_%s" % pose] = round(bank.clip(int(hx, 16))["duration"], 2)
        nshot = 0
        for kind, tab in FS_SHOT.items():
            for pose, hxs in tab.items():
                if pose not in poses or any(int(h, 16) not in bank.clips for h in hxs):
                    continue
                frs = _frames(hxs)
                for grp in (("rifle",) if kind == "rifle" else ("mp40", "thompson")):
                    shots = (0,) if kind == "rifle" else COVER_SHOTS[grp]
                    blk = "\n\t{\n\t\tserver\n\t\t{\n" + "".join("\t\t\t%d fire\n" % fr for fr in shots) + "\t\t}\n\t}"
                    _triple("ea_fs_%s_%s" % (grp, pose), "fs_%s_%s" % (grp if kind == "smg" else "rifle", "_".join(hxs)),
                            frs, blk=blk)
                    fl["ea_fs_%s_%s" % (grp, pose)] = round(sum(bank.clip(int(h, 16))["duration"] for h in hxs), 2)
                    nshot += 1
        edges = {}
        for (a, b), hx in FS_MOVE.items():
            if a in poses | {"sal", "cal"} and b in poses | {"sal", "cal"} and int(hx, 16) in bank.clips:
                _triple("ea_fpt_%s_%s" % (a, b), "fpt_%s" % hx, _frames([hx]), rc=int(hx, 16))
                fl["ea_fpt_%s_%s" % (a, b)] = round(bank.clip(int(hx, 16))["duration"], 2)
                edges.setdefault(a, []).append(b)
        nrec = 0
        if os.environ.get("EA_FS101", "1") == "1":
            for (a, b), hx in FS_RECOVER.items():
                if int(hx, 16) in bank.clips:
                    _triple("ea_fpt_%s_%s" % (a, b), "fpt_%s" % hx, _frames([hx]), rc=int(hx, 16))
                    fl["ea_fpt_%s_%s" % (a, b)] = round(bank.clip(int(hx, 16))["duration"], 2)
                    nrec += 1
        log("eaanimconv: fixed-fire hit recoveries / throws from a pose %d" % nrec)
        nxt = FS_NEXT.setdefault(level, {})
        nodes = sorted(set(edges) | {b for v in edges.values() for b in v})
        for src in nodes:                       # breadth first: the first hop of the shortest route to every pose
            first, q = {src: None}, [src]
            while q:
                u = q.pop(0)
                for v in sorted(edges.get(u, ())):
                    if v not in first:
                        first[v] = v if u == src else first[u]
                        q.append(v)
            for dst, hop in first.items():
                if dst != src:
                    nxt["%s|%s" % (src, dst)] = hop
        log("eaanimconv: fixed-fire aim poses %d, shots %d, pose switches %d (routes %d)" % (
            len(poses), nshot, sum(len(v) for v in edges.values()), len(nxt)))
    if os.environ.get("EA_CVT", "1") == "1":
        st0 = None
        if stock is not None:
            st0 = _stock_alias(stock, "grenade_pullout")
        ncvt = 0
        for what, (hs, hr, hand) in CVT.items():
            if int(hs, 16) not in bank.clips or int(hr, 16) not in bank.clips:
                continue
            fn = "cvt_%s" % what
            # the pull and the release as one clip with the pelvis travel kept in the pelvis (no root motion: the release
            # leans him 13-38u out over / round the cover and the next cover pose takes him back; he never leaves his spot)
            _, fa = convert_clip(bank, bank.clip(int(hs, 16)), skel, bones)
            _, fb = convert_clip(bank, bank.clip(int(hr, 16)), skel, bones)
            frs = fa[:-1] + fb
            starts = [0, len(fa) - 1]
            order = [b[0] for b in bones]
            chans = sorted(frs[0], key=lambda c: order.index(c.rsplit(" ", 1)[0]) if c.rsplit(" ", 1)[0] in order else 999)
            skc = mohskel.write_skc(1.0 / 30.0, chans, frs)
            files["models/human/ea_%s/anim/%s.skc" % (level, fn)] = skc
            nf = _stock_frames(skc)
            ev = []
            if hand == "R":
                ev.append("\t\t\t3\tweaponcommand mainhand attachtohand offhand\n")
            ev.append("\t\t\t%d\tfire_grenade\n" % (starts[1] + 1))
            ev.append("\t\t\t%d\tweaponcommand mainhand attachtohand mainhand\n" % max(starts[1] + 2, nf - 1))
            blk = "\n\t{\n\t\tserver\n\t\t{\n" + "".join(ev) + "\t\t}\n\t}"
            rows.append("ea_cvt_%s\t\tanim/%s.skc%s" % (what, fn, blk))
            rowclip[len(rows) - 1] = int(hr, 16)
            FS_LEN.setdefault(level, {})["ea_cvt_%s" % what] = round(
                bank.clip(int(hs, 16))["duration"] + bank.clip(int(hr, 16))["duration"], 2)
            FS_LEN[level]["ea_cvt_%s@rel" % what] = round((starts[1] + 1) / 30.0, 2)
            ncvt += 1
        log("eaanimconv: cover grenade throws %d" % ncvt)
    # [eaanim 2026-12-02] the cover point's own hit and death reactions (eagraph.cover_reactions: CoverPoint.aso
    # HIT_REACT / DEATH_REACT by the man's core pose, then by hit location / the rig's open side). Aliases, named with
    # the graph's own pose names: ea_cvr_<pose>_hit<a|b|c> (playCorrectCoverBodyReact operand: a = head / neck, b =
    # body, c = legs), ea_cvr_<pose>_death<a|b> (b = the open side for the stand aims), ea_cvr_explode (random pair).
    # Played by anim/ea_cover.scr (painhandler while he holds a cover pose) and maps/coop_ea_1_11.scr::ea_death_pick
    # (eaanim-mod; level.ea_anim["cvr"]; FIDELITY C116). EA_CVR=0: none
    if os.environ.get("EA_CVR", "1") == "1":
        import eagraph
        cr = eagraph.cover_reactions(stream)
        CVR_ALIASES.clear()
        CVR_TRAVEL.clear()
        trav = {}
        if cr:
            def _cvr(h):
                path = "models/human/ea_%s/anim/cvr_%08x.skc" % (level, h)
                if path not in files:
                    files[path], frs = convert_clip(bank, bank.clip(h), skel, bones)
                    # the pelvis over the ground from the MODEL origin (= the actor's origin, his cover spot): the
                    # hold pose's own lean out of a corner counts too
                    d = [(f["Bip01 pos"][0] * 0.52, f["Bip01 pos"][1] * 0.52) for f in frs]
                    trav[h] = (d[-1], max(d, key=lambda v: v[0] * v[0] + v[1] * v[1]))
                return "cvr_%08x" % h
            n0 = len(rows)
            for kind in ("hit", "death"):
                for pose, (sel, ops) in sorted(cr[kind].items()):
                    for oi, clips in enumerate(ops):
                        ok = [h for h in clips if h in bank.clips]
                        stem = "ea_cvr_%s_%s%s" % (pose, kind, "abc"[oi])
                        if ok:
                            CVR_ALIASES.append(stem)
                            if kind == "death":
                                for h in ok:
                                    _cvr(h)
                                # a random pair: the member that travels furthest stands for both
                                CVR_TRAVEL[stem] = max((trav[h] for h in ok), key=lambda t: t[1][0] ** 2 + t[1][1] ** 2)
                        if len(ok) == 1:
                            rows.append("%s\t\tanim/%s.skc" % (stem, _cvr(ok[0])))
                            rowclip[len(rows) - 1] = ok[0]
                        for k, h in enumerate(ok if len(ok) > 1 else ()):
                            rows.append("%s%02d\t\tanim/%s.skc\trandom" % (stem, k + 1, _cvr(h)))
                            rowclip[len(rows) - 1] = h
            ok = [h for h in cr["explosion"] if h in bank.clips]
            if ok:
                CVR_ALIASES.append("ea_cvr_explode")
                for h in ok:
                    _cvr(h)
                CVR_TRAVEL["ea_cvr_explode"] = max((trav[h] for h in ok), key=lambda t: t[1][0] ** 2 + t[1][1] ** 2)
            for k, h in enumerate(ok):
                rows.append("ea_cvr_explode%02d\t\tanim/%s.skc\trandom" % (k + 1, _cvr(h)))
                rowclip[len(rows) - 1] = h
            log("eaanimconv: cover reactions (graph %08x): %d aliases, %d clips" % (
                cr["graph"], len(rows) - n0, len([k for k in files if "/anim/cvr_" in k and "/ea_%s/" % level in k])))
    # [ealoco 2026-12-03] the Locomotion graph's starts, stops, steps and walk / run switches (LOCO_MOVES). EA_LOCO2=0: none
    if os.environ.get("EA_LOCO2", "1") == "1":
        try:
            _loco_moves(stream, level, bank, skel, bones, files, rows, log)
            _cover_direct(stream, level, bank, skel, bones, files, rows, log)
        except Exception as e:      # never fail the conversion: the men keep the stock start / stop
            log("eaanimconv: locomotion moves skipped (%s)" % e)
    _anim_sounds(stream, level, rows, rowclip, log)
    log("eaanimconv: %d clips -> models/human/ea_%s/anim" % (len(rows), level))
    return "animations\n{\n\t$path models/human/ea_%s\n%s\n}\n" % (level, "\n".join("\t" + r for r in rows))
