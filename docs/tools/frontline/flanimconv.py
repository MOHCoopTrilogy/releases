#!/usr/bin/env python3
"""Frontline clips (flanim) -> MOHAA .skc for the converted disc characters (flchar). Our own code, stdlib only; runs
on the PLAYER's PC inside the converter, output only into the player's own converted pak.

Retargeting (2026-11-15, the European Assault route: docs/tools/ea/eaanimconv.py): flchar.repose() carries each
Frontline bone group from the disc bind pose onto the stock standing pose P by a rotation R (MOHAA axes). A disc clip
turns a disc joint by D(t) = G(t) G(bind)^-1 (G = the joint's model-space rotation; disc model axes: faces +y, left -x).
The stock bone that carries that joint's vertices turns by D'(t) R^-1 from its P frame (D' = D in MOHAA's axes):
its rows at t are that rotation applied to its P rows. Channels are written the way the engine reads them (mohskel:
row-vector, local = global * parent^-1; the legs as their foot IK target in model space). Bone lengths are the stock
skeleton's own; only the pelvis moves, by the disc pelvis' own translation scaled to the skin (flchar's girth scale s).

Poses are written 1:1 at the clip's own rate (4 ticks of 60 Hz = 15 per second); the engine interpolates between them
as the original did.

The scripted scenes are written under their own aliases fl_a<id> (fl_a<id>_<n> for the alternatives of one id), in
the disc character's tik (flchar.build), so the mission script plays them by name. A scene clip keeps its root
travel and turn in the pose (the thrown riders fly off the jeep; the actor's origin stays where the script put it).
Gate: a definition gets the block only when it is listed in OWN_ANIM (empty = converter output byte-identical).
"""
import math
import os
import struct

import flanim
import flchar
import mohskel

# definitions (flchar hashes) whose tik carries the disc's own clips; "*" = every placed definition (the
# decodeaudit 2026-11-22 "Everything" pass: the scene clips go in; the mission script plays them by name, a
# coop_flOwnAnim 0 server keeps the stock poses). Empty = converter output byte-identical to the old one.
OWN_ANIM = {"*"}


def own(h):
    return "*" in OWN_ANIM or h in OWN_ANIM


# [decodeaudit 2026-11-22, gap 17] a clip's movement-sound opcodes -> the stock cgame commands that pick the sound by
# the surface under the man (cg_commands.cpp footstep / landing).
# [sndwire100 2026-12-04, bug-12107] the action is op + ARG - 0xca01 (flaudio.mov_action; the sender 0x80190, trace-
# confirmed on xemu: fltrace99 r1_lane), not op - 0xca01: 0xca00 + n = action n - 1 (4..8 the surface steps, 9 the
# landing: step_sets' selector 0x773), 0xca0a + 1..9 = actions 10..18 and 0xca00 + 1..3 = 0..2 = the BODY set 0x6ff
# (not a landing), 0xca13 + 1 / 2 = 19 / 20 = body slots that are EMPTY in both banks (silent on the disc: no more kit
# rattle there, no bodyfall), 0xca18 / 0xca1e + n = the big action set 0x1c74. Body / big actions play the alias
# fl<l>_mv<KK> (KK = the lowest action with the same live samples, flaudio.mov_actions), written by flpack._footsteps
# for every key in MOV_USED; MOV_LIVE[level] = mov_actions of the level's MovBnk (flchar fills it before build).
# FL_MOVSND=0: no body / big sounds. Feet: the argument is part of the action, so the foot is left (loco_events
# alternates).
MOV_LIVE = {}
MOV_USED = {}


def mov_snd(level, a):
    if not level or os.environ.get("FL_MOVSND", "1") != "1":
        return None
    m = (MOV_LIVE.get(level) or {}).get(a)
    if not m:
        return None
    MOV_USED.setdefault(level, {})[m["key"]] = m
    return "sound fl%s_mv%02d" % (level.replace("_", ""), m["key"])


def step_cmd(op, arg, level=None):
    if not 0xca00 <= op <= 0xca01 + 100:
        return None
    import flaudio
    a = flaudio.mov_action(op, arg)
    if a is None:
        return None
    if 4 <= a <= 8:
        return 'footstep "Bip01 L Foot" %s' % ("run" if a >= 7 else "walk")
    if a == 9:
        return "landing 0.6"
    return mov_snd(level, a)

# [decodeaudit r100, senders 2] a clip's sound opcodes: c80f n = row n of <l>animSnd.som (the PLAYSOUND player; flpack
# _anim_sounds writes the alias fl<l>_anim<n>); c806 n = AEMS module 6 of GunBnk (event n + 0x65 -> BNK slot 66 + n, the
# soldiers' weapon-handling foley) - written only for the n in foley (the caller's live slots), since an empty slot
# plays nothing on the disc. On 1_1 the converted clips carry one: 6507 frame 0 c80f 2 (the gunner's line)
# [flwire99 2026-12-03] the foley alias is fl<l>_foley<NN>, two digits: MOHAA's random pick takes every alias that
# STARTS with the played name (fl11_foley1 would also draw fl11_foley14). FOLEY_USED[level] = the n a converted clip
# carries, for flpack._foley_sounds (only those become aliases)
FOLEY_USED = {}


def snd_cmd(level, op, n, foley=()):
    pre = "fl%s" % level.replace("_", "")
    if op == 0xc80f:
        return "sound %s_anim%d" % (pre, n)
    if op == 0xc806 and n in foley:
        FOLEY_USED.setdefault(level, set()).add(n)
        return "sound %s_foley%02d" % (pre, n)
    return None


def anim_sound_ops(emt_bytes, level):
    """{(op, n)} of the c806 / c80f opcodes in the clips build() converts for this level"""
    emt = flanim.Emt(emt_bytes)
    out = set()
    fsm_ = sorted({i for _c, (lv_, ids_) in FSM.items() if level in lv_.split() for i in ids_})    # [flbulk]
    for aid in list(SCENES) + list(globals().get("SCENES_LEVEL", {}).get(level, {})) + fsm_:    # SCENES_LEVEL: per-level additions
        a = emt.anims.get(aid)
        if not a:
            continue
        for ci, _w, _p in a["variants"]:
            for kind_, v_, _t in emt.events(ci):
                if kind_ == "op" and v_[0] in (0xc806, 0xc80f) and not isinstance(v_[1], tuple):
                    out.add((v_[0], v_[1]))
    return out


# stock bone <- the disc joint whose motion it carries (flchar.FL_TO_BIP's primary joint per stock bone)
PRIMARY = {"Bip01 Pelvis": "Hip", "Bip01 Spine": "spine1", "Bip01 Spine1": "spine2", "Bip01 Spine2": "chest",
           "Bip01 Neck": "neck1", "Bip01 Head": "head"}
for _s in "LR":
    PRIMARY.update({"Bip01 %s Clavicle" % _s: "scapula_" + _s, "Bip01 %s UpperArm" % _s: "uparm_" + _s,
                    "Bip01 %s Forearm" % _s: "loarm_" + _s, "Bip01 %s Hand" % _s: "hand" + _s,
                    "Bip01 %s Thigh" % _s: "thigh_" + _s, "Bip01 %s Calf" % _s: "calf_" + _s,
                    "Bip01 %s Foot" % _s: "ankle_" + _s, "Bip01 %s Toe0" % _s: "toe_" + _s})

C3 = [[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]      # disc model axes -> MOHAA's ((x, y, z) -> (y, -x, z))
I3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]

# the scripted scenes of 1_1 (ids from the emulator traces, H:/hzm_work/ref_xemu/TRACE_*.md): id -> loops
SCENES = {
    # jeep crew (TRACE_jeep / _wreck): ride loops driver 6500, passenger 6502, gunner 6504; thrown 6501 / 6503 /
    # 6505; the gunner's wounded loop 6506 and his push-up / rise 6507; 6508; bumps 6509-6511
    6500: True, 6501: False, 6502: True, 6503: False, 6504: True, 6505: False, 6506: True, 6507: False,
    6508: False, 6509: False, 6510: False, 6511: False,
    # interrogation (TRACE_interrogation): officer 903 / 900 idle, 2201 / 2209 idles, 2221 hit, 8301 death; victim 901
    900: True, 901: True, 903: False, 2201: True, 2209: True, 2221: False, 8301: False,
    # talkers (TRACE_germans): talker 14397, listener 14419 / 14423, notice 14140, combat 14051
    14397: True, 14419: True, 14423: True, 14140: False, 14051: False,
    # the Soldier_Say* shout (state 79 PLAYANIMATION 14228, with the line)
    14228: False,
    # MG nest crew (TRACE_mg_ambush_end): gunner 784 / 826 loops, 776 / 777 / 769 transitions; feeder 770 / 771 /
    # 778 / 779; lead 775 / 774 / 767 / 764 / 765 / 773
    784: True, 826: True, 776: False, 777: False, 769: False, 770: True, 771: False, 778: False, 779: False,
    775: True, 774: False, 767: True, 764: False, 765: False, 773: False,
}

# [anvil fx13 2026-11-23] per-level additions, converted only for that level (1_1 output unchanged): 1_3 SoldierA_Roamer
# b1 state 757 / 758 PLAYANIMATION(560, 27, 0) on message 147 (trigger 50) / 168 / 198 - emt_1_3 anim 560 = clip 107,
# 37 poses x 4 ticks (2.4 s), root motion: a 2 m run-up, take-off at tick 36, apex +0.77 m, landing 5.4 m on (a running
# leap across a gap)
# [fx13 r2] + the alarm user's clips: b1 state 960 (GETRANDOMINTEGER(0, 99) < 49 -> 962) plays 14109 (clip 1249, ring
# marker 0xc804 at tick 36), else 963 plays 14105 (clip 867, marker at tick 28), once each
# [nij31 pass 3] 3_1: Captain Tarver's own clips - Captain_Tarver_Intro b1 PLAYANIMATION(6255 / 6252 / 6253 / 6251 / 6254,
# 26, 0) and Captain_Tarver_Idle b1 (6251 ..., 8300); the class re-issues a clip on its completion event 26 (counted
# repeats of 6251), so none is a loop here
SCENES_LEVEL = {"1_3": {560: False, 14109: False, 14105: False},
                "3_1": {6251: False, 6252: False, 6253: False, 6254: False, 6255: False, 8300: False}}


# [animgaps-6 2026-11-30] the walk sets (FIDELITY AN1): SoldierA_Roamer's path mode (m11 == 3) picks a set by cue
# (L03f2: set -> start m15 / LOOP m17 / stop m18 state); each loop state plays one of two ids by m32, and m32 = 1 when
# his weapon class is 5 (L0104 of m29.f22: the Walther P38 1e78ab5f and four more hashes; bi_3d(10) / (3) switch it
# later): the 2xxx clips carry the gun one-handed at the side, the 14xxx clips hold a long gun in both hands (hand
# positions, H:/hzm_work/animgaps6/tools/probe_walk.py). Written as locomotion loops fl_w<id>: the clip's travel over
# one cycle leaves the body channels and goes into the frame deltas (the engine moves the man by them), at the disc's
# own speed. Played by anim/walk.scr / runto_*.scr through anim/fl_walk.scr for a man with self.fl_walkset.
# FL_LOCO=0: none (the tik is unchanged).
LOCO = (2249, 14210, 2241, 14174, 2242, 14175, 2240, 14176, 2243, 14177, 2244, 14178, 2245, 14179, 2246, 14180,
        2247, 14106, 14181, 14139, 14079, 14189, 14190, 14191, 14192, 14148, 14149, 14150, 14151, 14152,
        # sets 21 / 22: the walk-variant machine (state 733 and 735-753: walks and short pauses)
        2167, 14212, 2150, 14213, 2151, 14214, 2152, 14215, 2153, 14216, 2154, 14217, 2155, 14218, 2156, 14219,
        2157, 14220, 2158, 14221, 2159, 14222, 2160, 14223, 2161, 14224, 2162, 14225, 2163, 14226)
# [animgaps-6] the standing idle of an unalerted man (b1 states 2-8: 14323 x random 5..20, then 5 % 14320 -> 14322 x
# 2..10 -> 14302, 15 % 14326, 30 % 14321; anim/fl_walk.scr::idle). Written as fl_w<id> with zero deltas, no loop flag
IDLE = (14323, 14320, 14322, 14302, 14326, 14321,
        # [animgaps-13 2026-12-01] the ALERT idle (b1 states 16-38: 14324 the move into alert once, 14325 loop, variants
        # 14314-14316 / 14317-14319 / 14303 + 14306-14308, 14327 + 14309-14310, 14304-14305 / 14311-14313) and the CURIOUS
        # idle (states 62-71: 14112 loop, the lean-outs 14218-14220 left / 14221-14223 right); all in place (<= 0.08 m)
        14324, 14325, 14314, 14315, 14316, 14317, 14318, 14319, 14303, 14306, 14307, 14308, 14327, 14309, 14310,
        14304, 14305, 14311, 14312, 14313, 14112, 14218, 14219, 14220, 14221, 14222, 14223,
        # [animgaps-13] attacking from a disc cover point (b1 states 180-223): corner wall-right 14160 hide / 14161 out /
        # 14162 back (pistol 14208), corner wall-left 14153 / 14154 / 14155 (pistol 14204), low cover 14483 / 14484 down,
        # 14453 hide, 14457 up / 14459 down (pistol 14465, 14463 / 14464, 14460 / 14462); in place (<= 0.26 m lean)
        14160, 14161, 14162, 14153, 14154, 14155, 14208, 14204, 14483, 14484, 14453, 14457, 14459, 14465, 14463, 14464,
        14460, 14462,
        # [flgaps 2026-12-01] ALERT at a disc cover point (b1 states 90-179, ordered by b0 state 55 via event 123; FL AN21):
        # corner wall-right looks 14163-14168, sniper scope 14196-14198, pistol 14205-14207; corner wall-left 14156-14159,
        # sniper 14193-14195, pistol 14201-14203; low cover entry 14128 (no weapon class), up / look / down 14454-14456,
        # 14458, the long looks 14199 / 14200, pistol 14461. In place (leans)
        14163, 14164, 14165, 14166, 14167, 14168, 14196, 14197, 14198, 14205, 14206, 14207,
        14156, 14157, 14158, 14159, 14193, 14194, 14195, 14201, 14202, 14203,
        14128, 14454, 14455, 14456, 14458, 14199, 14200, 14461)
# [animgaps-7 2026-11-30] weapon handling clips of SoldierA_Roamer (the 0xc806 GunBnk foley marks them; FIDELITY AN4),
# written like IDLE (in place, no loop): the long-gun reload stand / crouch / prone 14002 / 14009 / 14013 (c806 14 15
# 18..), the pistol reload 2202 / 2204 / 2206 (c806 38-40), the second long-gun family reload 14032 / 14034 / 14145
# (c806 41-43), the bolt-gun shot + rechamber stand / crouch / prone 14003 / 14011 / 14017 (c805, c806 14 15 16)
HANDLING = (14002, 14009, 14013, 2202, 2204, 2206, 14032, 14034, 14145, 14003, 14011, 14017,
            # [animgaps-9 2026-11-30] the second long-gun reloads 14028 / 14029 / 14030 (FIDELITY AN4: the reload played
            # straight from the fire clip when the shot emptied the gun - 14001 / 14004-14007 -> 14028, 14008 -> 14029 in
            # the original's traces; 14002 follows the rebolt 14003), and the melee strikes 14053 long gun / 14052 magazine
            # gun / 14051 pistol (both hands lunge the gun forward, 0xc80c = the contact frame; FIDELITY AN6)
            14028, 14029, 14030, 14053, 14052, 14051,
            # [animgaps-10 2026-11-30] the grenade throw (FIDELITY AN7): SoldierA_Roamer states 233-236 (long gun; the
            # pistol chains 492-495 / 594-597 play the same clips) 2257 gun to the left hand / 2263 pull (0xc80a = the
            # grenade in hand, event 167) / 2264 throw (0xc804 = the release, event 125 -> DETACHFROMSOLDIER(1, 0)) /
            # 2277 rearm; states 345-348 (magazine gun) 2258 / 2267 / 2268 / 2278
            2257, 2263, 2264, 2277, 2258, 2267, 2268, 2278)
