
### Sealed Orders (Frontline 1_1)

Excluded: DEFAULT.XBE (engine code, NA) and the opt-in film BRIEF11.MPC (54,976,716 bytes, C).

**Headline: 70.8%** of the player-visible disc data reaches the game (visible bytes, P credited by its decoded fraction; 59,415,159 visible bytes). Decoded at all (converted or not): 97.2% of all bytes. Visible unit types, each weighted equally: 68.4% (108 types). Split of the headline: audio 64.3% of 28,986,389 visible audio bytes, everything else 77.0% of 30,428,770.

Two headlines (raw = the audit as traced; real gaps = D / P / U rows covered by a RECORDED user approval, approvals.json, credited as reaching the game):

| headline | value | visible bytes reaching the game |
|---|---:|---:|
| raw | 70.8% | 42,051,577 |
| real gaps | 71.1% | 42,239,289 |

APPROVED (credited in the real-gaps headline):

| item | rows | missing bytes (visible) | proof |
|---|---:|---:|---|
| Frontline HUD / pause / controller images -> MOHAA's own HUD and menus | 35 | 187,712 | MEM frontline-port-byo-iso.md:19 - Scope (user 2026-11-08): keep OUR weapons/Armory/HUD/AI/coop systems |

DOUBTFUL (probably approved or user-named, but no written approval found - NOT credited):

| item | rows | missing bytes (visible) | why doubtful |
|---|---:|---:|---|
| Loading-screen images (disc stills; MOHAA's loading screen shows) | 1 | 1,147,024 | no written approval found: neither FIDELITY doc, DECISIONS.md (its 'Loading screens' entry is about the mod's own screens), 21-user-preferences.md nor the memory files mention the disc's loading images |
| Head morph targets: expressions + lip-sync shapes (inside dmf.character) | 2 | 1,807,972 | FL FIDELITY.md:884 records approval of the head SHAPES only ("expressions and lip-sync not used" is stated, not approved); FL FIDELITY.md:793 lists the lip-sync class as "queued after locomotion" (planned work); MEM frontline-port-byo-iso.md:31 engine rule "If the MOHAA engine can't do it, make it possible". The unit also carries the body mesh, so the morph share is not separable here |
| Bitmap fonts (subtitles / objectives / pause) -> MOHAA fonts | 6 | 297,440 | the 2026-11-08 scope names HUD, not fonts or subtitles; the objective-wording ruling (FL FIDELITY.md:904 "Keep ours it's fine") is about text, not the typeface |
| Frontline hit boxes -> MOHAA hit locations | 5 | 15,440 | no approval found; the audit note itself says the difficulty mapping is unproven |
| Frontline unused particle sprites (smoke / spark / fire images no converted emitter uses) | 58 | 336,016 | "Yes modern" (disc-missions-fidelity-first.md:60) approves our own smoke / fire / explosion VISUALS, but these rows are sprites no emitter uses, not identified one by one as smoke / fire, and sparks are outside that exception |
| Impact decals -> MOHAA marks (EA DecalType, FL xsh.decal) | 5 | 82,640 | contrary record: the no-stand-ins rule (disc-missions-fidelity-first.md:62) and the decal ports (FL FIDELITY.md:1024 S15, EA FIDELITY.md:543 C92) treat the disc's decals as the target; the audit note 'MOHAA's own marks kept' is not an approval |

| measure | total | C | D | P | U | NA |
|---|---:|---:|---:|---:|---:|---:|
| bytes | 61,999,444 | 67.86% | 12.57% | 1.27% | 2.26% | 16.03% |
| unit types | 131 | 27.48% | 9.92% | 54.20% | 1.53% | 6.87% |
| record / unit instances | 64,893 | 82.44% | 10.97% | 1.00% | 0.01% | 5.58% |

Remaining gaps (D / P / U), ranked by player impact then missing bytes:

| # | class | type | impact | missing bytes | instances | files | note |
|---:|---|---|---|---:|---:|---|---|
| 1 | D | dmf.character | M | 1,807,972 | 2 | LEVEL.VIV | character body / head model (37 morph targets of the head = facial shapes: base shape only) |
| 2 | D | emt.pose | M | 1,129,176 | 5834 | LEVEL.VIV | keyframe poses only unconverted clips play |
| 3 | D | emt.clip | M | 181,220 | 797 | LEVEL.VIV | character animation clip (header, SKEL, event stream) |
| 4 | D | abk.sample | M | 76,793 | 2 | 11VEHBNK.ABK | vehicle engines |
| 5 | P | sin.behaviour | M | 55,321 | 61 | LEVEL.VIV | behaviour script instance / symbol data decoded (disassembled); its logic is re-implemented by hand in the map script / data, not translated - fidelity of the p |
| 6 | D | bpd.effect_template | M | 50,640 | 211 | LEVEL.VIV | effect template (particle system by type: weapon / impact / explosion / ambient) |
| 7 | P | abk.aems | M | 34,262 | 13 | 11GUNBNK.ABK, 11IMPBNK.ABK, 11LOAD1.ABK, 11LOAD2.ABK, 11LOAD | AEMS event graph: converter walks aems_graph / bark_slots (module 15), one-shot sets (14); other modules / parameters (pitch / volume curves, randomisers) not c |
| 8 | P | cbs.behaviour | M | 33,820 | 61 | LEVEL.VIV | behaviour script bytecode decoded (disassembled); its logic is re-implemented by hand in the map script / data, not translated - fidelity of the port per class  |
| 9 | D | cls.hitshapes | M | 15,440 | 5 | LEVEL.VIV | 24 hit boxes per bone (easier on easy/medium); decoded, not converted: MOHAA's own hit locations; difficulty mapping unproven |
| 10 | D | mvd.motion | M | 7,728 | 1 | LEVEL.VIV | set-piece motion |
| 11 | D | bpd.BumpEnableTrigger | M | 4,144 | 28 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 12 | P | dat.weapbul | M | 4,068 | 1 | LEVEL.VIV | weapon / bullet sheet: entry names -> AI guns; damage / spread / rate per entry not applied |
| 13 | P | bpd.SoldierB_Roamer | M | 3,187 | 37 | LEVEL.VIV | emitted; 29/46 informative words read by the converter |
| 14 | P | bpd.AlliedSoldier_A | M | 1,312 | 15 | LEVEL.VIV | emitted; 28/45 informative words read by the converter |
| 15 | D | bpd.(kind 1) | M | 756 | 6 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 16 | D | sin.behaviour | M | 612 | 2 | LEVEL.VIV | behaviour script instance / symbol data decoded; the class is not ported |
| 17 | P | bpd.TransHangout_SoldierTalker1 | M | 502 | 6 | LEVEL.VIV | emitted; 30/46 informative words read by the converter |
| 18 | P | bpd.SoldierC_Roamer | M | 435 | 5 | LEVEL.VIV | emitted; 29/46 informative words read by the converter |
| 19 | D | cbs.behaviour | M | 388 | 2 | LEVEL.VIV | behaviour script bytecode decoded; the class is not ported |
| 20 | P | bpd.SoldierA_MachineGunNest | M | 243 | 3 | LEVEL.VIV | emitted; 30/45 informative words read by the converter |
| 21 | D | bpd.Navpoint | M | 148 | 1 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 22 | D | bpd.(kind 5) | M | 124 | 1 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 23 | P | bpd.Jeep_Driver | M | 90 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 26/43 informative words read |
| 24 | P | bpd.Jeep_Gunner | M | 89 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 27/44 informative words read |
| 25 | P | bpd.InterrogationOfficer | M | 89 | 1 | LEVEL.VIV | emitted; 31/48 informative words read by the converter |
| 26 | P | bpd.Jeep_Passenger | M | 89 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 28/45 informative words read |
| 27 | P | bpd.TankVehicle | M | 88 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 26/42 informative words read |
| 28 | P | bpd.InterrogationVictim | M | 85 | 1 | LEVEL.VIV | emitted; 28/44 informative words read by the converter |
| 29 | P | bpd.SoldierB_StayOnPath | M | 84 | 1 | LEVEL.VIV | emitted; 26/41 informative words read by the converter |
| 30 | P | bpd.Soldier_SayGetOutOfTheOpen | M | 84 | 1 | LEVEL.VIV | emitted; 31/47 informative words read by the converter |
| 31 | P | bpd.TransHangout_SoldierListener1 | M | 84 | 1 | LEVEL.VIV | emitted; 31/47 informative words read by the converter |
| 32 | P | bpd.SoldierA_StayOnPath | M | 84 | 1 | LEVEL.VIV | emitted; 27/42 informative words read by the converter |
| 33 | P | bpd.Soldier_SayTheyreAfterTheTanks | M | 83 | 1 | LEVEL.VIV | emitted; 32/48 informative words read by the converter |
| 34 | P | bpd.Soldier_SayIncoming | M | 81 | 1 | LEVEL.VIV | emitted; 30/45 informative words read by the converter |
| 35 | P | bpd.Soldier_SayPlanesAbove | M | 80 | 1 | LEVEL.VIV | emitted; 31/46 informative words read by the converter |
| 36 | P | bpd.AlliedSoldier_DeadGuy | M | 72 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 25/37 informative words read |
| 37 | D | xsh.loading | L | 1,147,024 | 1 | LOAD1_1.XSH | loading-screen image: MOHAA's loading screen shows instead |
| 38 | D | msh | L | 880,576 | 23 | LEVEL.VIV | object mesh |
| 39 | D | abk.sample | L | 825,061 | 74 | 11GUNBNK.ABK, 11IMPBNK.ABK, 11MOVBNK.ABK, 11VOCBNK.ABK | footsteps / foley |
| 40 | D | mpk.mesh | L | 550,144 | 10 | LEVEL.VIV | swap object part (0 intact, 1+ destroyed) |
| 41 | D | bpd.particle_sprite | L | 336,016 | 58 | LEVEL.VIV | particle sprite (smoke / spark / fire image) |
| 42 | D | xfn.font | L | 297,440 | 6 | LEVEL.VIV | bitmap font (subtitles / objectives / pause): MOHAA's fonts draw the converted text |
| 43 | D | xsh.hud | L | 112,384 | 27 | LEVEL.VIV | HUD / pause / controller image: MOHAA's own HUD and menus (pad prompts are console-only) |
| 44 | D | xsh.fx | L | 95,552 | 9 | LEVEL.VIV | effect sprite (muzzle flash / tracer / shadow / star ...) |
| 45 | D | tpk.texture | L | 84,016 | 2 | LEVEL.VIV | character / prop / weapon texture |
| 46 | D | xsh.decal | L | 82,640 | 5 | LEVEL.VIV | impact decal |
| 47 | D | xsh.hud_ammo | L | 75,328 | 8 | LEVEL.VIV | HUD ammo icon: MOHAA HUD |
| 48 | P | lfc.levelfile | L | 14,188 | 1 | LEVEL.VIV | character definitions + impact-decal table read; the other typed pairs (~half) not identified |
| 49 | D | dat.weapbul | L | 13,560 | 2 | LEVEL.VIV | easy / hard weapon sheets: same layout as medium; the mod uses its own skill scaling |
| 50 | D | cpt.texture | L | 9,408 | 1 | LEVEL.VIV | world texture |
| 51 | D | skl | L | 3,968 | 1 | LEVEL.VIV | skeleton |
| 52 | P | bpd.(kind 1) | L | 3,373 | 141 | LEVEL.VIV | emitted; 27/33 informative words read by the converter |
| 53 | P | bpd.(kind 5) | L | 2,528 | 109 | LEVEL.VIV | emitted; 16/20 informative words read by the converter |
| 54 | P | bpd.Health10 | L | 937 | 18 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 25/36 informative words read |
| 55 | P | bpd.BreakingWoodBoxSwap | L | 717 | 20 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 35/43 informative words read |
| 56 | P | bpd.GrenadeAmmo | L | 520 | 11 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 23/32 informative words read |
| 57 | P | bpd.Colt45Ammo | L | 416 | 9 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 24/33 informative words read |
| 58 | P | bpd.M1GarandAmmo | L | 369 | 8 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 26/35 informative words read |
| 59 | P | bpd.(kind 9) | L | 361 | 13 | LEVEL.VIV | emitted; 38/43 informative words read by the converter |
| 60 | P | bpd.MountedMachineGun | L | 322 | 6 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 36/50 informative words read |
| 61 | P | bpd.ExplodingBarrelSwap_1_1 | L | 321 | 8 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 31/39 informative words read |
| 62 | P | bpd.Health25 | L | 311 | 7 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 29/38 informative words read |
| 63 | P | bpd.LoadOneShotSound | L | 294 | 7 | LEVEL.VIV | emitted; 14/20 informative words read by the converter |
| 64 | P | bpd.FlyThrough_1_1 | L | 265 | 7 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 27/34 informative words read |
| 65 | P | bpd.Health50 | L | 252 | 5 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 21/30 informative words read |
| 66 | P | bpd.AmbienceTrigger | L | 244 | 5 | LEVEL.VIV | emitted; 19/29 informative words read by the converter |
| 67 | P | bpd.LandMineTriggerParent | L | 160 | 4 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 22/29 informative words read |
| 68 | P | bpd.JeepTire_1_1 | L | 147 | 4 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 20/26 informative words read |
| 69 | P | bpd.Rocket_1_1 | L | 96 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 25/35 informative words read |
| 70 | P | bpd.PlayFireLoopParent | L | 81 | 3 | LEVEL.VIV | emitted; 24/29 informative words read by the converter |
| 71 | P | bpd.Falling_BuldingPart_1_1 | L | 69 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 25/31 informative words read |
| 72 | P | bpd.FallingBomb_HitGround | L | 64 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 27/33 informative words read |
| 73 | P | bpd.Conversation | L | 55 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 18/28 informative words read |
| 74 | P | bpd.BarrelMolotovSwap | L | 53 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 33/44 informative words read |
| 75 | P | bpd.M1_1ResistanceDrop_Lid | L | 51 | 1 | LEVEL.VIV | emitted; 34/45 informative words read by the converter |
| 76 | P | bpd.DoorSwingCW | L | 50 | 1 | LEVEL.VIV | emitted; 33/44 informative words read by the converter |
| 77 | P | bpd.M1_1_Field_Phone | L | 49 | 1 | LEVEL.VIV | emitted; 24/33 informative words read by the converter |
| 78 | P | bpd.Colt45Weapon | L | 48 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 23/32 informative words read |
| 79 | P | bpd.GrenadeWeapon | L | 46 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 24/33 informative words read |
| 80 | P | bpd.M1GarandWeapon | L | 46 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 24/33 informative words read |
| 81 | P | bpd.M1_1_ClipBoard | L | 45 | 1 | LEVEL.VIV | emitted; 26/35 informative words read by the converter |
| 82 | P | bpd.MMGPoint | L | 42 | 3 | LEVEL.VIV | emitted; 16/18 informative words read by the converter |
| 83 | P | bpd.M1_1_WallExplosion | L | 42 | 1 | LEVEL.VIV | emitted; 30/38 informative words read by the converter |
| 84 | P | bpd.PathFinderTrigger | L | 40 | 2 | LEVEL.VIV | emitted; 18/21 informative words read by the converter |
| 85 | P | bpd.Player | L | 37 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 12/17 informative words read |
| 86 | P | bpd.AnimMoveMechLoop | L | 36 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 21/27 informative words read |
| 87 | P | bpd.JeepBody_1_1 | L | 35 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 22/28 informative words read |
| 88 | P | bpd.ObjectivePickUp | L | 35 | 1 | LEVEL.VIV | emitted; 22/28 informative words read by the converter |
| 89 | P | bpd.M1_1_ResistanceDropEmpty | L | 34 | 1 | LEVEL.VIV | emitted; 25/31 informative words read by the converter |
| 90 | P | bpd.M1_1_ResistanceDrop | L | 32 | 1 | LEVEL.VIV | emitted; 27/33 informative words read by the converter |
| 91 | P | bpd.(kind 10) | L | 32 | 2 | LEVEL.VIV | emitted; 28/31 informative words read by the converter |
| 92 | P | bpd.O22nnn | L | 26 | 1 | LEVEL.VIV | emitted; 24/27 informative words read by the converter |
| 93 | P | bpd.RemoteFakeDoorTrigger | L | 22 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 15/18 informative words read |
| 94 | P | bpd.MObjective_1_1 | L | 21 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 16/19 informative words read |
| 95 | P | bpd.StartBeachExplosionBig | L | 21 | 1 | LEVEL.VIV | emitted; 47/51 informative words read by the converter |
| 96 | P | bpd.BuildingExplosionParent | L | 19 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 19/22 informative words read |
| 97 | P | bpd.ProjectileGenerator | L | 19 | 1 | LEVEL.VIV | emitted; 25/28 informative words read by the converter |
| 98 | P | bpd.ProjectileGenerator_NoFlash_MG42Sound | L | 18 | 1 | LEVEL.VIV | emitted; 30/33 informative words read by the converter |
| 99 | U | cdb.rest | L (not visible) | 1,399,196 | 8 | COMP.VIV, LEVEL.VIV | collision spatial index / cell tree (not decoded; the engine builds its own BSP) |
| 100 | P | cpt.rest | L (not visible) | 189,660 | 8 | COMP.VIV, LEVEL.VIV | texture-record words other than 25/26/28/31, per-vertex packed normals, node ids, alignment |
| 101 | D | aem.eventsystem | L (not visible) | 5,844 | 1 | LEVEL.VIV | AEMS module / parameter table: decoded, the converter hard-codes the module numbers it needs |
| 102 | U | dat.other | L (not visible) | 4,628 | 1 | LEVEL.VIV | bsbifunc.dat: not decoded (behaviour-script builtin function table?) |
| 103 | P | emt.tables | L (not visible) | 3,661 | 1 | LEVEL.VIV | anim-id -> clip variant tables (weights / params partly decoded) + pose offset table |

