
### Their Dying Breath (European Assault 1_11)

Excluded: DEFAULT.XBE (engine code, NA) and the opt-in film RUSMINTR.VP6 (6,639,528 bytes, C).

**Headline: 62.9%** of the player-visible disc data reaches the game (visible bytes, P credited by its decoded fraction; 77,682,179 visible bytes). Decoded at all (converted or not): 99.2% of all bytes. Visible unit types, each weighted equally: 42.0% (131 types). Split of the headline: audio 56.2% of 52,658,167 visible audio bytes, everything else 76.8% of 25,024,012.

Two headlines (raw = the audit as traced; real gaps = D / P / U rows covered by a RECORDED user approval, approvals.json, credited as reaching the game):

| headline | value | visible bytes reaching the game |
|---|---:|---:|
| raw | 62.9% | 48,839,443 |
| real gaps | 64.3% | 49,977,606 |

APPROVED (credited in the real-gaps headline):

| item | rows | missing bytes (visible) | proof |
|---|---:|---:|---|
| EA bare-tree card 5~LX -> Spearhead HD winter shrub card | 1 | 87,520 | C:/mohaa-coop-dev/docs/tools/ea/ea_texmap.json:4 - "[look 2026-11-13, user-approved 'Yes upgrade']"; EA FIDELITY.md:284 row U4 |
| EA frozen river SAZk -> HD Project frozenriver | 1 | 65,888 | MEM disc-missions-fidelity-first.md:62 - user 2026-11-24 "Keep HD": the HD upgrades incl. DB snow/ice/river (texmap entry: ea_texmap.json:23) |
| EA HUD / menu images, HUD sprites and strip -> MOHAA's own HUD | 35 | 442,388 | MEM frontline-port-byo-iso.md:19 (keep OUR ... HUD) + :25 - EA under the same rules: "Same rules apply as for MOH Frontline" |
| Loading-screen images (disc stills; MOHAA's loading screen shows) | 4 | 529,536 | User 2026-12-01 in session 62f7348a, answering the doubtful list (loading screens, facial expressions + lip-sync, fonts, FL hit boxes, EA ragdolls, EA player gun stats): "I'm good with the approved changes" |
| Bitmap fonts (subtitles / objectives / pause) -> MOHAA fonts | 2 | 80 | User 2026-12-01 in session 62f7348a, answering the doubtful list (loading screens, facial expressions + lip-sync, fonts, FL hit boxes, EA ragdolls, EA player gun stats): "I'm good with the approved changes" |
| EA ragdoll physics -> MOHAA death animations | 22 | 6,236 | User 2026-12-01 in session 62f7348a, answering the doubtful list (loading screens, facial expressions + lip-sync, fonts, FL hit boxes, EA ragdolls, EA player gun stats): "I'm good with the approved changes" |
| EA player weapon definitions (PlayerWeaponType fields not decoded) | 6 | 6,514 | User 2026-12-01 in session 62f7348a, answering the doubtful list (loading screens, facial expressions + lip-sync, fonts, FL hit boxes, EA ragdolls, EA player gun stats): "I'm good with the approved changes" |

DOUBTFUL (probably approved or user-named, but no written approval found - NOT credited):

| item | rows | missing bytes (visible) | why doubtful |
|---|---:|---:|---|
| Impact decals -> MOHAA marks (EA DecalType, FL xsh.decal) | 7 | 952 | contrary record: the no-stand-ins rule (disc-missions-fidelity-first.md:62) and the decal ports (FL FIDELITY.md:1024 S15, EA FIDELITY.md:543 C92) treat the disc's decals as the target; the audit note 'MOHAA's own marks kept' is not an approval |
| EA tex.world, the other 52 rows (1.77 MB, 'no converted draw uses') | 52 | 1,773,024 | only 5~LX and SAZk are texmap replacements; the rest are textures no converted draw uses (unused LOD / variant?) - no approval applies. NOTE: the raw gap table's tex.world row shows the texmap note for the whole group (longest note wins), which overstates the approved part |

| measure | total | C | D | P | U | NA |
|---|---:|---:|---:|---:|---:|---:|
| bytes | 82,575,108 | 58.95% | 10.30% | 0.44% | 0.52% | 29.79% |
| unit types | 159 | 20.13% | 4.40% | 42.14% | 20.13% | 13.21% |
| record / unit instances | 10,657 | 41.65% | 7.38% | 32.94% | 3.43% | 14.59% |

Remaining gaps (D / P / U), ranked by player impact then missing bytes:

| # | class | type | impact | missing bytes | instances | files | note |
|---:|---|---|---|---:|---:|---|---|
| 1 | D | ast.stream | M | 2,712,772 | 4 | STR.AST | streamed speech / sound not converted: its Audio.ubr event is named by no level record (engine / AI / weapon / UI driven) |
| 2 | D | bank.sample | M | 562,514 | 74 | L2.ABK, L4.ABK, SCR.ABK | sample not decoded: its Audio.ubr event is named by no level record (engine / AI / weapon / UI driven) |
| 3 | U | FileTypeAnimationGraph | M | 247,720 | 50 | LEVEL_A.STR | animation state graphs (which clip when); MOHAA's AI state machine picks clips; graph ids named only |
| 4 | P | ubr.record | M | 34,276 | 2349 | AUDIO.UBR | UBER sound-event table: alias / sample / bank / volume / pitch / falloff read by name; other fields unknown |
| 5 | U | TacticsListType | M | 412 | 8 | LEVEL_A.STR | AI tactics lists (Tactic_Vehicle_Default etc.): not decoded |
| 6 | D | tex.world | L | 1,926,432 | 54 | LEVEL_A.STR | replaced by a stock / mod texture (ea_texmap.json, user-approved look change) |
| 7 | D | anim.clip | L | 1,326,116 | 488 | LEVEL_A.STR | clip not mapped to any MOHAA animation (stock clip plays instead) |
| 8 | D | loading.xsh | L | 529,536 | 4 | LOADING.VIV | loading-screen image (SHPX, decodable by shpx.py); MOHAA shows its own loading screen |
| 9 | D | tex.hud | L | 441,728 | 23 | LEVEL_A.STR | HUD / menu image (decodable); MOHAA HUD |
| 10 | D | tex.object | L | 264,784 | 2 | LEVEL_A.STR | texture no converted draw uses (or an unused LOD / variant) |
| 11 | D | model.88c9c893 | L | 254,464 | 12 | LEVEL_A.STR | model decodable but not converted (LOD / unused variant / third-person NPC weapon) |
| 12 | D | model.9f300526 | L | 188,848 | 3 | LEVEL_A.STR | model decodable but not converted (LOD / unused variant / third-person NPC weapon) |
| 13 | U | f1b3b91f | L | 88,192 | 2 | LEVEL_A.STR | EAGL64 attachments without SHPX (runtime texture data?), not identified |
| 14 | D | tex.particle | L | 87,088 | 19 | LEVEL_A.STR | particle texture of a definition never placed |
| 15 | D | sob.mesh | L | 76,332 | 22 | LEVEL_A.STR | smart-object mesh no record places |
| 16 | D | ProcParticleType | L | 47,832 | 34 | LEVEL_A.STR | particle system never placed by the converter (event/package only) |
| 17 | D | model.c602c263 | L | 47,232 | 4 | LEVEL_A.STR | model decodable but not converted (LOD / unused variant / third-person NPC weapon) |
| 18 | D | model.6b6e6d02 | L | 28,864 | 2 | LEVEL_A.STR | model decodable but not converted (LOD / unused variant / third-person NPC weapon) |
| 19 | P | db.SquadObjective_New | L | 27,960 | 153 | LEVEL_A.STR | records of class SquadObjective_New |
| 20 | U | 7935ddec | L | 25,288 | 7 | LEVEL_A.STR | per-object skeletons (gun rigs JO_bolt/JO_mag, a player-arms rig, a grenade, a flag): layout not decoded; guns use the skin-weight bone ids instead |
| 21 | P | db.NPCSpawnPoint | L | 20,493 | 90 | LEVEL_A.STR | records of class NPCSpawnPoint |
| 22 | P | db.header+schemas+irradiance | L | 15,186 | 1 | LEVEL_A.STR | DB header, class schemas (easchema: decoded), SH9 irradiance probes (eairrad: converted), rest unparsed |
| 23 | U | BoxCollisionType | L | 13,732 | 82 | LEVEL_A.STR | per-object physics collision; world .cdb + mesh clips stand in |
| 24 | U | 97d07bbc | L | 10,984 | 1 | LEVEL_A.STR | Panzer wheel / track rig (JO_WHEEL_*, JO_FX_TRACKDUST_*): not decoded; our Panzer drives without wheel / track motion or track dust |
| 25 | P | SOBStateType | L | 9,304 | 48 | LEVEL_A.STR | smart-object states: destroyed variants / hinges ported via eavm messages; state fields not decoded [frac 0.5 = estimate, fields not enumerated] |
| 26 | U | c2089615 | L | 9,012 | 1 | LEVEL_A.STR | PBSP_HEADER block (a BSP of some kind), not identified |
| 27 | P | db.ICSPoint | L | 8,069 | 31 | LEVEL_A.STR | records of class ICSPoint |
| 28 | P | PlayerWeaponType | L | 6,514 | 6 | LEVEL_A.STR | definition block (eadefs layout) |
| 29 | D | string.en | L | 6,436 | 34 | STRINGS.VIV | English line decoded (eastrings) but not in any converted script |
| 30 | U | RuntimeRigDefinitionType | L | 6,360 | 37 | LEVEL_A.STR | RULE ANCHOR MISSING -> U: rig definitions: cover entries named (EA_NAV); ICS / scene rig definitions not decoded |
| 31 | U | ConvexHullCollisionType | L | 5,712 | 4 | LEVEL_A.STR | per-object physics collision; not decoded |
| 32 | P | db.SquadDefinition | L | 5,277 | 84 | LEVEL_A.STR | records of class SquadDefinition |
| 33 | P | db.Action_CreateParticle | L | 4,928 | 154 | LEVEL_A.STR | records of class Action_CreateParticle |
| 34 | P | db.BasicTrigger | L | 4,218 | 67 | LEVEL_A.STR | records of class BasicTrigger |
| 35 | P | EnemyWeaponType | L | 4,047 | 11 | LEVEL_A.STR | definition block (eadefs layout) |
| 36 | U | RagdollConstraintInfoType | L | 3,440 | 10 | LEVEL_A.STR | ragdoll physics; MOHAA death animations instead |
| 37 | U | AnimObjectType | L | 3,360 | 8 | LEVEL_A.STR | skeletal anim objects, not identified (EA_PROGRESS #20) |
| 38 | P | ArchetypeType | L | 3,354 | 13 | LEVEL_A.STR | definition block (eadefs layout) |
| 39 | P | db.SoundDefTrigger | L | 3,171 | 44 | LEVEL_A.STR | records of class SoundDefTrigger |
| 40 | P | StaticObjectType | L | 2,906 | 28 | LEVEL_A.STR | definition block (eadefs layout) |
| 41 | U | RagdollRigidBodyInfoType | L | 2,728 | 11 | LEVEL_A.STR | ragdoll physics; MOHAA death animations instead |
| 42 | P | SmartObjectType | L | 2,716 | 30 | LEVEL_A.STR | smart-object definitions: .sob path / breakable used; other fields unknown [frac 0.5 = estimate, fields not enumerated] |
| 43 | U | RuntimeRigEntryDefinitionType | L | 2,520 | 45 | LEVEL_A.STR | rig entry animations: type name only (CRC), layout not decoded |
| 44 | P | db.BloomTrigger | L | 2,294 | 37 | LEVEL_A.STR | records of class BloomTrigger |
| 45 | U | RuntimeRigExitDefinitionType | L | 2,072 | 37 | LEVEL_A.STR | rig exit animations: type name only (CRC), layout not decoded |
| 46 | U | LevelSpecificDataType | L | 1,976 | 1 | LEVEL_A.STR | RULE ANCHOR MISSING -> U: nemesis name used; Amb1_2a.asf + ~50 tuning numbers unidentified |
| 47 | U | 8bf31679 | L | 1,968 | 1 | LEVEL_A.STR | skeleton-like joint table (JO_head .. JO_ankle): not decoded |
| 48 | P | db.WeaponPowerup | L | 1,933 | 40 | LEVEL_A.STR | records of class WeaponPowerup |
| 49 | U | CustomCollisionType | L | 1,932 | 23 | LEVEL_A.STR | per-object physics collision; not decoded |
| 50 | P | db.Action_PlaySound | L | 1,890 | 30 | LEVEL_A.STR | records of class Action_PlaySound |
| 51 | P | db.MMGPoint | L | 1,755 | 9 | LEVEL_A.STR | records of class MMGPoint |
| 52 | P | db.PlayerTuning | L | 1,708 | 1 | LEVEL_A.STR | records of class PlayerTuning |
| 53 | P | SOBStateTransitionType | L | 1,270 | 23 | LEVEL_A.STR | state transitions: only the destroy / open transitions ported [frac 0.5 = estimate, fields not enumerated] |
| 54 | P | db.Dispatcher | L | 1,172 | 29 | LEVEL_A.STR | records of class Dispatcher |
| 55 | U | RuntimeRigTemplateType | L | 1,120 | 4 | LEVEL_A.STR | rig templates: not decoded |
| 56 | P | db.SoundDialogueTrigger | L | 1,103 | 11 | LEVEL_A.STR | records of class SoundDialogueTrigger |
| 57 | P | ThrownBulletType | L | 1,098 | 5 | LEVEL_A.STR | definition block (eadefs layout) |
| 58 | P | db.SoundMusicTrigger | L | 1,019 | 10 | LEVEL_A.STR | records of class SoundMusicTrigger |
| 59 | P | db.MissionObjective | L | 1,001 | 6 | LEVEL_A.STR | records of class MissionObjective |
| 60 | P | db.GagTrigger | L | 990 | 18 | LEVEL_A.STR | records of class GagTrigger |
| 61 | D | DecalType | L | 952 | 7 | LEVEL_A.STR | impact decals (size 4-30 cm, texture ids) decoded; MOHAA's own marks kept |
| 62 | P | db.SoundOcclusionTrigger | L | 900 | 10 | LEVEL_A.STR | records of class SoundOcclusionTrigger |
| 63 | P | db.IrradianceVolumeTrigger | L | 850 | 17 | LEVEL_A.STR | records of class IrradianceVolumeTrigger |
| 64 | P | db.DemoCharge | L | 806 | 5 | LEVEL_A.STR | records of class DemoCharge |
| 65 | P | ProjectileBulletType | L | 780 | 13 | LEVEL_A.STR | definition block (eadefs layout) |
| 66 | P | db.SoundBusTrigger | L | 589 | 12 | LEVEL_A.STR | records of class SoundBusTrigger |
| 67 | P | db.SoundVarietyAsyncTrigger | L | 589 | 6 | LEVEL_A.STR | records of class SoundVarietyAsyncTrigger |
| 68 | P | db.Counter | L | 545 | 11 | LEVEL_A.STR | records of class Counter |
| 69 | U | SpriteType | L | 540 | 11 | LEVEL_A.STR | HUD sprites; MOHAA HUD |
| 70 | P | db.SmartObject | L | 504 | 19 | LEVEL_A.STR | records of class SmartObject |
| 71 | P | VehicleType | L | 491 | 1 | LEVEL_A.STR | definition block (eadefs layout) |
| 72 | P | db.AmbienceTrigger | L | 478 | 5 | LEVEL_A.STR | records of class AmbienceTrigger |
| 73 | P | db.BasicTimer | L | 468 | 8 | LEVEL_A.STR | records of class BasicTimer |
| 74 | P | db.TreadedVehicle | L | 357 | 3 | LEVEL_A.STR | records of class TreadedVehicle |
| 75 | P | db.Action_Fade | L | 306 | 4 | LEVEL_A.STR | records of class Action_Fade |
| 76 | U | SOBHitPointThresholdType | L | 300 | 5 | LEVEL_A.STR | RULE ANCHOR MISSING -> U: damage thresholds; SOBMinimumHits ported |
| 77 | P | db.SX_tomb_CrossA | L | 288 | 6 | LEVEL_A.STR | records of class SX_tomb_CrossA |
| 78 | P | db.SX_tomb_Reg_fat | L | 288 | 6 | LEVEL_A.STR | records of class SX_tomb_Reg_fat |
| 79 | P | db.SX_tomb_Reg_thin | L | 288 | 6 | LEVEL_A.STR | records of class SX_tomb_Reg_thin |
| 80 | U | MMGDefinitionType | L | 240 | 2 | LEVEL_A.STR | definition block (eadefs layout) |
| 81 | P | db.WeatherExteriorTrigger | L | 236 | 5 | LEVEL_A.STR | records of class WeatherExteriorTrigger |
| 82 | P | db.ObjectiveBead | L | 219 | 3 | LEVEL_A.STR | records of class ObjectiveBead |
| 83 | D | dsp.fx | L | 216 | 1 | AUDIOFX0.FX | two DSP chains (delay + reverb) decoded in EA_PROGRESS #20, not ported: MOHAA reverb = EAX presets, coop_autoReverb sets the environment [PROV] |
| 84 | U | ProjectorType | L | 216 | 1 | LEVEL_A.STR | npcshadow projector (blob shadows); not ported |
| 85 | P | db.GagDialogueTrigger | L | 155 | 2 | LEVEL_A.STR | records of class GagDialogueTrigger |
| 86 | U | PlayerArmsType | L | 120 | 1 | LEVEL_A.STR | first-person arms definition; MOHAA view arms |
| 87 | U | StripType | L | 120 | 1 | LEVEL_A.STR | HUD strip; MOHAA HUD |
| 88 | P | db.CreativeRigPoint | L | 116 | 1 | LEVEL_A.STR | records of class CreativeRigPoint |
| 89 | P | db.Player | L | 107 | 1 | LEVEL_A.STR | records of class Player |
| 90 | P | db.DirectDamageTrigger | L | 101 | 2 | LEVEL_A.STR | records of class DirectDamageTrigger |
| 91 | P | db.AnimLightDef | L | 99 | 2 | LEVEL_A.STR | records of class AnimLightDef |
| 92 | P | db.Action_CameraShake | L | 96 | 3 | LEVEL_A.STR | records of class Action_CameraShake |
| 93 | P | db.S_FX_2x15x5_DamageDetectionVolume | L | 80 | 1 | LEVEL_A.STR | records of class S_FX_2x15x5_DamageDetectionVolume |
| 94 | U | FontType | L | 80 | 2 | LEVEL_A.STR | fonts; MOHAA fonts |
| 95 | P | db.Action_Explosion | L | 79 | 5 | LEVEL_A.STR | records of class Action_Explosion |
| 96 | P | db.Action_ChangeGPSBehavior | L | 76 | 4 | LEVEL_A.STR | records of class Action_ChangeGPSBehavior |
| 97 | P | db.FogTrigger | L | 75 | 1 | LEVEL_A.STR | records of class FogTrigger |
| 98 | P | db.DynamicLight_Generic | L | 69 | 1 | LEVEL_A.STR | records of class DynamicLight_Generic |
| 99 | U | RagdollDefinitionType | L | 68 | 1 | LEVEL_A.STR | ragdoll physics |
| 100 | U | e46c194b | L | 64 | 1 | LEVEL_A.STR | 'Locomotion' tag record, not identified |
| 101 | P | db.SMA_RailGun6 | L | 62 | 1 | LEVEL_A.STR | records of class SMA_RailGun6 |
| 102 | P | db.CameraAttachNode | L | 60 | 1 | LEVEL_A.STR | records of class CameraAttachNode |
| 103 | P | db.DynamicLightTuning | L | 59 | 3 | LEVEL_A.STR | records of class DynamicLightTuning |
| 104 | P | db.SOBMinimumHits | L | 57 | 1 | LEVEL_A.STR | records of class SOBMinimumHits |
| 105 | P | db.CSATrigger | L | 52 | 1 | LEVEL_A.STR | records of class CSATrigger |
| 106 | P | db.Action_ControllerRumble | L | 48 | 1 | LEVEL_A.STR | records of class Action_ControllerRumble |
| 107 | P | db.S_XS_THandlePlungerRUS | L | 46 | 1 | LEVEL_A.STR | records of class S_XS_THandlePlungerRUS |
| 108 | P | db.Action_EndTheLevel | L | 38 | 1 | LEVEL_A.STR | records of class Action_EndTheLevel |
| 109 | P | db.Action_StaticCamera | L | 23 | 1 | LEVEL_A.STR | records of class Action_StaticCamera |
| 110 | P | music.rest | L (not visible) | 6,647 | 1 | MUS_STR.MUS | segment headers / size-estimate remainder (sizes from vgmstream duration x bitrate) |
| 111 | P | bank.header | L (not visible) | 2,162 | 7 | L1.ABK, L2.ABK, L3.ABK, L4.ABK, L5.ABK, L6.ABK, SCR.ABK | BNK sample headers parsed (vgmstream); bank event tables are indexed via Audio.ubr; bank never opened by the converter |
| 112 | U | 37ccaad6 | L (not visible) | 1,584 | 5 | LEVEL_A.STR | small unnamed records, not identified |
| 113 | U | d959fa75 | L (not visible) | 268 | 1 | LEVEL_A.STR | small unnamed record, not identified |
| 114 | U | 03239871 | L (not visible) | 184 | 1 | LEVEL_A.STR | small unnamed record, not identified |
| 115 | U | CommonDataType | L (not visible) | 152 | 1 | LEVEL_A.STR | engine common data, not identified |
| 116 | U | c31fe89d | L (not visible) | 132 | 1 | LEVEL_A.STR | small unnamed record, not identified |

### Sealed Orders (Frontline 1_1)

Excluded: DEFAULT.XBE (engine code, NA) and the opt-in film BRIEF11.MPC (54,976,716 bytes, C).

**Headline: 69.9%** of the player-visible disc data reaches the game (visible bytes, P credited by its decoded fraction; 59,521,887 visible bytes). Decoded at all (converted or not): 97.2% of all bytes. Visible unit types, each weighted equally: 69.4% (114 types). Split of the headline: audio 64.4% of 28,986,389 visible audio bytes, everything else 75.1% of 30,535,498.

Two headlines (raw = the audit as traced; real gaps = D / P / U rows covered by a RECORDED user approval, approvals.json, credited as reaching the game):

| headline | value | visible bytes reaching the game |
|---|---:|---:|
| raw | 69.9% | 41,595,868 |
| real gaps | 72.7% | 43,248,764 |

APPROVED (credited in the real-gaps headline):

| item | rows | missing bytes (visible) | proof |
|---|---:|---:|---|
| Frontline HUD / pause / controller images -> MOHAA's own HUD and menus | 35 | 187,712 | MEM frontline-port-byo-iso.md:19 - Scope (user 2026-11-08): keep OUR weapons/Armory/HUD/AI/coop systems |
| Loading-screen images (disc stills; MOHAA's loading screen shows) | 1 | 1,147,024 | User 2026-12-01 in session 62f7348a, answering the doubtful list (loading screens, facial expressions + lip-sync, fonts, FL hit boxes, EA ragdolls, EA player gun stats): "I'm good with the approved changes" |
| Bitmap fonts (subtitles / objectives / pause) -> MOHAA fonts | 6 | 297,440 | User 2026-12-01 in session 62f7348a, answering the doubtful list (loading screens, facial expressions + lip-sync, fonts, FL hit boxes, EA ragdolls, EA player gun stats): "I'm good with the approved changes" |
| Frontline hit boxes -> MOHAA hit locations | 5 | 15,440 | User 2026-12-01 in session 62f7348a, answering the doubtful list (loading screens, facial expressions + lip-sync, fonts, FL hit boxes, EA ragdolls, EA player gun stats): "I'm good with the approved changes" |
| [flanvil 2026-12-02] Frontline bullet impacts (the per-material impact templates of the level's .cdb materials, incl. the glass shatters, and the object-hit set BulletHit / Bullet_Sparks_One / _Two) -> the mod's own impacts | 13 | 3,120 | FL FIDELITY.md row FX3d - user 2026-12-02: "the smoke when you hit shit with your gun on frontline also looks awful, lets leave that out and default to the mods" (converter 1.10.97.1, flnativefx.HIT_DISC = False) |
| [flanvil 2026-12-02] EnemyHit (a player bullet on a soldier) -> the mod's blood | 1 | 240 | FL FIDELITY.md row FX3 (discfx 2026-12-01): 'EnemyHit (0x58657, a player bullet on a soldier: the mod's blood stays, user ruling)' |
| [flanvil 2026-12-02] explosion / smoke / fire templates no converted emitter uses -> the mod's modern smoke / fire / explosion visuals | 8 | 1,920 | MEM disc-missions-fidelity-first.md - 2026-11-24 smoke & fire "Yes modern": all three disc missions get the same modern smoke / fire / explosion visuals as the base games, nothing from the disc ships (docs/proposals/smokefire_2026-11-24/PLAN.md section 6) |

DOUBTFUL (probably approved or user-named, but no written approval found - NOT credited):

| item | rows | missing bytes (visible) | why doubtful |
|---|---:|---:|---|
| Frontline unused particle sprites (smoke / spark / fire images no converted emitter uses) | 58 | 336,016 | "Yes modern" (disc-missions-fidelity-first.md:60) approves our own smoke / fire / explosion VISUALS, but these rows are sprites no emitter uses, not identified one by one as smoke / fire, and sparks are outside that exception |
| Impact decals -> MOHAA marks (EA DecalType, FL xsh.decal) | 5 | 82,640 | contrary record: the no-stand-ins rule (disc-missions-fidelity-first.md:62) and the decal ports (FL FIDELITY.md:1024 S15, EA FIDELITY.md:543 C92) treat the disc's decals as the target; the audit note 'MOHAA's own marks kept' is not an approval |
| Head morph targets: expressions + lip-sync shapes (inside dmf.character) | 2 | 1,807,972 | user 2026-12-01 reversed: "if that's their dialogue mouth anims ... we need to use those" - lip-sync / face shapes are work, not an approved drop |
| [flanvil 2026-12-02] BazookaTrail (the Panzerschreck rocket's smoke trail) | 1 | 240 | smoke, so 'Yes modern' may cover it, but it is a projectile trail, not a placed smoke / fire / blast |

| measure | total | C | D | P | U | NA |
|---|---:|---:|---:|---:|---:|---:|
| bytes | 61,999,444 | 67.10% | 13.31% | 1.27% | 2.26% | 16.05% |
| unit types | 137 | 29.20% | 10.22% | 51.82% | 1.46% | 7.30% |
| record / unit instances | 64,931 | 88.69% | 9.81% | 1.00% | 0.01% | 0.49% |

Remaining gaps (D / P / U), ranked by player impact then missing bytes:

| # | class | type | impact | missing bytes | instances | files | note |
|---:|---|---|---|---:|---:|---|---|
| 1 | D | dmf.character | M | 1,807,972 | 2 | LEVEL.VIV | character body / head model (37 morph targets of the head = facial shapes: base shape only) |
| 2 | D | emt.pose | M | 1,039,176 | 5726 | LEVEL.VIV | keyframe poses only unconverted clips play |
| 3 | D | dmf.morph.face | M | 720,443 | 17 | LEVEL.VIV | eyes / brows / expression target |
| 4 | D | emt.clip | M | 131,960 | 322 | LEVEL.VIV | character animation clip (header, SKEL, event stream) |
| 5 | P | sin.behaviour | M | 55,321 | 61 | LEVEL.VIV | behaviour script instance / symbol data decoded (disassembled); its logic is re-implemented by hand in the map script / data, not translated - fidelity of the p |
| 6 | P | cbs.behaviour | M | 33,820 | 61 | LEVEL.VIV | behaviour script bytecode decoded (disassembled); its logic is re-implemented by hand in the map script / data, not translated - fidelity of the port per class  |
| 7 | P | abk.aems | M | 16,716 | 13 | 11GUNBNK.ABK, 11IMPBNK.ABK, 11LOAD1.ABK, 11LOAD2.ABK, 11LOAD | AEMS event graph: ref runs + per module (selection / parameters read): m15 sel+par, m14 -+par |
| 8 | D | cls.hitshapes | M | 15,440 | 5 | LEVEL.VIV | 24 hit boxes per bone (easier on easy/medium); decoded, not converted: MOHAA's own hit locations; difficulty mapping unproven |
| 9 | D | mvd.motion | M | 7,728 | 1 | LEVEL.VIV | set-piece motion |
| 10 | D | bpd.effect_template | M | 6,960 | 29 | LEVEL.VIV | effect template (particle system by type: weapon / impact / explosion / ambient) |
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

**Headline: 64.2%** of the player-visible disc data reaches the game (visible bytes, P credited by its decoded fraction; 77,087,873 visible bytes). Decoded at all (converted or not): 98.1% of all bytes. Visible unit types, each weighted equally: 69.9% (129 types). Split of the headline: audio 57.6% of 48,337,912 visible audio bytes, everything else 75.2% of 28,749,961.

Two headlines (raw = the audit as traced; real gaps = D / P / U rows covered by a RECORDED user approval, approvals.json, credited as reaching the game):

| headline | value | visible bytes reaching the game |
|---|---:|---:|
| raw | 64.2% | 49,464,537 |
| real gaps | 66.3% | 51,117,673 |

APPROVED (credited in the real-gaps headline):

| item | rows | missing bytes (visible) | proof |
|---|---:|---:|---|
| Frontline HUD / pause / controller images -> MOHAA's own HUD and menus | 35 | 187,712 | MEM frontline-port-byo-iso.md:19 - Scope (user 2026-11-08): keep OUR weapons/Armory/HUD/AI/coop systems |
| Loading-screen images (disc stills; MOHAA's loading screen shows) | 1 | 1,147,024 | User 2026-12-01 in session 62f7348a, answering the doubtful list (loading screens, facial expressions + lip-sync, fonts, FL hit boxes, EA ragdolls, EA player gun stats): "I'm good with the approved changes" |
| Bitmap fonts (subtitles / objectives / pause) -> MOHAA fonts | 6 | 297,440 | User 2026-12-01 in session 62f7348a, answering the doubtful list (loading screens, facial expressions + lip-sync, fonts, FL hit boxes, EA ragdolls, EA player gun stats): "I'm good with the approved changes" |
| Frontline hit boxes -> MOHAA hit locations | 5 | 15,440 | User 2026-12-01 in session 62f7348a, answering the doubtful list (loading screens, facial expressions + lip-sync, fonts, FL hit boxes, EA ragdolls, EA player gun stats): "I'm good with the approved changes" |
| [flanvil 2026-12-02] Frontline bullet impacts (the per-material impact templates of the level's .cdb materials, incl. the glass shatters, and the object-hit set BulletHit / Bullet_Sparks_One / _Two) -> the mod's own impacts | 13 | 3,120 | FL FIDELITY.md row FX3d - user 2026-12-02: "the smoke when you hit shit with your gun on frontline also looks awful, lets leave that out and default to the mods" (converter 1.10.97.1, flnativefx.HIT_DISC = False) |
| [flanvil 2026-12-02] EnemyHit (a player bullet on a soldier) -> the mod's blood | 1 | 240 | FL FIDELITY.md row FX3 (discfx 2026-12-01): 'EnemyHit (0x58657, a player bullet on a soldier: the mod's blood stays, user ruling)' |
| [flanvil 2026-12-02] explosion / smoke / fire templates no converted emitter uses -> the mod's modern smoke / fire / explosion visuals | 9 | 2,160 | MEM disc-missions-fidelity-first.md - 2026-11-24 smoke & fire "Yes modern": all three disc missions get the same modern smoke / fire / explosion visuals as the base games, nothing from the disc ships (docs/proposals/smokefire_2026-11-24/PLAN.md section 6) |

DOUBTFUL (probably approved or user-named, but no written approval found - NOT credited):

| item | rows | missing bytes (visible) | why doubtful |
|---|---:|---:|---|
| Frontline unused particle sprites (smoke / spark / fire images no converted emitter uses) | 59 | 357,456 | "Yes modern" (disc-missions-fidelity-first.md:60) approves our own smoke / fire / explosion VISUALS, but these rows are sprites no emitter uses, not identified one by one as smoke / fire, and sparks are outside that exception |
| Impact decals -> MOHAA marks (EA DecalType, FL xsh.decal) | 4 | 66,112 | contrary record: the no-stand-ins rule (disc-missions-fidelity-first.md:62) and the decal ports (FL FIDELITY.md:1024 S15, EA FIDELITY.md:543 C92) treat the disc's decals as the target; the audit note 'MOHAA's own marks kept' is not an approval |
| Head morph targets: expressions + lip-sync shapes (inside dmf.character) | 2 | 1,807,972 | user 2026-12-01 reversed: "if that's their dialogue mouth anims ... we need to use those" - lip-sync / face shapes are work, not an approved drop |
| [flanvil 2026-12-02] BazookaTrail (the Panzerschreck rocket's smoke trail) | 1 | 240 | smoke, so 'Yes modern' may cover it, but it is a projectile trail, not a placed smoke / fire / blast |

| measure | total | C | D | P | U | NA |
|---|---:|---:|---:|---:|---:|---:|
| bytes | 79,112,396 | 62.22% | 10.12% | 1.26% | 1.35% | 25.06% |
| unit types | 152 | 26.97% | 9.21% | 56.58% | 1.32% | 5.92% |
| record / unit instances | 55,023 | 85.24% | 12.31% | 1.74% | 0.02% | 0.68% |

Remaining gaps (D / P / U), ranked by player impact then missing bytes:

| # | class | type | impact | missing bytes | instances | files | note |
|---:|---|---|---|---:|---:|---|---|
| 1 | D | dmf.character | M | 1,807,972 | 2 | LEVEL.VIV | character body / head model (37 morph targets of the head = facial shapes: base shape only) |
| 2 | D | emt.pose | M | 1,038,920 | 6110 | LEVEL.VIV | keyframe poses only unconverted clips play |
| 3 | D | dmf.morph.face | M | 720,443 | 17 | LEVEL.VIV | eyes / brows / expression target |
| 4 | D | emt.clip | M | 147,484 | 361 | LEVEL.VIV | character animation clip (header, SKEL, event stream) |
| 5 | P | cbs.behaviour | M | 101,771 | 77 | LEVEL.VIV | behaviour script bytecode decoded (disassembled); its logic is re-implemented by hand in the map script / data, not translated - fidelity of the port per class  |
| 6 | P | sin.behaviour | M | 92,950 | 77 | LEVEL.VIV | behaviour script instance / symbol data decoded (disassembled); its logic is re-implemented by hand in the map script / data, not translated - fidelity of the p |
| 7 | D | cls.hitshapes | M | 15,440 | 5 | LEVEL.VIV | 24 hit boxes per bone (easier on easy/medium); decoded, not converted: MOHAA's own hit locations; difficulty mapping unproven |
| 8 | P | abk.aems | M | 14,341 | 10 | 13GUNBNK.ABK, 13IMPBNK.ABK, 13LOAD1.ABK, 13LOAD2.ABK, 13LOAD | AEMS event graph: ref runs + per module (selection / parameters read): m15 sel+par, m14 -+par |
| 9 | D | bpd.effect_template | M | 7,440 | 31 | LEVEL.VIV | effect template (particle system by type: weapon / impact / explosion / ambient) |
| 10 | P | dat.weapbul | M | 4,068 | 1 | LEVEL.VIV | weapon / bullet sheet: entry names -> AI guns; damage / spread / rate per entry not applied |
| 11 | D | mvd.motion | M | 3,888 | 1 | LEVEL.VIV | set-piece motion |
| 12 | P | bpd.SoldierB_Roamer | M | 1,407 | 16 | LEVEL.VIV | emitted; 28/45 informative words read by the converter |
| 13 | P | bpd.SoldierA_Defender | M | 1,311 | 15 | LEVEL.VIV | emitted; 29/46 informative words read by the converter |
| 14 | D | sin.behaviour | M | 992 | 3 | LEVEL.VIV | behaviour script instance / symbol data decoded; the class is not ported |
| 15 | P | bpd.SoldierA_Roamer | M | 853 | 10 | LEVEL.VIV | emitted; 29/46 informative words read by the converter |
| 16 | D | bpd.FalseSubSkin | M | 688 | 4 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 17 | P | bpd.SoldierC_Defender | M | 609 | 7 | LEVEL.VIV | emitted; 29/46 informative words read by the converter |
| 18 | D | bpd.(kind 5) | M | 580 | 5 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 19 | D | cbs.behaviour | M | 552 | 3 | LEVEL.VIV | behaviour script bytecode decoded; the class is not ported |
| 20 | P | bpd.SoldierA_Guard | M | 496 | 6 | LEVEL.VIV | emitted; 29/45 informative words read by the converter |
| 21 | P | bpd.SoldierA_Balcony | M | 409 | 5 | LEVEL.VIV | emitted; 28/43 informative words read by the converter |
| 22 | P | bpd.Worker_Soldier_ScrewDriver | M | 345 | 4 | LEVEL.VIV | emitted; 33/50 informative words read by the converter |
| 23 | P | bpd.SoldierB_Guard | M | 344 | 4 | LEVEL.VIV | emitted; 29/46 informative words read by the converter |
| 24 | P | bpd.EnemyCornerAmbush_Right | M | 335 | 4 | LEVEL.VIV | emitted; 30/46 informative words read by the converter |
| 25 | P | bpd.SoldierB_Defender | M | 335 | 4 | LEVEL.VIV | emitted; 30/46 informative words read by the converter |
| 26 | P | bpd.Worker_Soldier_WallPanel | M | 319 | 4 | LEVEL.VIV | emitted; 31/46 informative words read by the converter |
| 27 | P | bpd.Worker_Soldier_Hammer | M | 274 | 3 | LEVEL.VIV | emitted; 31/49 informative words read by the converter |
| 28 | P | bpd.EnemyCornerAmbush_Left | M | 262 | 3 | LEVEL.VIV | emitted; 30/47 informative words read by the converter |
| 29 | D | bpd.(kind 1) | M | 240 | 2 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 30 | P | bpd.LeaningTableNazi | M | 198 | 2 | LEVEL.VIV | emitted; 27/46 informative words read by the converter |
| 31 | P | bpd.SoldierC_Guard | M | 179 | 2 | LEVEL.VIV | emitted; 27/44 informative words read by the converter |
| 32 | P | bpd.Talk_Generic | M | 177 | 2 | LEVEL.VIV | emitted; 25/41 informative words read by the converter |
| 33 | P | bpd.SoldierA_StayOnPath | M | 170 | 2 | LEVEL.VIV | emitted; 29/45 informative words read by the converter |
| 34 | P | bpd.SoldierC_Roamer | M | 170 | 2 | LEVEL.VIV | emitted; 28/44 informative words read by the converter |
| 35 | P | bpd.SoldierA_Platform | M | 161 | 2 | LEVEL.VIV | emitted; 30/45 informative words read by the converter |
| 36 | P | bpd.SoldierB_Platform | M | 158 | 2 | LEVEL.VIV | emitted; 30/45 informative words read by the converter |
| 37 | D | bpd.MP40Weapon | M | 156 | 1 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 38 | D | bpd.Navpoint | M | 144 | 1 | LEVEL.VIV | read by the converter, but nothing of it is found in the output (used to compute or skip) |
| 39 | P | bpd.EnemyLowObjAmbush | M | 82 | 1 | LEVEL.VIV | emitted; 28/43 informative words read by the converter |
| 40 | P | bpd.Worker_Supervisor | M | 82 | 1 | LEVEL.VIV | emitted; 28/43 informative words read by the converter |
| 41 | D | abk.sample | L | 1,161,911 | 86 | 13GUNBNK.ABK, 13IMPBNK.ABK, 13MOVBNK.ABK, 13VOCBNK.ABK | footsteps / foley |
| 42 | D | xsh.loading | L | 1,147,024 | 1 | LOAD1_3.XSH | loading-screen image: MOHAA's loading screen shows instead |
| 43 | D | msh | L | 574,896 | 21 | LEVEL.VIV | object mesh |
| 44 | D | xsh.fx | L | 357,872 | 10 | LEVEL.VIV | effect sprite (muzzle flash / tracer / shadow / star ...) |
| 45 | D | bpd.particle_sprite | L | 357,456 | 59 | LEVEL.VIV | particle sprite (smoke / spark / fire image) |
| 46 | D | xfn.font | L | 297,440 | 6 | LEVEL.VIV | bitmap font (subtitles / objectives / pause): MOHAA's fonts draw the converted text |
| 47 | D | xsh.hud | L | 112,384 | 27 | LEVEL.VIV | HUD / pause / controller image: MOHAA's own HUD and menus (pad prompts are console-only) |
| 48 | D | tpk.texture | L | 84,016 | 2 | LEVEL.VIV | character / prop / weapon texture |
| 49 | D | xsh.hud_ammo | L | 75,328 | 8 | LEVEL.VIV | HUD ammo icon: MOHAA HUD |
| 50 | D | xsh.decal | L | 66,112 | 4 | LEVEL.VIV | impact decal |
| 51 | P | lfc.levelfile | L | 15,664 | 1 | LEVEL.VIV | character definitions + impact-decal table read; the other typed pairs (~half) not identified |
| 52 | D | dat.weapbul | L | 13,560 | 2 | LEVEL.VIV | easy / hard weapon sheets: same layout as medium; the mod uses its own skill scaling |
| 53 | D | skl | L | 3,968 | 1 | LEVEL.VIV | skeleton |
| 54 | P | bpd.(kind 1) | L | 2,262 | 154 | LEVEL.VIV | emitted; 31/35 informative words read by the converter |
| 55 | P | bpd.(kind 5) | L | 1,717 | 251 | LEVEL.VIV | emitted; 16/17 informative words read by the converter |
| 56 | P | bpd.BreakingWoodBoxSwap | L | 1,444 | 39 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 33/41 informative words read |
| 57 | P | bpd.ExplodingBarrelSwap_1_1 | L | 924 | 18 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 32/43 informative words read |
| 58 | P | bpd.(kind 9) | L | 790 | 27 | LEVEL.VIV | emitted; 36/41 informative words read by the converter |
| 59 | P | bpd.Health10 | L | 604 | 12 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 21/30 informative words read |
| 60 | P | bpd.MP40Ammo | L | 563 | 12 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 23/32 informative words read |
| 61 | P | bpd.ExplodingBarrelCascadable | L | 534 | 10 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 31/42 informative words read |
| 62 | P | bpd.StickGrenadeAmmo | L | 505 | 11 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 25/34 informative words read |
| 63 | P | bpd.Springfield03Ammo | L | 498 | 10 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 25/35 informative words read |
| 64 | P | bpd.PhantomExplosion | L | 417 | 13 | LEVEL.VIV | emitted; 18/23 informative words read by the converter |
| 65 | P | bpd.Health50 | L | 358 | 7 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 23/33 informative words read |
| 66 | P | bpd.Health25 | L | 302 | 6 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 21/30 informative words read |
| 67 | P | bpd.AmbienceTrigger | L | 272 | 7 | LEVEL.VIV | emitted; 15/21 informative words read by the converter |
| 68 | P | bpd.CraneBridgeDropCrate_1_3 | L | 249 | 8 | LEVEL.VIV | emitted; 28/34 informative words read by the converter |
| 69 | P | bpd.DemoChargePlaced_1_3_SupplyTruck | L | 239 | 4 | LEVEL.VIV | emitted; 33/46 informative words read by the converter |
| 70 | D | som | L | 200 | 1 | LEVEL.VIV | sound map (prop sounds SOMI / anim sounds SOMA) |
| 71 | P | bpd.ThrobbingBox | L | 196 | 4 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 33/44 informative words read |
| 72 | P | bpd.M1_3_FuelTruckBlownPARTS | L | 169 | 5 | LEVEL.VIV | emitted; 25/31 informative words read by the converter |
| 73 | P | bpd.DirectDamageTrigger_Active | L | 163 | 3 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 20/30 informative words read |
| 74 | P | bpd.LoadOneShotSound | L | 160 | 4 | LEVEL.VIV | emitted; 15/21 informative words read by the converter |
| 75 | P | bpd.SubExplosionNoFire | L | 144 | 6 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 22/26 informative words read |
| 76 | P | bpd.DoorSwingCCW | L | 131 | 3 | LEVEL.VIV | emitted; 32/41 informative words read by the converter |
| 77 | P | bpd.PlaySoundLoop_1_3_Fire | L | 131 | 4 | LEVEL.VIV | emitted; 24/30 informative words read by the converter |
| 78 | P | bpd.GenericSwapNoFX | L | 131 | 4 | LEVEL.VIV | emitted; 25/31 informative words read by the converter |
| 79 | P | bpd.M1_3_FuelTruckRunning | L | 126 | 4 | LEVEL.VIV | emitted; 29/35 informative words read by the converter |
| 80 | P | bpd.MountedMachineGun | L | 108 | 3 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 26/33 informative words read |
| 81 | P | bpd.M1_3_FuelTruckBlownSMALL | L | 101 | 3 | LEVEL.VIV | emitted; 26/32 informative words read by the converter |
| 82 | P | bpd.PathFinderTrigger | L | 95 | 5 | LEVEL.VIV | emitted; 19/22 informative words read by the converter |
| 83 | P | bpd.SniperCaseLidOpen1_3 | L | 95 | 1 | LEVEL.VIV | emitted; 28/48 informative words read by the converter |
| 84 | P | bpd.MovingMechOnPath_1_3_Vehicle | L | 94 | 3 | LEVEL.VIV | emitted; 29/35 informative words read by the converter |
| 85 | P | bpd.ExplodingBarrel | L | 93 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 25/34 informative words read |
| 86 | P | bpd.Alarm_ParentScript | L | 90 | 2 | LEVEL.VIV | emitted; 30/39 informative words read by the converter |
| 87 | P | bpd.M1_3_FirstUboat | L | 90 | 3 | LEVEL.VIV | emitted; 29/35 informative words read by the converter |
| 88 | P | bpd.Conversation | L | 81 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 19/26 informative words read |
| 89 | P | bpd.AnimMoveMechLoop | L | 68 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 24/30 informative words read |
| 90 | P | bpd.M1_3_FuelTruckBlownBIG | L | 66 | 2 | LEVEL.VIV | emitted; 26/32 informative words read by the converter |
| 91 | P | bpd.PlaySoundStartOnce | L | 65 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 21/27 informative words read |
| 92 | P | bpd.CraneHoist1_3 | L | 60 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 28/34 informative words read |
| 93 | P | bpd.Colt45Weapon | L | 51 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 19/28 informative words read |
| 94 | P | bpd.SubExplosionWithFire | L | 49 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 22/26 informative words read |
| 95 | P | bpd.ExplosionTrigger_LgFire | L | 48 | 2 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 20/24 informative words read |
| 96 | P | bpd.M1_3_TimetableRoster | L | 46 | 1 | LEVEL.VIV | emitted; 27/36 informative words read by the converter |
| 97 | P | bpd.OverHeadDoor_1_3 | L | 42 | 1 | LEVEL.VIV | emitted; 27/35 informative words read by the converter |
| 98 | P | bpd.MMGPoint | L | 40 | 3 | LEVEL.VIV | emitted; 17/19 informative words read by the converter |
| 99 | P | bpd.Player | L | 35 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 13/18 informative words read |
| 100 | P | bpd.DoorTrigger_1_3_Warehouse | L | 35 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 22/28 informative words read |
| 101 | P | bpd.M1_3_SniperCaseEmpty | L | 34 | 1 | LEVEL.VIV | emitted; 23/29 informative words read by the converter |
| 102 | P | bpd.AnimMoveMechNoDie_1_3_FallingWalkway | L | 33 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 28/34 informative words read |
| 103 | P | bpd.UboatSink2 | L | 33 | 1 | LEVEL.VIV | emitted; 23/29 informative words read by the converter |
| 104 | P | bpd.M1_3_SniperCaseStage2 | L | 33 | 1 | LEVEL.VIV | emitted; 26/32 informative words read by the converter |
| 105 | P | bpd.GenericDestructableByOthers | L | 32 | 1 | LEVEL.VIV | emitted; 29/35 informative words read by the converter |
| 106 | P | bpd.Springfield03Weapon_1_3 | L | 30 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 32/38 informative words read |
| 107 | P | bpd.StartParticleOnBlowUP | L | 28 | 1 | LEVEL.VIV | emitted; 42/47 informative words read by the converter |
| 108 | P | bpd.StartPtclDelayedInactive | L | 26 | 1 | LEVEL.VIV | emitted; 48/53 informative words read by the converter |
| 109 | P | bpd.SubExplosionWaterBlast | L | 23 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 23/27 informative words read |
| 110 | P | bpd.RemoteFakeDoorTrigger | L | 22 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 15/18 informative words read |
| 111 | P | bpd.MObjective_1_3 | L | 20 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 18/21 informative words read |
| 112 | P | bpd.LockedDoorTrigger | L | 18 | 1 | LEVEL.VIV | reaches the game through a class-level list / rule (no per-record rec array); 22/25 informative words read |
| 113 | U | cdb.rest | L (not visible) | 1,061,716 | 9 | COMP.VIV, LEVEL.VIV | collision spatial index / cell tree (not decoded; the engine builds its own BSP) |
| 114 | P | cpt.rest | L (not visible) | 145,098 | 9 | COMP.VIV, LEVEL.VIV | texture-record words other than 25/26/28/31, per-vertex packed normals, node ids, alignment |
| 115 | D | aem.eventsystem | L (not visible) | 5,844 | 1 | LEVEL.VIV | AEMS module / parameter table: decoded, the converter hard-codes the module numbers it needs |
| 116 | U | dat.other | L (not visible) | 4,628 | 1 | LEVEL.VIV | bsbifunc.dat: not decoded (behaviour-script builtin function table?) |
| 117 | P | emt.tables | L (not visible) | 3,642 | 1 | LEVEL.VIV | anim-id -> clip variant tables (weights / params partly decoded) + pose offset table |
