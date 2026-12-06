# byoaudit - audits for converted own-disc maps

Re-runnable checks for a map the bring-your-own-disc converters build on the player's PC (Frontline `coop_fl_*`,
European Assault `coop_ea_*`). Everything here is our code. Everything it **reads** (the local pak) and **writes**
(logs, stills, top-down PNGs) contains converted disc content: keep it under `H:\hzm_work\...`, never in git, a
release, the updater or the public servers.

| tool | what it checks | how |
|---|---|---|
| `geoaudit.py` | walkability, invisible walls, crawl/crouch openings, floor holes, falls out of the world, grounding of placements, route blocks | offline, on the pak's BSP with the engine's own box-trace rules (`mapgeo.py`, numba) |
| `aiaudit.py` | AI that stand idle, never engage, cannot move, spawn in view; kills and engagements per side | private dedicated server + background clients, the map's `coop_aiaudit 1` log (`coop_mod/aiaudit.scr`) |
| `walkshots.py` | the mission walk: stills along the route for visual QA | one SP background client, noclip/tele/screenshot |
| `byoclient.py` | the launcher the two in-engine tools share | `harness_window.launch_background` only (test display by resolution, never focused, guard enforced, muted, no pad) |
| `absence_gate.py` | **the release gate**: runs the five absence audits below on all three missions, applies `absence_waivers.json`, writes ABSENCE_REPORT.md, stamps `absence_gate.json`; `check` is called by publish_release.ps1 | `run` / `check` / `report` |
| `drawaudit.py` | every placed entity (BSP set pieces, vehicles, props, panes; characters at their load spawns) is submitted, adds draw surfaces and changes pixels when drawn alone; plus the fixed reference stills (`refspots.json`) as a contact sheet; a cue pass (`refspots.json` "cues") plays the mission's cues and proves what they create; a breakable the level broke before its check (the map's own `EABREAK broken` / `FLSET crate N broken` line earlier in the log; an EA break >= 2 s after its `ready`) is `BROKEN_DRAWN` (a pass) only when its broken variant (`ea_sobD_*` / `fl_om_crtx*`) is dumped drawn from its vantage (bug-12139) | live SP client with the drawaudit renderer (`r_hzmdrawdump`, `r_hzmDrawOnly`) |
| `shotaudit.py` | bullets (MASK_SHOT: solid, fence, weapon clip) stopped where the player sees open air: over clip sheets / low obstacles and across the field of fire | offline, from AI path points at 48u / 82u eye height |
| `drawnshot.py` | bullets at and over every low DRAWN object (rails, railings, cards, windows) pass or stop as the disc's own bullet rule says: a shot stops on every collision triangle except bit-0 materials (cdb material record flags & 1) and volumes; reports ours_blocks (our brush) / ours_passes (disc material, 64u cell). Gate audit "dshot" | offline, Frontline only (needs the user's disc image locally, HZM_FL_ISO); ~10 s per map |
| `stepaudit.py` | every stair / door / opening walked standing (crouched only where the drawn level is lower than a man): AI-graph links + the player's walk frontier | offline, `stepsim.py` (engine-faithful PM_StepSlideMove port of doorsweep engsim) |
| `spawnaudit.py` | every actor record / spawn point the original spawns appears in a mission walk; MISSED / REFUSED / NOT_REACHED / LATE / IN_VIEW | the server log of `aiaudit.py mission` (FL test 9, EA test 10) |

## Running them

```
python geoaudit.py <local pk3> coop_fl_1_1 <outdir> --png
python aiaudit.py coop_fl_1_1 <outdir> faceoff                      # Allies vs Germans, no player
python aiaudit.py coop_fl_1_1 <outdir> mission --test 9 --minutes 30 # every trigger in mission order, then the objectives
python walkshots.py <local pk3> coop_fl_1_1 <outdir>
```

The in-engine tools need the private client folder (`BYO_CLIENT`, default `G:\mohaa-flpolish`: byte copies of an
engine build, `home\maintt`, `home2\maintt`, `srvhome\maintt` each holding the local converted pak plus the test pak
of changed mod scripts). While the user's own game runs they use the 1080p second screen (`BYO_TEST_RES`).

## Pointing them at European Assault (`coop_ea_1_11`)

- `geoaudit.py` is map-agnostic: it reads `maps/<map>.bsp` and `maps/<map>_data.scr` from the pak. The EA converter
  writes the same BSP layout (`docs/tools/ea/flbsp.py`). Pass `--data` if the data script has another name.
- `aiaudit.py --game ea` sets `coop_eatest` instead of `coop_fltest`. The EA map script needs the same three hooks
  as `maps/coop_fl_1_1.scr`: `coop_aiaudit 1` -> `thread coop_mod/aiaudit.scr::run`, `coop_mod/aiaudit.scr::add`
  on every actor it spawns, and test modes 8 (face-off) / 9 (route walk) if those measurements are wanted.
- `walkshots.py --points '^ea_(trig|pos|start)$' --order <expr>` with the EA data script's point names and the
  direction its route runs.

## What the numbers mean

- **walkable_cells**: 16u cells a crouching player reaches from the spawns. **pathnodes_unreachable**: the level's own
  AI path points (from the original's navpoints) the player cannot reach: progression blockers.
- **blocked_moves**: `visible` (a drawn wall), `invisible` (nothing drawn within 8u of the contact),
  `edge_of_world` (a clip at the end of the floor), `opening_blocked` (a drawn low opening that collision fills).
- **route_blocks**: two AI path points with an open drawn line between them that a crouching player cannot sweep.
- **void_falls**: steps that fall out of the world. **undrawn_floor_cells**: floor you stand on with nothing drawn.
- **must_crouch_cells**: reachable only crouched (crawl passages, low doorways).