### Anchor & Anvil (Frontline 1_3)

Excluded: DEFAULT.XBE (engine code, NA); the mission-1 briefing film is counted under Sealed Orders.

**Headline: 64.9%** of the player-visible disc data reaches the game (visible bytes, P credited by its decoded fraction; 77,117,794 visible bytes). Decoded at all (converted or not): 98.1% of all bytes. Visible unit types, each weighted equally: 69.0% (123 types). Split of the headline: audio 57.6% of 48,337,912 visible audio bytes, everything else 77.2% of 28,779,882.

Two headlines (raw = the audit as traced; real gaps = D / P / U rows covered by a RECORDED user approval, approvals.json, credited as reaching the game):

| headline | value | visible bytes reaching the game |
|---|---:|---:|
| raw | 64.9% | 50,025,057 |
| real gaps | 65.1% | 50,212,769 |

APPROVED (credited in the real-gaps headline):

| item | rows | missing bytes (visible) | proof |
|---|---:|---:|---|
| Frontline HUD / pause / controller images -> MOHAA's own HUD and menus | 35 | 187,712 | MEM frontline-port-byo-iso.md:19 - Scope (user 2026-11-08): keep OUR weapons/Armory/HUD/AI/coop systems |

DOUBTFUL (probably approved or user-named, but no written approval found - NOT credited):

