#!/usr/bin/env python3
"""[0.7.57, decode audit gap 11] the original's own footstep, landing, bullet-impact, bullet-whiz and Panzer engine
sounds, from the level's always-loaded bank (SOUND/scr.abk), as MOHAA's stock alias pools on coop_ea maps only.
Our own code; it reads the player's own disc. Nothing it writes is shipped.

How the original names them (DEFAULT.XBE, decode 2026-11-23; CODE_FINDINGS_footsteps.md for the surface table):
  - footsteps / landings: sprintf("%s_%s_%s", "Mvmt" (player) | "NPC", action, surface) (+ "_Zone%d" in an audio
    zone); the action table at .data 0x3770e0 (Step_Walk, Step_Stop, Jump_Land, ...), the surface table at
    0x376f2c (Snow, WoodSolid, Concrete, ...). FALLBACK (code 0x143670-0x143706): when "<pfx>_<action>_<surface>" has
    no Audio.ubr entry the engine plays "<pfx>_<action>" - so on 1_11 every surface without its own event (SnowSlush,
    SandDry, metal, glass) steps on the generic Mvmt_Step_Walk, which is the snow set.
  - bullet impacts: sprintf("%sProjType_%s_%s", "PC_" | "", projectile (0x376f00: Bullet, Grenade ...), surface),
    then "%sProjType_%s"; there is no "ProjType_Bullet" entry on 1_11, so a surface without its own event is silent.
  - vehicles: "Veh_%s" + "_Idle_LP" / "_Move_LP" / "_Turret_Traverse_LP" ... (0x376ff0, 0x307484).
  - "WhizBy" (0x31d858).
  Every name above is checked by its CRC32 against Audio.ubr's Alias field; nothing is guessed by ear.

Audio.ubr (self-describing UBER table, eapack.sounddefs): one record per sample slot; records sharing an Alias form
one event. Read here: field eec5bfe7 (read 0.7.57-0.7.67 as an alternative SET; [eagaps] its CRC32 name is
"FalloffType": a per-record falloff curve, so every layer plays on each trigger), c016bada = the LAYER (one record of
it is picked per play), 32b69800 "Percent Chance" = the layer's play chance in %, Volume Min / Max (%), Pitch Min / Max (/4096), Delay Min / Max (read as 1/100 s [PROV]: the code turns
it into a float at +0x38, unit not traced), FalloffStart / End (m).

MOHAA plays one file per alias, so each event is PRE-MIXED into a pool of variants: variant k takes every layer
(EA_SFX_FTYPE=0: set k mod n) that passes its chance (seeded), record k mod n of the layer (every record used once) at its mean volume, its
mean pitch (resampled) and its mean delay. The kit-rattle layer of a step (the 33 % layer of Mvmt_Step_Walk*) is NOT
mixed in: MOHAA plays its own snd_step_equipment beside 30 % of steps, so that pool gets the disc's kit samples
instead. Loudness: each pool is peak-normalised and keeps the stock alias's volume (the MOHAA mix level); pitch spread,
distances (falloff x 48) and loops from the disc. EA_DISC_SFX=0 = off (the stock MOHAA sounds)."""
import os
import random
import shutil
import struct
import subprocess
import tempfile
import wave
import zlib

import easndhooks

SR = 22050

