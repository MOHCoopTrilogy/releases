#!/usr/bin/env python3
"""BYO converter: one Frontline (Xbox) level -> a MOHAA pk3 (BSP + textures +
shaders), generated on the player's own PC from their own disc. Our own code.

usage: flconvert.py <image.iso> <level e.g. 1_1> <out.pk3> [--scale 48]
                    [--mirror] [--flip-render] [--flip-collision] [--report r.json]

Nothing from the disc is ever written anywhere except <out.pk3>.
Determinism: sorted iteration everywhere, fixed zip timestamps, fixed TGA
encoding, so two runs on the same disc give the same sha256.
"""
import argparse
import glob
import hashlib
import io
import json
import math
import os
import struct
import sys
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flcore  # noqa: E402
import flbsp   # noqa: E402
import flpack  # noqa: E402
import flseam  # noqa: E402
import flgeom  # noqa: E402

EA_PN = []          # [0.7.77] the EA path nodes as written (x, y, z of the entity origin), for the C321 end-node check
CONVERTER_VERSION = "0.7.78"   # 0.7.78 [int112, 2026-12-23] guns: a part the reload hides keeps the stock surface number (flguns.py, bug-13895); map conversion as 0.7.77; 0.7.77 (EA, eawire 108, C321 node-cell check) the path nodes per engine map cell (navigate.cpp NodeCoordinate: (c + 8192 - 128) >> 8; level.ea_pnc["nx_ny"][i]): the C321 standable snap accepts a spot only where the engine's NearestEndNode would find a node (a node of the spot's 256u cell within 94u of height, a 30x30x62 box sight trace from spot + 32); EA_PNC=0 = off; 0.7.76 (EA, eawire 108, 2b-2) each cover node carries its rig's Left / Right link chain (6dfd3ee1, 1 m hops; level.ea_cvL / ea_cvR["x_y"][i], level.ea_cvchain 1): the side-step relocate takes the first free linked rig, the side nearer the target winning (DEFAULT.XBE 0x29680); EA_CVCHAIN=0 = off; 0.7.75 (EA, eawire 108, FIDELITY C53) the weather triggers' systems carry `convfx ownerfade <ms>` (the off boxes' TransitionTime, 1 s on 1_11): once the map script drops a player's copy, its particles fade over that time instead of living out 13 s; needs the eawire-108-eng cgame, an older engine ignores the line; the beam and firelight-card programs' "2 *" (scale-by-two) as two additive stages is OPT-IN (EA_CPT_X2=1): held at 1x by main 2026-12-19 until a clean A/B accepts it (beam68 read ~1.3x); 0.7.74 (EA, eawire dec2a) cover-rig bit 0x800000 = the rig has a Left AND a Right neighbour link (6dfd3ee1 read every time, 155 of 882 on 1_11; level.ea_cvlinks 1): the facing test's wide arc reads it (DEFAULT.XBE 0x1d080); EA_CVLINKS=0 = off; 0.7.73 (EA, eawire 2026-12-18, user "I'm good with all of them") five more CC0 bakes on 1_11 (ea_texmap B9~ / jhaZ snow_03, xQ5u brown_planks_03, KhcM black_painted_planks, K4u5 brown_mud_03; FIDELITY U17); bake options "flatten" (the CC0 tile's own low frequencies divided out: no grid from afar) and "out" (long-side cap); hd/CREDITS.txt ships in the pak as textures/hd/CREDITS.txt; 0.7.72 (EA, eawire bug-NNN) low-cover (crate) nodes also carry AI_LOW_WALL_ARC: the engine refused a crate node whenever the enemy was visible from its standing eye, i.e. over every low wall (the church gallery rail, S53); EA_CRATE_LWA_OLD=1 = old; 0.7.71 (EA, eawire bug-NNN) light cards whose GeoPrimState is SRCALPHA,ONE,ADD are drawn additively (eacore "#glowadd"): blended, their dark textures laid black boards on the church gallery floor (6b); EA_GLOWADD_OLD=1 = old; 0.7.70 (EA, eawire bug-NNN) vertex normals from the disc's own normal stream (eacpt "nrm"), else the face average reversed (every converted normal was the opposite of the disc's: the church beams' hzmDotCube faded by the wrong side, dlights lit the back); light art (# keys) keeps its disc vertex colour under the C52 interior gain; 0.7.69 (EA, eapass) the wet smears, firelight cards and light beams drawn exactly (true subtraction, the disc's reflection direction, the cells' 30-40 m fade, the cubed falloff: ea-pass107-eng renderers needed); the Panzer hull MG's own muzzle puffs; the thrown stick grenades' own mesh (game ea-pass107-eng). 0.7.68 (EA, eapass) the 68 dropped level-art draws: wet smears, firelight cards, light beams (eacptfx.py). 0.7.67 (EA, smoke&fire PLAN 6c rounds 24-29, bug-11726) the 1_11 flame sheet and fire glow sprite shaders carry qer_hzmFireMask (eafx.FIRE_MASK_TEX): the smokefire-eng renderer keeps them out of OUR bloom and FXAA, which haloed and smeared the original's crisp tongues; engine-difference compensation (FIDELITY), the original's numbers unchanged; an engine without the mask skips qer lines; EA_FX_FIREMASK=0 = old; 0.7.66 (EA, smoke&fire PLAN 6c rounds 14-23) the 1_11 village flame systems get an engine-difference compensation so the original's look comes back in our engine (FIDELITY: the target is the xemu footage): ea_levels fire_tune rate / vup / pulse / fin / lump through eafx.fire_look - more tongues alive, a world-up launch off the rafter, the slow 0.75 Hz breathing (smokefire-eng `convfx pulse`), the brightness peak mid-life; needs smokefire-eng c981fcaf + 9604fbc1, an older engine ignores the pulse line; EA_NO_FIRETUNE=1 off; 0.7.65 (EA, smoke&fire bug-11686) every particle emitter carries `convfx entityaxis`: emit boxes and launch velocities turn with the placement as on the disc (the 1_11 gable RoofFire lines lie on the rafters instead of standing as vertical columns); needs the smokefire-eng cgame, an older engine ignores the line (EA_FX_ENTAXIS=0 = old); 0.7.64 (EA, absence gate 2026-11-24, on-route rule) headroom carves where the ORIGINAL's shorter, thinner player walked under the XD_108 sand rubble edges, the leaning beam at -5056 980 and the sand overhang at 477 -1009 (ea_levels headroom_carve, 7th value = cut only |normal z| >= it: never a wall face); 0.7.63 (EA, absence gate C71) the fallen XD_108 corner pieces settle through the .cdb sand rubble (their collision proxy on the disc) and take no slabs of their own - the player stands on the sand as on the original (EA_SETTLE_SAND=1 = old); 0.7.62 (EA, absence gate 2026-11-24) the smart-object collision slabs 1u about the drawn surface as the .cdb slabs (were 4u; EA_SOB_THICK=4 = old); 0.7.61 (EA, absence gate 2026-11-24) the .cdb collision slabs are 1u about the original's surface (were 4u, standing 2u proud of it: bullets stopped grazing posts, sills and wall tops beside what is drawn; EA_COLL_THICK=4 = old); 0.7.60(EA, user-approved 2026-11-23, FIDELITY C69) the crypt ramp out of the Nemesis pocket: monster-clip stairs (ea_levels clip_stairs) under a collision-only headroom carve of its ceiling, foot to lintel (headroom_carve), path nodes up it - the Nemesis spawns at his own point and walks out as on the disc; 0.7.59 (EA decode 2026-11-23) cloud layers: speed from the emulator (the texture moves |dlt| / T units a second, ~3.9x the 0.7.58 drift; direction checked, unchanged), the dome height 256 that matches the original dome's drift by elevation, each layer's elevation fade from its decoded vertex alpha (tcMod hzmSkyFade, renderer eadecode-eng); NPCSpawnPoint soldier types 2-3 (ea_sp_slots); archetype Accuracy / fighting distance (map); previous: 0.7.58 (EA) the night sky box graded by elevation to the original's brightness at the player start (ea_levels sky_grade, measured on the emulator; the world unchanged; EA_SKY_GRADE=0 = off); the dead soldiers' drop tables are read (eadefs.drop_tables: level.ea_drop_w / ea_drop_item); 0.7.57 (EA, decode audit gaps 11 + C53) the original's own footsteps, landings, bullet impacts, bullet whizzes and Panzer engine / turret loops from scr.abk replace those stock alias pools on coop_ea maps (eadiscsfx.py: event names = the XBE's own name builders, CRC-checked against Audio.ubr; layered events pre-mixed; EA_DISC_SFX=0 = stock); the cloud layers' cycle is 1 / (3 x rate) = 66.7 s, measured on the emulator (67.0 s), not 200 s; the named partisans' health scale from the AI side of the disc (eadefs.NPC_AXIS: the German NPC Gewehr / MP40 hits on 1500 hp, x1.57 = 48 / 99 hits vs the disc's 50 / 94); 0.7.56 (EA, gap 2 follow-up) narrow crossings (the partisan cellar stair) get a straight node chain the engine's body fits (eanav.chain_repair); 0.7.55 (EA, decode audit gap 2) the AI path nodes come from the original's own navmesh and cover rigs (eanav.py; EA_NAV_GEN=1 = the old generated lattice); 0.7.54 (EA, gap 4 follow-up) the NPC Gewehr is the G43 (the mod's AI reload now has its case); the Nemesis has his own health scale, the closest one number allows to the disc's 31 G43 / 50 PPSh hits (level.ea_ar_hpk 1.63: 27 / 55); 0.7.53 (EA, decode audit gap 4) the level's definition blocks are read (eadefs.py): each spawn point's archetype (hit points, skill tier, reaction, fighting distance: level.ea_ar_* / ea_sp_arch) and the weapons' per-hit damage; the hit points carried by shots-to-kill parity against the co-op kit (level.ea_hpScale 1.68: a German takes 2 G43 / 4 PPSh body hits as on the disc); field meanings [PROV] (FIDELITY C56); 0.7.52 (EA, decode audit gap 22) the sky chunk 0x9a5872d8 is read (easky.disc_parts / disc_anims): the skirt below the horizon is drawn from its own mesh - a ring plus a floor, polar uv, the fog colour AT the horizon darkening to the nadir (it was drawn upside down from the trace: a dark band where the land ends, seen from height); the two cloud layers scroll as their MatAnim0 tracks (direction, A:B speed 2:1; cycle read as 1 / rate = 200 s, unverified) in their vertex colour; EA_SKIRT_TRACE=1 / EA_CLOUDS_SPEC=1 = the old skirt / cloud values (FIDELITY C52); 0.7.51 (EA) the original's decoded fog is the default (rises to its EndPercentage 44 % at End and holds there; far plane / vis radius follow, the far city shows through; GPU timing showed no cost; FIDELITY C46); EA_FOG_OPAQUE=1 = the old opaque-at-95 m fog; 0.7.50 (EA, decode audit) DirectDamageTriggers ported (level.ea_dd_*: the two village medium fires burn 5 % of max health a second, MOD_FIRE; DEFAULT.XBE 0x8f370 / 0x8f490), inert BasicTriggers logged instead of dropped silently; the Panzer behaviour sheet (the level's <treadedVehicle> XML: level.ea_tkx; EnableWeapons ea_tk_wpn): the drive speed and acceleration follow it; FogTrigger words 27 / 29 decoded as StartPercentage / EndPercentage (fogBlock shader constant; emulator stills confirm a 44 % cap), EA_FOG_CEIL=1 builds that curve (not the default, FIDELITY C46); pickups carry the original's difficulty mask and Ammo (level.ea_pu_diff / ea_pu_ammo: on Hero 11 of 12 medkits are not placed); the village flicker light's AnimLightDef colour keys and radius (level.ea_dl_rgb / rad); 0.7.49 (EA + FL) a solid SURF_SKY ceiling slab at the top of the sky box (the box is draw-only: the cgame snow / rain up-trace found no sky anywhere, so falling snow never drew on Dying Breath; FL_NO_SKYCLIP=1 = off); (EA) worldspawn hzm_skystorm 1250 (the nofog sky fogs as a blizzard closes in, renderer dawn-eng); (EA) the dawn sky layers, hzm_mist_dawn and level.ea_dawnSky behind ea_levels dawn.enabled (false until the dawn-eng renderer ships; EA_DAWN=1 for tests); alias bridge: first definition within a file (item_drop planting-sound fix, ca5fa258); 0.7.48 (EA) characters lit from the original's baked irradiance probes (eairrad: chunk 0xec5d66b5, the IrradianceVolumeTrigger VolumeID's probe triangle blend, x 255 / world gain, x the zone's bloom share 1 + 0.5 k), the disc characters' shaders rgbGen lightingGrid, IrradianceVolumeTrigger boxes read as half extents (irrad_box), and the bloom zones' 4th field = the original's additive bloom as a renormalised mix weight (engine bloommix-eng r_ppZoneMix; code decode F4); 0.7.47 (EA) the leader's ExplainsPlan clip turned +90 (eaanimconv ICS_TURN, level.ea_icsTurn): his body faces north through the speech as the original's, not east into the cellar wall (emulator leader_retry frames; user 2026-11-22); 0.7.46 (EA) the held prop rides Bip01 R Hand with its own clip of the disc object joint against the hand (eaanimconv.HELD_CLIPS, level.ea_held_hand; an actor ignores the scene clip's tag_weapon_right channels, 399353ce); 0.7.45 (EA) worldspawn hzm_capsulestep 1: the engine's capsule step rule (capsule-eng) for the original's capsule player - a step under a low header takes the highest step that fits, a step onto a steep face is kept; 0.7.44 (EA) level.ea_jawRest: the disc characters' closed-mouth say clip eajaw_rest ends a jaw line in any state (character agent 10b7117d); 0.7.43 (EA) the leader's held PPSh in ExplainsPlan: the clip drives tag_weapon_right along the disc object joint and the disc NPC PPSh is converted (level.ea_held_tik, character agent 150099bd); 0.7.42 (EA) ICS scenes carry the point's HeadTurn (ea_sc_head): the speaker's head tracks the player, the body stays on the point's yaw (emulator leader frames); 0.7.41 (EA) far ground mist (user-approved 2026-11-16): ea_levels mist_extra boxes as worldspawn hzm_mist2/3 in the creek mist colour, and skyline_pull base_mist pulls the skyline cards toward the mist colour at their foot; 0.7.40 (EA) footsteps: each collision triangle's brush gets a shader with the surfaceparm of the original's step surface for its .cdb type (snow / wood / rock / sand / metal / glass; code-decode agent); 0.7.39 (EA) a squad objective whose point is not standable moves to the nearest standing spot within 4 m instead of being dropped (the counter-attack squad SQ01 had no first objective and stood at its spawn: the church defence never ended); 0.7.38 (EA) squad objectives send on ObjectiveReached (ea_so_sr / st / sm: the w47 messages to the w27 targets when a squad member is inside the objective's sphere; the cellar partisans' objective 2 comes from the railgun centre squad falling back); 0.7.37 (EA) SoundDialogueTriggers carry their Team (ea_lo_team, w22) and HeadTurn (ea_lo_head, w23): the line comes from the first actor of that team inside the volume, his head aimed at the player as it starts; 0.7.36 (EA) MMG points carry their own height (ea_mg_pz; ea_mg_pos is grounded) and the crew point's height (ea_mg_cz) for the disc pole mount; level.ea_anim["mmgc"] (the crouched gunner); 0.7.35 (EA) spawn points carry when their death channel sends (send-on-death word 45, repeat 46, every Nth death 55: ea_sp_dsend / drep / dN; the counter-attack points send once, on their 4th death); 0.7.34 (EA) a DemoCharge the original starts inactive (StartActive, word 34) listens on its first group and is set only once that group is activated (the comm tower charges; ea_lo_dis); 0.7.33 (EA) the SoundDefTriggers' sound definitions read by FIELD NAME through Audio.ubr's own property table (volume and pitch with their random ranges, loop, falloff; bug-11257: the fixed window read the next record's), level.ea_sd_lp; 0.7.32 (EA) ICS points emit their send slots 2-7 (ea_isl_*: targets + Activate / Deactivate; the script relays them when the point's scene or pose ends - final sweep 2026-11-15, only slot 1 was relayed); 0.7.31 (EA) the pieces the original drops at load (<sob>__falling: the XD_108 building corners) are settled onto the .cdb at conversion (easettle.py; user-approved, FIDELITY U12); 0.7.30 (EA) door clearances: ea_levels.json headroom_carve boxes cut the collision only (the barn by the hut point: a 76u arch, MOHAA stands 94u; engine-forced deviation); 0.7.29 (EA) path nodes the engine never links to the main graph and no AI place stands by are dropped (ea_pathdrop.json, generated by docs/tools/ea/islandsweep.py from the engine's own .pth; the meeting house's sealed ground floor captured the partisan squad's follow goals); 0.7.28 (EA) no step-lip box on a ramp (the partisan cellar stair: a lip box from the older sweep stood 19.5u over the ramp top, the AI walked down and never back up - every cellar order was an unreachable path); 0.7.27 (EA) the cells' second ELF object (the translucent / cut-out pass: barbed wire, grass and wheat cards, wall-top snow, ground decals; 52 of 76 cells on 1_11, never read) is decoded (eacore._cell_objects), hard cut-out cards there drawn with alpha test, opaque decal cards with polygonOffset; stair ramps: one step profile per ramp plane (the two triangles of a ramp stepped on their own lowest vertex: 24-36u risers on the altar steps), lowered to fit the 94u box where a header hangs over the stair (the church basement stair under the west wall footing: the engine steps only with 9-18u free over the box) and risers held to 16u / 8u by the room; floor slabs (|normal z| >= 0.5) stand on vertical edge faces (a tilted slab's square edge face stood 2u proud and 55-60 degrees steep where a floor meets a downslope: the step-up landed on it and was taken back - the bridge's west end, eastbound at walking speed); the bridge deck's floor columns cover every cell a deck triangle touches and test the level's floor per cell (cell centres alone missed the long narrow deck triangles: 0.7.25-0.7.26 left a strip of the deck with no floor and walkers dropped into the stream); 0.7.26 (EA) step lips: ea_levels.json lip_steps (generated by the lip sweep) - a floor edge 18-32u high in the walkable area gets a 16u clip box on its low side, standing on its own floor, at half the rise (lip edges on 1_11: 1,944 -> 918); 0.7.25 (EA) the distance PVS reaches the fog's solid distance (user decision: vis_radius = the fog record's far plane, 4,560u on 1_11; 0.7.24 drew everything); the original's steep invisible stair ramps (type 0, 45-57 degrees, too steep for MOHAA) are 8u clip columns in 12u steps (the church basement and altar steps); floor the .cdb leaves out under an own-collision object is 16u axial clip columns (one thin prism on a big bridge-deck triangle snagged the player hull); squad-goal node snap opt-in only (EA_SOSNAP=1); 0.7.24 (EA) the .cdb collision type is read: type 0, the original's invisible blocker volume, is player/monster/vehicle clip (shots, grenades and sight pass; was solid: invisible walls that stopped bullets and the AI's sight) and no PVS occluder; no PVS on EA maps (user-approved: a cluster saw only 1,536u while the fog is opaque at 4,560u - popping, vanishing railgun, soldiers, turret); a smart object with its own collision gets slabs on its drawn floor the .cdb leaves out (the wooden bridge deck); two-layer smart-object meshes (base + top, uv2: the railgun hull and radio tower were one smeared texture); unindexed world draws read as strips (9,812 vertices of foliage and ragged-edge cards were dropped); a BasicTrigger that starts switched off (ea_lo_dis); 0.7.23 (EA) the partisan woman in her own disc model (eachar.py: her skinned mesh and textures from the level stream, on the stock human skeleton from the player's install, into this pak only; level.ea_chr_tik); pose points for the wall vaults and the tower rig (the squad whose first objective stands on the point; DeathFromAbove falls); 0.7.22 (EA) message ids named from their CRC32 (Disable, Vanish, ObjectiveAdd, IncrementCounter, StartTimer; eadb.NAMES), an Action_Message sends every one of its messages (ea_ga_m: the railgun destroy sent its MMG points a bare Activate instead of Disable + Vanish), MMG points carry their own group (ea_mg_grp); 0.7.21 (EA) a loudspeaker point plays its own sound event when it is a speech stream (ea_pa_ev), PA group from word 32; 0.7.20 (EA) MG squads from the StayOnMMG objectives (ea_mg_obj), loudspeaker points (ea_pa_*), scene cue tables from the rig event records (ea_sc_*); 0.7.19 (EA) sky box sides: the -x and +y images were written under each other's name (the engine draws image lf on -x and bk on +y), which put hard seams in the sky; 0.7.18 (EA) the disc sky is kept out of the fog (the original does not fog its sky; the engine fogged it by elevation and at a 95 m fog end it showed as flat fog colour, no clouds, no moon): the sky shader carries one no-op stage with nofog; 0.7.17 (EA) fog and sky from the original: fog is linear from 0 to opaque at the record's far distance (it was started at 18 m and capped at 44 percent from two words that are not decoded), and the sky box is built from the level's own sky textures and moon (it was a stock MOHAA night sky); 0.7.16 (EA) ICS points with an actor group relay their slot-1 sends once the actor is in place (the second partisan leader, the idle partisans and the Locate Partisan Fighters objective came at the wrong moments: at load, at a later line, and only on completion); 0.7.15 (EA) path-node bridges: a group that finds no way out on the 40u lattice is searched again on a 20u lattice whose cells may shift up to 9u (the church side door is 36u wide and passes the hull on one row only), groups are re-tried in rounds until nothing joins, and a link climbs at most 17u (19-20u pews and kerbs made links the engine never makes): the church was off the node graph and every order across it ended "unreachable path"; spawn points read alive-at-once from word 50 (min, max, alive sit at 48-50; word 55 was misread and held most groups to one man at a time); 0.7.14 (EA) each mounted gun names its squad: the one whose first squad objective the level places at the gun (was: any squad with MMG in its name, and any German near the gun); 0.7.13 (EA) facings read from the record's row 1 (spawn points, tanks, mounted guns and the player start stood a quarter turn off: gunners spawned beside their guns, the squad faced the map edge); 0.7.12 (EA) gag triggers carry the record's once flag (a leader line played four times), spawn points of squads named for a mounted gun are marked (the gunner squad takes its gun); 0.7.11 headroom lift stops 2.5u (was 6u) under the floor above, a 100u door header now clears the 94u hull, and a header vertex in the door jamb (no floor straight under it) is lifted too, so is the tall wall triangle over a door and a header underside beside a stair, lift height 104u (98u left exactly the hull height less the collision prisms); 0.7.10 headroom relief also for hanging up-facing triangles, relieved places listed in the report; 0.7.9 worldspawn map_time is a hash of the entities and collision (the engine kept the first conversion's cached path graph for ever); 0.7.8 path node groups with no straight-walk link to the rest are bridged with 40u node chains or dropped; 0.7.7 a fine path node is skipped only for a near node it can walk straight to (cellar nodes stood unlinked either side of a pillar); 0.7.6 smart-object meshes anchored on their own origin (the radio tower stood as its top half in the air, wall chunks and the railgun's overlay sat displaced), the railgun and its wreck are solid, path nodes on every floor level and in tight places (cellars, stairs, doorways), charge heights kept; 0.7.5 an entity light grid from the baked vertex light (tanks and soldiers no longer daylit at night), silent panic bark; 0.7.4 baked light written for the mod's world gain (the night was near three times too bright), two-layer terrain upgrades graded (crater rims), far glows given back the fog share, silent bark aliases; 0.7.2 particle sizes are half extents (quads twice as wide); 0.7.1 the level's own global fog record sets the far plane and its colour (the village is a night level), width and height end scales of a particle kept apart; 0.7.0 the level's own particle systems (eafx: emitters + sprite sheets from the disc's ProcParticleType records; engine convfx); 0.6.1 music events by the .mpf's own table (eamusic); [eapolish] eadb names (the eaents lookup gave wrong names), the EA logic VM tables (eavm)
MERGE_CELL = 1536.0
ZIP_TIME = (2002, 5, 28, 0, 0, 0)   # fixed timestamp for deterministic zips



