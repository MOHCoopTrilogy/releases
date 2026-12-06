#!/usr/bin/env python3
"""[sndhooks101 2026-12-04] the European Assault sounds that need the engine's sound hooks (game.dll / cgame.dll
sndhooks101, ROM cvar sv_hzmSndHooks): written to the map's OWN alias file ubersound/maps/coop_ea_<l>.scr, which a
sndhooks101 engine parses before every other ubersound file and whose pools replace any later declaration of them
(scriptmaster.cpp G_CoopAliasFilter / cg_commands.cpp CG_CoopAliasFilter). An older engine never reads the file: the
hooks are inert there and the mod's own sounds stay. Our own code; it reads the player's own disc. Nothing it writes is
shipped.

What the hooks play (engine names; the disc events by CRC32 against Audio.ubr, nothing guessed by ear):
  - coop_helmland_<surface | class>   a helmet landing (HelmetObject; G_CoopSurfSound)  <- ProjType_Helmet[_WoodSolid]
  - coop_weapland_<surface> / coop_weapland   a dropped gun landing (Weapon::FallingAngleAdjust)
                                      <- ProjType_Weapon[_Snow / _Concrete / _DirtDry]
  - coop_stepstop[_<surface>]         the player stops walking (Player::TickCoopFoley)  <- Mvmt_Step_Stop[_<surface>]
  - coop_stance_<from>2<to>           the player's stance changes                      <- Mvmt_<From>2<To>
  - <model>_bh_helmet[_pc]            a round on a helmet (weaputils BulletAttack)     <- [PC_]ProjType_Bullet_Helmet
  - <model>_reltail[_pc]              a burst's release tail (Weapon::CoopArmRelTail)  <- WpnFire_<NPC|PC>_<gun>_END
  - <model>_mount / <model>_overheat  the player mounts the MG42 / it overheats under him
                                      <- WpnMount_PC_MG42 / WpnFire_PC_MG42_Overheat_END
  - <stem>_pc                         the gun the local player mans (cgame Sound)       <- WpnFire_PC_MG42_LP
  - <stem>_pc_iron                    the same, aimed (coop ADS button held)            <- WpnFire_PC_MG42_IRON
  - tank_snd_tilt / _tilt_stop        the Panzer's gun tilt (VehicleTurretGun::UpdateSound)
                                      <- Veh_Panzer_IV_Gun_Tilt_LP / Veh_Panzer_IV_Gun_Tilt
and, for every engine (eadiscsfx's own file), the per-round LOOP SLICES of the AI guns (slices()).
EA_SNDHOOKS=0 = none of it (the C100 single shots and no map alias file)."""
import os

ON = os.environ.get("EA_SNDHOOKS", "1") != "0"