# [animgaps-9] sets 17 / 18 run-fire variants (states 722 / 724): a server 'fire' at each 0xc804 frame (FIDELITY AN1 a)
RUNFIRE = (14191, 14190)
# [animgaps-10] the throw's server frame commands (as the stock human_grenade.tik: grenade_pullout puts the gun in the
# off hand, grenade_throw 'fire_grenade', grenade_weapon_rearm puts it back): "end" = the clip's last frame
THROW_SRV = {2257: (("end", "weaponcommand mainhand attachtohand offhand"),),
             2264: ((0xc804, "fire_grenade"),),
             2277: (("end", "weaponcommand mainhand attachtohand mainhand"),),
             # 2258 / 2278: the magazine-gun throw keeps the gun in the RIGHT hand and throws with the left (2267 handL
             # rises to 1.25 m, handR stays on the gun) - no hand change (film animgaps10/out/game_c5_1_3: moving it put
             # the MP40 in the throwing hand)
             2268: ((0xc804, "fire_grenade"),)}
THROW = (2257, 2263, 2264, 2277, 2258, 2267, 2268, 2278)


def convert_loco(emt, ci, skl, B, bones, aid=None):
    """(.skc bytes, info) of one disc walk / run cycle as a looping locomotion clip: the root travel of the cycle (the
    n poses are ticks 0 .. (n-1) x frame_time; the next cycle starts one frame_time after the last) is taken out of
    Bip01 pos and the model-space foot targets and written as n equal frame deltas"""
    skc, frames = convert_clip(emt, ci, skl, B, bones, keep_root=True, aid=aid)
    n = len(frames)
    if n < 2:
        return None, None
    p0, p1 = frames[0]["Bip01 pos"], frames[-1]["Bip01 pos"]
    tr = ((p1[0] - p0[0]) * n / (n - 1.0), (p1[1] - p0[1]) * n / (n - 1.0))
    out = []
    for f, ch in enumerate(frames):
        k = f / float(n)
        c2 = dict(ch)
        for name, v in ch.items():
            if name == "Bip01 pos" or name.endswith(" Foot pos"):
                c2[name] = (v[0] - tr[0] * k, v[1] - tr[1] * k, v[2], v[3])
        out.append(c2)
    info = emt.clip_info(ci)
    ft = info["frame_time"] / flanim.TICKS_PER_SECOND
    chans = sorted(out[0], key=lambda c: [b[0] for b in bones].index(c.rsplit(" ", 1)[0])
                   if c.rsplit(" ", 1)[0] in [b[0] for b in bones] else 999)
    skc = mohskel.write_skc(ft, chans, out, flags=0x20, deltas=[(tr[0] / n, tr[1] / n, 0.0)] * n)
    return skc, {"n": n, "ft": ft, "travel": math.hypot(*tr), "speed": math.hypot(*tr) / (n * ft)}


def convert_motion(emt, ci, skl, B, bones, aid=None, root_fix=None):
    """[animgaps-7] (.skc bytes, info) of one disc clip that plays ONCE and moves the man (a walk / run start or stop,
    a death): the root's ground travel at each pose leaves Bip01 pos and the model-space foot targets and goes into
    that frame's delta (frame 0: none), so the engine carries the entity exactly as the disc carries the man. Not
    looping. [animgaps-13] root_fix(k, root) -> root: a per-pose change of the disc root (the turn-fire residual yaw)"""
    skc, frames = convert_clip(emt, ci, skl, B, bones, keep_root=True, aid=aid, root_fix=root_fix)
    n = len(frames)
    if n < 2:
        return None, None
    p0 = frames[0]["Bip01 pos"]
    out, deltas, prev = [], [], (0.0, 0.0)
    for ch in frames:
        r = (ch["Bip01 pos"][0] - p0[0], ch["Bip01 pos"][1] - p0[1])
        c2 = dict(ch)
        for name, v in ch.items():
            if name == "Bip01 pos" or name.endswith(" Foot pos"):
                c2[name] = (v[0] - r[0], v[1] - r[1], v[2], v[3])
        out.append(c2)
        deltas.append((r[0] - prev[0], r[1] - prev[1], 0.0))
        prev = r
    info = emt.clip_info(ci)
    ft = info["frame_time"] / flanim.TICKS_PER_SECOND
    chans = sorted(out[0], key=lambda c: [b[0] for b in bones].index(c.rsplit(" ", 1)[0])
                   if c.rsplit(" ", 1)[0] in [b[0] for b in bones] else 999)
    skc = mohskel.write_skc(ft, chans, out, flags=0, deltas=deltas)
    return skc, {"n": n, "ft": ft, "travel": math.hypot(*prev), "secs": (n - 1) * ft}


# [flgaps 2026-12-01] SoldierA_Balcony's death (1_3 b1 state 957: DISABLECOLLISION, SETGRAVITY(0) -> 1094 14378 (the hit,
# 3.07 s) -> 1 % 1095 14379 (he dies on the balcony) / 99 % 1096 14380 (over the rail: 1.96 m forward, 1.2 m down), on
# its end SENDEVENTSELF(37, 14) = voice event 9 (the falling scream) and SETGRAVITY(1) -> 1097 14381 looped until he
# lands (event 133) -> 1098 14382). The engine's own balcony death (Actor::Think_BalconyKilled) is the same machine:
# death_balcony_intro along a precomputed fall path (no collision), death_balcony_loop while falling, _outtro on
# landing. Written for any level whose clip file has them: intro = 0.65 s of 14378's first pose (CalcFallPath starts
# the intro at 0.65 s minus his walk to the rail and moves him by the clip's own deltas only after 0.65 s) + 14378 +
# 14380; fl_balcd = 14378 + 14379 for a death with no fall path (anim/killed.scr). FL_BALCONY=0: none
BALCONY = {"death_balcony_intro": ((14378, 14380), 0.65, False), "death_balcony_loop": ((14381,), 0.0, True),
           "death_balcony_outtro": ((14382,), 0.0, False), "fl_balcd": ((14378, 14379), 0.0, False)}


def convert_seq(emt, cis, skl, B, bones, pad_s=0.0, aid=None):
    """[flgaps] (.skc bytes, info) of disc clips played back to back as ONE motion clip (each clip's ground travel in
    its frames' deltas, as convert_motion), led by pad_s seconds of the first pose with no travel"""
    out, deltas, ft = [], [], None
    for ci in cis:
        _skc, frames = convert_clip(emt, ci, skl, B, bones, keep_root=True, aid=aid)
        f_ = emt.clip_info(ci)["frame_time"] / flanim.TICKS_PER_SECOND
        if ft is None:
            ft = f_
        elif abs(f_ - ft) > 1e-6:
            raise ValueError("frame times differ")
        p0, prev = frames[0]["Bip01 pos"], (0.0, 0.0)
        for k, ch in enumerate(frames):
            r = (ch["Bip01 pos"][0] - p0[0], ch["Bip01 pos"][1] - p0[1])
            c2 = dict(ch)
            for name, v in ch.items():
                if name == "Bip01 pos" or name.endswith(" Foot pos"):
                    c2[name] = (v[0] - r[0], v[1] - r[1], v[2], v[3])
            if k == 0 and out:
                continue            # the next clip's first pose = the previous clip's last (the disc's anim-end swap)
            out.append(c2)
            deltas.append((r[0] - prev[0], r[1] - prev[1], 0.0))
            prev = r
    npad = int(round(pad_s / ft)) if pad_s else 0
    out = [out[0]] * npad + out
    deltas = [(0.0, 0.0, 0.0)] * npad + deltas
    chans = sorted(out[0], key=lambda c: [b[0] for b in bones].index(c.rsplit(" ", 1)[0])
                   if c.rsplit(" ", 1)[0] in [b[0] for b in bones] else 999)
    return mohskel.write_skc(ft, chans, out, flags=0, deltas=deltas), {"n": len(out), "ft": ft,
                                                                       "secs": (len(out) - 1) * ft}


def _build_balcony(emt, level, skl, B, bones, files, label, log):
    rows = []
    for alias, (ids, pad, loop) in BALCONY.items():
        if any(i not in emt.anims for i in ids):
            return []
    for alias, (ids, pad, loop) in BALCONY.items():
        path = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, alias)
        if path not in files:
            try:
                cis = [emt.anims[i]["variants"][0][0] for i in ids]
                if loop:
                    skc, _fr = convert_clip(emt, cis[0], skl, B, bones, keep_root=True, aid=ids[0])
                    skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
                else:
                    skc, _info = convert_seq(emt, cis, skl, B, bones, pad, aid=ids[0])
            except Exception as e:
                log("flanimconv: %s skipped (%s)" % (alias, e))
                return []
            files[path] = skc
        rows.append("%s		anim/%s/%s.skc" % (alias, label, alias))
    EXTRA_LINES.setdefault(level, {})["balc"] = "	level.fl_balc_ok = 1"
    return rows


# [flbehav 2026-12-03] SoldierA_Roamer's grenade reactions (b0 46-52 -> b1 818 / 824 / 830 / 852 / 865; FIDELITY AN34),
# one motion clip per reaction (convert_seq: the clips back to back, travel in the deltas) for the stock grenade thinks'
# anim/grenadereturn.scr / grenadekick.scr / grenademartyr.scr. {alias: (ids, {server cmd: (clip index, disc event)})}:
#   fl_gr_ret8 = b1 818 (in place, magazine gun): 2273 pick-up (0xc80a = in hand, event 167) + 2268 throw (0xc804)
#   fl_gr_ret  = b1 824 (in place, other guns):   2272 pick-up + 2264 throw
#   fl_gr_retl = b1 840-844 (after the run, class 6 / 7): 2261 pick-up, 2262, 2264 throw, 2277 rearm (turn 14096 left out)
#   fl_gr_retr = b1 845-849 (after the run, the L01d6 roll): 2265 pick-up, 2266, 2268 throw, 2278 (turn left out)
#   fl_gr_ret0 = b1 839 (after the run, else): 2260 (pick-up at 0xc80a; on its end bi_19(0) lets go - its release frame
#                is not an 0xc804: the 0xc810 mark is taken [PROV])
#   fl_gr_kick = b1 862: 2269 (0xc804 = event 125 -> bi_f4(4, grenade, 192f), the kick)
#   fl_gr_dive7 / fl_gr_dive8 / fl_gr_dive = b1 866-869: 60 % 2257 (8: 2258) gun to the off hand, then 2250 the dive
#                (bi_49 blend 0.1); fl_gr_lie = b1 870: 2251 looped (he lies on it, f38 8)
GRENADE = {"fl_gr_ret8": ((2273, 2268), {"attachgrenade": (0, 0xc80a), "detachgrenade": (1, 0xc804)}),
           "fl_gr_ret": ((2272, 2264), {"attachgrenade": (0, 0xc80a), "detachgrenade": (1, 0xc804)}),
           "fl_gr_retl": ((2261, 2262, 2264, 2277), {"attachgrenade": (0, 0xc80a), "detachgrenade": (2, 0xc804)}),
           "fl_gr_retr": ((2265, 2266, 2268, 2278), {"attachgrenade": (0, 0xc80a), "detachgrenade": (2, 0xc804)}),
           "fl_gr_ret0": ((2260,), {"attachgrenade": (0, 0xc80a), "detachgrenade": (0, 0xc810)}),
           "fl_gr_kick": ((2269,), {"detachgrenade": (0, 0xc804)}),
           "fl_gr_dive7": ((2257, 2250), {}), "fl_gr_dive8": ((2258, 2250), {}), "fl_gr_dive": ((2250,), {}),
           "fl_gr_lie": ((2251,), "loop")}
if os.environ.get("FL_GRENKD", "1") == "1":
    # [flfull r6] the knock-down after the dive (b1 870 watcher 180 -> 871 2252, 872 2251 x 1..2, 873 50 % up: 874 2255
    # (magazine gun) / 875 2253, else 872 again; FL FIDELITY AN211)
    GRENADE.update({"fl_gr_kd": ((2252,), {}), "fl_gr_up8": ((2255,), {}), "fl_gr_up": ((2253,), {})})


def _build_grenade(emt, level, skl, B, bones, files, label, log):
    rows = []
    kd = ("fl_gr_kd", "fl_gr_up8", "fl_gr_up")
    use = dict(GRENADE)
    if any(i not in emt.anims for a_ in kd if a_ in use for i in use[a_][0]):
        for a_ in kd:
            use.pop(a_, None)           # the knock-down is optional: the base reactions stand without it
    for alias, (ids, ev) in use.items():
        if any(i not in emt.anims for i in ids):
            return []
    for alias, (ids, ev) in use.items():
        path = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, alias)
        cis = [emt.anims[i]["variants"][0][0] for i in ids]
        srv, cli = [], []
        try:
            if ev == "loop":
                skc, fr_ = convert_clip(emt, cis[0], skl, B, bones, keep_root=True, aid=ids[0])
                skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
            else:
                skc, info = convert_seq(emt, cis, skl, B, bones, 0.0, aid=ids[0])
                # the frame of a disc event in the joined clip: each later clip's first pose is dropped (convert_seq)
                base, off = [], 0
                for ci in cis:
                    base.append(off)
                    off += len(emt.frames(ci)) - 1
                for cmd, (k, code) in ev.items():
                    ft = emt.clip_info(cis[k])["frame_time"]
                    ts = [t_ for kind_, v_, t_ in emt.events(cis[k]) if kind_ == "op" and v_[0] == code][:1]
                    if not ts:
                        raise ValueError("%s: clip %d has no 0x%x" % (alias, ids[k], code))
                    srv.append("\t\t\t%d %s" % (min(info["n"] - 1, base[k] + int(round(ts[0] / ft))), cmd))
                # [flsnd 2026-12-06, FIDELITY SX22] the clips' own movement-sound opcodes (0xca.., step_cmd) at their
                # frames in the joined clip: the pick-ups 2265 / 2272 / 2273 carry action 31 and 2269 (the kick) action
                # 30 - MovBnk's big set 0x1c74 slots 9 / 10 (1_1 streams 2 / 3, 1_3 5 / 6), never heard before
                for k, ci in enumerate(cis):
                    ft = emt.clip_info(ci)["frame_time"]
                    for kind_, v_, t_ in emt.events(ci):
                        if kind_ == "op" and os.environ.get("FL_GRENSND", "1") == "1":
                            c_ = step_cmd(v_[0], v_[1] if not isinstance(v_[1], tuple) else None, level)
                            ln_ = "\t\t\t%d %s" % (min(info["n"] - 1, base[k] + int(round(t_ / ft))), c_) if c_ else None
                            if ln_ and ln_ not in cli:     # two step ops on one frame: one MOHAA footstep, not a doubled one
                                cli.append(ln_)
        except Exception as e:
            log("flanimconv: %s skipped (%s)" % (alias, e))
            return []
        if path not in files:
            files[path] = skc
        if srv or cli:
            blk = ("\t\tserver\n\t\t{\n%s\n\t\t}\n" % "\n".join(srv) if srv else "") + \
                  ("\t\tclient\n\t\t{\n%s\n\t\t}\n" % "\n".join(cli) if cli else "")
            rows.append("%s\t\tanim/%s/%s.skc\n\t{\n%s\t}" % (alias, label, alias, blk))
        else:
            rows.append("%s\t\tanim/%s/%s.skc" % (alias, label, alias))
    EXTRA_LINES.setdefault(level, {})["gren"] = "\tlevel.fl_gr_ok = 1" + (
        "\n\tlevel.fl_gr_kd = 1" if "fl_gr_kd" in use else "")
    return rows


# [eng102 2026-12-05] SoldierA_Roamer's blast throw (b0 176 -> 66 -> 67 -> 68 -> b1 888 / 897; FL FIDELITY AN54 / AN59 / AN60):
# 888 (the blast in front of him: thrown back) = SETGRAVITY(1), 5751 looped while airborne; on landing (event 133) 5759;
# on a wall / object hit first (event 191 / 169) 5753 once then 5754 looped, landing 5760. 897 (the blast behind him)
# the same with 5755 / 5757 / 5758 / 5761 / 5762. 5752 / 5756 (states 891 / 900) are never entered. Each clip is a
# motion clip (convert_motion: the root's ground travel in the deltas); the loops carry the loop flag. While he is
# airborne the engine's coop_airlaunch mover carries him (the deltas are not used); the landing clips move him by their
# deltas. FL_BLAST=0: none
BLAST_LOOP = (5751, 5754, 5755, 5758)
BLAST = (5751, 5753, 5754, 5759, 5760, 5755, 5757, 5758, 5761, 5762)