| item | rows | missing bytes (visible) | why doubtful |
|---|---:|---:|---|
| Loading-screen images (disc stills; MOHAA's loading screen shows) | 1 | 1,147,024 | no written approval found: neither FIDELITY doc, DECISIONS.md (its 'Loading screens' entry is about the mod's own screens), 21-user-preferences.md nor the memory files mention the disc's loading images |
| Head morph targets: expressions + lip-sync shapes (inside dmf.character) | 2 | 1,807,972 | FL FIDELITY.md:884 records approval of the head SHAPES only ("expressions and lip-sync not used" is stated, not approved); FL FIDELITY.md:793 lists the lip-sync class as "queued after locomotion" (planned work); MEM frontline-port-byo-iso.md:31 engine rule "If the MOHAA engine can't do it, make it possible". The unit also carries the body mesh, so the morph share is not separable here |
| Bitmap fonts (subtitles / objectives / pause) -> MOHAA fonts | 6 | 297,440 | the 2026-11-08 scope names HUD, not fonts or subtitles; the objective-wording ruling (FL FIDELITY.md:904 "Keep ours it's fine") is about text, not the typeface |
| Frontline hit boxes -> MOHAA hit locations | 5 | 15,440 | no approval found; the audit note itself says the difficulty mapping is unproven |
| Frontline unused particle sprites (smoke / spark / fire images no converted emitter uses) | 59 | 357,456 | "Yes modern" (disc-missions-fidelity-first.md:60) approves our own smoke / fire / explosion VISUALS, but these rows are sprites no emitter uses, not identified one by one as smoke / fire, and sparks are outside that exception |
| Impact decals -> MOHAA marks (EA DecalType, FL xsh.decal) | 4 | 66,112 | contrary record: the no-stand-ins rule (disc-missions-fidelity-first.md:62) and the decal ports (FL FIDELITY.md:1024 S15, EA FIDELITY.md:543 C92) treat the disc's decals as the target; the audit note 'MOHAA's own marks kept' is not an approval |