# (MOHAA alias stem, the original's event names in its own fallback order, kind)
#   kind "mix": pre-mixed variants; "step": the same without the sub-100 % kit layer; "equip": that kit layer's samples;
#   "loop": one looping sample; "pool": one variant per sample record
TARGETS = [
    ("snd_step_snow", ["Mvmt_Step_Walk_Snow", "Mvmt_Step_Walk"], "step"),
    ("snd_step_wood", ["Mvmt_Step_Walk_WoodSolid", "Mvmt_Step_Walk"], "step"),
    ("snd_step_stone", ["Mvmt_Step_Walk_Concrete", "Mvmt_Step_Walk"], "step"),
    ("snd_step_sand", ["Mvmt_Step_Walk_SandDry", "Mvmt_Step_Walk"], "step"),
    ("snd_step_metal", ["Mvmt_Step_Walk_MetalHeavy", "Mvmt_Step_Walk"], "step"),
    ("snd_step_glass", ["Mvmt_Step_Walk_GlassShatter", "Mvmt_Step_Walk"], "step"),
    ("snd_step_equipment", ["Mvmt_Step_Walk"], "equip"),
    ("snd_landing_snow", ["Mvmt_Jump_Land_Snow", "Mvmt_Jump_Land"], "mix"),
    ("snd_landing_stone", ["Mvmt_Jump_Land_Concrete", "Mvmt_Jump_Land"], "mix"),
    ("snd_landing_wood", ["Mvmt_Jump_Land_WoodSolid", "Mvmt_Jump_Land"], "mix"),
    ("snd_landing_sand", ["Mvmt_Jump_Land_SandDry", "Mvmt_Jump_Land"], "mix"),
    ("snd_landing_metal", ["Mvmt_Jump_Land_MetalHeavy", "Mvmt_Jump_Land"], "mix"),
    ("snd_landing_glass", ["Mvmt_Jump_Land_GlassShatter", "Mvmt_Jump_Land"], "mix"),
    # the player's own shots (PC_) first: the impacts a player hears most; the NPC set is the same or near it
    ("snd_bh_snow", ["PC_ProjType_Bullet_Snow", "ProjType_Bullet_Snow"], "mix"),
    ("snd_bh_wood", ["PC_ProjType_Bullet_WoodSolid", "ProjType_Bullet_WoodSolid"], "mix"),
    # [flrest102 2026-12-05, EA FIDELITY C182] the hollow wood (collision type 5 -> surface 4 WoodHollow, DEFAULT.XBE
    # 0x70810): its own impact event, in its own pool (a name that does not extend snd_bh_wood: MOHAA's random pools
    # take every alias that starts with the stem). flconvert gives type 5 its own collision shader and the client's
    # fxmap line 'hitsnd textures/common/fl_collision_woodhollow coop_ea_bh_woodhollow' plays it (cgame flrest102);
    # the stock snd_bh_wood's mix level. EA_WOODHOLLOW=0: none (both woods play the WoodSolid pool)
    ("coop_ea_bh_woodhollow", ["PC_ProjType_Bullet_WoodHollow", "ProjType_Bullet_WoodHollow"], "mix"),
    ("snd_bh_stone", ["PC_ProjType_Bullet_Concrete", "ProjType_Bullet_Concrete"], "mix"),
    ("snd_bh_metal", ["PC_ProjType_Bullet_MetalHeavy", "ProjType_Bullet_MetalHeavy"], "mix"),
    ("snd_bh_glass", ["PC_ProjType_Bullet_GlassShatter", "ProjType_Bullet_GlassShatter"], "mix"),
    ("snd_bh_flesh", ["PC_ProjType_Bullet_Flesh", "ProjType_Bullet_Flesh"], "mix"),
    ("snd_b_zing", ["WhizBy"], "pool"),
    ("tank_snd_idle", ["Veh_Panzer_IV_Idle_LP"], "loop"),
    ("tank_snd_run", ["Veh_Panzer_IV_Move_LP"], "loop"),
    ("tank_snd_move", ["Veh_Panzer_IV_Turret_Traverse_LP"], "loop"),   # the turret's traverse loop (stock veh_tank_turret1)
    # [sndhooks101 2026-12-04] the traverse's own STOP one-shot (DEFAULT.XBE 0xffc90: when the traverse loop ends it
    # plays "%s_Turret_Traverse"; idx144 at pitch 0.71-0.73) on the stock machine's stop slot; the disc has no start
    # one-shot, so tank_snd_move_start is a silent sample (SILENT). The gun tilt pair is easndhooks (engine hook)
    ("tank_snd_move_stop", ["Veh_Panzer_IV_Turret_Traverse"], "mix"),
]
SILENT = ("tank_snd_move_start",)
# [sndround8b] the AI's own gun fire: WpnFire_NPC_<gun> (DEFAULT.XBE sprintf "WpnFire_%s", NPC name table; names2.json),
# pre-mixed like the impacts into new stems that the converter's AI-only gun copies (eapack._ai_guns) then name in place
# of the stock alias (npc_fire_retarget); the stock alias's mix level. The held-loop / tail pair WpnFire_NPC_MP40_LP /
# _END is not used: a MOHAA AI fires one 'fire' frame per shot, which is the single-shot event (FIDELITY C100)
NPC_FIRE = [("ea_npcfire_mp40", ["WpnFire_NPC_MP40"], "mix", "mp40_snd_fire"),
            ("ea_npcfire_ppsh", ["WpnFire_NPC_PPSH"], "mix", "ppsh41_snd_fire"),
            ("ea_npcfire_gewehr", ["WpnFire_NPC_Gewehr"], "mix", "gewehr43_snd_fire"),
            # [sndround8c-2] the Panzer IV's cannon (crc 97bcc1f3): the level's own cannon tik (eaprops) names it in place
            # of the stock tank_snd_fire, its 'fire' animation's sound and stopaliaschannel (EA_NPC_FIRE=0 = stock)
            ("ea_npcfire_panzer", ["WpnFire_NPC_Veh_Panzer_IV_Cannon"], "mix", "tank_snd_fire"),
            # [sndwire100 2026-12-04, eatrace99 SCR.ABK:82 = crc 1532eae4 WpnFire_NPC_MG42_LP, CRC32-named; FIDELITY C136]
            # the disc MG42 (eaprops: ea_<l>_mg42.tik / _pole.tik, the DISC gun on the stock turret code) plays the
            # original's NPC MG42 fire loop. MOHAA's turret restarts its fire alias on every shot (stopaliaschannel +
            # sound, 0.05 s), so the loop is baked like the other AI guns and restarted per round. [sndhooks101] now one
            # loop PERIOD per round (easndhooks.slices: the whole-loop restart left ~5 phantom rounds after a burst);
            # the release tail and the player's own PC_MG42_LP are engine hooks (easndhooks); _B_LP is NA on 1_11.
            # Stock nests elsewhere keep mg42_gun_snd_fire: only these two tiks are retargeted (NPC_FIRE_TIKS)
            ("ea_npcfire_mg42", ["WpnFire_NPC_MG42_LP"], "mix", "mg42_gun_snd_fire")]