def _build_blast(emt, level, skl, B, bones, files, label, log):
    rows = []
    if any(i not in emt.anims for i in BLAST):
        return []
    ex = EXTRA_LINES.setdefault(level, {})
    for aid in BLAST:
        alias = "fl_bt%d" % aid
        path = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, alias)
        if path not in files:
            try:
                skc, info = convert_motion(emt, emt.anims[aid]["variants"][0][0], skl, B, bones, aid=aid)
            except Exception as e:
                log("flanimconv: %s skipped (%s)" % (alias, e))
                return []
            if not skc:
                return []
            if aid in BLAST_LOOP:
                skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
            files[path] = skc
            ex.setdefault("btt%d" % aid, "\tlevel.fl_bt_t[%d] = %.3f" % (aid, info["secs"]))
        rows.append("%s\t\tanim/%s/%s.skc" % (alias, label, alias))
    ex["bt"] = "\tlevel.fl_bt_ok = 1"
    return rows


# [animgaps-7 2026-11-30] the walk-set starts and stops (FIDELITY AN1 c): L03f2 m15 778 / 781 -> 782 / 785 (2248 /
# 14209 walk start), 779 / 780 -> 783 / 784 (2168 / 14127 run start); m18 797 / 800 (2165 / 14211 walk stop), 798 /
# 799 (2169 / 14126 run stop). Written as one-shot motion clips fl_w<id> (convert_motion); MOVE_INFO[level][id] =
# (travel in model units, seconds) for flchar (level.fl_wmove, anim/fl_walk.scr's stop distance)
STARTSTOP = (2248, 14209, 2168, 14127, 2165, 14211, 2169, 14126)
MOVE_INFO = {}
# [animgaps-7] the disc deaths: anim 8301 (class 1200), every variant, as one-shot motion clips fl_d<clip>;
# DEATH_DONE[level] = [(alias, params ptr, W0 zone mask, W2, W3 pose-state mask, W4 force mask, W5 damage-type mask,
# W8 weight, kind 0 death / 1 hit reaction fl_h<clip>)]
# from the variant's 9-word params (selector XBE 0x34140; FIDELITY AN3) for flchar (level.fl_dth_*)
DEATH_IDS = (8301, 8300)    # 8300 = the hit reactions: only those that end in the pose they start in (hit_ok)
DEATH_DONE = {}


def hit_ok(emt, ci, prm):
    """[animgaps-7] an 8300 hit reaction a co-op man can play from anim/pain.scr: his pose state is one we have (mask 0
    or stand 1 / crouch 4 / prone 8), a bullet takes it (W5 0 or bit 6), and it ends at the height it starts (a
    reaction that falls is the disc's knock-down chain, not a flinch)"""
    W = struct.unpack_from("<9I", emt.d, prm + 4)
    if not ((W[2] == 0 and W[3] == 0) or (W[2] & (2 | 16 | 256))):
        return False
    if W[5] and not (W[5] & 0x40):
        return False
    fr = emt.frames(ci)
    return bool(fr) and abs(fr[-1][1]["z"] - fr[0][1]["z"]) < 0.12


# [flgroups 2026-12-01] the pose states the port puts a man in besides stand 1 / crouch 4 / prone 8: 0 (standing out of
# combat: b1 idle 1, alert 16, curious 60 ... set m29.f38 = 0), 6 (knees) and the after-effect chain poses of the 909
# family (AN26: 3, 5, 9, 11-15, 18, 38, 41, 44). A hit variant drawn only in those states plays from there; after it
# 908 sends event 31 (f38 unchanged: b0's next clip) or, hit before (f40), 909 goes on with the chain (FIDELITY AN30)
HIT_POSES = (0, 3, 5, 6, 9, 11, 12, 13, 14, 15, 18, 38, 41, 44)


def hit_pose_ok(emt, prm):
    """[flgroups] an 8300 variant drawn in one of HIT_POSES that a bullet takes (W5 0 or bit 6), whatever height it
    ends at"""
    W = struct.unpack_from("<9I", emt.d, prm + 4)
    mask = W[2] | (W[3] << 32)
    if not any(mask >> n & 1 for n in HIT_POSES):
        return False
    return not (W[5] and not (W[5] & 0x40))


# [flanim100 2026-12-04] the pose states the port now tells the hit draw (anim/fl_death.scr::choose, self.fl_dpose;
# FL FIDELITY AN47): 19 the range steps 14004 / 14005 (b1 275-280), 21 the pistol dive's shot 2237 (551), 22 / 23
# the side steps 14026 / 14021 (262 / 255), 26 / 27 the
# corner cover cycles (92 / 182, 121 / 192), 59 / 60 low cover (205 attacking / 150 alert), 29 the 1_3 balcony man
# aiming (b1 1086), 47-52 the 1_3 workers at work (Supervisor 47, WallPanel 48, Hammer 49 / 50, ScrewDriver 51 / 52).
# An 8300 variant drawn in one of them (and taken by a bullet) is converted too; 29 and 47-52 on 1_3 only (no balcony
# man or worker on 1_1: never drawn there). FL_HITPORT=0: none
PORT_HIT_POSES = (19, 21, 22, 23, 26, 27, 59, 60)
# [flfull 2026-12-05] + the walk-set poses 20 / 61 / 62 (b1 786: m29.f38 = m13, anim/fl_walk.scr::clip0) and the corner
# step-out poses 24 / 25 the cover clips set themselves (op 0xc811, anim/fl_walk.scr::c811pose); FL FIDELITY AN202.
# FL_HITPOSE2=0: not converted
if os.environ.get("FL_HITPOSE2", "1") == "1":
    PORT_HIT_POSES = PORT_HIT_POSES + (20, 24, 25, 61, 62,
                                       # pose 2: set by the hit clip 1052 (1_1) / 843 (1_3) itself at 0.47 s (c811)
                                       2)
PORT_HIT_POSES_LEVEL = {"1_3": (29, 47, 48, 49, 50, 51, 52)}
# [flfull 2026-12-05] + 28: the balcony man out of his attack (b1 1 / 16 / 60 write it); his every hit is 1049's 8300
# draw in his pose (1048 -> 1049 first, AN49; FL FIDELITY AN207). FL_HITPOSE2=0: not converted
if os.environ.get("FL_HITPOSE2", "1") == "1":
    PORT_HIT_POSES_LEVEL = {"1_3": PORT_HIT_POSES_LEVEL["1_3"] + (28,)}


def hit_port_ok(emt, prm, level=None):
    W = struct.unpack_from("<9I", emt.d, prm + 4)
    mask = W[2] | (W[3] << 32)
    if not any(mask >> n & 1 for n in PORT_HIT_POSES + PORT_HIT_POSES_LEVEL.get(level, ())):
        return False
    return not (W[5] and not (W[5] & 0x40))


def death_params(emt, prm):
    W = struct.unpack_from("<9I", emt.d, prm + 4)
    return W[0], W[2], W[3], W[4], W[5], W[8]


def loco_events(emt, ci, n, level=None):
    """the cycle's footsteps: each surface-step action (0xca00 + 5..9 = actions 4..8: arg 6 walk / 8 jog / 9 run) = one
    foot down, the feet alternating from the left; the landing (action 9) and the body / big set actions as step_cmd
    ([sndwire100 2026-12-04, bug-12107]: 0xca13 + 1 / 2 = actions 19 / 20 are EMPTY body slots - silent, as on the
    disc; the kit rattle, slots 118-120 / 147-149, is 0xca0a + 7..9 = actions 16..18, FIDELITY AN7 (d) corrected)"""
    import flaudio
    cmds = []
    ft = emt.clip_info(ci)["frame_time"]
    k = 0
    for kind_, v_, t_ in emt.events(ci):
        if kind_ != "op" or not 0xca00 <= v_[0] <= 0xca01 + 100:
            continue
        fr = min(n - 1, int(round(t_ / ft)))
        arg = v_[1] if not isinstance(v_[1], tuple) else (6 if v_[0] == 0xca00 else None)    # an unread argument: a walk step, as before
        a = flaudio.mov_action(v_[0], arg)
        if a is not None and 4 <= a <= 8:
            cmds.append('			%d footstep "Bip01 %s Foot" %s' % (fr, "LR"[k % 2], "run" if a >= 7 else "walk"))
            k += 1
            continue
        c_ = step_cmd(v_[0], arg, level)
        if c_:
            cmds.append("			%d %s" % (fr, c_))
    return cmds


# [animgaps-8 2026-11-30] the aim and fire poses of SoldierA_Roamer's attack groups (FIDELITY AN5). Each is an emt
# class-1002 aim grid of 5 variants (params W1 = pitch, W2 = yaw: (+-45, +-45) corners and (0, 0) the centre; W1 + =
# up, from the head / right-hand heights of the variants, animgaps8/tools/probe_aim2.py) or a class-1000 single pose.
# Written as MOHAA's setactionanim triple: fl_c<id> = the centre, fl_c<id>_up / _down = the two +45 / -45 pitch corners
# blended half and half (the yaw is the body's, MOHAA turns the man); a single pose = all three the same. Families by
# the attack groups' state graph (state -> anim-end successor; c804 = the shot, c803 the bolt / slide, c806 foley):
#   long gun  stand 14000 aim / 14001 fire (-> 14003 rebolt), crouch 14010 / 14008 (-> 14011), prone 14016 / 14012
#   magazine  stand 14144 / 14031 (two c804: a burst), crouch 14010 / 14033, prone 14016 / 14050
#   pistol    stand 2209 / 2201, crouch 2210 / 2203, prone 2219 / 2205
# The aims loop; a fire clip carries a server 'fire' at each c804 frame on the centre alias only (the stock shoot
# anims fire from their frame commands the same way). Played by anim/shoot.scr / aim.scr through fl_walk.scr::combat
COMBAT_AIM = (14000, 14010, 14016, 14144, 2209, 2210, 2219,
              14123,        # [flbulk 2026-12-01] SoldierA_Balcony's aim grid (b1 1089; FIDELITY AN25)
              # [flfull 2026-12-05] the pistol's PRONE aim is 2211 (b1 580, between the prone shots 2205 of 581; FL
              # FIDELITY AN203): 2219 is the prone -> stand clip (559: f38 8 / 9 / 10 -> 2219 -> f38 = 1). 2219 stays
              # converted (the stand-up, anim/fl_stance.scr / standfirst)
              ) + ((2211,) if os.environ.get("FL_PRONEFIX", "1") == "1" else ())
COMBAT_FIRE = (14001, 14008, 14012, 14031, 14033, 14050, 2201, 2203, 2205,
               14124)       # [flbulk] SoldierA_Balcony's fire grid (b1 1090)
# [flbulk] grids played once (no loop flag, no shot): the balcony man's rebolt 14125 (b1 1091, weapon class 6)
GRID_ONCE = (14125,)
# [fl-pass 2026-12-14] 3_1's platform snipers (SoldierA_SniperA / B / C b1 227, off the 'player above' flag m34): 504 aim
# x 1-2, 505 fire, 506 rebolt - their own three grids, crouched; 581 = their hit draw (b1 1030), class 1200 as 8300, its
# three variants told apart by the force class only. Built for their definitions only
SNIPER_CLS = ("SoldierA_SniperA", "SoldierA_SniperB", "SoldierA_SniperC")
SNIPER_PATH = (503, 582, 510)
SNIPER_AIM, SNIPER_FIRE, SNIPER_ONCE, SNIPER_HIT = (504,), (505,), (506,), (581,)


def _blend2(fa, fb):
    """frames half way between two converted clips of the same length (quaternions by normalised sum)"""
    out = []
    for a, b in zip(fa, fb):
        c = {}
        for k, v in a.items():
            w = b.get(k, v)
            if k.endswith(" rot"):
                s = -1.0 if sum(x * y for x, y in zip(v, w)) < 0 else 1.0
                q = [x + s * y for x, y in zip(v, w)]
                n = math.sqrt(sum(x * x for x in q)) or 1.0
                c[k] = tuple(x / n for x in q)
            else:
                c[k] = tuple((x + y) * 0.5 for x, y in zip(v, w))
        out.append(c)
    return out


def convert_grid(emt, aid, skl, B, bones, loop):
    """[animgaps-8] {'': skc, '_up': skc, '_down': skc} and the centre clip index of one aim / fire grid"""
    a = emt.anims[aid]
    byp = {}
    for ci, _w, prm in a["variants"]:
        W = struct.unpack_from("<9i", emt.d, prm + 4) if prm else (0,) * 9
        byp[(W[1], W[2])] = ci
    # [flfull 2026-12-05] a grid with no (0, 0) centre: the 1_3 balcony man's 14123 / 14124 / 14125 (FL FIDELITY AN206)
    # label their five variants (-55, 0) and (+-45, +-45) - he aims DOWN from the rail. The centre (pitch 0) is the half
    # way blend of the two +45 and the two -45 corners, _up the +45 pair, _down the (-55, 0) variant (MOHAA's -45 end;
    # the disc's own lowest is 10 deg lower). Before: variant 0 (-55, 0) for all three. FL_BALCGRID=0 = the old way
    if (0, 0) not in byp and len(a["variants"]) == 5 and os.environ.get("FL_BALCGRID", "1") == "1":
        up_ = [k for k in byp if k[0] == 45 and abs(k[1]) == 45]
        dn_ = [k for k in byp if k[0] == -45 and abs(k[1]) == 45]
        lo_ = [k for k in byp if k not in up_ and k not in dn_]
        if len(up_) == 2 and len(dn_) == 2 and len(lo_) == 1 and lo_[0][0] < -45:
            order = [b[0] for b in bones]
            ft = emt.clip_info(byp[lo_[0]])["frame_time"] / flanim.TICKS_PER_SECOND
            fr = {k: convert_clip(emt, ci, skl, B, bones, keep_root=True, aid=aid)[1] for k, ci in byp.items()}
            n = min(len(f) for f in fr.values())
            u2 = _blend2(fr[up_[0]][:n], fr[up_[1]][:n])
            d2 = _blend2(fr[dn_[0]][:n], fr[dn_[1]][:n])
            pick = {"": _blend2(u2, d2), "_up": u2, "_down": fr[lo_[0]][:n]}
            out = {}
            for sfx, frames in pick.items():
                chans = sorted(frames[0], key=lambda c: order.index(c.rsplit(" ", 1)[0]) if c.rsplit(" ", 1)[0] in order
                               else 999)
                out[sfx] = mohskel.write_skc(ft, chans, frames, flags=0x20 if loop else 0)
            return out, byp[lo_[0]]
    if len(a["variants"]) == 1 or (0, 0) not in byp:
        ci = a["variants"][0][0]
        skc, _f = convert_clip(emt, ci, skl, B, bones, keep_root=True, aid=aid)
        if loop:
            skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
        return {"": skc, "_up": skc, "_down": skc}, ci
    order = [b[0] for b in bones]
    ft = emt.clip_info(byp[(0, 0)])["frame_time"] / flanim.TICKS_PER_SECOND
    fr = {k: convert_clip(emt, ci, skl, B, bones, keep_root=True, aid=aid)[1] for k, ci in byp.items()}
    n = min(len(f) for f in fr.values())
    pick = {"": fr[(0, 0)][:n]}
    for sfx, p in (("_up", 45), ("_down", -45)):
        two = [fr[k][:n] for k in fr if k[0] == p]
        pick[sfx] = _blend2(two[0], two[1]) if len(two) == 2 else (two[0] if two else fr[(0, 0)][:n])
    out = {}
    for sfx, frames in pick.items():
        chans = sorted(frames[0], key=lambda c: order.index(c.rsplit(" ", 1)[0]) if c.rsplit(" ", 1)[0] in order else 999)
        out[sfx] = mohskel.write_skc(ft, chans, frames, flags=0x20 if loop else 0)
    return out, byp[(0, 0)]


LOCO_DONE = {}      # level -> {anim id written as fl_w<id>} (read by flchar for level.fl_walk_ok)
LOCO_EV = {}        # (level, body label, id) -> the clip's footstep lines (a body shared by two men is written once)