def tank_route(grid, a, b, cell=48.0, half=64.0, wide=144.0, margin=480.0, only_check=False, room=True):
    """[eapolish] waypoints (excluding a and b) for a tank driving from a to b over open ground: A* on a cell grid
    of the collision (a cell is open when it has ground within a step of its neighbour and a tank-sized box above
    it hits no triangle), then string-pulled to the fewest points a straight drive between keeps on open cells.
    [] when the straight line is already open or no route is found (the leg then drives straight, as before)."""
    import heapq
    x0, x1 = min(a[0], b[0]) - margin, max(a[0], b[0]) + margin
    y0, y1 = min(a[1], b[1]) - margin, max(a[1], b[1]) + margin
    nx, ny = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
    zref = (a[2] + b[2]) / 2.0
    zc, wc = {}, {}

    def clear(x, y, g, hw):
        c = (x, y, g + 30 + 50)
        return not any(flgeom.tri_box(c, (hw, hw, 50), *grid.tris[t]) for t in grid.near(x, y, hw + 4))

    def gz(i, j):
        if (i, j) not in zc:
            x, y = x0 + i * cell, y0 + j * cell
            g = grid.ground(x, y, zref + 200, zref - 300)
            zc[(i, j)] = g if g is not None and clear(x, y, g, half) else None
        return zc[(i, j)]

    def roomy(i, j):
        # a tank is ~300u long and swings wide on a turn: keep the route well off walls where the ground allows
        if (i, j) not in wc:
            g = gz(i, j)
            wc[(i, j)] = g is not None and clear(x0 + i * cell, y0 + j * cell, g, wide)
        return wc[(i, j)]

    def cell_of(p):
        return (min(nx - 1, max(0, int(round((p[0] - x0) / cell)))), min(ny - 1, max(0, int(round((p[1] - y0) / cell)))))

    def open_line(p, q, need_room=True):
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / (cell / 2)))
        last = None
        for k in range(n + 1):
            t = k / n
            c = cell_of((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
            z = gz(*c)
            if z is None or (last is not None and abs(z - last) > 40) or (need_room and not roomy(*c)):
                return False
            last = z
        return True

    if only_check:
        return open_line(a, b, need_room=room)
    if open_line(a, b):
        return []
    s0, s1 = cell_of(a), cell_of(b)
    for c in (s0, s1):         # the placements themselves may sit against cover: let the search start and end there
        if gz(*c) is None:
            zc[c] = grid.ground(x0 + c[0] * cell, y0 + c[1] * cell, zref + 200, zref - 300) or zref
    openl = [(0.0, s0)]
    came, cost = {s0: None}, {s0: 0.0}
    while openl:
        _, c = heapq.heappop(openl)
        if c == s1:
            break
        zc0 = gz(*c)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if not (di or dj):
                    continue
                n2 = (c[0] + di, c[1] + dj)
                if not (0 <= n2[0] < nx and 0 <= n2[1] < ny):
                    continue
                z2 = gz(*n2)
                if z2 is None or abs(z2 - zc0) > 32:
                    continue
                nc = cost[c] + math.hypot(di, dj) * cell * (1.0 if roomy(*n2) else 4.0)
                if nc < cost.get(n2, 1e18):
                    cost[n2] = nc
                    came[n2] = c
                    h = math.hypot(n2[0] - s1[0], n2[1] - s1[1]) * cell
                    heapq.heappush(openl, (nc + h, n2))
    if s1 not in came:
        return []
    path = []
    c = s1
    while c is not None:
        path.append((x0 + c[0] * cell, y0 + c[1] * cell, gz(*c) + 16))
        c = came[c]
    path.reverse()
    out, cur, k = [], a, 1
    while k < len(path) - 1:
        # pull as far as a line keeps well off walls; only where the route itself runs close (a lane between
        # houses) pull over merely open cells - never a 48u staircase of right-angle bends the autopilot cannot follow
        j = k
        while j + 1 < len(path) and open_line(cur, path[j + 1]):
            j += 1
        if j == k:
            while j + 1 < len(path) and open_line(cur, path[j + 1], need_room=False):
                j += 1
        if j + 1 >= len(path):
            break
        out.append(path[j])
        cur = path[j]
        k = j + 1
    return out

def tga_bytes(w, h, rgba):
    """Uncompressed 32-bit TGA, bottom-up rows (origin lower-left)."""
    hdr = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 8)
    rows = []
    for y in range(h - 1, -1, -1):
        row = rgba[y * w * 4:(y + 1) * w * 4]
        b = bytearray(row)
        b[0::4], b[2::4] = row[2::4], row[0::4]   # RGBA -> BGRA
        rows.append(bytes(b))
    return hdr + b"".join(rows)


class Xform:
    def __init__(self, scale, mirror, offset):
        self.s, self.m, self.o = scale, (-1.0 if mirror else 1.0), offset

    def __call__(self, p):
        return ((p[0] - self.o[0]) * self.s, (p[1] - self.o[1]) * self.s * self.m, (p[2] - self.o[2]) * self.s)


def face_normal(a, b, c):
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    l = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
    return (n[0] / l, n[1] / l, n[2] / l) if l > 1e-12 else None


NORMAL_GAMES = ("ea", "fl")      # games whose vertex normals follow the disc (see the vertex-normal block in convert)


def normals_fixed(game):
    return game in NORMAL_GAMES and game not in os.environ.get("HZM_NORMALS_OLD", "").split(",")


def floor_vote(tris_xyz):
    """+1 if near-horizontal faces mostly point up with this winding."""
    up = down = 0
    for a, b, c in tris_xyz:
        n = face_normal(a, b, c)
        if n is None or abs(n[2]) < 0.9:
            continue
        if n[2] > 0:
            up += 1
        else:
            down += 1
    return up, down


def convert(img, level, out_pk3, scale=48.0, mirror=False, flip_render=None, flip_coll=None, report=None,
            sky_shader=None, vgm=None, mohaa_base=None, game="fl"):
    t0 = time.time()
    # game: "fl" = Frontline (flcore), "ea" = European Assault (eacore); same Level interface
    if game == "ea":
        import eacore
        L = eacore.Level(flcore.Disc(img), level)
    else:
        L = flcore.Level(flcore.Disc(img), level)
    # coop_fl_*: the engine loads scripted anims per map by NAME PREFIX (new_generic_human.tik "includes ...
    # coop" block); real coop maps use the same prefix, and isCoopEnabledMap accepts it
    mapname = f"coop_{game}_" + level
    tdir = f"textures/{game}/{level}/"

    coll = list(L.collision())
    allc = [v for _, vs, _ in coll for v in vs]
    lo = [min(v[k] for v in allc) for k in range(3)]
    hi = [max(v[k] for v in allc) for k in range(3)]
    zrange_m = (lo[2], hi[2])          # collision height range (metres), for placement sanity
    offset = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0.0)
    X = Xform(scale, mirror, offset)
    half = max(hi[0] - lo[0], hi[1] - lo[1]) * scale / 2
    if half > 16000:
        raise SystemExit(f"level too big for MAX_WORLD_COORD at scale {scale}: half-extent {half:.0f}")

    # mirroring reverses every winding
    def wind(a, b, c, flip):
        return (a, c, b) if flip != mirror else (a, b, c)

    # ---- winding votes (decided from the data, recorded in the report) ----
    up, down = floor_vote([(vs[a], vs[b], vs[c]) for _, vs, ts in coll for a, b, c, _ in ts])
    if flip_coll is None:
        flip_coll = down > up
    meshes = list(L.meshes())
    # [eapolish] EA smart objects (easob.py): the railgun, radio tower, ammo dump, bridge, gates, tombstones, crates
    # are separate meshes placed by the object DB. Static ones join the world; the ones the mission changes (blown
    # up, opened) become inline brush models the script can remove or swing. Their collision is built from the
    # drawn triangles (blocked only by what you can see).
    sob_static, sob_dyn = [], []
    if game == "ea" and not os.environ.get("EA_NO_SOB"):
        import easob
        import eadb as _eadb
        _placed = easob.placed(L.stream, _eadb.DB(L.stream))
        # [ea-scenes 2026-12-13] the XD_108 house corner stands until its group fires, then two of its objects fall
        # (easettle.py: measured in the original): those two are dynamic, built around their own origin
        import easettle
        for rec, sob, ms in _placed:
            base_ = sob[:-2] if sob.endswith(("_D", "_d")) else sob
            (sob_dyn if base_ in easob.DYNAMIC or base_ in easob.BREAKABLE or base_ in easettle.REST else sob_static).append((rec, sob, ms))
        for _r, _s, ms in sob_static:
            meshes += ms
    rup, rdown = floor_vote([(m["verts"][a], m["verts"][b], m["verts"][c]) for m in meshes for a, b, c in m["tris"]])
    if flip_render is None:
        # the vote makes floors counter-clockwise seen from above; id Tech 3 front faces are clockwise
        # (verified in-engine 2026-11-08: unflipped, the streets were back-face culled)
        flip_render = not (rdown > rup)

    B = flbsp.BSP()
    B.vis_cell = 1024.0
    # 0.7.25 (EA) user decision 2026-11-12 (option 1): the distance PVS stays, but it reaches the fog's solid
    # distance (the far plane from the level's fog record, set below): with vis_radius 0 a cluster saw only the
    # clusters within 1,536u while the fog is opaque at 4,560u - surfaces popped on the bridge, the railgun, soldiers
    # and a Panzer turret dropped out in plain view. Drawing the whole level (0.7.24) cost ~9 ms a frame at the
    # start overlook. EA_NOVIS=1 draws everything (comparison builds).
    if game == "ea" and os.environ.get("EA_NOVIS") == "1":
        B.vis_cell = 0
    B.vis_radius = float(flpack.spec(level, game).get("vis_radius", 0))
    files = {}
    shader_lines = []
    tex_names = {}
    stats = {"tris": 0, "tris_textured": 0, "textures": 0, "alpha_textures": 0}

    texmap = {}
    tmp = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{game}_texmap.json")
    if os.path.exists(tmp) and not os.environ.get("FL_NO_TEXMAP"):
        with open(tmp) as f:
            texmap = json.load(f).get(level, {})

    _HD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hd")

    for _k, _v in texmap.items():
        if isinstance(_v, dict):
            _v.setdefault("_key", _k)
    _baked = {}

    def _bake_local(up, fp):
        """[user 2026-11-15 'Online', roof cKVL] a "bake" swap, as the Frontline flhd.bake: one repeat of the DISC texture
        redrawn with the CC0 material - the tile repeated `repeat` times inside it (the surfaces' texture coordinates stay
        the disc's), tinted to the disc texture's mean colour with a little contrast off, and the disc's own low-frequency
        stains (a wrapped blur of it over its mean) multiplied back over it. JPEG bytes, or None."""
        import io as _io
        import numpy as _np
        from PIL import Image as _I, ImageFilter as _F
        t = L.texture(up["_key"])
        if not (t and t["rgba"]):
            return None
        o = _I.frombytes("RGBA", (t["w"], t["h"]), bytes(t["rgba"])).convert("RGB")
        bk = up["bake"]
        rx, ry = (int(v) for v in bk.get("repeat", (1, 1)))
        mean = _np.asarray(o, _np.float64).reshape(-1, 3).mean(0)
        _src = _I.open(fp).convert("RGB")
        if int(bk.get("rotate", 0)) % 360:      # the CC0 courses turned to run the way the disc tiles run
            _src = _src.rotate(int(bk["rotate"]), expand=True)
        a = _np.asarray(_src, _np.float64)
        _ds = float(bk.get("desat", 0.0))
        if _ds > 0:                         # the CC0 photo's own hue spread (terracotta tiles) pulled toward grey first,
            _gy = (a @ _np.array([0.299, 0.587, 0.114]))[:, :, None]     # then the tint gives it the disc's palette
            a = a * (1.0 - _ds) + _gy * _ds
        _fl = float(bk.get("flatten", 0.0))
        if _fl > 0:                         # [eawire 1_11 B9~, user-approved swap 2026-12-18] the CC0 tile's own low
            # frequencies divided out (a wrapped blur of `flatten` x its size): a blotch at the same spot of every repeat
            # reads as a grid from afar once the tile repeats 7 x 7; the fine grain, all a close view shows, is untouched
            _h, _w = a.shape[:2]
            _im = _I.fromarray(_np.clip(a, 0, 255).astype(_np.uint8))
            _big = _I.new("RGB", (3 * _w, 3 * _h))
            for _x in range(3):
                for _y in range(3):
                    _big.paste(_im, (_x * _w, _y * _h))
            _lo = _np.asarray(_big.filter(_F.GaussianBlur(_fl * _w)).crop((_w, _h, 2 * _w, 2 * _h)), _np.float64)
            a = a / _np.maximum(_lo, 1.0) * a.reshape(-1, 3).mean(0)
        m = a.reshape(-1, 3).mean(0)
        a = (a - m) * float(bk.get("contrast", 0.85)) * (mean.mean() / max(m.mean(), 1.0)) ** 0.5 + m * (mean / _np.maximum(m, 1.0))
        px = min(1024, max(256, 4096 // max(rx, ry)))
        if "out" in bk:                  # long-side cap of the baked texture (texture memory), as flhd.bake's
            px = max(128, min(px, int(bk["out"]) // max(rx, ry)))
        tile = _I.fromarray(_np.clip(a, 0, 255).astype(_np.uint8)).resize((px, px), _I.LANCZOS)
        W, H = px * rx, px * ry
        out = _I.new("RGB", (W, H))
        for x in range(rx):
            for y in range(ry):
                out.paste(tile, (x * px, y * px))
        k = float(bk.get("overlay", 1.0))
        if k > 0:
            w, h = o.size
            big = _I.new("RGB", (3 * w, 3 * h))
            for x in range(3):
                for y in range(3):
                    big.paste(o, (x * w, y * h))
            lo = big.filter(_F.GaussianBlur(max(0.8, float(bk.get("blur", 0.045)) * w))).crop((w, h, 2 * w, 2 * h))
            ratio = _np.asarray(lo.resize((W, H), _I.BICUBIC), _np.float64) / _np.maximum(mean, 1.0)
            ratio = 1.0 + k * (_np.clip(ratio, 0.45, 1.8) - 1.0)
            out = _I.fromarray(_np.clip(_np.asarray(out, _np.float64) * ratio, 0, 255).astype(_np.uint8))
        b = _io.BytesIO()
        out.save(b, "JPEG", quality=92, subsampling=0)
        return b.getvalue()

    def _local(up):
        """[look 2026-11-13] a texture shipped next to the converter (hd/<file>, CC0, credited in hd/CREDITS.txt): its
        bytes, or None. It is written into the converted pak under textures/hd/<file>. With "bake" the texture is
        redrawn per disc texture (_bake_local) and written under textures/hd/<key>_<file>."""
        if not up.get("local"):
            return None
        fp = os.path.join(_HD_DIR, up["local"])
        if not os.path.isfile(fp):
            return None
        if up.get("bake") and up.get("_key"):
            kk = up["_key"]
            if kk not in _baked:
                try:
                    _baked[kk] = _bake_local(up, fp)
                except Exception as e:      # a failed bake falls back to the plain local texture
                    print("bake %s failed: %s" % (kk, e))
                    _baked[kk] = None
            if _baked[kk] is not None:
                up.setdefault("path", "textures/hd/%s_%s" % (kk.replace("~", "-"), up["local"]))
                return _baked[kk]
        up.setdefault("path", "textures/hd/" + up["local"])
        return open(fp, "rb").read()

    def upgrade_ok(up):
        """only when the player's own install carries the pak that holds the texture (or the converter ships it)"""
        if up.get("local"):
            data = _local(up)
            if data is None:
                return False
            files.setdefault(up["path"], data)
            # [eawire 2026-12-18] the CC0 sources' credits travel with the textures they made (one file per pak)
            _cr = os.path.join(_HD_DIR, "CREDITS.txt")
            if os.path.isfile(_cr):
                files.setdefault("textures/hd/CREDITS.txt", open(_cr, "rb").read())
            return True
        if not mohaa_base:
            return False
        for gdir in ("maintt", "mainta", "main"):
            pk = os.path.join(mohaa_base, gdir, up["pak"])
            if os.path.exists(pk):
                try:
                    if up["path"] in zipfile.ZipFile(pk).namelist():
                        return True
                except Exception:
                    pass
        return False

    # textures whose meshes carry real vertex alpha (Frontline's water: 203)
    vtx_alpha = {m["tex"] for m in meshes if m["tex"] and m["tris"] and min(c[3] for c in m["cols"]) < 250}
    _lv = sorted(c[0] + c[1] + c[2] for m in meshes for c in m["cols"] if not (c[0] == c[1] == c[2] == 255))
    _mv = _lv[len(_lv) // 2] // 3 if _lv else 128
    med_light = (_mv, _mv, _mv)
    grade = {}     # upgraded texture key -> per-channel gain toward Frontline's own texture colour
    grade2 = {}    # EA two-layer key -> (base layer gain, top layer gain); mixed per vertex by the layer weight

    def grade_for(key, up, hi=1.2):
        """deterministic grade: scale the vertex colours so the HD texture's mean colour lands on Frontline's"""
        import io as _io
        from statistics import fmean
        t = L.texture(key)
        if not (t and t["rgba"]):
            return None
        # [look 2026-11-13] a cut-out card is graded on its solid texels only (the clear ones hold no colour)
        cut = bool(up.get("alpha"))
        if cut:
            sol = [i for i in range(0, len(t["rgba"]), 4) if t["rgba"][i + 3] >= 128]
            fl = [fmean(t["rgba"][i + c] for i in sol) for c in range(3)] if sol else None
            if not fl:
                return None
        else:
            fl = [fmean(t["rgba"][c::4]) for c in range(3)]

        def _hd_mean(data):
            from PIL import Image
            im = Image.open(_io.BytesIO(data)).convert("RGBA").resize((64, 64))
            px = im.tobytes()
            idx = [i for i in range(0, len(px), 4) if px[i + 3] >= 128] if cut else list(range(0, len(px), 4))
            if not idx:
                return None
            return [fmean(px[i + c] for i in idx) for c in range(3)]
        data = _local(up)
        if data is None:
            for gdir in ("maintt", "mainta", "main"):
                pk = os.path.join(mohaa_base, gdir, up["pak"]) if up.get("pak") else None
                if pk and os.path.exists(pk):
                    try:
                        data = zipfile.ZipFile(pk).read(up["path"])
                        break
                    except Exception:
                        continue
        if data is None:
            return None
        try:
            hd = _hd_mean(data)
        except Exception:
            return None
        if not hd:
            return None
        return tuple(max(0.3, min(hi, round(f / max(1.0, h), 3))) for f, h in zip(fl, hd))

    debug_ids = {}

    def _slide(lv, key):
        import eacptfx
        return eacptfx.slide_tcmod(lv, key)

    def tex_shader(key):
        if key in tex_names:
            return tex_names[key]
        if key is None:
            name = tdir + "untextured"
            if name not in files:
                files[name + ".tga"] = tga_bytes(4, 4, bytes((40, 70, 90, 255)) * 16)
                shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tcull none\n\t{{\n\t\tmap {name}.tga\n\t\trgbGen vertex\n\t}}\n}}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        t = L.texture(key)
        short = key.replace(f"{level}_ART", "").replace(".cpt", "").replace("@", "_").replace("#", "_").replace("+", "_").strip("_")
        name = tdir + short.replace(".", "_")
        if key in getattr(L, "fx", {}):
            # [eapass 2026-12-14] wet smears, firelight cards, light beams: eacptfx.py (decoded shaders)
            import eacptfx
            shader_lines.append(eacptfx.shader(key, L.fx[key], L.texture, name, files, tga_bytes))
            stats["cptfx_shaders"] = stats.get("cptfx_shaders", 0) + 1
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        up = texmap.get(short)
        if up and upgrade_ok(up):
            # upgrade to a texture the mod already ships (fl_texmap.json); Frontline's vertex light stays on top
            sc = up.get("tc_scale", 1.0)
            tcm = ("\t\ttcMod scale %g %g\n" % (sc, sc)) if sc != 1.0 else ""
            # [look 2026-11-13] "alpha": a cut-out card (tree, bush) keeps its hard alpha edge and writes depth
            acut = "\t\talphaFunc GE128\n\t\tdepthWrite\n" if up.get("alpha") else ""
            # stock card recipe (scripts/trees.shader, TAnatural.shader): nomipmaps, or thin twigs dissolve into dashes
            # under GE128 at distance
            nomip = "\tnomipmaps\n" if up.get("alpha") else ""
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n" + nomip + "\tcull none\n\t{\n\t\tmap " + up["path"] + "\n"
                                + tcm + acut + "\t\trgbGen vertex\n\t}\n}\n")
            stats["upgraded"] = stats.get("upgraded", 0) + 1
            if up.get("grade", True):
                g = grade_for(key, up)
                if g:
                    grade[key] = g
                    stats.setdefault("grades", {})[short] = g
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        rgba = t["rgba"] if t and t["rgba"] else bytes((255, 0, 255, 255)) * 16
        w, h = (t["w"], t["h"]) if t and t["rgba"] else (4, 4)
        files[name + ".tga"] = tga_bytes(w, h, rgba)
        stats["textures"] += 1
        if os.environ.get("FL_DEBUGCOLOR"):
            # QA aid: every texture becomes one flat, fullbright ID colour -> a screenshot pixel names the shader
            i = len(tex_names) + 1
            col = ((i * 37) % 251, (i * 91) % 241, (i * 173) % 239)
            debug_ids[col] = short
            files[name + ".tga"] = tga_bytes(4, 4, bytes(col + (255,)) * 16)
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n\tcull none\n\t{\n\t\tmap " + name
                                + ".tga\n\t\trgbGen identity\n\t}\n}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        if "+" in key and getattr(L, "texture2", None) and L.texture2(key):
            # EA two-layer terrain (Moh3_Cpt_Texture2*): base layer, then the top layer from the 2nd UV set
            # (lightmap texcoords) blended by the vertex alpha EA stores as the layer weight
            t2 = L.texture2(key)
            k1, k2 = key.split("#")[0].split("+")
            map1, map2, tc1, tc2 = name + ".tga", name + "_l2.tga", "", ""
            up1, up2 = texmap.get(k1), texmap.get(k2)
            if up1 and upgrade_ok(up1):
                map1 = up1["path"]
                tc1 = ("\t\ttcMod scale %g %g\n" % (up1["tc_scale"], up1["tc_scale"])) if up1.get("tc_scale", 1.0) != 1.0 else ""
                stats["upgraded"] = stats.get("upgraded", 0) + 1
            if up2 and upgrade_ok(up2):
                map2 = up2["path"]
                tc2 = ("\t\ttcMod scale %g %g\n" % (up2["tc_scale"], up2["tc_scale"])) if up2.get("tc_scale", 1.0) != 1.0 else ""
                stats["upgraded"] = stats.get("upgraded", 0) + 1
            else:
                files[name + "_l2.tga"] = tga_bytes(t2["w"], t2["h"], t2["rgba"])
            # an upgraded layer is graded to the disc texture's own mean like a single upgraded texture is; without
            # it the HD snow sat darker than the meshes beside it that keep the disc's snow in their own texture
            # (the craters' rims showed as pale boxes on the ground)
            _g1 = grade_for(k1, up1, 2.0) if (up1 and upgrade_ok(up1) and up1.get("grade", True)) else None
            _g2 = grade_for(k2, up2, 2.0) if (up2 and upgrade_ok(up2) and up2.get("grade", True)) else None
            if _g1 or _g2:
                grade2[key] = (_g1 or (1.0, 1.0, 1.0), _g2 or (1.0, 1.0, 1.0))
                stats.setdefault("grades2", {})[short_key(key)] = [list(grade2[key][0]), list(grade2[key][1])]
            stats["two_layer"] = stats.get("two_layer", 0) + 1
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n\tcull none\n\t{\n\t\tmap " + map1 + "\n" + tc1 +
                                "\t\trgbGen vertex\n\t}\n\t{\n\t\tmap " + map2 + "\n\t\ttcGen lightmap\n" + tc2 +
                                "\t\tblendFunc blend\n\t\trgbGen vertex\n\t\talphaGen vertex\n\t}\n}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        if key.split("#")[0] in texmap.get("opaque_strip", []):
            # [eawire 2026-12-17] the burning beams' glowing strips (1_11 mkoh, wsPb): the disc draws them with
            # Moh3_Cpt_Texture1OneBitAlpha in the cell's OPAQUE object (GeoPrimState alpha test > 240 on a texture
            # whose alpha is 255 everywhere, z-write on, vertex colour white), and the char overlays (f2MG / jhaZ /
            # 9keQ _glow, object 1, blended, no z-write) go over them: orange showing through the char's flame-shaped
            # holes. Most mkoh triangles ARE the beam's faces (no other surface behind them); the rest sit 0.3-1u
            # over a base. NO polygon offset: the char overlays lie 0.3-1.4u off the strip and an offset strip
            # out-depths them (stills shots3: the char vanished). Drawn additively the beams were see-through boards
            stats["opaque_strip"] = stats.get("opaque_strip", 0) + 1
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n\tcull none\n\t{\n\t\tmap " + name
                                + ".tga\n" + (_slide(level, key) if game == "ea" else "") + "\t\trgbGen vertex\n\t}\n}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        if key.split("#")[0] in texmap.get("additive", []):
            # authored per level (ea_texmap.json "additive"): fire/lamp light cards whose render state does not
            # carry blend flags but which EA draws additively - opaque they read as a solid orange board
            stats["additive"] = stats.get("additive", 0) + 1
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n\tsurfaceparm nonsolid\n"
                                "\tcull none\n\t{\n\t\tmap " + name + ".tga\n\t\tblendFunc add\n"
                                + (_slide(level, key) if game == "ea" else "") + "\t\trgbGen vertex\n\t}\n}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        _hard = (sum(1 for a in rgba[3::4] if 0 < a < 250) / max(1, len(rgba) // 4) < 0.10
                 and any(a < 128 for a in rgba[3::4]))
        if getattr(L, "hint", None) and L.hint(key) == "glow" and _hard and game == "ea":
            # 0.7.27 (EA) a blended card whose texture is a hard cut-out (barbed wire, grass and wheat cards in the
            # cells' second object): cut out with depth, as the alpha-tested world cards - blended without depth
            # write they would sort through each other and the fog
            stats["glow_cutout"] = stats.get("glow_cutout", 0) + 1
            shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n\tcull none\n\t{{\n\t\tmap {name}.tga\n"
                                f"\t\talphaFunc GE128\n\t\trgbGen vertex\n\t\tdepthWrite\n\t}}\n}}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        if getattr(L, "hint", None) and L.hint(key) == "glowadd":
            # [eawire 2026-12-18] EA light card drawn additively on the disc (GeoPrimState XBF_SRCALPHA,XBF_ONE,XBO_ADD;
            # pixel program Moh3_Cpt_Texture1: rgb = vertex x texture, alpha = vertex a x texture a) = GL_SRC_ALPHA GL_ONE
            stats["glow_add"] = stats.get("glow_add", 0) + 1
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n\tsurfaceparm nonsolid\n"
                                "\tcull none\n\t{\n\t\tmap " + name + ".tga\n\t\tblendFunc GL_SRC_ALPHA GL_ONE\n\t\trgbGen vertex\n\t}\n}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        if getattr(L, "hint", None) and L.hint(key) == "glow":
            # EA light cards (EAGL render state: alpha blend, no depth write) - drawn as soft translucent light
            stats["glow"] = stats.get("glow", 0) + 1
            # 0.7.27 (EA): an opaque texture on such a card is a decal laid on the ground or a wall (snow drifts, tracks
            # in the cells' second object): pulled toward the eye so it does not flicker with the surface under it
            _po = "\tpolygonOffset\n" if game == "ea" and not any(a < 250 for a in rgba[3::4]) else ""
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n\tsurfaceparm nonsolid\n"
                                + _po + "\tcull none\n\t{\n\t\tmap " + name + ".tga\n\t\tblendFunc blend\n\t\trgbGen vertex\n\t}\n}\n")
            tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
            return tex_names[key]
        has_alpha = any(a < 250 for a in rgba[3::4])
        n_px = max(1, len(rgba) // 4)
        soft = sum(1 for a in rgba[3::4] if 0 < a < 250) / n_px > 0.10
        if key in vtx_alpha or soft:
            # translucent: Frontline's water carries its opacity in the vertex alpha (203); soft-edged decals
            # (grass fringes along hedges) carry it in the texture - alpha-TEST turned their pale fringe opaque
            ag = "\t\talphaGen vertex\n" if key in vtx_alpha else ""
            stats["blended"] = stats.get("blended", 0) + 1
            shader_lines.append(name + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n\tcull none\n\t{\n\t\tmap "
                                + name + ".tga\n\t\tblendFunc blend\n\t\trgbGen vertex\n" + ag + "\t}\n}\n")
        elif has_alpha:
            stats["alpha_textures"] += 1
            shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tcull none\n\t{{\n\t\tmap {name}.tga\n"
                                f"\t\talphaFunc GE128\n\t\trgbGen vertex\n\t\tdepthWrite\n\t}}\n}}\n")
        else:
            # two-sided: Frontline mixes windings inside one mesh (terrain skirts, facades)
            shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tcull none\n\t{{\n\t\tmap {name}.tga\n"
                                + (_slide(level, key) if game == "ea" else "") + "\t\trgbGen vertex\n\t}\n}\n")
        tex_names[key] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
        return tex_names[key]

    # render-only reskins from fl_modelmap.json (MOHAA art from the player's install, nothing shipped)
    _mm = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{game}_modelmap.json")
    reskin = json.load(open(_mm)).get(level, {}).get("reskin", {}) if os.path.exists(_mm) else {}
    # "trees": a tree-card texture whose cards are dropped and replaced by a stock 3D tree (static model) at each
    # card cluster. "trial" entries apply only with EA_TREE_TRIAL set (user approval pending).
    trees3d = {k: v for k, v in (json.load(open(_mm)).get(level, {}).get("trees", {}) if os.path.exists(_mm) else {}).items()
               if not k.startswith("_") and (not v.get("trial") or os.environ.get("EA_TREE_TRIAL"))}
    tree_cards = {}

    def short_key(key):
        return str(key).replace(f"{level}_ART", "").replace(".cpt", "").replace("@", "_").strip("_")

    def reskin_shader(rk):
        name = tdir + rk["shader"]
        if name not in tex_names:
            shader_lines.append(f"{name}\n{{\n\tsurfaceparm nolightmap\n\tcull none\n\tnopicmip\n\t{{\n\t\tmap {rk['image']}\n"
                                f"\t\talphaFunc GE128\n\t\trgbGen vertex\n\t\tdepthWrite\n\t}}\n}}\n")
            tex_names[name] = B.shader(name, flbsp.SURF_NOLIGHTMAP, 0)
        return tex_names[name]

    _rkgrade = {}

    def reskin_grade(key, rk):
        """per-channel vertex-colour gain so the MOHAA image's OPAQUE mean lands on Frontline's own texture mean
        (grade_for's rule; the hedgerow's transparent sky band must not pull the mean)"""
        if key in _rkgrade:
            return _rkgrade[key]
        g = (1.0, 1.0, 1.0)
        try:
            import io as _io
            from PIL import Image
            from statistics import fmean
            t = L.texture(key)
            fl = [fmean(t["rgba"][c::4]) for c in range(3)] if t and t["rgba"] else None
            data = None
            for game in ("main", "mainta", "maintt"):        # last in load order wins
                for pk in sorted(glob.glob(os.path.join(mohaa_base, game, "*.pk3")), key=str.lower):
                    try:
                        z = zipfile.ZipFile(pk)
                        nm = {n.lower(): n for n in z.namelist()}.get(rk["image"].lower())
                        if nm:
                            data = z.read(nm)
                    except Exception:
                        pass
            if fl and data:
                im = Image.open(_io.BytesIO(data)).convert("RGBA").resize((128, 128))
                px = [q for q in im.getdata() if q[3] >= 128]
                hd = [fmean(q[c] for q in px) for c in range(3)]
                g = tuple(max(0.3, min(1.2, round(f / max(1.0, h), 3))) for f, h in zip(fl, hd))
        except Exception:
            pass
        _rkgrade[key] = g
        stats.setdefault("reskin_grade", {})[short_key(key)] = list(g)
        return g

    _cols = {}

    def reskin_columns(k):
        """(x, y) -> (bottom, top) of the reskinned texture's geometry within 40u: one hedge wall = one column"""
        if k not in _cols:
            g = {}
            for mm in meshes:
                if mm["tris"] and mm["tex"] and short_key(mm["tex"]) == k:
                    for v in mm["verts"]:
                        q = X(v)
                        g.setdefault((int(q[0] // 40), int(q[1] // 40)), []).append(q[2])
            _cols[k] = g

        def f(x, y):
            zs = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    zs += _cols[k].get((int(x // 40) + dx, int(y // 40) + dy), [])
            return (min(zs), max(zs)) if zs else (0.0, 0.0)
        return f

    _skp = flpack.spec(level, game).get("skyline_pull") if game == "ea" else None
    _fx = getattr(L, "fx", {})
    if _fx:
        import eacptfx
        for m in meshes:
            if m["tex"] in _fx:
                m["cols"] = eacptfx.vertex_colours(m, _fx[m["tex"]], L.texture)
                stats["cptfx_draws"] = stats.get("cptfx_draws", 0) + 1
    if getattr(L, "dropped", None):
        raise SystemExit(f"{level}: {len(L.dropped)} level-art draws not decoded: {L.dropped[:5]}")
    batches = {}
    for m in meshes:
        if not m["tris"]:
            continue
        sh = tex_shader(m["tex"])
    for m in meshes:
        if not m["tris"]:
            continue
        _tk = str(m["tex"]).replace(f"{level}_ART", "").replace(".cpt", "").replace("@", "_").strip("_").split("#")[0] if m["tex"] else ""
        if _tk in trees3d:
            # card geometry kept aside for placement; nothing of it is drawn (collision comes from the .cdb, untouched)
            tree_cards.setdefault(_tk, []).append(([X(v) for v in m["verts"]], m["tris"], m["cols"]))
            continue
        sh = tex_shader(m["tex"])
        P = [X(v) for v in m["verts"]]
        # [2026-11-15] the distant city skyline (ea_levels.json skyline_pull: its texture keys, the distance to draw it
        # at and the eye height it is scaled about). The original shows the ruined city along the whole horizon from the
        # vantage (ref_xemu atmo far_*c); ours sat 6,000-11,000u out, past the 4,560u far plane, and never drew. Each
        # mesh moves toward the map centre to `dist`, scaled about the eye so it covers the same part of the view.
        if _skp and m["tex"] and str(m["tex"]).replace(f"{level}_ART", "").replace(".cpt", "").replace("@", "_").strip("_").split("#")[0] in _skp["keys"]:
            # about the vantage eye (skyline_pull eye: the place the original's horizon frames are taken from), so from
            # there the skyline covers exactly the part of the view it does in the original
            _ex, _ey = (_skp.get("eye") or (0.0, 0.0, 0.0))[:2]
            _mx = sum(q[0] for q in P) / len(P) - _ex; _my = sum(q[1] for q in P) / len(P) - _ey
            _d = math.hypot(_mx, _my)
            if _d > float(_skp["dist"]):
                _k = float(_skp["dist"]) / _d
                # min_dist: no card nearer the vantage than this after the pull (coordinator QA trial 3: the near
                # cards read sharp and close); the factor only grows, so each card still covers the same angle
                _dmin = min(math.hypot(q[0] - _ex, q[1] - _ey) for q in P)
                if _skp.get("min_dist") and _dmin * _k < float(_skp["min_dist"]):
                    _k = float(_skp["min_dist"]) / max(_dmin, 1.0)
                _ez = float(_skp.get("eye_z", -480.0))
                P = [(_ex + (q[0] - _ex) * _k, _ey + (q[1] - _ey) * _k, _ez + (q[2] - _ez) * _k) for q in P]
                stats["skyline_pulled"] = stats.get("skyline_pulled", 0) + 1
                # haze: the original's skyline is a lighter, hazier silhouette backlit by the fire glow (coordinator QA
                # 2026-11-15 on the trial sheet): the vertex colour pulled toward a haze colour by `mix`
                _hz = _skp.get("haze")
                if _hz:
                    _hm = float(_hz[3])
                    m = dict(m, cols=[(int(c[0] * (1 - _hm) + _hz[0] * _hm), int(c[1] * (1 - _hm) + _hz[1] * _hm),
                                       int(c[2] * (1 - _hm) + _hz[2] * _hm), c[3]) for c in m["cols"]])
                # [2026-11-16] base_mist: the ruins stand IN the far ground mist - each vertex pulled toward the mist colour
                # by its height (full `mix` at zbase, none at ztop, smoothstep), so the skyline has no hard dark foot
                _bm = _skp.get("base_mist")
                _mc = (flpack.spec(level, game).get("mist_rgb") or None)
                if _bm and _mc:
                    _z0, _z1 = float(_bm["zbase"]), float(_bm["ztop"])
                    _cols = []
                    for q_, c in zip(P, m["cols"]):
                        t_ = min(1.0, max(0.0, (_z1 - q_[2]) / max(1.0, _z1 - _z0)))
                        t_ = t_ * t_ * (3 - 2 * t_) * float(_bm.get("mix", 0.75))
                        _cols.append(tuple(int(round(c[k] * (1 - t_) + min(255.0, _mc[k] * 255.0 * float(_bm.get("gain", 1.6))) * t_))
                                           for k in range(3)) + (c[3],))
                    m = dict(m, cols=_cols)
        tris = [wind(a, b, c, flip_render) for a, b, c in m["tris"]]
        # vertex normals
        acc = [[0.0, 0.0, 0.0] for _ in P]
        for a, b, c in tris:
            n = face_normal(P[a], P[b], P[c])
            if n:
                for i in (a, b, c):
                    acc[i][0] += n[0]; acc[i][1] += n[1]; acc[i][2] += n[2]
        verts = []
        # [eawire 2026-12-17, bug-NNN] vertex normals, per game (NORMAL_GAMES): the disc's own normal stream where the draw
        # has one (m["nrms"]: eacpt "nrm" for EA; the Frontline reader fills the same key), through the Xform (y x mirror
        # sign), else the face average REVERSED. The face average of the render-wound triangles is the opposite of the
        # disc's normals (EA: dot -1.00 at all 38 position-matched beam verts, xbeam/vmatch.py; FL 3_1: 153,849 verts
        # below -0.9) - hzmDotCube faded by the wrong side (the church beams drew nothing) and dlights lit the backs.
        # HZM_NORMALS_OLD=ea,fl (any subset) = the old face average for those games.
        _ean = normals_fixed(game)
        _dn = m.get("nrms") if _ean else None
        if _dn is not None and len(_dn) != len(P):
            _dn = None
        for i, p in enumerate(P):
            l = math.sqrt(sum(x * x for x in acc[i])) or 1.0
            if _ean and _dn and _dn[i]:
                _nl = math.sqrt(_dn[i][0] ** 2 + (_dn[i][1] * X.m) ** 2 + _dn[i][2] ** 2) or 1.0
                nrm_ = (_dn[i][0] / _nl, _dn[i][1] * X.m / _nl, _dn[i][2] / _nl)
                stats["normals_disc"] = stats.get("normals_disc", 0) + 1
            elif _ean:
                nrm_ = tuple(-x / l for x in acc[i])
                stats["normals_face_reversed"] = stats.get("normals_face_reversed", 0) + 1
            else:
                nrm_ = tuple(x / l for x in acc[i])
            r, g, b, va = m["cols"][i]
            if r == g == b == 255 and m["tex"] not in _fx:
                # Frontline marks some draws "unlit" with pure-white vertex colour; under id Tech 3's vertex
                # overbright that blows out (the white strip along the hedge alley) -> the level's median light
                if not (game == "ea" and m["tex"] and m["tex"].split("#")[0] in texmap.get("additive", []) + texmap.get("opaque_strip", [])):
                    r, g, b = med_light
            gr = grade.get(m["tex"])
            if gr:
                r, g, b = (min(255, int(round(c * k))) for c, k in zip((r, g, b), gr))
            g2_ = grade2.get(m["tex"])
            if g2_:
                _w = va / 255.0
                r, g, b = (min(255, int(round(c * (ka * (1.0 - _w) + kb * _w)))) for c, ka, kb in zip((r, g, b), g2_[0], g2_[1]))
            u, v = m["uvs"][i]
            if m.get("uvs2") and m["tex"] and "+" in m["tex"]:
                # EA two-layer terrain: vertex alpha = the top layer's weight, uv2 rides in the lightmap texcoords
                verts.append((p, (u, v), nrm_, (r, g, b, va), m["uvs2"][i]))
                continue
            verts.append((p, (u, v), nrm_, (r, g, b, va if m["tex"] in vtx_alpha or m["tex"] in _fx else 255)))
        rk = reskin.get(short_key(m["tex"])) if m["tex"] else None
        if rk:
            # fl_modelmap.json "reskin": render-only swap to MOHAA art from the player's own install (e.g. Frontline's
            # opaque hedge boxes -> the MOHAA bocage hedgerow card). Each vertical face is re-mapped as a facade:
            # u along the face (rk.tile units per repeat), v bottom -> top over the whole image, and the top raised by
            # rk.overshoot of the face height so the image's alpha crown rises above the old flat top. Collision is
            # built from Frontline's .cdb separately and is not touched.
            sh = reskin_shader(rk)
            gk = reskin_grade(m["tex"], rk)
            # one wall = the triangles of this draw that share a plane (stacked quads map as one face, and a
            # neighbouring taller hedge can no longer stretch it - that put the image's transparent band mid-wall)
            planes_ = {}
            for a, b, c in tris:
                n = face_normal(verts[a][0], verts[b][0], verts[c][0])
                if not n or abs(n[2]) > 0.5:
                    continue
                hl = math.hypot(n[0], n[1]) or 1.0
                hx, hy = n[0] / hl, n[1] / hl
                if hx < -1e-6 or (abs(hx) < 1e-6 and hy < 0):
                    hx, hy = -hx, -hy
                pk_ = (round(math.degrees(math.atan2(hy, hx)) / 3), round((hx * verts[a][0][0] + hy * verts[a][0][1]) / 6))
                zz = planes_.setdefault(pk_, [1e9, -1e9])
                for i in (a, b, c):
                    zz[0] = min(zz[0], verts[i][0][2])
                    zz[1] = max(zz[1], verts[i][0][2])
                planes_.setdefault(("t", a, b, c), pk_)
            nv, nt = [], []
            for a, b, c in tris:
                T = [verts[a], verts[b], verts[c]]
                n = face_normal(T[0][0], T[1][0], T[2][0])
                if not n or abs(n[2]) > 0.5:
                    continue                          # only the vertical faces of the block
                z0, z1 = planes_[planes_[("t", a, b, c)]]
                if z1 - z0 < 4:
                    continue
                hl = math.hypot(n[0], n[1]) or 1.0
                tx, ty = -n[1] / hl, n[0] / hl
                ztop = z0 + (z1 - z0) * (1.0 + float(rk.get("overshoot", 0.25)))
                base = len(nv)
                for q in T:
                    p = q[0]
                    pz = ztop if p[2] >= z1 - 1.0 else p[2]          # only the column's top edge rises
                    uu = (p[0] * tx + p[1] * ty) / float(rk.get("tile", 128))
                    vv = (ztop - pz) / max(1.0, ztop - z0)
                    cr, cg, cb = (min(255, int(round(q[3][k] * gk[k]))) for k in range(3))
                    nv.append(((p[0], p[1], pz), (uu, vv), q[2], (cr, cg, cb, 255)))
                nt.append((base, base + 1, base + 2))
            stats["reskinned_tris"] = stats.get("reskinned_tris", 0) + len(nt)
            if not nt:
                continue
            verts, tris = nv, nt
        cx = sum(v[0][0] for v in verts) / len(verts)
        cy = sum(v[0][1] for v in verts) / len(verts)
        batches.setdefault((sh, int(cx // MERGE_CELL), int(cy // MERGE_CELL)), []).append((verts, tris))
        stats["tris"] += len(tris)
        if m["tex"]:
            stats["tris_textured"] += len(tris)

    # [eapolish] the dynamic smart objects as inline models (script_object "*N", targetname ea_sob_<placement>)
    sob_models = []
    for rec, sob, ms in sob_dyn:
        sids, tri_world = [], []
        # hinged leaves (the gates) are built around their hinge and the entity's
        # "origin" puts them back: a script_object rotates about that point, so the gate swings instead of vanishing
        piv = X(rec.pos) if "Gate" in sob or sob in easettle.REST else (0.0, 0.0, 0.0)
        # [sofix 2026-12-24, bug-14065] a gate leaf hangs on its post: both leaves are placed at the point where they MEET
        # (the middle of the gateway; the disc boxes run from there to 2.0 m on either side), so turning about the
        # placement left them standing as a wall down the middle. The hinge is the leaf's far end. The disc's own swing
        # (state __open_state) is not decoded: side and angle stay the map script's
        if "Gate" in sob:
            o_ = piv
            vs_ = [X(v) for m in ms for v in m["verts"]]
            far_ = max(math.hypot(v[0] - o_[0], v[1] - o_[1]) for v in vs_)
            end_ = [v for v in vs_ if math.hypot(v[0] - o_[0], v[1] - o_[1]) > far_ - 4.0]
            piv = (sum(v[0] for v in end_) / len(end_), sum(v[1] for v in end_) / len(end_), o_[2])
        for m in ms:
            P = [tuple(q[k] - piv[k] for k in range(3)) for q in (X(v) for v in m["verts"])]
            tris = [wind(a, b, c, flip_render) for a, b, c in m["tris"]]
            vv = []
            # [eawire 2026-12-17] smart-object normals by the same rule as the world (disc stream, else the face average
            # reversed); they were a constant (0, 0, 1). HZM_NORMALS_OLD keeps the constant.
            _sn = [(0.0, 0.0, 1.0)] * len(P)
            if normals_fixed(game):
                _acc = [[0.0, 0.0, 0.0] for _ in P]
                for a, b, c in tris:
                    n = face_normal(P[a], P[b], P[c])
                    if n:
                        for i in (a, b, c):
                            _acc[i][0] -= n[0]; _acc[i][1] -= n[1]; _acc[i][2] -= n[2]
                _dn = m.get("nrms") if m.get("nrms") and len(m["nrms"]) == len(P) else None
                _sn = []
                for i in range(len(P)):
                    if _dn and _dn[i]:
                        _q = (_dn[i][0], _dn[i][1] * X.m, _dn[i][2])
                    else:
                        _q = tuple(_acc[i])
                    _l = math.sqrt(sum(x * x for x in _q))
                    _sn.append(tuple(x / _l for x in _q) if _l > 1e-9 else (0.0, 0.0, 1.0))
            for i, q in enumerate(P):
                r_, g_, b_, _a = m["cols"][i]
                if m.get("uvs2") and m["tex"] and "+" in m["tex"]:
                    # 0.7.24 two-layer smart-object mesh (the railgun hull): vertex alpha = the top layer's weight,
                    # uv2 in the lightmap texcoords, as the world's two-layer terrain
                    vv.append((q, m["uvs"][i], _sn[i], (r_, g_, b_, _a), m["uvs2"][i]))
                    continue
                vv.append((q, m["uvs"][i], _sn[i], (r_, g_, b_, 255)))
            sids.append(B.add_soup(tex_shader(m["tex"]), vv, [i for t in tris for i in t]))
            tri_world += [(P[a], P[b], P[c]) for a, b, c in tris]
        sob_models.append((rec, sob, sids, tri_world, piv))
        stats["sob_dynamic_tris"] = stats.get("sob_dynamic_tris", 0) + len(tri_world)
    stats["sob_static"] = len(sob_static)
    stats["sob_dynamic"] = len(sob_dyn)

    # seam bridges: close Frontline's hairline floor gaps that would show the sky (flseam.py has the rules)
    # collision grid: seam bridges only close gaps in WALKABLE floors; flpack places actors with it
    grid = flgeom.TriGrid([(X(vs[a]), X(vs[b]), X(vs[c])) for _, vs, ts in coll for a, b, c, _f in ts])
    if not os.environ.get("FL_NO_SEAMS"):
        _fxs = {tex_names[k] for k in _fx if k in tex_names}
        draws = [(key[0], verts, tris) for key in sorted(batches) if key[0] not in _fxs for verts, tris in batches[key]]
        def on_floor(x, y, z):
            # beside a walkable floor: Frontline's collision often has the same seam as its render mesh
            return any(grid.ground(x + dx, y + dy, z + 24, z - 24) is not None
                       for dx, dy in ((0, 0), (24, 0), (-24, 0), (0, 24), (0, -24)))
        br = flseam.bridges(draws, on_floor)
        br += flseam.bridges(draws + br, on_floor)     # pass 2: the corner gaps between neighbouring bridges
        for sh_, verts, tris in br:
            cx = sum(v[0][0] for v in verts) / len(verts)
            cy = sum(v[0][1] for v in verts) / len(verts)
            batches.setdefault((sh_, int(cx // MERGE_CELL), int(cy // MERGE_CELL)), []).append((verts, tris))
        stats["seam_bridges"] = len(br)
        # hand-located corner holes no edge pair spans (fl_levels.json "patches": polygon + texture + reason)
        pq = flseam.patches(draws + br, flpack.spec(level, game).get("patches", []), lambda i: B.shaders[i][0])
        for sh_, verts, tris in pq:
            cx = sum(v[0][0] for v in verts) / len(verts)
            cy = sum(v[0][1] for v in verts) / len(verts)
            batches.setdefault((sh_, int(cx // MERGE_CELL), int(cy // MERGE_CELL)), []).append((verts, tris))
        stats["seam_patches"] = len(pq)

    # Merge the ~8.5k tiny Frontline draws into few big surfaces (same shader, same 1536u cell, <= the engine's
    # SHADER_MAX_VERTEXES 2048 per surface): the draw-call count, not the triangle count, sank GL2 to ~36 fps.
    def pieces(verts, tris, maxv=2000, maxi=12000):
        """split one draw into pieces under the per-surface limits (EA terrain meshes exceed 2048 verts)"""
        if len(verts) <= maxv and 3 * len(tris) <= maxi:
            yield verts, tris
            return
        remap, pv, pt = {}, [], []
        for tri in tris:
            new = [i for i in tri if i not in remap]
            if len(pv) + len(new) > maxv or 3 * (len(pt) + 1) > maxi:
                yield pv, pt
                remap, pv, pt = {}, [], []
            for i in tri:
                if i not in remap:
                    remap[i] = len(pv)
                    pv.append(verts[i])
            pt.append(tuple(remap[i] for i in tri))
        if pt:
            yield pv, pt

    nmerged = 0
    for key in sorted(batches):
        cv, ci = [], []
        for verts, tris in (pc for vt in batches[key] for pc in pieces(*vt)):
            if cv and (len(cv) + len(verts) > 2000 or len(ci) + 3 * len(tris) > 12000):
                B.add_soup(key[0], cv, ci)
                nmerged += 1
                cv, ci = [], []
            base = len(cv)
            cv.extend(verts)
            ci.extend(base + i for t in tris for i in t)
        if cv:
            B.add_soup(key[0], cv, ci)
            nmerged += 1
    stats["surfaces"] = nmerged

    # sky box (quads around the world, both windings) so the void renders as a MOHAA sky
    _skyname = sky_shader or flpack.spec(level, game).get("sky", "textures/sky/mohday1")
    _sd = flpack.spec(level, game).get("sky_disc") if game == "ea" and not sky_shader else None
    if _sd and not os.environ.get("EA_NO_DISCSKY"):
        # 0.7.17: the level's own sky textures as the sky box (easky.py), not a stock MOHAA sky
        import easky
        _faces = easky.build(L, _sd)
        if _faces:
            _clouds = _faces.pop("clouds", None)
            for _suf, (_w, _h, _px) in _faces.items():
                files[f"env/{game}_{level}_sky_{_suf}.tga"] = tga_bytes(_w, _h, _px)
            # [2026-11-15, sweep S5] the original's two alpha cloud layers (cAe3) as scrolling stages on the sky dome,
            # fog-free like the box (ea_levels.json sky_disc cloud_layers: scale, scroll, colour, alpha)
            _cst = ""
            # 0.7.52 (gap 22): the layers' scroll and colour from the disc's own MatAnim0 tracks and vertex colours
            # (easky.cloud_layers); EA_CLOUDS_SPEC=1 = the hand-set ea_levels values
            _cls = _sd.get("cloud_layers", [])
            # [0.7.59, EA decode 2026-11-23] the dome height that gives the original's drift by elevation (easky.CLOUD_HEIGHT)
            # and each layer's elevation fade (easky.cloud_fade -> 'tcMod hzmSkyFade', renderer eadecode-eng: an engine
            # without it warns once and draws the layer unfaded, as 0.7.58 did). EA_CLOUD_FADE=0 = no fade
            _cfade = []
            _sky_ch = 512.0
            if _clouds and os.environ.get("EA_CLOUDS_SPEC") != "1":
                _sky_ch = float(os.environ.get("EA_CLOUD_HEIGHT") or easky.CLOUD_HEIGHT)
                _cls = easky.cloud_layers(L.stream, _cls, cloud_height=_sky_ch)
                if os.environ.get("EA_CLOUD_FADE") != "0":
                    _cfade = easky.cloud_fade(L.stream)
                    stats["disc_sky_cloud_fade"] = _cfade
                stats["disc_sky_cloud_motion"] = [(c.get("scroll"), c.get("rgb"), c.get("_disc")) for c in _cls]
            if _clouds:
                files[f"textures/{game}/{level}/sky_clouds.tga"] = tga_bytes(*_clouds)
                for _ci, _cl in enumerate(_cls):
                    # [0.7.59] the layer's fade rides as the LAST tcMod (an older engine stops its tcMod list there)
                    _cl["fade"] = _cfade[_ci] if _ci < len(_cfade) and _cfade[_ci] else None
                    _cst += ("\t{\n\t\tmap textures/%s/%s/sky_clouds.tga\n\t\tblendFunc blend\n\t\ttcMod scale %g %g\n"
                             "\t\ttcMod scroll %g %g\n%s\t\trgbGen const %g %g %g\n%s\t\tnofog\n\t}\n"
                             % (game, level, _cl["scale"], _cl["scale"], _cl["scroll"][0], _cl["scroll"][1],
                                ("\t\ttcMod hzmSkyFade %s\n" % " ".join("%g %g" % k_ for k_ in _cl["fade"])) if _cl["fade"] else "",
                                _cl["rgb"][0], _cl["rgb"][1], _cl["rgb"][2],
                                # (MOHAA's ParseVector takes no parentheses: "( r g b )" left a stray number and
                                # the sky shader lost its box - trial 2026-11-15 sky = the no-box fallback 0.25)
                                # no "alpha": the texture's own alpha (the original's cloud shapes); a const alpha
                                # lays one even grey sheet over the whole dome (trial 2026-11-15: sky 63,72,81)
                                ("\t\talphaGen const %g\n" % _cl["alpha"]) if "alpha" in _cl else ""))
                stats["disc_sky_clouds"] = len(_sd.get("cloud_layers", []))
            # [2026-11-22, user request: night to dawn over the mission, FIDELITY C44] ea_levels.json "dawn": computed (not
            # disc) sky layers on the dome, each blended in over its own window of the dawn progress (alphaGen
            # oneMinusSkyAlpha lo hi; coop_mod/eadawn.scr moves $world skyalpha 1 -> 0 on the mission clock, renderer
            # dawn-eng). They go UNDER the original's cloud layers, which then draw over the dawn sky, and the clouds come
            # in again lit by the morning. At skyalpha 1 (dawn off, or before it starts) every dawn stage is at alpha 0.
            _dawn = flpack.spec(level, game).get("dawn") if game == "ea" and not os.environ.get("EA_NO_DAWN") else None
            _dst = ""
            if _dawn and (_dawn.get("enabled", True) or os.environ.get("EA_DAWN") == "1"):
                import eadawn_sky
                _dl = eadawn_sky.build(_dawn, cloud=_sky_ch)   # [0.7.59] the same dome as the cloud layers
                for _dn, (_dw, _dh, _dpx, _lo, _hi) in _dl.items():
                    files[f"textures/{game}/{level}/dawn_{_dn}.tga"] = tga_bytes(_dw, _dh, _dpx)
                _dst = eadawn_sky.shader_stages(game, level, _dl)
                _cst += eadawn_sky.cloud_dawn_stages(game, level, _cls if _clouds else [], _dawn)
                stats["dawn_layers"] = sorted(_dl)
            _skyname = f"textures/{game}/{level}/sky"
            shader_lines.append(_skyname + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm noimpact\n\tsurfaceparm sky\n"
                                f"\tskyParms env/{game}_{level}_sky {int(_sky_ch)} -\n"
                                # the no-op nofog stage is only there to make the shader nofog (shader-level flag); the
                                # dawn stages carry nofog themselves, and the engine takes at most 8 stages (4 dawn + 2
                                # clouds + 2 morning clouds = 8: with the no-op the WHOLE sky shader was rejected)
                                + ("" if os.environ.get("EA_SKY_FOGGED") or _dst else
                                   "\t{\n\t\tmap $whiteimage\n\t\tblendFunc GL_ZERO GL_ONE\n\t\tnofog\n\t}\n")
                                + _dst + _cst + "}\n")
            stats["disc_sky"] = sorted(_faces)
    sky = B.shader(_skyname, 0x4 | flbsp.SURF_NOLIGHTMAP, 0)
    blo = [max(min(s["bounds"][0][k] for s in B.surfaces) - 1024, -16300) for k in range(3)]
    bhi = [min(max(s["bounds"][1][k] for s in B.surfaces) + 1024 + 4096 * (k == 2), 16300) for k in range(3)]
    corners = [(x, y, z) for z in (blo[2], bhi[2]) for y in (blo[1], bhi[1]) for x in (blo[0], bhi[0])]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        vs = [(corners[i], (0.0, 0.0), (0.0, 0.0, 1.0), (255, 255, 255, 255)) for i in q]
        B.add_soup(sky, vs, [0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2])
    if not os.environ.get("FL_NO_SKYCLIP"):
        # [2026-11-22] (EA and Frontline alike) the sky box above is draw-only: no collision, so a trace straight up met NOTHING anywhere, and the
        # cgame snow / rain (cg_nature.cpp CG_RainGlobal: a drop only where the up-trace lands on SURF_SKY,
        # coop_rainSkyStrict 1) treated the whole level as indoors - the snow theme never drew a flake (user: "seems like
        # it almost never happens"). One thin solid SURF_SKY slab at the box's top gives every open column its sky;
        # roofs still stop the trace first, so interiors stay dry. 4096u+ over the highest surface: nothing reaches it.
        _skyclip = B.shader(_skyname + "_clip", 0x4 | flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP, flbsp.CONTENTS_SOLID)
        B.add_brush_planes(_skyclip, [], (blo[0], blo[1], bhi[2] - 16.0), (bhi[0], bhi[1], bhi[2]))
        stats["sky_ceiling_brush"] = [blo[0], blo[1], bhi[0], bhi[1], bhi[2]]
    # [0.7.59, EA decode 2026-11-23, FIDELITY C69] ea_levels "clip_stairs": invisible MONSTER-clip steps over a ramp the
    # original's soldier walks but MOHAA's cannot (walkable normal z >= 0.7 = 45.6 deg): the crypt ramp out of the
    # Nemesis pocket (navmesh polygons 0 -> 1 -> 4, ~46 deg, 84u wide). Each step: a box over [x, x + step] along the
    # ramp, from just under the ramp to the highest floor under the step's run (risers <= 17u: the actor steps 18u).
    # Players are not affected (monsterclip only). Path nodes on the steps come from path_nodes_extra
    _cs = flpack.spec(level, game).get("clip_stairs", []) if game == "ea" and os.environ.get("EA_CLIP_STAIRS") != "0" else []
    if _cs:
        _mclip = B.shader(f"textures/{game}/{level}/hzm_monsterclip", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP, 0x20000)
        _ns = 0
        for _st in _cs:
            (_x0, _x1), (_y0, _y1), _stp = _st["x"], _st["y"], float(_st.get("step", 16.0))
            _ym = (_y0 + _y1) / 2.0
            _z = grid.ground(_x0, _ym, _st["z0"] + 24.0, _st["z0"] - 40.0)
            _x = _x0
            while _x < _x1 - 0.5 and _z is not None:
                _xe = min(_x1, _x + _stp)
                _top = max(g_ for g_ in (grid.ground(_xx, _yy, _z + 40.0, _z - 30.0) for _xx in (_x, (_x + _xe) / 2, _xe)
                                         for _yy in (_y0 + 8, _ym, _y1 - 8)) if g_ is not None)
                _lo = _z - 4.0
                if _top - _lo > 4.0:
                    B.add_brush_planes(_mclip, [], (_x, _y0, _lo), (_xe, _y1, _top))
                    _ns += 1
                _z = _top
                _x = _xe
        stats["clip_stairs"] = _ns

    # [2026-11-15, coordinator QA trial 2] the burning city's horizon glow as a world-space arc behind the pulled-in
    # skyline (ea_levels.json skyline_pull "glow_arc"): an additive, fog-free strip on a circle round the vantage eye,
    # bright just above the horizon and fading up and down, feathered at both ends of its yaw range. Painted into the
    # sky it showed from every place in the level (an orange band over the creek at rg_wreck_1 the original does not
    # have); as geometry at `r` from the vantage it lies past the far plane from the rest of the map.
    _ga = (_skp or {}).get("glow_arc") if game == "ea" else None
    if _ga:
        _ex, _ey = (_skp.get("eye") or (0.0, 0.0))[:2]
        _ez = float(_ga.get("eye_z", -520.0))
        _r = float(_ga.get("r", 4300.0))
        _y0, _y1 = (float(v) for v in _ga["yaw"])
        _fe = float(_ga.get("feather", 15.0))
        _rows = [(-float(_ga.get("dn", 2.0)), 0.0), (float(_ga.get("peak", 1.5)), 1.0),
                 (float(_ga.get("peak", 1.5)) + float(_ga.get("up", 3.5)), 0.35), (float(_ga.get("peak", 1.5)) + 2.6 * float(_ga.get("up", 3.5)), 0.0)]
        _c = [float(v) for v in _ga["rgb"]]
        _gname = f"textures/{game}/{level}/hzm_glowarc"
        shader_lines.append(_gname + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm nonsolid\n\tsurfaceparm nomarks\n\tcull none\n"
                            "\t{\n\t\tmap $whiteimage\n\t\tblendFunc GL_ONE GL_ONE\n\t\trgbGen vertex\n\t\tnofog\n\t}\n}\n")
        _gsh = B.shader(_gname, flbsp.SURF_NOLIGHTMAP | flbsp.SURF_NODLIGHT if hasattr(flbsp, "SURF_NODLIGHT") else flbsp.SURF_NOLIGHTMAP, 0)
        _steps = max(2, int((_y1 - _y0) / 3.0))
        _gv, _gi = [], []
        for _i in range(_steps + 1):
            _yw = _y0 + (_y1 - _y0) * _i / _steps
            _w = min(1.0, max(0.0, min(_yw - _y0, _y1 - _yw) / _fe))
            _w = _w * _w * (3 - 2 * _w)
            _cx, _cy = _ex + _r * math.cos(math.radians(_yw)), _ey + _r * math.sin(math.radians(_yw))
            for _el, _k in _rows:
                _z = _ez + _r * math.tan(math.radians(_el))
                # hot: the original's glow is brightest over each fire, dimmer between ([yaw, gain] bumps on a base)
                _ht = _ga.get("hot")
                _hw = 1.0
                if _ht:
                    _hw = float(_ga.get("base", 0.4)) + sum(float(g_) * math.exp(-0.5 * ((_yw - float(y_)) / float(_ga.get("hot_sigma", 5.0))) ** 2) for y_, g_ in _ht)
                _col = tuple(int(min(255, v * _w * _k * _hw)) for v in _c) + (255,)
                _gv.append(((_cx, _cy, _z), (0.0, 0.0), (0.0, 0.0, 1.0), _col))
        _nr = len(_rows)
        for _i in range(_steps):
            for _j in range(_nr - 1):
                a_, b_ = _i * _nr + _j, (_i + 1) * _nr + _j
                _gi += [a_, b_, b_ + 1, a_, b_ + 1, a_ + 1]
        B.add_soup(_gsh, _gv, _gi)
        stats["glow_arc"] = len(_gv)

    clip = B.shader("textures/common/fl_collision", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP, flbsp.CONTENTS_SOLID)
    # 0.7.24 (EA) collision type 0 is the original's blocker volume: the only entry of the .cdb type table with
    # its top bit set (0x80000005), and on 1_11 74 percent of its area (7,142 of 9,685 m2) has nothing drawn within
    # 25 cm, against 0-1 percent for the ten material types (dirt, wood, stone ...). Built solid it stopped bullets
    # and the AI's sight along every trench lip and field edge (user 2026-11-12: "one huge invisible wall ... my
    # bullets are hitting it"). It is emitted as clip: it still stops players, soldiers and tanks where the
    # original did, and shots, grenades and sight pass. EA_CLIP0=solid brings the old build back for comparison.
    clip0 = B.shader("textures/common/ea_coll_clip", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP,
                     0x10000 | 0x20000 | 0x80000)     # CONTENTS_PLAYERCLIP | MONSTERCLIP | VEHICLECLIP
    nclip0 = 0
    nb = rejected = 0
    ctris = []
    _clip0 = set()
    _ctype = {}     # 0.7.40: collision triangle -> its .cdb collision type (footstep surface)
    for name, vs, ts in coll:
        if os.environ.get("FL_COLL_ONLY") and os.environ["FL_COLL_ONLY"] not in name:
            continue
        P = [X(v) for v in vs]
        for a, b, c, _f in ts:
            a2, b2, c2 = wind(a, b, c, flip_coll)
            ctris.append((P[a2], P[b2], P[c2]))
            if game == "ea" and _f == 0 and os.environ.get("EA_CLIP0") != "solid":
                _clip0.add(ctris[-1])
            if game == "ea":
                _ctype[ctris[-1]] = _f
    added_drawn = []
    # (EA, bullet collision round 4, FIDELITY C83) the original triangles the headroom lift moves or a headroom carve
    # cuts: movement-only deviations, so each keeps a shot-only slab (CONTENTS_WEAPONCLIP: in MASK_SHOT, not in the
    # player / monster masks) on the ORIGINAL surface - bullets stop where they stop on the disc. EA_SHOTKEEP=0 = old
    _shotkeep = []
    # ... and the LIFTED copy is movement-only (player | monster | vehicle clip): where the lift stands it the disc has
    # no surface, so a bullet must not stop there (the 10 'ours blocks' rows: a lifted floor 19u over the disc's)
    _lifted = set()
    _shotkeep_on = game == "ea" and os.environ.get("EA_SHOTKEEP", "1") == "1"
    # [eapolish] 2026-11-10 user: invisible walls are fine where the original had them (1:1 is the bar): the
    # original's own collision is kept as it is - the clip-sheet rebuild (drop / drawn collision / wire) is opt-in
    if game == "ea" and os.environ.get("EA_SHEETS") == "1":
        # [eapolish] blocked only by what you can see (the Frontline polish rule, flsheets.py): a steep collision
        # triangle with nothing drawn within 12u is a floating clip sheet. Sheets standing in front of drawn
        # geometry (within 160u) are dropped and that drawn geometry gets collision of its own; sheets out in the
        # open, with nothing drawn near (the level's boundaries), stay and get a visible barbed-wire edge.
        import flsheets
        rtris = [tuple(X(v) for v in (m["verts"][a], m["verts"][b], m["verts"][c])) for m in meshes for a, b, c in m["tris"]]
        rtris += [tuple(tuple(v[k] + pv[k] for k in range(3)) for v in t) for _r, _s, _sid, tw, pv in sob_models for t in tw]
        for _r, _s, _sid, tw, pv in sob_models:
            if _s in easettle.REST:     # the fallen house corner is drawn over the .cdb's rubble: that stays collision
                rtris += [tuple(tuple(v[k] + pv[k] for k in range(3)) for v in t)
                          for t in easettle.at_rest(_s, tw, abs(X((1.0, 0.0, 0.0))[0] - X((0.0, 0.0, 0.0))[0]))]
        RG = flgeom.TriGrid(rtris, cell=128.0)

        def drawn_near(t, r):
            cx = sum(v[0] for v in t) / 3
            cy = sum(v[1] for v in t) / 3
            cz = sum(v[2] for v in t) / 3
            for j in RG.near(cx, cy, r + 2):
                if flgeom.tri_box((cx, cy, cz), (r, r, r), *RG.tris[j]):
                    return True
            return False
        # long steep collision triangles (EA's trench and bank walls run 800-2,800u in one triangle) are judged piece
        # by piece: split until no edge is over 192u, so the parts standing off the drawn bank (40-80u away) count as
        # floating sheets and the parts on it stay (ea_geothin: 41 invisible spots, 94 of their 119 contacts on these)
        def _split(t, out):
            a, b, c = t
            e = [math.dist(a, b), math.dist(b, c), math.dist(c, a)]
            if max(e) <= 192.0:
                out.append(t)
                return
            ab = tuple((a[k] + b[k]) / 2 for k in range(3))
            bc = tuple((b[k] + c[k]) / 2 for k in range(3))
            ca = tuple((c[k] + a[k]) / 2 for k in range(3))
            for s in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)):
                _split(s, out)
        split_ct = []
        for t in ctris:
            nn = face_normal(*t)
            if nn is not None and abs(nn[2]) < 0.7:
                _split(t, split_ct)
            else:
                split_ct.append(t)
        stats["coll_split"] = len(split_ct) - len(ctris)
        ctris = split_ct
        CG = flgeom.TriGrid(ctris)

        def void_beside(t, n):
            # no floor within 2048u below a point 48u off either face: the sheet holds a level edge
            cx = sum(v[0] for v in t) / 3
            cy = sum(v[1] for v in t) / 3
            zb = min(v[2] for v in t)
            hl = math.hypot(n[0], n[1]) or 1.0
            for sg in (1, -1):
                x, y = cx + sg * 48 * n[0] / hl, cy + sg * 48 * n[1] / hl
                if CG.ground(x, y, zb + 64, zb - 2048) is None:
                    return True
            return False
        # reviewed keep list (ea_levels.json "clip_keep": collision triangle indexes, deterministic per disc level):
        # sheets the walk audit found holding a level edge (dropping them let the walker fall out of the world)
        clip_keep = set(flpack.spec(level, game).get("clip_keep", []))
        tags, keep = [], []
        for k, t in enumerate(ctris):
            n = face_normal(*t)
            # a sheet: steep and, at its centroid OR at two of its three corner-ward points, nothing drawn within 12u
            # (the centroid alone let large clip triangles with one drawn corner through: 41 invisible spots)
            sheet = False
            if n is not None and abs(n[2]) < 0.7:
                if not drawn_near(t, 12.0):
                    sheet = True
                else:
                    c3 = [sum(v[k] for v in t) / 3 for k in range(3)]
                    und = 0
                    for v in t:
                        q = tuple(c3[k] * 0.3 + v[k] * 0.7 for k in range(3))
                        if not drawn_near((q, q, q), 12.0):
                            und += 1
                    sheet = und >= 2
            tags.append(1 if sheet else 0)
            if sheet and (not drawn_near(t, 64.0) or void_beside(t, n) or k in clip_keep):
                keep.append((k,))
        ctris, _tg, added_drawn, srep = flsheets.replace(ctris, tags, [(k,) for k in range(len(ctris))],
                                                         lambda f: f == 1, rtris, keep=keep, near=96.0)
        kept_tris = srep.pop("kept_tris")
        stats["sheets_dropped"] = srep.pop("dropped_list", [])
        stats["sheets"] = srep
        # the edges of the world (flcliff.py, the Frontline polish recipe): where a walkable floor now ends over
        # nothing, a 160u clip wall - drawn as the same barbed-wire edge, so it is never an invisible wall
        import flcliff
        cw, stats["cliffs"] = flcliff.walls(ctris + added_drawn, flgeom.TriGrid(ctris + added_drawn))
        ctris += cw
        kept_tris += cw
        # barbed wire ONLY where an edge has nothing visible to stop the player: a kept sheet (or edge wall) with the
        # original's drawn geometry within 96u (a bank, a trench wall, rubble, a house) already shows why the way ends
        # - there the drawn geometry gets collision of its own (as for the dropped sheets) and no wire is strung
        # (coordinator 2026-11-10: wire along every trench wall would look absurd)
        bare, by_drawn = [], []
        for t in kept_tris:
            (by_drawn if drawn_near(t, 96.0) else bare).append(t)
        if by_drawn:
            _o, _f, more_drawn, _r = flsheets.replace(by_drawn + [], [1] * len(by_drawn), [(k,) for k in range(len(by_drawn))],
                                                      lambda f: f == 1, rtris, keep=[], near=96.0)
            added_drawn += more_drawn
        stats["sheets"]["edges_by_drawn"] = len(by_drawn)
        stats["sheets"]["edges_bare"] = len(bare)
        kept_tris = bare
        wire = B.shader("textures/mohcommon/barbwire", 0, 0)
        GW = flgeom.TriGrid(ctris)
        nfe = 0
        for (x0, y0, z0), (x1, y1, z1) in flsheets.edges(kept_tris, GW.ground):
            L_ = math.hypot(x1 - x0, y1 - y0)
            q = [((x0, y0, z0), (0.0, 1.0)), ((x1, y1, z1), (L_ / 64.0, 1.0)),
                 ((x1, y1, z1 + 64.0), (L_ / 64.0, 0.0)), ((x0, y0, z0 + 64.0), (0.0, 0.0))]
            B.add_soup(wire, [(pp, st, (0.0, 0.0, 1.0), med_light + (255,)) for pp, st in q], [0, 1, 2, 0, 2, 3])
            nfe += 1
        stats["sheets"]["visible_edges"] = nfe
    if game == "ea" and not os.environ.get("EA_NO_HEADROOM"):
        # 0.7.7 headroom relief: European Assault's soldier is shorter than MOHAA's 94u standing box, so a door
        # header, beam or stair ceiling 78-103u over the floor let the original's player through and stops ours (an
        # invisible wall at head height, on a stair from the downhill side only) - and stops every AI for good, the
        # AI box cannot crouch (the partisans never left their cellar: its door header hangs 85u over the stair).
        # A HANGING collision triangle (not facing up; every vertex 78u+ over the ground
        # around it) gets its vertices that hang lower than 104u lifted to 104u; never up through a floor above.
        _hg = flgeom.TriGrid(ctris, cell=64.0)
        _hc = {}

        def _hgr(x, y, ztop, zbot):
            # the highest FLOOR (a collision triangle facing up) under (x, y) between zbot and ztop; a ceiling below
            # the vertex is not ground (TriGrid.ground takes both)
            best_ = None
            for i_ in _hg.near(x, y, 1):
                a_, b_, c_ = _hg.tris[i_]
                m_ = flgeom._cross(flgeom._sub(b_, a_), flgeom._sub(c_, a_))
                if m_[2] <= 1e-9 or m_[2] / math.sqrt(flgeom._dot(m_, m_)) < 0.5:
                    continue
                d1 = (x - b_[0]) * (a_[1] - b_[1]) - (a_[0] - b_[0]) * (y - b_[1])
                d2 = (x - c_[0]) * (b_[1] - c_[1]) - (b_[0] - c_[0]) * (y - c_[1])
                d3 = (x - a_[0]) * (c_[1] - a_[1]) - (c_[0] - a_[0]) * (y - a_[1])
                if (d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0):
                    continue
                z_ = a_[2] - (m_[0] * (x - a_[0]) + m_[1] * (y - a_[1])) / m_[2]
                if zbot <= z_ <= ztop and (best_ is None or z_ > best_):
                    best_ = z_
            return best_

        def _hz(v):
            # (floor straight under the vertex, highest floor within the 45u square the standing hull rests on)
            k_ = (round(v[0], 1), round(v[1], 1), round(v[2], 1))
            if k_ in _hc:
                return _hc[k_]
            d_ = _hgr(v[0], v[1], v[2] - 4.0, v[2] - 200.0)
            best_ = d_
            for dx_ in (-45, -30, -15, 0, 15, 30, 45):      # 30u of hull + the brush's own thickness
                for dy_ in (-45, -30, -15, 0, 15, 30, 45):
                    g_ = _hgr(v[0] + dx_, v[1] + dy_, v[2] - 4.0, v[2] - 200.0)
                    if g_ is not None and (best_ is None or g_ > best_):
                        best_ = g_
            if d_ is None:
                d_ = best_      # 0.7.11: a header vertex in the door jamb has no floor straight under it
            _hc[k_] = (d_, best_)
            return _hc[k_]
        _out, _nv, _nt, _nup, _hp = [], 0, 0, 0, []
        _hdbg = [float(c) for c in os.environ["EA_HEADDBG"].split(",")] if os.environ.get("EA_HEADDBG") else None
        for t in ctris:
            n_ = flgeom._cross(flgeom._sub(t[1], t[0]), flgeom._sub(t[2], t[0]))
            l_ = math.sqrt(flgeom._dot(n_, n_))
            if l_ < 1e-6:
                _out.append(t)
                continue
            # 0.7.10: a triangle that faces up is relieved too when it hangs (a roof slope or an upper stair flight
            # 78-98u over the steps below it: the Nebelwerfer house's stair). Its own neighbours (the next tread of
            # the same flight) are floor within 50u, so an ordinary floor or stair is never touched.
            _up = n_[2] / l_ >= 0.5
            gs_ = [_hz(v) for v in t]
            # hanging: every vertex 78u+ over the floor under it (the original's soldier stood there) and 50u+ over
            # the floor around it (a wall standing on a ledge is not hanging over the ledge)
            _dn = n_[2] / l_ <= -0.5
            bs_ = []
            _cx = (t[0][0] + t[1][0] + t[2][0]) / 3.0
            _cy = (t[0][1] + t[1][1] + t[2][1]) / 3.0
            _why = ""
            for v, (d_, r_) in zip(t, gs_):
                if d_ is not None and v[2] - d_ < 78.0:
                    # 0.7.11: the vertex may sit on the edge of a landing beside the door: read the floor 3u inside
                    _l = math.hypot(_cx - v[0], _cy - v[1])
                    if _l > 6.0:
                        _d2 = _hgr(v[0] + (_cx - v[0]) * 3.0 / _l, v[1] + (_cy - v[1]) * 3.0 / _l, v[2] - 4.0, v[2] - 200.0)
                        if _d2 is not None and v[2] - _d2 >= 78.0:
                            d_ = _d2
                            if v[2] - r_ < 50.0 or r_ > _d2 + 30.0:
                                r_ = _d2
                if d_ is None:
                    # 0.7.11: no floor within 200u under it. High over a floor far below (the top of the wall over
                    # a door): passes, unmoved. Nothing under it at all (a wall foot under the floor): not hanging.
                    _l = math.hypot(_cx - v[0], _cy - v[1]) or 1.0     # also 3u inside: the vertex may be on the wall's edge
                    if _hgr(v[0], v[1], v[2] - 4.0, v[2] - 1500.0) is None and _hgr(v[0] + (_cx - v[0]) * 3.0 / _l, v[1] + (_cy - v[1]) * 3.0 / _l, v[2] - 4.0, v[2] - 1500.0) is None:
                        bs_ = None
                        _why = "void under"
                        break
                    bs_.append(None)
                elif v[2] - d_ < 78.0:
                    bs_ = None
                    _why = "under 78 %.1f" % (v[2] - d_)
                    break
                elif v[2] - r_ < 50.0:
                    if not _dn:
                        bs_ = None
                        _why = "ledge %.1f" % (v[2] - r_)
                        break
                    bs_.append(d_)      # 0.7.11: an underside beside a stair tread: over the floor straight under it
                else:
                    bs_.append(r_)
            if _hdbg and abs(_cx - _hdbg[0]) < 120 and abs(_cy - _hdbg[1]) < 120:
                print("HEADDBG", [tuple(round(c, 1) for c in v) for v in t], "bases", bs_, _why)
            if bs_ is None or all(b_ is None for b_ in bs_):
                _out.append(t)
                continue
            nt_ = []
            ch_ = False
            for v, r_ in zip(t, bs_):
                if r_ is None:
                    nt_.append(v)
                    continue
                z_ = r_ + 104.0     # 0.7.11: 98 left 94u less the two 2u collision prisms (floor up, header down)
                if v[2] < z_:
                    f_ = _hgr(v[0], v[1], z_ + 8.0, v[2] + 1.0)
                    if f_ is not None:
                        z_ = min(z_, f_ - 2.5)      # 0.7.11: was 6.0 (left 92u under a 100u header)
                    if z_ > v[2] + 0.5:
                        nt_.append((v[0], v[1], z_))
                        _nv += 1
                        ch_ = True
                        continue
                nt_.append(v)
            _nt += 1 if ch_ else 0
            if ch_:
                if t not in _clip0:
                    _shotkeep.append(t)
                    _lifted.add(tuple(nt_))
                _nup += 1 if _up else 0
                _hp.append((sum(v[0] for v in t) / 3.0, sum(v[1] for v in t) / 3.0, min(v[2] for v in t)))
            _out.append(tuple(nt_))
            if t in _clip0:
                _clip0.add(tuple(nt_))
            if t in _ctype:
                _ctype[tuple(nt_)] = _ctype[t]
        ctris = _out
        _hcl = []
        for p_ in _hp:
            for c_ in _hcl:
                if abs(c_[0] - p_[0]) < 160 and abs(c_[1] - p_[1]) < 160 and abs(c_[2] - p_[2]) < 120:
                    c_[3] += 1
                    break
            else:
                _hcl.append([round(p_[0]), round(p_[1]), round(p_[2]), 1])
        stats["headroom"] = {"triangles": _nt, "vertices": _nv, "up_facing": _nup, "places": _hcl}
    # 0.7.25 (EA) the original lays an invisible ramp (collision type 0) over drawn steps that have no collision
    # of their own; the church's basement stair is one at 47 degrees. EA walks it, MOHAA does not walk a floor
    # steeper than 45.6 degrees (normal z 0.7): the user could not climb it either way. Such a ramp (normal z
    # 0.55-0.72, 24u or taller) is emitted as steps instead: 16u clip columns on its footprint whose tops follow the
    # ramp in 12u risers (under the 18u step), same place, same height. EA_RAMPSTEPS=0 keeps the plain ramp.
    def _columns(t, shader_, quant=None, depth=24.0, cell=16, gap_off=None):
        """16u axial clip columns on triangle t's footprint, their tops on its plane (quant: tops stepped to that
        rise). Axial boxes have no sloped edge faces for the player hull to snag on (a thin prism on one big deck
        triangle stopped the player on the bridge: the engine bevels brushes on the axes only).
        0.7.27: a cell counts when any of 16 points across it (4u apart) is on the triangle - the cell centre
        alone missed the bridge's long narrow deck triangles, and a 72-96u strip of the deck had no floor again
        (0.7.25-0.7.26: the walkers dropped into the stream). gap_off (the object's pivot): only cells with no
        level collision floor 10u under to 8u over the deck, tested per cell, not per triangle (the bank
        slope 10-27u under the deck's ends passed for its floor: walkers went down it under the deck)."""
        n_ = face_normal(*t)
        if n_ is None or abs(n_[2]) < 1e-3:
            return []
        a_, b_, c_ = t
        d_ = n_[0] * a_[0] + n_[1] * a_[1] + n_[2] * a_[2]
        xs_ = [v[0] for v in t]
        ys_ = [v[1] for v in t]
        z0_ = min(v[2] for v in t)

        def _inside(x_, y_):
            def s_(p1, p2):
                return (x_ - p2[0]) * (p1[1] - p2[1]) - (p1[0] - p2[0]) * (y_ - p2[1])
            e1, e2, e3 = s_(a_, b_), s_(b_, c_), s_(c_, a_)
            return not ((e1 < 0 or e2 < 0 or e3 < 0) and (e1 > 0 or e2 > 0 or e3 > 0))
        ids_ = []
        h_ = cell / 2.0
        gx_ = int(min(xs_) // cell) * cell
        while gx_ < max(xs_):
            gy_ = int(min(ys_) // cell) * cell
            while gy_ < max(ys_):
                cx_, cy_ = gx_ + h_, gy_ + h_
                _st = [2.0 + 4.0 * k_ for k_ in range(int(cell // 4))]
                if _inside(cx_, cy_) or any(_inside(gx_ + ox_, gy_ + oy_) for ox_ in _st for oy_ in _st):
                    zr_ = (d_ - n_[0] * cx_ - n_[1] * cy_) / n_[2]
                    zq_ = z0_ + math.floor((zr_ - z0_) / quant) * quant if quant else round(zr_)
                    if gap_off is not None and _cg.ground(cx_ + gap_off[0], cy_ + gap_off[1], zr_ + gap_off[2] + 8.0,
                                                          zr_ + gap_off[2] - 10.0) is not None:
                        gy_ += cell
                        continue
                    ids_.append(B.add_brush_planes(shader_, [], (gx_, gy_, zq_ - depth), (gx_ + cell, gy_ + cell, zq_)))
                gy_ += cell
            gx_ += cell
        return ids_

    def _is_ramp(t):
        n_ = face_normal(*t)
        if n_ is None or not (0.55 <= abs(n_[2]) < 0.72):
            return False
        zs_ = [v[2] for v in t]
        return max(zs_) - min(zs_) >= 24.0

    # 0.7.27 (EA) one stair profile per ramp PLANE, fitted to the room over it. 0.7.25 stepped each triangle on its
    # own lowest vertex, so the two triangles of one ramp disagreed by up to 12u (24-36u risers on the altar steps'
    # east flight). And a stair walked by EA's shorter soldier passes under headers MOHAA's 94u box cannot: the
    # church basement stair rises under the church's west wall footing (the wall bottom 104u over the tread, the
    # ground outside right above it - it cannot be lifted), and the engine steps up only with 18u (else 9u) free
    # over the box (bg_slidemove.cpp PM_StepSlideMove): the user stopped one step up, every time. So each 8u column
    # is lowered until a box standing on it - at the rearmost place it still stands on it - fits with a 9u step of
    # room, and each riser is held to 16u where the box has 18u of room, 8u where it has only 9u. The feet run
    # under the drawn treads there (at most ~30u, only under the header); elsewhere the profile is as before.
    _rs_on = game == "ea" and os.environ.get("EA_RAMPSTEPS", "1") == "1"
    _rmp = [t for t in ctris if t in _clip0 and _is_ramp(t)] if _rs_on else []
    _rset = set(_rmp)
    _rgroups = {}
    for t in _rmp:
        n_ = face_normal(*t)
        if n_[2] < 0:
            n_ = (-n_[0], -n_[1], -n_[2])
        d_ = n_[0] * t[0][0] + n_[1] * t[0][1] + n_[2] * t[0][2]
        _rgroups.setdefault((round(n_[0], 2), round(n_[1], 2), round(n_[2], 2), round(d_ / 4.0)), []).append((t, n_, d_))
    _OG = flgeom.TriGrid([t for t in ctris if t not in _rset], cell=64.0) if _rmp else None

    def _room(x_, y_, ax_, t_, lift_):
        """a standing box on top t_, lifted lift_, has nothing over it from t_+40 up (the stair's own risers and
        treads are under t_+40). ax_ 0/1: the stair runs along x/y; the box is 4u wide across it (side walls are
        not ceilings) and the hull's 15u (+2u slab) along it."""
        lo_, hi_ = t_ + 40.0, t_ + lift_ + 94.0 + 2.0
        h_ = (17.0, 4.0, (hi_ - lo_) / 2.0) if ax_ == 0 else (4.0, 17.0, (hi_ - lo_) / 2.0)
        c_ = (x_, y_, (lo_ + hi_) / 2.0)
        for i_ in _OG.near(x_, y_, 24.0):
            if flgeom.tri_box(c_, h_, *_OG.tris[i_]):
                return False
        return True
    nsteps = 0
    _rlow = []
    for _k in sorted(_rgroups):
        _g = _rgroups[_k]
        n_ = _g[0][1]
        d_ = sum(e[2] for e in _g) / len(_g)
        zb_ = min(v[2] for t, _n, _d in _g for v in t)
        zt_ = max(v[2] for t, _n, _d in _g for v in t)
        hl_ = math.hypot(n_[0], n_[1]) or 1.0
        ux_, uy_ = -n_[0] / hl_, -n_[1] / hl_          # uphill, horizontal
        ax_ = 0 if abs(ux_) >= abs(uy_) else 1
        cols_ = {}
        for t, _n, _d in _g:
            a_, b_, c_ = t

            def _inside(x_, y_):
                def s_(p1, p2):
                    return (x_ - p2[0]) * (p1[1] - p2[1]) - (p1[0] - p2[0]) * (y_ - p2[1])
                e1, e2, e3 = s_(a_, b_), s_(b_, c_), s_(c_, a_)
                return not ((e1 < 0 or e2 < 0 or e3 < 0) and (e1 > 0 or e2 > 0 or e3 > 0))
            gx_ = int(min(v[0] for v in t) // 8) * 8
            while gx_ < max(v[0] for v in t):
                gy_ = int(min(v[1] for v in t) // 8) * 8
                while gy_ < max(v[1] for v in t):
                    # a cell the ramp covers any corner of (centres only left the top row short at a slanted
                    # edge: 24-36u up onto the sanctuary), its top on the ramp to the nearest 12u, never over its top
                    if (gx_, gy_) not in cols_ and any(_inside(gx_ + ox_, gy_ + oy_) for ox_, oy_ in ((4, 4), (0.5, 0.5), (7.5, 0.5), (0.5, 7.5), (7.5, 7.5))):
                        zr_ = (d_ - n_[0] * (gx_ + 4.0) - n_[1] * (gy_ + 4.0)) / n_[2]
                        cols_[(gx_, gy_)] = min(zt_, zb_ + round((zr_ - zb_) / 12.0) * 12.0)
                    gy_ += 8
                gx_ += 8
        # the box standing on a column at its rearmost: centre 19u downhill of the column centre
        back_ = lambda gx_, gy_: (gx_ + 4.0 - 19.0 * ux_, gy_ + 4.0 - 19.0 * uy_)
        tops_ = {}
        for (gx_, gy_), t0_ in cols_.items():
            bx_, by_ = back_(gx_, gy_)
            tt_ = t0_
            while tt_ > t0_ - 72.0 and not _room(bx_, by_, ax_, tt_, 9.0):
                tt_ -= 1.0
            tops_[(gx_, gy_)] = tt_ if tt_ > t0_ - 72.0 else t0_
        cap_ = dict(tops_)
        # risers along each lane (uphill order): 16u where the box has an 18u step of room, 8u where only 9u
        lanes_ = {}
        for (gx_, gy_) in tops_:
            lat_ = round(((gx_ + 4.0) * -uy_ + (gy_ + 4.0) * ux_) / 8.0)
            lanes_.setdefault(lat_, []).append((gx_, gy_))
        for lat_, cs_ in lanes_.items():
            cs_.sort(key=lambda c: (c[0] + 4.0) * ux_ + (c[1] + 4.0) * uy_)
            prev_ = zb_
            for c in cs_:
                bx_, by_ = back_(*c)
                r_ = 16.0 if _room(bx_, by_, ax_, prev_, 18.0) else 8.0
                tops_[c] = min(tops_[c], prev_ + r_)
                prev_ = tops_[c]
            # the floor the lane steps out onto (8u past its last column): a ramp narrower than its drawn flight
            # (the altar's east wedge) ended 24-36u under the sanctuary - the lane's last columns climb to it in
            # 16u risers, never over their room cap
            lx_, ly_ = cs_[-1][0] + 4.0 + 8.0 * ux_, cs_[-1][1] + 4.0 + 8.0 * uy_
            up_ = grid.ground(lx_, ly_, prev_ + 40.0, prev_ - 8.0)
            if up_ is not None and up_ - prev_ > 16.0:
                nxt_ = up_
                for c in reversed(cs_):
                    if nxt_ - tops_[c] <= 16.0:
                        break
                    tops_[c] = min(cap_[c], nxt_ - 16.0)
                    nxt_ = tops_[c]
        # a side edge: where the level's floor beside a column (any direction) stands 17-36u over it, the
        # column takes half that rise (a ramp narrower than its drawn flight - the altar's east wedge - left a 24u
        # lip up onto the sanctuary across its slope, x >= 5280 on 1_11)
        # (three passes: a lifted column is a floor for its own downhill neighbour - the wedge is two columns deep at
        # its east end, -527 / -515 under a -491 edge)
        _lift = {}
        for _pass in range(3):
            _new = {}
            for (gx_, gy_), tt_ in tops_.items():
                best_ = None
                for ox_, oy_ in ((8, 0), (-8, 0), (0, 8), (0, -8)):
                    # (a neighbour cell may be a column and still carry the level's own higher floor: the
                    # sanctuary's edge overlaps the wedge's top cells)
                    g_ = _OG.ground(gx_ + 4.0 + ox_, gy_ + 4.0 + oy_, tt_ + 40.0, tt_ + 2.0)   # not the ramps
                    nt_ = _lift.get((gx_ + ox_, gy_ + oy_))     # a column counts only once it was lifted itself
                    if nt_ is not None and (g_ is None or nt_ > g_):
                        g_ = nt_
                    if g_ is not None and 17.0 <= g_ - tt_ <= 36.0 and (best_ is None or g_ > best_):
                        best_ = g_
                if best_ is not None:
                    mid_ = round((tt_ + best_) / 2.0)
                    bx_, by_ = back_(gx_, gy_)
                    if _room(bx_, by_, ax_, mid_, 9.0):
                        _new[(gx_, gy_)] = mid_
                        if os.environ.get("EA_LIPDBG"):
                            print("RAMPLIP", _pass, gx_, gy_, tt_, best_, mid_)
            if not _new:
                break
            for c, v in _new.items():
                if v > tops_[c]:
                    tops_[c] = v
                    _lift[c] = v
        stats["ramp_side_lips"] = stats.get("ramp_side_lips", 0) + len(_lift)
        for (gx_, gy_), tt_ in sorted(tops_.items()):
            B.add_brush_planes(clip0, [], (gx_, gy_, tt_ - 24.0), (gx_ + 8, gy_ + 8, tt_))
            nb += 1
            if tt_ < cols_[(gx_, gy_)] - 0.5:
                _rlow.append(round(cols_[(gx_, gy_)] - tt_))
        nsteps += len(_g)
        stats.setdefault("ramp_steps_at", []).append([round(sum(v[j] for t, _n, _d in _g for v in t) / (3 * len(_g))) for j in range(3)])
    stats["ramp_cols_lowered"] = [len(_rlow), max(_rlow) if _rlow else 0]
    # 0.7.30 (EA) door clearances, engine-forced (coordinator 2026-11-13, as Frontline's lintel clearances): ea_levels.json
    # "headroom_carve" boxes [x0, y0, z0, x1, y1, z1] cut the collision inside them (exact convex subtraction, the
    # drawn arch untouched). The barn by the hut point (2000, -2850): its only door is an arch 76u high over the floor,
    # under MOHAA's 94u box - the men who spawn inside never got out (EA's soldier is shorter).
    _carve = flpack.spec(level, game).get("headroom_carve", []) if game == "ea" else []
    if _carve:
        def _csplit(poly_, n_, d_):
            ins_, out_ = [], []
            for i_ in range(len(poly_)):
                p_, q_ = poly_[i_], poly_[(i_ + 1) % len(poly_)]
                dp_ = n_[0] * p_[0] + n_[1] * p_[1] + n_[2] * p_[2] - d_
                dq_ = n_[0] * q_[0] + n_[1] * q_[1] + n_[2] * q_[2] - d_
                if dp_ <= 0:
                    ins_.append(p_)
                if dp_ >= 0:
                    out_.append(p_)
                if (dp_ < 0 < dq_) or (dq_ < 0 < dp_):
                    f_ = dp_ / (dp_ - dq_)
                    x_ = tuple(p_[k_] + f_ * (q_[k_] - p_[k_]) for k_ in range(3))
                    ins_.append(x_)
                    out_.append(x_)
            return (ins_ if len(ins_) >= 3 else None), (out_ if len(out_) >= 3 else None)

        def _csub(poly_, lo_, hi_):
            pieces_, cur_ = [], poly_
            for n_, d_ in (((1, 0, 0), hi_[0]), ((-1, 0, 0), -lo_[0]), ((0, 1, 0), hi_[1]), ((0, -1, 0), -lo_[1]),
                           ((0, 0, 1), hi_[2]), ((0, 0, -1), -lo_[2])):
                in_, out_ = _csplit(cur_, n_, d_)
                if out_:
                    pieces_.append(out_)
                if not in_:
                    return pieces_
                cur_ = in_
            return pieces_
        _ncut = 0
        for bx_ in _carve:
            lo_, hi_ = bx_[0:3], bx_[3:6]
            # 0.7.64 (absence gate 2026-11-24) an optional 7th value: cut only triangles with |normal z| >= it (overhangs,
            # rubble slopes, leaning beams over the original's walk; a wall face beside it is never holed)
            _mnz = float(bx_[6]) if len(bx_) > 6 else 0.0
            _new = []
            for t in ctris:
                if t in _rset or min(v[k] for v in t for k in (0,)) > hi_[0] or max(v[0] for v in t) < lo_[0] \
                        or min(v[1] for v in t) > hi_[1] or max(v[1] for v in t) < lo_[1] \
                        or min(v[2] for v in t) > hi_[2] or max(v[2] for v in t) < lo_[2]:
                    _new.append(t)
                    continue
                if _mnz > 0:
                    _e1 = [t[1][k] - t[0][k] for k in range(3)]
                    _e2 = [t[2][k] - t[0][k] for k in range(3)]
                    _nz = _e1[0] * _e2[1] - _e1[1] * _e2[0]
                    _nl = ((_e1[1] * _e2[2] - _e1[2] * _e2[1]) ** 2 + (_e1[2] * _e2[0] - _e1[0] * _e2[2]) ** 2 + _nz * _nz) ** 0.5
                    if _nl < 1e-9 or abs(_nz) / _nl < _mnz:
                        _new.append(t)
                        continue
                _ncut += 1
                c0_ = t in _clip0
                if not c0_:
                    _shotkeep.append(t)
                for pc_ in _csub([tuple(v) for v in t], lo_, hi_):
                    for j_ in range(1, len(pc_) - 1):
                        nt_ = (tuple(pc_[0]), tuple(pc_[j_]), tuple(pc_[j_ + 1]))
                        _new.append(nt_)
                        if c0_:
                            _clip0.add(nt_)
                        if t in _lifted:
                            _lifted.add(nt_)
                        if t in _ctype:
                            _ctype[nt_] = _ctype[t]
            ctris = _new
        stats["headroom_carved"] = _ncut
    # 0.7.27 (EA) floor slabs with vertical edge faces (flbsp.add_prism vertical_sides; EA_VPRISM=0: the old slabs)
    _vprism = game == "ea" and os.environ.get("EA_VPRISM", "1") == "1"
    # 0.7.40 (EA) footsteps: the original picks its step sound by the collision type's surface (code-decode agent,
    # CODE_FINDINGS_footsteps.md: .cdb type -> sec8 type table +6 -> engine surface): 8 Snow / 11 SnowSlush -> snow,
    # 1 WoodSolid / 5 WoodHollow -> wood, 3 / 7 Concrete -> rock, 6 SandDry -> sand, 4 / 10 Metal -> metal, 9 GlassShatter
    # -> glass; 0 (blocker) and 2 (none) keep the plain clip. MOHAA reads the step surface off the brush side's shader
    # flags, so each surface gets its own collision shader. EA_STEPS=0: the plain clip everywhere (no surfaceparm)
    _steps = {}
    if game == "ea" and os.environ.get("EA_STEPS", "1") == "1":
        _sf = {8: ("snow", 0x4000000), 11: ("snow", 0x4000000), 1: ("wood", 0x4000), 5: ("wood", 0x4000),
               3: ("rock", 0x10000), 7: ("rock", 0x10000), 6: ("sand", 0x1000000), 4: ("metal", 0x8000),
               10: ("metal", 0x8000), 9: ("glass", 0x400000)}
        # [flrest102 2026-12-05, EA FIDELITY C182] type 5 is the disc's OTHER wood: its type-table record's +6 surface is
        # 4 WoodHollow (type 1: 5 WoodSolid), read by DEFAULT.XBE 0x70810 (table[type].u16 @ +6, the table at
        # [0x3bc9f4]) from the hit triangle's type, and the bullet impact event is built from that surface
        # (0x1432d0: "%sProjType_%s_%s" -> PC_/ProjType_Bullet_WoodHollow, its own hollow knock). It keeps MOHAA's
        # SURF_WOOD (steps, decal, bullet physics) under its OWN shader name, so the client's fxmap 'hitsnd' line can
        # give it the hollow impact (eadiscsfx coop_ea_bh_woodhollow); the hitsfx prefix fl_collision_wood still covers
        # it (types 1 and 5 name the same particle). EA_WOODHOLLOW=0: one wood shader (the old conversion)
        if os.environ.get("EA_WOODHOLLOW", "1") != "0":
            _sf[5] = ("woodhollow", 0x4000)
        _shs = {}
        for k_, (nm_, fl_) in _sf.items():
            if nm_ not in _shs:
                _shs[nm_] = B.shader("textures/common/fl_collision_" + nm_, flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | fl_,
                                     flbsp.CONTENTS_SOLID)
            _steps[k_] = _shs[nm_]
    _nsteps = {}
    _mo = {}

    def _moveonly(sh_):
        # the same shader name / surface flags with movement-only contents (CONTENTS_PLAYERCLIP | MONSTERCLIP | VEHICLECLIP)
        if sh_ not in _mo:
            nm_, fl_, _c = B.shaders[sh_]
            _mo[sh_] = B.shader(nm_ + "_moveonly", fl_, 0x10000 | 0x20000 | 0x80000)
        return _mo[sh_]
    for t in ctris:
        c0 = t in _clip0
        if t in _rset:
            continue
        _sh = clip
        if not c0 and _steps:
            _sh = _steps.get(_ctype.get(t), clip)
            _nsteps[_ctype.get(t)] = _nsteps.get(_ctype.get(t), 0) + 1
        # 0.7.61 (EA, absence gate 2026-11-24) the .cdb slabs are 1u (+-0.5u about the original's surface; were 4u):
        # the 2u-proud slab stopped bullets grazing posts, sills and wall tops beside what is drawn (1_11 shot audit
        # 1,998 -> 780 failed rays, step fails 185 -> 156 places). EA_COLL_THICK=4: the old slabs
        _thk = float(os.environ.get("EA_COLL_THICK", "1")) if game == "ea" else float(os.environ.get("FL_THICK", "4"))
        if _shotkeep_on and not c0 and t in _lifted:
            _sh = _moveonly(_sh)
        if B.add_prism(clip0 if c0 else _sh, *t, thickness=_thk, centered=True,
                       vertical_sides=_vprism) is None:
            rejected += 1
        else:
            nb += 1
            nclip0 += c0
    stats["coll_clip0"] = nclip0
    # [eawire 2026-12-17] (EA) a class-0 blocker wall (1u movement clip) with no floor on one side and floor on the
    # other backs onto void: a man whose move crosses 1u in one step (failsafe noclip, an animation's root step) goes
    # through and falls out of the world (1_11 walk1 ent 510, walk4 ent 482 at 5166 -3901, south of the church). It
    # gets a 16u clip slab more, outward on the void side only, from its face: nothing drawn, the walkable side
    # unchanged, shots still pass. EA_VOIDBACK=0 = not added
    # (run at the end, over every brush the map has by then: see before the BSP write)
    if _shotkeep_on and _shotkeep:
        stats["coll_lifted_moveonly"] = sum(1 for t in ctris if t in _lifted)
        _shs2, _nsk = {}, 0
        for t in dict.fromkeys(_shotkeep):
            _ty = _ctype.get(t)
            _nm, _fl = {8: ("snow", 0x4000000), 11: ("snow", 0x4000000), 1: ("wood", 0x4000), 5: ("wood", 0x4000),
                        3: ("rock", 0x10000), 7: ("rock", 0x10000), 6: ("sand", 0x1000000), 4: ("metal", 0x8000),
                        10: ("metal", 0x8000), 9: ("glass", 0x400000)}.get(_ty, ("plain", 0))
            if _nm not in _shs2:
                _shs2[_nm] = B.shader("textures/common/ea_collshot_" + _nm, flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP | _fl,
                                      0x40000)      # CONTENTS_WEAPONCLIP
            _thk = float(os.environ.get("EA_COLL_THICK", "1"))
            if B.add_prism(_shs2[_nm], *t, thickness=_thk, centered=True, vertical_sides=_vprism) is not None:
                _nsk += 1
        stats["coll_shotkeep"] = _nsk
    if _nsteps:
        stats["coll_steps"] = {str(k_): v_ for k_, v_ in sorted(_nsteps.items(), key=lambda kv: str(kv[0]))}
    # 0.7.26 (EA) step lips: ea_levels.json "lip_steps" (generated by the lip sweep on the walk audit, deterministic
    # per disc level): a floor edge 18-32u high in the walkable area is over MOHAA's 18u step - the user's "random
    # invisible walls", two thirds of them collision standing above what is drawn. Each gets a 16u clip box on its
    # low side at half the rise: two steps of 9-16u. Clip only (players and soldiers), shots are not touched.
    _lips = flpack.spec(level, game).get("lip_steps", []) if game == "ea" and os.environ.get("EA_LIPS", "1") == "1" else []
    _seen_l = set()
    _lskip = 0
    for lx_, ly_, lz_, lr_ in _lips:
        k_ = (int(lx_ // 16), int(ly_ // 16), int(lz_ // 8))
        if k_ in _seen_l:
            continue
        # the box stands on the collision floor under its own centre (a box set at the cell's height floated over
        # a floor sloping away and its back became a new wall: the first re-sweep found 1,764 lips onto boxes)
        g_ = grid.ground(lx_, ly_, lz_ + 20.0, lz_ - 40.0)
        top_ = lz_ + lr_
        if g_ is None or not (18.0 < top_ - g_ <= 36.0):
            _lskip += 1
            continue
        # 0.7.28: no lip box on a ramp. The sweep ran on older collision; where a stair has since become a ramp
        # (ramp steps, 0.7.25+) a box on it stands proud of the ramp by more than a step (the partisan cellar
        # stair: 19.5u over the ramp, 5u over the landing) and the AI went down that stair but never back up: skipped where the box's own downhill side
        # would be over a step.
        _gs = [grid.ground(lx_ + dx_, ly_ + dy_, lz_ + 20.0, lz_ - 40.0) for dx_, dy_ in ((-8, 0), (8, 0), (0, -8), (0, 8))]
        _gs = [v_ for v_ in _gs if v_ is not None]
        if len(_gs) == 4 and max(_gs) - min(_gs) > 6.0 and g_ + (top_ - g_) / 2.0 - min(_gs) > 17.5:
            _lskip += 1
            stats["lip_steps_ramp"] = stats.get("lip_steps_ramp", 0) + 1
            continue
        _seen_l.add(k_)
        B.add_brush_planes(clip0, [], (lx_ - 8.0, ly_ - 8.0, g_ - 32.0), (lx_ + 8.0, ly_ + 8.0, g_ + (top_ - g_) / 2.0))
        nb += 1
    stats["lip_steps_skipped"] = _lskip
    stats["lip_steps"] = len(_seen_l)
    stats["ramp_steps"] = nsteps
    drawnclip = B.shader("textures/common/ea_coll_drawn", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP, flbsp.CONTENTS_SOLID)
    for t in added_drawn:
        if B.add_prism(drawnclip, *t, thickness=4.0, centered=True) is not None:
            nb += 1

    # [eapolish] visible collision for the smart objects: thin slabs on their drawn triangles
    sobclip = B.shader("textures/common/ea_coll_sob", flbsp.SURF_NODRAW | flbsp.SURF_NOLIGHTMAP, flbsp.CONTENTS_SOLID)
    # 0.7.62 (EA, absence gate): the smart-object slabs 1u about the drawn surface as the .cdb slabs (0.7.61); 4u
    # slabs stood 2u proud of the drawn tombstones / gates / crates (22 step stops). EA_SOB_THICK=4 = the old slabs
    _sob_thk = float(os.environ.get("EA_SOB_THICK", "1")) if game == "ea" else 4.0
    # bullet collision round 5 (EA, bug-11869): the slab lies BEHIND the drawn face, toward the object's inside, its
    # front flush with what is drawn. Centred, it stood 0.5u proud: the disc's rounds that cleared the weapon crate's
    # 0.75u rim (XP_Weapon_Crate_LRG, 350 -1271 -529) by 0.4u stopped on it (drawnshot --ea: the last 2 world rays).
    # The face is turned to point away from the object's centre (the meshes are drawn cull none: winding says nothing).
    # EA_SOB_FLUSH=0 = the old centred slabs
    _sob_flush = game == "ea" and os.environ.get("EA_SOB_FLUSH", "1") != "0"

    def sob_prisms(tris_):
        if not _sob_flush:
            return [B.add_prism(sobclip, *t, thickness=_sob_thk, centered=True) for t in tris_]
        if not tris_:
            return []
        cen_ = [sum(v[k] for t in tris_ for v in t) / (3.0 * len(tris_)) for k in range(3)]
        out_ = []
        for a_, b_, c_ in tris_:
            n_ = face_normal(a_, b_, c_)
            if n_ is None:
                out_.append(None)
                continue
            m_ = [(a_[k] + b_[k] + c_[k]) / 3.0 - cen_[k] for k in range(3)]
            if sum(n_[k] * m_[k] for k in range(3)) < 0:
                b_, c_ = c_, b_
            out_.append(B.add_prism(sobclip, a_, b_, c_, thickness=_sob_thk, centered=False))
        return out_
    _falling_sobs = set()
    if game == "ea" and sob_static:
        import easettle as _es
        _falling_sobs = set(_es.falling(L.stream))
    # 1:1 (user 2026-11-10): a smart object whose own collision is already in the level's .cdb (the railgun, the
    # bridge, the ammo dump: 27-88 triangles inside its box) keeps exactly that; only the ones the .cdb leaves
    # without collision (tower, tombstones, gates, crates) get collision on their drawn triangles. Doubling the
    # railgun's made 5 invisible contacts on the route that the original did not have.
    _cg = flgeom.TriGrid([(X(vs[a]), X(vs[b]), X(vs[c])) for _, vs, ts in coll for a, b, c, _f in ts])

    def own_coll(tris_world):
        xs = [v[0] for t in tris_world for v in t]
        ys = [v[1] for t in tris_world for v in t]
        zs = [v[2] for t in tris_world for v in t]
        if not xs:
            return False
        lo_, hi_ = (min(xs) - 16, min(ys) - 16, min(zs) - 16), (max(xs) + 16, max(ys) + 16, max(zs) + 16)
        n_ = 0
        for j in _cg.near((lo_[0] + hi_[0]) / 2, (lo_[1] + hi_[1]) / 2, max(hi_[0] - lo_[0], hi_[1] - lo_[1]) / 2 + 16):
            c_ = [sum(v[k] for v in _cg.tris[j]) / 3 for k in range(3)]
            # 0.7.6: only collision in the upper 60% of the object's height counts. The railgun's box held 32 .cdb
            # triangles, all of them the GROUND under it (1 m of height against the gun's 8 m): it was taken for
            # "has its own collision" and got none - players walked through it
            if all(lo_[k] <= c_[k] <= hi_[k] for k in range(3)) and c_[2] >= lo_[2] + 0.4 * (hi_[2] - lo_[2]):
                n_ += 1
        return n_ >= 10

    # 0.7.24: an object with its own .cdb collision can still have floor the .cdb does not carry: the wooden
    # bridge's .cdb covers its two ends only, and a 72-96u strip across the middle of the deck let the player
    # fall through (user 2026-11-12, "i straight up fell thru this bridge"; the original's deck there is the
    # smart object's own collision, gone when it is blown). Its drawn walkable triangles (facing up) with no
    # collision floor within 24u under them get slabs; a dynamic object's go into its own model, so they leave
    # with it. Walls are left as the .cdb has them (1:1).
    def floor_gaps(tris_world):
        out_ = []
        for k_, t in enumerate(tris_world):
            n_ = face_normal(*t)
            # 0.7.27: either winding (the smart-object meshes are drawn cull none: the bridge's big deck quad
            # faces down and was never given a floor)
            if n_ is None or abs(n_[2]) < 0.7:
                continue
            # 0.7.27: every walkable drawn triangle; _columns tests the gap per cell (gap_off)
            out_.append(k_)
        return out_
    for _r, _s, ms in sob_static:
        tw = [tuple(X(v) for v in (m["verts"][a], m["verts"][b], m["verts"][c])) for m in ms for a, b, c in m["tris"]]
        # 0.7.63 (EA, C71): the falling pieces (easettle) take no slabs or floor columns of their own: the .cdb sand rubble is the
        # original's collision for them (the player stands on it, xemu walk logs); EA_SETTLE_SAND=1 = the old slabs
        if os.environ.get("EA_SETTLE_SAND") != "1" and _s in _falling_sobs:
            stats["sob_fallen_noslab"] = stats.get("sob_fallen_noslab", 0) + 1
            continue
        if own_coll(tw):
            stats["sob_own_coll"] = stats.get("sob_own_coll", 0) + 1
            for k_ in floor_gaps(tw):
                if _columns(tw[k_], sobclip, depth=8.0, gap_off=(0.0, 0.0, 0.0)):
                    stats["sob_floor_gaps"] = stats.get("sob_floor_gaps", 0) + 1
            continue
        for b_ in sob_prisms(tw):
            if b_ is not None:
                stats["sob_coll"] = stats.get("sob_coll", 0) + 1
    # ---- tree cards -> stock 3D trees (ea_modelmap.json "trees") ----
    # EA levels carry no navpoints: the AI walks the info_pathnodes laid below. A trunk box must not pinch a gap
    # shut, so a trunk is skipped where a wall of the disc collision stands within 40u of the box.
    _walls = {}
    for _, vs_, ts_ in coll:
        for a_, b2_, c_, *_r in ts_:
            A_, B_, C_ = X(vs_[a_]), X(vs_[b2_]), X(vs_[c_])
            nz = face_normal(A_, B_, C_)
            if nz and abs(nz[2]) < 0.5:
                for q_ in (A_, B_, C_, tuple((A_[k] + B_[k] + C_[k]) / 3 for k in range(3))):
                    _walls.setdefault((int(q_[0] // 64), int(q_[1] // 64)), []).append(q_)

    def _wall_near(bx, by, z0, r, z1=120.0):
        for dx in (-2, -1, 0, 1, 2):
            for dy in (-2, -1, 0, 1, 2):
                for q_ in _walls.get((int(bx // 64) + dx, int(by // 64) + dy), ()):
                    if z0 - 16 < q_[2] < z0 + z1 and math.hypot(q_[0] - bx, q_[1] - by) < r:
                        return True
        return False

    def _tree_rgb(spec_, rgb):
        # dimmed and pulled toward grey: the frosted canopy is brighter and colder than the disc's bare cards
        g_ = sum(rgb) / 3.0
        d_ = float(spec_.get("light_desat", 0.0)); k_ = float(spec_.get("light_gain", 1.0))
        return tuple(min(255, int(round(k_ * (c * (1.0 - d_) + g_ * d_)))) for c in rgb)

    def _place_tree(spec_, bx, by, zlo, sc, rgb, yaw):
        """one static model + its trunk box; returns 1 when the trunk got collision"""
        oz = zlo - float(spec_.get("sink", 4.0))
        B.static_models.append((spec_["model"], (bx, by, oz), (0.0, float(yaw), 0.0), sc, [rgb] * int(spec_["verts"])))
        th = float(spec_.get("trunk_half", 0.0)) * sc
        if th <= 0:
            return 0
        if _wall_near(bx, by, zlo, th + 40.0):
            return 0
        # the box sits inside the bark (the mesh trunk is ~6.4u radius at mid height, model units) and stops below
        # the first branch (trunk_top), so shots beside the trunk and through the crown pass
        B.add_brush_planes(clip, [], (bx - th, by - th, zlo - 8.0), (bx + th, by + th, oz + float(spec_["trunk_top"]) * sc))
        _trunks.append((bx, by, zlo, th))
        return 1
    _tree_rgbs = []
    _trunks = []
    for _tk, groups in sorted(tree_cards.items()):
        spec_ = trees3d[_tk]
        comps = []
        for P_, T_, C_ in groups:
            par = list(range(len(P_)))

            def _f(i):
                while par[i] != i:
                    par[i] = par[par[i]]; i = par[i]
                return i
            for a, b, c in T_:
                par[_f(b)] = _f(a); par[_f(c)] = _f(a)
            cc = {}
            for i in range(len(P_)):
                cc.setdefault(_f(i), []).append(i)
            for ix in cc.values():
                comps.append(([P_[i] for i in ix], [C_[i] for i in ix]))
        # one tree = the card components standing on one spot (crossed cards); tallest first
        trees_ = []
        for vs, cols in sorted(comps, key=lambda c: -(max(v[2] for v in c[0]) - min(v[2] for v in c[0]))):
            cx = (min(v[0] for v in vs) + max(v[0] for v in vs)) / 2; cy = (min(v[1] for v in vs) + max(v[1] for v in vs)) / 2
            for t in trees_:
                if math.hypot(t[0] - cx, t[1] - cy) < max(24.0, 0.25 * t[2]):
                    t[3].extend(vs); t[4].extend(cols); break
            else:
                trees_.append([cx, cy, max(v[2] for v in vs) - min(v[2] for v in vs), list(vs), list(cols)])
        n_trunk = 0
        for _cx, _cy, _h, vs, cols in trees_:
            zlo = min(v[2] for v in vs); zhi = max(v[2] for v in vs)
            low = [v for v in vs if v[2] < zlo + 0.08 * (zhi - zlo)]
            bx = sum(v[0] for v in low) / len(low); by = sum(v[1] for v in low) / len(low)
            # scale: the model's height above its origin matches the card tree's height
            sc = (zhi - zlo) / float(spec_["model_height"])
            # light: the cards' own mean vertex colour (unlit pure white -> the level median, as for world draws)
            lit = [(med_light if (r == g == b_ == 255) else (r, g, b_)) for r, g, b_, *_a in cols]
            rgb = _tree_rgb(spec_, tuple(sum(c[k] for c in lit) / len(lit) for k in range(3)))
            _tree_rgbs.append(rgb)
            # a yaw from the spot itself: deterministic, and no two neighbours face the same way
            yaw = (int(bx * 7.0 + by * 13.0) * 37) % 360
            n_trunk += _place_tree(spec_, bx, by, zlo, sc, rgb, yaw)
        stats.setdefault("trees3d", {})[_tk] = {"model": spec_["model"], "trees": len(trees_), "trunks": n_trunk,
                                                "h_med": round(sorted(t[2] for t in trees_)[len(trees_) // 2]) if trees_ else 0}
    sob_ents = []
    for rec, sob, sids, tri_world, piv in sob_models:
        tw_world = [tuple(tuple(v[k] + piv[k] for k in range(3)) for v in t) for t in tri_world]
        if sob in easettle.REST:
            bids = []           # the house corner's falling pieces: the .cdb's rubble is their collision (C71, above)
        elif own_coll(tw_world):
            # the .cdb already carries its collision (1:1), but for floor it leaves out (0.7.24, floor_gaps)
            bids = [b for k_ in floor_gaps(tw_world) for b in _columns(tri_world[k_], sobclip, depth=8.0, gap_off=piv)]
            stats["sob_own_coll"] = stats.get("sob_own_coll", 0) + 1
            stats["sob_floor_gaps_" + sob] = len(bids)
        else:
            bids = [b for b in sob_prisms(tri_world) if b is not None]
        B.models.append({"surfaces": sids, "brushes": bids})
        kv = [("classname", "script_object"), ("model", "*%d" % len(B.models)),
              ("targetname", ("ea_sobD_" if sob.endswith(("_D", "_d")) else "ea_sob_") + rec.name)]
        if piv != (0.0, 0.0, 0.0):
            kv.append(("origin", "%.1f %.1f %.1f" % piv))
        sob_ents.append(kv)

    # ---- entities ----
    ents = L.entities()
    player = next((e for e in ents if "Player" in e["strs"]), None)
    sp = dict(flpack.spec(level, game))
    if game == "ea" and not os.environ.get("EA_NO_DISCFOG"):
        # the level's own global fog record: colour 0..255, where the fog starts and where it reaches its most (m),
        # and that most in percent. MOHAA's far plane fog is a straight ramp from the eye to opaque, so the far
        # plane goes where that ramp passes the record's most at the record's far distance.
        import eadb as _eadbf
        for _r in _eadbf.DB(L.stream).recs:
            if _r.cls == "FogTrigger" and _r.name.upper().endswith("_GBL") and len(_r.w) >= 30:
                _col = [_r.u(i) for i in (23, 24, 25)]
                _far, _most = _r.f(28), _r.f(29)
                if all(0 <= c <= 255 for c in _col) and 5.0 < _far < 2000.0 and 1.0 <= _most <= 100.0:
                    # 0.7.3: the record's fog starts at its near distance, climbs to its most at its far distance
                    # and stays there. The engine's fog is a ramp from farplane_bias to opaque at the far plane, so
                    # the far plane goes where the same slope would reach opaque, and farplane_maxfog (engine
                    # extension) stops the ramp at the record's most; the far plane then no longer culls.
                    # 0.7.17: the original's fog state read from its GPU at the opening is linear from 0 m to opaque at
                    # 95 m in this colour: the start is word 26 (0.0) and the end word 28 (95.0); words 27 / 29 are
                    # decoded below (0.7.50). The far plane does not cull, so the sky
                    # and the fogged shapes beyond it are still drawn, as the original draws them.
                    # 0.7.50 DECODED (AUDIT gap 10; DEFAULT.XBE 0x90a20 -> fog manager 0x18eb80 / 0x18ec40): words 26 / 28
                    # are Start / End distance (m) and go to the GPU fog registers; words 27 / 29 are StartPercentage /
                    # EndPercentage, x0.01 into the vertex-shader constant fogBlock = {start, end, 1 - EndPct, StartPct}
                    # that the world (Moh3_Msh_Texture14) and skin shaders bind. Emulator stills (ref_xemu atmo/fogcap,
                    # 2026-11-22): the ruined-city skyline 100-150 m out stays at 37-40 / 39-42 / 42-45 against fog
                    # 50 / 56 / 63 = a near-black texel fogged 44 %, so the fog CAPS at EndPct (it is not opaque at 95 m).
                    # The decoded curve is 18 % at Start rising to 44 % at End, flat beyond. The default (0.7.51) builds it as
                    # the engine can: a ramp from Start to EndPct at End, held there by farplane_maxfog (the engine fog
                    # has no floor at the eye, so the 18 % near the player is not reproduced). Not the default: it
                    # removes the solid distance the user's U1 visibility decision rests on (see FIDELITY C46)
                    # 0.7.51 (user rule 2026-11-22: it held frame rate) the decoded curve is the DEFAULT; EA_FOG_OPAQUE=1
                    # builds the 0.7.17 curve (linear to opaque at the far distance, far plane = that distance)
                    if os.environ.get("EA_FOG_OPAQUE") != "1":
                        _st = _r.f(26)
                        _st = _st * 48.0 if 0.0 <= _st < _far else 0.0
                        sp["farplane"] = int(max(2400.0, min(16000.0, _st + (_far * 48.0 - _st) * 100.0 / _most)))
                        if _most < 99.0:
                            sp["farplane_maxfog"] = "%.3f" % (_most / 100.0)
                    else:
                        _st = _r.f(26)
                        _st = _st * 48.0 if 0.0 <= _st < _far else 0.0
                        sp["farplane"] = int(max(1200.0, min(16000.0, _far * 48.0)))
                    sp["farplane_color"] = "%.3f %.3f %.3f" % tuple(c / 255.0 for c in _col)
                    if _st > 1.0:
                        sp["farplane_bias"] = "%d" % _st
                    sp["farplane_cull"] = "0"
                    stats["disc_fog"] = [sp["farplane"], sp["farplane_color"], sp.get("farplane_bias"), sp.get("farplane_maxfog")]
                    # 0.7.25: the PVS reaches what the fog still lets through
                    B.vis_radius = max(B.vis_radius, float(sp["farplane"]))
                    stats["vis_radius"] = B.vis_radius
                break
    ws = [("classname", "worldspawn"), ("message", f"{ {'fl': 'Frontline', 'ea': 'European Assault'}[game]} {level} (converted locally, converter {CONVERTER_VERSION})"),
          ("farplane", "0" if os.environ.get("FL_DEBUGCOLOR") else str(sp.get("farplane", 12000))), ("farplane_color", sp.get("farplane_color", "0.55 0.6 0.65")),
          ("ambientlight", os.environ.get("EA_AMBIENT", "12 14 17") if game == "ea" else "40 40 40")]
    ws += [(k, sp[k]) for k in ("farplane_bias", "farplane_maxfog", "farplane_cull") if k in sp]
    if game == "ea" and os.environ.get("EA_CAPSULESTEP", "1") != "0":
        # 0.7.45: the original's player is a capsule with no step-up routine (decode: ea_player_move_notes.md): the engine's
        # capsule step rule (capsule-eng, sv_capsuleStep) keeps the highest step that fits under a low header and does not
        # undo a step that lands on a steep face - the low "invisible walls" the user could jump but not walk over
        ws.append(("hzm_capsulestep", "1"))
    if game == "ea":
        # [2026-11-22] the sky is nofog (0.7.18), so a blizzard / dust storm closed the ground fog under a clear sky.
        # hzm_skystorm: the renderer (dawn-eng) fogs the sky by the share the fog has closed in from the map's own
        # distance toward 1250 (wxextreme.scr's murk). Unknown to an older renderer, which ignores it.
        ws.append(("hzm_skystorm", "1250"))
    if game == "ea":
        # the original's standing low mist as the engine's height mist (eafx.mist_key; tr_hzm_mist.c, user-approved 2026-11-13)
        import eafx as _eafx
        _mist = _eafx.mist_key(L.stream, X, level)
        if _mist:
            ws.append(("hzm_mist", _mist))
            stats["hzm_mist"] = _mist
            # [2026-11-16] far ground mist (ea_levels.json "mist_extra"): more boxes of the same mist, in its colour, drawn by
            # the renderer as hzm_mist2.. (user: low fog to hide the black shapes of the distant buildings)
            for _k, _mx in enumerate(flpack.spec(level, game).get("mist_extra") or ()):
                if _k >= 3:
                    break
                _c = _mist.split()[8:11]
                ws.append(("hzm_mist%d" % (_k + 2), "%.0f %.0f %.0f %.0f %.0f %.0f %.6f %.0f %s" % (
                    *_mx["box"], *_mx["z"], float(_mx["density"]), float(_mx.get("edge", 500)), " ".join(_c))))
                stats["hzm_mist_extra"] = _k + 1
            # [2026-11-22, dawn, FIDELITY C44] the mist's morning colour / density factor: the renderer moves every mist box
            # toward it by the dawn progress (1 - $world skyalpha; tr_hzm_mist.c, dawn-eng). Only with the dawn sky.
            _dsp = flpack.spec(level, game).get("dawn") or {}
            _dmist = _dsp.get("mist") if not os.environ.get("EA_NO_DAWN") and (_dsp.get("enabled", True) or os.environ.get("EA_DAWN") == "1") else None
            if _dmist:
                ws.append(("hzm_mist_dawn", "%.3f %.3f %.3f %.3f" % tuple(float(v) for v in _dmist)))
                stats["hzm_mist_dawn"] = ws[-1][1]
    B.entity(ws)
    if game == "ea":
        # [eapolish] the Panzers' driving paths: each tank squad's SquadObjective points in order (the original orders
        # its TreadedVehicle squads along them). One 2-node info_vehiclepoint path per leg, ea_tkp_<squad>_<n> ->
        # ..._e, from the previous point (the tank's placement for the first leg) to objective point n.
        import re as _re3
        import eadb as _eadb3
        _db3 = _eadb3.DB(L.stream)
        for tv in _db3.of("TreadedVehicle"):
            sq = tv.s(29) or ""
            # [eafull r5, FIDELITY C324] the legs follow the objectives' own short names (<squad>_OBJ_<n>, word 43):
            # Panzer3's record _04 is its OBJ_1 by its placement, its _01 the last point (OBJ_4)
            def _ownnum(r, num):
                _om = _re3.match(r"^" + _re3.escape(sq) + r"_OBJ_(\d+)$", (r.s(43) if len(r.w) > 43 else "") or "")
                return int(_om.group(1)) if _om else num
            pts = sorted((_ownnum(r, int(m.group(1))), r.pos) for r in _db3.of("SquadObjective_New")
                         for m in [_re3.match(r"^(?:JA|BR)_SquadObjective_" + _re3.escape(sq) + r"_(\d+)$", r.name)] if m)
            prev = X(tv.pos)
            for num, pm in pts:
                q = X(pm)
                g = grid.ground(q[0], q[1], q[2] + 160, q[2] - 400)
                q = (q[0], q[1], (g if g is not None else q[2]) + 16)
                tn = "ea_tkp_%s_%d" % (sq, num)
                # converter 0.6.1: the original's tanks drive its navmesh between the points (roads and open ground);
                # a straight 2-node leg ran Panzer 3 into a house. Route each leg over open ground on the collision.
                way = tank_route(grid, prev, q)
                stats["tank_route_pts"] = stats.get("tank_route_pts", 0) + len(way)
                chain = [prev] + way + [q]
                names = [tn] + ["%s_w%d" % (tn, k + 1) for k in range(len(way))] + [tn + "_e"]
                for k, (pt, nm) in enumerate(zip(chain, names)):
                    kv = [("classname", "info_vehiclepoint"), ("origin", "%.0f %.0f %.0f" % pt), ("targetname", nm)]
                    if k + 1 < len(names):
                        kv.append(("target", names[k + 1]))
                    B.entity(kv)
                prev = q
                stats["tank_legs"] = stats.get("tank_legs", 0) + 1
    for kv in sob_ents:
        B.entity(kv)
    kept = []
    if game == "ea" and not os.environ.get("EA_NO_NODES"):
        # [eapolish] EA's AI walks a navmesh we do not decode; MOHAA's AI paths on info_pathnodes, and with none every
        # runto failed ("Path not found ... MoveToPatrolCurrentNode": the squads never moved, bug-eap-aikills).
        # Nodes on a 224u grid of free standing spots around the original's own AI places (spawn points, squad
        # objective points, triggers, the player start), at their floor heights.
        import eadb as _eadb2
        _db = _eadb2.DB(L.stream)
        anchors = [X(r.pos) for r in _db.recs if r.cls in ("NPCSpawnPoint", "SquadObjective_New", "BasicTrigger",
                                                            "Player", "ICSPoint", "MMGPoint") and r.pos != (0.0, 0.0, 0.0)]
        cells = {}

        def _levels(x, y, ztop, zbot):
            # the distinct floor heights under (x, y), highest first (TriGrid.ground gives only the highest)
            out_, top_ = [], ztop
            while True:
                g_ = grid.ground(x, y, top_, zbot)
                if g_ is None:
                    return out_
                out_.append(g_)
                top_ = g_ - 72.0
        for a in anchors:
            for gx in range(int((a[0] - 1600) // 160), int((a[0] + 1600) // 160) + 1):
                for gy in range(int((a[1] - 1600) // 160), int((a[1] + 1600) // 160) + 1):
                    x, y = gx * 160 + 80, gy * 160 + 80
                    if (x - a[0]) ** 2 + (y - a[1]) ** 2 > 1600 ** 2:
                        continue
                    # 0.7.6: every floor level under the column, not just the highest - a cellar's spawn points
                    # got their nodes on the house floor above it ("couldn't find start node", the partisans never
                    # left the basement)
                    for g in _levels(x, y, a[2] + 160, a[2] - 260):
                        key = (gx, gy, int(g // 96))
                        if key in cells:
                            continue
                        cells[key] = (x, y, g) if grid.box_free(x, y, g, lift=18.0, margin=2.0) else None
        nodes = sorted(v for v in cells.values() if v)
        # fine pass (40u): stairs, corridors and doorways are narrower than the coarse grid's free standing spots;
        # a fine node goes only where no node stands within 100u on its level, so open ground stays at 160u
        _ng = {}
        for v in nodes:
            _ng.setdefault((int(v[0] // 128), int(v[1] // 128)), []).append(v)

        def _has_near(x, y, g, r=100.0):
            for ix in (-1, 0, 1):
                for iy in (-1, 0, 1):
                    for q in _ng.get((int(x // 128) + ix, int(y // 128) + iy), ()):
                        if (q[0] - x) ** 2 + (q[1] - y) ** 2 < r * r and abs(q[2] - g) < 72 \
                                and _walk((x, y, g), q):
                            return True
            return False

        _wm = [2.0]        # hull margin of the straight-walk test (the 4u collision slabs)

        def _walk(p_, q_):
            # 0.7.7: the node hull can walk p -> q in a straight line (every 16u: ground within an 18u step up,
            # free standing room). A near node behind a pillar, a wall or a kerb taller than a step is no link.
            import math as _m
            n_ = max(1, int(_m.hypot(q_[0] - p_[0], q_[1] - p_[1]) / 16.0))
            z_ = p_[2]
            for k_ in range(1, n_ + 1):
                x_ = p_[0] + (q_[0] - p_[0]) * k_ / n_
                y_ = p_[1] + (q_[1] - p_[1]) * k_ / n_
                # 0.7.15: a step up of at most 17u (was 20): the engine's AI climbs 18u, and a 19-20u pew, kerb or
                # rubble edge linked nodes here that the engine never links (whole node groups cut off)
                g_ = grid.ground(x_, y_, z_ + 17.0, z_ - 30.0)
                if g_ is None or not grid.box_free(x_, y_, g_, lift=18.0, margin=_wm[0]):
                    return False
                z_ = g_
            return abs(z_ - q_[2]) < 20.0
        fine, seen_f = [], set()
        for a in anchors:
            for gx in range(int((a[0] - 640) // 40), int((a[0] + 640) // 40) + 1):
                for gy in range(int((a[1] - 640) // 40), int((a[1] + 640) // 40) + 1):
                    if (gx, gy) in seen_f:
                        continue
                    seen_f.add((gx, gy))
                    x, y = gx * 40 + 20, gy * 40 + 20
                    for g in _levels(x, y, a[2] + 160, a[2] - 260):
                        if _has_near(x, y, g) or not grid.box_free(x, y, g, lift=24.0, margin=2.0):
                            continue
                        fine.append((x, y, g))
                        _ng.setdefault((int(x // 128), int(y // 128)), []).append((x, y, g))
        stats["pathnodes_fine"] = len(fine)
        nodes = sorted(nodes + fine)
        if not os.environ.get("EA_NO_BRIDGE"):
            # 0.7.8 bridges: a node is only useful if the engine can LINK it (a straight hull walk to another node).
            # The partisan leader's corner of the cellar had one node, hemmed in by a pillar, a low wall and a
            # table: the engine took it as his start node and every order ended "unreachable path". Nodes are
            # grouped by straight-walk links; each group cut off from the rest gets a chain of 40u nodes walked
            # around the obstacle to the nearest other group. A group of one or two that cannot be bridged is
            # dropped (it only ever captured men standing near it).
            import math as _m
            from collections import deque as _dq
            _par = {}

            def _find(a_):
                while _par.get(a_, a_) != a_:
                    _par[a_] = _par.get(_par[a_], _par[a_])
                    a_ = _par[a_]
                return a_

            def _link(p_, q_):
                return abs(p_[2] - q_[2]) < 72.0 and _walk(p_, q_) and _walk(q_, p_)

            def _near(p_, r_):
                bx_, by_, k_ = int(p_[0] // 128), int(p_[1] // 128), int(r_ // 128) + 1
                for ix_ in range(-k_, k_ + 1):
                    for iy_ in range(-k_, k_ + 1):
                        for q_ in _ng.get((bx_ + ix_, by_ + iy_), ()):
                            if q_ != p_ and (q_[0] - p_[0]) ** 2 + (q_[1] - p_[1]) ** 2 < r_ * r_:
                                yield q_
            for p_ in nodes:
                for q_ in _near(p_, 240.0):
                    if q_ > p_ and _find(p_) != _find(q_) and _link(p_, q_):
                        _par[_find(p_)] = _find(q_)
            _comps = {}
            for p_ in nodes:
                _comps.setdefault(_find(p_), []).append(p_)
            _groups = sorted(_comps.values(), key=len)
            stats["pathnode_groups"] = len(_groups)
            _added, _dropped, _left = [], set(), 0
            _offs0 = ((0, 0),)
            _offs9 = ((0, 0), (3, 0), (-3, 0), (6, 0), (-6, 0), (9, 0), (-9, 0), (0, 3), (0, -3), (0, 6), (0, -6), (0, 9), (0, -9))
            _nm = [0]

            def _rounds():
                # a bridge joins a group to ANY other group, so one round can leave a cluster of joined groups still
                # cut off from the main one (the church: 85 nodes joined to a 16-node neighbour, nothing more).
                # The groups are recomputed and tried again until a round joins nothing.
                grp_ = _groups
                fail_ = set()
                for _r in range(8):
                    n0_ = _nm[0]
                    for m_ in grp_[:-1]:
                        k_ = (m_[0], len(m_))
                        if m_[0] not in _dropped and k_ not in fail_:
                            n1_ = _nm[0]
                            yield m_
                            if _nm[0] == n1_:
                                fail_.add(k_)       # unchanged groups are not tried again
                    if _nm[0] == n0_:
                        return
                    cm_ = {}
                    for p_ in nodes + _added:
                        if p_ not in _dropped:
                            cm_.setdefault(_find(p_), []).append(p_)
                    grp_ = sorted(cm_.values(), key=len)
            for members_ in _rounds():
                rc_ = _find(members_[0])
                for pitch_, offs_, lim_ in ((40, _offs0, 2000), (20, _offs9, 4000)):
                    mg_ = 2.0
                    prev_ = {m_: None for m_ in members_}
                    keys_ = {(m_[0], m_[1], int(m_[2] // 24)) for m_ in members_}
                    q_ = _dq(members_)
                    hit_, nexp_ = None, 0
                    while q_ and nexp_ < len(members_) + lim_ and hit_ is None:
                        c_ = q_.popleft()
                        nexp_ += 1
                        if prev_[c_] is not None:
                            for o_ in _near(c_, 150.0):
                                if o_ not in prev_ and _find(o_) != rc_ and _link(c_, o_):
                                    hit_ = (c_, o_)
                                    break
                            if hit_:
                                break
                        bx_ = _m.floor(c_[0] / pitch_) * pitch_ + pitch_ // 2
                        by_ = _m.floor(c_[1] / pitch_) * pitch_ + pitch_ // 2
                        for dx_ in (-pitch_, 0, pitch_):
                            for dy_ in (-pitch_, 0, pitch_):
                                x_, y_ = bx_ + dx_, by_ + dy_
                                # the second pass lets a cell shift up to 9u along x or y: a 36u doorway passes the hull only
                                # within a few units of its centre line
                                for ox_, oy_ in offs_:
                                    g_ = grid.ground(x_ + ox_, y_ + oy_, c_[2] + 24.0, c_[2] - 60.0)
                                    if g_ is None:
                                        continue
                                    k_ = (x_, y_, int(g_ // 24))
                                    if k_ in keys_:
                                        break
                                    if not grid.box_free(x_ + ox_, y_ + oy_, g_, lift=24.0, margin=mg_):
                                        continue
                                    s_ = (x_ + ox_, y_ + oy_, g_)
                                    if s_ in prev_ or not _link(c_, s_):
                                        continue
                                    keys_.add(k_)
                                    prev_[s_] = c_
                                    q_.append(s_)
                                    break
                    if hit_ is not None:
                        break
                if hit_ is None:
                    _wm[0] = 2.0
                if hit_ is None:
                    if len(members_) <= 2:
                        _dropped.update(members_)
                    else:
                        _left += 1
                    continue
                c_ = hit_[0]
                chain_ = [hit_[1]]
                while c_ is not None:
                    chain_.append(c_)
                    c_ = prev_[c_]
                # chain_: the far group's node, the walked cells, the member the walk left from; a 20u walk is
                # thinned to the farthest cells that still link (the engine refuses nodes packed too tight)
                i_ = 0
                while i_ < len(chain_) - 1:
                    j_ = i_ + 1
                    if pitch_ < 40:
                        while j_ + 1 < len(chain_) and _m.hypot(chain_[j_ + 1][0] - chain_[i_][0], chain_[j_ + 1][1] - chain_[i_][1]) < 150.0 \
                                and _link(chain_[i_], chain_[j_ + 1]):
                            j_ += 1
                    c_ = chain_[j_]
                    if j_ < len(chain_) - 1:
                        _added.append(c_)
                        _ng.setdefault((int(c_[0] // 128), int(c_[1] // 128)), []).append(c_)
                        _par[c_] = rc_
                    i_ = j_
                _wm[0] = 2.0
                _par[rc_] = _find(hit_[1])
                _nm[0] += 1
            nodes = sorted([v for v in nodes if v not in _dropped] + _added)
            # 0.7.29: nodes the ENGINE never links to the main graph (ea_pathdrop.json, generated by
            # islandsweep.py from the .pth the engine wrote for the previous build, the way lip_steps come from the
            # lip sweep): groups the main graph cannot reach or that cannot reach it, with no place an AI is put or
            # sent (spawn, pose, squad objective, MMG, ICS, scene) on their floor within 160u. Nobody starts or is
            # sent there; their nodes only captured goals beside them (the meeting house's sealed ground floor over
            # the partisan cellar took the squad's follow goals: every one ended "unreachable path"). Without them the
            # engine snaps such a goal to a node it can reach. The converter's own walk test (_walk) is not the
            # engine's: it joined these groups, so only the engine's graph can say which they are.
            _dp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ea_pathdrop.json")
            _drop = (json.load(open(_dp)).get(level, []) if os.path.exists(_dp) else []) if os.environ.get("EA_KEEP_ISLANDS") != "1" else []
            _dg = {}
            for d_ in _drop:
                _dg.setdefault((int(d_[0] // 64), int(d_[1] // 64)), []).append(d_)

            def _isdrop(p_):
                bx_, by_ = int(p_[0] // 64), int(p_[1] // 64)
                for ix_ in (-1, 0, 1):
                    for iy_ in (-1, 0, 1):
                        for d_ in _dg.get((bx_ + ix_, by_ + iy_), ()):
                            if abs(d_[0] - p_[0]) < 3.0 and abs(d_[1] - p_[1]) < 3.0 and abs(d_[2] - p_[2]) < 48.0:
                                return True
                return False
            _iso = {v for v in nodes if _isdrop(v)} if _drop else set()
            nodes = [v for v in nodes if v not in _iso]
            _left = len({_find(p_) for p_ in nodes}) - 1
            stats["pathnode_bridges"] = {"added": len(_added), "dropped": len(_dropped), "groups_left": _left,
                                         "islands_dropped": len(_iso), "islands_listed": len(_drop)}
        # ---- extra trees (ea_extratrees.json, user-approved 2026-11-13): stock 3D trees filling the bare fringes,
        # out of the play space. Kept off: every path node (the AI's walkable lattice around its spawn points,
        # objectives, triggers and the player start) by route_margin, the AI/objective anchors, the mounted guns'
        # fields of fire, the smart objects (railgun, tower, bridge, dump, church pieces), walls/fences, roofs and
        # second floors, slopes, and any ground the disc's own trees do not stand on (roads, ice, yards).
        _xp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ea_extratrees.json")
        _xs = json.load(open(_xp)).get(level) if os.path.exists(_xp) else None
        if _xs and _xs.get("enabled", True) and not os.environ.get("EA_NO_EXTRATREES"):
            spec_ = _xs
            # ground texture under each render cell (highest up-facing triangle)
            _ft = {}
            for m in meshes:
                if not m["tris"] or not m["tex"]:
                    continue
                _k = str(m["tex"]).replace(f"{level}_ART", "").replace(".cpt", "").replace("@", "_").strip("_").split("#")[0]
                P_ = [X(v) for v in m["verts"]]
                for a, b, c in m["tris"]:
                    n_ = face_normal(P_[a], P_[b], P_[c])
                    if not n_ or abs(n_[2]) < 0.8:
                        continue
                    cz = (P_[a][2] + P_[b][2] + P_[c][2]) / 3
                    for q_ in (P_[a], P_[b], P_[c], ((P_[a][0] + P_[b][0] + P_[c][0]) / 3, (P_[a][1] + P_[b][1] + P_[c][1]) / 3, cz)):
                        kk = (int(q_[0] // 64), int(q_[1] // 64))
                        if kk not in _ft or _ft[kk][0] < cz:
                            _ft[kk] = (cz, _k)
            # the ground the disc's own trees stand on
            _tc = {}
            for m in meshes:
                if not m["tex"]:
                    continue
                _k = str(m["tex"]).replace(f"{level}_ART", "").replace(".cpt", "").replace("@", "_").strip("_").split("#")[0]
                if _k not in spec_["learn_from"]:
                    continue
                P_ = [X(v) for v in m["verts"]]
                zmin = min(v[2] for v in P_)
                for v in P_:
                    if v[2] < zmin + 24:
                        f_ = _ft.get((int(v[0] // 64), int(v[1] // 64)))
                        if f_ and abs(f_[0] - v[2]) < 32:
                            _tc[f_[1]] = _tc.get(f_[1], 0) + 1
            _tot = sum(_tc.values()) or 1
            _okg = {k for k, v in _tc.items() if v >= float(spec_.get("ground_min_share", 0.03)) * _tot
                    and k not in spec_.get("ground_exclude", [])}
            stats["extratrees_ground"] = sorted(_okg)
            # what to keep clear of
            _ng2 = {}
            for v in nodes:
                _ng2.setdefault((int(v[0] // 256), int(v[1] // 256)), []).append(v)
            rm = float(spec_.get("route_margin", 256))
            _anch = [(X(r.pos), float(spec_["mg_margin"] if r.cls == "MMGPoint" else spec_["anchor_margin"]))
                     for r in _db.recs if r.cls in ("NPCSpawnPoint", "SquadObjective_New", "BasicTrigger", "Player",
                                                    "ICSPoint", "MMGPoint") and r.pos != (0.0, 0.0, 0.0)]
            _anch += [(X(r_.pos), float(spec_["setpiece_margin"])) for r_, _s, _m in sob_static + sob_dyn]
            _have = [(sm[1][0], sm[1][1]) for sm in B.static_models]
            _hg = {}
            for h_ in _have:
                _hg.setdefault((int(h_[0] // 128), int(h_[1] // 128)), []).append(h_)

            # [2026-11-15] view_clear: vista cones the original leaves open (the far-fires vantage, ref_xemu atmo
            # far_*c) get no extra trees, so the added clumps never stand between the eye and the burning skyline
            _vc = [(float(v["eye"][0]), float(v["eye"][1]), float(v["yaw"][0]), float(v["yaw"][1]), float(v["dist"]))
                   for v in spec_.get("view_clear", [])]

            def _clear(x, y):
                for ex_, ey_, y0_, y1_, d_ in _vc:
                    if (x - ex_) ** 2 + (y - ey_) ** 2 < d_ * d_ and                             y0_ <= math.degrees(math.atan2(y - ey_, x - ex_)) <= y1_:
                        return False
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        for q_ in _ng2.get((int(x // 256) + dx, int(y // 256) + dy), ()):
                            if (q_[0] - x) ** 2 + (q_[1] - y) ** 2 < rm * rm:
                                return False
                for q_, r_ in _anch:
                    if (q_[0] - x) ** 2 + (q_[1] - y) ** 2 < r_ * r_:
                        return False
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        for q_ in _hg.get((int(x // 128) + dx, int(y // 128) + dy), ()):
                            if (q_[0] - x) ** 2 + (q_[1] - y) ** 2 < float(spec_["spacing"]) ** 2:
                                return False
                return True

            _rej = {}

            def _no(k):
                _rej[k] = _rej.get(k, 0) + 1

            # the drawn ground the disc's trees stand on, as exact triangles (the fringe toward the fog line often has
            # no collision at all: nobody was meant to walk there)
            _rt = []
            for m in meshes:
                if not m["tris"] or not m["tex"]:
                    continue
                _k = str(m["tex"]).replace(f"{level}_ART", "").replace(".cpt", "").replace("@", "_").strip("_").split("#")[0]
                if _k not in _okg:
                    continue
                P_ = [X(v) for v in m["verts"]]
                for a, b, c in m["tris"]:
                    n_ = face_normal(P_[a], P_[b], P_[c])
                    if n_ and abs(n_[2]) >= 0.8:
                        _rt.append((P_[a], P_[b], P_[c]))
            rgrid = flgeom.TriGrid(_rt)

            def _ground_ok(x, y):
                f_ = _ft.get((int(x // 64), int(y // 64)))
                if not f_ or f_[1] not in _okg:
                    return _no("ground_tex")
                g0 = rgrid.ground(x, y, f_[0] + 64.0, f_[0] - 64.0)
                if g0 is None:
                    return _no("ground_tex")
                # anything solid over the drawn ground (a roof, a bridge, a ledge): no tree
                if grid.ground(x, y, g0 + 900.0, g0 + 24.0) is not None:
                    return _no("roof")
                zs = []
                for ox, oy in ((64, 0), (-64, 0), (0, 64), (0, -64), (14, 14), (-14, -14), (14, -14), (-14, 14)):
                    g_ = rgrid.ground(x + ox, y + oy, g0 + 120.0, g0 - 120.0)
                    if g_ is None:
                        return _no("edge")
                    zs.append(g_)
                if max(zs + [g0]) - min(zs + [g0]) > float(spec_.get("max_rise", 36)):
                    return _no("slope")
                if _wall_near(x, y, g0, float(spec_.get("wall_margin", 96)), 400.0):
                    return _no("wall")
                # the trunk's foot on the lowest ground under it: never a floating root on a slope
                return min([g0] + zs[4:])

            def _h(i, j, k=0):
                return ((i * 73856093) ^ (j * 19349663) ^ (k * 83492791)) & 0xFFFFFF
            xs_ = [_r[0] * 64 for _r in _ft]
            ys_ = [_r[1] * 64 for _r in _ft]
            cell = float(spec_.get("cell", 128))
            cands = []
            for gx in range(int(min(xs_) // cell), int(max(xs_) // cell) + 1):
                for gy in range(int(min(ys_) // cell), int(max(ys_) // cell) + 1):
                    hh = _h(gx, gy)
                    x = gx * cell + (hh & 0xFF) / 255.0 * cell
                    y = gy * cell + ((hh >> 8) & 0xFF) / 255.0 * cell
                    cands.append((hh, x, y))
            cands.sort()
            hmin, hmax = spec_["height_range"]
            n_x = n_tr = 0
            cl_ = []
            for hh, x, y in cands:
                if n_x >= int(spec_["max"]):
                    break
                if any((c_[0] - x) ** 2 + (c_[1] - y) ** 2 < float(spec_["cluster_gap"]) ** 2 for c_ in cl_):
                    continue
                if not _clear(x, y):
                    _no("play_space")
                    continue
                if _ground_ok(x, y) is None:
                    continue
                cl_.append((x, y))
                # a natural clump around the seed: 2..6 trees within cluster_radius, spaced
                want = 2 + (hh >> 16) % 5
                for t_ in range(want * int(spec_.get("tries", 8))):
                    if want <= 0 or n_x >= int(spec_["max"]):
                        break
                    h2 = _h(int(x), int(y), t_ + 1)
                    if t_ == 0:
                        px, py = x, y
                    else:
                        ang = (h2 & 0x3FF) / 1024.0 * 2 * math.pi
                        rr = float(spec_["cluster_radius"]) * (0.3 + 0.7 * ((h2 >> 10) & 0xFF) / 255.0)
                        px, py = x + rr * math.cos(ang), y + rr * math.sin(ang)
                    if not _clear(px, py):
                        continue
                    gz = _ground_ok(px, py)
                    if gz is None:
                        continue
                    ht = hmin + (hmax - hmin) * ((h2 >> 18) & 0x3F) / 63.0
                    sc = ht / float(spec_["model_height"])
                    # the swapped trees' median light (already dimmed); without them the level median, dimmed
                    rgb = (tuple(sorted(c[k] for c in _tree_rgbs)[len(_tree_rgbs) // 2] for k in range(3)) if _tree_rgbs
                           else _tree_rgb(spec_, med_light))
                    n_tr += _place_tree(spec_, px, py, gz, sc, rgb, (h2 >> 4) % 360)
                    _hg.setdefault((int(px // 128), int(py // 128)), []).append((px, py))
                    n_x += 1
                    want -= 1
            stats["extratrees"] = {"trees": n_x, "clusters": len(cl_), "trunks": n_tr, "tris": n_x * int(spec_.get("tris", 160)), "seed_rejects": _rej}
        # 0.7.55 (decode audit gap 2): the ORIGINAL's navigation (eanav.py: the area navmesh chunk 0x99503409 and the
        # 882 cover rigs) replaces the generated lattice above as the AI's path nodes: nodes on its portals and inside
        # its polygons, a crossing pair where our collision denies a portal, and cover nodes from the rigs. The lattice
        # still runs first (the extra trees keep off it, so their layout is unchanged). EA_NAV_GEN=1 = the old graph.
        _ea_cov = []
        if game == "ea" and not os.environ.get("EA_NAV_GEN"):
            import eanav
            _nn, _ea_cov, _nst = eanav.build(L.stream, X, grid)
            _rep, _rst = eanav.repair_portals(L.stream, X, grid, _nn + [c[:3] for c in _ea_cov])
            # 0.7.56: narrow crossings (the partisan cellar stair) get a straight chain the engine's body fits
            _ch, _cst = eanav.chain_repair(L.stream, X, grid, _rst.get("unrepaired_pairs", []))
            _rep = _rep + _ch
            _have = {(round(q[0]), round(q[1])) for q in _nn + _rep}
            # borrowing stays at EVERY portal the pairs did not cross: a chain alone left the raised building cut off
            _bor = [q for q in eanav.borrow(L.stream, X, nodes, _rst["unrepaired"]) if (round(q[0]), round(q[1])) not in _have]
            _rst["chained"] = _cst["chains"]
            stats["eanav"] = dict(_nst, portals=_rst["portals"], portals_linked=_rst["linked"],
                                  portals_repaired=_rst["repaired"], portals_unrepaired=_rst["unrepaired"],
                                  portals_chained=_rst["chained"], gen_borrowed=len(_bor), gen_lattice_replaced=len(nodes))
            print("eanav:", stats["eanav"])
            nodes = [tuple(float(v) for v in q) for q in _nn + _rep + _bor]
        # a path node a trunk box would hold inside the AI's hull is dropped (the AI paths around the trunk)
        _tg = {}
        for t_ in _trunks:
            _tg.setdefault((int(t_[0] // 128), int(t_[1] // 128)), []).append(t_)
        _nodes2 = []
        for x, y, g in nodes:
            if any(abs(t_[0] - x) < t_[3] + 18 and abs(t_[1] - y) < t_[3] + 18 and abs(t_[2] - g) < 64
                   for dx in (-1, 0, 1) for dy in (-1, 0, 1) for t_ in _tg.get((int(x // 128) + dx, int(y // 128) + dy), ())):
                continue
            _nodes2.append((x, y, g))
        stats["pathnodes_in_trunk_dropped"] = len(nodes) - len(_nodes2)
        spec_nodes_extra = [tuple(float(v) for v in q) for q in flpack.spec(level, game).get("path_nodes_extra", [])] if game == "ea" else []
        stats["pathnodes_extra"] = len(spec_nodes_extra)
        nodes = _nodes2
        # 0.7.27 (EA) per-level extra path nodes (ea_levels.json "path_nodes_extra", map units, floor height): the
        # node lattice skipped the partisan cellar's stair foot (no node between -553 on the stair and the cellar
        # floor): every actor in the cellar got "unreachable path" - the leader, the partisans, the follow squad
        nodes = list(spec_nodes_extra) + nodes
        EA_PN.clear()
        for x, y, g in nodes[:3800 - len(_ea_cov)]:
            kept.append((x, y, g))
            B.entity([("classname", "info_pathnode"), ("origin", f"{x:.0f} {y:.0f} {g + 16:.0f}")])
            EA_PN.append((round(x), round(y), round(g + 16)))
        for x, y, g, fl_, yw_ in _ea_cov:      # eanav cover nodes (corner / crate / cover), facing per the rig
            B.entity([("classname", "info_pathnode"), ("origin", f"{x:.0f} {y:.0f} {g + 16:.0f}"),
                      ("spawnflags", str(fl_)), ("angles", f"0 {yw_:.0f} 0")])
            EA_PN.append((round(x), round(y), round(g + 16)))
        stats["pathnodes"] = min(len(nodes), 3800 - len(_ea_cov)) + len(_ea_cov)
        kept = []          # not the coop spawn ring source below (that stays around the player start)
    for n in L.navpoints():
        p = X(n["pos"])
        # Frontline packs navpoints tighter than MOHAA's PathSearch accepts ("Duplicate node ... not linked")
        if any((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < 64 * 64 and abs(p[2] - q[2]) < 48 for q in kept):
            continue
        kept.append(p)
        B.entity([("classname", "info_pathnode"), ("origin", f"{p[0]:.0f} {p[1]:.0f} {p[2] + 16:.0f}")])

    # spawn points on Frontline's own navpoints (they are known-walkable): the 8 nearest the player start
    # for the allies/coop start and the 8 nearest the far end for axis - one shared point jams 8 bodies
    # no disc start/navpoints decoded (EA entity DB is partial): the level spec names a start in metres and
    # spawn spots are found on the collision around it (deterministic ring search, flgeom.free_spot)
    if player is None and game == "ea" and sp.get("objects", {}).get("start"):
        # EA: the disc's own squad start from the object DB (eapack resolves the same name for the data script);
        # the BSP needs info_player_start for SP (coop spawns come from the script's flags)
        import eapack
        o = eapack.find_object(L, sp["objects"]["start"], X, grid, zrange_m)
        if o:
            player = {"pos": tuple(o["pos"]), "strs": ["Player"], "yaw": o.get("yaw")}
    if player is None and sp.get("start"):
        player = {"pos": tuple(sp["start"]), "strs": ["Player"]}
    if player and not kept:
        ps = X(player["pos"])
        for r in (0, 96, 192):
            for k in range(1 if r == 0 else 8):
                a = 2 * math.pi * k / 8
                spot, moved = grid.free_spot((ps[0] + r * math.cos(a), ps[1] + r * math.sin(a), ps[2]))
                if moved >= 0 and all((spot[0] - q[0]) ** 2 + (spot[1] - q[1]) ** 2 > 48 * 48 for q in kept):
                    kept.append(spot)
        far_m = sp.get("far")
        if far_m:
            fp = X(tuple(far_m))
            for k in range(8):
                a = 2 * math.pi * k / 8
                spot, moved = grid.free_spot((fp[0] + 96 * math.cos(a), fp[1] + 96 * math.sin(a), fp[2]))
                if moved >= 0:
                    kept.append(spot)

    def nearest(o, k):
        return sorted(kept, key=lambda q: ((q[0] - o[0]) ** 2 + (q[1] - o[1]) ** 2, q))[:k]
    if player and kept:
        ps = X(player["pos"])
        far = max(kept, key=lambda q: (q[0] - ps[0]) ** 2 + (q[1] - ps[1]) ** 2)
        for i, q in enumerate(nearest(ps, 8)):
            yaw = math.degrees(math.atan2(-q[1], -q[0])) % 360
            if game == "ea" and player.get("yaw") is not None:     # the original's own start facing (row 1)
                yaw = (player["yaw"] + 90) % 360
            for cls in (("info_player_start",) if i == 0 else ()) + ("info_player_deathmatch", "info_player_allied"):
                B.entity([("classname", cls), ("origin", f"{q[0]:.0f} {q[1]:.0f} {q[2] + 40:.0f}"), ("angle", f"{yaw:.0f}")])
        for q in nearest(far, 8):
            yaw = math.degrees(math.atan2(-q[1], -q[0])) % 360
            B.entity([("classname", "info_player_axis"), ("origin", f"{q[0]:.0f} {q[1]:.0f} {q[2] + 40:.0f}"), ("angle", f"{yaw:.0f}")])

    if game == "ea" and not os.environ.get("EA_NO_VCGAIN"):
        # EA's baked vertex light means texture x colour x 2 (colour 128 = 1.0; eacore doubles it already). The mod's
        # renderer multiplies every world vertex colour again at map load by its world gain (r_mapOverBrightBits 2 with
        # r_mapOverBrightScale 0.71 = 2.83, both pinned by the mod's autoexec), so the night village came out near
        # three times as bright as the disc lights it and the snow clipped to white. Divide the gain back out.
        _k = 1.0 / float(os.environ.get("EA_WORLD_GAIN", "2.83"))
        for _s in B.surfaces:
            _s["verts"] = [v[:3] + ((int(v[3][0] * _k + 0.5), int(v[3][1] * _k + 0.5), int(v[3][2] * _k + 0.5), v[3][3]),) + tuple(v[4:])
                           for v in _s["verts"]]
        stats["world_gain"] = round(1.0 / _k, 3)
        # 0.7.51 (user 2026-11-22: "The church is also extremely dark inside"): per-interior world light gain, by the
        # original's IrradianceVolumeTrigger boxes (eazones.irrad_box), from ea_levels "interior_gain" {volume name: g};
        # EA_INTERIOR_GAIN="NAME=g,NAME=g" overrides (tests). Measured against the emulator's nave stills (ref_xemu
        # atmo/interiors, the same spot): FIDELITY C52
        _ig = dict(flpack.spec(level, game).get("interior_gain", {}))
        if os.environ.get("EA_INTERIOR_GAIN"):
            _ig = {kv.split("=")[0]: float(kv.split("=")[1]) for kv in os.environ["EA_INTERIOR_GAIN"].split(",") if "=" in kv}
        if _ig:
            import eadb as _eadbg
            import eazones as _ezg
            _vols = [(r.name, _ezg.irrad_box(r, X)) for r in _eadbg.DB(L.stream).of("IrradianceVolumeTrigger") if r.name in _ig]
            _nv = 0
            # [eawire 2026-12-17] light art (beams, firelight cards, wet smears, glow cards: every '#' tex key) keeps the
            # disc's own vertex colour - the interior gain is the WORLD's light; on the disc the beam verts are uniform
            # (58-64) where 0.7.51 left ours 41-45 outside the volume and 55-61 inside. EA_IG_LIGHTART=1 = old.
            _la = set() if os.environ.get("EA_IG_LIGHTART") == "1" else {v for k, v in tex_names.items() if "#" in str(k)}
            _nla = 0
            for _s in B.surfaces:
                _vv = []
                if _s["shader"] in _la:
                    _nla += len(_s["verts"])
                    continue
                for v in _s["verts"]:
                    g = next((_ig[n] for n, bx in _vols if _ezg.inside(bx, v[0])), None)
                    if g:
                        _nv += 1
                        v = v[:3] + ((min(255, int(v[3][0] * g + 0.5)), min(255, int(v[3][1] * g + 0.5)),
                                      min(255, int(v[3][2] * g + 0.5)), v[3][3]),) + tuple(v[4:])
                    _vv.append(v)
                _s["verts"] = _vv
            stats["interior_gain"] = {"volumes": {n: _ig[n] for n, _b in _vols}, "verts": _nv, "lightart_verts_kept": _nla}
        # models take their light from a grid written out of the same vertex colours (see flbsp._light_grid)
        B.grid_light = float(os.environ.get("EA_ENT_LIGHT", "1.0"))
        stats["ent_light_gain"] = B.grid_light
        # [bloommix 2026-11-15] the original's interior irradiance volumes: models inside take the interior's own baked
        # light (eazones.light_volumes; AUDIT F5). EA_LIGHT_VOLUMES=0 restores the plain grid.
        if os.environ.get("EA_LIGHT_VOLUMES", "1") != "0":
            import eadb as _eadbz
            import eazones
            B.light_volumes = eazones.light_volumes(_eadbz.DB(L.stream), X)
            stats["light_volumes"] = len(B.light_volumes)
            # 0.7.48 (EA) the original lights characters from its baked irradiance probes (eairrad; code decode
            # 2026-11-17), not the world's vertex light: a column inside an IrradianceVolumeTrigger (the smallest one
            # holding it: the interiors inside the level-wide EXT_00) takes that volume's probe blend at that spot (mean
            # irradiance, a texture multiplier) x EA_IRRAD_GAIN, and the disc characters' shaders read the grid
            # directly (eachar, rgbGen lightingGrid). EA_IRRAD=0 = the vertex mean
            if os.environ.get("EA_IRRAD", "1") != "0":
                import eairrad
                pv = eairrad.volumes(L.stream)
                B.probe_volumes = []
                # the original's bloom ADDS k x blur(S) over the whole frame, characters included (code decode F4); our
                # world is matched to its final frames (the add already in), our post mix is renormalised and so keeps
                # a character at the probe's pre-bloom level: the character light takes the add's share instead,
                # 1 + k x 0.5 (a face's blur is about half its own level against the room; cellar check 2026-11-22: three
                # emulator spots within ~10 %). k from the volume's bloom: interiors the door strips' level, exteriors
                # the level-wide record's (eazones.bloom_mix's k). EA_IRRAD_BLOOMSHARE=0 = the bare probe
                _bl = _eadbz.DB(L.stream).of("BloomTrigger")
                _glb = [r for r in _bl if r.u(22) == 1]
                _out_lv = eazones._bloom_level(_glb[0]) if _glb else 135
                _in_lv = max([eazones._bloom_level(r) for r in _bl if r.u(22) != 1] or [_out_lv])
                _lev = _glb[0].u(24) if _glb else 1
                _share = float(os.environ.get("EA_IRRAD_BLOOMSHARE", "0.5"))

                def _kfac(lv):
                    m = eazones.bloom_mix(lv, _lev)
                    return 1.0 + _share * (m / (1.0 - m))             # k = m / (1 - m)
                stats["irradiance_char_factor"] = [round(_kfac(_in_lv), 3), round(_kfac(_out_lv), 3)]
                for _r in _eadbz.DB(L.stream).of("IrradianceVolumeTrigger"):
                    if _r.u(22) not in pv:       # interiors and exteriors alike: every character is lit by a probe set
                        continue
                    _nodes, _tris, _sc = pv[_r.u(22)]
                    _mn = [(X((nx, ny, 0.0))[0], X((nx, ny, 0.0))[1], nc) for nx, ny, nc in _nodes]
                    B.probe_volumes.append((eazones.irrad_box(_r, X), (_mn, _tris, _sc), _r.name,
                                            _kfac(_in_lv if "_INT_" in _r.name else _out_lv)))
                # the probe is a texture multiplier, as the world's baked vertex colour is: both are written divided by
                # the renderer's world gain (EA_WORLD_GAIN; the entity light path takes the same r_mapOverBright gain,
                # gl2 tr_image.c overbrightMult), so a character takes E x texture as on the disc (shader x1, DECODE.md)
                B.probe_gain = float(os.environ.get("EA_IRRAD_GAIN", str(255.0 / float(os.environ.get("EA_WORLD_GAIN", "2.83")))))
                stats["irradiance_volumes"] = len(B.probe_volumes)
                stats["irradiance_gain"] = B.probe_gain
    import flvis
    # 0.7.24 (EA) the PVS occluders are walls you cannot see through: the original's blocker volumes (collision type
    # 0, invisible) are left out. As occluders they cut whole clusters out of sight from behind a trench lip or a
    # field edge: user 2026-11-12, textures popping crossing the bridge, the railgun and enemies vanishing in the
    # distance, a Panzer without its turret until he came close.
    B.vis_occluders = flvis.occluders([(X(vs[a]), X(vs[b]), X(vs[c])) for _, vs, ts in coll for a, b, c, _f in ts
                                       if not (game == "ea" and _f == 0)])
    # [eawire 2026-12-17] void-side backing of the class-0 walls (above), judged against EVERY brush the map now has
    # (drawn-floor slabs, smart-object slabs, lip boxes and clip stairs are not in the .cdb triangles: a first cut on the
    # .cdb alone put 2 of 39 slabs across walkable ground) and vetoed by a path node beyond the wall
    if game == "ea" and os.environ.get("EA_VOIDBACK", "1") != "0" and _clip0:
        stats["coll_voidback"] = _void_backing(B, clip0, _clip0, float(os.environ.get("EA_VOIDBACK_THICK", "16")))
    bsp_path = out_pk3 + ".bsp.tmp"
    # The engine caches the linked path graph in <home>/maps/<map>.pth and reuses it while the worldspawn "map_time"
    # matches (its file-date test is a stub). Converted maps carried no map_time, so a re-converted map kept the
    # FIRST conversion's node graph for ever: node and collision fixes never reached the AI. map_time is now a hash
    # of the entities and the collision brushes, so any change to either rebuilds the graph.
    import hashlib as _hl
    _mt = _hl.sha1(repr(B.entities).encode("utf-8", "replace"))
    _mt.update(repr([b_["bounds"] for b_ in B.brushes]).encode())
    B.entities[0].append(("map_time", _mt.hexdigest()[:16]))
    info = B.write(bsp_path)
    if getattr(B, "probe_report", None):
        stats["irradiance_report"] = {n: (r[0], [round(v / r[0], 1) for v in r[1]], [round(v / r[0], 1) for v in r[2]])
                                      for n, r in B.probe_report.items()}
    with open(bsp_path, "rb") as f:
        files[f"maps/{mapname}.bsp"] = f.read()
    os.remove(bsp_path)
    if _skp:
        # the skyline is drawn fog-free, as the original draws its horizon (nofog is a stage keyword)
        for _i, _sl in enumerate(shader_lines):
            for _k2 in _skp["keys"]:
                if _sl.startswith(tdir + _k2 + "\n") and "nofog" not in _sl:
                    shader_lines[_i] = _sl.replace("\t\trgbGen vertex\n", "\t\trgbGen vertex\n\t\tnofog\n", 1)
                # soft: the original's skyline is a soft, low-contrast silhouette that nearly merges with the glow -
                # the cards draw a blurred, flattened copy of their texture (blur px, contrast kept)
                _sf = _skp.get("soft")
                if _sf and _sl.startswith(tdir + _k2 + "\n") and (tdir + _k2 + ".tga") in files:
                    from PIL import Image as _I, ImageFilter as _F
                    import numpy as _np
                    _im = _I.open(io.BytesIO(files[tdir + _k2 + ".tga"])).convert("RGBA")
                    _a = _np.asarray(_im.filter(_F.GaussianBlur(float(_sf.get("blur", 1.5)))), _np.float32)
                    _m = _a[:, :, :3].reshape(-1, 3).mean(0)
                    _a[:, :, :3] = _m + (_a[:, :, :3] - _m) * float(_sf.get("contrast", 0.6))
                    _b = io.BytesIO(); _I.fromarray(_np.clip(_a, 0, 255).astype(_np.uint8), "RGBA").save(_b, "TGA")
                    files[tdir + _k2 + "_soft.tga"] = _b.getvalue()
                    shader_lines[_i] = shader_lines[_i].replace("map " + tdir + _k2 + ".tga", "map " + tdir + _k2 + "_soft.tga")
    files[f"scripts/{game}_{level}.shader"] = "".join(shader_lines).encode()
    if game == "ea":
        import eapack     # EA: level data script from the disc's object DB + strings (audio: separate step)
        pack = eapack.build(L, level, X, files, sp, grid, zrange_m, mohaa_base=mohaa_base, vgm=vgm)
        dk = f"maps/coop_ea_{level}_data.scr"
        if sob_static or sob_dyn:      # [eapolish] the smart objects are real geometry: the script drops its stand-ins
            files[dk] = files[dk].replace(b"\tlevel.ea_data_ok = 1", b"\tlevel.ea_sob = 1\n\tlevel.ea_data_ok = 1")
        if os.environ.get("EA_CVBITS", "1") != "0" and dk in files and "eanav" in sys.modules:
            # [eafull 2026-12-05, EA FIDELITY C306] every cover node's rig option bits, keyed by the node's
            # x_y: anim/ea_cover.scr picks the fire / peek side and the idle stance by them (CoverPointTactic)
            _cb = sys.modules["eanav"].COVER_BITS
            if _cb:
                _cl = "".join("\tlevel.ea_cvb[\"%d_%d\"] = %d\n" % (k[0], k[1], v[0]) for k, v in sorted(_cb.items()))
                files[dk] = files[dk].replace(b"\tlevel.ea_data_ok = 1", (_cl + "\tlevel.ea_cvbits = 1\n" + ("\tlevel.ea_cvlinks = 1\n" if os.environ.get("EA_CVLINKS", "1") != "0" else "")).encode(
                    "latin-1") + b"\tlevel.ea_data_ok = 1", 1)
                stats["ea_cvbits"] = len(_cb)
            # [eawire 108, 2b-2, 0.7.76] each node's rig link chain: anim/ea_cover.scr sidestep relocates along it
            _ck = getattr(sys.modules["eanav"], "COVER_LINKS", None)
            if _ck:
                _cl = "".join("\tlevel.ea_cv%s[\"%d_%d\"][%d] = ( %d %d %d )\n" % (sd[0], k[0], k[1], i + 1, s[0], s[1], round(s[2]))
                              for k, v in sorted(_ck.items()) for sd in ("Left", "Right") for i, s in enumerate(v.get(sd, [])))
                files[dk] = files[dk].replace(b"\tlevel.ea_data_ok = 1", (_cl + "\tlevel.ea_cvchain = 1\n").encode("latin-1") + b"\tlevel.ea_data_ok = 1", 1)
                stats["ea_cvchain"] = len(_ck)
        # [0.7.77] the path nodes by the engine's own map-cell key (navigate.cpp NodeCoordinate; a node sits in the cells
        # nx..nx+1 x ny..ny+1, the query cell is GridCoordinate): coop_ea_1_11.scr ea_endnode tests the NearestEndNode rule
        if EA_PN and dk in files and os.environ.get("EA_PNC", "1") != "0":
            def _nc(c):
                v = c + 8192 - 128
                if v < 0:
                    v = c + 8192 + 127
                return int(v) >> 8
            _cells = {}
            for _x, _y, _z in EA_PN:
                _cells.setdefault((_nc(_x), _nc(_y)), []).append((_x, _y, _z))
            _cl = "".join("\tlevel.ea_pnc[\"%d_%d\"][%d] = ( %d %d %d )\n" % (k[0], k[1], i + 1, q[0], q[1], q[2])
                          for k, v in sorted(_cells.items()) for i, q in enumerate(v))
            files[dk] = files[dk].replace(b"\tlevel.ea_data_ok = 1", (_cl + "\tlevel.ea_pncOn = 1\n").encode("latin-1") + b"\tlevel.ea_data_ok = 1", 1)
            stats["ea_pnc"] = [len(EA_PN), len(_cells)]
        if stats.get("dawn_layers"):  # [2026-11-22] the sky carries the dawn layers: coop_mod/eadawn.scr may run
            files[dk] = files[dk].replace(b"\tlevel.ea_data_ok = 1", b"\tlevel.ea_dawnSky = 1\n\tlevel.ea_data_ok = 1")
        if stats.get("clip_stairs") and dk in files:   # [0.7.59] the map lets the pocket Nemesis spawn in place
            files[dk] = files[dk].replace(b"\tlevel.ea_data_ok = 1", b"\tlevel.ea_clipStairs = 1\n\tlevel.ea_data_ok = 1")
        # 0.7.25: a squad goal off the path-node graph ("couldn't find end node": the order never ran) is moved to
        # the nearest path node within 192u across and 64u up or down; one within 48u of a node is left alone
        import re as _re
        _pn = [tuple(float(v) for v in dict(e)["origin"].split()) for e in B.entities
               if dict(e).get("classname") == "info_pathnode"]
        _snap = {"moved": 0, "kept": 0, "none": 0}

        def _so(m_):
            q_ = [float(v) for v in m_.group(2).split()]
            best_, bd_ = None, None
            for n_ in _pn:
                if abs((n_[2] - 16.0) - (q_[2] - 24.0)) > 64.0:
                    continue
                d_ = (n_[0] - q_[0]) ** 2 + (n_[1] - q_[1]) ** 2
                if bd_ is None or d_ < bd_:
                    best_, bd_ = n_, d_
            if best_ is not None and bd_ <= 48.0 ** 2:
                _snap["kept"] += 1
                return m_.group(0)
            # 0.7.25b: only to a node on the SAME floor (|dz| <= 24u) that the hull can walk to in a straight line
            # from the goal (the 0.7.7 node-link test); never across a wall or up a floor (the blind version took
            # the cellar goal a floor up through a wall)
            gz_ = q_[2] - 24.0
            if "_walk" not in _wk:
                _snap["none"] += 1
                return m_.group(0)
            cand_ = sorted((((n_[0] - q_[0]) ** 2 + (n_[1] - q_[1]) ** 2), n_) for n_ in _pn
                           if abs((n_[2] - 16.0) - gz_) <= 24.0)
            for d_, n_ in cand_:
                if d_ > 192.0 ** 2:
                    break
                if _wk["_walk"]((q_[0], q_[1], gz_), (n_[0], n_[1], n_[2] - 16.0)):
                    _snap["moved"] += 1
                    return m_.group(1) + "( %.0f %.0f %.0f )" % (n_[0], n_[1], n_[2] - 16.0 + 24.0)
            _snap["none"] += 1
            return m_.group(0)
        # 0.7.25a (blind nearest node) took the cellar goal (-3771 -379 -656) a floor up through a wall (path failures
        # 237 -> 1,090); 0.7.25b moves a goal only to a same-floor node the hull walks to (EA_SOSNAP=0 turns it off)
        _wk = {"_walk": _walk} if "_walk" in dir() else {}
        # 0.7.25b with the node-link walk test is no better (playerless: 237 -> 1,161; the cellar goal still went
        # to -3578 -385 -523, the reinforcements' goal next to their spawn failed 512 times): OFF, opt-in only
        if os.environ.get("EA_SOSNAP") == "1":
            files[dk] = _re.sub(r"(\tlevel\.ea_so_pos\[\d+\] = )\(([^)]*)\)", _so,
                                files[dk].decode("latin-1")).encode("latin-1")
        stats["so_snap"] = _snap
    else:
        pack = flpack.build(L.disc, L, level, X, vgm, files, mohaa_base=mohaa_base, grid=grid) if vgm else None

    # [eawire 2026-12-17] self-check: every shader this pak carries must parse in BOTH renderers. A word the parser
    # rejects DEFAULTS the whole shader with one console warning (the wet smears' shader-level 'nofog': three white-framed
    # rectangles). shadercheck.py / shaderkw.json (generated from the engine's tr_shader.c). EA_SHADERCHECK=0 = skip
    if game == "ea" and os.environ.get("EA_SHADERCHECK", "1") != "0":
        import shadercheck
        for name in sorted(files):
            if name.endswith(".shader"):
                shadercheck.assert_ok(files[name].decode("latin-1") if isinstance(files[name], bytes) else files[name], name)
        stats["shadercheck"] = "ok"
    os.makedirs(os.path.dirname(os.path.abspath(out_pk3)), exist_ok=True)
    with zipfile.ZipFile(out_pk3, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name in sorted(files):
            zi = zipfile.ZipInfo(name, ZIP_TIME)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, files[name])
    sha = hashlib.sha256(open(out_pk3, "rb").read()).hexdigest()
    rep = {"level": level, "map": mapname, "converter": CONVERTER_VERSION, "scale": scale, "mirror": mirror,
           "flip_render": flip_render, "flip_collision": flip_coll,
           "votes": {"collision_up_down": [up, down], "render_up_down": [rup, rdown]},
           "brushes": nb, "prism_rejected": rejected, "bsp": info, "vis": getattr(B, "vis_stats", None), "stats": stats,
           "textured_pct": round(100.0 * stats["tris_textured"] / max(1, stats["tris"]), 2),
           "pk3": os.path.basename(out_pk3), "sha256": sha, "seconds": round(time.time() - t0, 1),
           "player_start": X(player["pos"]) if player else None, "offset_m": offset, "pack": pack}
    if debug_ids:
        rep["debug_ids"] = {"%d,%d,%d" % k: v for k, v in debug_ids.items()}
    if report:
        with open(report, "w") as f:
            json.dump(rep, f, indent=1, default=str)
    return rep



def _void_backing(B, shader_ix, walls, thick, probe=24.0, drop=512.0, cell=128.0):
    """[eawire 2026-12-17] 16u backing slabs for class-0 walls that stand at the edge of the world -> count added.
    A wall triangle (|normal z| < 0.5) is probed out on both sides (24 / 64 / 96u, at its centroid and two points toward its
    lowest edge, 24u over its lowest vertex). A probe finds floor when any brush of the map (exact convex column test:
    the brush's top over that x,y faces up) tops out within 512u under it. Void = no probe 64 / 96u out on that side finds floor AND
    no path node stands within 96u there; solid = one 64 / 96u out on the other side finds floor. Then a slab of `thick`
    behind the face on the void side (add_prism's non-centered slab grows along -normal: the winding picks the side)."""
    P = B.planes
    grid = {}
    for bi, b in enumerate(B.brushes):
        lo, hi = b["bounds"]
        for i in range(int(math.floor(lo[0] / cell)), int(math.floor(hi[0] / cell)) + 1):
            for j in range(int(math.floor(lo[1] / cell)), int(math.floor(hi[1] / cell)) + 1):
                grid.setdefault((i, j), []).append(bi)
    nodes = []
    for e in B.entities:
        kv = dict(e)
        if kv.get("classname") == "info_pathnode" and "origin" in kv:
            nodes.append(tuple(float(v) for v in kv["origin"].split()))

    def floor_under(p):
        for bi in grid.get((int(math.floor(p[0] / cell)), int(math.floor(p[1] / cell))), ()):
            b = B.brushes[bi]
            lo, hi = b["bounds"]
            if not (lo[0] <= p[0] <= hi[0] and lo[1] <= p[1] <= hi[1]) or hi[2] < p[2] - drop or lo[2] > p[2] + 8.0:
                continue
            zlo, zhi, top_nz, ok = -1e9, 1e9, 0.0, True
            for pn, _s in b["sides"]:
                nx, ny, nz, d = P[pn]
                r = d - nx * p[0] - ny * p[1]
                if nz > 1e-4:
                    z = r / nz
                    if z < zhi:
                        zhi, top_nz = z, nz
                elif nz < -1e-4:
                    zlo = max(zlo, r / nz)
                elif r < -0.01:
                    ok = False
                    break
            if ok and zlo <= zhi and top_nz >= 0.5 and p[2] - drop <= zhi <= p[2] + 8.0:
                return True
        return False

    def node_near(x, y, z):
        for q in nodes:
            if abs(q[0] - x) < 96 and abs(q[1] - y) < 96 and abs(q[2] - z) < 128:
                if (q[0] - x) ** 2 + (q[1] - y) ** 2 < 96 * 96:
                    return True
        return False

    added = 0
    for t in walls:
        a, b, c = t
        n = flbsp._norm(flbsp._cross(flbsp._sub(b, a), flbsp._sub(c, a)))
        if n is None or abs(n[2]) >= 0.5:
            continue
        h = math.hypot(n[0], n[1])
        if h < 1e-6:
            continue
        nx, ny = n[0] / h, n[1] / h
        zl = min(a[2], b[2], c[2]) + 24.0
        cx, cy = (a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0
        lo = sorted((a, b, c), key=lambda v: v[2])[:2]
        pts = [(cx, cy)] + [((cx + v[0]) / 2.0, (cy + v[1]) / 2.0) for v in lo]
        side, far = {}, {}
        for s in (1.0, -1.0):
            # far: floor 64 / 96u out (a blocker often stands back from the edge with a lip of floor beyond it: 1_11
            # south of the church the snow runs on 38u past the wall, then stops - the probe at 24u alone saw floor)
            far[s] = sum(1 for x, y in pts for o in (64.0, 96.0) if floor_under((x + s * nx * o, y + s * ny * o, zl)))
            side[s] = far[s] + sum(1 for x, y in pts if floor_under((x + s * nx * probe, y + s * ny * probe, zl)))
            if far[s] == 0 and node_near(cx + s * nx * 48.0, cy + s * ny * 48.0, zl):
                far[s] = -1         # a path node out there: walkable, never void
        if far[1.0] == 0 and far[-1.0] > 0:
            r = B.add_prism(shader_ix, a, c, b, thickness=thick, centered=False)
        elif far[-1.0] == 0 and far[1.0] > 0:
            r = B.add_prism(shader_ix, a, b, c, thickness=thick, centered=False)
        else:
            continue
        added += r is not None
    return added


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("level")
    ap.add_argument("out")
    ap.add_argument("--scale", type=float, default=48.0)
    ap.add_argument("--mirror", action="store_true")
    ap.add_argument("--flip-render", dest="flip_render", action="store_const", const=True, default=None)
    ap.add_argument("--flip-collision", dest="flip_coll", action="store_const", const=True, default=None)
    ap.add_argument("--report")
    ap.add_argument("--vgmstream")
    ap.add_argument("--game", default="fl", choices=("fl", "ea"))
    ap.add_argument("--mohaa", help="the MOHAA install (basepath) - read for the alias bridge")
    a = ap.parse_args()
    r = convert(a.image, a.level, a.out, a.scale, a.mirror, a.flip_render, a.flip_coll, a.report,
                vgm=a.vgmstream, mohaa_base=a.mohaa, game=a.game)
    print(json.dumps({k: r[k] for k in ("map", "brushes", "prism_rejected", "textured_pct", "seconds", "sha256", "votes",
                                        "flip_render", "flip_collision", "pack")}, default=str))

