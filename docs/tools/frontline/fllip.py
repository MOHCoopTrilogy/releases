#!/usr/bin/env python3
"""Frontline lip-sync: the disc characters' own mouth animation, as MOHAA's native head morphs. Our own code, stdlib
only; runs on the PLAYER's PC inside the converter, output only into the player's own converted pak. Nothing
Frontline-derived is shipped.

Reverse-engineered 2026-12-01 on the user's own Xbox USA disc (1_1 / 1_3 level.viv + the sound banks + DEFAULT.XBE):

line -> stream  every voiced bank sample (.abk BNKl entry) can carry, inside its PT header, a user block
                'LSYN' u32 size (12), u32 animation id: the eMotion animation (emt_<level>.emt, class 1010) that is its
                lip-sync. The audio library hands each user block of a sample that STARTS to the game's callback
                (XBE 0x7fcb0: 'SUBT' / 'SMUL' = subtitles, 'LIPS' u16 at +4 and 'LSYN' u16 at +8 = lip-sync), which calls
                0x66240 on the current lip target ([0x2ea718]): pending id = the u16, pending flag = 1. The lip target is
                the object whose PLAYSOUND started the sample (0x80860: its vfunc +0x90 -> character, stored in
                [0x2ea718] just before the sound starts; also set by 0x7f880). On the character's next update
                (0x58aa1 / 0x669a5) the pending id, if the emt has it (0x35d70), is played on the character's own morph
                player (char + 0x37e0) at speed 1.0 (0x35d90) and advanced by the frame time with the rest of him: the
                mouth starts with the sound (within one frame) and runs on the game clock. Nothing stops it early: the
                clip runs to its end (its last poses are the closed mouth). A line whose LSYN id is not in the emt
                (1_1: 25 ids, 1_3: 30) or a sample without LSYN gets no mouth movement.
                Barks are lip-synced too: 541 of 1_1's 554 LOAD-bank samples carry LSYN (the generic bark clips are shared
                between lines); in 11ScrBnk only entries 10-18 do (interrog_4..6, dock_1..3, grenade_nest, mg_hurt,
                panzer); in 13ScrBnk entries 3-18 and 27 (Conversation 248 / 610 lines 4-6 among them).
stream format   an ordinary eMotion clip (flanim) with NO skeleton (SKEL pointer 0), frame time 64/16 = 4 ticks (15 poses
                per second), a stream of pose indices, 0xc900 (last-pose marker), 0xc000. A class-1010 pose is
                  u16 n, then n x u16 e: target slot = e & 0x3f, weight = (e >> 6) / 512 - 0.5
                (decoder XBE 0x37ab0: the 64-float weight array is cleared, then w[slot + 1] = weight; a target absent
                from the pose is 0). The player blends the pose pair around the play time with weights f / 1-f (layer
                builder 0x37c00, blend 0x37b10: w = sum weight_i x pose_i / sum weight_i), i.e. a straight lerp at 15 Hz.
                Slots: lip poses use 0-9 (head morph targets 1-10, the mouth shapes) and rarely 11 (target 12). The
                character code then writes the head shape (w[28 + int0] = 1.0, 0x58b0f) and the expression
                (w[11 + e], 0x58b40) into the same array: lip-sync, shape and expression add on one head.
morph           target k of the head .dmf (UHM*.dmf mesh k, kind 259) holds a delta per head vertex (position + normal,
                in the vertex's bone-A frame); the drawn vertex = base + sum w_k x delta_k.

MOHAA has the same thing natively: an .skd may declare morph targets (header numMorphTargets / ofsMorphTargets, a
name each) and give a vertex (index, offset) morph pairs; any animation channel named after a target drives its weight
(skeletor_c::GetMorphWeightFrame: int weight = channel value x blend weight; the renderer adds weight x offset in the
vertex's first bone frame). Stock heads (models/human/heads/head1.skd, 40 targets) talk this way. Morphs are applied
to every skelmodel of a tik but the first (tr_model.cpp RB_SkelMesh `mesh > 0`), so the head goes in its own .skd.
The engine also blends the two frames around the play time with the same f / 1-f weights, so an .skc at the disc's
own 15 poses per second reproduces the disc's weights exactly - no resampling.
"""
import struct

MORPH_UNIT = 1000.0        # .skc channel value for weight 1.0; the .skd morph offset is the delta / MORPH_UNIT (the
                           # engine truncates value x blend weight to an int: 1/1000 of a full shape)
CHAN = "flm%02d"           # morph target / channel name for head target k (1-based, the XBE's slot + 1)
TAIL_S = 0.4               # closed-mouth frames after the clip's own last pose (the script stops the say slot at the
                           # clip's end; the looped clip must not wrap into its first pose before that)