def _mm(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _tr(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def _mv(a, v):
    return [sum(a[i][k] * v[k] for k in range(3)) for i in range(3)]


def fl_globals(skl, angles, root, keep_root=True, root_loc=False):
    """[(R column-vector 3x3, t (m))] per disc bone, disc model space, for one decoded pose. root_loc [nij31 9s]: the
    root bone stands at its bind loc xy (+ the clip's root xy), as the disc's skin constants place it (Top loc y -0.079:
    skin Hip y = -0.066 = the bind; 3_1 sniper A clip 550, 1_1 fl_square_5 BM01 clip 14457); z stays the clip's root z"""
    n = len(skl["names"])
    G = [None] * n
    for i in range(n):
        p = skl["par"][i]
        R = flchar._euler(angles[i] if i < len(angles) else (0, 0, 0))
        if p < 0:
            yaw = math.radians(root["yaw"]) if (keep_root or not root["yaw_motion"]) else 0.0
            c, s = math.cos(yaw), math.sin(yaw)
            on = keep_root or not root["xy_motion"]
            l0 = skl["loc"][i] if root_loc else (0.0, 0.0, 0.0)
            G[i] = (_mm([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], R),
                    [l0[0] + (root["x"] if on else 0.0), l0[1] + (root["y"] if on else 0.0), root["z"]])
        else:
            Rp, tp = G[p]
            G[i] = (_mm(Rp, R), [tp[k] + _mv(Rp, skl["loc"][i])[k] for k in range(3)])
    return G


def stock_pose():
    return {nm: (p, flchar._axes(*a)) for nm, (p, a) in flchar.POSE.items()}


# [animgaps-9 2026-11-30] the weapon tags (bug-11918). The stock human skd's tag_weapon_right / _left are posrot bones
# that every stock anim keys (a fixed offset from the hand, per weapon family); a disc clip carried no channel for them,
# so with only disc clips on a man the tag fell to the hand's origin with no turn and the gun sat inside his forearm
# (the MP40 "gone" after the disc reload: the reload is the first full-weight disc clip). Every converted clip now keys
# them with the stock values (model units; pak0 weapon_rifle / weapon_mp40 / weapon_pistol, walks / idles / deaths =
# the rifle hold): the magazine-gun combat family (FIDELITY AN5) the MP40 hold, the 2xxx pistol family the pistol hold
TAG_HOLD = {
    "rifle": {"tag_weapon_right": ((10.5207, 2.6147, 1.5787), (0.979, 0.127, 0.155, -0.03)),
              "tag_weapon_left": ((10.487, 2.751, -1.567), (-0.02, -0.153, -0.127, 0.98))},
    "mag": {"tag_weapon_right": ((9.3695, 2.1608, 3.1852), (0.9916, 0.0304, 0.1249, 0.0104))},
    "pistol": {"tag_weapon_right": ((7.8875, 2.406, 3.5773), (0.9987, -0.0248, -0.0265, -0.0369)),
               # [animgaps-10] the disc pistol man aims, fires and reloads with the LEFT hand (bug-11926: xemu film of
               # the 1_1 trigger-266 Talker, animgaps10/out/x_a1_zoom.jpg; 2209 / 2201 handL at eye height): the
               # stock pistol hold mirrored the way pak0 mirrors the rifle hold (pos z negated, quat (a,b,c,d) ->
               # (d,-c,-b,a))
               "tag_weapon_left": ((7.8875, 2.406, -3.5773), (-0.0369, 0.0265, 0.0248, 0.9987))},
}
# [animgaps-10] the disc pistol family (aim / fire grids and reloads) holds the gun in the left hand: these clips put
# it there on their first frame (anim/shoot.scr puts it back in the right hand for any stock shot)
PISTOL_LEFT = (2209, 2210, 2219, 2201, 2203, 2205, 2202, 2204, 2206,
               # [flfull 2026-12-05] the prone aim 2211 and the prone rolls 2207 / 2208 between the prone shots 2205
               2211, 2207, 2208)
# [nij31 pass 3 2026-12-06, coordinator tag sweep] the SCENE copies (fl_a<id>, PLAYANIMATION / scenes) of the left-hand
# pistol family carried no hand change: the clip keys tag_weapon_left but the gun stayed on tag_weapon_right. Levels
# listed here get the frame-0 'attachtohand offhand' server event on those copies too (1_1 / 1_3 not listed: same gap,
# reported to the coordinator, unchanged)
PISTOL_LEFT_SCENES = ("3_1",)
MAG_FAMILY = (14144, 14031, 14033, 14050, 14032, 14034, 14145, 14052, 14054, 14190, 2258, 2267, 2268, 2278,
              # [animgaps-13] the magazine-gun attack moves and turn-fire (MOVEFIRE / TURNFIRE below)
              14039, 14040, 14041, 14042, 14035, 14036, 14037, 14038, 14044, 14043, 14045, 14046, 14095,
              # [animgaps-14] the magazine range step's forward run (state 383; its tsv row names the 14144 hold)
              14079,
              # [nativeai101] the magazine dive set (MOVEFIRE)
              14080, 14081, 14082, 14083, 14084)
# [animgaps-13] the pistol turn-fire (state 521): the pistol in the LEFT hand, as the pistol aim / fire clips
PISTOL_TURN = (14097, 14091)     # [nativeai101] + the crouched pistol turn
# [animgaps-14] the pistol moves hold the gun in the LEFT hand too (their rows name the w62 hold of the pistol aim / fire
# family): the same first-frame hand swap as the pistol turn-fire
PISTOL_MOVES = (2222, 2223, 2224, 2225, 2226, 2227, 2228, 2229, 2230, 2231, 2232, 2233,
                2234, 2235, 2236, 2237, 2238)    # [flgaps] + the dive set (same group, the w62 pistol hold)

# [animgaps-13 2026-12-01] SoldierA_Roamer's STAND attack moves (FIDELITY AN5 d / e; b1 read in
# H:/hzm_work/animgaps/out/lst_1_3/SoldierA_Roamer.lst). Long gun (states 253-280): a dodge - jog right 14018 start /
# 14021 jog-fire / 14022 jog-rebolt / 14020 pause / 14019 stop, jog left 14023 / 14026 / 14027 / 14025 / 14024; step-fire
# left 14007 / right 14006; range steps forward 14004 / back 14005. Magazine gun (states 363-379): jog left 14039 start /
# 14040 jog-fire / 14042 pause / 14041 stop, jog right 14035 / 14036 / 14038 / 14037; step-fire left 14044 / right 14043;
# range steps 14045 / 14046. One-shot motion clips fl_m<id> (the travel in the frame deltas, as convert_motion); the shots
# are NOT tik commands: the disc fires a c804 only by chance and budget (m59 / m55, Kar98 once per move), so
# anim/fl_walk.scr fires them itself at the times in level.fl_mv_sh. FL_MOVEFIRE=0: none
MOVEFIRE = (14018, 14021, 14022, 14019, 14020, 14023, 14026, 14027, 14024, 14025, 14007, 14006, 14004, 14005,
            14039, 14040, 14041, 14042, 14035, 14036, 14037, 14038, 14044, 14043, 14045, 14046,
            # [animgaps-14] the magazine range step's run ahead (b1 state 383: 14079, shots at its 0xc804 in the budget)
            14079,
            # [animgaps-14] the pistol group's moves (b1 523-544): jog left 2229 start / 2232 jog-fire / 2231 pause /
            # 2230 stop, jog right 2233 / 2228 / 2227 / 2226, step-fire left 2225 / right 2224, range ahead 2222 / back 2223
            2229, 2232, 2231, 2230, 2233, 2228, 2227, 2226, 2225, 2224, 2222, 2223,
            # [flgaps 2026-12-01] the pistol group's dive back (b1 545-552, entered from 516 / 553 / 556 through L4e6e:
            # random < 50 / 65, target within 5 m, 2.5 m clear behind): 2234 the dive, [2235 30 % with 1.5 m clear] 2236,
            # 2237 x random 1..3 (its 0xc804 = a shot, state 545's event-125 handler), 2238 back up. All move him back
            2234, 2235, 2236, 2237, 2238,
            # [nativeai101 2026-12-04] the long-gun and magazine dives back (FL FIDELITY AN51; the same shape as the pistol
            # set, AICOLLISIONTEST now decoded): long gun b1 281-289 (L1f73(5, 80, 281)) 14085 dive, [14086 30 % with
            # 1.5 m clear] 14087, 14088 prone fire x random 1..3, 14089 back up; magazine 389-396 (L31ef(5, 10, 389))
            # 14080, [14081] 14082, 14083 x 1..3, 14084
            14085, 14086, 14087, 14088, 14089, 14080, 14081, 14082, 14083, 14084) + (
            # [flfull 2026-12-05] the PRONE rolls (FL FIDELITY AN204): long gun b1 309 -> 310 / 311 -> 319 14015 (1.5 m
            # clear on his right, AICOLLISIONTEST dir 2) / 320 14014 (his left, dir 6); magazine 416 -> 417 / 418 -> 428
            # 14015 / 429 14014; pistol 574 -> 575 / 576 -> 583 2208 / 584 2207. No shot in them (no event-125 handler)
            ((14014, 14015, 2207, 2208) if os.environ.get("FL_PRONEROLL", "1") == "1" else ()) + (
            # [flfull 2026-12-05] the run to a cover point (SoldierA_Roamer b1 78-87, FL FIDELITY AN208): the looks before
            # he sets off 14182 / 14183 / 14184 / 14185 (in place) and the slide into the point 14186 (4.1 m, f38 18);
            # FL_COVRUN=0: not converted
            (14182, 14183, 14184, 14185, 14186) if os.environ.get("FL_COVRUN", "1") == "1" else ()) + (
            # [flfull r6] the run to a grenade (SoldierA_Roamer b1 830-837 return / 852-858 kick, FL FIDELITY AN210): the
            # pose exits 2284 (crouched, f38 4 / 5) / 2259 (prone, 8 / 9) and the starts 2254 (30 %) / 14078; FL_GRENRUN=0: none
            (2284, 2259, 2254, 14078) if os.environ.get("FL_GRENRUN", "1") == "1" else ()) + (
            # [flfull r9] the pistol pose changes (SoldierA_Roamer b1 560 -> 572: to crouch 2220 from standing / 2218 from
            # prone; 573 -> 586: to prone 2239 from standing / 2217 from crouched; FL FIDELITY AN214; seen in play:
            # TRACE jeep1 / jeep2 SoldierB_Roamer 2220 / 2218 / 2239); FL_PISTOLPOSE=0: none
            (2220, 2218, 2239, 2217) if os.environ.get("FL_PISTOLPOSE", "1") == "1" else ()))
# [animgaps-13] the turn-fire clips (class 1001, 7 variants each): long gun 14102 (states 245 aim / 248 fire), magazine
# 14095 (357 / 360), pistol 14097 (518 / 521). Played when GETOBJINFO(17) - the signed angle from his facing to his target
# (XBE 0x28e8d: atan2 of the target offset minus atan2 of his forward, normalised) - is outside +-0.52 rad. A variant's
# params W2 / W3 / W4 are 24-bit angles (2^24 = 360 deg): the variant's own turn, and the band of target angles it serves
# (seven bands cover the circle). The variant's root yaw is motion: written as the residual about a straight ramp to its
# total turn, the engine turns the man (turnspeed = angle / the clip's time, anim/fl_walk.scr::turnfire)
TURNFIRE = (14102, 14095, 14097,
            # [flbulk 2026-12-01] the turn before a grenade throw (b1 230 long gun 14103 / 342 magazine 14096 / the pistol
            # chains 14098; outside +-0.35 rad of GETOBJINFO(17); FIDELITY AN7 (a)): the same band tables, no shot
            14103, 14096, 14098,
            # [nativeai101 2026-12-04] the turns with no shot (FL FIDELITY AN52): crouched long gun / magazine 14090 (b1
            # 298 / 406, outside +-0.52 rad of GETOBJINFO(17) between crouched shots), crouched pistol 14091 (564 / 568)
            # and the standing rebolt turn 14099 (251: outside +-0.25 rad of GETOBJINFO(14) during the rebolt 14003).
            # The variant pick is the class-1001 selector (XBE 0x35340 -> 0x34d10): the first variant whose band
            # [W3, W4] (24-bit angles) holds the angle from his facing to his turn target - the same band tables
            14090, 14091, 14099,
            # [flfull 2026-12-05] the arrival turns (FL FIDELITY AN200 / AN201): b1 89 at a corner point, 14100 (wall on
            # his right) / 14101 (wall on his left), his back to the threat (GETOBJINFO(17) + pi); b1 61, the alert entry,
            # 14111 when the way ahead is blocked (AICOLLISIONTEST 1.3 m: behind pi, right -pi/2, left +pi/2). FL_COVTURN=0:
            # not converted
            ) + ((14100, 14101, 14111) if os.environ.get("FL_COVTURN", "1") == "1" else ())
EXTRA_LINES = {}    # level -> {key: script line} for flchar (level.fl_mv_* / fl_tf_*)


def tag_hold(aid):
    """{tag: (pos, rot)} of the stock hold a converted clip of disc anim id aid keys (rifle hold when unknown)"""
    h = dict(TAG_HOLD["rifle"])
    if aid in MAG_FAMILY:
        h.update(TAG_HOLD["mag"])
    elif aid is not None and (2000 <= aid < 3000 or aid == 14051 or aid in PISTOL_TURN) and aid not in THROW:
        h.update(TAG_HOLD["pistol"])
    return h


# [animgaps-11 2026-11-30] the gun's DIRECTION per frame (bug-11935: with the fixed stock hold the Kar98 pointed down
# past the hip under the disc aim / fire clips and the P38 lay across the hand - the stock offset assumes the stock
# hand frame, a retargeted disc hand turns differently). The disc skl carries the gun's own attach frames rt_hand /
# lt_hand (handR / handL, 0xf20: a row-vector 3x3 + offset); the disc gun = G_hand(t) x attach, barrel along the gun
# mesh's -y, top along +z (checked on every two-hand aim / fire clip: 7-22 deg from the handR -> handL line, which
# runs up the wrists; the Kar98 aim 14000 holds the barrel level at +5 deg where the hand line climbs 25). The tag keeps
# the stock grip point, its turn is that frame in the stock hand's frame (MOHAA tag: +x muzzle, +z DOWN - pak0
# pistol_aim / pistol_crate_aim key tag_weapon_right z at world -1; the weapon models' sights sit at -z). FIDELITY AN8
GUN_ATTACH = {"tag_weapon_right": "rt_hand", "tag_weapon_left": "lt_hand"}
# [nij31 9u 2026-12-09] the disc's gun hold, DECODED (FIDELITY NB58; supersedes the direction-only rule above on the
# levels in DISC_HOLD_LEVELS). A gun .msh carries attach records of 0x50 bytes: a row-vector 4x4 (3 rotation rows + a
# translation row) then a u32 hash (XBE 0x67c84 scans [rec+0x40], stride 0x50). Weapon select (XBE 0x27570, reached
# from SETOBJINFO key 4 value slot | k << 7 and from builtin 0xdf) puts the gun in lt_hand with record 0x4c83c769 or
# in rt_hand with 0xd58a96d3 by the parity of (weapon def byte 0x4a + k); ATTACHTOSOLDIER 0xd1 / builtin 0xfd
# (0x2a770) take the hand as 0 = lt_hand / 1 = rt_hand and the record hash. Which record a gun mesh carries names its
# hand: KAR98 / EnemyGewehr43 / WaltherP38 4c83c769 (left), mp40 / enemythompson d58a96d3 (right). The drawn gun =
# G(hand bone) x S(skl attach, column form A^T + at) x E^-1 (E column form = the record rows transposed): on the
# GPU frame (gpu_s31, sniper A at seeA, tools/rifletag.py) 0.000 deg / 0.0 mm. 0xe6e804d5 (identity + the muzzle
# offset) is the flash point (0x67c00 -> +0x36f0). KAR98 and EnemyGewehr43 share the record's rotation (0.0 deg),
# only the grip point differs, so the tag carries hand x S x E_rot^-1 at the hand point and each AI rifle mesh puts its
# origin on its own record's point (flprops.ai_msh_gun "grip"): exact for both. The rifle family only (the magazine and
# pistol guns are byo stubs whose frame is not the disc mesh's). FL_DISCHOLD=0: the old rule
# [fl110 2026-12-22 bug-13692] 1_1 / 1_3 too: they carry the same KAR98.msh (its left-hand record 4c83c769); their rifle
# clips kept the stock grip with the direction-only turn, so a relaxed-arm idle (fl_w14323) held the Kar98 level at the
# belt like a rod. A level whose files lack both rifle meshes keeps the old rule (set_level_guns finds no record)
DISC_HOLD_LEVELS = ("1_1", "1_3", "3_1")
GUN_REC = {}
REC_HAND = {0x4c83c769: "lt_hand", 0xd58a96d3: "rt_hand"}
RIFLE_MSH = ("EnemyGewehr43.msh", "KAR98.msh")
_LEVEL = [None]
# [fl110 2026-12-22 bug-13692, option A, coordinator-approved] ONE tag per clip cannot hold both hands: the disc puts
# KAR98 / M1 / G43 / P38 in the LEFT hand (record 4c83c769) and MP40 / Thompson in the RIGHT (d58a96d3), and men with
# either share every clip folder. So the disc hold lives on two NEW tags, one per hand, each keyed in every converted
# clip as hand x S x E_ref^-1 (disc_hold; E_ref = the first mesh below carrying that hand's record), and each AI gun
# copy carries its own record onto that tag (flprops.ai_msh_gun: the gun's "origin" bone) and pins itself to it
# (mainattachtotag / offhandattachtotag). tag_weapon_right / _left keep the stock rule, so everything that reads them
# (the MG hand grip, the left-hand grenade, the magazine eject, stock-model men) is as before. Same byte length as the
# stock tag names: the cloned bone records keep every offset. FL_DISCHOLD=0: none of this (the old rule everywhere)
DISC_GUN_TAGS = (("tag_discgun_lft", "tag_weapon_left", "lt_hand", 0x4c83c769,
                  ("KAR98.msh", "EnemyGewehr43.msh", "enemym1garand.msh", "WaltherP38.msh")),
                 ("tag_discgun_rght", "tag_weapon_right", "rt_hand", 0xd58a96d3, ("mp40.msh", "enemythompson.msh")))


def hold_on(level):
    """the decoded disc hold is built on this level"""
    return level in DISC_HOLD_LEVELS and os.environ.get("FL_DISCHOLD", "1") != "0"


# [fl110 2026-12-22 option A, pin] "hand" (default): no new tags; each disc-hold copy pins to its record's hand bone and
# carries the hand -> grip transform (constant: the hold is rigid in the drawn hand) in its origin bone, so every clip he
# plays - the disc's and any stock one from new_generic_human - holds it. "tag": the two keyed tags (first build)
DISC_HAND_BONE = {"tag_discgun_lft": "Bip01 L Hand", "tag_discgun_rght": "Bip01 R Hand"}
GUN_LOCAL = {}       # level -> tag -> [lp, quat, max pos spread, max turn spread deg, frames]


def pin_mode():
    return "tag" if os.environ.get("FL_DISCPIN", "hand") == "tag" else "hand"


def twr9u():
    """[sofix 2026-12-23, bug-13991] FL_TWR9U=1: tag_weapon_right on the nij31 9u rule in rifle clips. Off (default): the
    mounted gun a gunner holds hangs on this tag with fl_mg.scr's grip, and that grip fits the stock rule - tools/mgpitch.py
    on the built clips 776 / 777 / 823: barrel -6 deg from his facing with the stock rule (1_1 / 1_3 as shipped, d13j in
    game), -54 / -158 deg with the 9u rule (3_1 as shipped; d13r in game: the gun on end, roll 200). The men's own guns do
    not need it any more: the option A copies hang on the hand bone"""
    return os.environ.get("FL_TWR9U", "0") != "0"


def gun_local(level, tag):
    """(mean lp xyz, quat, pos spread, turn spread, frames) of the constant hand -> grip transform recorded over the
    level's converted clips (every body), None"""
    e = GUN_LOCAL.get(level, {}).get(tag)
    return None if e is None else ([v / e[4] for v in e[5]], e[1], e[2], e[3], e[4])


def _note_local(level, tag, dh):
    lp, q = list(dh[0][:3]), list(dh[1])
    e = GUN_LOCAL.setdefault(level, {}).get(tag)
    if e is None:       # [first lp, first quat, pos spread, turn spread, frames, lp sum]; gun_local hands out the mean lp
        GUN_LOCAL[level][tag] = [lp, q, 0.0, 0.0, 1, list(lp)]
        return
    e[2] = max(e[2], math.sqrt(sum((a - b) ** 2 for a, b in zip(lp, e[0]))))
    d = min(1.0, abs(sum(a * b for a, b in zip(q, e[1]))))
    e[3] = max(e[3], math.degrees(2 * math.acos(d)))
    e[4] += 1
    e[5] = [a + b for a, b in zip(e[5], lp)]


def disc_tag_for(h):
    """(new tag, hand, hash, ref meshes) of a record hash, None"""
    for d in DISC_GUN_TAGS:
        if d[3] == h:
            return d
    return None


def disc_tag_for_name(tg):
    """the stock tag a new tag was cloned from (same parent hand bone), None"""
    for d in DISC_GUN_TAGS:
        if d[0] == tg:
            return d[1]
    return None


def ref_rot(files, h):
    """the rotation rows of hand record h on the first of its reference meshes the level carries, None"""
    d = disc_tag_for(h)
    for nm in (d[4] if d else ()):
        r = msh_record(files.get(nm), h)
        if r:
            return r[0]
    return None


def add_disc_tags(block, nbones, idx):
    """the stock bone block + the two new tags, cloned from tag_weapon_left / _right (same name length, so the cloned
    record's channel-name offsets hold); -> (block, nbones, idx). Unchanged when a stock tag is missing"""
    recs, o = {}, 0
    for _ in range(nbones):
        nm = block[o:o + 32].split(b"\0")[0].decode("latin-1")
        oe = struct.unpack_from("<i", block, o + 80)[0]
        recs[nm] = block[o:o + oe]
        o += oe
    out, idx = bytearray(block), dict(idx)
    for new, old, _hand, _h, _m in DISC_GUN_TAGS:
        if new in recs:
            continue
        r = recs.get(old)
        if r is None or len(new) != len(old):
            return block, nbones, idx
        out += r.replace(old.encode("latin-1"), new.encode("latin-1"))
        idx[new] = nbones
        nbones += 1
    return bytes(out), nbones, idx


def msh_record(b, h):
    """(3x3 rotation rows, translation) of the .msh attach record with hash h (row-vector), None"""
    i = b.find(struct.pack("<I", h)) if b else -1
    if i < 64 or (i % 16):
        return None
    m = struct.unpack_from("<16f", b, i - 64)
    return [list(m[0:3]), list(m[4:7]), list(m[8:11])], list(m[12:15])


def rifle_ref_rot(files):
    """[fl110 bug-13692] (hand, rotation rows) of the record the it112 (9u) tag_weapon_right rule is built on: the first of
    RIFLE_MSH carrying a hand record, None"""
    for nm in RIFLE_MSH:
        for h, hand in REC_HAND.items():
            r = msh_record(files.get(nm), h)
            if r:
                return hand, r[0]
    return None


RIFLE_REC = {}


def set_level_guns(level, files):
    """[fl110 option A] the level's decoded hold per new hand tag -> GUN_REC[level][tag] = (hand, ref rotation rows)"""
    GUN_REC.pop(level, None)
    RIFLE_REC.pop(level, None)      # GUN_LOCAL accumulates over every body of the level (one process per level)
    if not hold_on(level):
        return
    if twr9u():
        rr = rifle_ref_rot(files)
        if rr:
            RIFLE_REC[level] = rr
    rec = {}
    for tg, _old, hand, h, _m in DISC_GUN_TAGS:
        r = ref_rot(files, h)
        if r:
            rec[tg] = (hand, r)
    if rec:
        GUN_REC[level] = rec


def disc_hold(skl, G, Rz, s, P, rec, rigid=True):
    """(local pos, local quat) of tag_weapon_right holding the gun the way the disc draws it (rec = (hand, record
    rotation rows)); the weapon model frame is flgunfit.fit_center's: +X = disc mesh +y, +Y = disc +x, +Z = disc -z"""
    hand, M3 = rec
    att = skl.get("attach", {}).get(hand)
    if not att or P is None:
        return None
    bi, A, at = att
    Rh, ph = G[bi]
    Rhs = _mm(Rh, _tr([list(r) for r in A]))
    phs = [ph[k] + _mv(Rh, list(at))[k] for k in range(3)]
    Rg = _mm(Rhs, M3)
    col = lambda j: [Rg[0][j], Rg[1][j], Rg[2][j]]
    mp = lambda d: _mv(Rz, _mv(C3, d))
    rows = [mp(col(1)), mp(col(0)), mp([-c for c in col(2)])]
    # [fl110 2026-12-22 option A] the attach point RIGID in the drawn hand: the disc hand's attach offset (Rh x at), not
    # the disc hand's own position - the stock skeleton's arm lengths are not the disc's, and the world point slid up to
    # 13 u against the hand the man is drawn with (proofA.py, 1_1). The turn is the disc's (the stock hand turns with it)
    d = _mv(Rz, list(flchar.to_moh(_mv(Rh, list(at)), s)))
    if not rigid:       # the it112 (nij31 9u) rule: the disc hand's own world point
        o = _mv(Rz, list(flchar.to_moh(phs, s)))
        d = [o[k] - P[3][k] for k in range(3)]
    lp = [sum(d[k] * P[j][k] for k in range(3)) for j in range(3)]
    return tuple(lp) + (0.0,), mohskel.rows_to_quat(_mm(rows, _tr([list(r) for r in P[:3]])))


def _nv(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _cx(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def disc_gun_rot(tg, skl, G, Rz, hand):
    """the tag's local quaternion that turns the gun the way the disc turns it on this pose (None = keep the stock
    hold: no attach frame or no parent hand)"""
    att = skl.get("attach", {}).get(GUN_ATTACH.get(tg))
    if not att or hand is None:
        return None
    bi, A, _at = att
    Rh = G[bi][0]
    bar = _nv(_mv(Rz, _mv(C3, [-c for c in _mv(Rh, A[1])])))
    dn = _mv(Rz, _mv(C3, [-c for c in _mv(Rh, A[2])]))
    y = _nv(_cx(dn, bar))
    dn = _cx(bar, y)
    return mohskel.rows_to_quat(_mm([bar, y, dn], _tr([list(r) for r in hand[:3]])))


# [sofix 2026-12-24, coordinator's look at the grip films] the stock arms are shorter than the disc's (25.6 + 26.0 cm against
# 27.6 + 26.4, and the body is drawn 4 % larger) while the clips carry the disc's joint TURNS: the gun hangs exactly in one
# hand (disc_hold), so the other one stood 2.6 to 3.8 cm beside its place on the gun - on the Kar98 the right hand 3.1 cm too
# far forward and 1.4 cm below the neck of the stock, its finger over the trigger guard. Where the disc has both hands on
# the gun, both arms are bent (two-bone, elbow plane and hand turn kept), each half the way, until hand to hand is the
# disc's own vector. Weight 1 up to 16 cm between the free hand and the barrel's line, 0 from 26 cm (one-handed poses, a
# throw). The gun-on-a-stand clips are left alone (their hands are placed on the stand's gun). FL_ARMIK=0: the old arms
def arm_ik(aid):
    return aid is not None and (14000 <= aid < 15000 or aid in SNIPER_AIM + SNIPER_FIRE + SNIPER_ONCE + SNIPER_HIT) \
        and os.environ.get("FL_ARMIK", "1") != "0"


def _turn(u, v):
    """row-vector matrix turning direction u onto v by the shortest way (x' = x M)"""
    u, v = _nv(u), _nv(v)
    k = _cx(u, v)
    c = sum(u[i] * v[i] for i in range(3))
    if c < -0.9999:
        return [list(r) for r in I3]
    f = 1.0 / (1.0 + c)
    K = [[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]]
    K2 = _mm(K, K)
    return _tr([[I3[i][j] + K[i][j] + f * K2[i][j] for j in range(3)] for i in range(3)])


def _two_hands(skl, G, Rz, drec, bmap, rows, glob):
    """turns rows[] of both arms (see arm_ik); glob holds Bip01 and the pelvis"""
    names = skl["names"]
    if not drec or "handL" not in names or "handR" not in names:
        return
    pL, pR = G[names.index("handL")][1], G[names.index("handR")][1]
    # the free hand's distance from the barrel's line, for a gun in either hand
    near = 1e9
    for hand, M3 in drec.values():
        att = skl.get("attach", {}).get(hand)
        if not att:
            continue
        bi, A, at = att
        Rh, ph = G[bi]
        Rg = _mm(_mm(Rh, _tr([list(r) for r in A])), M3)
        g = [ph[k] + _mv(Rh, list(at))[k] for k in range(3)]
        bar = _nv([Rg[k][1] for k in range(3)])
        o = pR if hand == "lt_hand" else pL
        d = [o[k] - g[k] for k in range(3)]
        t = sum(d[k] * bar[k] for k in range(3))
        near = min(near, math.sqrt(sum((d[k] - t * bar[k]) ** 2 for k in range(3))) * 100.0)
    w = max(0.0, min(1.0, (26.0 - near) / 10.0))
    if w <= 0.0:
        return
    pos = {}

    def place(nm):
        if nm in glob:
            return glob[nm][:3], glob[nm][3]
        if nm not in pos:
            Rp, tp = place(bmap[nm][1])
            v = bmap[nm][3]
            R = rows[nm] if nm in rows else Rp
            pos[nm] = (R, [tp[k] + v[0] * Rp[0][k] + v[1] * Rp[1][k] + v[2] * Rp[2][k] for k in range(3)])
        return pos[nm]
    H = {s: place("Bip01 %s Hand" % s)[1] for s in "LR"}
    want = _mv(Rz, _mv(C3, [(pR[k] - pL[k]) * 100.0 for k in range(3)]))
    e = [(want[k] - (H["R"][k] - H["L"][k])) * w * 0.5 for k in range(3)]
    for s, sg in (("R", 1.0), ("L", -1.0)):
        up, fo = "Bip01 %s UpperArm" % s, "Bip01 %s Forearm" % s
        S, E_ = place(up)[1], place(fo)[1]
        T = [H[s][k] + sg * e[k] for k in range(3)]
        a, b = math.dist(S, E_), math.dist(E_, H[s])
        dv = [T[k] - S[k] for k in range(3)]
        D = min(math.sqrt(sum(x * x for x in dv)), (a + b) * 0.999)
        u = _nv(dv)
        # the elbow stays on its side of the line shoulder - hand
        q = [E_[k] - S[k] for k in range(3)]
        n = [q[k] - sum(q[j] * u[j] for j in range(3)) * u[k] for k in range(3)]
        if math.sqrt(sum(x * x for x in n)) < 1e-3:
            continue
        n = _nv(n)
        x = (a * a + D * D - b * b) / (2.0 * D)
        y = math.sqrt(max(0.0, a * a - x * x))
        E2 = [S[k] + x * u[k] + y * n[k] for k in range(3)]
        T2 = [S[k] + D * u[k] for k in range(3)]
        rows[up] = _mm(rows[up], _turn([E_[k] - S[k] for k in range(3)], [E2[k] - S[k] for k in range(3)]))
        rows[fo] = _mm(rows[fo], _turn([H[s][k] - E_[k] for k in range(3)], [T2[k] - E2[k] for k in range(3)]))


def convert_clip(emt, ci, skl, B, bones, keep_root=True, yaw=0.0, aid=None, root_fix=None):
    """(.skc bytes, frames) of one disc clip for the stock human skeleton. B = flchar.bind(skl, body dmf) of the
    character the skin was built from; bones = mohskel.read_skd_bones of the stock skd"""
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    Rz = [[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]]
    J = stock_pose()
    T, s = flchar.repose(B, J)
    names = skl["names"]
    idx = {nm: i for i, nm in enumerate(names)}
    bind = {nm: (B[nm][1], list(B[nm][0])) for nm in names if nm in B}
    bmap = {b[0]: b for b in bones}
    order = [b[0] for b in bones]
    info = emt.clip_info(ci)
    poses = emt.frames(ci)
    hip0 = bind["Hip"][1]
    hipm = flchar.to_moh(hip0, s)
    hold = tag_hold(aid)
    drec = GUN_REC.get(_LEVEL[0], {})       # [fl110 option A] the decoded hold on the new hand tags (all families)
    rrec = None             # [nij31 9u] tag_weapon_right on the disc hold in rifle clips (FL_TWR9U=1 only)
    if hold.get("tag_weapon_right") == TAG_HOLD["rifle"]["tag_weapon_right"]:
        rrec = RIFLE_REC.get(_LEVEL[0])
    frames = []
    for k_, (_tick, root, ang) in enumerate(poses):
        if root_fix:            # [animgaps-13] e.g. the turn-fire's yaw as a residual about the engine's turn
            root = root_fix(k_, root)
        G = fl_globals(skl, ang, root, keep_root, root_loc=True)
        rows = {}
        for m, e in PRIMARY.items():
            if e not in idx or m not in J or e not in bind:
                continue
            i = idx[e]
            D = _mm(G[i][0], _tr(bind[e][0]))                 # disc delta from bind (column-vector)
            Dm = _mm(_mm(C3, D), _tr(C3))
            R = T[e][2] if e in T else I3
            Q = _mm(Dm, _tr(R))                               # undo the re-pose, then the clip's own turn
            rows[m] = [_mv(Rz, _mv(Q, ax)) for ax in J[m][1]]
        ch = {}
        dp = [G[idx["Hip"]][1][k] - hip0[k] for k in range(3)]
        dpm = [dp[1] * 100.0 * s, -dp[0] * 100.0 * s, dp[2] * 100.0 * s]
        # [nij31 9s] the pelvis is anchored at the disc hip bind (to_moh), not the stock rest pelvis: the disc model origin
        # is the entity origin, and the stock pelvis sat 5.8 cm ahead of his hip (vertcheck.py, sniper A + 1_1 BM01)
        porg = _mv(Rz, [hipm[k] + dpm[k] for k in range(3)])
        ch["Bip01 pos"] = (porg[0], porg[1], porg[2], 0.0)
        ch["Bip01 rot"] = (0.0, 0.0, 0.0, 1.0)
        ch["Bip01 Pelvis pos"] = (0.0, 0.0, 0.0, 0.0)
        ch["Bip01 Pelvis rot"] = mohskel.rows_to_quat(rows["Bip01 Pelvis"])
        glob = {"Bip01": [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0], porg],
                "Bip01 Pelvis": rows["Bip01 Pelvis"] + [porg]}
        if arm_ik(aid):         # [sofix 2026-12-24] both hands on the gun, as far apart as on the disc
            _two_hands(skl, G, Rz, drec, bmap, rows, glob)
        for nm, par, jt, v in bones:
            if nm in glob or par not in glob:
                continue
            P = glob[par]
            if jt == 0 and nm in rows:
                loc = _mm(rows[nm], _tr(P[:3]))                # local = global * parent^-1 (rows)
                ch[nm + " rot"] = mohskel.rows_to_quat(loc)
                glob[nm] = mohskel.mul(mohskel.quat_to_rows(ch[nm + " rot"]) + [list(v[0:3])], P)
            elif jt == 1 and nm in J and par in J:
                Jl = mohskel.mul([list(r) for r in J[nm][1]] + [list(J[nm][0])],
                                 mohskel.inv([list(r) for r in J[par][1]] + [list(J[par][0])]))
                ch[nm + " rot"] = mohskel.rows_to_quat(Jl[:3])
                ch[nm + " pos"] = tuple(Jl[3]) + (0.0,)
                glob[nm] = mohskel.mul(Jl, P)
            elif jt == 2 and nm in rows:     # thigh (IK shoulder): solve the leg forward, the foot target is its result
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
        ch["ORIGIN pos"], ch["ORIGIN rot"] = (0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.7071068, 0.7071068)
        for tg, (tp, tr) in hold.items():         # [animgaps-9] the weapon tags, stock hold (bug-11918)
            if tg in bmap:
                if rrec and tg == "tag_weapon_right":
                    dh = disc_hold(skl, G, Rz, s, glob.get(bmap[tg][1]), rrec, rigid=False)
                    if dh:
                        ch[tg + " pos"], ch[tg + " rot"] = dh
                        continue
                ch[tg + " pos"] = tuple(tp) + (0.0,)
                ch[tg + " rot"] = disc_gun_rot(tg, skl, G, Rz, glob.get(bmap[tg][1])) or tuple(tr)
        for tg, rec in drec.items():            # [fl110 option A] the disc's own hold, rigid in the record's hand
            old = disc_tag_for_name(tg)
            if old is None or old not in bmap:
                continue
            dh = disc_hold(skl, G, Rz, s, glob.get(bmap[old][1]), rec)
            if dh:
                _note_local(_LEVEL[0], tg, dh)
            if tg in bmap and pin_mode() == "tag":
                ch[tg + " pos"], ch[tg + " rot"] = dh if dh else ((0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0))
        frames.append(ch)
    chans = sorted(frames[0], key=lambda c: order.index(c.rsplit(" ", 1)[0]) if c.rsplit(" ", 1)[0] in order else 999)
    ft = info["frame_time"] / flanim.TICKS_PER_SECOND
    return mohskel.write_skc(ft, chans, frames), frames


def _unwrap(ys):
    out = [ys[0]]
    for y in ys[1:]:
        d = (y - out[-1] + 180.0) % 360.0 - 180.0
        out.append(out[-1] + d)
    return out


def _shots(emt, ci):
    """the clip's 0xc804 times in seconds"""
    return [t_ / flanim.TICKS_PER_SECOND for kind_, v_, t_ in emt.events(ci) if kind_ == "op" and v_[0] == 0xc804]


# [eng102-mg 2026-12-05] the gunner's hand hold (FL FIDELITY AN61): clip markers 0xc808 / 0xc809 post events 226 / 227
# (XBE jump table 0x376a0 at 0x37300), whose handlers in SoldierA_Roamer's gun states 970 / 975 / 981 (and the 1_1 nest
# crew's families) are bi_ff / bi_100 -> soldier vt 0x138 / 0x13c (0x67bc0 / 0x67be0): set / clear byte +0x4540 when a
# gun is attached at +0x4544 (bi_fd(gun, 1 = rt_hand, 0x4c83c769 = the grip node every disc weapon mesh carries)). While
# set, the body update (0x69003) places the gun's grip node on his rt_hand attach frame every frame. Written as server
# frame commands coop_mghand 1 / 0 (game.dll Actor: a no-op without a gun). FL_MGHAND=0: none
MG_HAND = {0xc808: "coop_mghand 1", 0xc809: "coop_mghand 0"}


def _mg_hand(emt, ci, n):
    """the clip's 0xc808 / 0xc809 as server frame command lines (a marker past the last frame lands on it, as the
    disc posts it when the clip ends; repeats of the same state are dropped)"""
    if os.environ.get("FL_MGHAND", "1") != "1":
        return []
    out, last = [], None
    ft = emt.clip_info(ci)["frame_time"]
    for kind_, v_, t_ in emt.events(ci):
        if kind_ == "op" and v_[0] in MG_HAND and v_[0] != last:
            out.append("\t\t\t%d %s" % (min(n - 1, int(round(t_ / ft))), MG_HAND[v_[0]]))
            last = v_[0]
    return out


def _build_fsm(emt, level, skl, B, bones, files, label, log, done, foley, classes):
    """[flbulk] the FSM clips of this definition's classes: in place (fl_w<id>, like IDLE) or one-shot motion (fl_m<id>,
    like MOVEFIRE) by the clip's own root travel; footsteps / kit rattle / GunBnk foley / anim-sound rows as the others"""
    taken = set(LOCO) | set(IDLE) | set(HANDLING) | set(STARTSTOP) | set(MOVEFIRE) | set(COMBAT_AIM) | set(COMBAT_FIRE)
    fd = FSM_DONE.setdefault(level, {})
    ex = EXTRA_LINES.setdefault(level, {})
    rows = []
    for aid in _fsm_ids(level, classes):
        if aid in taken:
            # [flrest102 2026-12-05] an aim grid a family plays (the b0 45 stance machines' aim / stand-up clips,
            # AN57): its length, for the script that holds it a clip at a time (anim/fl_stance.scr)
            a_ = emt.anims.get(aid)
            if aid in COMBAT_AIM and a_ and os.environ.get("FL_STANCE45", "1") == "1":
                ci_ = a_["variants"][0][0]
                try:
                    n_ = len(emt.frames(ci_))
                except Exception:
                    n_ = 0
                if n_ > 1:
                    ex.setdefault("fsmt%d" % aid, '\tlevel.fl_fsm_t[%d] = %.3f' % (
                        aid, (n_ - 1) * emt.clip_info(ci_)["frame_time"] / flanim.TICKS_PER_SECOND))
            continue
        a = emt.anims.get(aid)
        if not a:
            continue
        ci = a["variants"][0][0]
        # [fl110 2026-12-22, bug-13752] an MG aim grid's plain clip is its (0, 0) centre (FL FIDELITY AN53: the
        # selector gives the centre 1 - |x|). variants[0] is a corner on the disc ((-45, -45) for 784 / 826,
        # (-45, 45) for 2966 / 2967 on 1_1 and 1_3), so the "level" step aimed his hands ~45 deg off and down -
        # the held gun swung 42 deg off his aim on every centre pause / fire (d13j). FL_MGCENTRE=0: variants[0]
        if aid in FSM_MGAIM and os.environ.get("FL_MGCENTRE", "1") == "1":
            ci = _grid_centre(emt, a, ci)
        try:
            fr = emt.frames(ci)
        except Exception as e:
            log("flanimconv: fsm %d skipped (%s)" % (aid, e))
            continue
        if len(fr) < 2:
            continue
        tr = math.hypot(fr[-1][1]["x"] - fr[0][1]["x"], fr[-1][1]["y"] - fr[0][1]["y"])
        move = tr > FSM_TRAVEL
        alias = ("fl_m%d" if move else "fl_w%d") % aid
        path = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, alias)
        key = (level, label, "fsm%d" % aid)
        if path not in files:
            try:
                if move:
                    skc, info = convert_motion(emt, ci, skl, B, bones, aid=aid)
                else:
                    skc, fr_ = convert_clip(emt, ci, skl, B, bones, keep_root=True, aid=aid)
                    info = {"n": len(fr_), "secs": (len(fr_) - 1) * emt.clip_info(ci)["frame_time"] / flanim.TICKS_PER_SECOND}
            except Exception as e:
                log("flanimconv: %s skipped (%s)" % (alias, e))
                continue
            if not skc:
                continue
            files[path] = skc
            cmds = loco_events(emt, ci, info["n"], level)
            for kind_, v_, t_ in emt.events(ci):
                if kind_ == "op" and v_[0] in (0xc806, 0xc80f) and not isinstance(v_[1], tuple):
                    c_ = snd_cmd(level, v_[0], v_[1], foley)
                    if c_:
                        cmds.append("\t\t\t%d %s" % (min(info["n"] - 1, int(round(t_ / emt.clip_info(ci)["frame_time"]))), c_))
            LOCO_EV[key] = (cmds, info)
        if key not in LOCO_EV:
            continue
        cmds, info = LOCO_EV[key]
        srv = _mg_hand(emt, ci, info["n"])      # [eng102-mg] the hand hold
        if srv:
            rows.append("%s\t\tanim/%s/%s.skc\n\t{\n%s\t\tserver\n\t\t{\n%s\n\t\t}\n\t}" % (
                alias, label, alias, ("\t\tclient\n\t\t{\n%s\n\t\t}\n" % "\n".join(cmds)) if cmds else "", "\n".join(srv)))
        elif cmds:
            rows.append("%s\t\tanim/%s/%s.skc\n\t{\n\t\tclient\n\t\t{\n%s\n\t\t}\n\t}" % (alias, label, alias, "\n".join(cmds)))
        else:
            rows.append("%s\t\tanim/%s/%s.skc" % (alias, label, alias))
        fd[aid] = alias
        ex.setdefault("fsm%d" % aid, '\tlevel.fl_fsm_a[%d] = "%s"' % (aid, alias))
        # [nativeai101 2026-12-04] the MG gunner's aim pitch (FL FIDELITY AN53): his fire / pause clips are 5-variant
        # aim grids (corners pitch / yaw +-45, the centre 0 / 0). The disc's class-1002 selector (0x356f0) weighs them
        # by the aim (0x34ea0): at yaw 0 and pitch x (normalised -1..1) the centre gets 1 - |x|, each corner of that
        # pitch side |x| / 2. MOHAA's turret think does not blend by pitch (it never sets the gun dir), so the converter
        # writes the half and full steps each way (_u1 / _u2 / _d1 / _d2) and anim/fl_mg.scr picks one by the pitch
        if aid in FSM_MGAIM and not move and len(a["variants"]) >= 5 and os.environ.get("FL_MGPITCH", "1") == "1":
            for sfx, frames in _mg_pitch(emt, a, skl, B, bones, aid).items():
                pa = alias + sfx
                pp = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, pa)
                if pp not in files:
                    order = [b_[0] for b_ in bones]
                    chans = sorted(frames[0], key=lambda c: order.index(c.rsplit(" ", 1)[0]) if c.rsplit(" ", 1)[0] in order else 999)
                    files[pp] = mohskel.write_skc(emt.clip_info(ci)["frame_time"] / flanim.TICKS_PER_SECOND, chans, frames)
                if cmds:
                    rows.append("%s\t\tanim/%s/%s.skc\n\t{\n\t\tclient\n\t\t{\n%s\n\t\t}\n\t}" % (pa, label, pa, "\n".join(cmds)))
                else:
                    rows.append("%s\t\tanim/%s/%s.skc" % (pa, label, pa))
            ex.setdefault("fsmap%d" % aid, '\tlevel.fl_fsm_ap[%d] = 1' % aid)
        if aid in SNIPER_PATH and move:
            # [fl-pass 2026-12-14] SETGRAVITY(0): the hit man goes over the edge and swings on his line; the engine's walk
            # physics would drop him, so the script carries him along the clip's own root path (units, forward / left)
            _s, kf_ = convert_clip(emt, ci, skl, B, bones, keep_root=True, aid=aid)
            p0_ = kf_[0]["Bip01 pos"]
            ex.setdefault("fsmry%d" % aid, "\n".join(
                ["\tlevel.fl_fsm_rn[%d] = %d" % (aid, len(kf_))] +
                ["\tlevel.fl_fsm_rx[%d][%d] = %.1f\n\tlevel.fl_fsm_ry[%d][%d] = %.1f" % (
                    aid, k_, (f_["Bip01 pos"][0] - p0_[0]) * 0.52, aid, k_, (f_["Bip01 pos"][1] - p0_[1]) * 0.52)
                 for k_, f_ in enumerate(kf_, 1)]))
        # [flgroups 2026-12-01] every FSM clip's length (the MG crew driver waits on it; the gunner's burst range)
        ex.setdefault("fsmt%d" % aid, '\tlevel.fl_fsm_t[%d] = %.3f' % (aid, info["secs"]))
        if aid in FSM_SHOTS:     # [flmg99] the shot marks (anim/fl_mg.scr::marks)
            for k_, s_ in enumerate(_shots(emt, ci), 1):
                ex.setdefault("fsmsh%d_%d" % (aid, k_), '\tlevel.fl_fsm_sh[%d][%d] = %.3f' % (aid, k_, s_))
        if move:
            ex.setdefault('t"%s"' % alias, '\tlevel.fl_mv_t["%s"] = %.3f' % (alias, info["secs"]))
    return rows


def _build_movefire(emt, level, skl, B, bones, files, label, log, done):
    """[animgaps-13] fl_m<id> one-shot motion clips (MOVEFIRE) and fl_m<id>_<k> turn variants (TURNFIRE) for one body;
    their tables go to EXTRA_LINES[level] once (the clips are the same ids for every body)"""
    ex = EXTRA_LINES.setdefault(level, {})
    rows = []

    def row(alias, path_alias, cmds, srv=()):
        body = ""
        if cmds:
            body += "\t\tclient\n\t\t{\n%s\n\t\t}\n" % "\n".join(cmds)
        if srv:
            body += "\t\tserver\n\t\t{\n%s\n\t\t}\n" % "\n".join(srv)
        rows.append("%s\t\tanim/%s/%s.skc%s" % (alias, label, path_alias, ("\n\t{\n%s\t}" % body) if body else ""))

    def one(aid, ci, alias, root_fix=None):
        path = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, alias)
        if path not in files:
            try:
                skc, info = convert_motion(emt, ci, skl, B, bones, aid=aid, root_fix=root_fix)
            except Exception as e:
                log("flanimconv: %s skipped (%s)" % (alias, e))
                return None
            if not skc:
                return None
            files[path] = skc
            LOCO_EV[(level, label, alias)] = (loco_events(emt, ci, info["n"], level), info)
        cmds, info = LOCO_EV[(level, label, alias)]
        srv = ["\t\t\t0 weaponcommand mainhand attachtohand offhand"] if aid in PISTOL_TURN or aid in PISTOL_MOVES else []
        row(alias, alias, cmds, srv)
        ex.setdefault('t"%s"' % alias, '\tlevel.fl_mv_t["%s"] = %.3f' % (alias, info["secs"]))
        if aid == 14186 and info.get("travel") is not None:
            # [flfull 2026-12-05] the slide into a cover point: its root travel (units), so the port starts it that far out
            ex.setdefault('d"%s"' % alias, '\tlevel.fl_mv_d["%s"] = %.1f' % (alias, info["travel"]))
        for k_, s_ in enumerate(_shots(emt, ci), 1):
            ex.setdefault('s"%s"%d' % (alias, k_), '\tlevel.fl_mv_sh["%s"][%d] = %.3f' % (alias, k_, s_))
        return info

    for aid in MOVEFIRE:
        a = emt.anims.get(aid)
        if not a:
            continue
        if one(aid, a["variants"][0][0], "fl_m%d" % aid):
            done.add(aid)
    for aid in TURNFIRE:
        a = emt.anims.get(aid)
        if not a:
            continue
        k = 0
        for ci, _w, prm in a["variants"]:
            if not prm:
                continue
            W = struct.unpack_from("<9I", emt.d, prm + 4)
            ys = _unwrap([r_["yaw"] for _t, r_, _a in emt.frames(ci)])
            n = len(ys)
            if n < 2:
                continue
            tot = ys[-1] - ys[0]
            res = [ys[i] - ys[0] - tot * i / (n - 1.0) for i in range(n)]
            k += 1
            info = one(aid, ci, "fl_m%d_%d" % (aid, k), lambda i, r, res=res: dict(r, yaw=res[i]))
            if not info:
                k -= 1
                continue
            deg = lambda v: (v & 0xffffff) * 360.0 / 16777216.0
            ex.setdefault("tf%d_%d" % (aid, k), "\tlevel.fl_tf_lo[%d][%d] = %.1f\n\tlevel.fl_tf_hi[%d][%d] = %.1f\n"
                          "\tlevel.fl_tf_yaw[%d][%d] = %.1f" % (aid, k, deg(W[3]), aid, k, deg(W[4]), aid, k, tot))
        if k:
            ex["tfn%d" % aid] = "\tlevel.fl_tf_n[%d] = %d" % (aid, k)
            done.add(aid)
    return rows