# (alias stem, the disc's events in its own fallback order, kind) - kinds as eadiscsfx ("mix" = pre-mixed variants)
FOLEY = [
    ("coop_helmland_wood", ["ProjType_Helmet_WoodSolid", "ProjType_Helmet"], "mix"),
    # the four classes the mod's coop_helmland_* pools use: declared so the map's file owns them (the disc has one
    # generic helmet landing for every other surface: its "<proj>_<surface>" -> "<proj>" fallback)
    ("coop_helmland_hard", ["ProjType_Helmet"], "mix"),
    ("coop_helmland_soft", ["ProjType_Helmet"], "mix"),
    ("coop_helmland_metal", ["ProjType_Helmet"], "mix"),
    ("coop_helmland_water", ["ProjType_Helmet"], "mix"),
    ("coop_weapland_snow", ["ProjType_Weapon_Snow", "ProjType_Weapon"], "mix"),
    ("coop_weapland_stone", ["ProjType_Weapon_Concrete", "ProjType_Weapon"], "mix"),
    ("coop_weapland_dirt", ["ProjType_Weapon_DirtDry", "ProjType_Weapon"], "mix"),
    ("coop_weapland", ["ProjType_Weapon"], "mix"),
    ("coop_stepstop", ["Mvmt_Step_Stop"], "mix"),
    ("coop_stepstop_wood", ["Mvmt_Step_Stop_WoodSolid", "Mvmt_Step_Stop"], "mix"),
    ("coop_stepstop_snow", ["Mvmt_Step_Stop_Snow", "Mvmt_Step_Stop"], "mix"),
    ("coop_stepstop_stone", ["Mvmt_Step_Stop_Concrete", "Mvmt_Step_Stop"], "mix"),
    ("coop_stance_stand2prone", ["Mvmt_Stand2Prone"], "mix"),
    ("coop_stance_crouch2prone", ["Mvmt_Crouch2Prone"], "mix"),
    ("coop_stance_prone2stand", ["Mvmt_Prone2Stand"], "mix"),
    ("coop_stance_prone2crouch", ["Mvmt_Prone2Crouch"], "mix"),
    ("coop_stance_stand2crouch", ["Mvmt_Stand2Crouch"], "mix"),
    ("coop_stance_crouch2stand", ["Mvmt_Crouch2Stand"], "mix"),
    ("tank_snd_tilt", ["Veh_Panzer_IV_Gun_Tilt_LP"], "loop"),
    ("tank_snd_tilt_stop", ["Veh_Panzer_IV_Gun_Tilt"], "mix"),
]
# the models that wear a helmet on the disc (a round on it plays ProjType_Bullet_Helmet): the German infantry's
# Stahlhelm. The officers wear caps, the partisans nothing [PROV: by the model, the disc's helmet material per part is
# not read]
HELMET_MODELS = ("german_infantry",)
# the AI guns whose fire LOOP is sliced per round: {eadiscsfx NPC_FIRE stem: (the loop event, its release tail)}
SLICED = {"ea_npcfire_mp40": ("WpnFire_NPC_MP40_LP", "WpnFire_NPC_MP40_END"),
          "ea_npcfire_ppsh": ("WpnFire_NPC_PPSH_LP", "WpnFire_NPC_PPSH_END"),
          "ea_npcfire_mg42": ("WpnFire_NPC_MG42_LP", "WpnFire_NPC_MG42_END")}
# [eafull 2026-12-05, FIDELITY C301] the per-ROUND single shot of the same guns. DEFAULT.XBE: the per-round fire routine
# (0x189ca0..0x18a053) builds its sound message with the loop / end / iron flags cleared (0x189d60..0x189d75; iron = the
# aimed bit 0x2000000, 0x189e44) and sends it to the name builder 0x142e00 on EVERY round, the NPC path through the
# 20-voice single-shot pool (0x142f07); the _LP bed is started apart, once per trigger pull, by 0x188390 when the weapon
# definition's SoundLoop (6428f6ed, CRC32-named: 1 on NpcWpn_mp40 / _PPSH / MG42, 0 on the Gewehr and the grenades) is
# set (0x187d40 / 0x187de9 -> +0x2bc). So the original plays WpnFire_NPC_<gun> (thump + crack + tail, 3 layers) on each
# round OVER the pitched-up loop bed. One round = one alias here (sync): each slice is mixed with one single-shot take
# (every take used, pairs cycled). The MG42 has no single event on 1_11 (loop only). EA_NPC_SINGLE=0 = slices only
SINGLE = {"ea_npcfire_mp40": "WpnFire_NPC_MP40", "ea_npcfire_ppsh": "WpnFire_NPC_PPSH"}
# the player on the disc MG42: its own loop (cgame <stem>_pc), tail, mount and overheat stop
PC_MG42 = {"loop": "WpnFire_PC_MG42_LP", "tail": "WpnFire_PC_MG42_END", "mount": "WpnMount_PC_MG42",
           "overheat": "WpnFire_PC_MG42_Overheat_END",
           # [left102] the AIMED fire (LT held on the disc): a per-round single shot, 3 layers, no loop / no _END of
           # its own - the gun-fire name builder's "_IRON" suffix (XBE 0x143111 sprintf "WpnFire_%s_%s" + "_IRON")
           "iron": "WpnFire_PC_MG42_IRON"}
MG42_TIKS = ("models/statweapons/ea_%s_mg42.tik", "models/statweapons/ea_%s_mg42_pole.tik")
GAIN = {}          # {sliced stem: the gain its slices were written at} - the tails keep the disc's relative level


def loop_period(a, sr, lo=0.03, hi=0.16):
    """the round period (samples) of a gun's fire loop: the strongest autocorrelation lag of its 2 ms envelope in
    30..160 ms (eatrace99 / lpana: NPC MP40 78.3 ms, PPSh 53.7, MG42 76.6, PC MG42 49.7 after the record pitch)"""
    import numpy as np
    w = max(1, int(0.002 * sr))
    env = np.convolve(np.abs(a), np.ones(w) / w, mode="same")
    env = env - env.mean()
    n = len(env)
    f = np.fft.rfft(env, 2 * n)
    ac = np.fft.irfft(f * np.conj(f))[:n]
    l0, l1 = int(lo * sr), min(int(hi * sr), n - 1)
    if l1 <= l0:
        return None
    return l0 + int(np.argmax(ac[l0:l1]))


