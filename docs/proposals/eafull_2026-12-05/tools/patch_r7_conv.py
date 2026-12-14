"""eafull r7 converter patch (EA FIDELITY C330 / C331): rig entry / exit definitions decoded and emitted; MMG enter / exit
labels corrected by the graph's own state names."""
import re
P = r"H:\hzm_work\eafull\root\docs\tools\ea\\"


def patch(fn, pairs):
    s = open(P + fn, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for a, b in pairs:
        a2, b2 = a.replace("\n", nl), b.replace("\n", nl)
        if s.count(a2) != 1:
            raise SystemExit("%s: no unique match: %s" % (fn, a[:90]))
        s = s.replace(a2, b2)
    open(P + fn, "w", encoding="utf-8", newline="").write(s)


patch("eaanimconv.py", [
('''MMG_ONE = {"enter": "58f52873", "exit": "647c2159", "death": "7a12045e", "death_explosion": "573a6031"}''',
'''# [eafull r7 2026-12-06] enter / exit by MMG.aso's (02bea96a) own state names (eagraph.state_clips: ENTER = 647c2159, EXIT =
# 58f52873; MMGTower.aso ae13bfa3 the same two) - they were swapped here (unplayed until C331): 647c2159 brings the gunner
# 0.58 m in onto the grip pose of the idle grid, 58f52873 takes him back out. EA FIDELITY C331
MMG_ONE = {"enter": "647c2159", "exit": "58f52873", "death": "7a12045e", "death_explosion": "573a6031"}'''),
('''SCENE_POSE_OUT = {}     # level -> {"ea_ics_<rig>|<state>": alias} for the map data script (level.ea_icsPose)''',
'''SCENE_POSE_OUT = {}     # level -> {"ea_ics_<rig>|<state>": alias} for the map data script (level.ea_icsPose)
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
# "F#k" / "L#k" the pelvis travel (world units, forward / left) the clip leaves him with. EA_RIGIO=0 = none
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
    return out'''),
('''        if alias.startswith("death_") and frs:''',
'''        if frs and "Bip01 pos" in frs[0]:
            # [eafull r7] length and pelvis travel (world units: the tiks' 0.52) for the rig entries / exits (RIG_IO_OUT)
            clipinfo[alias] = (bank.clip(h)["duration"], (frs[-1]["Bip01 pos"][0] - frs[0]["Bip01 pos"][0]) * 0.52,
                               (frs[-1]["Bip01 pos"][1] - frs[0]["Bip01 pos"][1]) * 0.52)
        if alias.startswith("death_") and frs:'''),
('''    rowclip = {}           # [eagaps] row index -> the clip it plays (the anim sound events are added at the end)''',
'''    rowclip = {}           # [eagaps] row index -> the clip it plays (the anim sound events are added at the end)
    clipinfo = {}          # [eafull r7] alias -> (seconds, travel forward, travel left)'''),
('''    for rig, hs in SCENES_STATES.items():
        for n, hs_ in enumerate(hs.split()):
            hx, st = hs_.split(":")
            put("ics_%s_%d" % (rig, n + 1), int(hx, 16), st.endswith("IDLE"))''',
'''    for rig, hs in SCENES_STATES.items():
        for n, hs_ in enumerate(hs.split()):
            hx, st = hs_.split(":")
            put("ics_%s_%d" % (rig, n + 1), int(hx, 16), st.endswith("IDLE"))
    # [eafull r7] (EA FIDELITY C330 / C331) the rig entry / exit definitions -> the clips of each named state, by the alias
    # that already plays that clip for that rig (a state clip not converted yet is written as ics_<rig>_x<clip>, held when
    # it is a single-frame pose); MMG / MMGTower -> ea_mmg_enter / exit
    if os.environ.get("EA_RIGIO", "1") == "1":
        try:
            import zlib
            import eadb
            import eagraph
            names = {zlib.crc32(s_.encode("latin-1")) & 0xffffffff: s_ for s_ in eadb.DB(stream).strs if s_}
            sc = eagraph.state_clips(stream)
            have = {}
            for i_, h_ in rowclip.items():
                have.setdefault(rows[i_].split("\\t")[0][3:], h_)
            lines = []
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
                for kind in ("entry", "exit"):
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
                        lines.append('\\tlevel.ea_rigIo["%s"] = %d' % (k_, len(seq)))
                        for j_, al in enumerate(seq):
                            t_, f_, l_ = clipinfo[al]
                            lines.append('\\tlevel.ea_rigIo["%s#%d"] = "ea_%s"\\n\\tlevel.ea_rigIo["%sT#%d"] = %.3f\\n'
                                         '\\tlevel.ea_rigIo["%sF#%d"] = %.1f\\n\\tlevel.ea_rigIo["%sL#%d"] = %.1f'
                                         % (k_, j_ + 1, al, k_, j_ + 1, t_, k_, j_ + 1, f_, k_, j_ + 1, l_))
            RIG_IO_OUT[level] = lines
            log("eaanimconv: rig entries / exits: %d data lines" % len(lines))
        except Exception as e_:
            log("eaanimconv: rig entries / exits not written: %r" % (e_,))'''),
])
patch("eachar.py", [
('''            for _k, _al in sorted(eaanimconv.SCENE_POSE_OUT.get(level, {}).items()):
                lines.append('\\tlevel.ea_icsPose["%s"] = "%s"' % (_k, _al))''',
'''            for _k, _al in sorted(eaanimconv.SCENE_POSE_OUT.get(level, {}).items()):
                lines.append('\\tlevel.ea_icsPose["%s"] = "%s"' % (_k, _al))
            # [eafull r7] the rig entry / exit definitions (EA FIDELITY C330 / C331: maps/coop_ea_1_11.scr ea_rig_play)
            lines.extend(eaanimconv.RIG_IO_OUT.get(level, []))'''),
])
print("patched")
