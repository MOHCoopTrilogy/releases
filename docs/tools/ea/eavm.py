#!/usr/bin/env python3
"""eavm - European Assault mission logic -> the tables our mission script runs (maps/coop_ea_<l>_data.scr).
Our own code. Runs on the PLAYER's PC inside the converter; reads their own disc through eadb.py; the data script
it writes is local, never shipped.

The original level is a message graph (eadb.py): triggers, timers, counters and dispatchers send Activate /
Deactivate / ObjectiveSucceeded / Play to activation GROUPS, and squads, spawn points, pickups, props, tanks,
objectives and other logic objects that belong to a group react. Scripted "gags" are ordered Action_* lists.
maps/coop_ea_<l>.scr (our script) interprets the same graph: nothing here is hand-placed.

level vars (single frame, no waits; groups are strings "g<hex>"):
  ea_sp_*   spawn points        pos yaw team wpn grp cnt alive death name
  ea_lo_*   logic objects       cls name pos yaw shape r hx hy hz fire(enter|activate|use) gag
                                ln/l[i_k] listen groups, tn/t[i_k] targets, send, cnt, dur, say
  ea_ga_*   gag actions         n[gag], k/act/time/tn/t/msg/say/to [gag_k]
  ea_pu_*   pickups             pos item grp       ea_pr_*  props  pos yaw sob grp name
  ea_tk_*   tanks               pos yaw grp tn/t   ea_mg_*  MG points pos yaw tower
  ea_ob_*   objectives          grp key_add key_done key_pause text_add text_done
  ea_say[cue] subtitle text (the disc's own subtitles for a scripted line)
"""
import math
import os
import re
import zlib

import eadb
import easettle

TRIGGERS = ("BasicTrigger", "SoundDialogueTrigger", "GagDialogueTrigger", "GagTrigger", "CSATrigger",
            "DirectDamageTrigger")
# AI weapon names global/weapon.scr knows ('ppsh smg' fell to "setting to none": the partisans fought unarmed,
# bug-eap-aikills); the AI rifle is the Kar98k: anim/reload.scr has no AI G43 reload
# [0.7.54, gap 4] the disc's NPC Gewehr is the Gewehr 43 (its DroppedPlayerWeapon is PlayerGewehr = the G43 of the
# kit): "G 43" (was the Kar98k; needs the g 43 case in the mod's anim/reload.scr, 2026-11-23 - without it the soldier
# never reloaded)
# [standins 2026-11-24, user "Original"] the NPC Gewehr is the IRON-SIGHT Gewehr 43 (the disc's NPC gun has no scope):
# "G 43 Irons" (global/weapon.scr g43 irons -> coop_g43_irons.tik; anim/reload.scr 'g 43 irons' cases), was "G 43"
# (the scoped models/weapons/g43.tik)
GUNS = {"npcwpn_mp40": "mp40", "npcwpn_nem_mp40": "mp40", "npcwpn_gewehr": "G 43 Irons",
        "npcwpn_ps_gewehr": "G 43 Irons",
        "npcwpn_ppsh": "ppsh", "npcwpn_ps_ppsh": "ppsh", "npcwpn_kar98": "mauser kar 98k",
        "npcwpn_mg42": "mg42", "npcwpn_stg44": "stg44", "npcwpn_panzerschreck": "panzerschrek"}
ITEMS = {"medkit": "health", "revive": "health", "rus1_playerstick": "grenade", "playerm1bazooka": "bazooka",
         "playerppsh": "ppsh", "playergewehr": "g43", "document": "document"}


# [easpeech] Audio.ubr event ids of GERMANPA SoundDefTriggers whose sound is a bank sample (eapack sets it before build)
PA_SD = set()


def base(s):
    return (s or "").replace("\\", "/").split("/")[-1].rsplit(".", 1)[0]


def gid(g):
    return '"g%x"' % g


def glists(r, start):
    """[(index, [groups])]: runs of `n, g1..gn` from field `start`"""
    out, i, w = [], start, r.w
    while i < len(w):
        n = w[i]
        if 1 <= n <= 16 and i + n < len(w) and all(eadb.is_group(w[i + k]) for k in range(1, n + 1)):
            out.append((i, [w[i + k] for k in range(1, n + 1)]))
            i += n + 1
            continue
        i += 1
    return out


def is_msg(r, x):
    if x in eadb.MSG or x in eadb.NAMES:
        return True
    if x < 0x01000000 or eadb.is_group(x):
        return False
    import struct as _s
    f = abs(_s.unpack("<f", _s.pack("<I", x))[0])
    return not (1e-3 < f < 1e4)


def mname(x):
    return eadb.MSG.get(x) or eadb.NAMES.get(x) or "h%08x" % x


def lists(r, start):
    """the record's ordered runs `n, item1..itemn` from field `start`: ('g', [groups]) or ('m', [message names])"""
    out, i, w = [], start, r.w
    while i < len(w):
        n = w[i]
        if 1 <= n <= 8 and i + n < len(w):
            items = [w[i + k] for k in range(1, n + 1)]
            if all(eadb.is_group(x) for x in items):
                out.append(("g", items))
                i += n + 1
                continue
            # 0.7.22: a run holding a named message is a message run even when an unnamed id in it reads as a float
            # (the railgun destroy's hbd5a5da6 beside Disable and Vanish)
            named = any(x in eadb.MSG or x in eadb.NAMES for x in items)
            if all(is_msg(r, x) for x in items) or (named and all(x >= 0x01000000 and not eadb.is_group(x) for x in items)):
                out.append(("m", [mname(x) for x in items if mname(x) not in ("CSA_DemoCharge", "Charge_Set")]))
                i += n + 1
                continue
        i += 1
    return out


def msgs_after(r, i):
    return [eadb.MSG[x] for x in r.w[i:] if x in eadb.MSG and eadb.MSG[x] not in ("CSA_DemoCharge", "Charge_Set")]


def marker(r):
    """index of the '@Trigger Fired' string field (the output event), or None"""
    for k, x in enumerate(r.w[15:], 15):
        if r.db.s(x) in ("@Trigger Fired", "Trigger Fired", "@Camera Activate"):
            return k
    return None


def shape(r, X):
    kind = r.u(15)
    c = X(r.pos)
    if kind == 1:
        return 1, max(64.0, abs(r.f(16)) * 48), 0, 0, 0
    hx, hy, hz = (abs(r.f(19) or 0) * 24, abs(r.f(20) or 0) * 24, abs(r.f(21) or 0) * 24)
    return 2, 0, max(48.0, hx), max(48.0, hy), max(64.0, hz)


# [eaclips102 2026-12-05] how many grenades a soldier carries (EA FIDELITY C166): the grenade weapon definition's field
# d0622602 (EnemyWeaponType, both NpcWpn_StickGrenade and NpcWpn_RUS1_StickGrenade: 40). DEFAULT.XBE: the soldier factory
# equips %sGrenade in inventory slot 1 (0x38c6a-0x38cd4 -> 0xf89f0, cap push 0x3e7 = 999); the weapon constructor
# 0x1890f0 sets the reserve to min(999, definition +0x44 = d0622602) and reloads one into the clip (1 + 39). The AI
# throw 0x2f4a0 refills the clip from the reserve and tops the reserve up again before every throw (0x188b60 / 0x187b20
# / 0x187e30), so a soldier never runs out: what limits his throws is the grenade timer (C140). xemu read (ea_rus1_god):
# three grenade soldiers clip 1 / reserve 39 at first sight, one of them 39 after each of 3 throws. 0 / missing = 1
_GREN = {}


def _gren_count(db, xdd):
    if not _GREN:
        try:
            import eadefs
            _GREN.update({k: v for k, v in eadefs.read(db.raw)["EnemyWeaponType"].items()})
        except Exception:
            _GREN[0] = {}
    w = _GREN.get(zlib.crc32(base(xdd).encode()) & 0xffffffff) or {}
    v = w.get(0xd0622602)
    if os.environ.get("EA_GRENN", "1") != "1" or not isinstance(v, int) or not 1 <= v <= 999:
        return 1
    return v


