"""eafull r5: FIDELITY rows C324-C326, C317 / C318 / C322 / C168 updates."""
p = r"H:\hzm_work\eafull\root\docs\proposals\eapolish_2026-11-10\FIDELITY.md"
s = open(p, encoding="utf-8", newline="").read()
NL = "\r\n"
lines = s.split(NL)


def upd(prefix, old, new):
    for i, l in enumerate(lines):
        if l.startswith(prefix):
            assert l.count(old) == 1, (prefix, old[:40])
            lines[i] = l.replace(old, new)
            return
    raise SystemExit("no row " + prefix)


upd("| C317 ", "coop_eaSoLeash 0 = the old 384u. DEVIATION [PROV]: MOHAA's leash also bounds his pursuit, the original's only his cover / spot choice | M |",
    "coop_eaSoLeash 0 = the old 384u. [eafull r5 2026-12-06, coordinator ruling: make it faithful] the original's leash bounds only his cover / spot choice, so the eafull engine splits it: Actor coverleash / coverhome (script properties; PathSearch::FindPotentialCover and the sniper-node search keep candidates within coverleash of coverhome instead of the leash round his home), ea_go_t sets coverhome = the objective point, coverleash = its leash, and lets the chase leash out to 8192u (no cap on the 1_11 map). Needs the eafull game.dll (an older engine logs a failed event and keeps the leash). coop_eaSoLeash 2 = the r4 single leash. Chain test r5a: 0 Script Errors | M |")
upd("| C318 ", " | M |", " [eafull r5 2026-12-06] chain test r5a (route 5, men kept on their squads): Allies_SQ01 1 -> 2 after 8 s, GermanWave1_1 1 -> 2 at once, Allies_securechurch 1 -> 2 after 3 s, as decoded; the Panzer follows its objective's next too (ea_tank_drive). The Panzer3 03 -> 01 'loop' is not a loop: the next is read by own short name, and its record _01 is named BAR_Secondary_Panzer3_OBJ_4 (C324) | M |")
upd("| C322 ", "| NOT WIRED: the three task hashes are not named", "| [eafull r5] the three task hashes NAMED: crc32 of the rig state names - eab158a1 = IDLE, b7344b14 = ACTION, a29c69ba = EXIT (matched against every XBE string): w30 points play the rig's IDLE instead of the scene's ACTION, a non-Loop point goes on to the rig's EXIT. NOT WIRED: the three task hashes were not named")
upd("| C168 ", "| OPEN |", "[eafull r5 2026-12-06] SEARCH PROOF, never referenced: (1) the Melee graph ec116c43 has 4 states and 0 transitions, so no table routes into either entry; (2) the whole disc (394 files, 1.76 GB) searched for the names MELEE_ENTER / ENTER_CLOSE / CLOSE_AIM and for the state crcs 9161e4c6 / ddd2e689 and the clip keys aa23d8c7 / 1bbd7834: every hit is inside a level's own Melee graph or clip bank (11 levels x 2), plus two chance byte matches in media (STNMINTR.VP6, 1_22 STR.AST); (3) DEFAULT.XBE holds no MELEE substring at all; the only melee state crcs in code are MELEE_START 12f795a4 (0x2f384) and MELEE_RELEASE ddb9b520 (0x2f393), both in the WeaponController request 0x2f370, which queues requests by state crc (0x2c6a0 -> 0x14c20: no index fallback); (4) 'Melee' 0e2654a5 in code (0xf8e5a / 0xf8e8f / 0x1778b3) is the player hands graphs' Melee state, 'MELEE' 38b3b911 (0x21702) a flag bit 0x4000000 in [+0x111c]. No xemu AI melee was provoked this round. Credited as never referenced (approvals.json, as C313 (b)): 1bbd7834 (D, 1676 bytes); aa23d8c7 is already NA (duplicate_pose) | CREDITED (never referenced) |")

rows = [
    "| C324 Squad first objective and the Panzer's objective order (eafull r5 2026-12-06; high: record fields) | SquadDefinition word 17 names the squad's first objective by the objective's own short name (SquadObjective_New word 43, <squad>_OBJ_<n>); the next link (word 44) uses the same names. On 1_11 five squads differ from 'lowest-numbered objective with no group': BAR_Secondary_Panzer3 (record _04 = OBJ_1, by its placement; _01 = OBJ_4, the last), DestroyBridgeEncounter1 (_02), Protect_Tank (the record Haystack_Germans_03), DeadBodyPrefab02 / 03 (DeadBodyPrefab01_02 / _03). Panzer3 on the disc: sits at OBJ_1 (50u from its placement), BR_Dispatcher_MovePanzer_Bazooka01 -> OBJ_2 (2513 -407) -> next OBJ_3 (944 -359) -> next OBJ_4 (798 -1126), end: no loop | Panzer3 woke and drove straight to its record _01 (the END point), its later legs started from the wrong points; the dropped _04 (not standable for a man); Protect_Tank / DestroyBridgeEncounter1 men stood at their spawns | WIRED: converter (eavm) level.ea_sd_first[squad] = k; a TreadedVehicle squad's objectives numbered and legged (flconvert ea_tkp_) by own name, its points never dropped; map: ea_actor_goal and ea_tank_life take ea_sd_first, ea_tank_drive follows the objective's next (+ WaitTimer). Chain test r5a: Panzer3 legs 1 (3304 -346) -> [dispatch] 2 -> 3 -> 4 (817 -1148), Protect_Tank to 1593 -2789; 0 Script Errors | M |",
    "| C325 Panzer wheel / track rig and track dust (eafull r5 2026-12-06; high: chunk + sheet + XBE) | chunk 97d07bbc 184f826a (10984 bytes) is the Panzer's joint table: 0xa0-byte joint records, +0x00 4x4 inverse bind (translation +0x30, metres, -y forward, -z up), +0x40 self, +0x44 name length, +0x48 crc32(name), +0x50 parent, +0x54 name ptr, +0x60 name: character_root, 16 wheels / gears (x +-1.25, z 0.24 up), tracks, JO_TRACKMARK_* (x 1.167, front 1.826 / rear -1.637 m), JO_FX_TRACKDUST_LEFT_01 / _02 / RIGHT_01 / LEFT_04 (the right rear is misnamed _LEFT_04 on the disc) at the track ends on the ground, turret / gun / coax / engine-smoke joints. Track dust: the vehicle sheet property is dustTrail (DEFAULT.XBE name 0x318108 -> [0x3de8b0], read into sheet +0x6c by the <vehicle> parser 0x10570a); the 1_11 Panzer_IVBehaviour sheet sets no dustTrail (its 55 tags listed; no level stream on the disc carries dustTrail), and the level's dust_cloud_t-34 / _rear definitions are named by nothing but the level's resource table (0x12d40b4) | no dust, no wheel or tread motion | dust: FAITHFUL as it stands - the disc's Panzer raises none; dust_cloud_t-34 / _rear stay unplaced (a T-34's, unused on 1_11). Wheels / treads: NOT WIRED - the sheet drives them through treadWheel / suspensionBone / sourceBone and the tread material scroll (TREAD_LEFTShape / RIGHTShape, scale 1.35) on the disc mesh's own bones; the stock VehicleTank has no wheel-bone or tread-scroll driver, so it needs engine work and the disc tank mesh's skeleton | L |",
]
for i, l in enumerate(lines):
    if l.startswith("| C323 "):
        lines[i + 1:i + 1] = rows
        break
else:
    raise SystemExit("no C323")
open(p, "w", encoding="utf-8", newline="").write(NL.join(lines))
print("ok")