| measure | total | C | D | P | U | NA |
|---|---:|---:|---:|---:|---:|---:|
| bytes | 79,112,396 | 62.95% | 9.48% | 1.26% | 1.35% | 24.96% |
| unit types | 146 | 25.34% | 8.90% | 58.90% | 1.37% | 5.48% |
| record / unit instances | 54,985 | 79.62% | 13.07% | 1.74% | 0.02% | 5.55% |

Remaining gaps (D / P / U), ranked by player impact then missing bytes:

| # | class | type | impact | missing bytes | instances | files | note |
|---:|---|---|---|---:|---:|---|---|
| 1 | D | dmf.character | M | 1,807,972 | 2 | LEVEL.VIV | character body / head model (37 morph targets of the head = facial shapes: base shape only) |
| 2 | D | emt.pose | M | 1,128,920 | 5958 | LEVEL.VIV | keyframe poses only unconverted clips play |
| 3 | D | emt.clip | M | 233,904 | 756 | LEVEL.VIV | character animation clip (header, SKEL, event stream) |
| 4 | P | cbs.behaviour | M | 101,771 | 77 | LEVEL.VIV | behaviour script bytecode decoded (disassembled); its logic is re-implemented by hand in the map script / data, not translated - fidelity of the port per class  |
| 5 | P | sin.behaviour | M | 92,950 | 77 | LEVEL.VIV | behaviour script instance / symbol data decoded (disassembled); its logic is re-implemented by hand in the map script / data, not translated - fidelity of the p |
| 6 | D | bpd.effect_template | M | 51,840 | 216 | LEVEL.VIV | effect template (particle system by type: weapon / impact / explosion / ambient) |
| 7 | P | abk.aems | M | 26,566 | 10 | 13GUNBNK.ABK, 13IMPBNK.ABK, 13LOAD1.ABK, 13LOAD2.ABK, 13LOAD | AEMS event graph: converter walks aems_graph / bark_slots (module 15), one-shot sets (14); other modules / parameters (pitch / volume curves, randomisers) not c |
| 8 | D | cls.hitshapes | M | 15,440 | 5 | LEVEL.VIV | 24 hit boxes per bone (easier on easy/medium); decoded, not converted: MOHAA's own hit locations; difficulty mapping unproven |
| 9 | P | dat.weapbul | M | 4,068 | 1 | LEVEL.VIV | weapon / bullet sheet: entry names -> AI guns; damage / spread / rate per entry not applied |
| 10 | D | mvd.motion | M | 3,888 | 1 | LEVEL.VIV | set-piece motion |
| 11 | P | bpd.SoldierB_Roamer | M | 1,407 | 16 | LEVEL.VIV | emitted; 28/45 informative words read by the converter |
| 12 | P | bpd.SoldierA_Defender | M | 1,311 | 15 | LEVEL.VIV | emitted; 29/46 informative words read by the converter |
| 13 | D | sin.behaviour | M | 992 | 3 | LEVEL.VIV | behaviour script instance / symbol data decoded; the class is not ported |
| 14 | P | bpd.SoldierA_Roamer | M | 853 | 10 | LEVEL.VIV | emitted; 29/46 informative words read by the converter |
| 15 | D | bpd.FalseSubSkin | M | 688 | 4 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 16 | P | bpd.SoldierC_Defender | M | 609 | 7 | LEVEL.VIV | emitted; 29/46 informative words read by the converter |
| 17 | D | bpd.(kind 5) | M | 580 | 5 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 18 | D | cbs.behaviour | M | 552 | 3 | LEVEL.VIV | behaviour script bytecode decoded; the class is not ported |
| 19 | P | bpd.SoldierA_Guard | M | 496 | 6 | LEVEL.VIV | emitted; 29/45 informative words read by the converter |
| 20 | P | bpd.SoldierA_Balcony | M | 409 | 5 | LEVEL.VIV | emitted; 28/43 informative words read by the converter |
| 21 | P | bpd.Worker_Soldier_ScrewDriver | M | 345 | 4 | LEVEL.VIV | emitted; 33/50 informative words read by the converter |
| 22 | P | bpd.SoldierB_Guard | M | 344 | 4 | LEVEL.VIV | emitted; 29/46 informative words read by the converter |
| 23 | P | bpd.EnemyCornerAmbush_Right | M | 335 | 4 | LEVEL.VIV | emitted; 30/46 informative words read by the converter |
| 24 | P | bpd.SoldierB_Defender | M | 335 | 4 | LEVEL.VIV | emitted; 30/46 informative words read by the converter |
| 25 | P | bpd.Worker_Soldier_WallPanel | M | 319 | 4 | LEVEL.VIV | emitted; 31/46 informative words read by the converter |
| 26 | P | bpd.Worker_Soldier_Hammer | M | 274 | 3 | LEVEL.VIV | emitted; 31/49 informative words read by the converter |
| 27 | P | bpd.EnemyCornerAmbush_Left | M | 262 | 3 | LEVEL.VIV | emitted; 30/47 informative words read by the converter |
| 28 | D | bpd.(kind 1) | M | 240 | 2 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 29 | P | bpd.LeaningTableNazi | M | 198 | 2 | LEVEL.VIV | emitted; 27/46 informative words read by the converter |
| 30 | P | bpd.SoldierC_Guard | M | 179 | 2 | LEVEL.VIV | emitted; 27/44 informative words read by the converter |
| 31 | P | bpd.Talk_Generic | M | 177 | 2 | LEVEL.VIV | emitted; 25/41 informative words read by the converter |
| 32 | P | bpd.SoldierA_StayOnPath | M | 170 | 2 | LEVEL.VIV | emitted; 29/45 informative words read by the converter |
| 33 | P | bpd.SoldierC_Roamer | M | 170 | 2 | LEVEL.VIV | emitted; 28/44 informative words read by the converter |
| 34 | P | bpd.SoldierA_Platform | M | 161 | 2 | LEVEL.VIV | emitted; 30/45 informative words read by the converter |
| 35 | P | bpd.SoldierB_Platform | M | 158 | 2 | LEVEL.VIV | emitted; 30/45 informative words read by the converter |
| 36 | D | bpd.MP40Weapon | M | 156 | 1 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 37 | D | bpd.Navpoint | M | 144 | 1 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 38 | P | bpd.EnemyLowObjAmbush | M | 82 | 1 | LEVEL.VIV | emitted; 28/43 informative words read by the converter |
| 39 | P | bpd.Worker_Supervisor | M | 82 | 1 | LEVEL.VIV | emitted; 28/43 informative words read by the converter |
| 40 | D | abk.sample | L | 1,161,911 | 86 | 13GUNBNK.ABK, 13IMPBNK.ABK, 13MOVBNK.ABK, 13VOCBNK.ABK | footsteps / foley |
| 41 | D | xsh.loading | L | 1,147,024 | 1 | LOAD1_3.XSH | loading-screen image: MOHAA's loading screen shows instead |
| 42 | D | msh | L | 574,896 | 21 | LEVEL.VIV | object mesh |
| 43 | D | xsh.fx | L | 357,872 | 10 | LEVEL.VIV | effect sprite (muzzle flash / tracer / shadow / star ...) |
| 44 | D | bpd.particle_sprite | L | 357,456 | 59 | LEVEL.VIV | particle sprite (smoke / spark / fire image) |
| 45 | D | xfn.font | L | 297,440 | 6 | LEVEL.VIV | bitmap font (subtitles / objectives / pause): MOHAA's fonts draw the converted text |
| 46 | D | xsh.hud | L | 112,384 | 27 | LEVEL.VIV | HUD / pause / controller image: MOHAA's own HUD and menus (pad prompts are console-only) |
| 47 | D | tpk.texture | L | 84,016 | 2 | LEVEL.VIV | character / prop / weapon texture |
| 48 | D | xsh.hud_ammo | L | 75,328 | 8 | LEVEL.VIV | HUD ammo icon: MOHAA HUD |
| 49 | D | xsh.decal | L | 66,112 | 4 | LEVEL.VIV | impact decal |
| 50 | P | lfc.levelfile | L | 15,664 | 1 | LEVEL.VIV | character definitions + impact-decal table read; the other typed pairs (~half) not identified |
| 51 | D | dat.weapbul | L | 13,560 | 2 | LEVEL.VIV | easy / hard weapon sheets: same layout as medium; the mod uses its own skill scaling |
| 52 | D | skl | L | 3,968 | 1 | LEVEL.VIV | skeleton |
| 53 | P | bpd.(kind 1) | L | 2,262 | 154 | LEVEL.VIV | emitted; 31/35 informative words read by the converter |
| 54 | P | bpd.(kind 5) | L | 1,717 | 251 | LEVEL.VIV | emitted; 16/17 informative words read by the converter |
| 55 | P | bpd.BreakingWoodBoxSwap | L | 1,444 | 39 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 33/41 informative words read |
| 56 | P | bpd.ExplodingBarrelSwap_1_1 | L | 924 | 18 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 32/43 informative words read |
| 57 | P | bpd.(kind 9) | L | 790 | 27 | LEVEL.VIV | emitted; 36/41 informative words read by the converter |
| 58 | P | bpd.Health10 | L | 604 | 12 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 21/30 informative words read |
| 59 | P | bpd.MP40Ammo | L | 563 | 12 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 23/32 informative words read |
| 60 | P | bpd.ExplodingBarrelCascadable | L | 534 | 10 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 31/42 informative words read |
| 61 | P | bpd.StickGrenadeAmmo | L | 505 | 11 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 25/34 informative words read |
| 62 | P | bpd.Springfield03Ammo | L | 498 | 10 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 25/35 informative words read |
| 63 | P | bpd.PhantomExplosion | L | 417 | 13 | LEVEL.VIV | emitted; 18/23 informative words read by the converter |
| 64 | P | bpd.Health50 | L | 358 | 7 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 23/33 informative words read |
| 65 | P | bpd.Health25 | L | 302 | 6 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 21/30 informative words read |
| 66 | P | bpd.AmbienceTrigger | L | 272 | 7 | LEVEL.VIV | emitted; 15/21 informative words read by the converter |
| 67 | P | bpd.CraneBridgeDropCrate_1_3 | L | 249 | 8 | LEVEL.VIV | emitted; 28/34 informative words read by the converter |
| 68 | P | bpd.DemoChargePlaced_1_3_SupplyTruck | L | 239 | 4 | LEVEL.VIV | emitted; 33/46 informative words read by the converter |
| 69 | D | som | L | 200 | 1 | LEVEL.VIV | sound map (prop sounds SOMI / anim sounds SOMA) |
| 70 | P | bpd.ThrobbingBox | L | 196 | 4 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 33/44 informative words read |
| 71 | P | bpd.M1_3_FuelTruckBlownPARTS | L | 169 | 5 | LEVEL.VIV | emitted; 25/31 informative words read by the converter |
| 72 | P | bpd.DirectDamageTrigger_Active | L | 163 | 3 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 20/30 informative words read |
| 73 | P | bpd.LoadOneShotSound | L | 160 | 4 | LEVEL.VIV | emitted; 15/21 informative words read by the converter |
| 74 | P | bpd.SubExplosionNoFire | L | 144 | 6 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 22/26 informative words read |
| 75 | P | bpd.DoorSwingCCW | L | 131 | 3 | LEVEL.VIV | emitted; 32/41 informative words read by the converter |
| 76 | P | bpd.PlaySoundLoop_1_3_Fire | L | 131 | 4 | LEVEL.VIV | emitted; 24/30 informative words read by the converter |
| 77 | P | bpd.GenericSwapNoFX | L | 131 | 4 | LEVEL.VIV | emitted; 25/31 informative words read by the converter |
| 78 | P | bpd.M1_3_FuelTruckRunning | L | 126 | 4 | LEVEL.VIV | emitted; 29/35 informative words read by the converter |
| 79 | P | bpd.MountedMachineGun | L | 108 | 3 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 26/33 informative words read |
| 80 | P | bpd.M1_3_FuelTruckBlownSMALL | L | 101 | 3 | LEVEL.VIV | emitted; 26/32 informative words read by the converter |
| 81 | P | bpd.PathFinderTrigger | L | 95 | 5 | LEVEL.VIV | emitted; 19/22 informative words read by the converter |
| 82 | P | bpd.SniperCaseLidOpen1_3 | L | 95 | 1 | LEVEL.VIV | emitted; 28/48 informative words read by the converter |
| 83 | P | bpd.MovingMechOnPath_1_3_Vehicle | L | 94 | 3 | LEVEL.VIV | emitted; 29/35 informative words read by the converter |
| 84 | P | bpd.ExplodingBarrel | L | 93 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 25/34 informative words read |
| 85 | P | bpd.Alarm_ParentScript | L | 90 | 2 | LEVEL.VIV | emitted; 30/39 informative words read by the converter |
| 86 | P | bpd.M1_3_FirstUboat | L | 90 | 3 | LEVEL.VIV | emitted; 29/35 informative words read by the converter |
| 87 | P | bpd.Conversation | L | 81 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 19/26 informative words read |
| 88 | P | bpd.AnimMoveMechLoop | L | 68 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 24/30 informative words read |
| 89 | P | bpd.M1_3_FuelTruckBlownBIG | L | 66 | 2 | LEVEL.VIV | emitted; 26/32 informative words read by the converter |
| 90 | P | bpd.PlaySoundStartOnce | L | 65 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 21/27 informative words read |
| 91 | P | bpd.CraneHoist1_3 | L | 60 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 28/34 informative words read |
| 92 | P | bpd.Colt45Weapon | L | 51 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 19/28 informative words read |
| 93 | P | bpd.SubExplosionWithFire | L | 49 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 22/26 informative words read |
| 94 | P | bpd.ExplosionTrigger_LgFire | L | 48 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 20/24 informative words read |
| 95 | P | bpd.M1_3_TimetableRoster | L | 46 | 1 | LEVEL.VIV | emitted; 27/36 informative words read by the converter |
| 96 | P | bpd.OverHeadDoor_1_3 | L | 42 | 1 | LEVEL.VIV | emitted; 27/35 informative words read by the converter |
| 97 | P | bpd.MMGPoint | L | 40 | 3 | LEVEL.VIV | emitted; 17/19 informative words read by the converter |
| 98 | P | bpd.Player | L | 35 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 13/18 informative words read |
| 99 | P | bpd.DoorTrigger_1_3_Warehouse | L | 35 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 22/28 informative words read |
| 100 | P | bpd.M1_3_SniperCaseEmpty | L | 34 | 1 | LEVEL.VIV | emitted; 23/29 informative words read by the converter |
| 101 | P | bpd.AnimMoveMechNoDie_1_3_FallingWalkway | L | 33 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 28/34 informative words read |
| 102 | P | bpd.UboatSink2 | L | 33 | 1 | LEVEL.VIV | emitted; 23/29 informative words read by the converter |
| 103 | P | bpd.M1_3_SniperCaseStage2 | L | 33 | 1 | LEVEL.VIV | emitted; 26/32 informative words read by the converter |
| 104 | P | bpd.GenericDestructableByOthers | L | 32 | 1 | LEVEL.VIV | emitted; 29/35 informative words read by the converter |
| 105 | P | bpd.Springfield03Weapon_1_3 | L | 30 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 32/38 informative words read |
| 106 | P | bpd.StartParticleOnBlowUP | L | 28 | 1 | LEVEL.VIV | emitted; 42/47 informative words read by the converter |
| 107 | P | bpd.StartPtclDelayedInactive | L | 26 | 1 | LEVEL.VIV | emitted; 48/53 informative words read by the converter |
| 108 | P | bpd.SubExplosionWaterBlast | L | 23 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 23/27 informative words read |
| 109 | P | bpd.RemoteFakeDoorTrigger | L | 22 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 15/18 informative words read |
| 110 | P | bpd.MObjective_1_3 | L | 20 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 18/21 informative words read |
| 111 | P | bpd.LockedDoorTrigger | L | 18 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 22/25 informative words read |
| 112 | U | cdb.rest | L (not visible) | 1,061,716 | 9 | COMP.VIV, LEVEL.VIV | collision spatial index / cell tree (not decoded; the engine builds its own BSP) |
| 113 | P | cpt.rest | L (not visible) | 145,098 | 9 | COMP.VIV, LEVEL.VIV | texture-record words other than 25/26/28/31, per-vertex packed normals, node ids, alignment |
| 114 | D | aem.eventsystem | L (not visible) | 5,844 | 1 | LEVEL.VIV | AEMS module / parameter table: decoded, the converter hard-codes the module numbers it needs |
| 115 | U | dat.other | L (not visible) | 4,628 | 1 | LEVEL.VIV | bsbifunc.dat: not decoded (behaviour-script builtin function table?) |
| 116 | P | emt.tables | L (not visible) | 3,642 | 1 | LEVEL.VIV | anim-id -> clip variant tables (weights / params partly decoded) + pose offset table |