# [nij31 pass 9] 3_1 added for the classes it places (roamers A / B / C, the corner / low-object ambushers) and the
# MG machine: its men run the same anim/fl_fsm.scr machines and asked for these clips (FL FIDELITY NB rows)
# [flbulk 2026-12-01] the disc classes' OWN animation machines (FIDELITY AN24): every clip the families that the MOHAA
# side plays can pick (anim/fl_fsm.scr, translated from each class's behaviour script by
# docs/proposals/flbulk_2026-12-01/tools/flfsm.py: SoldierB / C_Roamer idle + alert, the balcony man's idle / alert /
# curious, the workers' and the supervisor's work loops, the leaning men, the ambushers' hide + spring, the Sealed
# Orders talker / listener). class -> (levels, ids). Written for a definition only when a placed man of that class uses
# it (flchar passes the classes); a clip already written by another family (IDLE, LOCO...) keeps its alias. An id with
# root travel over FSM_TRAVEL m -> one-shot motion clip fl_m<id> (the travel in the deltas), else in place fl_w<id>;
# level.fl_fsm_a[id] names it. FL_FSM=0: none
FSM = {
    "EnemyCornerAmbush_Left": ('1_3 3_1', (2835, 2836, 14160, 14172,)),
    "EnemyCornerAmbush_Right": ('1_3', (2833, 2834, 14153, 14169,)),
    "EnemyLowObjAmbush": ('1_3 3_1', (2951, 2952, 2953, 2954, 2955, 14453, 14481, 14482,)),
    "LeaningTableNazi": ('1_3', (1372, 3000, 3001, 3002, 3003, 3004, 3005, 3006, 3007, 3008,)),
    # [flwire .109] the two 1_3 talkers (recs 57 / 58): their idle machines b1 998 / 1015 (b0 79 / 80 -> 81 / 82 -> L09aa).
    # The reaction families 1010 / 1027 (6065-6068) need event 73, which no 1_3 trigger sends them: never played
    "Talk_Generic": ('1_3', (6051, 6052, 6053, 6054, 6055, 6056, 6057, 6058, 6059, 6060, 6061, 6062, 6063, 6064, 6069, 6070,)),
    "SoldierA_Balcony": ('1_3', (14218, 14219, 14220, 14221, 14222, 14223, 14323, 14346, 14347, 14348, 14349, 14350, 14351, 14353,
            14354, 14355, 14356, 14357, 14358, 14359, 14360, 14361, 14362, 14363, 14364, 14365, 14366, 14367,
            14368, 14369, 14370, 14371, 14372, 14373, 14374, 14375, 14376, 14377, 14378, 14379, 14380, 14381,
            14382, 14383, 14384, 14386, 14388, 14389, 14390, 14391, 14392, 14393,)),
    # [nij31 pass 9] 3_1's bridge-top snipers: the scene the level's messages 110 / 111 / 108 / 484 drive (their idle,
    # the talk, A's fall off the tower top and its landing); flfsm31.py families SoldierA_ScriptedSniperA_1 / B_1
    "SoldierA_ScriptedSniperA": ('3_1', (550, 551, 552, 553, 584, 585, 586, 587, 588, 589, 14392, 14393,)),
    "SoldierA_ScriptedSniperB": ('3_1', (500, 501, 502, 555, 556, 557, 558, 559, 583, 590, 591, 592, 593, 594,
            595, 596, 597, 598, 14392, 14393,)),
    # [nij31-scenes 2026-12-13] 3_1's other placed classes (flfsm31.py ids.py.txt; FIDELITY NB62-NB64); 862 / 864 / 866 =
    # the sitters' get-up clips (b1 1014 of each class, played by maps/coop_fl_3_1.scr::fl31_down)
    "AmmoMan_Gravity": ('3_1', (4190, 4191, 4192, 4193, 4194, 4195, 4198, 4199,)),
    "Idle_Sitter1_Ground": ('3_1', (763, 862,)),
    "Idle_Sitter2_Ground": ('3_1', (755, 756, 757, 758, 759, 760, 761, 762, 794, 864,)),
    "Idle_Sitter3_Ground": ('3_1', (750, 751, 752, 753, 754, 866,)),
    "LeaningWallGuard": ('3_1', (14438, 14439, 14440, 14441, 14442, 14443, 14444,)),
    "SoldierA_SniperA": ('3_1', (503, 507, 508, 509, 510, 550, 551, 552, 553, 564, 565, 566, 567, 571, 572, 573, 580, 582,)),
    "SoldierA_SniperB": ('3_1', (503, 507, 508, 509, 510, 555, 556, 557, 558, 559, 564, 565, 566, 567, 571, 572, 573, 580,
            582,)),
    "SoldierA_SniperC": ('3_1', (503, 507, 508, 509, 510, 561, 562, 564, 565, 566, 567, 571, 572, 573, 574, 575, 576, 577,
            580, 582,)),
    "Worker_Reactive_Hammer": ('3_1', (2419, 2420, 2421, 2422, 2423, 2424, 2425, 2426, 2427, 2428, 2429, 2430, 2431, 2432,
            2433, 2870, 2873, 2876, 2877, 2880, 2881, 2882, 2889, 2890, 2892, 2894, 2896, 2898,)),
    "Worker_Reactive_Screwdriver": ('3_1', (2381, 2434, 2435, 2436, 2437, 2438, 2439, 2440, 2441, 2442, 2443, 2872, 2875,
            2876, 2877, 2880, 2881, 2882, 2889, 2890, 2893, 2894, 2896, 2898,)),
    "Worker_Reactive_Supervisor": ('3_1', (2382, 2383, 2384, 2385, 2386, 2387, 2388, 2389, 2390, 2391, 2392, 2393, 2394, 2395,
            2396, 2397, 2398, 2399, 2400, 2401, 2402, 2403, 2851, 2852, 2853, 2855, 2856, 2857, 2858, 2862, 2899,)),
    "SoldierA_MachineGunNest": ('1_1', (750, 751, 752, 753, 754, 755, 756, 757, 758, 759, 760, 761, 762, 763,
            764, 765, 766, 767, 769, 770, 771, 772, 773, 774, 775, 776, 777, 778,
            779, 780, 781, 782, 783, 784, 785, 786, 787, 788, 789, 790, 791, 792,
            794, 795, 796, 797, 798, 799, 800, 801, 802, 803, 804, 805, 808, 810,
            811, 812, 813, 814, 815, 816, 817, 818, 819, 820, 821, 822, 823, 824,
            825, 826, 827, 829, 830, 831, 832, 833, 834, 835, 836, 837, 838, 839,
            840, 841, 842, 843, 844, 845, 846, 847, 848, 849, 850, 851, 852, 854,
            855, 856, 857, 860, 861, 862, 863, 864, 865, 866, 867, 868, 869, 870,
            871, 2963, 2964, 2965, 2966, 2967, 2968, 2969, 2970, 2972,)),
    # [flrest102 2026-12-05] + the b0 45 stance machines (b1 324 / 433 / 499 / 619, FL FIDELITY AN57): the aims and
    # rolls are COMBAT_AIM / MOVEFIRE clips already (taken), the Panzerschreck's 1931 / 1935-1938 are not in the clip
    # file; their turns 14103 / 14096 / 14098 are TURNFIRE variant sets (anim/fl_stance.scr plays them through
    # fl_walk.scr::mvturn), 14092 the Panzerschreck's: left out here
    "SoldierA_Roamer": ('1_1 1_3 3_1', (862, 864, 866, 1931, 1935, 1936, 1937, 1938, 2209, 2216, 2219, 2234, 2235, 2236,
            2237, 2238, 14000, 14080, 14081, 14082, 14083, 14084, 14085, 14086, 14087, 14088, 14089, 14113,
            14114, 14115, 14116, 14117, 14118, 14119, 14120, 14121, 14122, 14129, 14130, 14131, 14134, 14135,
            14137, 14138, 14140, 14144, 14146, 14147,)),
    "SoldierB_Roamer": ('1_1 1_3 3_1', (1900, 1907, 1908, 1909, 1910, 1912, 1913, 1914, 1915, 1916, 1917, 1918, 1919, 1920,
            1921, 1922, 1923, 1924, 1925, 14328, 14329, 14330, 14331, 14332, 14333, 14334, 14335, 14336,
            14337, 14338, 14339, 14340, 14341, 14342, 14343,)),
    "SoldierC_Roamer": ('1_1 1_3 3_1', (1900, 1907, 1908, 1909, 1910, 1912, 1913, 1914, 1915, 1916, 1917, 1918, 1919, 1920,
            1921, 1922, 1923, 1924, 1925, 14346, 14347, 14348, 14349, 14350, 14351, 14352, 14353, 14354,
            14355, 14356, 14357, 14358, 14359, 14360, 14361, 14362, 14363, 14364,)),
    "TransHangout_SoldierListener1": ('1_1', (14419, 14420, 14421, 14422, 14423, 14424, 14425, 14426,)),
    "TransHangout_SoldierTalker1": ('1_1', (14397, 14398, 14399, 14400, 14401, 14402, 14403, 14404, 14405, 14406, 14407,)),
    "Worker_Soldier_Hammer": ('1_3', (2419, 2420, 2421, 2422, 2423, 2424, 2425, 2426, 2427, 2428, 2429, 2430, 2431, 2432,
            2433, 2870, 2873, 2892,)),
    "Worker_Soldier_ScrewDriver": ('1_3', (2381, 2434, 2435, 2436, 2437, 2438, 2439, 2440, 2441, 2442, 2443, 2872, 2875, 2893,)),
    "Worker_Soldier_WallPanel": ('1_3', (2404, 2405, 2406, 2407, 2408, 2409, 2410, 2411, 2412, 2413, 2414, 2415, 2416, 2417,
            2418, 2871, 2874,)),
    "Worker_Supervisor": ('1_3', (2382, 2383, 2384, 2385, 2386, 2387, 2388, 2389, 2390, 2391, 2392, 2393, 2394, 2395,
            2396, 2397, 2398, 2399, 2400, 2401, 2402, 2403,)),
}
FSM_TRAVEL = 0.25
FSM_DONE = {}       # level -> {id: alias}