def slices(a, sr):
    """[sndhooks101] one round of a fire loop per variant: the loop cut at its round onsets, exactly one period each, so
    a round plays one round of the disc loop. The old bake restarted the WHOLE loop on every round (the turret's
    stopaliaschannel cut it at the next round), so after the last round of a burst the rest of the loop - five or six
    more 'rounds' on the 0.46 s MG42 loop - kept sounding (bug: C136's phantom rounds). The onset phase = the offset in
    one period where the envelope summed over every period peaks, 2 ms early; each slice gets a 3 ms fade at its end."""
    import numpy as np
    p = loop_period(a, sr)
    if not p:
        return [a], None
    w = max(1, int(0.002 * sr))
    env = np.convolve(np.abs(a), np.ones(w) / w, mode="same")
    k = len(env) // p
    if k < 1:
        return [a], p
    comb = env[:k * p].reshape(k, p).sum(0)
    ph = max(0, int(np.argmax(comb)) - w)
    out = []
    fade = np.linspace(1.0, 0.0, max(2, int(0.003 * sr)))
    s = ph
    while s + p <= len(a):
        c = a[s:s + p].copy()
        c[-len(fade):] *= fade
        out.append(c)
        s += p
    return (out or [a]), p


def _bake(ev, crc, sample, name, kind, pitch_abs=False):
    """the variants of one disc event as (arrays, mean pitch, pitch spread, mind, maxd) - every layer, one record per
    layer per variant, every record used once, the layer's chance spread (eadiscsfx._chance_pick); kind "loop" = the
    first record's sample. pitch_abs: bake each record's whole pitch into the wav (alias pitch 1.0)"""
    import numpy as np
    import eadiscsfx as S
    recs = ev.get(crc(name))
    if not recs:
        return None
    layers = {}
    for r in recs:
        layers.setdefault(r["layer"], []).append(r)
    first = recs[0]
    pm = (first["pmin"] + first["pmax"]) / 2.0 / 4096.0
    spread = (first["pmax"] - first["pmin"]) / 4096.0 / max(pm, 1e-3)
    mind = max(16, int(min(r["fstart"] for r in recs) * 48))
    maxd = max(mind + 64, int(max(r["fend"] for r in recs) * 48))
    outs = []
    if kind == "loop":
        a = sample(first["bank"], first["idx"])
        if a is not None:
            outs.append(a * ((first["vmin"] + first["vmax"]) / 200.0))
        return outs, pm, 0.0, mind, maxd
    nv = max(len(v) for v in layers.values())
    for k in range(nv):
        parts = []
        for ln_ in sorted(layers):
            r, on = S._chance_pick(layers[ln_], k, nv)
            if not on:
                continue
            v = (r["vmin"] + r["vmax"]) / 2.0 / 100.0
            a = sample(r["bank"], r["idx"])
            if a is None or v <= 0:
                continue
            rp = (r["pmin"] + r["pmax"]) / 2.0 / 4096.0
            a = S._pitch(a, rp if pitch_abs else rp / pm) * v
            parts.append((int((r["dmin"] + r["dmax"]) / 2.0 * 0.01 * S.SR), a))
        if not parts:
            continue
        n = max(o + len(a) for o, a in parts)
        m = np.zeros(n)
        for o, a in parts:
            m[o:o + len(a)] += a
        outs.append(m)
    if pitch_abs:
        pm, spread = 1.0, 0.0
    return outs, pm, spread, mind, maxd


def slice_pool(ev, crc, sample, name):
    """the per-round slices of a disc fire LOOP event (each layer's first record at its volume and whole pitch, mixed,
    then cut): (arrays, period seconds, mind, maxd) or None"""
    import numpy as np
    import eadiscsfx as S
    recs = ev.get(crc(name))
    if not recs:
        return None
    layers = {}
    for r in recs:
        layers.setdefault(r["layer"], []).append(r)
    parts = []
    for ln_ in sorted(layers):
        r = layers[ln_][0]
        a = sample(r["bank"], r["idx"])
        if a is None:
            continue
        parts.append(S._pitch(a, (r["pmin"] + r["pmax"]) / 2.0 / 4096.0) * ((r["vmin"] + r["vmax"]) / 200.0))
    if not parts:
        return None
    m = np.zeros(max(len(a) for a in parts))
    for a in parts:
        m[:len(a)] += a
    sl, p = slices(m, S.SR)
    mind = max(16, int(min(r["fstart"] for r in recs) * 48))
    maxd = max(mind + 64, int(max(r["fend"] for r in recs) * 48))
    return sl, (p / float(S.SR) if p else None), mind, maxd