# [easpeech 2026-12-02, decode gap 2] the player's pick-up sounds, played by DEFAULT.XBE's pick-up handler (0x1188xx-
# 0x1196xx) and its player sound event switch 0x117220 by alias CRC (no name recovered; "#crc" = the event id):
#   66d59ce7 (event 16): health taken - 0x11901f adds the canteen's health, plays it and shows Canteen_Used
#            "Received health" (else HealthFull) -> MOHAA's health pick-up alias med_canteen (item_25_healthbox, which
#            the disc canteen pick-up and the dead men's health drops use)
#   78d1df3d (events 14 / 15): ammo / weapon taken - 0x118e5f plays it when ammo was added (else AmmoFull /
#            GrenadeAmmoFull), 0x118b8f on a weapon pick-up -> the stock pick-up pools the bridge declares
#            (snd_pickup = ammo boxes, <gun>_snd_pickup / _snd_pickup_ammo = weapons and their ammo)
# Not here (no MOHAA mechanism, FIDELITY C112): 09c18245 / 71082b2b medkit used (events 20 / 22). The medkit (1b22bb19,
# event 19) and the revive kit (017b24ad, event 17) have their own pools below. EA_PICKUP_SFX=0 = stock
PICKUP_HEALTH = ("med_canteen", ["#66d59ce7"], "pool")
# [sndhooks101 2026-12-04] the medkit powerup taken: Health_PickUp (crc 1b22bb19, the C112 (a) event 19 MedkitPickedUp,
# now named), its own pool; the converter marks the level (level.coop_discMedkitSnd) and the mod's pick-up spawn names
# it as the placed medkit's pickupsound (maps/coop_ea_1_11.scr, eavm level.ea_pu_kind "medkit"). EA_PICKUP_SFX=0 = none
PICKUP_MEDKIT = ("coop_ea_medkit", ["Health_PickUp"], "pool")
# [eafull 2026-12-05, FIDELITY C300] the revive kit taken: event 17 (alias 017b24ad, no name recovered), played by the
# pick-up handler right before its RevivesFull check (C112 (a)); its own pool, the level marked level.coop_discReviveSnd,
# and the placed revive kit (eavm level.ea_pu_kind "revive") names it as its pickupsound. EA_PICKUP_SFX=0 = none
PICKUP_REVIVE = ("coop_ea_revive", ["#017b24ad"], "pool")
# [eafull 2026-12-05, FIDELITY C303] the player's melee HIT: 834c2ab6 (SCR.ABK:265, no name recovered). DEFAULT.XBE: input
# command 0xc80c -> player message 0x39 (0xe7d5d) -> handler 0x1251e0 -> 0x11f6d0, which sweeps a shape in front of the
# player (0x225350) and, for each living character hit (type 2, health > 0), calls 0x117af0: plays 834c2ab6 on him
# (0x117bf5), sends him damage = the active weapon definition's float +0x4c (passed in from 0x11f8f1), then a kill stat
# (0x79250, kind 2) if he died, else his reaction 6 (vtable +0x13c); a destructible (type 3, health > 0) gets 0x11c0d0,
# the same sound (0x11c292). MOHAA's melee hit is the victim's Sound("pistol_hit") (fgame/weaputils.cpp MeleeAttack),
# whose stock aliases load only on maps "m1 .. m6 train" - silent on coop_ea maps until now. Deviation: pistol_hit is
# also an AI bash landing on a player. EA_MELEE_SFX=0 = none
MELEE_HIT = ("pistol_hit", ["#834c2ab6"], "pool")
# [eafull 2026-12-05, FIDELITY C304] the AI's melee HIT: cfc4a9f1 (SCR.ABK:346 / :347, no name recovered). DEFAULT.XBE: the
# NPC action step 3 (0x2efd0, vtable 0x3010a4) calls 0x17550: target within range (0x2ff224 / 0x2ff218), damage = his
# weapon definition's float +0x4c (0x175f8, the same melee-damage field as the player's), then 0x188500 plays
# cfc4a9f1 from his weapon (0x18858f). MOHAA's AI blow: anim/attack.scr AttackDoMelee 'self playsound rifle_hit' at
# the damage moment. EA_MELEE_SFX=0 = none
NPC_MELEE_HIT = ("rifle_hit", ["#cfc4a9f1"], "pool")
OWN_POOLS = ("pistol_hit", "rifle_hit")   # [eafull] pools that replace the stock ones (map alias file)
PICKUP_AMMO_EV = "#78d1df3d"
PICKUP_AMMO_RX = r"(?:[a-z0-9]+_)?snd_pickup(?:_ammo)?"
# the tiks that fire an NPC_FIRE pool besides the AI gun copies: (path template, stem) - every token of the stock alias
# [sndwire100 2026-12-04, eatrace99 SCR.ABK:355 / :353 = crc e42fbc42 Objective_Added / e15c0226 Objective_Completed,
# CRC32-named; FIDELITY C137] the original's objective chimes, as their own 2D pools; the converter marks the level
# (level.coop_discObjSnd = 1 in maps/coop_ea_<l>_data.scr) and the mod's objective hooks (coop_mod/flmusic.scr
# fl_sting_obj / fl_sting_newobj) play them in place of the mod's Frontline stings, whose aliases are not declared on
# coop_ea maps (silent until now). EA_OBJ_SFX=0 = none
OBJ_SFX = [("coop_discobj_added", ["Objective_Added"], "pool"), ("coop_discobj_done", ["Objective_Completed"], "pool")]
LOCAL_STEMS = {t[0] for t in OBJ_SFX}
NPC_FIRE_TIKS = [("models/vehicles/ea_%s_panzer_cannon.tik", "ea_npcfire_panzer"),
                 ("models/statweapons/ea_%s_mg42.tik", "ea_npcfire_mg42"),          # [sndwire100] the disc MG42
                 ("models/statweapons/ea_%s_mg42_pole.tik", "ea_npcfire_mg42")]
PARMS_FROM = {t[0]: t[3] for t in NPC_FIRE}
# [flrest102] a new stem with no stock alias of its own: the stock alias whose mix level and channel it takes
LEVEL_FROM = {"coop_ea_bh_woodhollow": "snd_bh_wood"}
HOLLOW_SHADER = "textures/common/fl_collision_woodhollow"     # flconvert's type-5 collision shader
# [flrest102 2026-12-05, EA FIDELITY C183] the radio chirp: Action_PlaySound's execute (DEFAULT.XBE 0x3e300, the
# action class crc 5ea78889 in the gag factory table 0x302958) reads its schema field 6ccc854d (+0x14, record word 18,
# the level stream's PlaySound schema at 1_11 0xfaab18) and, when it is set, routes the line through the radio bus
# ec412304 and plays Radio_On (crc 81e9a5be, 0x3e41e -> 0x149eb0) at the line's start: scr.abk #263, 95 %, no falloff
# (2D). eavm writes level.ea_ga_radio[step]; the mod's gag runner plays this pool with the line. EA_RADIO_ON=0: none
RADIO_ON = ("coop_ea_radioon", ["Radio_On"], "pool")
FAR = {}           # [eagunbass] NPC fire stems build() split: {stem: the far pool's channel}; npc_fire_retarget adds its line
NVAR = {"step": 8, "mix": 6}
# [eagaps 2026-12-01] field names recovered by CRC32 against Audio.ubr's own field table (H:/hzm_work/decodeaudit/snd/
# eagaps/ubrall.py): 7fff5f24 "Bank Type", bc1069ff "Slot Num", 32b69800 "Percent Chance", ff3a7b97 "Category",
# eec5bfe7 "FalloffType" - NOT an alternative set: a per-record falloff curve (values 0-4, 6, 9). Every layer of an event
# plays on each trigger, one record of each layer is picked (a volume-0 record = that layer is silent this time). The key
# stays "set" for the old reading (EA_SFX_FTYPE=0); "ftype" is the same word.
FIELDS = {"alias": 0x20ad4490, "bank": 0x7fff5f24, "idx": 0xbc1069ff, "set": 0xeec5bfe7, "layer": 0xc016bada,
          "prob": 0x32b69800, "vmin": "Volume Min", "vmax": "Volume Max", "pmin": "Pitch Min", "pmax": "Pitch Max",
          "dmin": "Delay Min", "dmax": "Delay Max", "fstart": "FalloffStart", "fend": "FalloffEnd", "loop": "Loop",
          "ftype": "FalloffType", "category": "Category"}
BANKS = {0x40000000: "scr.abk", 1: "L1.abk", 2: "L2.abk", 4: "L3.abk", 8: "L4.abk", 16: "L5.abk", 32: "L6.abk"}
FTYPE = os.environ.get("EA_SFX_FTYPE", "1") != "0"
# [eagaps] the sound events of the level's converted animation clips (eaanimconv fills it: {event crc: alias}); build()
# bakes each into its own alias pool so the tik's frame events play the original's own foley
ANIM_NEEDED = {}


def crc(s):
    """CRC32 of an event name; "#xxxxxxxx" = an event id given as it stands (an alias with no recovered name)"""
    if s.startswith("#"):
        return int(s[1:], 16)
    return zlib.crc32(s.encode()) & 0xffffffff