# [flmg99 2026-12-03] SoldierA_Roamer's own mounted-gun machine (b1 970-997; anim/fl_mg.scr, FIDELITY AN44): a soldier
# the MMGPoint claim rule runs to a gun mounts (853 / 2971), idles on it (776 / 777 or 2963-2965), fires (784 / 2967) and
# pauses (826 / 2966), is hit (823 / 2969 / 2970), dies (810 / 2968 / 2972) and leaves it (865).
# [flfull 2026-12-06] Sealed Orders too (FL FIDELITY AN213): its MMGPoints 272 / 393 / 415 are type 1 (853 mount); the
# claim rule needs a target in the gun's cone, which TRACE_mg_ambush_end never had. FL_MGGUN=0: none
FSM_MG = ("1_1 1_3 3_1", (776, 777, 784, 810, 823, 826, 853, 865, 2963, 2964, 2965, 2966, 2967, 2968, 2969, 2970, 2971, 2972))
# the fire clips whose 0xc804 marks fire the gun (level.fl_fsm_sh[id][k], seconds; coop_flmgshot)
FSM_SHOTS = (784, 2967)
FSM_MGAIM = (784, 826, 2966, 2967)    # [nativeai101] the gunner's aim grids written with pitch steps (FL AN53)


def _grid_centre(emt, a, default):
    """[bug-13752] the clip index of an aim grid's (0, 0) variant (params W1 = pitch, W2 = yaw), else default"""
    for ci, _w, prm in a["variants"]:
        W = struct.unpack_from("<9i", emt.d, prm + 4) if prm else (0,) * 9
        if (W[1], W[2]) == (0, 0):
            return ci
    return default


