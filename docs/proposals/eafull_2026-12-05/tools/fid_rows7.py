"""eafull r7: FIDELITY rows C330-C334 (after C329)."""
import sys
p = r"H:\hzm_work\eafull\root\docs\proposals\eapolish_2026-11-10\FIDELITY.md"
s = open(p, encoding="utf-8", newline="").read()
NL = "\r\n" if "\r\n" in s else "\n"
lines = s.split(NL)
C332 = open(r"H:\hzm_work\eafull\tools\fid_c332.txt", encoding="utf-8").read().strip()

rows = [
    "| C330 Rig entry / exit definitions (eafull r7 2026-12-06; high: chunk layout + graph states; item 5) | LEVEL_A.STR "
    "RuntimeRigEntryDefinitionType (45 on 1_11) / RuntimeRigExitDefinitionType (37): TLV records of two fields, e4b5ae33 = "
    "crc32 of a state name of the rig's graph, 276d2c08 = the RuntimeRigDefinitionType (chunk id = crc32 of the rig name, "
    "its 6452bcfe = the graph id, Skeleton 9f23b760, tags e65d80af: ICS / MMG / HIT_REACT / DEATH_REACT). Nothing in the level "
    "references them by id: each registers with its rig, looked up by name at an arrival request (0x2cf50). Per rig: the 27 "
    "ICS scenes ENTER + EXIT, and OW_ENTER on HideJumpOver01-03 / HidingInCover01 / 2 (= the stand-alert bridge "
    "cover_stand_enter_stand_TO_crouch_hide 7c477b13 (HidingInCover2: _TO_stand_hide 9a60458d), then ENTER's single-frame "
    "hide pose; ENTER alone is that pose: the entry whose first pose fits a man arriving standing vs one already in the "
    "hide); MMG / MMGTower ENTER + EXIT (C331); CoverPoint COVER_STAND_ENTER_CENTER / LEFT / RIGHT / STAND + CROUCH, "
    "COVER_STAND_EXIT_CENTER / LEFT / RIGHT / STAND + CROUCH; Prone CROUCH-ENTRY / CROUCH-EXIT-TO-CROUCH-RUN; base graph "
    "NONCOVER-STAND in / out; GrenadeReactions GRENADE_ENTER_RUN_A / _ALERT_A, GRENADE_EXIT_ALERT_A; Melee MELEE_ENTER_AIM_A "
    "/ _CLOSE_AIM_A (registered, but the arrival's entry name - NPC property 0x734b1c3e, default 0x6f4b9bee - is never "
    "their crc: C168 stands). The clips stand in the rig's frame (converted root motion is against the bind pelvis): e.g. "
    "CallsPlayer ENTER walks him 100u out from the point, ACTION carries on from there, EXIT ends with his pelvis back on "
    "the point | scene actors started straight on the scene clip (only C316's 4 single-frame ENTER poses) and went back "
    "to their AI straight off it (no EXIT) | WIRED: converter eaanimconv.rig_io decodes the definitions and writes "
    "level.ea_rigIo['ea_ics_<rig>|enter / ow_enter / exit'] (clip aliases, length, travel, end offset; the four ENTER "
    "poses not yet converted written as ea_ics_<rig>_x<clip>: CrouchedPartisanFemale 901461ea, GuardStopsPlayer 586d9a9a, "
    "GuardIdling e14f330b, SaysGoFight f7c3a74d), EA_RIGIO=0 = none; maps/coop_ea_1_11.scr ea_rig_in plays OW_ENTER where "
    "the rig has one, else ENTER, at the start of every placed and scripted scene (not when the action list already opens "
    "on it: KickOpenGate, JumpIntoChurch01 / 02), ea_rig_out plays EXIT when a held man is released (scene end, squad "
    "order, a fight) and after an action list that did not end on it (HideJumpOver03); entries move no origin, an exit "
    "puts the origin under the pelvis' end. coop_eaRigIo 0 = off. r7a / r7b (route 4): CallsPlayer enter 1.4 s / exit "
    "0.67 s, ExplainsPlan pose enter / exit 0.17 s, SaysGoFight new enter pose / exit; 0 Script Errors. DEVIATIONS [PROV]: "
    "(a) OW_ENTER is picked because our men are placed standing on the point (the original picks by the pose he arrives "
    "in; its bridge starts turned ~115 deg off the hide, so a placed man swings into it); (b) EXIT also plays when he "
    "breaks out to fight - how the original leaves a rig under fire (hit reaction vs exit) is not decoded; (c) the pose "
    "hold is 0.1 s as C316. Not wired here: MMG enter / exit (C331), cover CROUCH entry / exit and COVER_STAND_EXIT_STAND "
    "(decoded, no caller in ea_cover.scr yet) | M |",
    "| C331 Mounted gunner ENTER / EXIT clips (eafull r7 2026-12-06; high: graph state names) | MMG.aso 02bea96a and "
    "MMGTower.aso ae13bfa3: ENTER = 647c2159 (0.70 s, 0.58 m in onto the grip pose of the idle grid), EXIT = 58f52873 "
    "(0.73 s, back out); both rig entry / exit definitions name them | converter MMG_ONE had them the wrong way round "
    "(enter = 58f52873); neither was played | LABELS FIXED (eaanimconv MMG_ONE; ea_mmg_enter / exit and ea_mmgp_* now the "
    "graph's own) and in level.ea_rigIo['ea_mmg|enter / exit']. NOT PLAYED: the map seats the gunner on the gun at once "
    "and hands him to the engine's turret think in the same frame - playing the 0.7 s mount needs his AI held for it "
    "(decision for the user: wire the mount / dismount, or leave the instant seat) | D |",
    C332,
    "| C333 muzzleNPC never shown (eafull r7 2026-12-06; high: disc-wide scan; item 4, closes C329 (e)) | the smart-object "
    "mesh abb94290 'muzzleNPC' (StaticObjectType b095be01) | the audit's 'smart-object mesh no record places' | NA WITH "
    "PROOF: in all 27 LEVEL_A.STR files the name occurs only in its own mesh chunk (abb94290, the same in every level) and "
    "the level's FileTypeRelocationTable, its definition id b095be01 and crc32('muzzlenpc') a4c37e28 only in that "
    "StaticObjectType; the other 2179 disc files (VIV / REZ members expanded) and DEFAULT.XBE hold none of the name (any "
    "case, ASCII / UTF-16), the id or the name crc (LE / BE); the one byte match (crc32('MUZZLENPC') BE in BOBCINTR.VP6) is "
    "compressed video. Tools: eafull/tools/discscan7.py, muzzle7.py. Audit: NEVER_SOB | NA |",
    "| C334 Panzer wheels and treads turning (eafull r7 2026-12-06; item 3, plan only) | C325: the disc tank's joint table "
    "97d07bbc has 16 wheel / gear joints and the tread surfaces TREAD_LEFTShape / RIGHTShape (scroll scale 1.35); the sheet "
    "drives them (treadWheel / suspensionBone / sourceBone) | our Panzer is retargeted onto the stock PanzerIV skeleton "
    "(tank / turret0 / turret1: every hull vertex on 'tank'), so no wheel can turn | NOT WIRED (out of this round's "
    "budget). Plan: (1) converter eaprops._build_panzer adds the 16 wheel joints (rig97.py positions) under 'tank' in "
    "panzer_base.skd, moves the vertices the disc skins to a wheel joint onto it, writes a one-revolution clip; tread "
    "surfaces get their own shader with tcMod scroll; (2) game (VehicleTank think, coop_ea_ maps, cvar): accumulate the "
    "signed distance driven, set that clip's slot time = distance / wheel circumference (frac) so the wheels turn by "
    "distance, not time; (3) cgame: the hull's refEntity shaderTime = now - distance / tread speed so the tread scroll "
    "follows the same distance (the renderer's tcMod scroll runs on floatTime - shaderTime). Needs in-game QA (GIF) | L |",
]
for i, l in enumerate(lines):
    if l.startswith("| C329 "):
        lines[i + 1:i + 1] = rows
        break
else:
    raise SystemExit("no C329")
open(p, "w", encoding="utf-8", newline="").write(NL.join(lines))
print("ok")