def ubr_events(ubr):
    """Audio.ubr -> {alias crc: [record dict]} read by field name / crc through the file's own field table"""
    nf, nr, st = struct.unpack_from("<III", ubr, 16)
    tab = {}
    for i in range(nf):
        c, t, o = struct.unpack_from("<III", ubr, 32 + 12 * i)
        tab[c] = (t, o)
    base = 32 + 12 * nf
    F = {k: tab.get(v if isinstance(v, int) else crc(v)) for k, v in FIELDS.items()}
    for k in ("ftype", "category"):         # [eagaps] named late: never required
        if F.get(k) is None:
            F.pop(k, None)
    if None in F.values():
        return {}
    ev = {}
    for r in range(nr):
        rs = base + r * st
        if rs + st > len(ubr):
            break
        d = {}
        for k, (t, o) in F.items():
            d[k] = ubr[rs + o] if t in (0, 1) else struct.unpack_from("<H" if t == 2 else "<I", ubr, rs + o)[0]
        ev.setdefault(d["alias"], []).append(d)
    return ev


def _layers(recs):
    """{set: {layer: [records]}}. [eagaps] word eec5bfe7 is FalloffType, not a set: every record goes in ONE set, so
    each variant carries every layer (EA_SFX_FTYPE=0 = the old per-set variants)"""
    out = {}
    for r in recs:
        out.setdefault(r["set"] if not FTYPE else 0, {}).setdefault(r["layer"], []).append(r)
    return out


def merge_sets(sets):
    """[aifire 2026-12-01] an NPC gun's sets are ONE shot when their layer numbers never repeat: WpnFire_NPC_PPSH = set 2
    (layer 1 crack, layer 2 boom) + set 6 (layer 3 tail), WpnFire_NPC_MP40 set 3 + set 6 (+ set 1 on 1_9 / 1_21), the
    Panzer cannon set 2 + set 1 - every layer number appears once across the sets, so a set is a grouping (set 6 = the
    nine NPC guns' tails on 1_11), not an alternative take. The build used to deal the sets out as separate variants,
    so half of the partisans' PPSh shots were the 16 kHz tail alone at pitch 0.78: 'just low end bass firing' (user,
    2026-12-01). Sets whose layer numbers DO repeat (PC_ProjType_Bullet_Concrete on 1_11) stay alternatives."""
    seen = [ln for s in sets.values() for ln in s]
    if len(sets) < 2 or len(seen) != len(set(seen)):
        return sets
    return {min(sets): {ln: recs for s in sets.values() for ln, recs in s.items()}}


def _far_split(layers, sample):
    """[eagunbass 2026-12-03] the layer numbers of an NPC shot that go in its second pool, <stem>_far (empty = no split).
    Every layer of a disc event has its OWN FalloffStart / FalloffEnd: WpnFire_NPC_MP40's thump (scr #232, 87 % of its
    energy under 250 Hz) and boom (#313/#314) end at 25 m, its bright tail (#315-318, centroid 2.3 kHz) at 45 m; the
    PPSh thump at 15 m, boom 35 m, tail 60 m. MOHAA gives one sample one falloff, so the baked shot carried the boom as
    far as the tail: at 20-25 m the original is 7-25 % low end, the one-sample pool 54 % ('bass heavy when they shoot
    at me', user 2026-12-03). Two pools on two channels: the split of the layers into two groups whose falloff spans
    differ least from each layer's own (start and end distance, metres, weighted by the layer's energy); the group
    that reaches farther (end, then start) is the far one. A layer's records share one falloff on 1_11. Engine falloff
    is linear from min to max (AL_LINEAR_DISTANCE_CLAMPED); the disc's FalloffType curve is not decoded [PROV].
    EA_NPC_FIRE_SPLIT=0 = one pool (the old shot)."""
    import itertools
    import numpy as np
    if os.environ.get("EA_NPC_FIRE_SPLIT", "1") == "0" or len(layers) < 2:
        return set()
    span = {ln: (min(r["fstart"] for r in rs), max(r["fend"] for r in rs)) for ln, rs in layers.items()}
    if len(set(span.values())) < 2:
        return set()
    w = {}
    for ln, rs in layers.items():
        e = []
        for r in rs:
            a = sample(r["bank"], r["idx"])
            if a is not None:
                e.append(float((a ** 2).sum()) * ((r["vmin"] + r["vmax"]) / 200.0) ** 2)
        w[ln] = (sum(e) / len(e)) if e else 0.0
    tot = sum(w.values()) or 1.0
    lns = sorted(layers)
    best = None
    for n in range(1, len(lns)):
        for g in itertools.combinations(lns, n):
            cost = 0.0
            for grp in (set(g), set(lns) - set(g)):
                s0, e0 = min(span[x][0] for x in grp), max(span[x][1] for x in grp)
                cost += sum(w[x] / tot * (abs(span[x][0] - s0) + abs(span[x][1] - e0)) for x in grp)
            if best is None or cost < best[0] - 1e-9:
                best = (cost, set(g))
    a, b = best[1], set(lns) - best[1]
    reach = lambda grp: (max(span[x][1] for x in grp), max(span[x][0] for x in grp))   # noqa: E731
    return a if reach(a) > reach(b) else b


def _read_wav(p):
    import numpy as np
    w = wave.open(p)
    n, ch, sr = w.getnframes(), w.getnchannels(), w.getframerate()
    a = np.frombuffer(w.readframes(n), np.int16).astype(np.float64) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(1)
    if sr != SR:
        t = np.arange(int(len(a) * SR / sr)) * (sr / SR)
        a = np.interp(t, np.arange(len(a)), a)
    return a