def build(db, X, spot, ground, text, lines, log=print):
    """append the VM tables to `lines` (data script body). spot(q) -> engine-accepted standing spot or None,
    ground(q) -> grounded point or None, text = {key: english} from strings.viv"""
    cue = {}
    for k in text:
        cue[zlib.crc32(k.encode()) & 0xffffffff] = k
    said = set()

    def P(q):
        return "( %.0f %.0f %.0f )" % (q[0], q[1], q[2])

    def S(s):
        s = (s or "").replace("\\", "/").replace('"', "'")
        return '"' + "".join(c if 32 <= ord(c) < 127 else " " for c in s) + '"'

    def say_of(r):
        for x in r.w[15:]:
            if x in cue:
                said.add(cue[x])
                return cue[x]
        return None

    L = lines.append
    import re as _re2
    # ---- spawn points ----
    n = 0
    sp_ix = {}
    # 0.7.22: the dead-body prefabs. Their squad is the actor group of an ICS point whose rig is a dead pose
    # (amb_ics_gl_rap_DeadPoseFlatOnGround01): on the disc a posed corpse, in the build they spawned as live, armed
    # Germans (one shot the partisan woman before her scene). Marked ea_sp_dead with the pose point.
    dead_pts = []
    for ic in db.of("ICSPoint"):
        rg = "".join(sv for _k, sv in ic.strings() if sv.endswith(".xdd"))
        if "DeadPose" not in rg:
            continue
        w, i2, lsts = ic.w, 47, []
        while i2 < len(w) and len(lsts) < 3:
            c = w[i2]
            if c > 16:
                break
            lsts.append(list(w[i2 + 1:i2 + 1 + c]))
            i2 += c + 1
        for lst in lsts:
            for x in lst:
                if eadb.is_group(x):
                    dead_pts.append((x, ic.pos, ic.name, ic.yaw))
    for r in db.of("NPCSpawnPoint"):
        npc = r.npc()
        team = eadb.team_of(npc["character"])
        if team is None:
            continue
        q = spot(X(r.pos))
        if q is None:
            log("eavm: spawn point dropped (no free spot)", r.name)
            continue
        n += 1
        g = r.group()
        L(f"\tlevel.ea_sp_pos[{n}] = ( {q[0]:.0f} {q[1]:.0f} {q[2] + 24:.0f} )")
        L(f"\tlevel.ea_sp_yaw[{n}] = {(r.yaw + 90) % 360:.0f}")      # facing = row 1
        L(f'\tlevel.ea_sp_team[{n}] = "{team}"')
        L(f'\tlevel.ea_sp_wpn[{n}] = "{GUNS.get(base(npc["weapon"]).lower(), "mp40" if team == "axis" else "ppsh")}"')
        L(f'\tlevel.ea_sp_chr[{n}] = {S(base(npc["character"]))}')
        L(f'\tlevel.ea_sp_arch[{n}] = {S(base(npc["archetype"] or ""))}')      # [0.7.53, gap 4] level.ea_ar_*
        # [0.7.59, EA decode 2026-11-23] up to three soldier TYPES per point, 6 words each from word 18: archetype,
        # character, weapon, grenade and two empty strings (18 of 1_11's 90 points carry a second or third type: an mp40
        # man and a Gewehr man, an Elite_Close officer among riflemen). Not per difficulty: the types differ in weapon
        # and character, and the record's difficulty-named fields (Green / Veteran / Elite / Hero CRC lookups) belong
        # to the pickups. 0.7.58 spawned only the first type. The map cycles the men through them (ea_mk_actor)
        # [eaanim101 2026-12-04] the type's grenade (word 21 / 27 / 33: NpcWpn_StickGrenade / NpcWpn_RUS1_StickGrenade.xdd
        # on 61 of 1_11's 90 points, empty on the rest): level.ea_sp_gren[n] / ea_sp_sgren["n_k"] = 1, and ea_mk_actor
        # gives that man grenades (EA FIDELITY C154). Without them every disc soldier had ammo_grenade 0 and never threw
        # (no open-ground throw, no cover throw C134) in a natural fight. EA_SPGREN=0 = not written
        _gren = os.environ.get("EA_SPGREN", "1") == "1"
        if _gren and "grenade" in (r.s(21) or "").lower():
            L(f"\tlevel.ea_sp_gren[{n}] = {_gren_count(db, r.s(21))}")
        _slots = 1
        for _k, _w0 in ((2, 24), (3, 30)):
            _sa, _sc, _sw = r.s(_w0), r.s(_w0 + 1), r.s(_w0 + 2)
            if not ((_sa or "").lower().endswith(".xdd") and (_sc or "").lower().endswith(".xdd")):
                break
            _slots = _k
            L(f'\tlevel.ea_sp_sarch["{n}_{_k}"] = {S(base(_sa))}')
            L(f'\tlevel.ea_sp_schr["{n}_{_k}"] = {S(base(_sc))}')
            L(f'\tlevel.ea_sp_swpn["{n}_{_k}"] = "{GUNS.get(base(_sw or "").lower(), "mp40" if team == "axis" else "ppsh")}"')
            if _gren and "grenade" in (r.s(_w0 + 3) or "").lower():
                L(f'\tlevel.ea_sp_sgren["{n}_{_k}"] = {_gren_count(db, r.s(_w0 + 3))}')
        if _slots > 1:
            L(f"\tlevel.ea_sp_slots[{n}] = {_slots}")
        # [dbfix] a named squadmate: the archetype's own name string (PartisanVasileva -> "Vasileva"), for the
        # original's "<name> has died!" (PlayerSquadNPCDeath)
        _an = base(npc["archetype"] or "")
        if _an and text.get(_an):
            L(f'\tlevel.ea_sp_shown[{n}] = {S(text[_an])}')
        L(f"\tlevel.ea_sp_grp[{n}] = {gid(g) if g else chr(34) * 2}")
        L(f"\tlevel.ea_sp_cnt[{n}] = {max(1, min(12, r.u(48) or 1))}")
        L(f"\tlevel.ea_sp_alive[{n}] = {max(1, min(12, r.u(50) or 1))}")      # 0.7.15: word 50 (min, max, alive-at-once sit at 48-50); word 55 was misread as it
        dl = lists(r, 73)
        dg = [x for k, v in dl if k == "g" for x in v]
        dm = next((v for k, v in dl if k == "m"), ["Activate"])
        L(f"\tlevel.ea_sp_dn[{n}] = {len(dg)}")
        for k, g in enumerate(dg, 1):
            L(f'\tlevel.ea_sp_d["{n}_{k}"] = {gid(g)}')
        L(f"\tlevel.ea_sp_dmn[{n}] = {len(dm)}")
        for k, mm in enumerate(dm, 1):
            L(f'\tlevel.ea_sp_dm["{n}_{k}"] = "{mm}"')
        # [0.7.35] when the death channel sends (code-decode agent, NPCSpawnPoint actor-gone handler 0xa1204): only if
        # "send on death" (word 45, b3a7d3aa) is set, on every Nth death of the point's men (N: word 55, 718aa23a),
        # once (deaths <= N) unless "repeat" (word 46, 98ac4b15). The counter-attack points send once, on their 4th death
        L(f"\tlevel.ea_sp_dsend[{n}] = {1 if (len(r.w) > 45 and r.u(45)) else 0}")
        L(f"\tlevel.ea_sp_drep[{n}] = {1 if (len(r.w) > 46 and r.u(46)) else 0}")
        L(f"\tlevel.ea_sp_dN[{n}] = {max(1, r.u(55) or 1) if len(r.w) > 55 else 1}")
        L(f"\tlevel.ea_sp_name[{n}] = {S(r.name)}")
        sp_ix[r.name] = n
        dp = sorted((((pp[0] - r.pos[0]) ** 2 + (pp[1] - r.pos[1]) ** 2) ** 0.5, pp, nm2, yy) for gg, pp, nm2, yy in dead_pts if r.group() and gg == r.group())
        if dp:
            dq = spot(X(dp[0][1])) or X(dp[0][1])
            L(f"\tlevel.ea_sp_dead[{n}] = 1")
            L(f"\tlevel.ea_sp_deadYaw[{n}] = {(dp[0][3] + 90) % 360:.0f}")      # [eapass] the rig's facing, as ea_ps_yaw
            L(f"\tlevel.ea_sp_deadAt[{n}] = ( {dq[0]:.0f} {dq[1]:.0f} {dq[2] + 24:.0f} )")
            log("  dead body %s at its pose point %s (%.1f m)" % (r.name, dp[0][2], dp[0][0]))
        ms = _re2.match(r"^(?:JA|BR|JP|AG|END|DR)_NPCSpawnPoint_(.+?)_(\d+)$", r.name)
        L(f"\tlevel.ea_sp_sq[{n}] = {S(ms.group(1) if ms else '')}")
    L(f"\tlevel.ea_sp_n = {n}")
    # ---- squad objectives: the positions a squad moves to (its _01 at once, later ones when their group fires) ----
    import re as _re
    n = 0
    _so_chain = []
    _so_sr = set()
    # [eafull r5, FIDELITY C324] a Panzer's squad orders its objectives by their own short names (<squad>_OBJ_<n>, word
    # 43), not by the record suffix: Panzer3's _04 is its OBJ_1 (by its placement: the SquadDefinition's first, word 17),
    # its _01 is OBJ_4 (the last, _03's next). Its numbers follow the own names; a tank point is never dropped
    _tank_sq = {tv.s(29) or "" for tv in db.of("TreadedVehicle")}
    for r in db.of("SquadObjective_New"):
        m = _re.match(r"^(?:JA|BR|JP|AG|END|DR)_SquadObjective_(.+?)_(\d+)$", r.name)
        if not m:
            continue
        _num = int(m.group(2))
        if m.group(1) in _tank_sq and len(r.w) > 43:
            _om = _re.match(r"^" + _re.escape(m.group(1)) + r"_OBJ_(\d+)$", r.s(43) or "")
            if _om:
                _num = int(_om.group(1))
        q = spot(X(r.pos))
        if q is None and m.group(1) in _tank_sq:
            q = X(r.pos)
        # 0.7.39: an objective whose own point is not standable (a wall foot, a prop) was DROPPED, and a squad whose first
        # objective went missing stood at its spawn for ever (the counter-attack squad SQ01_GermanCounterattck: its _01 by
        # the church, so the defence never ended - user 2026-11-16). The nearest standing spot within 4 m on a ring instead
        if q is None:
            _b = X(r.pos)
            for _rr in (24, 48, 96, 144, 192):
                for _a in range(0, 360, 30):
                    q = spot((_b[0] + _rr * math.cos(math.radians(_a)), _b[1] + _rr * math.sin(math.radians(_a)), _b[2]))
                    if q is not None:
                        break
                if q is not None:
                    log("  squad objective %s: its point is not standable, moved %du" % (r.name, _rr))
                    break
        if q is None:
            log("  squad objective %s dropped: no standing spot within 4 m" % r.name)
            continue
        n += 1
        g = r.u(49) if len(r.w) > 49 and eadb.is_group(r.u(49)) else None
        L(f'\tlevel.ea_so_sq[{n}] = {S(m.group(1))}')
        L(f"\tlevel.ea_so_num[{n}] = {_num}")
        L(f"\tlevel.ea_so_pos[{n}] = ( {q[0]:.0f} {q[1]:.0f} {q[2] + 24:.0f} )")
        L(f"\tlevel.ea_so_grp[{n}] = {gid(g) if g else chr(34) * 2}")
        # [eafull r4 2026-12-06, FIDELITY C317] the objective's leash (float f3dfd339, word 38, metres; <= 0 -> 6.0,
        # DEFAULT.XBE 0x24816 / 0x24800): the tactics keep his position within it of the objective (CoverPoint 0x2a57e:
        # outside it he relocates; 0x2949e: a candidate point past it is refused)
        _lr = r.f(38) if len(r.w) > 38 else 0.0
        L(f"\tlevel.ea_so_lr[{n}] = {(_lr if _lr and _lr > 0 else 6.0) * 48:.0f}")
        # [eafull r4, FIDELITY C318] own short name (98e4383e, word 43), next objective (79a07c5c, word 44) and
        # WaitTimer (0fd5d8d6, word 37, s): ObjectiveReached 0x1ccf0 activates the next one (0x1c5e0) at once, or
        # after WaitTimer seconds (0x14cc50 x 59.94 ticks -> WaitTimerExpired -> 0x1c910)
        _so_chain.append((n, r.s(43) if len(r.w) > 43 else "", r.s(44) if len(r.w) > 44 else "",
                          r.u(37) if len(r.w) > 37 else 0, r.f(16) or 3.0))
        # [eaanim 2026-12-02, decode audit gap 5] the objective's Tactics (word 23, a TacticsListType .xdd): the list its
        # squad fights by while the objective holds (Tactic_StayOnMMGOnly on the MG squads, Tactic_DeathFromAbove on the
        # tower, Tactic_AmbientICS on the scene squads ...); eapack writes the lists themselves (level.ea_tl)
        _tsv = r.s(23) if len(r.w) > 23 else ""
        if _tsv and _tsv.lower().endswith(".xdd") and "Tactic" in _tsv:
            L(f'\tlevel.ea_so_tl[{n}] = {S(base(_tsv))}')
        # [ea-scenes 2026-12-13] TargetGroup (baa082bc, schema +0x28 = record word 25's list, the second inline list): while
        # the objective holds, its squad attacks ONLY members of those groups (DEFAULT.XBE 0x1cc60: list +0x74 = include,
        # +0x78 = 4f637913 = exclude). Where every member is a smart object (1_11's two Target_InvisColl panels in the
        # graveyard) it is a scripted fire point: the woman's gun at JA_Target_SmartObject02, then 03
        _q = 48
        _own = r.u(_q) if len(r.w) > _q else 0
        _q += 1 + (_own or 0)
        _tn = r.u(_q) if len(r.w) > _q else 0
        if _tn and _tn < 8:
            _tg = [t for t in db.of("SmartObject") if t.group() in r.w[_q + 1:_q + 1 + _tn]]
            if len(_tg) == 1:
                _tp = X(_tg[0].pos)
                L(f"\tlevel.ea_so_tg[{n}] = ( {_tp[0]:.0f} {_tp[1]:.0f} {_tp[2]:.0f} )")
        # 0.7.38: on ObjectiveReached (a member inside the objective's sphere, radius w16 in m) the original sends every
        # message of w47 to the target list w27 (code-decode agent: DEFAULT.XBE 0x1ce30 -> 0x1ccf0). Here: the group run
        # just before the message run (the inline lists after the fixed words); 20 objectives on 1_11, e.g. the railgun
        # centre squad's fall-back points 02 / 03 send the cellar partisans (Partisans_ComeandHelp) their objective 2
        sl = lists(r, 46)
        mi = next((i for i, (k, _v) in enumerate(sl) if k == "m"), None)
        if mi and sl[mi - 1][0] == "g":
            tg, ms = sl[mi - 1][1], sl[mi][1]
            rad = r.f(16) or 3.0
            L(f"\tlevel.ea_so_sr[{n}] = {max(64.0, rad * 48):.0f}")
            _so_sr.add(n)
            L(f"\tlevel.ea_so_stn[{n}] = {len(tg)}")
            for k, x in enumerate(tg, 1):
                L(f'\tlevel.ea_so_st["{n}_{k}"] = {gid(x)}')
            L(f"\tlevel.ea_so_smn[{n}] = {len(ms)}")
            for k, x in enumerate(ms, 1):
                L(f'\tlevel.ea_so_sm["{n}_{k}"] = "{x}"')
    _so_own = {own: k for k, own, _nx, _w, _r in _so_chain if own}
    for k, own, nx, wt, rad in _so_chain:
        if not nx or nx not in _so_own:
            continue
        L(f"\tlevel.ea_so_nx[{k}] = {_so_own[nx]}")
        L(f"\tlevel.ea_so_nw[{k}] = {wt}")
        if k not in _so_sr:
            L(f"\tlevel.ea_so_sr[{k}] = {max(64.0, rad * 48):.0f}")
    # [eafull r5, FIDELITY C324] each squad's first objective: the SquadDefinition's own-name reference (word 17). Five
    # squads differ from "lowest-numbered with no group": Panzer3 (_04), DestroyBridgeEncounter1 (_02), Protect_Tank (the
    # record Haystack_Germans_03), DeadBodyPrefab02 / 03 (DeadBodyPrefab01_02 / _03)
    for r in db.of("SquadDefinition"):
        _sm = _re.match(r"^(?:JA|BR|JP|AG|END|DR)_SquadDefinition_(.+)$", r.name)
        _f = r.s(17) if len(r.w) > 17 else ""
        if _sm and _f in _so_own:
            L(f'\tlevel.ea_sd_first[{S(_sm.group(1))}] = {_so_own[_f]}')
    L(f"\tlevel.ea_so_n = {n}")
    # 0.7.44: the disc characters carry eajaw_rest (eachar, 10b7117d): the map ends a jaw line with `say eajaw_rest`
    L("\tlevel.ea_jawRest = 1")
    # ---- ICS points (0.7.16): flag word 15 set, an actor group in list B and a slot-1 send list. Words from 47:
    # three head lists (A listen, B actors, C), seven target lists, seven message lists; an empty list is one 0.
    # Only slot 1 is relayed (the one the original-game trace shows firing); the other slots' events are not decoded.
    n = 0
    for r in db.of("ICSPoint"):
        w = r.w
        if len(w) < 60 or w[15] != 1:
            continue
        i, icl = 47, []
        while i < len(w) and len(icl) < 17:
            c = w[i]
            if c > 16 or i + c >= len(w) + 0 and c:
                break
            icl.append(list(w[i + 1:i + 1 + c]))
            i += c + 1
        if len(icl) < 11:
            continue
        b_, t_, m_ = icl[1], icl[3], icl[10]
        act = [x for x in m_ if eadb.MSG.get(x) == "Activate"]
        if not b_ or not t_ or not act or not all(eadb.is_group(x) for x in b_ + t_):
            continue
        n += 1
        q = X(r.pos)
        L(f"\tlevel.ea_ic_name[{n}] = {S(r.name)}")
        L(f"\tlevel.ea_ic_pos[{n}] = ( {q[0]:.0f} {q[1]:.0f} {q[2]:.0f} )")
        L(f"\tlevel.ea_ic_b[{n}] = {gid(b_[0])}")
        L(f"\tlevel.ea_ic_tn[{n}] = {len(t_)}")
        for k, g in enumerate(t_, 1):
            L(f'\tlevel.ea_ic_t["{n}_{k}"] = {gid(g)}')
    L(f"\tlevel.ea_ic_n = {n}")
    ic_names = {m_.group(1) for m_ in (_re.match(r'\tlevel\.ea_ic_name\[\d+\] = "(.*)"', x) for x in lines) if m_}
    # [ea-scenes 2026-12-13] the ICS state machine (DEFAULT.XBE 0x2ff838 active / 0x2ff940 inactive) read in full: w27
    # StartActive, w28 OneShot, w29 Loop, w30 hold IDLE until Play; A (list 1) Activate / Deactivate / Play the point, a
    # bound actor (ev 9cd82900) sends slot 1, his release slot 2 - both only while the point is active. The block above
    # took w15 for a relay flag: it is HeadTurn, so only 3 of 12 slot-1 lists went out (the others: FIDELITY ea-scenes).
    # ea_icsSt = 1 tells the map this pak carries ea_ps_sa / os / lp / hi, ea_sc_sa / hi and slot 1 in ea_isl_*
    L("\tlevel.ea_icsSt = 1")
    # ---- 0.7.32 (EA) ICS send slots 2-7 (sweep 2026-11-15: only slot 1 was relayed). Every ICS point, any flag:
    # slot k's targets (list 3+k-1) and every message (list 10+k-1). [trigrec5, EA XBE] ICSPoint's handler table
    # (0x2ff838.., state 0x2ff928) maps one incoming event per slot to 0x1d620(messages, targets, scalar): slot 1 = ev
    # 9cd82900 (0x1d770: stores the bound actor at +0x58), slot 2 = ev 480947d2 (0x1d7c0: clears the actor and the busy
    # byte +0x44, then Disables itself when +0x40 is set = RELEASED), slots 3-7 = ev e8869a14 / 718fcbae / 0688fb38 /
    # 98ec6e9b / efeb5e0d (the rig's RigEvent01..05; 1_11's one: e8869a14 in KickOpenGate). Field schema in the level
    # stream (1_11 0xfa87d0): slot k messages t6 +0x64+4(k-1), targets t6 +0x14+4(k-1), scalar t7 +0x48+4(k-1) (unread).
    n = 0
    for r in db.of("ICSPoint"):
        w = r.w
        if len(w) < 60:
            continue
        i, icl = 47, []
        while i < len(w) and len(icl) < 17:
            c = w[i]
            if c > 16 or i + c >= len(w) + 0 and c:
                break
            icl.append(list(w[i + 1:i + 1 + c]))
            i += c + 1
        if len(icl) < 17:
            continue
        sl = []
        for k in range(0, 7):
            if k == 0 and r.name in ic_names:
                continue            # relayed by ea_ic_* (the scene holds its squad orders back until it ends)
            tg = [x for x in icl[3 + k] if eadb.is_group(x)]
            # [trigrec5 2026-11-30] every message of the slot (was Activate / Deactivate only): OpenGate s2 also sends
            # Disable + h7cbb21c1, GermanDemoBridge_01 s2 StartTimer; the map's ea_send acts on the ones it knows
            ms = [eadb.MSG.get(x) or eadb.NAMES.get(x) or "h%08x" % x for x in icl[10 + k] if x]
            if tg and ms:
                sl.append((k + 1, tg, ms))
        if not sl:
            continue
        n += 1
        L(f"\tlevel.ea_isl_name[{n}] = {S(r.name)}")
        L(f"\tlevel.ea_isl_c[{n}] = {len(sl)}")
        for j, (k, tg, ms) in enumerate(sl, 1):
            L(f'\tlevel.ea_isl_k["{n}_{j}"] = {k}')
            L(f'\tlevel.ea_isl_tn["{n}_{j}"] = {len(tg)}')
            for x, g in enumerate(tg, 1):
                L(f'\tlevel.ea_isl_t["{n}_{j}_{x}"] = {gid(g)}')
            L(f'\tlevel.ea_isl_mn["{n}_{j}"] = {len(ms)}')
            for x, m in enumerate(ms, 1):
                L(f'\tlevel.ea_isl_m["{n}_{j}_{x}"] = {S(m)}')
    L(f"\tlevel.ea_isl_n = {n}")
    # ---- 0.7.20 loudspeaker points: the level's SoundDefTriggers named GERMANPA (their own sound defs are not
    # decoded). A PA announcement plays from these, not on every player. Word 23 = 1 reads as starts-on.
    n = 0
    pa_events = []
    ga_snd = []         # [sndround8c] gag PlaySound steps that name a sound event, not a speech cue (eapack.sounddefs)
    for r in db.of("SoundDefTrigger"):
        if "GERMANPA" not in r.name.upper():
            continue
        n += 1
        q = X(r.pos)
        gr = [x for x in r.w[30:] if eadb.is_group(x)]      # word 32 (word 22 is an offset that can look like one)
        L(f"\tlevel.ea_pa_name[{n}] = {S(r.name)}")
        L(f"\tlevel.ea_pa_pos[{n}] = ( {q[0]:.0f} {q[1]:.0f} {q[2]:.0f} )")
        L(f"\tlevel.ea_pa_grp[{n}] = {gid(gr[0]) if gr else chr(34) * 2}")
        L(f"\tlevel.ea_pa_on[{n}] = {1 if len(r.w) > 23 and r.w[23] == 1 else 0}")
        pa_ev = "#%08x" % r.w[30] if len(r.w) > 30 else ""
        L(f"\tlevel.ea_pa_ev[{n}] = {S(pa_ev)}")
        if pa_ev:
            pa_events.append(pa_ev)
    L(f"\tlevel.ea_pa_n = {n}")
    # ---- 0.7.20 scripted character scenes (ICS): the rig's cue events. Each ICS point names its rig (string 16);
    # the rig's animation (<rig>.aso) is preceded in the level file by 12-byte events: u16 frame, u16 0xcaf0,
    # u32 CRC32 of the cue name, u32 0. Frames are at 30 a second (cue spacing equals the voice lengths).
    # Emitted for every ICS point with a listen group (list A) and an actor group (list B) whose rig has voice
    # cues; the skeleton animation itself is not decoded (the script plays the lines from the actor, stock pose).
    import struct as _st
    raw = getattr(db, "raw", None) or b""
    n = 0
    for r in db.of("ICSPoint"):
        w = r.w
        rig = ""
        for _i, sv in r.strings():
            if sv.endswith(".xdd"):
                rig = sv.split("/")[-1][:-4]
        if not rig or len(w) < 60:
            continue
        i, icl = 47, []
        while i < len(w) and len(icl) < 3:
            c = w[i]
            if c > 16:
                break
            icl.append(list(w[i + 1:i + 1 + c]))
            i += c + 1
        # 0.7.22: a point with a listen group but an empty actor list (Checkpoint_02 GuardStopsPlayer, "Halt") takes
        # the group of the NPC spawn point standing on it (within 4 m): inferred, the record names no actor
        sc_how = "actor list"
        sc_sp = 0
        if len(icl) >= 2 and icl[0] and not icl[1] and all(eadb.is_group(x) for x in icl[0]):
            near = []
            for sp in db.of("NPCSpawnPoint"):
                d = ((sp.pos[0] - r.pos[0]) ** 2 + (sp.pos[1] - r.pos[1]) ** 2) ** 0.5
                if d <= 4.0 and sp.name in sp_ix:
                    near.append((d, sp.name))
            if near:
                near.sort()
                sc_sp = sp_ix[near[0][1]]
                icl[1] = [0x7fffffff]
                sc_how = "spawn point %s %.1f m from the point (inferred)" % (near[0][1], near[0][0])
        if len(icl) < 2 or not icl[0] or not icl[1] or not all(eadb.is_group(x) for x in icl[0] + (icl[1] if not sc_sp else [])):
            continue
        at = raw.find((rig + ".aso").encode())
        evs = []
        if at > 0:
            o = at - 12
            lo = max(0, at - 1200)
            while o >= lo:
                fr, tag, crc, z = _st.unpack_from("<HHII", raw, o)
                if tag == 0xcaf0 and z == 0 and crc in cue and cue[crc] in text:
                    evs.append((fr, cue[crc]))
                o -= 2
        evs = sorted(set(evs))
        if not evs:
            continue
        n += 1
        q = X(r.pos)
        L(f"\tlevel.ea_sc_name[{n}] = {S(r.name)}")
        L(f"\tlevel.ea_sc_rig[{n}] = {S(rig)}")
        L(f"\tlevel.ea_sc_pos[{n}] = ( {q[0]:.0f} {q[1]:.0f} {q[2]:.0f} )")
        L(f"\tlevel.ea_sc_yaw[{n}] = {(r.yaw + 90) % 360:.0f}")
        L(f"\tlevel.ea_sc_a[{n}] = {gid(icl[0][0])}")
        if r.cls == "ICSPoint":       # [ea-scenes] StartActive, OneShot, Loop, hold IDLE until Play
            for _f, _k in (("sa", 27), ("os", 28), ("lp", 29), ("hi", 30)):
                L(f"\tlevel.ea_sc_{_f}[{n}] = {1 if r.u(_k) == 1 else 0}")
        # 0.7.42: the ICSPoint's HeadTurn (record w15, CRC 0x48980d64): the emulator shows the leader's head tracking the
        # player through his plan scene, the body on the point's yaw (ref_xemu anim/poses/leader_facing, 2026-11-17)
        if r.cls == "ICSPoint" and len(r.w) > 15 and r.u(15) == 1:
            L(f"\tlevel.ea_sc_head[{n}] = 1")
        if sc_sp:
            # the actor by his spawn point (a point with no group of its own): the script matches ea_sc_sp
            L(f'\tlevel.ea_sc_b[{n}] = "sp{sc_sp}"')
            L(f"\tlevel.ea_sc_sp[{n}] = {sc_sp}")
        else:
            L(f"\tlevel.ea_sc_b[{n}] = {gid(icl[1][0])}")
        L(f"\tlevel.ea_sc_cn[{n}] = {len(evs)}")
        for k, (fr, c) in enumerate(evs, 1):
            said.add(c)
            L(f'\tlevel.ea_sc_cue["{n}_{k}"] = {S(c)}')
            L(f'\tlevel.ea_sc_t["{n}_{k}"] = {fr / 30.0:.2f}')
        log("  ICS scene %s (%s, actor: %s): %s" % (r.name, rig, sc_how, ", ".join("%s@%.2f" % (c, fr / 30.0) for fr, c in evs)))
    L(f"\tlevel.ea_sc_n = {n}")
    # ---- 0.7.22 pose-only ICS points (no voice cue in the rig): the scene's actor stands on the point facing the
    # record's way and holds there until his squad is given its next order (the rig animation is not decoded: stock
    # pose). Actor = the point's actor group (list B), or the spawn point standing on it when the list is empty.
    # Dead poses are the corpses above; scenes with voice cues are emitted as scenes.
    sc_names = set()
    for ln in lines:
        mm = _re.match(r'\tlevel\.ea_sc_name\[\d+\] = "(.*)"', ln)
        if mm:
            sc_names.add(mm.group(1))
    n = 0
    # a point whose record names no actor takes the squad whose first objective stands on it (within 1 m): the
    # level binds the graveyard wall vaults, the church window jumps and the tower rig point that way
    first_at = []
    for o in db.of("SquadObjective_New"):
        mo = _re.match(r"^(?:JA|BR|JP|AG|END|DR)_SquadObjective_(.+?)_01$", o.name)
        if mo:
            first_at.append((o.pos, mo.group(1)))
    for r in list(db.of("ICSPoint")) + [x for x in db.recs if x.cls == "CreativeRigPoint"]:
        rig = ""
        for _i, sv in r.strings():
            if sv.endswith(".xdd"):
                rig = sv.replace(chr(92), "/").split("/")[-1][:-4]
        if not rig or "DeadPose" in rig or r.name in sc_names:
            continue
        if r.cls == "CreativeRigPoint":
            icl = [[], []]
        elif len(r.w) < 60:
            continue
        if r.cls == "ICSPoint":
            w, i, icl = r.w, 47, []
            while i < len(w) and len(icl) < 3:
                c = w[i]
                if c > 16:
                    break
                icl.append(list(w[i + 1:i + 1 + c]))
                i += c + 1
        if len(icl) < 2:
            continue
        b_groups = [x for x in icl[1] if eadb.is_group(x)]
        ps_sp = 0
        ps_sq = ""
        if not b_groups and not [x for x in icl[0] if eadb.is_group(x)]:
            fa = sorted((((op[0] - r.pos[0]) ** 2 + (op[1] - r.pos[1]) ** 2) ** 0.5, sq) for op, sq in first_at)
            if not fa or fa[0][0] > 1.0:
                continue
            ps_sq = fa[0][1]
        elif not b_groups:
            near = sorted((((sp.pos[0] - r.pos[0]) ** 2 + (sp.pos[1] - r.pos[1]) ** 2) ** 0.5, sp.name)
                          for sp in db.of("NPCSpawnPoint") if sp.name in sp_ix)
            near = [x for x in near if x[0] <= 4.0]
            if not near:
                continue
            ps_sp = sp_ix[near[0][1]]
        n += 1
        q = spot(X(r.pos)) or X(r.pos)
        L(f"\tlevel.ea_ps_name[{n}] = {S(r.name)}")
        L(f"\tlevel.ea_ps_rig[{n}] = {S(rig)}")
        L(f"\tlevel.ea_ps_pos[{n}] = ( {q[0]:.0f} {q[1]:.0f} {q[2] + 24:.0f} )")
        L(f"\tlevel.ea_ps_yaw[{n}] = {(r.yaw + 90) % 360:.0f}")
        L(f"\tlevel.ea_ps_b[{n}] = {gid(b_groups[0]) if b_groups else chr(34) * 2}")
        a_groups = [x for x in icl[0] if eadb.is_group(x)]
        L(f"\tlevel.ea_ps_a[{n}] = {gid(a_groups[0]) if a_groups else chr(34) * 2}")
        if r.cls == "ICSPoint":       # [ea-scenes] StartActive, OneShot, Loop, hold IDLE until Play
            for _f, _k in (("sa", 27), ("os", 28), ("lp", 29), ("hi", 30)):
                L(f"\tlevel.ea_ps_{_f}[{n}] = {1 if r.u(_k) == 1 else 0}")
        if len(b_groups) > 1:
            L(f"\tlevel.ea_ps_b2[{n}] = {gid(b_groups[1])}")
        L(f"\tlevel.ea_ps_sp[{n}] = {ps_sp}")
        L(f"\tlevel.ea_ps_sq[{n}] = {S(ps_sq)}")
        L(f"\tlevel.ea_ps_fall[{n}] = {1 if 'DeathFromAbove' in rig else 0}")
        log("  ICS pose %s (%s): actor %s" % (r.name, rig, ("group %x" % b_groups[0]) if b_groups else
            ("squad %s (its first objective on the point)" % ps_sq) if ps_sq else ("spawn point %d (inferred)" % ps_sp)))
    L(f"\tlevel.ea_ps_n = {n}")
    # ---- logic objects ----
    music_events = set()
    dlg_targets = set()         # [ea-scenes] groups a SoundDialogueTrigger sends Activate to (its list 5)
    for r in db.of("SoundDialogueTrigger"):
        _i, _l = 37, []
        while _i < len(r.w) and len(_l) < 5 and r.w[_i] <= 8:
            _l.append(list(r.w[_i + 1:_i + 1 + r.w[_i]]))
            _i += r.w[_i] + 1
        dlg_targets |= {x for x in (_l[4] if len(_l) > 4 else []) if eadb.is_group(x)}
    n = 0
    for r in db.recs:
        if r.cls not in TRIGGERS + ("Dispatcher", "Counter", "BasicTimer", "DemoCharge", "SoundMusicTrigger"):
            continue
        listen, targets, send, fire, gag, cnt, dur, lmsg = [], [], [], "enter", "", 0, 0, ""
        start_on = None
        mus = None

        def G(ls):
            return [x for k, v in ls if k == "g" for x in v]

        def Ms(ls):
            return [v for k, v in ls if k == "m"]
        if r.cls == "SoundMusicTrigger":
            # field 32 = the music event, 30 = its volume, 35 = 1: started by its group (36) instead of a volume
            mus = r.u(32)
            if r.u(35) == 1 and eadb.is_group(r.u(36) or 0):
                listen, fire = [r.u(36)], "activate"
            music_events.add(mus)
        elif r.cls in TRIGGERS:
            m = marker(r)
            ls = lists(r, (m or 26) + 1)
            gl = [v for k, v in ls if k == "g"]
            ml = Ms(ls)
            if r.cls == "GagTrigger":
                gag = r.s(26) or ""
                listen = G(ls)
                # [ea-scenes] w22 = 2 is a volume, 4 a trigger fired by its group's Activate. A volume with a group
                # (GagTrigger07, the house corner; BR_Dispatcher_Deactivate_HouseGAG switches it off) is still entered
                fire = "activate" if listen and r.u(22) != 2 else "enter"
                start_on = 1 if fire == "enter" and listen else None
            elif r.cls == "GagDialogueTrigger":
                gag = next((t for _k, t in r.strings()
                            if t in {a.s(16) for a in db.recs if a.cls.startswith("Action_")}), "")
                listen = G(ls)
                fire = "activate" if listen else "enter"
            elif r.cls == "SoundDialogueTrigger" and len(r.w) > 40:
                # [ea-scenes] the record's own lists from word 37, each with its count: 1 the trigger's own group
                # (Activate arms it, Deactivate switches it off), 2 and 3 actors, 4, 5 the targets, 6, then the messages.
                # w29 = StartActive. Checked on all 11 of the level: the six with w29 = 0 each have a sender of Activate
                # to list 1 (dispatchers 389 / 637, tank 284 + objective 286, gag Russian_Leader_Dialog, the squad
                # g291141's group, MMG point 207 when the partisan woman mans it); the five with 1 have no list 1 or
                # only a switch-off (dispatcher 572 -> 393). The old reading took a lone list 1 for the targets and
                # the actor lists for targets too
                dl, _i = [], 37
                while _i < len(r.w) and len(dl) < 7 and r.w[_i] <= 8:
                    dl.append(list(r.w[_i + 1:_i + 1 + r.w[_i]]))
                    _i += r.w[_i] + 1
                dl += [[]] * (7 - len(dl))
                listen = [x for x in dl[0] if eadb.is_group(x)]
                targets = [x for x in dl[4] if eadb.is_group(x)]
                ml = [[eadb.MSG.get(x) or eadb.NAMES.get(x) or "h%08x" % x for x in dl[6] if x]] if dl[6] else []
                start_on = 1 if r.u(29) == 1 else 0
            elif r.cls in ("CSATrigger", "DirectDamageTrigger"):
                ls = lists(r, 22)
                targets, ml = G(ls), Ms(ls)
                fire = "use" if r.cls == "CSATrigger" else "damage"
            else:
                targets = gl[0] if gl else []
            send = ml[0] if ml else []
        elif r.cls == "Dispatcher":
            # listen groups, targets, the message it listens for, the messages it sends
            ls = lists(r, 21)
            gl, ml = [v for k, v in ls if k == "g"], Ms(ls)
            listen = gl[0] if gl else []
            targets = [x for v in gl[1:] for x in v]
            if len(ml) >= 2:
                lmsg, send = ml[0][0] if ml[0] else "", ml[1]
            elif ml:
                send = ml[0]
            fire = "activate"
        elif r.cls == "Counter":
            # counts the increments on its first listen group; at the count it sends to its targets
            cnt = r.u(19) or 1
            ls = lists(r, 22)
            gl = [v for k, v in ls if k == "g"]
            listen = gl[0][:1] if gl else []
            targets = [x for v in gl[1:] for x in v]
            ml = Ms(ls)
            send = ml[0] if ml else ["Activate"]
            fire = "count"
        elif r.cls == "BasicTimer":
            dur = r.u(20) or 1
            ls = lists(r, 23)
            gl = [v for k, v in ls if k == "g"]
            listen = gl[0] if gl else []
            targets = [x for v in gl[1:] for x in v]
            ml = Ms(ls)
            send = ml[0] if ml else ["Activate"]
            fire = "activate"
        elif r.cls == "DemoCharge":
            ls = lists(r, 43)
            targets = G(ls)
            ml = Ms(ls)
            send = ml[0] if ml else ["Activate"]
            fire = "use"
            # [0.7.34] StartActive (word 34 = the class schema's +0x4c, the code-decode agent's property names): a charge
            # the original starts inactive listens on its first group list and is set only once that group is activated
            # (1_11: the comm tower's two, by the graveyard spawn trigger / the leader's ammo-dump line)
            gl_ = [v for k, v in ls if k == "g"]
            if len(r.w) > 34 and r.u(34) == 0 and len(gl_) >= 2:
                listen = gl_[0]
                targets = [x for v in gl_[1:] for x in v]
        if not (targets or listen or gag or mus is not None or (r.cls == "SoundDialogueTrigger" and say_of(r))):
            continue
        n += 1
        q = X(r.pos)
        if r.cls in TRIGGERS + ("DemoCharge", "SoundMusicTrigger") and r.pos != (0.0, 0.0, 0.0):
            gq = ground(q)
            # records at z 0 (several music and gag triggers) sit far above the floor: look further down
            for dz in range(150, 1500, 150):
                if gq:
                    break
                gq = ground((q[0], q[1], q[2] - dz))
            if gq:
                q = gq
        L(f'\tlevel.ea_lo_cls[{n}] = "{r.cls}"')
        L(f"\tlevel.ea_lo_name[{n}] = {S(r.name)}")
        L(f"\tlevel.ea_trig_pos[{n}] = {P(q)}")
        if r.cls in ("DemoCharge", "CSATrigger"):
            # 0.7.6: where the original holds the charge / plunger (the record's own height, not the floor under
            # it): the marker the player looks for goes here
            L(f"\tlevel.ea_lo_opos[{n}] = {P(X(r.pos))}")
        if r.cls == "DemoCharge" and len(r.w) > 42:
            # [standins round 6] the charge's own sounds (Audio.ubr events, eapack.sounddefs decodes them): word 40 =
            # the plant (scr.abk #351), 41 = the fuse tick (#340), 42 = its blast (only the comm-tower / ammo-dump
            # charges have one: scr.abk #82-#85, #146-#148; the railgun's three count up to the gun's own blast package)
            for k, nm in ((40, "plant"), (41, "tick"), (42, "blast")):
                if r.u(k):
                    L(f'\tlevel.ea_lo_snd["{n}_{nm}"] = "{r.u(k):08x}"')
        L(f"\tlevel.ea_lo_yaw[{n}] = {r.yaw:.0f}")
        if r.cls in TRIGGERS + ("DemoCharge", "SoundMusicTrigger"):
            k, rad, hx, hy, hz = shape(r, X)
            if r.cls == "DemoCharge":
                k, rad = 1, 96.0
            L(f"\tlevel.ea_lo_shape[{n}] = {k}")
            L(f"\tlevel.ea_lo_r[{n}] = {rad:.0f}")
            L(f"\tlevel.ea_lo_hx[{n}] = {hx:.0f}")
            L(f"\tlevel.ea_lo_hy[{n}] = {hy:.0f}")
            L(f"\tlevel.ea_lo_hz[{n}] = {hz:.0f}")
        L(f'\tlevel.ea_lo_fire[{n}] = "{fire}"')
        L(f"\tlevel.ea_lo_gag[{n}] = {S(gag)}")
        if r.cls == "GagTrigger" and r.u(24) == 1:     # once flag (0 only on the leader's go-back gag)
            L(f"\tlevel.ea_lo_once[{n}] = 1")
        # 0.7.24: a BasicTrigger with word 25 = 0 starts switched off (5 on 1_11, none of them in any group, so
        # nothing switches them on): the cellar trigger BR_BasicTrigger_22 fired the leader's go-back line before his
        # plan speech; the original plays it only from the speech's own timer
        if r.cls == "BasicTrigger" and len(r.w) > 25 and r.u(25) == 0:
            L(f"\tlevel.ea_lo_dis[{n}] = 1")
            # [ea-scenes] its group list is its own group as well (the four AG_BLUMAN triggers are switched off through
            # theirs): BR_BasicTrigger_22 (the leader's go-back line) is armed by the "Honoured" line's Activate
            # (SoundDialogueTrigger 638, target g2e1508), never by a timer. The others' only senders are themselves and a
            # mission objective the map does not send from: they stay as they were
            if set(targets) & dlg_targets:
                listen = [x for x in targets if x in dlg_targets]
        if start_on is not None and listen:
            L(f"\tlevel.ea_lo_sa[{n}] = {start_on}")
        # [eafull r4 2026-12-06, FIDELITY C319] OneShot (6672b460, word 26): the BasicTrigger state table 0x308598
        # leaves SentMessages for PermanentlyDeactivatedState only when OneShot (guard 0x870f0); else (0x87110) back to
        # ActiveState, where the next entry (event 47) sends again
        if r.cls == "BasicTrigger" and len(r.w) > 26 and r.u(26) == 0:
            L(f"\tlevel.ea_lo_rearm[{n}] = 1")
        if r.cls == "DemoCharge" and len(r.w) > 34 and r.u(34) == 0:
            L(f"\tlevel.ea_lo_dis[{n}] = 1")
        # 0.7.37: a SoundDialogueTrigger's line comes from the first actor of its Team (w22; 3 = by TargetFilter) inside
        # its own volume, and with HeadTurn (w23) the speaker's head is aimed at the player's position as the line
        # starts - never his body (code-decode agent, DEFAULT.XBE 0x14a930 / 0x14a4f0; 1_11: recs 165, 395, 638)
        if r.cls == "SoundDialogueTrigger" and len(r.w) > 23:
            L(f"\tlevel.ea_lo_team[{n}] = {r.u(22)}")
            if r.u(23) == 1:
                L(f"\tlevel.ea_lo_head[{n}] = 1")
        send = send or ["Activate"]
        L(f"\tlevel.ea_lo_sn[{n}] = {len(send)}")
        for k, mm in enumerate(send, 1):
            L(f'\tlevel.ea_lo_s["{n}_{k}"] = "{mm}"')
        L(f'\tlevel.ea_lo_send[{n}] = "{send[0]}"')
        L(f'\tlevel.ea_lo_lmsg[{n}] = "{lmsg}"')
        L(f"\tlevel.ea_lo_cnt[{n}] = {cnt}")
        L(f"\tlevel.ea_lo_dur[{n}] = {dur}")
        if mus is not None:
            L(f"\tlevel.ea_lo_mus[{n}] = {mus}")
        L(f"\tlevel.ea_lo_ln[{n}] = {len(listen)}")
        for k, g in enumerate(listen, 1):
            L(f'\tlevel.ea_lo_l["{n}_{k}"] = {gid(g)}')
        L(f"\tlevel.ea_lo_tn[{n}] = {len(targets)}")
        for k, g in enumerate(targets, 1):
            L(f'\tlevel.ea_lo_t["{n}_{k}"] = {gid(g)}')
        s = say_of(r)
        if s:
            L(f"\tlevel.ea_lo_say[{n}] = {S(s)}")
    L(f"\tlevel.ea_lo_n = {n}")
    # ---- gags (every Action_* list a trigger or another gag names) ----
    want = set()
    for r in db.recs:
        if r.cls in ("GagTrigger", "GagDialogueTrigger"):
            for _k, t in r.strings():
                want.add(t)
    acts = {}
    for r in db.recs:
        if r.cls.startswith("Action_") and r.s(16):
            acts.setdefault(r.s(16), []).append(r)
    for g in list(acts):
        for a in acts[g]:
            if a.cls == "Action_GoToScriptedGag" and a.s(17):
                want.add(a.s(17))
    # a gag no trigger names (run by a scripted-animation point we do not port) chains after the gag that
    # ACTIVATES the group its first message DEACTIVATES (the partisan leader's speech -> his go-back timer)
    def first_msg(seq):
        for a in seq:
            if a.cls == "Action_Message":
                gl = lists(a, 17)
                return [x for k, v in gl if k == "g" for x in v], (a.messages() or ["Activate"])[0]
        return [], None
    after = {}
    for g in sorted(acts):
        if g in want:
            continue
        seq = sorted(acts[g], key=lambda a: a.u(15) or 0)
        gs, m = first_msg(seq)
        if m != "Deactivate" or not gs:
            continue
        for h in sorted(want):
            if h not in acts or h in after:
                continue
            for a in acts[h]:
                if a.cls == "Action_Message" and (a.messages() or ["Activate"])[0] == "Activate":
                    hg = [x for k, v in lists(a, 17) if k == "g" for x in v]
                    if set(gs) & set(hg):
                        after[h] = g
                        break
    # [ea-scenes 2026-12-13] not chained any more: no record, gag or rig of the level names these gags, so the original
    # never runs them. The one case (BAR_PartisanLeader_GoBackTimer after the plan speech's gag) opened the cellar
    # door, completed "Partisan Fighters Located" and armed the go-back line while the leader had just begun his 22 s
    # speech; the disc does all three from his release (PLE_03 slot 2 -> dispatchers 478 / 630 / 637)
    for h, g in sorted(after.items()):
        log("  gag %s: named by nothing on the disc, not run (was chained after %s)" % (g, h))
    ng = 0
    for g in sorted(acts):
        if g not in want:
            continue
        ng += 1
        seq = sorted(acts[g], key=lambda a: a.u(15) or 0)
        L(f'\tlevel.ea_ga_n[{S(g)}] = {len(seq)}')
        for k, a in enumerate(seq, 1):
            key = '"%s_%d"' % (S(g)[1:-1], k)
            act = a.cls[7:]
            L(f'\tlevel.ea_ga_act[{key}] = "{act}"')
            if act == "Wait":
                L(f"\tlevel.ea_ga_time[{key}] = {a.u(17) if (a.u(17) or 0) < 600 else round(a.f(17), 2)}")
            elif act in ("Message", "WaitForMessage"):
                gl = lists(a, 17)
                ts = [x for k, v in gl if k == "g" for x in v] or [x for x in a.w[17:] if eadb.is_group(x)]
                gm = next((v for k, v in gl if k == "m"), None)
                if gm:
                    L(f'\tlevel.ea_ga_msg2[{key}] = "{gm[-1]}"')
                    L(f"\tlevel.ea_ga_mn[{key}] = {len(gm)}")
                    for j, x in enumerate(gm, 1):
                        L(f'\tlevel.ea_ga_m["{S(g)[1:-1]}_{k}_{j}"] = "{x}"')
                L(f"\tlevel.ea_ga_tn[{key}] = {len(ts)}")
                for j, x in enumerate(ts, 1):
                    L(f'\tlevel.ea_ga_t["{S(g)[1:-1]}_{k}_{j}"] = {gid(x)}')
                L(f'\tlevel.ea_ga_msg[{key}] = "{(a.messages() or ["Activate"])[0]}"')
            elif act == "PlaySound":
                s = say_of(a)
                # [flrest102 2026-12-05, EA FIDELITY C183] the radio flag: the class schema (1_11 level stream 0xfaab18:
                # 962c25ef str +0x10, alias e16c6b94 +0x14, 15f9dacf bool +0x08, 6ccc854d bool +0x0c, from word 15 + 2)
                # puts 6ccc854d in word 18; DEFAULT.XBE 0x3e300 (Action_PlaySound's execute) reads it at +0x14 and, set,
                # plays the line on the radio bus with the Radio_On chirp (alias 7f9000cf = none: no line, no chirp).
                # 1_11: 8 of 30 steps (the partisan leader's RUPRL lines over the radio, StaticCam's FoughtValiantly)
                if len(a.w) > 20 and a.u(18) == 1 and a.u(20) != 0x7f9000cf and os.environ.get("EA_RADIO_ON", "1") != "0":
                    L(f"\tlevel.ea_ga_radio[{key}] = 1")
                if s:
                    L(f"\tlevel.ea_ga_say[{key}] = {S(s)}")
                    if g.endswith("_PA") and "_GENPC" in s:
                        L(f"\tlevel.ea_pa_cue[{S(s)}] = 1")
                elif len(a.w) > 20 and a.u(20):
                    # [sndround8c] no speech cue: word 20 is the sound event itself (1_11 MD_Explosion_0: 9adc450a, the
                    # str.ast blast the gag "Explosion" plays before its message) -> level.ea_ga_snd, decoded by
                    # eapack.sounddefs as a sound definition (level.ea_sd_alias)
                    L(f'\tlevel.ea_ga_snd[{key}] = "%08x"' % a.u(20))
                    ga_snd.append("%08x" % a.u(20))
            elif act == "Fade":
                L(f"\tlevel.ea_ga_time[{key}] = {a.u(17) or 0}")       # 0 = out, 1 = in
                if len(a.w) > 22:       # [ea-scenes] its seconds (float, word 22: 0 / 4.0 / 1.5 / 1.5 on 1_11)
                    L(f"\tlevel.ea_ga_dur[{key}] = {round(a.f(22) or 0.0, 2)}")
            elif act == "EndTheLevel":
                # [ea-scenes] word 18 (ab11f11e, capped at 60 s; DEFAULT.XBE 0x3ea90 / 0x3eb70): the seconds the result
                # text stays up while the screen fades to black; the level is over when they have run
                if len(a.w) > 18:
                    L(f"\tlevel.ea_ga_dur[{key}] = {round(min(a.f(18) or 0.0, 60.0), 2)}")
            elif act == "StaticCamera":
                # [ea-scenes] word 17 = the CameraID of the CameraAttachNode (word 16) every player's view goes to (0x3fc20
                # -> 0x156b40); the node's two angles (words 17 / 18) have no reader in the executable
                for c in db.of("CameraAttachNode"):
                    if a.u(17) and c.u(16) == a.u(17):
                        q = X(c.pos)
                        L(f"\tlevel.ea_ga_cam[{key}] = ( {q[0]:.0f} {q[1]:.0f} {q[2]:.0f} )")
                        L(f"\tlevel.ea_ga_camyaw[{key}] = {(c.yaw + 90) % 360:.0f}")
            elif act == "GoToScriptedGag":
                L(f"\tlevel.ea_ga_to[{key}] = {S(a.s(17))}")
            elif act == "CameraShake":
                L(f"\tlevel.ea_ga_time[{key}] = {round(a.f(18) or 0.5, 2)}")
            elif act == "ChangeGPSBehavior":
                # [0.7.32] the squad it hands from its scripted objectives to squad AI (word 18: the squad name; the
                # record has no other parameter - a 3x4 identity transform and the action order)
                sq = a.s(18) or ([t for _k, t in a.strings()][-1:] or [""])[0]
                L(f"\tlevel.ea_ga_sq[{key}] = {S(sq)}")
    L(f"\tlevel.ea_ga_count = {ng}")
    # ---- pickups, props, tanks, MG points, objectives ----
    n = 0
    for r in db.of("WeaponPowerup"):
        it = ITEMS.get(base(r.s(15)).lower())
        if not it:
            continue
        q = ground(X(r.pos))
        if q is None:
            continue
        n += 1
        g = r.group()
        L(f"\tlevel.ea_pu_pos[{n}] = {P(q)}")
        L(f'\tlevel.ea_pu_item[{n}] = "{it}"')
        # [eapass 2026-12-14] where and how the pickup's own mesh lies: the record's position (not grounded) and its full
        # turn (rows = the object's x / y / z axes in the level; the level transform has no rotation) as MOHAA angles.
        # The stick grenades lie in piles, tilted 70 degrees, every other one turned over
        fw, lf, up = r.rot[0:3], r.rot[3:6], r.rot[6:9]
        _pi = math.degrees(math.asin(max(-1.0, min(1.0, -fw[2]))))
        _ya = math.degrees(math.atan2(fw[1], fw[0])) % 360
        _ro = math.degrees(math.atan2(lf[2], up[2]))     # AnglesToAxis: left.z = sin r cos p, up.z = cos r cos p
        _o = X(r.pos)
        L(f"\tlevel.ea_pu_org[{n}] = ( {_o[0]:.1f} {_o[1]:.1f} {_o[2]:.1f} )")
        L(f"\tlevel.ea_pu_ang[{n}] = ( {_pi:.1f} {_ya:.1f} {_ro:.1f} )")
        if base(r.s(15)).lower() == "medkit":
            # [sndhooks101] the medkit apart from the revive kit (both are health boxes here): its own pick-up sound
            L(f'\tlevel.ea_pu_kind[{n}] = "medkit"')
        elif base(r.s(15)).lower() == "revive":
            # [eafull 2026-12-05, FIDELITY C300] the revive kit: its own pick-up sound (eadiscsfx PICKUP_REVIVE)
            L(f'\tlevel.ea_pu_kind[{n}] = "revive"')
        L(f"\tlevel.ea_pu_grp[{n}] = {gid(g) if g else chr(34) * 2}")
        # [0.7.50, AUDIT gap 16] the difficulty flags Green / Veteran / Elite / Hero (w21-24, schema names) as a bit mask
        # (1 2 4 8), and Ammo (w25: 71 PPSh rounds, 15 Gewehr, 2 rockets, 1 stick grenade, 1 kit). 1_11: 11 of the 12
        # medkits are not placed on Hero
        if len(r.w) > 25:
            L(f"\tlevel.ea_pu_diff[{n}] = {sum(1 << k for k in range(4) if r.u(21 + k))}")
            L(f"\tlevel.ea_pu_ammo[{n}] = {r.u(25) if r.u(25) < 10000 else 1}")
    L(f"\tlevel.ea_pu_n = {n}")
    n = 0
    for r in db.recs:
        if not (r.cls in ("SmartObject", "SMA_RailGun6") or r.cls.startswith(("SX_", "S_X", "SP_"))):
            continue
        q = ground(X(r.pos)) or X(r.pos)
        n += 1
        g = r.group()
        L(f"\tlevel.ea_pr_pos[{n}] = {P(q)}")
        L(f"\tlevel.ea_pr_yaw[{n}] = {r.yaw:.0f}")
        L(f'\tlevel.ea_pr_sob[{n}] = {S(base(r.s(15)))}')
        L(f"\tlevel.ea_pr_name[{n}] = {S(r.name)}")
        L(f"\tlevel.ea_pr_grp[{n}] = {gid(g) if g else chr(34) * 2}")
        # [ea-scenes] the house corner's two falling pieces: the offset and the angles they come to rest at
        _rest = easettle.REST.get(base(r.s(15)))
        if _rest:
            q0, q1 = X((0.0, 0.0, 0.0)), X(_rest[0])
            L(f"\tlevel.ea_pr_fall[{n}] = ( {q1[0] - q0[0]:.1f} {q1[1] - q0[1]:.1f} {q1[2] - q0[2]:.1f} )")
            L(f"\tlevel.ea_pr_fallt[{n}] = {math.sqrt(-2.0 * _rest[0][2] / 9.81):.2f}")        # free fall over its drop
            L(f"\tlevel.ea_pr_fallang[{n}] = ( {_rest[1][0]} {_rest[1][1]} {_rest[1][2]} )")
        # [dbfix] a breakable smart object names its break package at word 18 (the tombstones' dust and debris)
        bx = r.s(18) if r.cls.startswith(("SX_", "S_X")) else None
        if bx and bx.lower().endswith(".xpd"):
            L(f"\tlevel.ea_pr_bfx[{n}] = {S(base(bx))}")
    L(f"\tlevel.ea_pr_n = {n}")
    # ---- [dbfix 0.7.27] damage detection volumes: a shot into the box sends its messages (the checkpoint volume
    # Deactivates the checkpoint scene's group: the guards stop playing it and fight). Size from the .sob name
    # (S_FX_<x>x<y>x<z>_DamageDetectionVolume, metres, the object's own axes), turned by the record's yaw ----
    n = 0
    for r in db.recs:
        m = re.search(r"S_FX_(\d+)x(\d+)x(\d+)_DamageDetectionVolume", r.cls)
        if not m or r.pos == (0.0, 0.0, 0.0) or not r.targets():
            continue
        n += 1
        sx, sy, sz = (float(v) for v in m.groups())
        q0, q1 = X((0.0, 0.0, 0.0)), X((1.0, 0.0, 0.0))
        u = abs(q1[0] - q0[0]) or 48.0          # map units per metre
        L(f"\tlevel.ea_dv_pos[{n}] = {P(X(r.pos))}")
        L(f"\tlevel.ea_dv_yaw[{n}] = {r.yaw:.0f}")
        L(f"\tlevel.ea_dv_half[{n}] = ( {sx * u / 2:.0f} {sy * u / 2:.0f} {sz * u / 2:.0f} )")
        L(f"\tlevel.ea_dv_name[{n}] = {S(r.name)}")
        msgs = r.messages() or ["Activate"]
        tg = r.targets()
        L(f"\tlevel.ea_dv_tn[{n}] = {len(tg)}")
        for k, t in enumerate(tg, 1):
            L(f'\tlevel.ea_dv_t["{n}_{k}"] = {gid(t)}')
            L(f'\tlevel.ea_dv_m["{n}_{k}"] = "{msgs[min(k, len(msgs)) - 1]}"')
    L(f"\tlevel.ea_dv_n = {n}")
    # ---- [0.7.50] DirectDamageTrigger (AUDIT gap 19; DEFAULT.XBE ctor 0x8f370, tick 0x8f490): a volume that hurts
    # whatever is inside every 15 ticks (0x14cc50(15.0)) by float a3503e39 x 0.25 ([0x2ff224]); list 681e73a6 is a
    # filter, empty = everyone; StartActive (3543808e) picks the starting state. It sends no message, so the logic
    # table skipped it. 1_11: two, each 0.5-0.7 m from a BL_medFire package (5.0 = 5 % of the player's 100 hit
    # points a second) - the village fires burn ----
    n = 0
    for r in db.of("DirectDamageTrigger"):
        if len(r.w) < 26 or r.pos == (0.0, 0.0, 0.0):
            continue
        dps = r.f(25) or 0.0
        if dps <= 0:
            continue
        n += 1
        k, rad, hx, hy, hz = shape(r, X)
        if k == 1:
            rad = abs(r.f(16) or 1.0) * 48
        L(f"\tlevel.ea_dd_pos[{n}] = {P(X(r.pos))}")
        L(f"\tlevel.ea_dd_shape[{n}] = {k}")
        L(f"\tlevel.ea_dd_r[{n}] = {rad:.0f}")
        L(f"\tlevel.ea_dd_half[{n}] = ( {hx:.0f} {hy:.0f} {hz:.0f} )")
        L(f"\tlevel.ea_dd_dps[{n}] = {dps:.2f}")
        L(f"\tlevel.ea_dd_on[{n}] = {1 if r.u(24) else 0}")
        L(f"\tlevel.ea_dd_grp[{n}] = {gid(r.group()) if r.group() else chr(34) * 2}")
        L(f"\tlevel.ea_dd_name[{n}] = {S(r.name)}")
        log("  direct damage %s: %.1f /s in %s %.0fu" % (r.name, dps, "sphere" if k == 1 else "box", rad))
    L(f"\tlevel.ea_dd_n = {n}")
    # ---- [0.7.52] WeatherExteriorTrigger (AUDIT gap 9): a box whose word 22 names a weather particle system (.xdd) turns
    # that weather ON for a player who enters it, a box with word 22 "" turns it OFF; word 24 = TransitionTime (s).
    # 1_11: BL_cimWeather_ON over the cemetery (STN_weather01, a St Nazaire prefab: low dark mist sheets) and four
    # BL_cimWeather_off boxes ringing it. The map script (ea_weather) runs the system while any player's state is on ----
    n = 0
    for r in db.of("WeatherExteriorTrigger"):
        if len(r.w) < 25 or r.pos == (0.0, 0.0, 0.0):
            continue
        n += 1
        k, rad, hx, hy, hz = shape(r, X)
        fx = base(r.s(22)) if (r.s(22) or "").lower().endswith(".xdd") else ""
        L(f"\tlevel.ea_wx_pos[{n}] = {P(X(r.pos))}")
        L(f"\tlevel.ea_wx_half[{n}] = ( {hx:.0f} {hy:.0f} {hz:.0f} )")
        L(f"\tlevel.ea_wx_fx[{n}] = {S(fx)}")
        L(f"\tlevel.ea_wx_trans[{n}] = {(r.f(24) or 0.0):.2f}")
        L(f"\tlevel.ea_wx_name[{n}] = {S(r.name)}")
        log("  weather %s: %s, half %.0f %.0f %.0f" % (r.name, fx or "off", hx, hy, hz))
    L(f"\tlevel.ea_wx_n = {n}")
    # [0.7.50] a trigger with no target, no listen group and no members is inert on the disc too: log it, never drop
    # it silently (1_11: BasicTrigger04, a 10 x 2 m box by the start, all lists empty)
    for r in db.recs:
        if r.cls == "BasicTrigger" and not r.group_fields():
            log("  inert trigger %s: no targets, no listen group, no members (no-op on the disc)" % r.name)
    # ---- [dbfix 0.7.27] dynamic lights with an animated light (DynamicLight_Generic + AnimLightFlicker: the
    # flickering light in the village). Colour, radius and the flicker's timing are not decoded: the script uses a
    # stock firelight (a listed deviation) ----
    n = 0
    for r in db.recs:
        if not r.cls.startswith("DynamicLight_Generic") or r.pos == (0.0, 0.0, 0.0):
            continue
        anim = [t for _k, t in r.strings() if t.startswith("AnimLight")]
        n += 1
        L(f"\tlevel.ea_dl_pos[{n}] = {P(X(r.pos))}")
        L(f"\tlevel.ea_dl_anim[{n}] = {S(anim[0] if anim else '')}")
        L(f"\tlevel.ea_dl_name[{n}] = {S(r.name)}")
        # [0.7.50, AUDIT gap 15] the AnimLightDef record by its schema: Type (w15, 4 = flicker), two key counts
        # (w16 / w17 = 2 / 2), colour keys from w18 in RGB triplets (AnimLightFlicker: 255 156 0, 255 186 0, then the dim
        # pair 40 29 0, 40 29 0), radius w48 (3cd06b6c, m; 4), FadeStart / FadeEnd w49 / w50 (10 / 25 m), and three
        # floats w51-53 (0.2, 1.5, 30: read as the flicker's min / max period and a rate - the consumer is not traced)
        ad = db.by_name.get(anim[0]) if anim else None
        if ad is not None and ad.cls == "AnimLightDef" and len(ad.w) > 53:
            nb = max(1, min(8, ad.u(16)))
            keys = [tuple(ad.u(18 + 3 * k + j) for j in range(3)) for k in range(8)]
            br = [c for c in keys[:nb] if any(c)] or [(255, 160, 80)]
            dm = [c for c in keys[nb:nb + max(1, min(8, ad.u(17)))] if any(c)] or [(0, 0, 0)]
            avg = [sum(c[j] for c in br) / len(br) / 255.0 for j in range(3)]
            dav = [sum(c[j] for c in dm) / len(dm) / 255.0 for j in range(3)]
            L(f"\tlevel.ea_dl_rgb[{n}] = ( {avg[0]:.3f} {avg[1]:.3f} {avg[2]:.3f} )")
            L(f"\tlevel.ea_dl_dim[{n}] = {max(dav) / max(1e-3, max(avg)):.3f}")
            L(f"\tlevel.ea_dl_rad[{n}] = {abs(ad.f(48) or 4.0) * 48:.0f}")
            L(f"\tlevel.ea_dl_pmin[{n}] = {ad.f(51) or 0.05:.2f}")
            L(f"\tlevel.ea_dl_pmax[{n}] = {ad.f(52) or 0.2:.2f}")
    L(f"\tlevel.ea_dl_n = {n}")
    # ---- [dbfix 0.7.27] the other SoundDefTriggers (fire loops, barbed wire, the plunger; the PA points are above):
    # sphere radius (word 16, m), the sound definition's hash (word 30: 6 distinct sounds on 1_11, ref_xemu
    # TRACE_ea_sounds.md), looping flag (word 23), one-shot by message (words 25-26), group list (31: count, 32..) ----
    n = 0
    for r in db.of("SoundDefTrigger"):
        # [easpeech 2026-12-02, decode gap 2] a GERMANPA point whose own sound definition is a BANK sample, not a speech
        # stream (PA_SD, filled by eapack from Audio.ubr: JA_GERMANPA_DIALOG01 = Radio_LP, the looping radio, L4 #15)
        # plays it like any other SoundDefTrigger (sphere, loop flag, group; FIDELITY C113); the PA list keeps the point too
        if "GERMANPA" in r.name.upper() and not (len(r.w) > 30 and r.u(30) in PA_SD):
            continue
        if r.pos == (0.0, 0.0, 0.0) or len(r.w) < 31:
            continue
        n += 1
        q0, q1 = X((0.0, 0.0, 0.0)), X((1.0, 0.0, 0.0))
        u = abs(q1[0] - q0[0]) or 48.0
        cnt = (r.u(31) or 0) if len(r.w) > 31 else 0
        grs = [r.u(32 + k) for k in range(min(cnt, 4)) if len(r.w) > 32 + k]
        L(f"\tlevel.ea_sd_pos[{n}] = {P(X(r.pos))}")
        L(f"\tlevel.ea_sd_r[{n}] = {max(32.0, r.f(16) * u):.0f}")
        L(f'\tlevel.ea_sd_hash[{n}] = "{r.u(30):08x}"')
        L(f"\tlevel.ea_sd_loop[{n}] = {1 if r.u(23) == 1 else 0}")
        L(f"\tlevel.ea_sd_once[{n}] = {1 if (r.u(25) == 1 or r.u(26) == 1) else 0}")
        L(f"\tlevel.ea_sd_grp[{n}] = {gid(grs[0]) if grs else chr(34) * 2}")
        L(f"\tlevel.ea_sd_name[{n}] = {S(r.name)}")
    L(f"\tlevel.ea_sd_n = {n}")
    # ---- effects packages (fires, smoke, fog, explosions): the .xpd name, its place, the group that plays it ----
    n = 0
    for r in db.of("EffectsPackage"):
        xp = [t for _k, t in r.strings() if t.lower().endswith(".xpd")]
        if not xp or r.pos == (0.0, 0.0, 0.0):
            continue
        n += 1
        gl = [x for k, v in lists(r, 15) if k == "g" for x in v]
        L(f"\tlevel.ea_fx_pos[{n}] = {P(X(r.pos))}")
        L(f"\tlevel.ea_fx_name[{n}] = {S(base(xp[0]))}")
        # the placement's own turn (its systems lie along a roof slope): forward = row 0, up = row 2 of the record
        f0, l0, u0 = r.rot[0:3], r.rot[3:6], r.rot[6:9]
        pit = -math.degrees(math.asin(max(-1.0, min(1.0, f0[2]))))
        yw = math.degrees(math.atan2(f0[1] * X.m, f0[0])) % 360
        rl = math.degrees(math.atan2(l0[2] * X.m, u0[2]))
        L(f"\tlevel.ea_fx_ang[{n}] = ( {pit:.1f} {yw:.1f} {rl:.1f} )")
        L(f"\tlevel.ea_fx_grp[{n}] = {gid(gl[0]) if gl else chr(34) * 2}")
    L(f"\tlevel.ea_fx_n = {n}")
    n = 0
    for r in db.of("TreadedVehicle"):
        q = ground(X(r.pos)) or X(r.pos)
        n += 1
        L(f"\tlevel.ea_tk_pos[{n}] = {P(q)}")
        L(f"\tlevel.ea_tk_yaw[{n}] = {(r.yaw + 90) % 360:.0f}")      # facing = row 1
        L(f"\tlevel.ea_tk_sq[{n}] = {S(r.s(29) or '')}")
        L(f"\tlevel.ea_tk_grp[{n}] = {gid(r.group()) if r.group() else chr(34) * 2}")
        tl = lists(r, 30)
        ts = [x for k, v in tl if k == "g" for x in v if x != r.group()]
        tm = next((v for k, v in tl if k == "m"), ["Activate"])
        L(f'\tlevel.ea_tk_msg[{n}] = "{tm[0]}"')
        L(f"\tlevel.ea_tk_tn[{n}] = {len(ts)}")
        for k, g in enumerate(ts, 1):
            L(f'\tlevel.ea_tk_t["{n}_{k}"] = {gid(g)}')
        # [0.7.50, AUDIT gap 14] TreadedVehicle EnableWeapons (w27, 087ec7f5) and StartActive (w25); Tactics is the
        # Tactic_Vehicle_Default sheet on all three of 1_11 (word 17)
        L(f"\tlevel.ea_tk_wpn[{n}] = {1 if (len(r.w) > 27 and r.u(27)) else 0}")
        # [sofix 2026-12-24] bug-14091: EngagementDistance (w28, crc32 3150250039, metres): the gun takes a player this near
        eng = r.f(28)
        if eng and 1.0 <= eng <= 500.0:
            L(f"\tlevel.ea_tk_reach[{n}] = {eng * 48:.0f}")
    L(f"\tlevel.ea_tk_n = {n}")
    # [0.7.50, AUDIT gap 14] the Panzer's behaviour sheet: the <treadedVehicle> XML in the level file (chunk 0c5ba43d),
    # metres / radians / seconds. Read by name; the map script turns them into the stock VehicleTank's units
    xs = db.raw.find(b"<treadedVehicle")
    if xs >= 0:
        xe = db.raw.find(b"</treadedVehicle>", xs)
        xt = db.raw[xs:xe if xe > 0 else xs + 20000].decode("latin-1", "replace")
        for key in ("maxForwardSpeed", "maxReverseSpeed", "maxAcceleration", "maxDeceleration", "turningRate",
                    "turretAzimuthSpeed", "turretElevationSpeed", "turretElevationMin", "turretElevationMax",
                    "minimumHit", "hitPointThreshold", "damageThreshold", "destroyedParticleDelay", "dieDelay",
                    "aiMainGunShootingTime", "aiMainGunWaitTime", "aiMainGunPauseTime", "aiCoaxShootingTime",
                    "aiCoaxWaitTime", "aiCoaxPauseTime", "aiCoaxEngagementDistance"):
            m_ = re.search(r'<%s value="([-0-9.]+)"' % key, xt)
            if m_:
                v_ = float(m_.group(1))
                # no bare negative literal in the data script (a parse killer, TRAPS)
                L(f'\tlevel.ea_tkx["{key}"] = ' + (f"{v_:g}" if v_ >= 0 else f"( 0 - {-v_:g} )"))
        ex = re.findall(r'<explosionParticle value="([^"]+)"', xt)
        L(f"\tlevel.ea_tkx_exn = {len(ex)}")
        for k, v in enumerate(ex, 1):
            L(f"\tlevel.ea_tkx_ex[{k}] = {S(v)}")
        dpm = re.search(r'<destroyedParticle value="([^"]+)"', xt)
        if dpm:
            L(f"\tlevel.ea_tkx_dp = {S(dpm.group(1))}")
        log("  tank sheet: %d values, %d death particles" % (xt.count("value="), len(ex)))
    n = 0
    for r in db.of("MMGPoint"):
        q = ground(X(r.pos)) or X(r.pos)
        n += 1
        L(f"\tlevel.ea_mg_pos[{n}] = {P(q)}")
        # [0.7.36] the MMG point's own height: ea_mg_pos is grounded, and on the railgun deck and the wall nests the ground
        # under the point lies 30-40u lower; the disc's pole mount stands level.ea_poleH over THIS point. And the crew's
        # own floor: the nearest SquadObjective (within 160u; 13-65u under the point on 1_11), where the original's crew
        # stands behind the gun
        _mp = X(r.pos)
        L(f"\tlevel.ea_mg_pz[{n}] = {_mp[2]:.1f}")
        _co = sorted(((((X(o.pos)[0] - _mp[0]) ** 2 + (X(o.pos)[1] - _mp[1]) ** 2) ** 0.5, X(o.pos))
                      for o in db.of("SquadObjective_New")), key=lambda t: t[0])
        if _co and _co[0][0] <= 160:
            L(f"\tlevel.ea_mg_cz[{n}] = {_co[0][1][2]:.1f}")
        # the gun's squad: the one whose first SquadObjective the level places at this MMG point (within 120u);
        # MMG points carry no link of their own
        first = {}
        for o in db.of("SquadObjective_New"):
            mo = _re.match(r"^(?:JA|BR|JP|AG|END|DR)_SquadObjective_(.+?)_(\d+)$", o.name)
            if mo and (mo.group(1) not in first or int(mo.group(2)) < first[mo.group(1)][0]):
                first[mo.group(1)] = (int(mo.group(2)), X(o.pos))
        mp = X(r.pos)
        cand = sorted((((p[0] - mp[0]) ** 2 + (p[1] - mp[1]) ** 2) ** 0.5, sq) for sq, (_k, p) in first.items())
        # 0.7.20: the record's own order first. A SquadObjective whose tactic (string 23) is a StayOnMMG one and that
        # sits at this MMG point (within 120u) names the squad the level orders onto the gun, and from which
        # objective number. Only a gun with no such objective falls back to the nearest first objective (192u).
        stay = []
        for o in db.of("SquadObjective_New"):
            mo = _re.match(r"^(?:JA|BR|JP|AG|END|DR)_SquadObjective_(.+?)_(\d+)$", o.name)
            if not mo or "StayOnMMG" not in (o.s(23) or ""):
                continue
            op = X(o.pos)
            if ((op[0] - mp[0]) ** 2 + (op[1] - mp[1]) ** 2) ** 0.5 <= 120:
                stay.append((int(mo.group(2)), mo.group(1)))
        stay.sort()
        if stay:
            mg_sq, mg_obj, mg_how = stay[0][1], stay[0][0], "StayOnMMG objective"
        elif cand and cand[0][0] <= 192:
            mg_sq, mg_obj, mg_how = cand[0][1], 1, "nearest first objective %.0fu" % cand[0][0]
        else:
            mg_sq, mg_obj, mg_how = "", 1, "no squad"
        log("  MMG %d %s: squad %s from objective %d (%s)" % (n, r.name, mg_sq or "-", mg_obj, mg_how))
        L(f"\tlevel.ea_mg_sq[{n}] = {S(mg_sq)}")
        L(f"\tlevel.ea_mg_obj[{n}] = {mg_obj}")
        L(f"\tlevel.ea_mg_yaw[{n}] = {(r.yaw + 90) % 360:.0f}")      # facing = row 1
        L(f"\tlevel.ea_mg_tower[{n}] = {1 if 'Tower' in (r.s(22) or '') else 0}")
        if len(r.w) > 43 and eadb.is_group(r.w[43]):
            L(f"\tlevel.ea_mg_grp[{n}] = {gid(r.w[43])}")
        # [ea-scenes] the point's lists from word 42: own group, the squad it is for, the groups it sends to when it
        # is manned (messages three lists later). One on 1_11: JA_Church_Floor2_MMGPoint02, the partisan woman's
        # gun, Activates her line's trigger (SoundDialogueTrigger04)
        _gl, _i = [], 42
        while _i < len(r.w) and len(_gl) < 7 and r.w[_i] <= 8:
            _gl.append(list(r.w[_i + 1:_i + 1 + r.w[_i]]))
            _i += r.w[_i] + 1
        if len(_gl) > 2 and _gl[2] and eadb.is_group(_gl[2][0]):
            L(f"\tlevel.ea_mg_sg[{n}] = {gid(_gl[2][0])}")
    L(f"\tlevel.ea_mg_n = {n}")
    n = 0
    for r in db.of("MissionObjective"):
        keys = [r.s(24), r.s(25), r.s(26)]
        n += 1
        L(f"\tlevel.ea_ob_grp[{n}] = {gid(r.u(38)) if eadb.is_group(r.u(38) or 0) else chr(34) * 2}")
        L(f"\tlevel.ea_ob_name[{n}] = {S(r.name)}")
        L(f"\tlevel.ea_ob_pos[{n}] = {P(X(r.pos))}")
        L(f"\tlevel.ea_ob_add[{n}] = {S(text.get(keys[1], keys[1]))}")
        L(f"\tlevel.ea_ob_done[{n}] = {S(text.get(keys[2], keys[2]))}")
    L(f"\tlevel.ea_ob_n = {n}")
    for k in sorted(said):
        if k in text:
            L(f"\tlevel.ea_say[{S(k)}] = {S(text[k])}")
    for r in db.of("Player"):
        q = spot(X(r.pos))
        if q:
            L(f"\tlevel.ea_player = ( {q[0]:.0f} {q[1]:.0f} {q[2] + 24:.0f} )")
            L(f"\tlevel.ea_player_yaw = {(r.yaw + 90) % 360:.0f}")
        kit = [ITEMS.get(base(t).lower()) for _k, t in r.strings() if "Powerups" in t]
        L(f'\tlevel.ea_kit = "{" ".join(k for k in kit if k)}"')
    return {"pa_events": pa_events, "ga_snd": sorted(set(ga_snd)), "music_events": sorted(music_events), "spawn_points": sum(1 for x in lines if "ea_sp_team" in x), "logic": sum(1 for x in lines if "ea_lo_cls" in x),
            "gags": ng, "said": len(said)}