def _emit(files, lines, level, stem, outs, pm, spread, mind, maxd, chan, vol=1.0, gain=None, log=print, tag=""):
    """write a pool (stem, stem#2 ...) at one shared gain (peak 0.89 unless given) and return the gain used"""
    import numpy as np
    import eadiscsfx as S
    pk = max(float(np.abs(a).max()) for a in outs) or 1.0
    g = gain if gain else min(1.0, 0.89 / pk) if tag != "norm" else 0.89 / pk
    if pk * g > 0.995:
        log("easndhooks: %s limited (peak %.2f at the shared gain)" % (stem, pk * g))
        g = 0.995 / pk
    for k, a in enumerate(outs):
        rel = f"sound/ea/{level}/sh_{stem}_{k + 1:02d}.wav"
        files[rel] = S._write_wav(a * g)
        an = stem if k == 0 else "%s#%d" % (stem, k + 1)
        lines.append(f'aliascache {an} {rel} soundparms {vol:.2f} 0.00 {max(0.3, pm - spread * pm / 2):.3f} '
                     f'{spread * pm:.3f} {mind} {maxd} {chan} loaded maps "coop_ea"')
    return g


def build_slices(ev, crc, sample, stem, vol, chan, files, lines, level, log=print):
    """eadiscsfx.build hook: the AI gun pool <stem> as one-round slices of its disc loop (all engines). True = written"""
    if not ON or stem not in SLICED:
        return False
    r = slice_pool(ev, crc, sample, SLICED[stem][0])
    if not r:
        log("easndhooks: no loop for", stem)
        return False
    sl, per, mind, maxd = r
    sg = None
    if stem in SINGLE and os.environ.get("EA_NPC_SINGLE", "1") != "0":
        sg = _bake(ev, crc, sample, SINGLE[stem], "mix", pitch_abs=True)
    if sg and sg[0]:
        import numpy as np
        singles = sg[0]
        import math
        n = max(len(sl), len(singles), min(16, len(sl) * len(singles) // math.gcd(len(sl), len(singles))))
        mixed = []
        for k in range(n):
            a, b = sl[k % len(sl)], singles[k % len(singles)]
            m = np.zeros(max(len(a), len(b)))
            m[:len(a)] += a
            m[:len(b)] += b
            mixed.append(m)
        mind, maxd = min(mind, sg[3]), max(maxd, sg[4])
        log("easndhooks: %s + %s: %d single takes over %d slices -> %d round variants" % (
            stem, SINGLE[stem], len(singles), len(sl), len(mixed)))
        sl = mixed
    GAIN[stem] = _emit(files, lines, level, stem, sl, 1.0, 0.0, mind, maxd, chan, vol=vol, tag="norm", log=log)
    log("easndhooks: %s <- %s, %d one-round slices, period %.1f ms, dist %d %d" % (
        stem, SLICED[stem][0], len(sl), (per or 0) * 1000.0, mind, maxd))
    return True


def _tik_base(rel):
    return os.path.splitext(os.path.basename(rel))[0].lower()


def build_map_file(ev, crc, sample, files, level, stock_parms, log=print):
    """the map's own alias file, ubersound/maps/coop_ea_<level>.scr (sndhooks101 engines only). Returns the stems"""
    import re
    if not ON:
        return set()
    lines, done = [], set()

    def pool(stem, names, kind, chan="auto", vol=1.0, gain=None, pitch_abs=False):
        name = next((n for n in names if ev.get(crc(n))), None)
        if not name:
            log("easndhooks: no disc event for", stem, names)
            return None
        b = _bake(ev, crc, sample, name, kind, pitch_abs=pitch_abs)
        if not b or not b[0]:
            log("easndhooks: nothing decoded for", stem, name)
            return None
        outs, pm, spread, mind, maxd = b
        g = _emit(files, lines, level, stem, outs, pm, spread, mind, maxd, chan, vol=vol, gain=gain, log=log)
        done.add(stem)
        log("easndhooks: %s <- %s %s, %d variants, dist %d %d" % (stem, name, kind, len(outs), mind, maxd))
        return g

    for stem, names, kind in FOLEY:
        pool(stem, names, kind, chan="weaponidle" if stem.startswith("tank_") else "auto",
             vol=stock_parms("tank_snd_move")[0] if stem.startswith("tank_") else 1.0)
    # a round on a helmet: per helmeted model, the NPC event and the player's own
    for rel in sorted(k for k in files if k.startswith(f"models/human/ea_{level}_") and k.endswith(".tik")):
        b = _tik_base(rel)
        if not any(b.endswith("_" + h) for h in HELMET_MODELS):
            continue
        pool(b + "_bh_helmet", ["ProjType_Bullet_Helmet"], "mix")
        pool(b + "_bh_helmet_pc", ["PC_ProjType_Bullet_Helmet", "ProjType_Bullet_Helmet"], "mix")
    # the release tails of the sliced AI guns: on every tik that fires the sliced pool, at the slices' own gain (the
    # disc's relative level of loop and tail); the AI gun copies still name the stock alias here (npc_fire_retarget
    # runs after the build), so the copy is found by the stock alias it plays
    import eadiscsfx as S
    stock_of = {t[0]: t[3] for t in S.NPC_FIRE}
    pre = "models/weapons/coop_ea%s_" % level.replace("_", "")
    for stem, (_lp, end) in sorted(SLICED.items()):
        if stem not in GAIN:
            continue
        tiks = [k for k in files if k.startswith(pre) and k.endswith(".tik")
                and re.search(r"(?i)\bsound\s+%s\b" % re.escape(stock_of[stem]), files[k].decode("latin-1"))]
        tiks += [t % level for t, st in S.NPC_FIRE_TIKS if st == stem and (t % level) in files]
        for rel in sorted(set(tiks)):
            pool(_tik_base(rel) + "_reltail", [end], "mix", gain=GAIN[stem], pitch_abs=True,
                 vol=stock_parms(stock_of[stem])[0])
    # the player on the disc MG42
    if "ea_npcfire_mg42" in GAIN:
        vol_, _vr, chan_ = stock_parms("mg42_gun_snd_fire")
        r = slice_pool(ev, crc, sample, PC_MG42["loop"])
        if r:
            sl, per, mind, maxd = r
            _emit(files, lines, level, "ea_npcfire_mg42_pc", sl, 1.0, 0.0, mind, maxd, chan_, vol=vol_,
                  gain=GAIN["ea_npcfire_mg42"], log=log)
            done.add("ea_npcfire_mg42_pc")
            log("easndhooks: ea_npcfire_mg42_pc <- %s, %d slices, period %.1f ms" % (PC_MG42["loop"], len(sl),
                                                                                      (per or 0) * 1000.0))
            # [left102] the aimed shot: cgame plays "<alias>_pc_iron" while the coop ADS button is held on the gun
            # (same channel, so the tik's stopaliaschannel still cuts it per round; same gain = the disc's level
            # of loop slice vs aimed shot)
            pool("ea_npcfire_mg42_pc_iron", [PC_MG42["iron"]], "mix", chan=chan_, gain=GAIN["ea_npcfire_mg42"],
                 pitch_abs=True, vol=vol_)
        for tpl in MG42_TIKS:
            rel = tpl % level
            if rel not in files:
                continue
            b = _tik_base(rel)
            pool(b + "_reltail_pc", [PC_MG42["tail"]], "mix", gain=GAIN["ea_npcfire_mg42"], pitch_abs=True, vol=vol_)
            pool(b + "_overheat", [PC_MG42["overheat"]], "mix", gain=GAIN["ea_npcfire_mg42"], pitch_abs=True, vol=vol_)
            pool(b + "_mount", [PC_MG42["mount"]], "mix")
    if lines:
        files[f"ubersound/maps/coop_ea_{level}.scr"] = (
            "// GENERATED on this PC by the European Assault converter from the player's own disc (easndhooks.py).\n"
            "// The map's own aliases: a sndhooks101 engine (sv_hzmSndHooks) parses this file before every other\n"
            "// ubersound file and drops any later alias of the same pools.\n" + "\n".join(lines) + "\n").encode()
    log("easndhooks: map alias file, %d pools" % len(done))
    return done