def bank_lsyn(abk):
    """{vgmstream stream index (1-based, = flaudio.bnk_entries 'stream'): lip-sync animation id} of an .abk"""
    o = abk.find(b"BNKl")
    if o < 0:
        return {}
    bnk = abk[o:]
    n = struct.unpack_from("<H", bnk, 6)[0]
    table = 0x0C if bnk[4] == 2 else 0x14
    heads = []
    for i in range(n):
        rel = struct.unpack_from("<I", bnk, table + 4 * i)[0]
        if rel:
            heads.append(table + 4 * i + rel)
    out = {}
    for k, h in enumerate(heads):
        lim = min(len(bnk), h + 0x40)
        if bnk[h:h + 2] != b"PT":
            continue
        s = bnk.find(b"LSYN", h, lim)
        if s >= 0:
            out[k + 1] = struct.unpack_from("<I", bnk, s + 8)[0]
    return out


def lip_frames(E, aid):
    """emt animation id -> (frame time s, [{target k (1-based): weight}] per pose in play order), or None when the
    level's emt has no class-1010 clip of that id (the disc then moves no mouth)"""
    a = E.anims.get(aid)
    if not a or a["cls"] != 1010 or not a["variants"]:
        return None
    d = E.d
    ci = a["variants"][0][0]
    p = E.clips[ci]
    ft = (d[p] or 16) / 16.0 / 60.0
    if struct.unpack_from("<I", d, p + 4)[0] != 0:
        return None
    o, out = p + 8, []
    for _ in range(4096):
        w = struct.unpack_from("<H", d, o)[0]
        o += 2
        if w in (0xc000, 0xc001):
            break
        if (w & 0xc000) == 0xc000:
            if w == 0xc004:                      # never seen in a lip stream; honoured as flanim does
                v = struct.unpack_from("<H", d, o)[0] & 0xfff
                o += 2
                ft += (v - 0x1000 if v & 0x800 else v) / 16.0 / 60.0
            continue
        q = E.poses[w]
        n = struct.unpack_from("<H", d, q)[0]
        pose = {}
        for k in range(n):
            e = struct.unpack_from("<H", d, q + 2 + 2 * k)[0]
            pose[(e & 0x3f) + 1] = (e >> 6) / 512.0 - 0.5
        out.append(pose)
    return ft, out


def targets_used(E, ids):
    """the head morph targets the given lip ids drive"""
    used = set()
    for aid in ids:
        r = lip_frames(E, aid)
        if r:
            for pose in r[1]:
                used.update(pose)
    return sorted(used)


def skc(frames, ft, targets):
    """SKAN v13 bytes: one channel per target, the disc's poses at its own frame time, plus TAIL_S of closed mouth;
    flagged looping (0x20) like the EA jaw clips - the client dropped a one-shot say-slot clip after ~1.5 s (bug-11254),
    the map script stops it at the clip's end"""
    import mohskel
    chans = [CHAN % k for k in targets]
    tail = max(2, int(round(TAIL_S / ft)))
    rows = [{CHAN % k: (pose.get(k, 0.0) * MORPH_UNIT, 0.0, 0.0, 0.0) for k in targets} for pose in frames]
    rows += [{c: (0.0, 0.0, 0.0, 0.0) for c in chans}] * tail
    return mohskel.write_skc(ft, chans, rows, flags=0x20)


def rest_skc(targets):
    """fllip_rest: a closed mouth, two frames, not looping - ends a line whatever state the say slot is in"""
    import mohskel
    chans = [CHAN % k for k in targets]
    return mohskel.write_skc(1.0 / 15.0, chans, [{c: (0.0, 0.0, 0.0, 0.0) for c in chans}] * 2)


def build(emt, level, ids, files, log=print):
    """the level's lip-sync clips: models/human/fl_<level>/lip/fll<id>.skc for every id in `ids` that the emt has, an
    animations include models/human/fl_<level>/fl_lip.tik, -> (targets, {id: (alias, seconds)}, data-script lines)"""
    import flanim
    E = flanim.Emt(emt)
    have = {aid: lip_frames(E, aid) for aid in sorted(set(ids))}
    have = {k: v for k, v in have.items() if v and v[1]}
    if not have:
        return [], {}, []
    targets = targets_used(E, have)
    rows, info, lines = [], {}, []
    for aid, (ft, frames) in sorted(have.items()):
        alias = "fll%d" % aid
        files["models/human/fl_%s/lip/%s.skc" % (level, alias)] = skc(frames, ft, targets)
        rows.append("\t%s\t\tlip/%s.skc" % (alias, alias))
        info[aid] = (alias, len(frames) * ft)
        lines.append('\tlevel.fl_lip_len["%s"] = %.3f' % (alias, len(frames) * ft))
    files["models/human/fl_%s/lip/fllip_rest.skc" % level] = rest_skc(targets)
    rows.append("\tfllip_rest\t\tlip/fllip_rest.skc")
    files["models/human/fl_%s/fl_lip.tik" % level] = (
        "// GENERATED on this PC by docs/tools/frontline/fllip.py from the player's own disc: the lip-sync clips\n"
        "animations\n{\n\t$path models/human/fl_%s\n%s\n}\n" % (level, "\n".join(rows))).encode()
    lines.append("\tlevel.fl_lipOn = 1")
    log("fllip: %d lip-sync clips on head targets %s" % (len(have), ",".join(str(k) for k in targets)))
    return targets, info, lines
