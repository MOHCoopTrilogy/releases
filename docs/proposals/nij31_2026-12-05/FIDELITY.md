# NIJMEGEN BRIDGE (coop_fl_3_1) - fidelity checklist against Frontline 3_1

Authority: the original level's own data on the player's disc (levelfile.lfc, level.viv records, the mission classes'
bytecode, DEFAULT.XBE), read on the player's PC. This file holds only our paraphrase, our MOHAA coordinates and the
status of each item. 1 player = the original; coop scaling sits on top. Ids NB1.. (this level only).

Status: **M** matched, **D** deviation (closest MOHAA equivalent, reason given), **X** missing (still to do),
**PROV** provisional (inferred, not proven on the emulator).

Approach (differs from 1_1 / 1_3): the mission logic is NOT hand-written. `docs/tools/frontline/flmission.py` compiles
the level's 61 mission classes (4700 ops, 0 untranslated) into `maps/coop_fl_3_1_logic.scr` on the player's PC and
`coop_mod/flvm.scr` runs it: objectives, triggers, conversations, spawners, timers, destructibles act as the disc's
bytecode says. Deviations are therefore mostly in the natives (what a builtin does in MOHAA), listed below.

## Look: fog, sky, water, textures

| # | item (original) | port | status |
|---|---|---|---|
| NB1 | Level fog (levelfile.lfc typed block, layout emulator-confirmed on 1_1): linear, rgb 10,13,24, start 2 m, end 40 m, far clip 130 m; the sky is never fogged | worldspawn farplane 1920, bias 96, colour 0.039 0.051 0.094 (x48 from metres, as 1_1 / 1_3); farplane_cull 0 so the level's own 6-face sky (3_1_RT/LF/BK/FR/UP/DN.xsh) shows past the fog end. Past 40 m geometry is drawn in full fog colour up to vis_radius 7000u (the disc clips at 130 m = 6240u) | M (D: 760u more draw distance, all fog-coloured). Emulator compare 2026-12-06 (gifs/nij31_fog_compare_start.jpg, start facing the stairs): with the test client's gamma 1.8 taken out, the far haze matches (top of frame rgb 11 / 21 / 26 port vs 12 / 18 / 23 disc); the port's frame is about 35% brighter overall (mean 29 / 37 / 41 vs 21 / 27 / 31: lightmaps / renderer, not the fog); the converted sky faces are as dark as the disc's (means 12..47) |
| NB2 | FogParams zones: 6 records (kind 15; attr 22 / 23 start / end float, attr 24-26 colour s16, -1 = keep the colour). 12 trigger records send message 437 when the player enters: deck / ramps 10-40 m, under the deck 5-35 m, the tower climb 10-67 m, the tower top 10-50 m (the other two presets, 10-50 and 10-35, have no sender on this level) | run by the translated logic: flvm b_SETFOGPARAMS sets $world farplane / farplane_bias (colour kept). MOHAA fog is one configstring for every client: the last zone ANY player entered sets everyone's fog. coop_flFogZones 0 = the level fog only | D (coop: shared fog) |
| NB8 | The river (the Waal): a flat opaque dark sheet, 811 triangles facing up, at map z -348 (about 1230u under the deck) | the mod's water shader on that texture (fl_levels water_tex, user 2026-12-05: "nij will def need our water treatment"); a second sheet 62u over it round the piers dropped (water_tex_zmax). QA 2026-12-06: one water sheet in the BSP (top -348); from the deck (texture job's spot -3900 -8000 960 included) no water near eye level - the river reads as fog colour from up there (fog end 40 m), teal and moving from the pier catwalks (gifs nij31_water_under_deck / _from_deck). The texture job's "water at eye level" (spawn ramp / deck teleports): no water geometry is near deck height; the river far below runs into the 40 m fog end and reads as a flat fog-coloured band up to the horizon, as the disc's own fog does (emulator compare pending, NB1) | D (user-approved look) - QA passed, no fix needed |
| NB14 | Textures (3_1): 293 disc textures | every texture is the player's own image enlarged 4x on the player's PC by default (no online swaps: grass/asphalt/plank/brick candidates lost side by side). Riveted steel, grass ground, tyres, seats, 3 eroded cut-out cards get the careful 4x (39 in fl_texmap nosoft + 49 moved by the converter's checks); lettering/insignia get careful or plain enlargement, checked letter by letter | standing user approvals 2026-11-11..15 |

## Logic runtime

| # | item (original) | port | status |
|---|---|---|---|
| NB3 | Placement-record attributes: op 0x1d -> 0x2cd80 dispatches on record word 3 (kind) to one getter per kind | the 15 getters decoded from DEFAULT.XBE (nij31 tools/attrkinds.py after codedecode fl_attr.py) -> fl_attr_kinds.json; flmission emits every record's attrs (12,944 values on 3_1). A dword attr is returned raw (mov); read as a float when its bits are a plain float (exponent 2^-15..2^25, clean mantissa) | M (PROV: the float/int call for dwords) |
| NB7 | HUD text builtin 0x70 with -1 | -1 clears the line: no HUD text (first pass printed "(text -1)") | M |
| NB9 | Objectives: MObjective_3_1 adds three (texts 38 / 40 / 41: defuse the charges under the bridge, destroy the AA gun, escape in the medical supply truck). The charges are made by their spawners (StartByIdObject, message 4) when a player reaches the top of the stairs down under the deck (south triggers 578 / 622, north 321 / 627); each is disarmed by use within 2 m; message 68 at the escape trigger ends the level only when all are done, else the "not all objectives" warning (text 48) | translated as is; objective HUD through global/objectives.scr. Mission drive m4 (2026-12-06): all 8 charges made, defused (prompts 47 / texts 261, 46, 45), objective 1 complete, ladder hint 278, escape warning 48 while the AA gun stands | M (objective 1 seen; 2 and 3 need the AA gun and the truck, NB11) |
| NB10 | PLAYSOUND(id): the row of the object's sound set (category-11 link) and sub (category-12 link) in 3_1propSnd.som, one entry drawn at random; loop rows play until ENDSOUND | converter fl_levels "vm_sounds": every row (70) decoded from the player's 31ScrBnk; flvm b_PLAYSOUND plays it at the object (loopsound for the 0x7_ bank-code rows). Distance falloff 384..4000u for every row | D (PROV falloff) |
| NB12 | CREATEEXPLOSION(radius, stimulus, dx, dy, dz, damage): damage only (line of sight, f = 1 - d/R clamped >= 0.5); the visuals are the caller's own particle / sound calls | damage as decoded (players, the logic's soldiers, the logic's destructibles, now including the ones with record meshes); the look is the caller's own CREATEPARTICLESYSTEMBYTYPE (NB16). The stock fireball stays only for a level without converted systems | M |

## Climb and pickups

| # | item (original) | port | status |
|---|---|---|---|
| NB18 | The arch ladder (hint text 278 "climb ladder to reach top of bridge", record 398): a drawn strip on the arch at x -3429, y 99..121, deck 884 to the tower-top platform 2398 (Frontline has no ladder record) | fl_levels "ladders": two coop ladders (coop_mod/ladder.scr, Anchor & Anvil fl_ladders / fl_ladder_top) split at the cross beam that crosses the strip at 1990..2024; the climber is put down on the beam, then on the platform beside the hatch. The x -3021 strips under the south ramp are stair stringers beside walkable slopes, not ladders | D (two runs) PROV - lower run climbed to the beam once (drive m3), the test bot did not climb on m4; upper run not yet climbed by the bot: needs a human climb |
| NB20 | The charges' own meshes (EnemyDemoCharge_Armed_3_1.msh / _Disarmed_3_1.msh), drawn by the child objects | converter fl_levels "object_meshes" by class: $fl_om_chgA1..8 / chgD1..8 on the spawner records, hidden at load, shown when the logic makes the child, removed with it | M (PROV until checked close up) |
| NB19 | Health pickups: 18 StartPowerup records make Health10 / 25 / 50 by CREATECHILD | made when the translated logic makes them, at the record, Sealed Orders' recipe (own mesh only when approved, the disc amount, seated on the floor); one at a time per record | M (PROV until seen in game) |

## Start

| # | item (original) | port | status |
|---|---|---|---|
| NB21 | The player starts with the Silenced Pistol only (7 + 21 rounds; SilencedPistolWeapon records, natives 137 / 138), Captain Tarver crouched beside him at the foot of the stairs (emulator 2026-12-06) | the coop loadout, exactly as coop_fl_1_1 / coop_fl_1_3 (neither map script gives a kit: the player's own loadout pick, coop_mod/loadout*.scr); 137 / 138 logged | D (matches 1_1 / 1_3; the disc kit is a user decision) |

## Soldiers and characters

| # | item (original) | port | status |
|---|---|---|---|
| NB4 | A soldier exists when his spawner's CREATECHILD runs (start classes StartOnInitialize / StartByIdObject / StartByIdDeathAmbush ... in the translated logic) | the logic decides WHEN; the converter's tables decide WHO (character, gun, hit points, cover, moods, path) through Sealed Orders' soldier helpers (maps/coop_fl_1_1.scr fl_mk_axis etc., called across files). A man made after the load waits until no player sees his spot (user rule, 90 s at most) | D (out-of-sight wait) |
| NB5 | 47 disc characters (80 records) | converted (fl_3_1_*.tik) but none approved yet: the stock models play them until the user passes the in-game sheets (coop_flOwnChr 1 previews them) | X (user decision) |
| NB6 | Captain Tarver (Captain_Tarver_Intro / _Idle, records 203 / 630): drawn and animated by his class (actor natives 72 / 78 / 79 / 84 / 224) | his converted body stands at his record, AI off, no damage, coop star; his class's animations are not played (natives logged) | D / X |


## Pass 3 (2026-12-06)

| id | Frontline | port | status |
|---|---|---|---|
| NB22 | Record meshes: a spawner record's attr 5 = zlib.crc32 of its object's mesh name (all 61 mesh-carrying records resolve) | fl_levels "object_meshes_attr5": barrels, crates, fuel drums, the AA gun base, the Kubelwagen, the E-boats, neutral props get $fl_om_r<rec> (hidden at load, shown when the logic makes the child, solid where listed, removed by DESTROYOBJECT); a .mpk's wreck (#1) is swapped in by STATICOBJECTPLAYANIMATION | M |
| NB23 | The bunker door (natives 108 / 109 swing it) | not drawn: its natives are not decoded and drawn shut it would wall the route | D |
| NB24 | Mounted guns: 6 MountedMachineGun records, 5 MMGPoint records (the gunner's spot) | the 1_3 turret recipe: an MG42 turret at each record (mg 5 has no MMGPoint within 160u: unmanned), manned by the nearest axis soldier through anim/fl_mg.scr; the MG42 mesh is the stock one | M / D (disc gun mesh: user decision) |
| NB25 | GETOBJINFO 64..69 | the given object's record attrs 2 / 4 / 18 / 19 / 20 / 21 (a Navpoint hands a mover path, speed, ...); the slot the bytecode never wrote falls back to the last message's sender | PROV |
| NB26 | The escape (objective 3): trigger rec 310 (radius 1920) sends 68; all objectives done = SETOBJECTIVE 3 + ENDLEVEL after 120 ticks, else text 48. The disc has no truck mesh: the "medical supply truck" is the trigger alone | as decoded; ENDLEVEL runs the 1_3 end (campaign next / missioncomplete) | M |
| NB27 | Brightness (USER DECISION 2026-12-06 "match the original"): the night is dark - xemu start views median 17.0 (stairs) / 9.0 (trees) / 10.4 (hill) | the port had no per-map grade row, so gl2 ran the Hable tone map with auto-exposure, which lifted the night to about 2.3x the original's median at the start (pass 2's 35 % figure had the test client's gamma taken back out). Fixed in data only: grade_profiles.tsv coop_fl_3_1 exposure 0.37 (mapgrade.cfg, the same mechanism and the same order of value as 1_1 0.50 / 1_3 0.55), measured on the live gl2 engine at r_gamma 1.176 (the shipped default) against the xemu window captures at three start views: medians 17.0 / 9.4 / 11.2 against 17.0 / 9.0 / 10.4 (gifs/nij31_bright_stairs / trees / hill.jpg; the screenshot is the framebuffer before the gamma ramp, verified: the same frame at launch gamma 1.176 and 1.7 matches, so the ramp is applied to the comparison). 1_1 / 1_3 already carry measured rows: not the same fault. Stock maps untouched | M |
| NB28 | View model "blob" (the M1 Garand's arm fills the lower screen while +use is held on a charge) | not the gun pak: the HZM client's idle inspect (cg_view.c, coop_idleInspect) raises and pulls the gun toward the eye after 15-29 s without a busy input, and +use is not "busy"; map-independent, so 1_1 / 1_3 have it too. Engine fix needed (count +use as busy) - not in this worktree; coop_idleInspect 0 is the workaround | X (engine) / PROV |
| NB29 | The soldier / pickup helpers of coop_fl_1_1.scr (fl_mk_axis and its closure: fl_cov_think, fl_deathlog, fl_disc_drop, fl_dmg_flat, fl_offscreen, fl_gun_disc ...) | not moved to a shared FL library: the closure is large and 1_3 / 3_1 call it in place (maps/coop_fl_1_1.scr::...), which works; a move is a separate refactor with its own playtest | D (tech note) |

## Not yet ported (first-pass natives still logged only)

| # | item (original) | port | status |
|---|---|---|---|
| NB11 | Vehicles and movers: the two E-boats on the river (MovingMechOnPath_Ship_Eboat_3_1, paths 26 / 27), the Kubelwagen (MovingMechOnPath_Kublewagon_3_1, path 28), the P-38s (Exploding3_1_P38 / Other3_1_P38, 3_1_p38crash / p38non.mvd), the AA gun's moving parts (aagun_01 / 02, aagun_barrel_01 / 02.mvd) | MECHFOLLOWPATH drives the object's own mesh (record attr 5 = crc32 of its mesh name) along the level's named path (.bpd section 0) at the Navpoint's speed (attr 19: E-boats 15 m/s, Kubelwagen 10), turn limit from the class (E-boat 36 deg/s); speed 0 = holds until a Navpoint hands it one; ground movers follow the floor, boats keep the path height; event 55 at the end. The P-38s and the AA parts play their own absolute-key motions (bi_e9) then event 116. Navpoint 351 (team 2) fires when the Kubelwagen reaches it and starts the P-38s and the AA gun (msg 52) | M / PROV (event 55 = arrival, speed 0 = hold, team 2 = movers, the yaw offset to the path rounded to 90 deg, the E-boat bob (Ship_Eboat_3_1.mvd, relative) not played) |
| NB13 | Music: the level's main.mus graph driven by the PathFinderTrigger records (PATHFINDERSETLEVEL / FADEVOLUME) | only segment 0 as an ambient loop | X |
| NB15 | Ambience beds: 17 AmbienceTrigger records; message 236 starts streamed bed n+1 of 31STRBNK (native d7, attr 2); messages 235 / 237 (natives d8 / d9) unknown. One-shot combat-bark banks (10 LoadOneShotSound records) | beds: converter fl_levels "ambience" (5 beds from the player's 31STRBNK, no fire loops on this level); the translated AmbienceTrigger logic switches the level-wide bed (flvm b_bi_d7, coop_flAmbVol). Coop: one bed for everyone, the last zone entered wins (as the fog). d8 / d9 logged. Barks not converted | D (beds) / X (d8 d9, barks) |
| NB16 | Particle systems (CREATEPARTICLESYSTEMBYTYPE x35: fires, smoke, flak bursts, the P-38's trail and crash) | every by-type template of the level converted on the disc's own sprites and numbers (flpfx "_all_templates", level.fl_pt_tik keyed by the hash the call carries; hashes flmission wrote as floats matched numerically); spawned at the object plus (dx, dy, dz) m along its body; DESTROYPARTICLESYSTEM stops it | M / PROV (offset axes of a body-less record = world axes) |
| NB17 | Conversations (Conversation class, 9 records; Talk_Generic lines from 31ScrBnk) | the class runs (messages 416 / 452); the lines are not played (no dialogue cues in fl_levels for 3_1) | X |