def _write_wav(a):
    import io
    import numpy as np
    b = io.BytesIO()
    w = wave.open(b, "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())
    w.close()
    return b.getvalue()


def _pitch(a, p):
    import numpy as np
    if abs(p - 1.0) < 1e-3:
        return a
    t = np.arange(0, len(a) - 1, p)
    return np.interp(t, np.arange(len(a)), a)


def _stock_parms(bridge, stem):
    """the stock alias's 'volume volrand' and channel token, from the bridge text (the MOHAA mix level)"""
    for ln in bridge.splitlines():
        p = ln.split()
        if len(p) > 10 and p[0] in ("alias", "aliascache") and p[1].lower() in (stem, stem + "1", stem + "#2") \
                and p[3] == "soundparms":
            return float(p[4]), float(p[5]), p[10]
    return 0.8, 0.2, "auto"


def build(L, level, vgm, files, bridge, log=print):
    """write the pools and ubersound/ea_<level>_sfx.scr into files; returns the set of stems overridden (the caller
    drops their stock pool from the alias bridge: MOHAA picks from every alias that STARTS with the stem)"""
    if os.environ.get("EA_DISC_SFX", "1") == "0" or not vgm:
        return set()
    import numpy as np
    d = f"DATA/{level.split('_')[0]}/{level}/SOUND/"
    try:
        ev = ubr_events(L.disc.read(d + "Audio.ubr"))
    except Exception as e:
        log("eadiscsfx: no Audio.ubr", e)
        return set()
    tmp = tempfile.mkdtemp(prefix="easfx_")
    cache, banks = {}, {}

    ast_mem = []

    def sample(bank, idx):
        k = (bank, idx)
        if k not in cache:
            cache[k] = None
            if bank == 0x80000000:          # [eagaps] a str.ast member (a stream layer of a bank event)
                try:
                    import eavoice
                    if not ast_mem:
                        banks["str.ast"] = L.disc.read(d + "str.ast")
                        ast_mem.extend(eavoice.ast_members(banks["str.ast"]))
                    off, sz, _n = ast_mem[idx]
                    src, dst = os.path.join(tmp, "m%d.hab" % idx), os.path.join(tmp, "m%d.wav" % idx)
                    with open(src, "wb") as f:
                        f.write(banks["str.ast"][off:off + sz])
                    r_ = subprocess.run([vgm, "-o", dst, src], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        creationflags=(0x08000000 | 0x00000040) if os.name == "nt" else 0)
                    if r_.returncode == 0 and os.path.exists(dst):
                        cache[k] = _read_wav(dst)
                except Exception:
                    pass
                return cache[k]
            # [sndround8b] the bank field is a slot MASK (0xa = L2 | L4): the first of its banks the level has
            name = None
            for bit in sorted(BANKS, key=lambda b: (b != bank, b)):
                if bank & bit:
                    nm = BANKS[bit]
                    if nm not in banks:
                        try:
                            data = L.disc.read(d + nm)
                        except Exception:
                            banks[nm] = None
                            continue
                        banks[nm] = os.path.join(tmp, nm)
                        with open(banks[nm], "wb") as f:
                            f.write(data)
                    if banks[nm]:
                        name = nm
                        break
            if name:
                dst = os.path.join(tmp, "s%d_%d.wav" % (bank, idx))
                r_ = subprocess.run([vgm, "-s", str(idx + 1), "-i", "-o", dst, banks[name]], stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL,
                                    creationflags=(0x08000000 | 0x00000040) if os.name == "nt" else 0)
                if r_.returncode == 0 and os.path.exists(dst):
                    cache[k] = _read_wav(dst)
        return cache[k]

    lines, done = [], set()
    FAR.clear()
    try:
        _npc = [] if os.environ.get("EA_NPC_FIRE", "1") == "0" else [t[:3] for t in NPC_FIRE]
        _pick = []
        if os.environ.get("EA_PICKUP_SFX", "1") != "0":
            import re as _re
            _pick.append(PICKUP_HEALTH)
            _pick.append(PICKUP_MEDKIT)
            _pick.append(PICKUP_REVIVE)
            _stems = sorted({m.group(1).lower() for m in _re.finditer(
                r"(?im)^\s*(?:alias|aliascache)\s+(" + PICKUP_AMMO_RX + r")\s", bridge or "")})
            _stems = sorted(set(_stems) | {"coop_snd_pickup_ammo"})   # the mod engine's fallback for an ammo take
            _pick += [(st_, [PICKUP_AMMO_EV], "pool") for st_ in _stems]
        if os.environ.get("EA_MELEE_SFX", "1") != "0":
            _pick.append(MELEE_HIT)                                            # [eafull] C303
            _pick.append(NPC_MELEE_HIT)                                        # [eafull] C304
        _obj = [] if os.environ.get("EA_OBJ_SFX", "1") == "0" else OBJ_SFX    # [sndwire100]
        _radio = [] if os.environ.get("EA_RADIO_ON", "1") == "0" else [RADIO_ON]    # [flrest102]
        _tg = [t for t in TARGETS if t[0] not in LEVEL_FROM or os.environ.get("EA_WOODHOLLOW", "1") != "0"]
        for stem, cands, kind in _tg + _npc + _pick + _obj + _radio:
            name = next((c for c in cands if crc(c) in ev), None)
            if not name:
                log("eadiscsfx: no disc event for", stem, cands)
                continue
            sets = _layers(ev[crc(name)])
            if stem in PARMS_FROM:
                sets = merge_sets(sets)
            first = sets[sorted(sets)[0]][sorted(sets[sorted(sets)[0]])[0]][0]
            if stem in PARMS_FROM and len(sets) == 1:     # [aifire] the alias pitch from the layer nearest 1.0 (the
                first = min((ly[0] for ly in sets[sorted(sets)[0]].values()),   # Panzer's 1.68 chorus copy is not it)
                            key=lambda r: abs((r["pmin"] + r["pmax"]) / 8192.0 - 1.0))
            vol, vrnd, chan = _stock_parms(bridge, PARMS_FROM.get(stem, LEVEL_FROM.get(stem, stem)))
            if stem in LOCAL_STEMS:      # [sndwire100] a HUD chime: full level, the player's own local channel
                vol, vrnd, chan = 1.0, 0.0, "local"
            if stem == RADIO_ON[0]:      # [flrest102] 2D on the player at the record's own volume (95 %). Channel menu:
                # local is 2D too but the subtitle typewriter clicks (coop_type_key*) share its slot and cut the chirp off
                # 15 ms in; auto is 3D at the player's feet and maxdist 80 leaves it silent at the eye (WAV r1 / r3)
                vol, vrnd, chan = (first["vmin"] + first["vmax"]) / 200.0, 0.0, "menu"
            # [sndhooks101] an AI gun with a fire LOOP on the disc plays one loop period per round (easndhooks.slices)
            if kind == "mix" and easndhooks.build_slices(ev, crc, sample, stem, vol, chan, files, lines, level, log=log):
                done.add(stem)
                continue
            pm = (first["pmin"] + first["pmax"]) / 2.0 / 4096.0
            spread = (first["pmax"] - first["pmin"]) / 4096.0 / max(pm, 1e-3)
            mind = max(16, int(first["fstart"] * 48))
            maxd = max(mind + 64, int(first["fend"] * 48))
            if stem in PARMS_FROM:      # [aifire] one baked shot carries every layer: it reaches as far as its longest one
                allr = [r for s in sets.values() for ly in s.values() for r in ly]   # (the PPSh crack 3-15 m, tail 4-60 m)
                mind = max(16, int(min(r["fstart"] for r in allr) * 48))
                maxd = max(mind + 64, int(max(r["fend"] for r in allr) * 48))
            if stem == RADIO_ON[0]:      # [flrest102] the disc's falloff 0 / 0 means 2D (no attenuation). A menu-channel
                # start is 2D but still attenuated from the player's origin (only local gets the local-listener flag),
                # and 16 / 80 left the eye ~82 u away silent (WAV r4): a range that always covers the player's own head
                mind, maxd = 256, 1024
            # [eagunbass] the layers that carry farther go in their own pool (<stem>_far): one baked sample has ONE
            # falloff, so the close-range boom used to carry as far as the tail (see _far_split)
            far = _far_split(sets[sorted(sets)[0]], sample) if stem in PARMS_FROM and len(sets) == 1 and kind == "mix" \
                else set()
            split = []       # per variant: (near array, far array), same offsets as the combined mix
            outs = []        # (wav array, alias pitch, alias pitch rand)
            if kind in ("loop", "pool", "equip"):
                if kind == "equip":
                    recs = [r for s in sets.values() for ly in s.values() for r in ly if r["prob"] < 100]
                else:
                    recs = [r for s in sets.values() for ly in s.values() for r in ly]
                seen = set()
                for r in recs:
                    if (r["bank"], r["idx"]) in seen:
                        continue
                    seen.add((r["bank"], r["idx"]))
                    a = sample(r["bank"], r["idx"])
                    if a is None:
                        continue
                    p = (r["pmin"] + r["pmax"]) / 2.0 / 4096.0
                    s_ = (r["pmax"] - r["pmin"]) / 4096.0
                    if kind == "loop" and r["pmax"] - r["pmin"] > 0.25 * r["pmin"]:
                        p, s_ = 1.0, 0.0      # a wide range is the engine's pitch-by-speed (Move_LP 0.71-1.41): MOHAA does that
                    outs.append((a, p, s_))
                    if kind == "loop":
                        break
            else:
                rng = random.Random(crc(stem))
                sk = sorted(sets)
                # [sndround8] enough variants that every take of the largest layer is used once (the random pick left
                # 25 PC_ProjType_Bullet_* impact takes undecoded); EA_SFX_ALLTAKES=0 = the old random pick
                _all = os.environ.get("EA_SFX_ALLTAKES", "1") != "0"
                _mx = max((len(v) for s_ in sets.values() for v in s_.values()), default=1) if _all else 0
                nvar = max(_mx, NVAR[kind] if len(sk) == 1 else max(NVAR[kind], 2 * len(sk)))
                for k in range(nvar):
                    layers = sets[sk[k % len(sk)]]
                    parts = []
                    for ln_ in sorted(layers):
                        recs = layers[ln_]
                        if kind == "step" and recs[0]["prob"] < 100:
                            continue
                        if _all and len(sk) == 1:
                            r, on = _chance_pick(recs, k, nvar)
                            if not on:
                                continue
                        else:
                            if rng.random() * 100.0 >= recs[0]["prob"]:
                                continue
                            r = recs[(k // len(sk)) % len(recs)] if _all else rng.choice(recs)
                        v = (r["vmin"] + r["vmax"]) / 2.0 / 100.0
                        a = sample(r["bank"], r["idx"])
                        if a is None or v <= 0:
                            continue
                        a = _pitch(a, (r["pmin"] + r["pmax"]) / 2.0 / 4096.0 / pm) * v
                        parts.append((int((r["dmin"] + r["dmax"]) / 2.0 * 0.01 * SR), a, ln_))
                    if not parts:
                        continue
                    n = max(o + len(a) for o, a, _l in parts)
                    m, mn, mf = np.zeros(n), np.zeros(n), np.zeros(n)
                    for o, a, ln_ in parts:
                        m[o:o + len(a)] += a
                        (mf if ln_ in far else mn)[o:o + len(a)] += a
                    outs.append((m, pm, spread * pm))
                    split.append((mn, mf))
            if not outs:
                log("eadiscsfx: nothing decoded for", stem, name)
                continue
            pk = max(float(np.abs(a).max()) for a, _, _ in outs) or 1.0
            if far:
                # [eagunbass] both pools share the combined mix's normalisation, so near + far = the old one-sample shot
                # sample for sample where both are at full gain; each keeps its own layers' FalloffStart..End
                lay = sets[sorted(sets)[0]]
                fr = [r for ln_ in far for r in lay[ln_]]
                nr = [r for ln_ in lay if ln_ not in far for r in lay[ln_]]
                mind = max(16, int(min(r["fstart"] for r in nr) * 48))
                maxd = max(mind + 64, int(max(r["fend"] for r in nr) * 48))
                fmin = max(16, int(min(r["fstart"] for r in fr) * 48))
                fmax = max(fmin + 64, int(max(r["fend"] for r in fr) * 48))
                fch = "weaponidle" if chan == "weapon" else chan   # its own channel: the near shot must not cut it
                FAR[stem] = fch
                for k, ((a, p, s_), (_mn, mf)) in enumerate(zip(outs, split)):
                    rel = f"sound/ea/{level}/sfx_{stem}_far_{k + 1:02d}.wav"
                    files[rel] = _write_wav(mf * (0.89 / pk))
                    an = stem + "_far" if k == 0 else "%s_far#%d" % (stem, k + 1)
                    lines.append(f'aliascache {an} {rel} soundparms {vol:.2f} {vrnd:.2f} {max(0.3, p - s_ / 2):.3f} '
                                 f'{s_:.3f} {fmin} {fmax} {fch} loaded maps "coop_ea"')
                outs = [(mn, p, s_) for (_a, p, s_), (mn, _mf) in zip(outs, split)]
                log("eadiscsfx:", stem, "split: layers", sorted(set(lay) - far), "near", mind, maxd, "| layers",
                    sorted(far), "far", fmin, fmax, fch)
            for k, (a, p, s_) in enumerate(outs):
                rel = f"sound/ea/{level}/sfx_{stem}_{k + 1:02d}.wav"
                if name.startswith("#"):        # [easpeech] one file per disc event: the pick-up stems share theirs
                    rel = f"sound/ea/{level}/sfx_ev{name[1:]}_{k + 1:02d}.wav"   # (one sound index, not one per gun)
                files[rel] = _write_wav(a * (0.89 / pk))
                an = stem if k == 0 else "%s#%d" % (stem, k + 1)
                lines.append(f'aliascache {an} {rel} soundparms {vol:.2f} {vrnd:.2f} {max(0.3, p - s_ / 2):.3f} {s_:.3f} '
                             f'{mind} {maxd} {chan} loaded maps "coop_ea"')
            done.add(stem)
            log("eadiscsfx:", stem, "<-", name, kind, len(outs), "variants, dist", mind, maxd)
        lines += _anim_events(ev, sample, files, level, log)
        # [sndhooks101] the silent slots (a stock one-shot the disc does not have)
        for st_ in SILENT:
            if any(t[0] == st_.replace("_start", "") and t[0] in done for t in TARGETS):
                rel = f"sound/ea/{level}/sfx_silent.wav"
                files[rel] = _write_wav(np.zeros(int(0.05 * SR)))
                lines.append(f'aliascache {st_} {rel} soundparms 0.10 0.00 1.000 0.000 64 512 auto loaded maps "coop_ea"')
                done.add(st_)
        # [sndhooks101] the map's own alias file: the sounds the engine's sound hooks play (easndhooks.py)
        easndhooks.build_map_file(ev, crc, sample, files, level, lambda s_: _stock_parms(bridge, s_), log=log)
        # [eafull 2026-12-05] the melee hit pools REPLACE the stock ones: the stock pistol_hit1..3 / rifle_hit1..3 stay
        # loaded on this map, and a pool that only ADDS a variant left the stock PistolHit1.wav playing on every blow
        # (in-game WAV run t_r0). In the map's own alias file the sndhooks101 engine drops every later member of the
        # pool; an engine without it still gets them from ea_<l>_sfx.scr
        _own = [st_ for st_ in OWN_POOLS if st_ in done]
        if _own and easndhooks.ON:
            import re as _re
            _rx = _re.compile(r"^aliascache (%s)(#\d+)? " % "|".join(_re.escape(x) for x in _own))
            mv = [ln for ln in lines if _rx.match(ln)]
            lines[:] = [ln for ln in lines if not _rx.match(ln)]
            mk = f"ubersound/maps/coop_ea_{level}.scr"
            head = files[mk].decode("latin-1") if mk in files else (
                "// GENERATED on this PC by the European Assault converter from the player's own disc (easndhooks.py).\n"
                "// The map's own aliases: a sndhooks101 engine (sv_hzmSndHooks) parses this file before every other\n"
                "// ubersound file and drops any later alias of the same pools.\n")
            files[mk] = (head + "\n".join(mv) + "\n").encode("latin-1")
            log("eadiscsfx: own pools in the map alias file:", _own, len(mv), "aliases")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if lines:
        files[f"ubersound/ea_{level}_sfx.scr"] = ("// GENERATED on this PC by the European Assault converter from the "
                                                  "player's own disc (eadiscsfx.py)\n" + "\n".join(lines) + "\n").encode()
    _dk = f"maps/coop_ea_{level}_data.scr"
    if LOCAL_STEMS <= done and _dk in files:         # [sndwire100] both chimes built: the mod plays them on this map
        _dt = files[_dk].decode("latin-1")
        if "level.coop_discObjSnd" not in _dt and "\tlevel.ea_data_ok = 1" in _dt:
            files[_dk] = _dt.replace("\tlevel.ea_data_ok = 1", "\tlevel.coop_discObjSnd = 1\n\tlevel.ea_data_ok = 1", 1).encode("latin-1")
    if RADIO_ON[0] in done and _dk in files:        # [flrest102] the radio chirp: the mod plays it on this map
        _dt = files[_dk].decode("latin-1")
        if "level.coop_discRadioOn" not in _dt and "\tlevel.ea_data_ok = 1" in _dt:
            files[_dk] = _dt.replace("\tlevel.ea_data_ok = 1", "\tlevel.coop_discRadioOn = 1\n\tlevel.ea_data_ok = 1", 1).encode("latin-1")
    _fk = f"fx/byo/coop_ea_{level}.fxmap"
    if "coop_ea_bh_woodhollow" in done and _fk in files:     # [flrest102] the hollow wood's own impact (cgame hitsnd)
        _ft = files[_fk].decode("latin-1")
        if "hitsnd " not in _ft:
            files[_fk] = (_ft.rstrip("\n") + "\n// [flrest102] EA FIDELITY C182: collision type 5 (4 WoodHollow) plays "
                          "its own bullet impact\nhitsnd %s coop_ea_bh_woodhollow\n" % HOLLOW_SHADER).encode("latin-1")
    if PICKUP_MEDKIT[0] in done and _dk in files:   # [sndhooks101] the medkit's own pick-up: the mod names it on this map
        _dt = files[_dk].decode("latin-1")
        if "level.coop_discMedkitSnd" not in _dt and "\tlevel.ea_data_ok = 1" in _dt:
            files[_dk] = _dt.replace("\tlevel.ea_data_ok = 1", "\tlevel.coop_discMedkitSnd = 1\n\tlevel.ea_data_ok = 1", 1).encode("latin-1")
    if PICKUP_REVIVE[0] in done and _dk in files:   # [eafull C300] the revive kit's own pick-up, named by the mod here
        _dt = files[_dk].decode("latin-1")
        if "level.coop_discReviveSnd" not in _dt and "\tlevel.ea_data_ok = 1" in _dt:
            files[_dk] = _dt.replace("\tlevel.ea_data_ok = 1", "\tlevel.coop_discReviveSnd = 1\n\tlevel.ea_data_ok = 1",
                                     1).encode("latin-1")
    return done


def _chance_pick(recs, k, nv):
    """[eagaps] variant k's record of a layer (record k mod n: every take used) and whether it sounds in that variant.
    The chance is the record's OWN Percent Chance (records of one layer differ: PC_ProjType_Bullet_Flesh layer 3 =
    50 / 25 / 25 / 50 %), spread deterministically over the variants that pick that record, at least once - so every
    take reaches the game and the pool's odds stay near the disc's (was: the layer's first record rolled for all)."""
    i = k % len(recs)
    r = recs[i]
    p = r["prob"] or 100
    if p >= 100:
        return r, True
    m = len(range(i, nv, len(recs)))
    return r, k // len(recs) < max(1, int(round(m * p / 100.0)))


def anim_event_ok(recs):
    """[eagaps] an animation sound event this module bakes: bank samples only (a str.ast record is a speech line, played
    by the scene / dialogue code) and at least one audible record"""
    return bool(recs) and all(r["bank"] != 0x80000000 for r in recs) and any(r["vmax"] > 0 for r in recs)


def _anim_events(ev, sample, files, level, log=print):
    """[eagaps 2026-12-01] the sound events the original's animations play (eagraph.clip_sounds -> eaanimconv tik frame
    events, ANIM_NEEDED {crc: alias}): each event pre-mixed like the impacts - every layer, one record per layer per
    variant, every record used once (variants = the largest layer), the layer's chance rolled (seeded), its mean volume,
    pitch and delay. Unlike the stock-pool replacements there is no stock mix level to keep: the variants keep the disc's
    own relative level (layer volume x sample), peak-limited to 0.89, alias volume 1.0 [PROV: the disc's master gain is
    not decoded]. Distances from the layers' FalloffStart / End (m x 48)."""
    import numpy as np
    out = []
    for c, an in sorted(ANIM_NEEDED.items()):
        recs = ev.get(c)
        if not anim_event_ok(recs):
            log("eadiscsfx: anim event %08x not baked (no bank record)" % c)
            continue
        layers = {}
        for r in recs:
            layers.setdefault(r["layer"], []).append(r)
        rng = random.Random(c)
        nv = max(len(v) for v in layers.values())
        # a one-layer event with a chance (PolishingWeapon's clinks: 10 % / 5 % per frame event) keeps every take
        # audible and gets its chance as silent pool entries (one shared silent file: one sound index)
        one = len(layers) == 1 and 0 < (recs[0]["prob"] or 100) < 100
        outs = []
        for k in range(nv):
            parts = []
            for ln_ in sorted(layers):
                rs = layers[ln_]
                r, on = _chance_pick(rs, k, nv)
                if not (on or one):
                    continue
                v = (r["vmin"] + r["vmax"]) / 2.0 / 100.0
                a = sample(r["bank"], r["idx"])
                if a is None or v <= 0:
                    continue
                a = _pitch(a, (r["pmin"] + r["pmax"]) / 2.0 / 4096.0) * v
                parts.append((int((r["dmin"] + r["dmax"]) / 2.0 * 0.01 * SR), a))
            if not parts:
                continue
            n = max(o + len(a) for o, a in parts)
            m = np.zeros(n)
            for o, a in parts:
                m[o:o + len(a)] += a
            outs.append(m)
        if not outs:
            log("eadiscsfx: anim event %08x: nothing decoded" % c)
            continue
        pk = max(float(np.abs(a).max()) for a in outs) or 1.0
        g = min(1.0, 0.89 / pk)
        mind = max(16, int(min(r["fstart"] for r in recs) * 48))
        maxd = max(mind + 64, int(max(r["fend"] for r in recs) * 48))
        rels = []
        for k, a in enumerate(outs):
            rel = f"sound/ea/{level}/as_{c:08x}_{k + 1:02d}.wav"
            files[rel] = _write_wav(a * g)
            rels.append(rel)
        nsil = 0
        if one:
            p_ = recs[0]["prob"] / 100.0
            nsil = min(20 - len(rels), int(round(len(rels) * (1.0 - p_) / p_)))
            if nsil > 0:
                sil = f"sound/ea/{level}/as_silent.wav"
                files[sil] = _write_wav(np.zeros(int(0.05 * SR)))
                rels += [sil] * nsil
        for k, rel in enumerate(rels):
            nm = an if k == 0 else "%s#%d" % (an, k + 1)
            out.append(f'aliascache {nm} {rel} soundparms 1.00 0.00 1.000 0.000 {mind} {maxd} auto loaded maps "coop_ea"')
        log("eadiscsfx: anim event %08x -> %s, %d variants (+%d silent: chance), dist %d %d" % (
            c, an, len(outs), nsil, mind, maxd))
    return out


def npc_fire_retarget(files, level, done, log=print):
    """the AI-only gun copies (models/weapons/coop_ea<lvl>_*.tik) play the disc's NPC fire pool built above instead of
    the stock alias - only for a pool that was built"""
    import re
    pre = "models/weapons/coop_ea%s_" % level.replace("_", "")
    n = 0
    for rel in [k for k in files if k.startswith(pre) and k.endswith(".tik")]:
        t = files[rel].decode("latin-1")
        t0 = t
        for stem, _c, _k, stock in NPC_FIRE:
            if stem in done:
                t = re.sub(r"(?i)(\bsound\s+)%s\b" % re.escape(stock), lambda m, s_=stem: m.group(1) + s_, t)
        for stem in FAR:
            t = _add_far(t, stem)
        if t != t0:
            files[rel] = t.encode("latin-1")
            n += 1
    log("eadiscsfx: AI gun copies on the disc's NPC fire:", n)
    stock = {t[0]: t[3] for t in NPC_FIRE}
    for tpl, stem in NPC_FIRE_TIKS:
        rel = tpl % level
        if stem not in done or rel not in files:
            continue
        t = files[rel].decode("latin-1")
        t2 = re.sub(r"(?i)\b%s\b" % re.escape(stock[stem]), stem, t)
        if stem in FAR:
            t2 = _add_far(t2, stem)
        if t2 != t:
            files[rel] = t2.encode("latin-1")
            n += 1
            log("eadiscsfx: %s fires the disc's %s" % (rel, stem))
    return n


_CHANNELS = ("auto", "local", "weapon", "voice", "item", "body", "dialog", "dialog_secondary", "weaponidle", "menu")


def _add_far(t, stem):
    """[eagunbass] after every tik line that plays <stem> ('entry sound ea_npcfire_mp40', the cannon's 'first sound
    ea_npcfire_panzer weapon 1.0 ...') the same line playing <stem>_far, on the far pool's channel when the line names
    one. Idempotent: '<stem>_far' never matches '<stem>' + a word boundary."""
    import re

    def rep(m):
        toks = m.group(3).split()
        if toks and toks[0].lower() in _CHANNELS:
            toks[0] = FAR[stem]
        eol = "\r" if m.group(3).endswith("\r") else ""
        return m.group(0) + "\n" + m.group(1) + m.group(2) + " " + stem + "_far" + "".join(" " + x for x in toks) + eol
    return re.sub(r"(?im)^([ \t]*)(\S+[ \t]+sound)[ \t]+%s\b([^\n]*)$" % re.escape(stem), rep, t)


def drop_pools(bridge, stems):
    """the bridge text without any alias in a pool we replaced (a name that starts with the stem and does not go on
    with '_': qcommon/alias.c Alias_ListFindRandomRange)"""
    out = []
    for ln in bridge.splitlines():
        p = ln.split()
        nm = p[1].lower() if len(p) > 1 and p[0].lower() in ("alias", "aliascache") else ""
        if nm and any(nm.startswith(s) and (len(nm) == len(s) or nm[len(s)] != "_") for s in stems):
            continue
        out.append(ln)
    return "\n".join(out) + "\n"