def _mg_pitch(emt, a, skl, B, bones, aid):
    """[nativeai101] {'_u1', '_u2', '_d1', '_d2': frames} of one 5-variant MG aim grid: x = +-0.5 / +-1 by 0x34ea0's
    weights (centre 1 - |x|, the two corners of that pitch side |x| / 2 each)"""
    byp = {}
    for ci, _w, prm in a["variants"]:
        W = struct.unpack_from("<9i", emt.d, prm + 4) if prm else (0,) * 9
        byp[(W[1], W[2])] = ci
    if (0, 0) not in byp:
        return {}
    fr = {k: convert_clip(emt, ci, skl, B, bones, keep_root=True, aid=aid)[1] for k, ci in byp.items()}
    n = min(len(f) for f in fr.values())
    c = fr[(0, 0)][:n]
    out = {}
    for sfx, p in (("_u", 45), ("_d", -45)):
        two = [fr[k][:n] for k in fr if k[0] == p]
        if len(two) != 2:
            continue
        full = _blend2(two[0], two[1])
        out[sfx + "2"] = full
        out[sfx + "1"] = _blend2(c, full)
    return out


def _fsm_ids(level, classes):
    out = set()
    for c in list(classes or ()) + ["SoldierA_Roamer"]:     # Roamer's own families (909): every soldier
        lv, ids = FSM.get(c, ("", ()))
        if level in lv.split():
            out.update(ids)
    if os.environ.get("FL_MGGUN", "1") == "1" and level in FSM_MG[0].split():
        out.update(FSM_MG[1])
    return sorted(out)


