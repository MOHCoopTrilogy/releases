# Moved out of docs on 2026-12-24 (size ceiling)

## v1.10.63 queue (2026-11-03)
- **Daily Orders** (worktrees H:\hzm_work\dailies-mod / -eng / -root, branches dailies / dailies-eng / dailies-root): merge; MP round test (save round-trip, cap exemption); calibrate targets from DAILYPACE prints; ship the new game.dll to both installs and the public servers. Phase 2 = 3 engine exports (grenade-kick credit, brace/MG heat, turret state) + 6 orders, switch at a 10:00 UTC reset. Open user question: aspect-correct HUD text for the panel/toast (stretches at 16:9/21:9).
- **Emotes 5 more** (branch emotes-seek, mod f61a0de9, engine 0e4a028e): merge.
- **Snow impacts**: seen and retuned 2026-11-04 (coop_finSnowFx test, stills docs/proposals/snowfx_2026-11-04). Open: every scripted grenade blast there is followed by a low dark-grey billow that is NOT from grenexp_snow (a column-only variant still had it, snowfx163h); source unknown (vss_draw 0 from the harness did not remove it; the hd_fx grenexp tiks are not loaded).
- **v1.10.62 Discord post** went out without notes; follow-up post awaits the user's OK.


## Absence gate - PASSES all three disc missions (stamp root de50f0ce, 2026-11-29); first run on v1.10.92 failed all three (2026-11-24)
- 2026-11-29 (sogate4): Anchor & Anvil passed for the first time - every draw finding was an audit blind spot (noclip bound, set-piece boxes at the origin, cue-created pieces never triggered), fixed in drawaudit (walk camera + cue pass), the 11 cue waivers removed; one bullet-stopping roof ramp made bullet-through (fl_levels clip_ramps noshot). Any converter change voids the stamp: re-run the gate before publishing.
- `absence_gate.py check` blocks the next publish until fixed or waived. Report (local): H:\hzm_work\absence\out\ABSENCE_REPORT.md; bugs 11599-11601. Open: 1_3 group 65557 never spawns + 3 of 65540 cleaned up first; 1_1 late spawns; EA walk stalls at trigger 108; invisible bullet stops / standing-step stalls on all three. EA 1_11 shot / step: closed by round 4 (converter 0.7.64 carves + per-place evidence waivers, FIDELITY C72); box-keyed shot waivers need the gate's box-key match (uncommitted, coll13).

## m2l3 roof snipers / nests (hotfix-1.10.53, 2026-11-03) - awaiting a playtest
- Perches re-surveyed and proven with the engine's own `canshoot` (coop_finLosTest 1 + coop_finLosAll 1, run los162i): west-arm
  corner (-3260 1668) 7/9, eight on the facility's z 960 terrace 7-9/9 pre-storm; nests fire (scripted, `def_roofmg_fire`).
- Rule learned: script traces do not predict `canshoot`. Most of the west arm had a clear eye line (cansee 9/9) and canshoot 0/9
  even standing (shscan162) - prove a perch with a real actor. A turret gunner's `canshoot` is always 0 (no hand weapon: GunPosition
  is the origin) - judge nests by the gun's traced line + `coopheat`. A spawned turret needs `startyaw` (bunker.scr recipe).
- Perch 2 (x -1804, los162i 0/9 after the storm) did NOT reproduce: los163b/c (2026-11-04, probes kept on every perch through all
  three sweeps, nests on 7/8 as in los162i) give every roof sniper >=6/9 before AND after the storm, perch 2 9/9 + 6/9 -> 9/9. The
  geometry is fine. Most likely cause: engine `Actor::FriendlyInLineOfFire` (upstream OPM too) tests the squadmate's projection
  LENGTH along the line (clamped at 0), not its distance from the line - any squadmate behind/beside the shooter blocks every shot;
  squads merge on any German AI event (`DefaultReceiveAIEvent`). Seen once directly (los163b: canshoot 0 -> 1 in the same frame after
  a squad reset). Mitigation shipped in script: `def_sn_squadfix` (origin hop out of the squad, coop_finSqFix 0 = off). The engine
  fix (perpendicular distance, skip mates behind) would change every AI in every map - not done; needs a decision.
  In the blizzard no roof shooter engages (CanShoot's WithinFarplaneDistance at farplane ~1540: by design).