def build(emt_bytes, level, skl, B, skd_bytes, files, label, log=print, foley=(), classes=()):
    """write the scene clips for one disc BODY (label = its .dmf name, lower case, e.g. bm22: the retarget depends
    only on the body's bind pose, so the men who share a body share the files) as models/human/fl_<level>/anim/
    <label>/fl_a<id>[_<n>].skc; returns the tik 'animations' block text ("" when nothing was written)"""
    emt = flanim.Emt(emt_bytes)
    bones = mohskel.read_skd_bones(skd_bytes)
    rows = []
    _LEVEL[0] = level       # [nij31 9u] convert_clip's level (GUN_REC)
    for aid, loop in list(SCENES.items()) + list(SCENES_LEVEL.get(level, {}).items()):
        a = emt.anims.get(aid)
        if not a:
            continue
        seen = []
        for ci, _w, _p in a["variants"]:
            if ci in seen:
                continue
            seen.append(ci)
            alias = "fl_a%d" % aid if len(seen) == 1 else "fl_a%d_%d" % (aid, len(seen))
            path = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, alias)
            srv_left = aid in PISTOL_LEFT and level in PISTOL_LEFT_SCENES
            if path in files:
                if srv_left:
                    rows.append("%s\t\tanim/%s/%s.skc\n\t{\n\t\tserver\n\t\t{\n\t\t\t0 weaponcommand mainhand "
                                "attachtohand offhand\n\t\t}\n\t}" % (alias, label, alias))
                else:
                    rows.append("%s		anim/%s/%s.skc" % (alias, label, alias))
                continue
            try:
                skc, _ = convert_clip(emt, ci, skl, B, bones, aid=aid)       # _ = the frames
            except Exception as e:      # never fail the conversion: this alias is left out
                log("flanimconv: %s clip %d skipped (%s)" % (alias, ci, e))
                continue
            if loop:
                skc = skc[:8] + struct.pack("<i", struct.unpack_from("<i", skc, 8)[0] | 0x20) + skc[12:]
            files[path] = skc
            cmds = []
            nframes = max(1, len(_))
            for kind_, v_, t_ in emt.events(ci):
                if kind_ == "op":
                    c_ = step_cmd(v_[0], v_[1] if not isinstance(v_[1], tuple) else None, level)    # [sndwire100]
                    if not c_ and v_[0] in (0xc806, 0xc80f) and not isinstance(v_[1], tuple):
                        c_ = snd_cmd(level, v_[0], v_[1], foley)
                    if c_:
                        fr = min(nframes - 1, int(round(t_ / emt.clip_info(ci)["frame_time"])))
                        cmds.append("\t\t\t%d %s" % (fr, c_))
            srvb = "\n\t\tserver\n\t\t{\n\t\t\t0 weaponcommand mainhand attachtohand offhand\n\t\t}" if srv_left else ""
            if cmds:
                rows.append("%s\t\tanim/%s/%s.skc\n\t{\n\t\tclient\n\t\t{\n%s\n\t\t}%s\n\t}" % (
                    alias, label, alias, "\n".join(cmds), srvb))
            elif srvb:
                rows.append("%s\t\tanim/%s/%s.skc\n\t{%s\n\t}" % (alias, label, alias, srvb))
            else:
                rows.append("%s\t\tanim/%s/%s.skc" % (alias, label, alias))
    # [animgaps-6] the walk-set locomotion loops (LOCO); the ids written go into LOCO_DONE[level] for flchar
    import os
    if os.environ.get("FL_LOCO", "1") == "1":
        done = LOCO_DONE.setdefault(level, set())
        for aid in LOCO + IDLE + HANDLING:
            a = emt.anims.get(aid)
            if not a:
                continue
            ci = a["variants"][0][0]
            alias = "fl_w%d" % aid
            # [flfull 2026-12-05] the pose state the clip itself sets (op 0xc811 n -> event 255, param n - 1 -> m29.f38;
            # XBE 0x37490): level.fl_c811p / fl_c811t[id] = the last such pose and its time (s), for the hit / death draw
            # (anim/fl_walk.scr::c811pose; FL FIDELITY AN202). FL_C811=0: none
            if os.environ.get("FL_C811", "1") == "1":
                try:
                    c8_ = [(v_[1] - 1, t_ / flanim.TICKS_PER_SECOND) for k_, v_, t_ in emt.events(ci)
                           if k_ == "op" and v_[0] == 0xc811 and not isinstance(v_[1], tuple)]
                except Exception:
                    c8_ = []
                if c8_:
                    EXTRA_LINES.setdefault(level, {})["c811_%d" % aid] = \
                        "\tlevel.fl_c811p[%d] = %d\n\tlevel.fl_c811t[%d] = %.3f" % (aid, c8_[-1][0], aid, c8_[-1][1])
            path = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, alias)
            if path not in files:
                try:
                    if aid in IDLE or aid in HANDLING:
                        skc, fr_ = convert_clip(emt, ci, skl, B, bones, keep_root=True, aid=aid)
                        info = {"n": len(fr_)}
                    else:
                        skc, info = convert_loco(emt, ci, skl, B, bones, aid=aid)
                except Exception as e:
                    log("flanimconv: %s clip %d skipped (%s)" % (alias, ci, e))
                    continue
                if not skc:
                    continue
                files[path] = skc
                LOCO_EV[(level, label, aid)] = loco_events(emt, ci, info["n"], level)
                if aid in HANDLING:     # [animgaps-7] the clip's own GunBnk foley (0xc806 n), as the SCENES rows
                    for kind_, v_, t_ in emt.events(ci):
                        if kind_ == "op" and v_[0] in (0xc806, 0xc80f) and not isinstance(v_[1], tuple):
                            c_ = snd_cmd(level, v_[0], v_[1], foley)
                            if c_:
                                fr = min(info["n"] - 1, int(round(t_ / emt.clip_info(ci)["frame_time"])))
                                LOCO_EV[(level, label, aid)].append("\t\t\t%d %s" % (fr, c_))
                if aid in RUNFIRE:      # [animgaps-9] the shots of a run-fire loop, server side
                    LOCO_EV[(level, label, "f%d" % aid)] = [
                        "\t\t\t%d fire" % min(info["n"] - 1, int(round(t_ / emt.clip_info(ci)["frame_time"])))
                        for kind_, v_, t_ in emt.events(ci) if kind_ == "op" and v_[0] == 0xc804]
                if aid in PISTOL_LEFT:  # [animgaps-10] the disc pistol reload: the gun in the left hand
                    LOCO_EV[(level, label, "f%d" % aid)] = ["			0 weaponcommand mainhand attachtohand offhand"]
                if aid in THROW_SRV:    # [animgaps-10] the grenade throw's hand change / release, server side
                    srv_ = []
                    for when_, cmd_ in THROW_SRV[aid]:
                        if when_ == "end":
                            srv_.append("\t\t\t%d %s" % (max(0, info["n"] - 2), cmd_))
                        else:
                            srv_ += ["\t\t\t%d %s" % (min(info["n"] - 1, int(round(t_ / emt.clip_info(ci)["frame_time"]))), cmd_)
                                     for kind_, v_, t_ in emt.events(ci) if kind_ == "op" and v_[0] == when_][:1]
                    LOCO_EV[(level, label, "f%d" % aid)] = srv_
            cmds = LOCO_EV.get((level, label, aid), [])
            srv = LOCO_EV.get((level, label, "f%d" % aid), [])
            if srv:
                rows.append("%s\t\tanim/%s/%s.skc\n\t{\n%s\t\tserver\n\t\t{\n%s\n\t\t}\n\t}" % (
                    alias, label, alias, ("\t\tclient\n\t\t{\n%s\n\t\t}\n" % "\n".join(cmds)) if cmds else "",
                    "\n".join(srv)))
            elif cmds:
                rows.append("%s\t\tanim/%s/%s.skc\n\t{\n\t\tclient\n\t\t{\n%s\n\t\t}\n\t}" % (
                    alias, label, alias, "\n".join(cmds)))
            else:
                rows.append("%s\t\tanim/%s/%s.skc" % (alias, label, alias))
            done.add(aid)
        # [animgaps-7] walk / run starts and stops: one-shot motion clips (FIDELITY AN1 c)
        mv = MOVE_INFO.setdefault(level, {})
        for aid in STARTSTOP:
            a = emt.anims.get(aid)
            if not a:
                continue
            alias = "fl_w%d" % aid
            path = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, alias)
            if path not in files:
                try:
                    skc, info = convert_motion(emt, a["variants"][0][0], skl, B, bones, aid=aid)
                except Exception as e:
                    log("flanimconv: %s skipped (%s)" % (alias, e))
                    continue
                if not skc:
                    continue
                files[path] = skc
                mv[aid] = (info["travel"], info["secs"])
                LOCO_EV[(level, label, aid)] = loco_events(emt, a["variants"][0][0], info["n"], level)
            cmds = LOCO_EV.get((level, label, aid), [])
            if cmds:
                rows.append("%s\t\tanim/%s/%s.skc\n\t{\n\t\tclient\n\t\t{\n%s\n\t\t}\n\t}" % (
                    alias, label, alias, "\n".join(cmds)))
            else:
                rows.append("%s\t\tanim/%s/%s.skc" % (alias, label, alias))
            done.add(aid)
        # [animgaps-8] the aim / fire grids as fl_c<id> + _up / _down (FIDELITY AN5)
        snip = any(c in SNIPER_CLS for c in (classes or ()))
        for aid in COMBAT_AIM + COMBAT_FIRE + GRID_ONCE + (SNIPER_AIM + SNIPER_FIRE + SNIPER_ONCE if snip else ()):
            if aid not in emt.anims:
                continue
            alias = "fl_c%d" % aid
            path = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, alias)
            if path not in files:
                try:
                    trip, cc = convert_grid(emt, aid, skl, B, bones, aid in COMBAT_AIM + SNIPER_AIM)
                except Exception as e:
                    log("flanimconv: %s skipped (%s)" % (alias, e))
                    continue
                for sfx, skc in trip.items():
                    files["models/human/fl_%s/anim/%s/%s%s.skc" % (level, label, alias, sfx)] = skc
                ev = []
                if aid in PISTOL_LEFT:
                    ev.append("			0 weaponcommand mainhand attachtohand offhand")
                if aid in COMBAT_FIRE + SNIPER_FIRE:
                    nfr = max(1, struct.unpack_from("<i", trip[""], 44)[0])
                    for kind_, v_, t_ in emt.events(cc):
                        if kind_ == "op" and v_[0] == 0xc804:
                            ev.append("\t\t\t%d fire" % min(nfr - 1, int(round(t_ / emt.clip_info(cc)["frame_time"]))))
                LOCO_EV[(level, label, "c%d" % aid)] = ev
            ev = LOCO_EV.get((level, label, "c%d" % aid), [])
            if ev:
                rows.append("%s\t\tanim/%s/%s.skc\n\t{\n\t\tserver\n\t\t{\n%s\n\t\t}\n\t}" % (
                    alias, label, alias, "\n".join(ev)))
            else:
                rows.append("%s\t\tanim/%s/%s.skc" % (alias, label, alias))
            for sfx in ("_up", "_down"):
                rows.append("%s%s\t\tanim/%s/%s%s.skc" % (alias, sfx, label, alias, sfx))
            done.add(aid)
        # [flbulk 2026-12-01] the class machines' clips (FSM; FIDELITY AN24)
        if os.environ.get("FL_FSM", "1") == "1":
            rows += _build_fsm(emt, level, skl, B, bones, files, label, log, done, foley, classes)
        # [animgaps-13] the stand attack moves and the turn-fire variants (FIDELITY AN5 d / e)
        if os.environ.get("FL_MOVEFIRE", "1") == "1":
            rows += _build_movefire(emt, level, skl, B, bones, files, label, log, done)
        # [flgaps] the balcony death (SoldierA_Balcony state 957) for the engine's balcony-killed machine
        if os.environ.get("FL_BALCONY", "1") == "1":
            rows += _build_balcony(emt, level, skl, B, bones, files, label, log)
        # [flbehav 2026-12-03] the grenade reactions (b1 818-870) for the stock grenade thinks (FIDELITY AN34)
        if os.environ.get("FL_GRENADE", "1") == "1":
            rows += _build_grenade(emt, level, skl, B, bones, files, label, log)
        # [eng102] the blast throw's airborne / landing clips (b1 888 / 897; FIDELITY AN60)
        if os.environ.get("FL_BLAST", "1") == "1":
            rows += _build_blast(emt, level, skl, B, bones, files, label, log)
    # [animgaps-7] the disc deaths (8301 variants) as fl_d<clip> (FIDELITY AN3); FL_DEATH=0: none
    if os.environ.get("FL_DEATH", "1") == "1":
        dd = DEATH_DONE.setdefault(level, [])
        have = {(r[0], r[1]) for r in dd}
        for aid in DEATH_IDS + (SNIPER_HIT if any(c in SNIPER_CLS for c in (classes or ())) else ()):
            a = emt.anims.get(aid)
            if not a:
                continue
            kind = 1 if aid == 8300 else 2 if aid in SNIPER_HIT else 0
            for ci, _w, prm in a["variants"]:
                ae_ = struct.unpack_from("<9I", emt.d, prm + 4)[6:8] if prm else (0, 0)
                # OFF by default (flgroups run b1): + 62 clips per 1_3 body pushed the session's skeletor cache past
                # MAX_TIKI_ALIASES (8192 distinct .skc, tiki_files.cpp SkeletorCacheLoadData 'Cache full') once the
                # trigger-crossing run had spawned every body: later men lost ALL their disc clips. FL_HITPOSE=1 = on
                # [flanvil 2026-12-02] ON by default: the exe's cache is 16384 since v1.10.96 (engine bc74999d, bug-12021);
                # FL_HITPOSE=0 = off (FIDELITY AN33)
                hp_ = os.environ.get("FL_HITPOSE", "1") == "1" and hit_pose_ok(emt, prm)
                hq_ = os.environ.get("FL_HITPORT", "1") == "1" and hit_port_ok(emt, prm, level)     # [flanim100] AN47
                if kind == 1 and not hit_ok(emt, ci, prm) and not (ae_[0] and os.environ.get("FL_FSM", "1") == "1") \
                        and not hp_ and not hq_:
                    continue
                alias = ("fl_h%d" if kind else "fl_d%d") % ci
                path = "models/human/fl_%s/anim/%s/%s.skc" % (level, label, alias)
                if path not in files:
                    try:
                        skc, _info = convert_motion(emt, ci, skl, B, bones, aid=aid)
                    except Exception as e:
                        log("flanimconv: %s skipped (%s)" % (alias, e))
                        continue
                    if not skc:
                        continue
                    files[path] = skc
                    rows.append("%s\t\tanim/%s/%s.skc" % (alias, label, alias))
                elif ("%s\t\tanim/%s/%s.skc" % (alias, label, alias)) not in rows:
                    rows.append("%s\t\tanim/%s/%s.skc" % (alias, label, alias))
                if (alias, prm) not in have:
                    dd.append((alias, prm) + death_params(emt, prm) + (kind,))
                    have.add((alias, prm))
                if kind == 1 and ae_[0]:
                    # [flbulk 2026-12-01] the after-effect of this hit (FIDELITY AN26): m29.f39 = the bit's index + 1
                    k_ = (ae_[0] & -ae_[0]).bit_length()
                    ex_ = EXTRA_LINES.setdefault(level, {})
                    ex_.setdefault("ae" + alias, '\tlevel.fl_dth_ae["%s"] = %d\n\tlevel.fl_dth_aep["%s"] = %d' % (
                        alias, k_, alias, ae_[1]))
                if kind == 1 and os.environ.get("FL_C811", "1") == "1":
                    # [flfull 2026-12-05] a hit clip that sets the pose state itself (op 0xc811 -> event 255, arg - 1;
                    # FL FIDELITY AN202): the next hit while it plays is drawn in that pose (anim/pain.scr ->
                    # anim/fl_walk.scr::c811hit). 1_1 clip 1052 / 1_3 clip 843 -> pose 2 at 0.47 s
                    try:
                        c8h_ = [(v_[1] - 1, t_ / flanim.TICKS_PER_SECOND) for k_, v_, t_ in emt.events(ci)
                                if k_ == "op" and v_[0] == 0xc811 and not isinstance(v_[1], tuple)]
                    except Exception:
                        c8h_ = []
                    if c8h_:
                        EXTRA_LINES.setdefault(level, {})["c8h" + alias] = (
                            '\tlevel.fl_c811h["%s"] = %d\n\tlevel.fl_c811ht["%s"] = %.3f\n\tlevel.fl_c811hd["%s"] = %.3f'
                            % (alias, c8h_[-1][0], alias, c8h_[-1][1], alias,
                               emt.clip_info(ci)["frame_time"] * max(1, emt.clip_info(ci)["count"]) / flanim.TICKS_PER_SECOND))
    if not rows:
        return ""
    log("flanimconv: %s: %d clips -> models/human/fl_%s/anim/%s" % (label, len(rows), level, label))
    return "animations\n{\n\t$path models/human/fl_%s\n%s\n}\n\n" % (level, "\n".join("\t" + r for r in rows))
