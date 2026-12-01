# Smoke and Fire - next update plan (2026-11-24, PLANNING ONLY)

Brief (user): *"Make our next update centered around smoke and fire. Beef up all existing fire and smoke animations that
the game uses, to make it more realistic, dramatic and modern."* Scope additions: the same for the bring-your-own-disc
missions (Frontline: Sealed Orders `coop_fl_1_1`, Anchor & Anvil `coop_fl_1_3`; Euro Assault: Their Dying Breath
`coop_ea_1_11`) - first fidelity-first, then (user 2026-11-24, "Yes modern") the same modern look on the original's events, section 6; and **Hell Let Loose as the look target** for base-game explosions, vehicle deaths and fire.

Status: nothing built, nothing committed, no deploy. Baselines read: mod `5778458cf`, engine `H:\hzm_work\eng-hotfix13661`
(`rel-1.10.38-engine` 402fee29). Research scripts and caches (not project files): the session scratchpad `fx2\`
(`vfs.py`, `sweep.py`, `cov.py`, `size.py` over the LIVE pak stack, 84 pk3s, homepath wins).

---

## 0. The one thing to know first: this is round 2, not round 1

**`fx_1025` already shipped in v1.10.37** (`docs/proposals/kickoff_2026-10-18/fx_1025/` - DESIGN, BUILD, INVENTORY, COST;
mod `e61c056de`; README line "burning wrecks and scorch marks"). It gave us, and this plan builds on rather than redoes:

- gl2 per-sprite flipbook clock + `animMapOnce` + `animMapPhase` (the precondition for any flipbook);
- tik commands `firelight r g b radius flicker`, `hazeburst`, `hazespot` (8 screen-space shimmer spots);
- `coop_scorch` decals (cap `coop_scorchMax` 14, life `coop_scorchTime` 90, oldest fades);
- base blast on every surface; `coop_fx.pk3` flipbooks (fire 512 JPG 36/40 fr, flame 256 26 fr, smoke 256 40/32 fr,
  dust 24, puff 16, ember, scorch - all our own Blender Mantaflow / procedural renders, `CREDITS_FX.md`);
- 52 retail tik overrides, toolkit tiks `coop_blast_s/m/l/xl/air`, `coop_fire_s/m/l`, `coop_smokecol`, `coop_wreck(_lo/_pops)`;
- `coop_mod/fxwreck.scr` - wrecks burn until map end with distance LOD (3 full / 9 lo / 40 records).

Earlier smoke work, also kept: soft particles (bug-2594, `r_softParticles`, 24u), gl2 smoke lighting stub fixed (bug-1126),
lingering gun smoke / smoke whips (`coop_smokeWhip*`, toned down by bug-1200 - user: *"way too much, tune it down"*),
reinforcement smoke screens that really blind AI (`smokescreen.scr` + `coop_screensmoke.tik`, `docs/proposals/smoke_2026-10-15`),
tempmodel pool raised instead of cutting content (bugs 2217/2242/2303 - user: *"id rather the pool get increased than we lose
content"*), HD-pack impact density repaired (bug-1190 - user: *"MASSIVE smoke hits... way overkill"*), HD sprite size
re-scale (bug-11244), snow-blast soot (bug-10565). **Rejected before:** alpha-to-coverage for sprite edges (bug-2596, no MSAA);
warzone explosion variants (*"too..."*, FEATURES "REVERTED"); index for GetEmitTime (bug-3568, slower than the list).
**Lesson repeated three times (gore, impacts, gun smoke): intensity needs a user checkpoint per round.**

**Warning found by the vet - the fx_1025 sources are gone from the mod tree.** Mod commit `1a4cddf50` (2026-11-02,
mislabelled "coop_defaults.cfg: field-settings generator output after the attic merge") deleted 146 files, among them 25
`models/fx` tiks (`grenexp_base`, `bazookaexp_base`, `coop_blast_*`) and 38 emitters (`coop_wreck(_lo/_pops)`, `coop_fire_*`,
`coop_smokecol`, `fire`, `firegood`, `mortar_*`, ...) - the bug-10472/4437 pattern (`split_tex.py` strips changed `models/`
files at release and the stripped tree got committed). They survive only inside `zzzzzz_co-op_hzm_mod_assets_tey.pk3` and in
`e61c056de`; `fxwreck.scr` still spawns `coop_wreck.tik`. Not logged anywhere. fx_1025 also has **no FEATURES.md entry
or HISTORY.md line**, and bug-fx1025-1 still reads "prototype, not merged" although it shipped. The base engine checkout
`openmohaa-hzm` (`hzm-coop-working`) has no `firelight`; only `rel-1.10.38-engine` (eng-hotfix13661) does - **branch every
engine phase from `rel-1.10.38-engine`**.

---

## 1. Inventory

568 effect tiks (`models/fx` + `models/emitters`, all three games + mod + disc output), 393+ sprite shaders. Effective winner
= what loads after pak priority (homepath > basepath, alphabetical, later wins; gl2 tries `.dds` before `.tga`).
"fx25" = an fx_1025 override that wins; "lost" = a mod copy that loses on pak order.

| family | tiks | fx25 | lost | top un-upgraded (placed in maps / script refs) | effective sprites today |
|---|---:|---:|---:|---|---|
| Muzzle smoke (inline in ~1,190 weapon tiks + `snipesmoke` 645 refs, `garandsmoke` 55) + `coop_gunsmoke`, `coop_barrelsmoke` | 2 mod | - | - | every gun | `vsssource` 128 DDS x0.25 (=32u), `vsssource2` 32 px (Thompson/PPSh); 1 frame, blend |
| Bullet impacts `bh_*`, `fs_*` | 44 | 0 | 0 | all; winner is `zzzzzzzz_hd_fxfix` | `dustdrop` 256, `bh_dirt_piece` 8 px, VSS `bulletimpact` |
| Grenade | 25 | 1 | **2** (`grenexp_base`, `grenexp_snow`) | all `grenexp_<surface>`, rifle/M2 frag | **retail `gren_boom` 7 fr 256 px** - the most-seen blast in the game is still retail |
| Smoke grenades / screens | 7 | 0 | 0 | `nebelhandgranateexplosion` (5 maps), `m18_smoke_grenadeexplosion`, `signalsmoketrail`, `rdg-1`, `smokegrenadeexplosion` | `smokegrenade_*` / `hrpuffnstuff*` **128 px, 1 frame, no HD at all** |
| Artillery / mortar / Nebelwerfer | 43 | 6 | 0 | `heavyshellexp_dirt/snow/stone`, `mortar_snow_triggerable` (t2l2: 20), `nebelwerfer_death`, `granatwerfer*` | `mortar_dirthit` 1024x2048 DDS, `snowclump` 16 px |
| Rocket / tank shell | 19 | 1 | **1** (`bazookaexp_base`) | `bazookaexp_*`, `tankexp_dirt/snow/stone`, `explosion*shell` | `bridgecharge` 512, `puffystuff_light` (**draws 4x too big**) |
| Vehicle / aircraft death, smoke trails | 37 | 7 | 0 | `c47_fleet`, `explosionstukaround`, `planesmokeplume*`, `shermansmoke`, `tanksmoke`, `supplytruck_dmg` | `air_explosion` 10 fr 256; VSS `greasefire` |
| Flak | 17 | 4 | 0 | `exp_flak_far1-3`, `exp_flak_near01-03`, `_moving/_v2/_v3` (**missing shaders**) | `flak_cloud01/03/04` 128 px |
| Set-piece blasts | 52 | 11 | 0 | `tehao_explosiondust`, `cinematics_foregroundexplosion01-03` (e3l4: 18), `tehao_pilarexplosion`, `bombblast_snow`, `roof_banger`, `wall_exploder`, `barracks_explosion`, `explosion_conflagration`, `aircraft_explosion` | `vsssource`, `bridgecharge`, `grndblst1` 64x32, `cinematicexplosion_02` 19 fr |
| Map fires (torch, barrel, campfire, hall, candle, lantern) | 49 | 16 | 0 | `tehao_candleholder_withfire` (**255 placed**: montecassino 60, e3l4 51, montebattaglia 46), `candle_standing_fire` (e3l4 120), `lanternflame` (mp_anzio 20), `electrical_fire`, `hallfire2` | candle `tehao_candellight_02` 65 fr **32 px**; `campfire_02` 128 retail; `fire_ring` 576 x0.25 |
| Chimney / stack / ambient smoke, steam | 36+5 | 3 | 0 | `linger_smoke` (47 mod script refs), `smoke_smallfry` (m4l2 12), `tehao_steampipe`, `breath_steam_emitter`, `ddaysmoke(2)`, `cheapsmoke`, old-style `thin_*`/`wide*` | almost all `vsssource` / VSS |
| Sparks / electrical | 13 | 0 | 0 | `generic_spark` (15 maps, 72 placed), `adamspark` (m4l2 14), `welding_spark`, `trainsparks` | `corona_white` 64, `corona_util` 256 (**2x too big**), `trainspark_01` |
| Flamethrower | - | - | - | **none exists in any pak (AA/SH/BT)**. Only orphan art `flamer_01..25` (unused `simple_flame` shader) | - |
| Tank cannon / exhaust | ~6 | 0 | 0 | `tankcanon(2/_pov)`, `nebelwerfer_exhaust`, `grenadetrail` | retail |

Key lever: **every volumetric (VSS) plume renders `VSSSource.spr` / `VSSSource2.spr`** (`cg_volumetricsmoke.cpp:1167`) - plane
and tank smoke, grenade mist, impact linger, all muzzle smoke. One sprite pair touches a third of the game's smoke.

Where they are: worst maps e3l4 (160 placed, 19 upgraded - candles), montecassino/montebattaglia (candles), m4l2
(sparks + smallfry), t2l2 (mortar_snow_triggerable), e1l4/co_lobby8 (sparks, nebel smoke). Wreck hook `fxwreck.scr::wreck`
is called from `autotank.scr:617`, `autotruck.scr` (4), `alarmveh.scr:905` - **not** from `halftrack.scr`,
`vehicles_thinkers.scr`, `stationaryweapons.scr` (they spawn `fx_tank_explosion` and leave nothing). The fx_1025 toolkit
tiks (`coop_blast_*`, `coop_smokecol`) are spawned by **no** script.

### 1a. Defects found during the inventory (fix in Phase 0 - free visual wins)
| # | defect | evidence | effect in game |
|---|---|---|---|
| D0 | fx_1025 tik sources deleted from the mod tree (section 0) | `git show --stat 1a4cddf50` | the next release build that regenerates `assets_tey` may drop wrecks, blasts and map fires |
| D1 | `fx/grenexp_base.tik`, `fx/bazookaexp_base.tik`, `fx/grenexp_snow.tik` ship in `zzzzzz_co-op_hzm_mod_assets_tey.pk3`, which sorts **before** `zzzzzz_hd_fx` / `zzzzzzzz_hd_fxfix` (`co-op` < `hd`); the code pak `zzzzzz_co-op_hzm_mod_*` loses the same way. Root: `split_tex` moves every changed `models/` file into `assets_tey` each release | the winning hd_fxfix copy is byte-identical to retail (OPEN.md:570 and bug-10565 disagree on which grenexp loads - **read the deployed pk3 back before claiming either**, bug-1610) | hand grenade + bazooka blasts likely retail since v1.10.37; the bug-10565 cgame snow skip is live but the flash/fireball moved into `grenexp_snow` (`916cb7108`) - **snow grenades may have no flash today** |
| D2 | `puffystuff_light`, `generalfireball_01`, `sandstorm02` 4x too big; `corona_util` 2x | share textures with discstock 4x DDS, no `spritescale` re-emit (bug-11244 class) | blobs in shell/set-piece blasts. **`corona_util` is excluded**: it is the lightglow for ~6,000 lamps, muzzle glows and headlights, restored under an Omaha byte-identical rule (bug-2946) - A/B it separately with the headlight owner, or leave it |
| D3 | hd_fxfix `bh_wood_hard/lite`, `bh_dirt_hard/lite`, `bh_mud_hard/lite`: an emitter's `)` is commented out (e.g. `bh_wood_hard.tik:101`) | paren scan | impacts half-parse (bug-1190 class) |
| D4 | retail parse breaks: `barracks_explosion` (line 127 `(` for `)`), `exp_flak_near_moving` (stray `)` line 67); missing shaders `c47skytrain_fiery1/2`, `explosion1`, `explshock`, `explsmoke`; `smokegrenadeexplosion` includes a `_base.txt` no pak has (bug-11550). **Corrected 2026-11-24:** `hallfire2`, `wall_exploder`, `roof_banger`, `steamworks` are NOT broken - two-pass comment stripping (a `//****` banner opened a block comment) produced false positives (bug-11547) | `fx_coverage.py` | effects partly or wholly missing |
| D5 | mod `M18_Smoke_GrenadeExplosion_base.txt` (2026-07-01, 4fa27cd13): `spawnrate 0` server and client | file | the thrown M18 draws no smoke of its own. The paradrop marker is a separate `planesmokeplumeyellow.tik` from `paradrop.scr` (user asked for it, bug-1847); the M18 sprite `smokegrenade_allied` is **red** (bug-2201); the item handler deletes world M18/RDG/Nebel smokes (bug-484). Turning the emitter on would double the marker. **Ask: "should the thrown M18 show any smoke besides the yellow marker plume?"** |
| D6 | `cfx_fire_fb/_tk`, `cfx_flame`, `cfx_ember`: `blendfunc add` with no `rgbGen vertex` -> identityLighting (`tr_shader.c:2108-2120`) | code | tik `color` ignored; and because `add` = `GL_ONE GL_ONE` while the tempmodel fade drives alpha only (`cg_tempmodels.cpp:631-638`), the loop flame pops at end of life. **Fix = `blendFunc GL_SRC_ALPHA GL_ONE` + `alphaGen vertex` (+ `rgbGen vertex`)** - soft particles already treat that blend as additive (`tr_shade.c:1786`) |
| D7 | tik `spritegridlighting` sets `T2_SPRITEGRIDLIGHTING`, read only by the test-emitter UI (`cg_testemitter.cpp:1213`); smoke is lit only with `collision` (`cg_tempmodels.cpp:618-628`), via `R_GetLightingForSmoke` = lightgrid + a loop over every dlight per particle per frame, one frame late | code | the fx_1025 smoke blocks that ask for grid lighting are unlit. **Conflicts with bug-10524**, which blamed `spritegridlighting` for dark snow cards and removed it - one of the two readings is wrong; measure first. Gate to **blended** sprites only (with D6, additive fire would otherwise go dark at night) |
| D8 | doc drift: `docs/ENGINE.md:345` says tempmodels cap 2048 (code: `MAX_TEMPMODELS 4096`); fx_1025 DESIGN:74 says "first shader definition wins". The real rule (TRAPS:307, bug-2485, bug-2228): **pak order decides; within one pak the alphabetically first shader file wins; within one file the last definition** | code + TRAPS | wrong rule leads to wrong override strategy |
| D9 | sprites are added for **every** view - dlight cubemaps/shadow maps and up to 4 sun cascades run before the main view (`tr_scene.c:731-822`, main at `:986`), are sorted and thrown away (`tr_main.c:1791-1797`), but consume `MAX_SPRITESURFS` with no per-view cap; at 0x8000 the **main view's** sprites are refused (`tr_main.c:4085-4099`) | code | with ~7 views, ~4,700 live sprites starve the main view - the fx budget below sits close to that. Early return in `R_AddSpriteSurfaces` for `VPF_SHADOWMAP|VPF_DEPTHSHADOW` |
| D10 | `MAX_DRAWIMAGES` 4096 is a hard `ERR_DROP` (`tr_image.c:2218`); each 64-frame `animMap` = 64 images | code | Phase 1-2 sets + LOD sets add ~1,000 images on top of the HD packs - grep maptest logs for `^~^~^ IMAGECAP` on the heaviest maps before shipping |

---

## 2. Engine and renderer capabilities (gl2, `eng-hotfix13661`)

| capability | today | content-only? | to improve | risk |
|---|---|---|---|---|
| Soft particles | yes, sprite list only (tempmodels + VSS), global 24u, alpha/add/modulate-aware (`tr_shade.c:1748-1800`). Beams/polys via `qer_hzmSoftEdge`, which explicitly returns 0 inside the sprite list (`tr_hzm_spot_rb.c:814`) | yes | per-shader sprite distance = a small new branch (not a reuse) - big smoke wants 64-128u, sparks 8u | low |
| Flipbooks | per-sprite clock, once, phase; cap **64 frames** per stage (`MAX_IMAGE_ANIMATIONS`), hard frame switch, no blending, no atlas (UV 0..1 fixed, `tr_sprite.c:187`); each animated sprite with its own start time is its own draw (`tr_backend.c:3144-3156`) | yes (<=64 frames) | random start frame (`cg_tempmodels.cpp:1588`) - **low-med**: a 40-sprite burst goes from 1 draw to 40, and a backdated `animMapOnce` ends early - ignore the flag on Once stages, never on `VSSSource` (its shaderTime is a roll value, `cg_volumetricsmoke.cpp:1342`); atlas + crossfade - **high**: a new GENERICDEF bit doubles the generic programs 64 -> 128 (startup / vid_restart compile time), a 2nd diffuse TMU beside the soft-depth TMU, gl1 draws the whole sheet; but it also cuts `MAX_DRAWIMAGES` use to 1 image per set | low-med / high |
| Random variants | yes: `model a.spr b.spr c.spr` per particle | yes | - | - |
| Sprite lighting | one CPU colour per particle (lightgrid + all dlights, 1 frame late), only with `collision` (D7); flat across the quad; no normals; renderer skips dlight pass for sprites | partly | (a) honour `spritegridlighting` for blended sprites without the trace - low-med (per-particle dlight loop cost, D6 interaction); (b) per-corner lighting in `RB_DrawSprite` (fire lights the smoke's underside) - **med**: 4 grid lookups per sprite in the backend, and cgame and renderer must agree who lights (else double-lit or unlit), so they ship together; (c) 6-way lightmap / normal smoke - **high**, not proposed | low-med..high |
| Sort / blend | sprites draw after the whole main list; the sort key's distance term is a **squared** distance up to 2^28, clamped (not negative), overlapping the shader field from bit 17 by 12 bits (`tr_main.c:4071-4103`, `tr_local.h:2339`). The backend reads the shader from `refSprite->shaderNum`, so it affects order only, never crashes | - | **one** back-to-front order with shader batching only inside equal-depth runs. (A "blended first, then additive" split was rejected in review: fire behind a smoke bank would show through it.) 32-bit guard `tr_local.h:2342` | **med-high** (every effect's look, lost batching) |
| Limits | `MAX_SPRITES` 8192, `MAX_SPRITESURFS` 0x8000 (guard: SURFS >= SPRITES), tempmodels 4096/4000 seeded, beams 8192, **`MAX_DLIGHTS` 32 first-come** (`tr_scene.c:328`), per FRAME partitioned by scene (`r_firstSceneDlight`), marks 487 seeded, haze 8, **`MAX_DRAWIMAGES` 4096** (D10) | - | shadow-view sprites (D9) -> Phase 0; dlight **priority** must evict only inside the current scene's range and not reorder after the spot intake (`tr_scene.c:325`) - low-med | see T4 |
| Wind | tik `wind` -> global `vss_wind_x/y/z` (8/4/2), strength 8; nothing sets it per map; rain slant reads `vss_wind_x` (`cg_nature.cpp:372,696`). **Wind is a per-axis velocity TARGET, not a force** (`cg_tempmodels.cpp:884-920`) | yes (tik) | weather-driven wind via a free configstring (slots 29-31 pass protocol 6 unchanged, `bg_public.h:91-98`; only 3 free - budget them) = game.dll + cgame; set **x/y only** or columns stop rising; changes every retail tik that says `wind` and the rain slant | **med** |
| Collision | one trace per particle per physics tick (10 Hz) + lighting | yes | keep for debris/embers only | - |
| Heat haze | post pass: global warp, muzzle ripple, 8 spots (`heathaze_fp.glsl`), fed by 9 `Cvar_Set` per frame; **not depth-tested**; scene depth is sampled only for the muzzle mask, and each spot vec4 (u,v,r,s) is full | yes | depth test needs a 5th component -> new `r_ppHz%d` string format (`tr_postprocess.c:1404`) + uniforms = cgame + gl2 in lockstep, all four haze-family places | low-med |
| Emissive / bloom | `r_hdr 1` (LATCH) float buffer, threshold bloom 0.6 / 1.3, exposure-aware; one additive layer cannot exceed 1.0 | partly | `qer_hzmEmissive <mult>` scaling the float colours already pushed to GLSL (`tr_shade.c:622`) - no GLSL edit; must be `qer_` (unknown STAGE keywords fail the whole shader in gl1) | low |
| Fire dynamic light | `firelight` (3-sine flicker, cull `coop_fireLightDist` 1500), eligible for dlight shadows (2 lights / 4 maps, radius >= 120) - flicker makes shadows pulse and competes with muzzle flashes | yes | `noshadow` option (`hzm_dlight_noshadow` exists) - low; priority (above) | low |
| Camera shake | tik `viewkick` is **weapon recoil** (484 mod files) and returns unless the parent is the local client (`cg_commands.cpp:6296`); it writes the shared `cg.viewkick` recentre state - **reusing it would corrupt recoil**. Server `earthquake` exists (`g_main.cpp:884`), m3l1a uses `earthquake_radius` (bug-2204), `global/earthquake.scr` drives `jitter_*` | no | own visual offset at `cg_view.c:10090`, fed by (1) `CG_MakeExplosionEffect` (server explosion messages only) **and** (2) a new tik command beside `hazeburst` (set pieces, vehicle deaths, exploders never reach (1)); scaled down in ADS (it moves the crosshair off the aim point); suppressed while a server earthquake runs; **default 0** (warzone variants were rejected as too cinematic) | low-med |
| Live shader swap | `re.RemapShader` exists in both renderers (gl2 `tr_init.c:2851`) with **no caller** | - | a gl2 console command `r_hzmRemap <from> <to>` = truly live A/B for texture-only changes (VSS, muzzle, candles), no API bump | low |
| gl1 | no soft particles; `animMapOnce/Phase` OK; `nosoftparticles` **breaks the shader on gl1** (stage keyword) | - | policy: gl1 must only not crash | - |

**Capacity family (TRAPS T4) - constants that move together if raised:** sprites (`MAX_SPRITES` both renderers +
`MAX_SPRITESURFS` + its `#error` + the `advanced_graphics.urc` slider from `gen_menu_graphics.py`); dlights (`MAX_DLIGHTS` is a
32-bit per-surface mask + `shadowCubemaps[]` + `lightOrder[]`/`lightScore[]` + sphere-light arrays + gl1 - **do not raise; prioritise
instead**); haze (`HZ_MAX` 8, `r_ppHz0..7`, `tr_postprocess.c:1392`, GLSL `u_HzHaze0..7` - four hand-synced places); sort key
(shift + `SHADERNUM_BITS` <= 32); images (`MAX_DRAWIMAGES` 4096, D10). This plan raises **none** of them.

**Binary coupling (ship together or not at all):** new tik keywords (`randstart`, shake) need the matching cgame.dll in the
same release as the pk3; haze format and per-corner lighting = cgame + gl2; wind = game.dll + cgame (the public servers run
game.dll - coordinate). Any new `re.*` / `cgi.*` entry bumps `REF_API_VERSION` 15 or `CGAME_IMPORT_API_VERSION` 4 and pulls
in openmohaa.exe - **prefer cvar, console-command and shader-keyword designs**, which avoid all of it. A menu row driving
`r_*` cvars inherits build.ps1's menu/renderer pairing guard (build.ps1:315-325). Any `.glsl` edit: `glsl_variant_lint.py
--emit` + glslang (the build never compiles GLSL).

---

## 3. The Hell Let Loose look (base game AA/SH/BT; disc missions too since 2026-11-24, on their original events - section 6)

Studied from the brief's description of the look only - no HLL asset, texture, code or capture is used or shipped.
Each trait mapped to what our engine can do. Effort in days of agent work; risk per section 2.

| HLL trait | our implementation | engine? | effort | risk | cost |
|---|---|---|---|---|---|
| short bright flash | 2-4 frame white-hot core card (additive, `qer_hzmEmissive` 2-3x so bloom catches it) + ground-flash `blockdlight` 600-900u for 0.1 s (fx_1025 already flashes; make it shorter, brighter) | emissive keyword | 0.5 | low | 1 dlight, 1 sprite |
| dense rolling dark-cored fireball | new 512 px 48-64 frame fireball flipbook with a dark soot shell rolling over a bright core (Blender Mantaflow fire+smoke, rendered emission + density separately and composited); random start frame + 3 variants so no two blasts match | random start | 1.5 | low | 2-4 sprites |
| ground-hugging dust + shockwave ring | flat `parallel_oriented` ring sprite expanding fast along the ground normal (0.25 s) + low dust skirt that rolls outward and settles (dust flipbook at 512, soft distance 64u, wind drift) | per-shader soft | 1 | low | 6-10 sprites |
| thick black slow-rising columns lingering minutes on wrecks | `coop_wreck` column: big (300-600u) soft lit puffs, life 20-40 s, slow rise 15-30u/s, wind-sheared by `vss_wind`, emitted 0.5/s -> ~20-40 live per wreck; LOD by fxwreck rank; per-corner lighting so the underside glows orange from the firelight | wind, per-corner light | 1.5 | low-med | overdraw is the price: cap 3 full columns |
| flying debris, sparks, embers | debris already in retail tiks; add streaked spark sprites (`spriteGen oriented` along velocity, `collision` + `bouncefactor` for a few), ember fountain with `wind`, short life | no | 0.5 | low | 20-40 short sprites per blast |
| secondary fires on wrecks | `coop_wreck` gains 2-3 offset small flame loops on the hull + cook-off pops (exists) + wreck hooks added to `halftrack`, `vehicles_thinkers`, `stationaryweapons` | no | 0.5 | low | per fxwreck LOD |
| scorch decals | exists; add a larger dark crater variant for shells/vehicles and a soot streak on walls for wall-near blasts | no | 0.3 | low | marks pool |
| strong blast scene lighting | the flash dlight above + 1.5 s amber falloff (exists) - **dlight priority** so a blast always beats ambient fires for the 32 slots | priority | 0.5 | low-med | none new |
| camera shake by distance | own cgame view offset (not `viewkick` - that is recoil), fed by explosion messages and a new tik command; amplitude by size class and distance (0 at ~1500u), reduced in ADS, suppressed during a server earthquake; `coop_blastShake` **default 0** until the user picks a strength | yes (small) | 0.7 | low-med | none |
| heat shimmer over fire | exists (`hazespot`); depth-test the spots so soldiers in front are not warped (5th spot component, cgame + gl2 together) | depth test | 0.5 | low-med | - |

The disc missions get the same modern look on their original events (user 2026-11-24, section 6).

---

## 4. Proposal - phases, biggest visual win per effort first

Every phase: built on branches/worktrees, private harness only, one-key A/B (section 5), a 5-minute test script, judged
**in motion** (GIFs sent as soon as they exist, not just the first frame), **user signs off the look before merge**.
gl2 only; gl1 must not crash (one boot + one map check).

### Phase 0 - repair what is already broken - ~1.5 days, highest value per hour
0. **D0 first**: restore the 146 deleted fx_1025 files with `git show e61c056de:<path>` (never rebuilt from memory - the
   user's revert rule), log a bug, and keep fx tiks out of `split_tex`'s strip (or give them their own pak source dir).
1. D1: put every mod effect tik in a pak that sorts after `zzzzzzzz_hd_fxfix` (`zzzzzzzzzzzzz_coop_fx.pk3` holds only
   textures today; mind that `coop_late`/`scopeglass`/`wpnfix` sort after it - bugs 10394, 11270, 10921). Add a **build-time
   winner check** for tiks **and shaders** over the **shipped set** (`manifests/latest.json`, TRAPS "dev-only content skews
   audits"), not the dev install. Read the deployed pk3 back to settle OPEN.md:570 vs bug-10565. **This changes every grenade
   players see** (base blast now plays on every surface) - it is a look change: A/B + user checkpoint, not a silent fix.
2. D9: early return for sprites in shadow views (`R_AddSpriteSurfaces`, `VPF_SHADOWMAP|VPF_DEPTHSHADOW`) - correctness,
   low risk, gl2 only; then measure D10 (`IMAGECAP`) on the heaviest maps.
3. D2: extend `upscale_discstock.py hdpack_sprite_fixes()` to `puffystuff_light`, `generalfireball_01`, `sandstorm02`
   (not `corona_util`).
4. D3/D4: repaired copies - `gen_fixes_pak` is not dependable right now (1.10.86 pak hand-merged, bug-11370; missing source,
   bug-11328; "new" members must not sit in the mod tree, bug-4149), and hd_fxfix was hand-built by a scratchpad
   `mkfxfix.py` with one earlier paren repair in the animations block (bug-1892) - confirm D3 is a different defect, build a
   tracked generator, never leave a `*_bak.pk3` in a game dir (bug-1893). Paren/brace depth scan per TRAPS.
5. D6: `blendFunc GL_SRC_ALPHA GL_ONE` + `alphaGen vertex` + `rgbGen vertex` on the cfx fire shaders - look change, A/B.
6. D7 **after** D1: a measurement pass (probe what actually darkened bug-10524's snow cards), then `cg_hzmSmokeGridLight`
   for blended sprites only, A/B; list the retail tiks that will change.
7. D5: ask the user (reframed question in 1a). D8: fix `ENGINE.md:345` and fx_1025 DESIGN:74. Record fx_1025 in
   FEATURES/HISTORY, correct bug-fx1025-1's status, update the "Lingering gun smoke" entry (0.35 -> 0.15/0.1, bug-1200).

### Phase 1 - one new texture set, broadest reach (content) - ~3 days
**Scope split with the volumetric prototype (2026-11-24, coordinator):** burning-wreck columns (and later barrage banks)
become true 3D volumes on engine branch `volsmoke-eng` (`VOLUMETRIC.md`); the flipbooks here cover everything else -
muzzle smoke, grenade / shell smoke, smoke grenades incl. the M18, chimneys / stacks / steam. No work on wreck-column
sprites. Integration points: `coop_wreck.tik` and the `cfx_*` shaders ship from the fx pak overlay
(`docs/tools/assets/fx/pak/`, built by `gen_fx_pak.py`) - the mod-tree copies are pinned shadows that do not ship, so the
volumetric `vol` emitter and `qer_hzmVolSmokeAlt` keyword must go into the overlay copies; the Phase 1 soft-edge generator
re-emits shader bodies from the overlay as they are, so a `qer_hzmVolSmoke*` keyword there is preserved.
Done so far: soft particles per sprite (`r_hzmSpriteSoftPer`), D7 grid lighting (`cg_hzmSmokeGridLight`), scorch variants
(`cg_hzmScorchVar`), M18 coloured cloud, our own `cfx2_billow` (512 px, 40 fr) - all in layer `pak_p1`, all default off.
1. **Smoke master set** (own Blender renders, see section 7): 512 px, 48-64 frames, rolling billows - dark soot, grey
   battle smoke, white smoke-grenade, light dust - plus a 256 px LOD set. DXT5 `.dds` precompressed.
2. **VSS + muzzle**: new art under **new shader names**, retargeted tik by tik (muzzle blocks, VSS types), at the same world
   size and the **same mean brightness and alpha** as `vsssource` - the D-Day emitters tint it down (bug-2201) and m3l1a's
   smoke barrage depends on it. **Not a global `vsssource` image swap.** Intensity fixed (same alpha, life, count) - the user
   has twice said gun smoke was too much (bugs 1190/1200); only the texture improves. Live A/B via `r_hzmRemap`.
   **Omaha (m3l1a/m3l1b) and the disc missions are excluded** from every Phase 1-2 retarget unless the user says otherwise
   (memory: never touch Omaha; bug-3481: the user asked several times to cut the ocean fires 150 -> 45 s).
3. **Smoke grenades** (M18 if approved, nebel, RDG-1, signal): rolling dense bank on the screen-smoke recipe, coloured signal
   variants, longer hang, wind drift. Server `SmokeSprites` (what blinds AI) unchanged.
4. **Candles and lanterns** (255+ placed, 32 px today): a 128 px 64-frame candle flame flipbook at the same size, count and
   timing, `animMapPhase` kept so they do not flicker in sync; **no dlights** (fx_1025 reason: tiny and numerous).
5. **Chimneys / stacks / steam / `linger_smoke`**: retarget to the new set, wind-sheared; life unchanged on Omaha and
   the disc missions (`coop_ea_1_11.scr` calls `linger_smoke` 3 times; converted missions pull stock tiks, bug-11243) -
   ship as a new tik name for the base-game sites rather than editing `linger_smoke` itself.

### Phase 2 - Hell Let Loose blasts and wrecks (content + low-risk engine) - ~5 days
1. Engine batch on a branch from `rel-1.10.38-engine`, each behind its own cvar (flags 0 - see section 5): random start
   frame (`randstart`, ignored on Once stages), per-shader sprite soft distance, `qer_hzmEmissive`, `r_hzmRemap` console
   command, dlight priority (blasts > muzzle > fires, inside the scene's range), firelight `noshadow`, distance camera shake
   (own offset, default 0). Second tier, only if wanted: haze-spot depth test (cgame + gl2), weather wind x/y (game + cgame).
2. Section 3 content: fireball (3 variants, 512, 64 fr), flash core, shockwave ring + dust skirt, sparks/embers, crater
   scorch, wreck column + secondary fires; retarget grenade/bazooka/tank/shell/mortar surface variants (`*_dirt/snow/stone`)
   that fx_1025 left retail; wreck hooks for halftrack / vehicles_thinkers / stationaryweapons.
3. Flak bursts (dark rolling puff + flash, airburst no scorch), artillery dust columns with ring, Nebelwerfer trails.
4. Set pieces still retail: `cinematics_foregroundexplosion*`, `tehao_explosiondust`, `tehao_pilarexplosion`,
   `bombblast_snow`, `explosion_conflagration`, `aircraft_explosion`, `barracks_explosion` (after D4 repair).

#### Phase 2 design (2026-11-24, written before building; user picks applied)
User picks: Hell Let Loose look ("realistic, dramatic, modern"); camera shake **ON, light, distance-scaled**; at most
**3** burning wreck columns; **Omaha (m3l1a/b) excluded**; disc missions only in Phase 4 (original placement and timing);
**gl2 only** ("IDC about GL1"); every visual change = one-key A/B + a 5-minute test script, signed off in motion.

**P2-A Art** - layer `docs/tools/assets/fx/pak_p2/` (built only with `gen_fx_pak.py build --layer p1 --layer p2` into
`H:/hzm_work/smokefire/paks/p1_p2/`; moves into `pak/` at sign-off, the Phase 1 rule). Our own work only:
| sprite | source | blend | use |
|---|---|---|---|
| `cfx2_fball` / `cfx2_fsoot` | Blender `mk_smoke.py hllball` fire + soot layers, ONE shared crop (`p2_fireball.py`) so the two cards stay registered | fire `GL_SRC_ALPHA GL_ONE` + vertex rgb/alpha (D6); soot blend | grenade / bazooka / shell fireball: bright core, dark soot shell rolling out of it |
| `cfx2_bball` / `cfx2_bsoot` | `mk_smoke.py hllbig` (2.5x fuel, more soot, slower) | same | vehicle death, heavy shell, cook-off |
| `cfx2_flash` | `gen_p2_tex.py` 4 frames, white-hot core, faint rays | additive | first 0.1 s; bloom catches it on `r_hdr` |
| `cfx2_ring` | `gen_p2_tex.py` noisy annulus | blend, `spriteGen oriented` + tik `angles 90 0 0` (retail `bh_water_ring` recipe) | ground shockwave / dust ring, 0.3-0.5 s, tinted per class |
| `cfx2_streak` | `gen_p2_tex.py` | additive, tik `alignstretch` | sparks / hot fragments |
| reuse | Phase 1 `cfx2_dust`, `cfx2_soot*`, scorch a-d; retail `bh_dirt_piece`, `metalshard_*` | - | dust skirt, lingering smoke, clods, metal |

**P2-B Blast classes** - new tiks only, `models/fx/coop2/` (never a retail-name override in `pak_p2`, so Omaha and every
untouched map keep the shipped look by construction). Counts are authored for `cg_effectdetail 1.0` (TRAPS: retail is 0.2).
| class | tik | flash dlight | fireball | ring / dust | debris | linger | scorch | shake mag / radius / s |
|---|---|---|---|---|---|---|---|---|
| s grenade | `coop2/grenexp_base.tik` | 600 u 0.10 s, amber 300 u 1.2 s | fball x1 + 2 small soot | ring 1, dust skirt 6 | 14 clods, 10 streaks | 3 soot, 8-12 s | `coop_scorch` 70 | 0.9 / 900 / 0.45 |
| m bazooka / rifle gren | `coop2/bazookaexp_base.tik` | 750 / 0.12, 360 / 1.4 | fball x1.4 | ring, dust 8 | 18 clods, 14 streaks | 4 soot | 90 | 1.3 / 1300 / 0.6 |
| l shell / tank shell | `coop2/heavyshellexp_base.tik`, `coop2/tankexp_base.tik` | 900 / 0.14, 420 / 1.6 | bball x1 | ring, dust 10 + a dirt column | 24 clods | 5 soot, 15 s | 120 | 1.8 / 1800 / 0.8 |
| xl vehicle death | `coop2/vehdeath.tik` | 1100 / 0.16, 520 / 2.0 | bball x1.6 + cook-off bball at 0.7 s and 1.6 s | ring, dust 10 | 20 clods + 10 metal shards, 18 streaks | soot until the wreck column takes over | 140 | 2.2 / 2400 / 1.1 (+0.8 per cook-off) |
| air (flak) | `coop2/blast_air.tik` | 500 / 0.08 | fball x0.8, no ground parts | - | 8 streaks | 2 dark puffs | none | 0.4 / 700 / 0.3 |
Grenade-class blasts carry no column and no persistent fire (HLL grenades leave a dust cloud, not a fire).

**P2-C Routing / A/B** (no retail override; Omaha skipped in code):
- SFX-table blasts (every grenade / bazooka / shell / tank explosion message): cgame `cg_hzmFxSet 1` loads
  `models/fx/coop2/<name>` when it exists (smokefire-eng `78fb0e5c`, read at cgame init = per map load).
- Script-spawned deaths and wrecks: server cvar `coop_fx2 1` read by `fxwreck.scr::fx2` (returns 0 on m3l1a/b).
- **Keys** (`test/fxab_p2.cfg`): **F9 live** `coop_blastShake 1 <-> 0`; **F10 content** flips `cg_hzmFxSet` and
  `coop_fx2` together and restarts the mission (the honest "content" tier, section 5).
- Map-placed retail emitters (mortar_*, exp_flak_*, set pieces) are **round 2**: a per-map script swap at map start
  (`coop_fx2`), not a pak override - so the Omaha rule never depends on pak order.

**P2-D Vehicle kill sequence** (tank, halftrack, truck, flak / nebelwerfer): `coop2/vehdeath.tik` (flash, big fireball,
ring, shards, shake, 2 cook-offs) replaces the retail `fx_tank_explosion` / `explosion_tank` / `fx_truck_explosion` at the
death sites when `coop_fx2 1`; then `fxwreck.scr` spawns `coop2_wreck.tik` for its rank 1..3 full wrecks (the user's cap
of 3) - the volumetric column (kind 0, `hzm_volsmoke_col` 140 1150 0.05 80, VOLUMETRIC section 16) with `svflags
+broadcast` (already in `fxwreck.scr`), the sprite column marked `qer_hzmVolSmokeAlt` (fallback where the volume does not
run), the main flame plus 2 smaller hull flames, embers, firelight, haze; `coop_wreck_pops.tik` keeps the later pops.
Wreck sites gained: `vehicles_thinkers.scr` truck / sdkfz / flak88 deaths, retail `global/halftrack.scr` (line 137) and
`global/stationaryweapons.scr` (line 67) as mod overrides with one line each. The wreck already registers with
`firespread.scr::source <org> 2` (6b), so a wreck can light grass / crates and `burning.scr` lights men standing in it.
All script changes are staged (`proto/`, applied in memory by `tools/p2_testpak.py`), like 6b.

**P2-E Camera shake** (smokefire-eng `a23b00b5`): tik command `blastshake <mag deg> <radius> <dur s>`, strength
`mag * (1 - d/r)^2 * coop_blastShake`, 40 ms attack + quadratic decay, three detuned sines per axis (a jolt, not a
wobble); render-only (`cg.refdefViewAngles` after the recoil block: never `cg.viewkick`, never the usercmd), ADS /
scope x0.35, summed offset capped at 2.5 deg, 8 slots. `coop_blastShake` flags 0, default **1** (the user's pick);
`coop_blastShakeDbg 1` prints `^~^~^ BLASTSHAKE`. Not done: suppression during a server `earthquake` (the cgame cannot see
it; the cap bounds the stack instead). One shake source per blast: the explosion message plays the class tik, which
carries the command.

**P2-F Proof / test** - `tools/scene_p2_*.json` via `sf_run.py` (variants A = Phase 0+1 stack, B = + p2 layer and
`cg_hzmFxSet 1` / `coop_fx2 1`), same camera, m5l2b road (day) and t2l4 (snow); `sf_compare.py` hero + GIF per class;
QA for blow-out, clones, clipping, floating debris before anything is shown. `fx_coverage.py` gets rules for the
`coop2/*` tiks (`expect` = the staging pak); `--strict` remains the end-of-update gate.

**P2-G Engine items deferred to round 2** (each own cvar, flags 0): random flipbook start frame, `qer_hzmEmissive`, dlight
priority (blasts > muzzle > fires), firelight `noshadow`.

#### Phase 2 round 1 status / hand-off (2026-11-24) - staged, nothing in the mod tree, nothing deployed
- **Built**: engine smokefire-eng `a23b00b5` (blast shake) + `78fb0e5c` (`cg_hzmFxSet`), merged into the scratch
  `sfvs-merge-scratch` (`ed18e876`, build `H:/hzm_work/sfvs_build`, cgame grep-checked for both strings). Art:
  `tools/mk_smoke.py` presets `hllball` / `hllbig` (Blender, 512 px, 32 frames; renders `H:/hzm_work/smokefire/bl/p2full`),
  `tools/p2_fireball.py` (fire + soot from ONE crop centred on the fire's start; diamond-rounding; soot kept off the
  burning core; pale-rim fix), `tools/gen_p2_tex.py` (flash, ring, streak), `tools/gen_p2_tiks.py` (all `coop2` tiks +
  `coop2_wreck.tik` from one class table; commands emitted time-sorted). Scripts: `tools/p2_testpak.py` (fxwreck `fx2`
  helper, 11 vehicle-death sites incl. retail `halftrack.scr` / `stationaryweapons.scr`; dedicated m5l2b boot: 0 script
  errors). Gate: `fx_coverage.py check --phase p2 --with <p1_p2 pak>` - 0 FAIL, every routed target present; the plain
  `check` (build gate) is unchanged. Test kit: `test/fxab_p2.cfg` + `test/global/fxab_p2.scr` (F9 tour, F10 shake live,
  F11 blast set + restart).
- **Shared assets**: no shared fire / smoke sprite or tik was edited. `coop2_wreck.tik` reuses the shipped `cfx_flame` /
  `cfx_ember` shaders and `cfx2_wreckcol_alt` = `cfx_puff` byte for byte + the Alt keyword. The motion-quality agent's
  frame blending / random phase will apply to the `cfx2_fb*` / `cfx2_bb*` flipbooks unchanged (the fire + soot pair must
  keep ONE shared clock and NO per-card roll - the soot sits around the fire; a random phase must be per PAIR, not per card).
- **Evidence** (`H:/hzm_work/smokefire/runs/p2a|p2b|p2c`, media `H:/hzm_work/smokefire/media/p2b`):
  - wreck columns (`05_wreck3_HERO.jpg`): clearly better - three volumetric columns with form and three hull fires each.
  - shake: `^~^~^ BLASTSHAKE` fires for grenade 0.35 deg, bazooka 0.58, shell 0.90, tank 0.60 + two cook-offs 0.12.
  - blasts: round 1b was NOT better than the shipped fx_1025 blasts - the fireball read as a pale beige ball (the soot
    card's fire-lit early frames covered the fire), the lingering soot as dark discs, the tank fireball small. Round 1c
    fixes are built (soot cut where the fire burns, fire gain x1.5, linger alpha 0.32 / x1.3 size) but **not yet seen in
    game**: the 33 ms burst lost most frames (screenshots stall at 30 fps under the p2 load) - re-shoot at 100 ms, or
    with the motion agent's 30-60 fps capture.
- **Round 1d-1f (coordinator: EA fire is the standard; wreck flame band; beige fireball; dark discs; engine capture)**:
  - fire layers swappable: every fire sprite the Phase 2 tiks draw is named once in `gen_p2_tiks.py` `FIRE`
    (`P2_FIRESET='{"flame": "<ea shader>", "ball": "...", "ember": "..."}'` + regenerate) - the EA-recipe fire drops in there;
  - fireball draw order: the soot card fades in over the first quarter of its life and is cut where the fire burns, so
    the core is fire over smoke and the smoke takes over only as the core fades;
  - wreck: hull flames spaced (+-80..98 u, smaller) and the wreck record traced onto the hull top (a killed tank's
    flames sat inside the hull at ground level); lingering soot alpha 0.32, x1.3;
  - capture: `video` works only during demo playback. `sf_run.py` now records a demo per `video` shot and replays it
    in a second launch (`demo_editor 1`, per-FRAME pause polling through the 26 s cgame load - an ms `wait` is emptied
    by the one huge load frame - then `demo_seek 0`, `video`, play): 60 fps AVIs with no dropped frames (328 / 505
    frames). **Open: the replayed view is pure black** (the shot is filmed through a script Camera; the replay does not
    show it). `SF_PLAYONLY=1` re-runs only the playback pass. Hand to / compare with the motion agent's capture.
  - variants: `mk_smoke.py --jit N` (turned / nudged burst, detuned vorticity); render script
    `H:/hzm_work/smokefire/bl/p2var.sh` (4 bakes, ~1 h CPU, not run yet).
- **Round 1f QA** (`H:/hzm_work/smokefire/runs/p2f/peekAB.jpg`, 100 ms stills): the beige wash is gone (bright core,
  then dust, then soot) and a killed tank now burns on its hull under the column. NOT shippable yet: the fireball is a
  perfectly round flat yellow disc (the diamond fix over-rounded it; the shipped fx_1025 fireball's ragged shape reads
  better), the heavy shell's fireball is small, and three wrecks 300 u apart still read as one flame band across the
  road (each wreck's three flames are distinct; the test layout packs nine fires in a row). Fix order: drop the disc clip,
  use `--jit` variants instead (their turned burst breaks the grid diamond), larger heavy-shell card, retest one wreck
  and wrecks >= 600 u apart; then the EA fire through `FIRE`.
- **Round 2 HAND-OFF (2026-11-24 ~17:00, context low)**:
  - done: disc clip OFF by default (`p2_fireball.py --round` to re-enable); heavy shell card x1.33 (`l` fbs 2.0);
    `gen_p2_tiks.py sets()` picks a random variant per card from `cfx2_<fb|bb>[n]f/s` once they exist; scenes
    `scene_p2g.json` (m5l2b: 3 blasts, tank kill, one wreck, three wrecks 650 u apart) and `scene_p2t.json` (t2l4 snow,
    near the player start -40 -6482 288: grenade, shell, wreck), all player-POV + video; `sf_run.py` cam `"pov": true`
    puts the PLAYER at the camera spot with `viewangles` set by script (works: `runs/p2h/B/*_0000.jpg`).
  - **capture still black with the player POV** (`runs/p2h/B/*.avi`, 328 / 442 frames, every pixel 0) - so it is NOT the
    script camera: the `video` path itself returns black under gl2 (suspect: it reads the default framebuffer, gl2 draws
    to an FBO; or `demo_editor 1`'s render takes the capture). Next test: a `screenshotJPEG` during the same playback - a
    good still + a black AVI frame = the video readback. The motion agent may already have a working path: check PLAN /
    their notes first and use theirs.
  - variant renders: `H:/hzm_work/smokefire/bl/p2var_runner.py` (background, takes `heavy.lock` / `heavy2.lock`, 2
    renders per 30-min hold, 3-min gap, waits while the user's game runs - it was waiting at 16:55). Log
    `H:/hzm_work/smokefire/bl/p2var/done.log`. When "ALL DONE": `python tools/p2_fireball.py <p2var/hllball_v1> fb1 20
    --n 32 --px 512 --fgain 3.0` (fb2, bb1 / bb2 from hllbig at 16 fps likewise), `python tools/gen_p2_tiks.py`,
    `gen_fx_pak.py build --layer p1 --layer p2`, `fx_coverage.py check --phase p2 --with <p1_p2 pak>`, then capture
    `scene_p2g.json` / `scene_p2t.json` A B and QA (100 ms stills until the video path works).
  - **variants DONE (17:51)**: `fb1/fb2` (hllball --jit 1/2), `bb1/bb2` (hllbig) converted at `--fgain 2.2` (3.0 flattened
    the core to a uniform yellow cut-out), tiks regenerated (`model cfx2_fbf.spr cfx2_fb1f.spr cfx2_fb2f.spr`), staging pak
    rebuilt (849 members), both coverage gates 0 FAIL. Sheet `H:/hzm_work/smokefire/bl/p2var/variants_sheet.jpg`: three
    distinct silhouettes per set, no grid diamond. Not yet seen in game. Image budget: the six 32-frame sets are 384
    images - check `IMAGECAP` headroom (D10) before shipping, or drop to 24 frames per set.
  - single wreck on bare ground (`runs/p2h/B/p2h_B_02_wreck1_12000.jpg`): the three flames still read as one wide band
    at ground level; on a real tank they sit on the hull (traced). If still a band: drop flame3, flame2 at +-110 u.
  - not started: item 6 (map-placed artillery / mortar / flak / set-piece swaps - needs a per-map entity survey first).
  - wait for the EA fire (motion agent) before any final media; it drops in through `FIRE`.
- **Next**: (1) re-shoot 1c blasts, QA, then the user's first look; (2) more frames (64, `--step 1`) or engine frame
  blending for the fireball - 32 frames over 1.6 s steps visibly; (3) 2-3 fireball variants (one render seed each) so no
  two blasts match; (4) map-placed artillery / mortar / flak / set-piece swaps (P2-C round 2); (5) snow map (t2l4) shots.

### Phase 3 - modern smoke rendering (medium-risk engine) - ~5 days, only if Phase 1-2 look is approved and the user wants more
1. **Sprite-sheet atlas with frame crossfade** (high risk) - smooth slow smoke from 64 frames over 30 s without stepping;
   collapses the per-animated-sprite draw split and cuts `MAX_DRAWIMAGES` use to 1 per set. Costs a GENERICDEF bit (64 -> 128
   programs), a 2nd TMU, a gl1 `ifCvar` fallback stage; lint + glslang every variant.
2. **Per-corner sprite lighting** (med) - fire lights the underside of its own column; one owner (renderer) for lighting
   so cgame and renderer never double-light; ship cgame + gl2 together.
3. **Sort fix** (med-high) - one back-to-front order with batching only in equal-depth runs, so fire reads inside its smoke.
Deferred (high risk, not proposed now): 6-way lightmap smoke, raising `MAX_DLIGHTS`, GPU instancing, OIT.

### Phase 4 - disc missions: modern visuals on the original's events (section 6) - ~4 days, after the Phase 2 toolkit

### Order rationale
Phase 0 fixes things players already pay for (VRAM, tiks) but do not see. Phase 1 is one texture set reaching the whole
game. Phase 2 is the headline "dramatic" change. Phase 3 is the only part with medium risk, gated on the look.

---

## 5. A/B, presets and performance budget

**A/B (user rule: one key, 5-minute script, judged in motion, user signs off first).** Two tiers, honestly:
- **Live (one key, no reload)**: every renderer/cgame feature has its own cvar with 0 = byte-identical old behaviour,
  created with **flags 0 - never ARCHIVE or LATCH** (`r_softParticles` is ARCHIVE|LATCH and so is *not* a live precedent;
  an archived value beats a changed default for existing players - TRAPS T7, bug-1200 - so a knob meant to ship on must
  have its final value baked in as the code default): `cg_hzmSmokeGridLight`, `r_hzmSpriteSoftPer`, `r_hzmEmissive`,
  `r_hzmDlightPrio`, `coop_blastShake`, `cg_hzmFxRandStart`, later `r_ppHzDepth`, `r_hzmSpriteSort`, `r_hzmSpriteAtlas`.
  Texture-only changes (VSS/muzzle art, candles, smoke sets) A/B **live** through `r_hzmRemap` (the unused
  `re.RemapShader`). A dev bind flips the whole set (`fxab_old.cfg` / `fxab_new.cfg`, `bind F9 vstr coop_fxABnext`).
- **Content (one key + map restart)**: new art ships under **new names** (`cfx2_*`, `models/fx/coop2_*`); a console-only
  cgame remap `cg_hzmFxSet 0|1` routes the SFX-table effects (names are literals in `cg_specialfx.cpp:84-160`, loaded once
  per cgame init) back to the shipped files. Map-placed emitters come through `CS_MODELS`, which the cgame registers itself
  (`cg_main.c:468`), but the listen-server shared handle (`CG_ModelHandleShared`, bug-10543) makes a client substitution
  unsafe - so they switch with the pak present/absent and the test script does both boots. Do not call that tier live.
- Each test script: fixed camera spots (harness `fx_ingame.py` / `mkscenes.py` reuse), day + night + snow map (m5l2b,
  m6l2b, t2l4), same time stamps old vs new, GIF per family, 5 minutes total for the user in game.

**Quality presets**: fold into the **existing** Quality Preset row (`gen_menu_graphics.py` `PRESET_VALUES`;
`gate_presets` asserts High == DEFAULTS mirrored from `coop_defaults.cfg`, bug-3484) - no separate `coop_fxQuality` row.
Low = 256 sets, 1 full wreck, firelight 800u; High (default) = 512 sets, 3 full / 9 lo wrecks; Ultra = 5 full wrecks.
No "retail art" preset in the menu: map-placed emitters cannot switch live, and a setting is a promise. Nothing latched is
ever applied from a menu (DECISIONS: menu-triggered `vid_restart` crashes gl2); `cg_hzmFxSet` stays console-only.

**Budget (per frame, target: no change in the fx_1025 COST.md rows at 60 fps on the dev rig; must also hold on a
mid GPU - ask the user for a test machine or use `r_customwidth` 2560 as a fill-rate stand-in):**
| item | budget |
|---|---|
| live tempmodels in a heavy barrage (t2l4) | <= 1,500 of 4,000 (fx_1025 barrage: 401) |
| live sprites | <= 3,000 of 8,192 |
| dlights from fx | <= 12 of 32 at any time (priority keeps blasts) |
| full-screen smoke overdraw | cap: 3 wreck columns, soft-distance, `alphaGen distFade` near the camera |
| fx VRAM | high <= 150 MB, low <= 60 MB (512 px 64 fr DXT5 ~ 22 MB per set incl. mips) |
| first-use hitch | 0 visible: precache spawns for every new tik on mod-only maps |
| images | `MAX_DRAWIMAGES` headroom >= 500 on the heaviest map (`IMAGECAP` probe) |
| perf maps | t2l4 (snow barrage), e3l4 (candles), m4l2 (sparks), **m3l1b** (open worst case: 19 fps at 1440p, bug-3477 - measured as a guard even though Omaha art is excluded) |

**Testing discipline** (user prefs): one heavy job at a time (Blender renders `-t 4`, at most two at once; no render during
a harness run); test clients on the secondary 1920x1080 screen, muted; GIFs sent as soon as made; release README media are
in-game captures; public servers block deploys - schedule the release window.

---

## 6. Disc missions (Frontline, Euro Assault) - modern visuals on the original's events

**User decision 2026-11-24 ("Yes modern") - an approved EXCEPTION to disc fidelity-first, for smoke and fire only.**
Sealed Orders (`coop_fl_1_1`), Anchor & Anvil (`coop_fl_1_3`) and Their Dying Breath (`coop_ea_1_11`) get the SAME modern
(Hell Let Loose-style) smoke, fire and explosion visuals as the base games. Everything else in those missions stays
fidelity-first, and this exception is recorded as one row in each mission's FIDELITY list (not one row per effect).

| keep from the original (decoded, per effect) | swap for ours |
|---|---|
| placement: where a fire burns, which objects smoke, where a blast or the jeep mine goes off | the sprites, flipbooks, shaders and emitter look |
| trigger and timing: the script / event that starts it, its delay, its emit duration | the particle motion, colour and lighting (our modern look) |
| roughly its scale (footprint, column height) and duration (how long it burns / hangs) | flash dlights, firelight, scorch, shake per the base-game rules (section 3) |

**Assets:** nothing from the disc ships. The modern art is our own work (Blender / procedural renders, CC0-compatible,
section 7). The disc's own sprites stay only in the player's converted pak, used by the "old" side of the A/B.

**Hotfix in flight (not ours):** the Sealed Orders agent is hotfixing the current over-dense disc smoke (jeep mine, crate
breaks) back to the original's density now. This modern pass REPLACES those visuals later; it must take its scale and
duration targets from the hotfixed (original-density) numbers, not from the over-dense ones.

### 6a. How: a mapping layer in the converters, not new placements
Both converters already decode every effect to an event + a placement + numbers. The modern pass maps each decoded
effect to a class of our toolkit and emits a tik that uses OUR art with the ORIGINAL's footprint and timing:

| decoded effect class (by blend, colour, size, life, rate) | our modern tik family (base-game toolkit, sections 3-4) |
|---|---|
| additive warm, persistent | map fire `coop2_fire_s/m/l` (flame flipbook, embers, smoke column, firelight) scaled to the original footprint |
| additive burst, short life | blast `coop2_blast_s/m/l/xl` by the original's radius; flash dlight; scorch only where the original left a mark |
| alpha dark, rising, persistent | smoke column `coop2_smokecol` (lingering, wind-drifted) at the original's height and duration |
| alpha light / grey, burst | dust / debris puff `coop2_dust` (crate breaks, impacts) |
| alpha light, ground-hugging | mist / steam `coop2_mist` (EA creek mist keeps its own mist pass, `eafx.mist_key`, untouched) |
| sparks, embers | `coop2_sparks` |
| anything the classifier cannot place | stays on the disc's own conversion and is listed (never guessed silently) |

- **Frontline:** `docs/tools/frontline/flpfx.py` decodes kind-9 records (placed: .bpd section 3; by-type templates: section 4,
  incl. the scripts' CREATEPARTICLESYSTEMBYTYPE blasts, `fl_levels.json pfx_bytype`). Add `flpfx.modern(f)` -> class +
  scale/duration, emitted as a second tik per system (`fl_<level>_m_<id>.tik`) next to the disc one. The mission script
  already switches on `coop_flDiscFx` (`maps/coop_fl_1_1.scr:74`, `level.fl_fxDisc`): extend it to three states -
  **2 = modern (default after sign-off)**, 1 = the disc's own systems (today), 0 = the old stock stand-ins.
- **Euro Assault:** `docs/tools/ea/eafx.py` builds one tik per effects package (Action_CreateParticle, EffectsPackage
  placements). Same mapping at package level; new cvar **`coop_eaDiscFx`** (2 modern / 1 disc / 0 stock; there is no EA
  equivalent today - `coop_eaProjFx` is the projectile effect only) read by `maps/coop_ea_1_11.scr` where packages spawn.
- **Footprint match:** scale = original emit-box extent and peak particle size; duration = original emit duration +
  particle life; delay = the original's script timing, untouched. A converter self-check lists every effect with its
  original vs modern footprint and fails on a >1.5x size or duration mismatch (the over-dense-smoke class).
- **Converter rules:** bump `HZMCONV_VERSION` (`conv_guard`); re-convert the user's own disc paks on the live install
  only with their OK; `cg_effectdetail` stays ignored for converted maps (bug-eap-fxleafcull) for the disc side, but the
  modern side follows the base-game quality presets.
- **Display chain:** the disc missions keep the neutral display chain the user approved (no mod post-processing) unless
  the user says otherwise; the modern effects carry their own light (dlights, firelight, emissive) rather than relying on
  bloom / haze. Heat shimmer and camera shake are base-game features - offer them here as their own A/B, default off.

### 6b. A/B and proof
- One key per mission family: `coop_flDiscFx 2|1` and `coop_eaDiscFx 2|1` (latched per map start; a bind + map restart, the
  honest "content" tier of section 5). The 5-minute test per mission walks the decoded effect list in order (jeep mine,
  crate breaks, burning car and smoke column, street flames, bombed house for Sealed Orders; the U-4902 sinking and the
  barrels for Anchor & Anvil; the village fires, blasts and distant fires for Dying Breath).
- Proof: same moment, three columns - xemu reference (`H:\hzm_work\ref_xemu`), disc conversion (1), modern (2) - so the
  user judges "same place, same time, same size, modern look". The user signs off per mission.
- Order: after the base-game Phase 2 toolkit exists (the modern art is shared), so this is Phase 4.

---

## 6b. Living fire & smoke (user 2026-11-24: "Fires also usually spread, and so does smoke") - DESIGN (vetted), prototype next

Goal: a fire grows over its first seconds, then spreads to nearby flammable things; smoke grows, drifts downwind, pools
low, fills rooms slowly and thins. gl2 only (user: no gl1 work). Everything behind server settings, default visual-only
until the route checks below pass. **Script-only on the server side: no new engine command** (vetting, below).

### Fire spread (server, `coop_mod/firespread.scr`, one thread per map)
- **Sources** (registered, never discovered by polling): burning wrecks (`fxwreck.scr::wreck` registers its origin),
  blast fires (a script hook on the HE / bazooka / shell explosion path - only when the blast lands on flammable
  ground), burning / fuel barrels when they explode, map-placed fire emitters (`emitters/fire*`, `tehao_*fire*`,
  `firegood`, `inferno`) listed once at map start. No flamethrower exists in any pak (inventory), so none.
- **Material test - the existing `traced` script command** (scriptthread.cpp:2187, impl :7556; already used by
  `aircraft.scr:903`, `aimaneuver.scr:227`) returns `surfaceFlags` / `shaderNum` / `contents`; populated for brushes,
  patches and LOD terrain (cm_trace.c:482/502/678/758). Use mask 1 (world solid; the default mask hits bodies), test bits
  with `&`. Flammable = SURF_WOOD / GRASS / FOLIAGE / PAPER / CARPET; flags 0 (texture with no shader entry) = NOT
  flammable; water contents = not. Retail typing is loose (scan of the retail shader scripts: wood 303, grass 72,
  foliage 38, paper 32; much real grass is typed dirt / gravel / sand, `thatchroof_*` is typed grass, `common/woodclip`
  / `grassclip` are invisible clip brushes), so surface bits are a first filter and a **per-map allow table** (fuel
  zones: origin + radius + class) is the authority for the prototype maps. Props: hay / crates are mostly static BSP
  models, not entities - they come from the per-map zone table, not a targetname scan.
- **Spread step** (every 2 s per fire, deterministic from a per-map seed): a fire older than its grow time (6-10 s) tries
  3 candidate points on a ring 96-220 u away, biased downwind; each is traced down to the ground and accepted only if
  flammable, line-of-sight from the parent (no spreading through walls), not under water / snow, and outside every
  no-fire volume. A secondary fire starts small (`coop_fire_s`), grows to m/l by fuel class (grass 20 s, wood 60 s,
  hay / fuel 45 s with a flare-up), then burns out (embers + smoke tail). It may spread once it is grown.
- **Caps (performance and gameplay):** 10 active spreading fires per map (`coop_fireSpreadMax`), 3 children per parent,
  a global 1 new fire / 1.5 s, the fxwreck LOD ranking reused for which fires get light + full emitters (the rest go
  "lo"); a burnt patch never reignites (a 128 u grid of burnt cells). Fire models stay **silent** (bug-2313).
- **No-fire volumes:** fixed spawn points (`spawnlocations.scr`, 512 u) AND live respawn origins
  (`flags["coop_respawnOrigin"]`) and downed players; no new fire within 384 u of any player at ignition (spawns never in
  view); objective entities and required-route corridors (per-map list from the maptest patrol routes + objective
  markers); ladders and doorways.
- **Never spreads on:** Omaha (m3l1a - user rule: the beach stays as is); MP / Push arenas (gate on `coop_mpRun`, not
  inCoopMode - bug-2968; bots bake hurt zones only at navmesh build, bug-2926, so they cannot see dynamic fires); disc
  missions unless `coop_fireSpreadDisc 1` - and that gate also blocks the explosion hook and the emitter scan there
  (the original's events stay as decoded), done in script because a tik cannot read a server cvar.

### Gameplay (behind `coop_fireSpread 0 / 1 visual / 2 visual + damage`, server cvar, default 1 until checked)
- **Damage: the Dying Breath polling recipe, not a trigger_hurt** (`coop_ea_1_11.scr:957-993`: every 0.25 s,
  `damage ... MOD 21` = MOD_FIRE; players lose a % of max_health, AI a flat amount). A trigger_hurt is a fixed amount per
  touch - harmless to 750 hp players or lethal to 100 hp AI - and costs an entity. One poll thread for all fires (not per
  fire). Skip dead, downed (`coop_dbno_active`), `nodamage` / godmode players.
- **AI avoidance: `level badplace <name> <origin> <radius>` with NO team argument** (level.cpp:612; the team argument is
  broken: "allies" = mask 3 = both teams, "axis" = mask 4 = neither, "both" is a script error; omitted = both). Every
  badplace gets a duration and is re-added under the same name while the fire lives (same-name replace), so a crashed
  thread cannot leave a permanent no-go. Escorts, scripted-sequence actors, MG-nest gunners and squad followers get
  `ignorebadplaces 1`. Cost: each add / remove / expiry rescans every path node and re-paths every pathing actor
  (navigate.cpp:1187, actor.cpp:10562) - profile it; never used by the mod before (risk medium-high). Fallback if it
  storms: badplaces only for grown fires, refreshed every 10 s.
- **Route safety:** the default flips to 2 only after the maptest harness walks every required route of the campaign
  maps and both disc missions with spread forced on, including AI escorts, and reports no blocked objective / stuck
  escort (`^~^~^ FIRESPREAD blocked`).

### Smoke spread (gl2 volumes, sprite fallback approximate)
- Each fire feeds smoke by size: small fires sprite puffs only; grown fires a volumetric **bank** (kind 1) that thickens
  and drifts downwind; the biggest (a wreck, a burning building) a **column** (kind 0) whose top leans and spreads at
  altitude. Volumetric caps are the renderer's (4 banks + 4 columns per view), ranked by size / distance.
- **Wind:** one per-map wind vector (worldspawn key if present, else a per-map default table, else calm) in ONE free
  configstring (29-31 are free; 28 is lightning; "v1 x y"), read by cgame into the sprite wind and the volume pass. The
  configstring wins over the `vss_wind_x/y` cvars and tik `wind` while set (the server cannot set client cvars - only
  `coop_*` writes are accepted, bug-3080). This is the only engine (cgame) change in 6b - volumetric agent.
- **Pooling / indoors** (volumetric agent): a bank sampled against the ground trace sinks into low ground; a source
  under a roof (trace up hits within 300 u) grows slower, lives 2x longer and does not drift (fills the room).
- **Thinning:** every source fades its density over its last 30 % of life; banks merge when they overlap.

### Networking and budgets
- A fire is ONE server entity (script_model with the fire tik; emitters client-side) + one badplace; damage is one
  shared poll thread; smoke volumes are client tempmodel markers from that tik - nothing per particle crosses the wire.
  10 fires = ~10 entities + 10 badplaces. Spread decisions are server-only; clients just see entities appear.
- Sprite budget: a grown fire ~15 live sprites; 10 fires ~150 - against what is LEFT of the shared `cg_max_tempmodels`
  4000 on busy maps (bug-2303: smoke "dying down" when it ran out), not against the whole pool.
- Script safety: no new script command, so no game.dll / public-server mismatch (an unknown command fails the WHOLE
  file - scriptcompiler.cpp:1121); firespread lives in its own file, called once from main.

### Proof (gl2 only): hero stills + GIFs, before / after, same camera: a fire spreading through a hay / crate yard, smoke
filling a street and a building, a wreck column leaning in wind; a route walk report.

### Prototype status (2026-11-24) - staged, NOT in the mod tree
- `proto/coop_mod/firespread.scr` + `tools/fs_testpak.py` (test pak with the main.scr / fxwreck.scr hooks applied in
  memory) + `tools/fs_fuelscan.py` (flammable-area census of every retail BSP) + `pak_p1` `coop_fs_smoke.tik` /
  `coop_fx_p1_fire.shader` (bank marker `hzm_volsmoke_fs`). Scenes `scene_fs1..3.json`; media `H:\hzm_work\smokefire\media\fs3\`.
- **Works:** `traced` surface bits classify terrain grass (m3l3 field: 7x7 probe all grass), spread / grow / burn-out /
  caps / burnt grid / downwind bias run (m3l3: 15 fires from one ignition, then out; m5l2b hay zone: ~30 over 90 s),
  badplace add/remove and the damage poll ran with no script error.
- **Found:** (1) retail typing is loose as vetted - the m5l2b road / bridge strip reads WOOD, so fire walks along the road:
  per-map firebreak zones (class 0) are required, surface bits alone are not enough. (2) The smoke reads wrong: the
  fire tiks' own sprite smoke balls into a round black mass, and the `hzm_volsmoke_fs` bank sits on the ground as a
  cream, lumpy layer lit by the fire light (same erosion look as the Nebel / RDG-1 banks) - needs the volumetric pass
  (dark albedo, rise + downwind drift, softer erosion), or a leaning column for large fires instead of a bank.
  (3) Records are not reused (64 per map hard cap). (4) Camera framing on m3l3 failed (harness), m5l2b street works.
- **Round 2 (volsmoke-eng `7883211a`: game.dll + cgame + gl2 ship together):**
  - Smoke: `hzm_volsmoke_fs` is kind 3 fire smoke `3 150 650 0.03 45 10`, tik colour `0.16 0.15 0.14` (the volumetric
    agent's tested values). The large stage spawns `coop_fs_fire_l.tik` = `coop_fire_l` with its sprite puff on
    `cfx_puff_alt` (`qer_hzmVolSmokeAlt`), so the puff hides where the volume runs; map and cinematic `coop_fire_l` users
    keep theirs. A roof within 320 u spawns `coop_fs_smoke_in.tik` (life 120 s instead of 60 s; the engine fills rooms
    twice as slowly). fs4: a dark plume leaning with `coop_wind`, no cream layer.
  - Wind: `fs_wind` sets `coop_wind "x y"` on every map (gentle countryside table, else `""` = calm), before the
    blocked check, so rain and sprites get it even where fire may not spread.
  - Material: SURF_NODRAW hits (woodclip / foliageclip / nodraw clip brushes) and faces that ALSO carry a non-fuel type
    (q3map merges a brush's types: stone walls read rock + wood) are not fuel. Firebreaks: per-map BSP shader index
    (`level.coop_fsNoShader[n]`; `traced` shaderNum = the BSP shader lump index) plus zone class 0. m5l2b:
    bridgeplank (27) + the north bridge zone. fs5: the road bridge no longer burns.
  - Slots: burnt-out records are reused; `coop_fireSpreadTotal` (120) caps the fires ever started per map.
  - The m3l3 "camera" failures were the SPOTS: the grass cells were decorative terrain beyond the boundary wall, drawn in
    fog. Pick test spots and fuel zones near `info_pathnode`s. `sf_run.py` cameras gained `abs` (world z, for interiors)
    and `auto` (turn / pull in until the line to the subject is clear).
  - Indoor: fs10 (m3l3 wood deck under a roof) shows dark smoke building under the ceiling. Horizontal bright streaks
    where the flames meet the floor come from the test renderer lacking the smokefire-eng soft particles; the merged
    renderer has them.
- **Round 3:**
  - **Merged engine test:** scratch worktree `H:\hzm_work\sfvs-merge` (branch `sfvs-merge-scratch` = volsmoke-eng
    `7883211a` + smokefire-eng `cdb5ef37`, clean merge), build `H:\hzm_work\sfvs_build` (cgame, game, gl2). fs14 (the
    same m3l3 deck, camera 420 u back): no floor streaks and no torn edges; the dark plume collects under the church
    roof. The fs10 artefacts were the missing soft-particle merge plus a camera only 68 u away, inside the plume.
  - **Burning soldiers hand-off** (`burning.scr`, BURNING.md; that file is unchanged). Its `burn_poll` reads this
    registry (`level.coop_fsN / State / Stage / Org`, names now frozen) and ignites Germans standing in m / l fires.
    `fs_damage` skips German AI only while `level.coop_burnOn == 2`: the living burn is the one damage source and its
    death is MOD_ON_FIRE. Mode 1 (corpses only) never lights a living man, so there firespread keeps damaging them;
    a hand-off at "non-zero" would make Germans fireproof in mode 1.
  - **Medium stage:** `coop_fs_fire_m.tik` (Alt-marked puff) + `coop_fs_smoke_m.tik` (`hzm_volsmoke_fs_m`,
    `3 90 380 0.025 35 8`, 30 s). fs15: the round black puff is gone; small plumes lean from the medium fires.
  - **Flames:** `tools/gen_fs_fire.py` derives `coop_fs_fire_m/l(_nl).tik` from the Phase 0 tiks:
    - flame alpha x0.5 with tint `1.0 0.72 0.48`, firelight x0.6;
    - `_nl` copies with no light; at most 3 lit fires at once;
    - a screen-style flame blend was tried and REJECTED (fs19: cyan sheets as flames fade).
    The fs9 / fs17 white-out is fires spreading to within ~100 u of the camera, filling the view with additive
    sprites. In play no fire starts within 384 u of a player. fs20 reshot it with the player parked at the camera:
    35 spreads were refused near him, the flames stay orange and the wall is lit but not blown out.
  - **Wind:** `proto/coop_mod/wind.scr::init`, threaded from main.scr on every map (test pak hook). It sets
    `coop_wind` plus `level.coop_windYaw`; firespread only reads the yaw. fs14 shows `WIND m3l3 ... 18 15` and
    cgame's `HZMWIND 18.0 15.0`.
  - **Harness:**
    - The auto camera now takes the clearest of 12 yaws (traced fraction).
    - `tele` parks the player 48 u behind the camera, so snapshots follow the camera's area and the 384 u
      player rule holds at the camera.
  - **t1l2 town hall: NOT captured.** fs13, fs16, fs18 and fs21 all show the same frozen view, whatever the
    camera or teleport. Neither the script camera nor a player move reaches the client on t1l2 under this harness;
    the fires did ignite (log). The indoor fill capture is fs14 instead: an m3l3 church interior, camera 420 u
    back.
- **Round 4 (coordinator QA of fs14: church drowned in light, flames a white-hot slab):**
  - `firelight r g b RADIUS flicker`: arg 4 is the RADIUS and arg 5 the flicker (`cg_commands.cpp` FireLight). Round 3
    had scaled the flicker, not the light. Phase 0 radii were 545 u (m) / 798 u (l) at full colour, and fs14 also ran
    on a pak from before the light cap. Now: colour x0.55, radius m 240 / l 320 outdoors and 180 / 260 indoors, at
    most 3 lit fires (2 when the new one is indoors).
  - Indoor flames (`*_in`, a roof within 320 u, decided once per fire): alpha x0.32, scale x0.72, spawn rate x0.6.
    `tools/gen_fs_fire.py` now writes 8 tiks (m / l x outdoor / indoor x lit / unlit).
  - fs22 church: the room stays readable, corners dark, the walls warm only near the fires, and the dark plume
    visible under the roof. Where 4-5 fires overlap the flames still merge into one orange band (no longer white).
  - Burning hand-off, `coop_burn 2` (now the default):
    - fs22 put the fire at a manned MG gunner. `burning.scr` refused him every poll while firespread skipped him,
      so he stood in the fire unharmed. Fixed: firespread skips only a man whose `flags["coop_burning"]` is set;
      anyone burning.scr refuses keeps taking fire damage.
    - fs23, a rifleman: `BURN ignite ent 825 fire` 3 s after the fire started, `BURN end ent 825 dead` 3 s later.
- **Round 5 (indoor spacing, coordinator):**
  - Under a roof, a child lands 200-300 u from its parent (outdoors 96-220 u, unchanged). It is refused if any live
    fire is within 200 u, or 4 fires already burn under a roof.
  - "Under a roof" is now `fs_roofed`: non-sky world geometry within 2048 u straight up. The 320 u test missed the
    tall church nave (fs24: pews 70 u apart, none flagged indoor, still one band). It also picks the indoor flames,
    the light cap and the long-life plume.
  - fs25, same camera: 5 separate fires along the pews with visible tongues, the room readable.
- **Round 6 (roof test verified, indoor plume):**
  - `fs_roofed` now steps up through invisible (SURF_NODRAW) faces, up to 3 layers, and decides on what lies above.
    Playerclip is not CONTENTS_SOLID, so the mask-1 trace never hits it.
  - `tools/fs_roofscan.py` (offline, BSP brushes vs every pathnode, 22 maps): invisible first hits are mostly
    caulked roof undersides. Real clip ceilings over open ground exist, e.g. m4l3 has 31 nodes under paperclip
    107 u up with sky above.
  - In game (proberoof, 7 points at 128 u): church `1111111`; m3l3 open field `0000000`; m5l2b street `0000000`;
    m4l3 under the paperclip ceiling `0000000` (the old test would have read it as a roof). Each fire's log line now
    carries `in 0/1`.
  - Indoor plume: the indoor marker colour is `0.30 0.29 0.27` (outdoor stays `0.16`). fs26: a grey plume rises
    and leans up to the church roof, readable against it.

- **Round 7 - ROUTE CHECK + ship prep (2026-12-01, fire round after v1.10.93; still staged, NOT in the mod tree):**
  - **Route rules added to firespread.scr:** allies (`team american`) never take fire damage; allies + scene actors
    (`officer.scr::coop_isProtectedActor`) get `ignorebadplaces 1` (`fs_shield`, before every badplace and from the damage
    poll while badplaces live) - an escort / squad follower can never stall behind a fire; every door, ladder and use
    trigger is a no-fire volume (`fs_routeKind` on the start-up entity walk, radius 96 + half the entity size, 160-400 u;
    class names seen in game: Door / RotatingDoor / SlidingDoor / ScriptDoor / FuncLadder / TriggerUse / TriggerUseOnce);
    `blocked` lines now carry the reason (`player` / `spawn` / `respawn` / `nofire:door|ladder|use`); a god-mode / test
    health (> 5000) burns like 750; fs_add refuses a NIL origin and the manager drops a record without one (smoke2 m3l3:
    a NIL ground hit became fire 9 / 10 with no origin -> ~4000 script errors a minute in fs_in and burning.scr's burn_in,
    the shared `level.coop_fsHit` read by two threads); the route seeder takes one seed per frame.
  - **Route check harness:** `tools/fs_route_run.py <tag>` = the maptest Phase 2 patrol (coop_maptest 2) on a private
    client (G:/mohaa-fsroute, GOG v1.10.93 paks as basepath + `fs_testpak.py` with FS_BASEPAK = the deployed code pak and
    FS_OBSERVE=1 (OBSERVE dwell from coop_maptest_observe, 100 s), engine = the shipped v1.10.94 build H:/hzm_work/rel93-eng),
    coop_fireSpread 2 forced, `coop_fireSpreadTest 1` (dev: keeps fires seeded on the flammable ground nearest each map's
    pathnode route points - maptest_waypoints.scr::getWaypoints, else the actors' origins - one per frame, every 10 s, still
    refused near players / spawns / route volumes). One launch per map (the patrol's own `stuffsrv map` never fired from a
    listen client, smoke1), chunks of 3 maps per screen_slot hold. `--disc --dwell 180` + FS_EXTRA = the disc missions
    (no patrol, player at spawn). Report: `tools/fs_route_report.py <tag>` -> H:/hzm_work/smokefire/runs/<tag>/REPORT.md.
  - **Install step:** `tools/fs_install.py check|apply` copies the 3 scripts into coop_mod/, adds the main.scr / fxwreck.scr
    hooks in the working tree and the cvar seeds to coop_defaults.cfg (FS_DEFAULT_MODE). Run ONLY when no release build is
    packing the mod tree (v1.10.94's was running 2026-11-30 / 12-01). Engine check vs the shipped v1.10.94 build: game.dll
    has `traced`, `badplace`, `removebadplace`, `getentbyentnum`, `ignorebadplaces`, `coop_wind` / HZMWIND; the coop_fs_*
    tiks and char decals already ship in zzzzzzzzzzzzz_coop_fx.pk3 (v1.10.93). Nothing new is needed from players.
  - **Phase 2 replica adoption (gen_p2_tiks.py):** coop2_wreck.tik is now built on pak_fire's replica coop_wreck.tik (EA
    tankFire + building-fire body) + two smaller replica hull flames (+88 / -92 u along the hull) + the volumetric column
    (P2_OLDWRECK=1 = the old cfx_flame wreck). The fire mask on the fireball cards was tried and REMOVED (a dark square
    card, see the capture QA below). Staging pak rebuilt (`gen_fx_pak.py build --layer p2`, 1118 members),
    fx_coverage p2 gate 0 FAIL. Capture scenes `tools/scene_p2r.json` (A shipped / B + p2), `scene_p2r3.json`.
  - **ROUTE CHECK RESULT (route1, 2026-12-01, mode 2 forced, 51 campaign maps - Omaha skipped by rule):** 1298 fires
    ignited (1000 by spread) on 38 maps; 13 maps have no typed fuel near their routes (m1l2b, m1l3a-c, m6l1a/b,
    m6l3b-d, t1l2 partly, t2l2, t2l3, t3l1). **0 firespread / wind / burning.scr script errors on every map.** 202 spreads
    refused with a reason: door 98, use trigger 80, ladder 24, player 36, respawn 14 - the route volumes did their job;
    no fire ever started inside one. 490 friendly / scripted actors shielded (ignorebadplaces). Patrol advanced on all
    but m4l1 / t1l2 / t1l3 (CRASH, below) and e3l1 (patrol stalled at a waypoint, harness, no fire there).
    **CRASH: mode 2's engine badplace.** openmohaa.exe 0xC0000005 on t1l2 every run (3/3) 55-60 s after the first fires
    reached stage m; m4l1 and t1l3 once each (not reproduced on a rerun). Bisect on t1l2: r_hzmVolSmoke 0 still crashes,
    coop_fireChar 0 still crashes, **mode 1: no crash; mode 2 without badplaces: no crash** -> the badplace. Suspect a
    stale `m_iBadPlaceIndex` in Actor::Begin_BadPlace after removebadplace shifts the list (bug-11952). Badplaces are now
    behind `coop_fireSpreadAvoid 1` (default 0).
    **Disc missions** (disc1, coop_fireSpreadDisc 1 forced, player at spawn, 180 s, seeds on actor origins): FL 1_1,
    FL 1_3, EA 1_11 - 0 errors, and no fire can start at all: the converted shaders carry no surface type (nofuel on
    every seed). The disc gate stays (default 0) anyway.
    **Decision:** ship `coop_fireSpread 1` (visual). Mode 2 did not pass (the badplace crash); damage alone passed the
    t1l2 retest but not a full route run, so it stays a host option. Logs: H:/hzm_work/smokefire/runs/route1 (REPORT.md),
    crashA-F, disc1.
  - **Films (QA'd):** `H:/hzm_work/smokefire/runs/fsship1/S/fsship1_S.mp4` (m5l2b verge, 32 s @60) and
    `.../fsship2/S/fsship2_S.mp4` (m3l3 field, 34 s @60) + still sheets `.../S/sheet.jpg`: grass burns in low bands,
    spreads downwind, stays off the road, burns out leaving darker ground. QA notes: the medium-fire smoke plumes
    (coop_fs_smoke_m) read as narrow dark pillars on the m3l3 fog - a look item, not a blocker; the playback stops
    ~33 s in (sf_demo_video ends on its size check), first frames show the HUD.
  - **Phase 2 capture + QA (p2r / p2r3, m5l2b, 60 fps demo playback, A = shipped v1.10.93 set, B = + p2; engine v1.10.94):**
    **NOT switched on - nothing passes yet.** (1) The fire mask on the fireball cards drew a dark translucent SQUARE the size
    of the card for its whole life (`runs/p2r/qa/AB_03_heavyshell.jpg`) - removed (gen_p2_tiks: P2_FIREMASK=1 to retry);
    without it no box (`runs/p2r3/B/AB_heavyshell.jpg`). (2) B's heavy-shell fireball is smaller and less fiery than the
    shipped fx_1025 one and its first frame is a hollow RING; the dust skirt / dirt geyser after it read well. (3) Bazooka B
    (`runs/p2r3/B/B_bazooka.jpg`): dark dirt-clod specks draw OVER the fireball. (4) tankkill / wreck shots: no tank at the
    scene's spot and the 6 s clips end before the replica wreck builds - re-stage with a real vehicle + longer clips. Harness:
    the first two demo replays of a launch come out black (pad shots, scene_p2r3). Next: clods after the fireball (delay
    0.15 s) or behind it, fill the ring frame (first 2 frames of the fb/bb sets), fireball scale up toward the shipped size,
    then re-QA against A.
    **Survey of map-placed blasts** (script references, maps/ global/ coop_mod/): fx_truck_explosion (truckThink, Artillery,
    aaguns, bikegags), explosion_tank (thinktank, Crab, JailBreak, coop_ea_1_11), fx_tank_explosion / fx_explosion (m1l3b,
    Conquest, disc missions), explosion_bombwall (m3l1b, M3L3, coop_fl_1_1), explosion_mine (m1l1, scene5, Crab),
    fx_mortar_dirt / water (coopified, JailBreak; m3l1 precache = Omaha, excluded), explosion_conflagration (m6l3c, m6l3e,
    subsink, finale_m2l3_cine), nebel_snowexplosion (m6l2a, coop_ea_1_11), fx_explosion_tank (m2l2b, m6l2a). The p2 hooks
    reach the vehicle deaths only; artillery / mortar / set-piece tiks would need their own coop2 forms - after the blast
    look passes.
  - **Burning screams:** `H:/hzm_work/burning/screams_src/` does not exist - the Freesound files (BURNING.md "Screams:
    blocked on a download") still need the user's download; the temporary retail chain stays.

## 6c. Fire-smooth: every fire on the European Assault recipe (2026-11-24) - layer `pak_fire`, engine `smokefire-eng` 2c865095 .. 898c3028

User: our fire "resets and repeats ... every frame you can tell"; "the euro assault fire should be the standard for all
fires"; "the fires on the buildings are top tier"; "if we cant use it exactly you need to perfect it".

**Why ours read choppy (diagnosed):** (1) `cfx_flame` = 26 frames at 30 fps hard-switched, ONE big upright sprite per
flame (7.5/s, life 1.07 s); each sprite wraps its loop mid-life (0.87 s loop) and every flame is born on frame 1, so
the same shape sequence repeats in plain sight; (2) `cfx_puff` smoke = 16 frames at **5 fps** with no blend - each
step is visible; (3) no roll or spin anywhere; (4) few, large particles, so every birth / death is an event; (5) the
flame frames have a flat, hard-cut base (the floor streaks).
**What EA does (decoded from the converted 1_11 packages, numbers in `eafire/ea_1_11_fire_decoded.json`):** many
small additive particles (20-60 flames/s, life 0.5-2.3 s) overlapping; a 16-frame 32 px flame loop at 26-52 fps; a
random start roll (about +-28 deg) and a slow spin (+-13 deg/s); shrink over life (scalerate -0.3..-1.2); a fade-in over
the first ~20 % and out over the last ~20 %; colour over life yellow-white -> deep orange (`convfx`); single soft
smoke puffs (no flipbook) rolled +-90 deg, spun, 7-11 s life; a soft radial glow. The flame texture's colour is a
function of its alpha (thin = black, mid = deep red-orange, dense = yellow-white). **tankFire reads as authored
Y-up** (acceleration 50 along Y): the converted map places it at pitch 0, so there its flames may lean sideways - for
the converter owner to check against ref_xemu tank_fire.png (not changed here; SmallFire_03 is NOT, eaf4).
**The biggest gap is not the texture (it2):** EA's own system and disc texture, drawn by OUR engine as a flat ground
fire, looks like ours - a broad soft mass - while xemu shows tall thin tongues clinging to the beams. The look comes from
(a) placement along the burning edge (roll / line emit boxes), (b) tall quads, (c) gaps between tongues. Round 5 uses
the tall cut and lower alpha; a line-emitter variant for building fires is the next step.

**Built:**
- Engine (smokefire-eng 2c865095, client only, no protocol/API/uniform-table change; merges clean with volsmoke-eng):
  gl2 sprite flipbook cross-fade (`r_hzmFlipBlend` 1), random start frame for LOOPING sprite flipbooks hashed from the
  particle's birth time (`r_hzmFlipRandPhase` 1, never animMapOnce), sub-ms start jitter in cgame, `convfx` accepted
  on every map (`cg_hzmConvFxAll` 1). The cross-fade helps every existing flipbook too (5 fps smoke, Phase 2 sets).
- Textures (ours, procedural, `tools/gen_eafire_tex.py`; EA's are only measured locally): 32-frame flame loop (EA's
  16-frame loop played at 2x - half the change per step) + wide / tall cuts, radial glow, 3 cauliflower puffs + a wisp.
  Fitted to EA's statistics (coverage, alpha percentiles, row / column profiles, frame-to-frame change).
- Tiks (`tools/gen_eafire_tiks.py` -> `docs/tools/assets/fx/pak_fire`, ONE shared fire system): EA blocks verbatim,
  only the sprite swapped (spritescale keeps EA's world size). coop_fire_s/m (SmallFire_03 x1 / x1.6), coop_fire_l
  (StrawRoofFireA = the building fire), coop_wreck(_lo) (tankFire + building-fire body), all 8 firespread copies
  (replaces gen_fs_fire.py output: same light / indoor / unlit / *_alt smoke rules), the 10 fx_1025 map fires (by flame
  scale), 6 smoke-only tiks (counts / sizes unchanged, puffs rolled + spun + EA alpha curve), the burning man's torso /
  limb (burn_p0_pak.py ships them when present).
- Harness: `sf_demo_video.py` (the engine's `video` only works in demo playback: sf_run records a demo via a variant
  `record` set, this plays it back at a fixed 60 fps frame time - no dropped frames), `sf_sbs.py` (side-by-side),
  `fire_motion_stats.py` (energy, flicker, step = frame jump vs neighbours, pops, rise, size wobble).
  **Working, not black (eaf2 / eaf3, 2026-11-24, smokefire_build gl2 + cgame, exe/game from eng-hotfix13661):**
  `SF_CLIENT=G:\mohaa-sffire SF_PORT=12991 python sf_run.py <tag> <map> <scene> <V>` with the variant set
  `record <tag>_<V>`, then `python sf_demo_video.py <tag> <scene> <V>` -> runs/<tag>/<V>/<tag>_<V>.mp4 (1280x720,
  60 fps, 3511 frames for a 58 s demo; frames checked by eye). The tool sets `cl_aviMotionJpeg 1`, starts `demo`, waits
  200 ms, then `video` (bug-11673's black AVIs: compare against this order and these cvars before touching the engine).
  Delete the .avi after the mp4 is written (~1.1 GB per minute).
- **Rounds (media `H:\hzm_work\smokefire\media\firesmooth\`, 60 fps; runs `H:\hzm_work\smokefire\runs\eaf1..7`; xemu
  reference `H:\hzm_work\smokefire\fireref\xrec_gable\video_01.mkv`, snapshot `ea_gable` + `rr:110 ru:90`, ~30 unique
  fps):** it1 day, round 1 (blob); it2/it3 night m6l2b (1430 -4300 -88, yaw 90); it3 tall cut + no white core;
  it4 flame scroll no longer aliases; it5 (final this session) 16 frames at EA's rate (cross-faded), campfire tik's own
  anim clips, medium fire / wreck sizes back up. **Demo playback re-reads the pak:** a video shows the pak in the client
  at PLAYBACK time, not at recording.
- **Objective check, fire_l vs EA's own system in our engine (fire_motion_stats.py, 7 s):** step (frame jump vs its
  neighbours; ~1 = smooth) OLD 1.33 / r1 1.70 / r4 1.57 / **r5 1.37** vs EA 1.28; size wobble (the visible
  pulse/reset) OLD 0.092 / **r5 0.021** vs EA 0.013; pops 0 everywhere; energy r5 1.06x EA. Still apart: flicker
  amplitude (ours 0.09 vs 0.17 - steadier), width 0.8x, and the pattern's rise (EA's own flame frames rise 1.25 px per
  frame, ours ~0.9 in the texture but it does not register at region scale).
- **Honest status (it5):** smooth in motion, no loop resets, no frame steps, tongues instead of a blob - but NOT yet
  indistinguishable from the xemu building fire: the original's flames are thin, crisp licks clinging to beams; ours
  are a sheet of softer tongues on open ground. Next, in order: (1) a building-fire variant that emits along a line /
  plane (EA StrawRoofFire D/C verbatim, entity roll = the roof or wall) and a test spot against a real wall / roof;
  (2) crisper, smaller tongues at distance (the tall cut stretches a 64 px frame - make native 32x64 frames);
  (3) re-check flicker amplitude; (4) the user's blind A/B. Burning man flames read faint at 280 u - review on
  burning.scr's own test (scene_burn_p1). The day test (it1) also showed additive fire washes out on bright maps.
- **Rounds 6-10 (2026-11-24/29) - like-for-like on the REAL gable** (`coop_ea_1_11`, the xemu reference's own A-frame:
  ea_fx 8/9/10 = RUS1_RoofFire_01 x3 on the rafters, pitch -33 / -35.5). Scenes `scene_eagable1..3.json` (camera yaw 75,
  dist 200, h -10, fov 70: the A with the beam-end flame to its right, as in xemu); runner `ab_round.sh <tag> <scene>
  <variants>` (one variant per launch: sf_run wipes the demos folder); numbers `fire_ab_stats.py` (tongue count / width /
  gap / fill / crisp / brightness / R/G, G/B + the motion stats, sizes relative to the fire's height); media
  `firesmooth/it6..it10_gable_xemu_vs_ours.mp4`, runs `eag1..eag7`, probes `eagp`, `eagp2`.
  - **Root cause of "columns, not tongues on the beams" (bug-11686):** a tagless originemitter's offsetalongaxis /
    randvelaxis IGNORE the entity's angles (identity tag_axis) - every converted EA fire's emit line stood world-vertical.
    Engine fix `convfx entityaxis` (smokefire-eng **cf3ad30d**, cgame only, merges clean with volsmoke-eng). With it,
    EA's own system draws on the rafters exactly as xemu does (eag4 EA vs EAX stills). **Converter hand-off:** eafx.py
    should emit `convfx entityaxis` in every placed fire package; the 1_11 `fire_tune` (size 2.5x, colour 1.6, alpha 1.5)
    was tuned against the vertical columns and needs re-checking after.
  - **Built:** `coop_fire_beam.tik` = RoofFire_01 verbatim (120 tall tongues/s, 0.8 s, 80 u line on the entity's up axis,
    entityaxis) on NATIVE tall frames `flamen00..31` (128x256): a real Mantaflow flame (`mk_flametongue.py`, Blender 5.1
    GPL tool, output ours, no third-party art) looped + cut by `gen_eafire_tex.py tongue` (alpha curve fitted to EA's
    16x32 sheet with `tonguefit`: coverage 0.208 vs 0.221, edge gradient 0.119 vs 0.120). Ramp moved to orange (all
    fire frames). `gen_eafire_tiks.py --ea-ab <dir> [size rate]` writes the TEST-only override tiks (never in pak_fire).
    Numbers added to `ea_1_11_fire_decoded.json`: rooffire, strawrooffirec (`ea_add_decoded.py`).
  - **Round 10 numbers** (xemu / EA system+entityaxis in ours / OURS size 1.0): tongues per row 6.36 / 5.27 / 5.39;
    tongue width 0.024 / 0.056 / 0.048; gap 0.047 / 0.122 / 0.106; fill 0.154 / 0.161 / 0.134; crisp 0.77 / 0.32 / 0.39;
    core luma 159 / 147 / 140; R/G 1.34 / 1.12 / 1.19; G/B 1.83 / 1.48 / 1.88; flicker amp 0.066 / 0.055 / 0.052;
    step 1.50 / 1.51 / 1.60; pops 0. Ours now tracks or beats EA's own system in our engine on every measure.
  - **Honest status:** the structure is right (flames hug the rafters, separate tongues, EA's colour), NOT yet a mirror:
    xemu's tongues are half as wide and twice as crisp, with finer fibrous detail, and a bit more orange. EA's own
    system in our engine has the same gap, so it is partly rendering / framing (our A sits closer: 490 px vs 368 px
    tall, so every sprite is magnified 1.3x; the xemu camera spot is not reproduced - see the probes). Video capture is
    now MJPEG q98 -> crf 12 (cl_aviMp4 0; bug-11690), so the numbers are not codec-limited.
  - **Next, in order:** (1) frame-match the camera (xemu A = 368 px; try dist ~260 on yaw 75 with an occluding wall in
    front, or find the snapshot's position); (2) thinner, crisper tongues: crop the Blender frame narrower (TONGUE_FIT
    crop 0.75 -> ~0.55), less source wobble, 2-3 tongue variants (mk_flametongue --var B/C) mixed per particle, and a
    contrastier alpha knee; (3) R/G to 1.34 (ramp dense end G -10 %); (4) flicker amplitude +25 %; (5) then roll the
    tall frames + entityaxis lines into fire_big / wreck / firespread (item 4 of the brief), the day washout (try a
    premultiplied `GL_ONE GL_ONE_MINUS_SRC_ALPHA` flame on day maps), and the burning man (torso = a short vertical
    `fire_beam` line). None of those is started.
  - **Explosions agent:** interface unchanged (`block()` / `fire_big()` / `fire_s()`); new `fire_beam(rate, size,
    length, alpha, lump)`; shape `"n"` = the native tall frames at spritescale 0.125, three flipbooks per model line.
- **Rounds 11-12 RESULTS (2026-11-29, runs eag8 / eag9 / eaf8, media it11_*):** fov 100 frames the A at ~0.39 of the
  height like xemu (box 480,220,1000,560 at 1280x720). Ours NH (size 0.6, rate 1.6, lump 2): tongue width 0.022
  (xemu 0.024) and crisp 0.71 (0.77) - both on target - but fill 0.055 vs 0.154, energy 1/3, R/G 1.63 (too red).
  EA's own system at its 1:1 size (EAX04, fire_tune 1.0) shows the SAME pattern: width 0.025, crisp 0.68, fill 0.049
  - so the 2.5x converter size made the fire wide to make up for missing density, and the original has ~3x more
  thin tongues alive than our engine draws from the same numbers. A gentler shrink (scalerate x0.4: EAX04S / NI) fills
  more but widens the tongues back (0.044-0.046) - rejected. Round 13 tests x3 particles at 1:1 size (EAX04R, NJ).
  Ramp: round 11's extra -10 % green reverted (too red once the fire got thinner). All-types stills on m6l2b
  (it11_all_types_stills.jpg): every type now draws tall separate tongues; the ground fires and the burning man read
  sparse / dim for the same density reason.
- **Round 13 (eag10, it13_gable_xemu_vs_ours.mp4) - best so far.** Ours NJ = fire_beam(size 0.6, rate 4.8, lump 2)
  (xemu / EA 1:1 size x3 rate + entityaxis / NJ): tongues 6.36 / 4.53 / 6.10; width 0.024 / 0.044 / 0.030; gap 0.047 /
  0.156 / 0.098; fill 0.154 / 0.108 / 0.088; crisp 0.77 / 0.45 / 0.57; core 159 / 120 / 119; R/G 1.34 / 1.21 / 1.33;
  G/B 1.83 / 1.60 / 2.10; energy 18.8 / 8.4 / 8.9; flicker 0.066 / 0.043 / 0.036; step 1.50 / 1.39 / 1.44; pops 0.
  Seen by eye: the right character (bright separate tongues on the rafters, EA's colour) but the original's tongues
  stand TALLER off the beam (about a third of the rafter length) - ours hug it. That one difference explains the
  2x gap, the low fill / energy and the missing rise (xemu 0.053 heights/s, ours 0).
  **Next:** (1) lift the tongues off the beam: a world-up launch velocity on fire_beam (`randvel 0 0 range ...`; the
  EA velocity and accel now run along the rafter / world as converted) and/or a taller 1:3 tongue frame; target rise
  0.05 h/s, gap 0.05, fill 0.15; (2) flicker 0.036 -> 0.066 (bursts: lump 4); (3) G/B 2.1 -> 1.83 (dense end +blue);
  (4) then re-run eaf8 (all types) and the burning man; daytime washout still open.
  **Converter re-tune (1_11 fire_tune):** NOT changed yet in ea_levels.json. Measured: 2.5x size = tongues 2x too wide;
  1.0x size = right width but 1/3 the fill; 1.0x size + 3x rate (EAX04R) = the closest of EA's own system so far but
  still short of xemu's height. Candidate when the engine ships: size 1.0, a new per-package rate x3, and the same
  upward lift once item (1) finds it - decide on a capture of EA's own system with those numbers.
- **Rounds 14-16 (2026-11-29, runs eag11-13, media it14..it16_gable_xemu_vs_ours.mp4, stats runs/<tag>/ab_stats.json;
  runner `H:\hzm_work\smokefire\round1N.sh`, stats + sbs `H:\hzm_work\smokefire\stats_round.sh <tag> <itN> "V:label"..`,
  scene `scene_eagable7.json`).** Engine smokefire-eng **c981fcaf**: `convfx entityaxis` turns the EMIT BOX only; a
  tagless entityaxis emitter's randvelaxis is world-axis (accel always was; sprites are camera-facing with a screen roll,
  never the entity's), `cg_hzmEntAxisVel 1` = old (bug-11703). Read of EA: RoofFire_01's line, launch and accel are all on
  the package z, and xemu's tongues rise vertically off the rafter, so EA's velocity / accel are world-space. Alone it
  moves little (EA launch 1-13 u/s; NJ gap 0.098 -> 0.093). fire_beam gained `vup` (world-up launch x), `pulse`, `fin`
  (`--ea-ab <dir> size rate alpha lump shrink vup pulse fin`). Tall 1:3 tongue frames = the same Mantaflow renders
  stretched 1.5x vertically (`gen_eafire_tex.TONGUE_PX=(128,384)`, test pak `paks/tall15`, not yet in pak_fire).
  Best so far **NR** = size 0.5, rate 6, lump 4, vup 7, tall frames: (xemu / NR) tongues 6.4 / 11.2; width 0.024 /
  0.024; gap 0.047 / 0.053; fill 0.154 / 0.135; crisp 0.77 / 0.655; core 159 / 106; R/G 1.34 / 1.46; G/B 1.83 / 1.73;
  energy 18.8 / 12.5; flicker 0.066 / 0.036. Still apart: brightness (core, energy), flicker. EA's own system with the
  box-only fix (eag11 EAX04R): gap 0.119, fill 0.076 - EA's 1:1 numbers need the same lift in the converter re-tune.
  Framing caveat: xemu's A reads narrow (aspect 0.69 vs ours 1.3); its eye (348 -1811 -467) is inside our roof (probe
  y20 occluded), so the camera stays yaw 75.
- **Rounds 17-18 (eag14 / eag15, it17 / it18).** Engine smokefire-eng **9604fbc1** `convfx pulse <hz> <depth>`: each burst's
  size follows a smooth two-sine noise (fire_beam `pulse`); 0.75 0.5 puts the flicker at xemu's 0.75 Hz, 0.057-0.072.
  `fin 0.5` (EA's fade-in share halved: the tongue peaks mid-life, not as it dies) brings brightness up (core 106 ->
  125-139). Round 17 (size 0.5, rate 6-7) hit G/B 1.833 and fill 0.17 but READ AS HAIR by eye: ~10 thin streaks per row
  vs xemu's 6 coherent flames. Round 18 = fewer, bigger tongues: **NV** size 0.7 rate 3 lump 4 vup 5 pulse 0.5 fin 0.5,
  tall frames / **NX** size 0.9 rate 2.4 vup 4: tongues 8.6 / 8.3 (6.4), fill 0.17 / 0.19 (0.15), core 134 / 139 (159),
  energy 17.5 / 18.4 (18.8), flicker 0.057 / 0.062 (0.066), R/G 1.25 / 1.21 (1.34), G/B 1.89 / 1.86 (1.83) - a fire
  mass like xemu's at last; still SOFT: crisp 0.40 / 0.36 (0.77), width 0.042-0.046 (0.024). Round 19 tests harder
  alpha knees on the tall frames (tex packs `paks/tall_c1` k 6 g 2.0, `tall_c2` k 12 g 2.4; halved mean alpha, so the
  rate goes up).
- **Round 19 (eag16, it19) - the alpha knee is NOT the crispness lever.** NY / NZ / NA (NV / NX at a higher rate on the
  hard-knee frames): crisp 0.54 / 0.43 / 0.63 only as the tongues thin back to hair (NA fill 0.11, core 96, R/G 1.64).
  xemu's crispness is INTERNAL structure - bright cores cut by dark fibre lines inside each flame - which one wispy
  Mantaflow filament per sprite cannot give at any alpha curve. **Best balanced = NV (round 18).**
  **Next, in order:** (1) a new flame texture with internal fibre detail at NV's coverage: a Mantaflow sheet / several
  interleaved tongues per frame (mk_flametongue: wider source, higher vorticity, 2-3 tongues), or detail noise cut into
  the dense band, fitted to xemu crops' gradient statistics - target crisp >= 0.7 at fill 0.15-0.17; (2) adopt NV into
  pak_fire: fire_beam defaults (size 0.7, rate 3, lump 4, vup 5, pulse 0.5, fin 0.5) + the tall frames (TONGUE_PX
  128x384) - NOTE every NATIVE_TONGUES fire type then draws 1.5x taller, so re-run eaf8 (all types) + the burning man
  together with it; (3) R/G 1.25 -> 1.34 (dense end G +5 %); (4) daytime washout (premultiplied flame, it1 scene);
  (5) the 1_11 `fire_tune` in ea_levels.json: EA's own system needs the same lift (eag11 EAX04R box-only: gap 0.119,
  fill 0.076) - the converter would have to emit pulse / a world-up launch scale per package, i.e. a deviation from
  the original's numbers to match the original's LOOK in our engine; list it for the user before doing it
  (disc-missions-fidelity-first). Not changed yet; nothing deployed.
- **Coordinator calls (2026-11-29):** step 6 = xemu's look IS fidelity: add the lift + pulse through the converter for
  1_11, sized to xemu, FIDELITY entry "engine-difference compensation to reproduce the original's look", byte-check.
  Crispness: a new texture with internal fibres, then width 0.024 / R/G 1.34; then adopt NV + tall frames into
  pak_fire with step 4 (every type + burning man) and step 5 (day washout).
- **Round 20 (eag17, it20) - bent fibres.** `gen_eafire_tex.fibre_field` + `TONGUE_FIBRE` (Fourier ridged noise,
  anisotropic, streams up and loops in 32 frames, each row shifted to the tongue's own centre line so the fibres bend
  with it - straight ones read as a barcode). Packs `paks/tall_fb2` (7 across) / `tall_fb3` (4 across). NB/NC/ND: energy
  18.0-19.9 (18.8), core 138-144 (159), fill 0.18 - but crisp 0.37-0.42: unchanged.
- **Round 21 (eag18, it21) - EA's own system with the compensation** (`eafx.fire_look(t, rate, vup, pulse, fin, lump)`,
  converter 0.7.66 helper; test paks `paks/eay` = 1:1 size x3 rate vup 5 pulse 0.5 fin 0.5 lump 4, `eaz` = 1.3 size x2
  rate): tongues 6.1 / 6.0 (xemu 6.4!), energy 15.5 / 17.2, flicker 0.052 / 0.056, core 136 / 141, fill 0.13 / 0.15 -
  BUT EA's own disc texture is ALSO crisp 0.44 / 0.39 in our engine. So the crispness ceiling is in our RENDERING of
  overlapping additive sprites, not (only) our texture. Suspects: the flipbook cross-fade (r_hzmFlipBlend averages two
  frames = halves fine contrast) and per-sprite soft edges (r_hzmSpriteSoftPer). Round 22 (scene_eagable8.json)
  A/Bs them. EA's own colour reads yellow in our engine (R/G 1.14, G/B 1.43 vs 1.34 / 1.83).
- **Round 22 (eag19, it22):** r_hzmFlipBlend 0 and r_hzmSpriteSoftPer 0 change nothing (crisp 0.39-0.40).
- **Round 23 (eag20, it23) - FOUND: the post-FX chain is the softener (bug-11705).** r_ppBloom 0 (default 1, intensity
  1.3, threshold 0.6) and r_ppFXAA 0 (default 1): NV crisp 0.39 -> 0.60 (bloom off) -> **0.716** (both off), tongue
  width 0.023 (xemu 0.024), gap 0.042 (0.047), fill 0.163 (0.154); EA's own system 0.88. The flames are the brightest
  thing on screen, so bloom haloes every tongue, and FXAA smears the fine detail. Without bloom: core 115 (dimmer),
  G/B 2.2, R/G 1.43 (bloom had been adding the white/blue), tongues per row 14 (too many visible separate licks - drop
  the rate again). **Next (engine, renderergl2 on smokefire-eng, client-only):** keep additive fire sprites out of the
  bloom extract and out of FXAA - e.g. draw the additive particle sort after the post-process pass (depth buffer kept),
  or a mask: write sprite coverage to a stencil / alpha bit and let bloom and FXAA skip those pixels. Then re-tune NV
  without the halo (rate down to ~6 tongues / row, colour back to R/G 1.34 G/B 1.83, brightness via the ramp). The
  fibre texture (round 20) can be dropped if crisp holds after the fix.
- **Step 6 DONE in the converter (0.7.66, not re-converted into the live install):** eafx.fire_look + ea_levels
  fire_tune `look_match ["rus1_rooffire"]`, per rus1_rooffire 0.52 (size 1.3 of 1:1), rate 2, vup 5, pulse 0.5, fin 0.5,
  lump 4 = round 21's EAZ. FIDELITY U11b ("engine-difference compensation to reproduce the original's look").
  Byte check on the live 1_11 pak's 51 emitter tiks: 3 RoofFire tiks change, by spawnrate / randvelaxis z / fadein /
  convfx alpha fin / convfx emit + one convfx pulse line; 48 untouched. A full disc re-conversion diff is still to run
  (with the smokefire-eng cgame shipped together, then re-convert G:\mohaa-gl2's BYO pak).
- **Round 24 (eag21, it24) - THE RENDERER FIX: fire mask** (smokefire-eng **1003f5cf**, renderer only, client-only, merges
  clean with volsmoke-eng; bug-11726). A shader marked `qer_hzmFireMask` draws as before (sort, fog, tone curve, smoke in
  front all unchanged) and each stage draws a second time into an R8 COLOR1 of the scene FBO (same samples + depth:
  occlusion holds; MSAA resolved by blit at the post head). Bloom's bright pass weighs its input by 1 - mask x
  `r_hzmFireMaskGain` 4; FXAA keeps the source pixel under the mask; `r_hzmFireGlow` (0) = optional fire-only glow,
  `r_hzmFireGlowBlur 0` = tight. `r_hzmFireMask 1` (ARCHIVE, allocates at FBO_Init; legacy renderbuffer MSAA not covered).
  Option (a) "draw fire after post" rejected: loses fog, exposure and the smoke-in-front order. **xemu halo check:** the
  sky next to xemu's flames sits at the background level from ~0.08 fire heights out (only a faint warm rise closer):
  no bloom-style halo, so the glow defaults off - EA's own radial glow sprite is the fire's glow. Same demo, three
  playbacks: mask on + bloom/FXAA on crisp **0.696** / width 0.024 / gap 0.041; bloom + FXAA off 0.704 / 0.023; old
  0.381 / 0.045. Away from the fire R1 = R0 within 0.02-0.5 / 255; a no-keyword playback with the mask on differs from
  the mask-off one no more than two identical playbacks do (particle randomness, mean ~2 / 255). pak_fire's 15 flame +
  2 glow shaders carry the keyword (`gen_eafire_tiks._sh(fire=True)`); smoke, muzzle flashes, explosions never do.
- **Rounds 25-27 (eag22-24, it25-27) - NV re-tuned without the halo** (playbacks of the eag21 demo: particles are
  client-side, a playback re-reads the paks; `H:\hzm_work\smokefire\playbacks.sh <demo> <tag> <scene> <V..>`).
  Rate 3 -> 2 / 1.5: tongues per row stay 12-13 (xemu 6.4) - but that is mostly FRAMING: per unit of box aspect it is
  11.5 vs xemu 9.2 (our box 1.15 wide : 1 high, xemu's 0.69). Colour via a tongue-only ramp (`TONGUE_RAMP` g / b / mid,
  bands alpha >= 0.45). Alpha knee k 10 / 16 brightens (core 133-145) but softens (crisp 0.61 / 0.49) - rejected; the
  tight own glow (0.3, no blur) gives core 130 at crisp 0.59 - rejected. **Adopted = V1** (size 0.7, rate 2, lump 4,
  vup 5, pulse 0.5, fin 0.5, tall 1:3 frames, TONGUE_RAMP g 1.18 b 1.75 mid 1.35, k 6, no fibre): (xemu / V1) tongues
  6.4 / 13.2 (per aspect 9.2 / 11.5); width 0.024 / 0.025; gap 0.047 / 0.043; fill 0.154 / 0.183; crisp 0.77 / 0.66;
  core 159 / 120; R/G 1.34 / 1.33; G/B 1.83 / 1.90; energy 18.8 / 16.2; flicker 0.066 / 0.054; pops 0. Fibre texture
  dropped (round 20's, never in pak_fire). **Still apart:** brightness (core 120 vs 159) and structure - by eye ours is
  many separate thin strands, xemu's are fewer coherent flame bodies with crisp internal detail (a clustered burst
  emitter, particles of one burst sharing a centre, is the untried lever: cgame `convfx` change).
  Harness traps found: `r_hzmFireMask` is ARCHIVE, so a variant that sets 0 switched the next playback off (round 25
  Q1, discarded) - every variant now sets it; a killed client leaves `maintt/*.pid` and the next launch waits on an
  "Abnormal Exit" dialog (bug-11727; playbacks.sh / perf_timedemo.py delete it).
- **Step 4 adopted into pak_fire (staged, not in the mod tree):** `gen_eafire_tex.TONGUE_PX (128, 384)` +
  `TONGUE_RAMP` (pak_fire flamen / flamenb / flamenc rebuilt: ours, Mantaflow); `gen_eafire_tiks.BEAM` (coop_fire_beam
  = V1), `NATIVE_LOOK` fin 0.5 + pulse 0.5 on every converted native flame layer of every fire type (fire_s/m/l,
  wreck(_lo), the 8 firespread copies, the 10 map fires), the burning man's torso line with BEAM's lump / vup / pulse /
  fin. `DARKEN` (a shader-side under-stage, superseded by the engine darkening below) stays False. Test pak rebuilt:
  `gen_fx_pak.py build --layer p1 --layer fire` (the pre-adoption pak kept as `paks/p1_fire_pre27`).
- **Round 28 (eaf9 night m6l2b / eaf10 day m5l2b; media it28_alltypes_night.mp4, it28_alltypes_day.mp4) - every
  fire type after the adoption.** Night: tall, crisp, separate tongues on every type (fire_l / m, wreck, map
  campfire, firespread, burning man); the burning man's torso still reads faint at that distance. Day: with the
  mask the flames read pale cream (the washout). A shader-side darkening under-stage (`DARKEN`) fixed day but at
  night turned the dense cores a dirty brown -> it cannot be on everywhere.
- **Step 5 = engine darkening, day only** (smokefire-eng **460095f5**): before each additive stage of a fire-mask
  shader the renderer draws the same geometry with `GL_ZERO GL_ONE_MINUS_SRC_ALPHA` at alpha x `r_hzmFireDarken`
  (soft-faded, unfogged, not in the mask); cgame publishes it from the headlight manager's day / night test
  (`cg_hzmFireDarken -1` auto, `cg_hzmFireDarkenK` 0.5 by day, 0 at night; 0 / 1 force). Round 30 (it30_alltypes_day.mp4,
  strength 1): saturated orange by day, a little rusty. (Round 30's "night auto-off is byte-identical" was a stale copy
  - see harness trap 4 - re-checked in round 33.)
  Known limit: the darkening is unfogged (gl1's rule for that blend), so a distant day fire deep in fog keeps a
  faint dark core.
- **Step 6 re-check (converter 0.7.67, eafx.FIRE_MASK_TEX):** the 1_11 flame-sheet (285a1ff7) and fire-glow
  (b21c49a2) additive shaders carry `qer_hzmFireMask` (FIDELITY: engine-difference compensation, the original's numbers
  unchanged; `EA_FX_FIREMASK=0` = old). **Full re-conversion from the disc image** (hzmconv add --level 1_11
  --no-upscale --no-guns -> `H:\hzm_work\smokefire\conv0767\home`, NOT installed) against the same run with
  EA_FX_FIREMASK=0 (`home_nomask`): 948 members each, 947 byte-identical, the only change is 11 `qer_hzmFireMask`
  lines in scripts/ea_1_11_fx.shader. The 0.7.66 RoofFire compensation is in the output (spawnrate 240, emit 15 16,
  pulse 0.75 0.5, fin 0.5). Against the LIVE pak (an older conversion with other agents' features) the diff is not a
  fire check (302 / 130 members only on one side: jaw clips, byofx). Round 21's measure of EA's own system (crisp
  0.39-0.44) was the bloom: with the mask, 1:1 size x3 rate (eay) reads crisp 0.777, width 0.023 (round 29 E2).
  Round 29's E1 (eaz + mask) ran with the mask unallocated and is void (see the trap below); rerun in round 31.
  **Round 31 (eag25, it29_gable_xemu_vs_ours.mp4) - converter 0.7.67's OWN output** (the re-conversion's 52 emitter
  tiks + fx shader overlaid on the live pak, private) with the mask (E3) / without (E4): (xemu / E3 / E4) tongues 6.4 /
  9.9 / 6.1 (per aspect 9.2 / 8.3 / 5.1); width 0.024 / 0.029 / 0.058; gap 0.047 / 0.061 / 0.099; fill 0.154 / 0.153 /
  0.184; crisp 0.77 / 0.665 / 0.352; core 159 / 126 / 141; R/G 1.34 / 1.21 / 1.13; G/B 1.83 / 1.63 / 1.42; flicker
  0.066 / 0.054 / 0.056. Verdict: with the mask, EA's own system on its own texture is the closest thing to xemu we
  have drawn (structure and density match; colour still yellow, brightness short); **the 0.7.66 compensation (size
  1.3 of 1:1, rate 2, vup 5, pulse 0.5, fin 0.5, lump 4) stays - no re-tune**: 1:1 x3 rate (E2) is crisper (0.777) but
  thinner (fill 0.131). Not installed (G:\mohaa-gl2's BYO pak is still the older conversion; ship 0.7.67 together with
  the smokefire-eng renderer + cgame, then re-convert).
- **Day darkening strength (round 31, it31_day_darken_strength.mp4):** 0.5 reads orange and clean, 0.7 and 1.0 rusty
  -> `cg_hzmFireDarkenK` default 0.5.
- **Harness trap 3 (bug-11727):** `r_hzmFireMask` is read at FBO_Init and ARCHIVE, so a variant's cfg `set` arrives after
  the renderer started: a run after a mask-0 run had no mask at all (round 25 Q1, 26 N1, 28 A2 / D2, 29 E1 void; the
  tell is a missing `^~^~^ FIREMASK on` line). sf_demo_video.py now passes it on the command line.
  **Trap 4:** restoring a source demo with `cp runs/<tag>/<V>/<name>.*` also copies that run's .mp4 into demos/, and
  sf_demo_video copies demos/<name>.* into the run folder AFTER encoding - the fresh video was overwritten by the
  source's (round 30 A3 = A1, round 33's first V1 = R1, md5-identical). playbacks.sh copies only .dm_17 / .dmi /
  .animtab now. **Check a playback's mp4 md5 against its source before trusting "identical".**
- **Performance (perf_timedemo.py, timedemo uncapped, gable demo, MSAA 8x, 1920x1080 - the harness window cannot
  exceed the 1080p test screen):** the first design (mask = COLOR1 of the scene FBO, draw buffer switched per fire
  batch) cost 132 -> 72 fps on the close gable (another agent's client was running too): the three tongue flipbooks
  alternate per particle, so nearly every particle is a batch and each glDrawBuffer re-validated the scene FBO. A
  separate mask FBO sharing the scene depth was WORSE (123 -> 43; at scale 1.5 115 -> 28): the shared multisample depth
  loses its compression at every switch. **Final (smokefire-eng c5ec4d8d + 898c3028): MRT in the sprite pass** - the
  sprite list turns on COLOR0 + COLOR1 once per view, generic_fp writes `out_Mask` = its colour x u_HzmParams.x (1 on a
  fire-mask stage, 0 on other sprites), no extra draw: mask off / on 124 / 138 fps at 1080p MSAA 8x, 144 / 142 at
  render scale 1.5 - no measurable cost (bug-11747). GLSL < 1.30 / GLES: mask off. The 3440x1440 number itself was not
  measured (the harness window is clamped to the 1080p test screen; scale 1.5 = 4.7 MP stands in for 3440x1440's 5.0).
- **Round 35 (eag31, it35_gable_xemu_vs_ours.mp4) - final state on the gable** (MRT mask, adopted pak_fire look):
  (xemu / ours) tongues 6.4 / 13.2 (per aspect 9.2 / 11.5); width 0.024 / 0.025; gap 0.047 / 0.043; fill 0.154 /
  0.184; crisp 0.77 / 0.667; core 159 / 121; R/G 1.34 / 1.33; G/B 1.83 / 1.90; energy 18.8 / 16.1; flicker 0.066 /
  0.048; step 1.50 / 1.29; pops 0. Day (it34_day_final.mp4): orange, not washed out; night unchanged by the
  darkening. **Not yet a mirror:** by eye ours is many thin separate strands where xemu shows fewer, coherent flame
  bodies with bright cores (brightness -24 %). Next lever, untried: a clustered burst (cgame `convfx`: the particles of
  one burst share a centre) so tongues gather into flames; then brightness. EA's own system through converter 0.7.67
  (round 31 E3) is currently the closer of the two to xemu in structure.
  **Trap 5:** perf_timedemo's case cvars are archived (r_renderScale 1.5 stayed in the profile; round 34's V1 / N
  playbacks ran at 1.5x without MSAA, void) - perf_timedemo restores omconfig.cfg and forces r_renderScale 1 unless set,
  sf_demo_video forces it too.
- **Round 11 (2026-11-29) - built** (commit e464f7a3; first held up by the wedged screen queue, see below):
  - Tongues: three Mantaflow sims (`tongue_test/r2/A`, `r3B/B`, `r3C/C`, Blender `--var A/B/C`, burn / vorticity
    per the commit) -> `flamen*`, `flamenb*`, `flamenc*`, one picked per particle. Crop 1.0 (the WHOLE render width:
    the flame then fills less of the sprite = a thinner tongue at the same sprite size - "narrow crop" means narrower
    flame, i.e. a WIDER crop window), alpha k 6 / g 1.25 (harder knee), the lowest 12 % faded (the sim's round source
    showed as a bright knob). Texture stats now cov 0.12-0.13 vs EA 0.22 (half the area per particle -> 1.6x rate).
  - Ramp dense end G -10 % (R/G target 1.34). `fire_beam(lump=2)`: half the bursts, twice the particles each
    (flicker +25 % target). `NATIVE_TONGUES` in gen_eafire_tiks.py: EVERY flame layer of every fire type uses the tall
    tongues (same height; the old stretched "t" cut x2 size), 1.6x particles; `coop_burn_torso` gains a short
    `fire_beam` line along the body (the faint burning man). Daytime washout: NOT done (idea: a premultiplied
    `GL_ONE GL_ONE_MINUS_SRC_ALPHA` flame for day maps - needs a test on a bright map, it1's scene).
  - Ready to run (needs the screen slot): `ab_round.sh eag8 scene_eagable4.json EAX04 EAX06 NH` (fov 100 = the A at
    ~0.38 of the frame height like xemu; EAX04 / EAX06 = EA's converted RoofFire + entityaxis at 0.4x / 0.6x of the
    current 2.5x fire_tune size, paks `H:/hzm_work/smokefire/paks/eax04|eax06`; NH = ours size 0.6 rate 1.6 lump 2,
    pak `eaab_h`), then `SF_MAP=m6l2b ab_round.sh eaf8 scene_eafire8.json NEW` for every fire type (rebuild
    `gen_fx_pak.py build --layer p1 --layer fire` first: the H: pak predates the NATIVE_TONGUES tiks). Stats boxes:
    measure on the first frame of each clip (the A moves in the frame at fov 100).
  - **EA converter 0.7.65** (eafx.emitter): `convfx entityaxis` on every emitter (env EA_FX_ENTAXIS=0 = old). Byte
    check: EA has one converted level (1_11; hzmconv_ea LEVELS); Frontline calls eafx only for mist_key, so its output
    is unchanged; on 1_11 the change is one line per emitter by construction. **Not re-converted into the live install**
    on purpose: the live engine has no entityaxis (the line is a no-op there) and the 1_11 `fire_tune` (size 2.5,
    colour 1.6, alpha 1.5 in ea_levels.json) must be re-tuned against the new axis first - EAX04 / EAX06 above decide
    it (expected ~1.0-1.5x: with the lines on the rafters, 2.5x made 2x-too-wide tongues, 0.056 vs xemu 0.024). Ship
    0.7.65 + the re-tuned size together with the smokefire-eng cgame, then re-convert G:\mohaa-gl2's BYO pak.
  - **Blocker 2026-11-29 09:00-09:15:** the screen queue was wedged. `sogate2` (pid 17324, its acquire started 08:51,
    while the test screen was disconnected) sat at the head and was never granted, and every other waiter's entry was
    wiped from screen_queue.json within seconds (mine, standins) - none could get the slot. Its owner needs to restart
    that acquire; never bypass screen_slot.
- Not done: gfx_flip_gate.json (nothing built for the user's game); `pak_fire` is staged only (not in the mod pak,
  not deployed); OPEN.md not updated (over its ceiling; this section is the status).
- **Phase 2 hand-off:** adopt the shared fire by calling `gen_eafire_tiks.block()` / `fire_big()` / `fire_s()` for
  afterburn instead of cfx_flame blocks; the cross-fade already applies to your flipbooks (A/B with r_hzmFlipBlend 0).

- **Rounds 36-38 (eag32 / eag33, it36 / it38) - clustered bursts** (smokefire-eng **3bc3d9f9**, cgame `convfx cluster <frac>`:
  a burst's particles share one centre in the emit box). The flames gather into bodies (tongues per box aspect 11.5 ->
  7.0-9.7, xemu 9.2; energy up to 18-19) but every variant lost crispness (0.67 -> 0.41-0.55): overlapping tongues
  inside a body sum smooth. A brighter per-tongue core (`gen_eafire_tex TONGUE_CORE`, the dense alpha pushed to 0.98,
  edges untouched) adds 5-7 core luma and whitens the colour. Superseded by the replica below; the cgame feature stays
  (off unless a tik asks for it).
- **Round 37 (burn36, still runs/burn36/T1/burn36_T1_01_torso_6000.jpg) - burning man's torso:** `TORSO` in
  gen_eafire_tiks (body flames k 1.5 / rate 1.75, beam line rate 1.2 / size 1.1 / cluster 0.3) reads as a burning body
  at 280 u; the old torso was a thin faint wisp. Adopted into pak_fire's coop_burn_torso.tik.
- **CLEAN-ROOM REPLICA (user 2026-11-29: "deconstruct how the fire is made in EA and replicate it as your own"; no
  disc-owner option - nothing of EA's ships).**
  **Spec - EA 1_11's fire systems as the converter decodes them** (eafire/ea_1_11_fire_decoded.json; sizes are EA
  half extents x the converter's SIZE_K; emit = `convfx emit <bursts/s> <particles/burst>`; alpha = a0 a1 aend, fade-in
  and fade-out shares of life; colour = low / high rgb at birth -> at death, vertex colour x texture):

| package | sys | texture / cut / fps | blend | rate/s (emit) | life s | size min-max x scalerate | emit box (x / y / z, u) | launch (x / y / z) | accel | roll, spin | fade in / delay | colour start -> end | alpha a0 a1 aend fin fout |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| smallfire_03 | e0 | flame sheet 32x16 39.85 | add | 20 (10 2) | 0.6446 | 0.5509-1.2519 x -1.201 | -4.6488 5.3061 -3.0166 3.9638 0 | -36.9167 6.8969 -1.0165 7.4963 -11.695 15.582 | -30.0141 93.9969 36.2296 | -13.3001 28.6786, -2.8648 5.7296 | 0.6446 /  | 1 1 0.6484 1 1 1 -> 1 0.6406 0 1 0.7422 0.5625 | 0.5469 1 0 1 1 |
| smallfire_03 | e1 | glow 32x32  | alpha | 10 () | 1.1 | 0.3069-0.6069 x -0.6734 | -11.1853 22.6315 -11.2584 22.7294 0 1.44 | -14.88 4.32 -0.96 4.8 -12.0113 3.2433 | -3.36 -4.335 35.9021 | , -7.4485 15.3251 |  / 0 | 1 1 1 1 1 1 -> 1 1 1 1 1 1 | 1 1 1 0 0 |
| smallfire_03 | e2 | fireball? 32x16  | add | 0.3409 () | 3.2405 | 11.883-29.2 x -0.3086 | -3.9433 0 13.4593 | -3.3516 2.88 0.4549 0.7598 -0.4159 | 0 0 -0.5306 | ,  | 0.9721 / 2.2683 | 1 0.9141 0 1 0.9141 0.2109 -> 0 0 0 0 0 0 | 0.1562 0.1562 0.1016 0.3 0.7 |
| smallfire_03 | e3 | flame sheet 32x32 3.73 | add | 30 (15 2) | 0.529 | 0.5417-1.3843 x -1.0926 | -7.8852 15.8381 -7.8908 15.7985 -2.4 25.28 | -22.62 43.6139 0.48 39.5444 35.996 14.3247 | 0 34.4432 16.32 | -28.5131 52.62, -12.9601 25.6213 | 0.1186 / 0.4225 | 0.8438 0.6172 0 1 1 1 -> 0.5625 0.2344 0.0547 1 0.6016 0.4844 | 0 0.7656 1 0.2242 0.7987 |
| strawrooffirea | e0 | smoke puff 64x64  | alpha | 20 (10 2) | 10.7047 | 0.2637-0.4285 x 0.3256 | -81.4258 76.1458 -62.5297 67.3297 0 3.36 | -2.88 4.32 18.1026 13.4927 2.8913 10.56 | 0.48 -0.48 2.88 | -53.0087 94.8893, -6.0891 12.295 | 4.7902 / 7.0164 | 0.0781 0.0781 0.0938 0.0859 0.0781 0.0938 -> 0.0938 0.0938 0.0938 0.1094 0.1094 0.1094 | 0.4688 1 0.3047 0.4475 0.6554 |
| strawrooffirea | e1 | smoke puff 64x64  | alpha | 22.5 (7.5 3) | 5.3524 | 0.2353-0.6097 x 0.4359 | -12.2353 22.4791 -12.3294 22.4094 0 14.2155 | -22.6183 21.4023 11.7986 17.2028 9.0597 10.425 | 1.44 1.6527 4.3539 | -13.7487 29.5586, -6.2823 12.2568 | 0.534 / 3.8505 | 0.4141 0.3125 0.2188 0.5312 0.4297 0.3125 -> 0 0 0 0.1094 0.0938 0.1094 | 0.3125 0.7734 0 0.0998 0.7194 |
| strawrooffirea | e2 | flame sheet 32x32 30.97 | add | 30 () | 1.529 | 1.4717-3.761 x -0.3147 | -30.7406 52.9505 -13.6132 35.6659 0 14.4885 | -62.6201 68.7622 0.48 10.3792 10.3376 33.2668 | 0 4.766 10.56 | -28.5131 52.62, -12.9601 25.6213 | 0.3428 / 1.2213 | 0.8438 0.6172 0 1 1 1 -> 0.5625 0.2344 0.0547 1 0.6016 0.4844 | 0 1 1 0.2242 0.7987 |
| strawrooffirea | e3 | glow 32x32  | add | 30 () | 2.323 | 0.2855-0.7473 x -0.2555 | -26.9006 51.9905 -28.4724 60.8216 0 14.4885 | -62.6201 68.7622 6.24 7.4992 10.3376 35.6668 | 0 6.206 10.56 | -28.5131 52.62, -12.9601 25.6213 | 0.5208 / 1.8555 | 0.8438 0.6172 0 1 1 1 -> 0.5625 0.2344 0.0547 1 0.6016 0.4844 | 0 0.75 1 0.2242 0.7987 |
| strawrooffired | e0 | smoke puff 64x64  | alpha | 20 (10 2) | 10.7047 | 0.2637-0.4285 x 0.3256 | 0 -55.7044 55.7044 0 3.36 | 1.44 19.68 2.88 12.48 2.8913 10.56 | 1.44 0 2.88 | -53.0087 94.8893, -6.0891 12.295 | 4.7902 / 7.0164 | 0.0781 0.0781 0.0938 0.0859 0.0781 0.0938 -> 0.0938 0.0938 0.0938 0.1094 0.1094 0.1094 | 0.4688 1 0.3047 0.4475 0.6554 |
| strawrooffired | e1 | smoke puff 64x64  | alpha | 22.5 (7.5 3) | 5.3524 | 0.2353-0.6097 x 0.4359 | -12.2353 22.4791 -12.3294 22.4094 0 14.2155 | 6.5129 28.4518 -5.4984 17.5059 14.9515 | 1.44 0 4.3539 | -13.7487 29.5586, -6.2823 12.2568 | 0.534 / 3.8505 | 0.4141 0.3125 0.2188 0.5312 0.4297 0.3125 -> 0 0 0 0.1094 0.0938 0.1094 | 0.3125 0.7734 0 0.0998 0.7194 |
| strawrooffired | e2 | flame sheet 32x32 44.85 | add | 60 (30 2) | 1.529 | 3.6793-9.4024 x -0.3147 | 2.88 -13.0259 13.0259 -47.8042 98.2155 | -62.6201 68.7622 0.48 10.3792 10.3376 33.2668 | 0 4.766 10.56 | -28.5131 52.62, -12.9601 25.6213 | 1.1698 / 1.2213 | 0.8438 0.6172 0 1 1 1 -> 0.5625 0.2344 0.0547 1 0.6016 0.4844 | 0 1 1 0.7651 0.7987 |
| strawrooffired | e3 | glow 32x32  | add | 30 () | 2.7995 | 0.2855-0.7473 x -0.2121 | -14.7312 39.8211 -28.4724 47.2141 0 14.4885 | 0 20.3313 4.32 21.4192 10.3376 30.8668 | 0 -3.4372 10.56 | -28.5131 52.62, -12.9601 25.6213 | 0.6276 / 2.2361 | 0.8438 0.6172 0 1 1 1 -> 0.5625 0.2344 0.0547 1 0.6016 0.4844 | 0 0.75 1 0.2242 0.7987 |
| tankfire | e0 | ember? 64x64  | add | 15 (5 3) | 0.8823 | 0.1475-0.4313 x -0.4647 | -4.151 7.2508 -5.3099 11.9574 -24.5515 36.9713 | -29.8597 45.6621 -7.5464 46.4828 1.92 41.8691 | -15.3016 29.8447 13.321 | -98.1038 192.3504, -15.7619 31.3565 | 0.1263 / 0.6968 | 1 0.9219 0.8516 1 1 0.9062 -> 0 0 0 0.9531 0.8281 0.6953 | 0.25 0.9531 0 0.1432 0.7898 |
| tankfire | e1 | flame sheet 32x32 25.73 | add | 12 (6 2) | 0.529 | 0.573-1.4644 x -1.0941 | -1.8051 9.2781 -3.84 9.3477 -6.2851 6.2851 | -27.518 46.1119 0.48 40.7623 35.516 11.9247 | 0 50.846 10.56 | -28.5131 52.62, -12.9601 25.6213 | 0.1186 / 0.4225 | 0.8438 0.6172 0 1 1 1 -> 0.5625 0.2344 0.0547 1 0.6016 0.4844 | 0 0.75 1 0.2242 0.7987 |
| tankfire | e2 | glow 16x32  | add | 1.1111 () | 3.2641 | 9.8146-15.9457 x  | -3.9433 0 -2.88 5.8831 | -0.4851 4.2921 -3.1416 6.2764 -1.44 3.8758 |  | , -0.9953 1.5683 | 0.7962 / 2.2848 | 1 0.6562 0.6562 1 1 0.7109 -> 0 0 0 0 0 0 | 0.0391 0.1953 0 0.2439 0.7 |
| tankfire | e3 | wisp 64x32  | alpha | 8.5714 (4.2857 2) | 2.0238 | 0.6136-1.4408 x 0.3669 | -0.8871 9.5999 0 29.2778 22.4301 22.7683 | 1.408 4.32 3.9172 37.9218 5.0075 24.4048 | 0 0 0.48 | -55.5387 113.677,  | 0.3303 / 0.3882 | 0.4141 0.3125 0.2188 0.5312 0.4297 0.3125 -> 0 0 0 0.1094 0.0938 0.1094 | 0.3125 0.7734 0 0.1632 0.1918 |
| tankfire | e4 | smoke puff 64x64  | alpha | 8.5714 (4.2857 2) | 7.3521 | 0.4319-1.0142 x 0.2808 | -0.8871 9.5999 0 29.2778 22.4301 22.7683 | 1.408 4.32 3.9172 37.9218 5.0075 24.4048 | 0 0 0.48 | -93.4572 187.1376, -6.1497 11.3063 | 0.6951 / 5.7817 | 0.1016 0.1016 0.1016 0.1562 0.1562 0.1562 -> 0 0 0 0.0859 0.0859 0.0859 | 0.2578 1 0 0.0945 0.7864 |
| medfire | e0 | glow 32x32  | alpha | 30 (15 2) | 1.7062 | 0.0694-0.6069 x -0.4341 | -8.8098 22.4508 -11.04 18.0235 0 45.5472 | -5.76 16.32 -0.96 4.8 -41.2454 78.8485 | 2.4 -4.335 37.7276 | , -7.4485 15.3251 | 0.3422 / 1.516 | 1 0.9453 0.9453 1 0.9453 0.9453 -> 1 0.8906 0.8906 1 1 1 | 0.4688 0.4688 0.4688 0.2005 0.8885 |
| medfire | e1 | flame sheet 32x32 51.76 | add | 6 () | 1.8787 | 0.4655-2.1 x  | -7.2 14.88 1.92 4.8 -5.28 | 0 5.5529 0.48 13.056 0 0.48 | 0 0.48 18.0292 | -28.5131 52.62, -0.573 0.573 | 0.917 / 0.917 | 0.8438 0.6172 0 1 1 1 -> 0.5625 0.2344 0.0547 1 0.6016 0.4844 | 0 0.75 1 0.4881 0.4881 |
| rooffire | e0 | flame sheet 16x32 30.45 | add | 120 (30 4) | 0.809 | 0.8277-2.3853 x -0.9104 | -5.28 10.2287 -6.24 11.2677 -40.672 79.6367 | 0 2.3153 0.96 12.5155 | 0 0 29.3665 | -28.5131 52.62, -12.9601 25.6213 | 0.594 / 0.6947 | 0.8438 0.6172 0 1 1 1 -> 0.5625 0.2344 0.0547 1 0.6016 0.4844 | 0 1 1 0.7342 0.8587 |
| strawrooffirec | e0 | flame sheet 32x32 31.06 | add | 30 (7.5 4) | 0.529 | 0.4138-1.8709 x -1.3106 | -4.32 8.16 -29.6696 51.7223 0 | 0 0 16.1092 0 2.88 |  | -28.5131 52.62, -12.9601 25.6213 | 0.2753 / 0.2753 | 0.8438 0.6172 0 1 1 1 -> 0.5625 0.2344 0.0547 1 0.6016 0.4844 | 0 1 1 0.5204 0.5204 |

  Layering: a roof / gable fire (RUS1_RoofFire_01, the xemu gable = 3 packages on the rafters, pitch -33 / -35.5) is ONE
  additive flame system on the 16x32 cut of the flame sheet (16 frames at 30.45 fps, `nomipmaps`): 120 tongues/s in
  bursts of 4, 0.81 s life, size 0.83-2.39 shrinking at -0.91/s, born on an 80 u line on the package's z, launched
  1-13 u/s world-up and accelerated 29 u/s2, rolled -28..+24 deg and spun -13..+13 deg/s, faded in over 73 % of life,
  colour 0.84 0.62 0 -> 0.56 0.23 0.05 over a white-yellow texture core. No glow and no smoke of its own: the
  StrawRoofFire packages add the slow alpha-blended smoke columns (puff 64x64, 5-11 s) and SmallFire the glow and
  ground fireball. The flame sheet's own numbers (measured locally, fireref/ea_flame16x32_stats.json): coverage 0.221,
  alpha 10/50/90 % 0.14 / 0.57 / 0.93, edge gradient 0.120, 1.3 tongues per row, frame-to-frame change 0.086, rise
  0.88 px/frame (of 32), colour by alpha band (0.33 0.16 0.05) / (0.69 0.52 0.25) / (0.93 0.92 0.63).
  **Rebuild:** `tools/ea_replica.py` - `measure` (numbers of EA's 16x32 cut, on the player's machine only), `fit` (random
  search of OUR procedural generator gen_eafire_tex.flame_frames against those numbers: err 0.67; cov 0.220, alpha
  0.12 / 0.57 / 0.89, gradient 0.108, rise 0.875, frame change 0.080), `build` (16 frames `flamer00..15`, 16x32 or
  32x64, EA's measured colour ramp, shader `cfxe_flamer` = EA's: nomipmaps, animMap 30.45, additive, vertex colour /
  alpha, + qer_hzmFireMask). The emitter = converter 0.7.67's RoofFire tik with only the model swapped. Nothing is
  traced or resampled from EA's pixels; the frames are noise.
  **Round 39 (eag34, it39_gable_replica.mp4):** (xemu / EA system + EA texture E3 / replica 16x32 P1 / replica 32x64 P2)
  tongues 6.4 / 9.9 / 9.7 / 11.3; width 0.024 / 0.029 / 0.031 / 0.026; gap 0.047 / 0.061 / 0.063 / 0.054; fill 0.154 /
  0.153 / 0.156 / 0.157; crisp 0.77 / 0.665 / 0.614 / 0.698; core 159 / 126 / 126 / 131; R/G 1.34 / 1.21 / 1.20 / 1.17;
  G/B 1.83 / 1.63 / 1.64 / 1.56; energy 18.8 / 14.4 / 14.3 / 15.1; flicker 0.066 / 0.054 / 0.055 / 0.041. **The
  replica reproduces EA's own system in our engine** (P1 within noise of E3 on every measure; P2 crisper and a little
  brighter). By eye: coherent flame bodies on the rafters like E3, not our earlier strands. Left to xemu (the same gap
  EA's own system has here): colour (ours more yellow: R/G 1.2 vs 1.34), core brightness (126-131 vs 159), and
  xemu's tongues still a touch narrower.
  **Next:** (1) the xemu pass on the replica only (the ramp toward xemu's red, P2 resolution, brightness); (2) roll the
  replica out to every fire type (each package's decoded system with our flipbook - the shape cuts 32x32 / 32x16 / 16x32
  and each system's own fps), replacing the tall-tongue NV / BEAM look in pak_fire; burning man and day darkening
  stay. Not adopted yet: pak_fire still carries round 27's look.

- **Round 40 (eag35, it40) - replica xemu pass, first try (32x64):** ramp G x0.88 B x0.8 moved R/G only 1.17 -> 1.22
  (xemu 1.34); denser cores (gain x1.25, sat x1.2) core 128 -> 135 but crisp 0.71 -> 0.62; narrower x0.85 crisp 0.65.
  Colour does not follow the texture ramp far - see round 41-42.
- **Rounds 41-42 (eag36, it41_pixels_xemu_vs_replica_2x.png) - where "ours looks blurred" comes from** (user on
  it39). Each candidate A/B'd on the same demo, replica 32x64 (crisp, xemu 0.77): as is 0.691; raw MJPEG instead of
  the mp4 0.693 (the encode is not it); soft particles off 0.692; + uncompressed textures 0.681; + no MSAA 0.689;
  + GL_NEAREST 0.702; tone map off 0.666 (blown out: core 212, 5 % white); r_hdr 0 0.681; sharpen off 0.515 (the post
  sharpen ADDS crispness). xemu is not a 2x upscale (no even/odd pixel pairing; ours has more high-frequency energy
  overall). So no sampling / capture / blend / motion setting softens the flames. At 1:1 pixels the difference is
  TONAL: xemu's flames have deep red-orange mid-tones and dark red structure between saturated yellow cores; ours
  are a pale yellow, low-contrast fill. Our additive layers sum in linear HDR and the filmic tone curve compresses
  the overlaps per channel - the dominant red first - toward pale yellow (R/G 1.17 vs 1.34) and lifts the gaps. Next:
  a fire-only tone treatment through the fire mask (hue-preserving curve / display-space sum for masked pixels),
  then the colour pass. Harness: variants leaked archived cvars again (r_msaa, r_toneMap): sf_demo_video now passes
  the harness defaults for r_msaa / compression / r_hdr / texture mode / tone map / sharpen / soft particles unless
  a variant sets them.

- **Rounds 43-44 (eag37 / eag38; it44_pixels_xemu_K2_K3_2x.png) - fire tone + haze.** smokefire-eng **1e6785f1**
  `r_hzmFireTone 1`: under the fire mask the BRIGHT overlaps take the tone curve on their peak channel with the colour
  ratio kept (both tone paths; the grade path clamped each channel to 1 first = pale yellow). Applied to every masked
  pixel (v1) it lifted the fringe (haze ring +10 luma); v2 (bright overlaps only, peak 0.6-1.2) leaves the fringe:
  but moves the colour little (R/G 1.17 -> 1.17-1.25). **Haze** (ring luma at 0.01 / 0.02 / 0.04 fire heights: xemu
  64 / 46 / 34, ours 85 / 65 / 46): NOT smoke, fog or the day darkening - emptying every other 1_11 emitter changed
  nothing (H2 = H1); it is our flames' own low-alpha fringe. A fringe cut in the replica alpha (K2, `--cut 0.12`) gives
  crisp **0.737** and tongue width **0.024** (xemu 0.77 / 0.024) but the ring stays (84). **Speckle:** not fire - an
  alpha-tested bare tree behind the gable (same with every fire emitter emptied); xemu's camera does not see it.
  **Colour still open:** the bodies read milky yellow-white where xemu is saturated orange with dark red edges. EA's
  colour is `convfx color 0.84 0.62 0 / 1 1 1` (random low..high per particle - many near-white particles); an orange
  high end (K3, 1 0.7 0.3) gives R/G 1.25 but G/B 2.09 (blue gone). Next: the high end with blue kept (1 0.7 0.5),
  the night auto-exposure on the fire cores, then the 1:1 pair.
- **SCOPE (user 2026-11-29): "all of our fires ... across the entire game"** + fire spread + charring. Inventory
  started (eafire/fire_inventory_stock.json, generated by an/inv.py over every main / mainta / maintt pak incl. the
  mod's): 95 fire-bearing emitter tiks (Pak0 11, pak1 15, the mod's tey/tex 68, hd_fxfix 1), 92 fire-named shaders,
  47 sprites they draw (cfx_flame, campfire_01 / 03, senn_fire1, sharpflame, fire_ring(2), grenadefire, fireball_pj,
  generalfireball_01, c47_*, emberblast, smoketrail_fire, tehao_candellight_02 ...). Still to add: the mod's scripts
  (burning.scr, firespread, vehicle wrecks / the 3 wreck columns, artillery / grenade tails), map BSP entities, the
  Frontline and Dying Breath converters' fire systems. **Plan for the game-wide roll-out:** (1) the flame SPRITE
  shaders are the lever - re-point each stock flame sprite to the replica flipbook (cut by its aspect, its fps) so every
  emitter that draws it changes at once; per TRAPS T6 a shader NAME override loses, so override whole shader FILES
  (or mint names and re-point the tiks); keep each stock emitter's own numbers unless a type reads wrong; Omaha
  excluded (hzm_waterwet list); (2) pak_fire: `gen_eafire_tiks.REPLICA = True` + `ea_replica.py cuts` (staged, off);
  (3) converters: Frontline / Dying Breath fire systems keep their decoded numbers, flame shaders get the mask and
  (EA) the replica stays off disc pixels; (4) night + day clip of every type. Then 6b fire spread (replica look, grow
  small -> big, 6b's gates), then charring (world decals, object char variants, burn_char on corpses in a spread
  fire; all char art procedural). Not started beyond the inventory.

- **Rounds 45-49 (eag39-eag42, 2026-11-29) - colour and tone: the shoulder was the milk (bug in buglog, smokefire-eng
  06847710).** New tool `fire_tone_stats.py` (per luma band: share, rgb, R/G, G/B, saturation; the ring at 2-32 px from
  the fire mask; far background). At matched scale the ring and background already match xemu (ring 40 / 39, far 16 /
  21): the "lifted background" of round 43 was the old metric, not the picture. What differed was the TOP: xemu has
  30 % of its fire pixels above luma 160 with red clipped at ~249; ours had 9 % and red never above ~190. Both gl2 tone
  paths run the flames through a per-channel shoulder (the grade path clamps to 1 x exposure 0.89 -> ACES = at most
  0.78 of display), so red compressed first toward pale yellow. **`r_hzmFireTone 2` (new default):** masked fire pixels
  are shown as the console showed them - the raw additive sum clamped per channel at `r_hzmFireToneGain` (1.35), no
  curve, no auto exposure - weighted by the FIRE'S SHARE of the pixel (mask red / scene red), so a faint fringe over a
  bright day sky keeps the scene curve (no light ring). Mode 1 / 0 kept. r_globalFog 0 changes nothing (W3): fog is
  not the dimmer. Colour: EA's per-particle range high end `1 1 1` made many near-white particles; `REPLICA_COL`
  (gen_eafire_tiks, flame-sheet layers only, low ends kept) = convfx color high `1 0.7 0.5`, colorend high `1 0.5 0.2`.
  **W1 (engine defaults + that colour) vs xemu:** bright 216 / 219, core 164 / 159, energy 18.4 / 18.8, flicker
  0.060 / 0.066, crisp 0.728 / 0.77, tongue width 0.023 / 0.024, fill 0.145 / 0.154, G/B 1.91 / 1.83, R/G 1.25 / 1.34;
  pops 0. Still apart: R/G (the mid band 120-160 is 1.36 vs 1.48: the console's red clips at the same place, ours
  carries a little more green), the low band (40-80: 31 % of our fire pixels vs 20 % - more faint fill between the
  bodies; structure, not tone), and the camera (our A sits 1.2x wider; xemu's eye is inside our roof).
  **Round 49 (eag42) - R/G pass, ADOPTED X1:** colour high `1 0.62 0.48` (G at EA's low end: no green spread), colorend high `1 0.5 0.2`: (xemu / X1) bright 219 / 214, core 159 / 162, crisp 0.77 / 0.753, tongue width 0.024 / 0.022, fill 0.154 / 0.144, energy 18.8 / 18.0, R/G 1.34 / 1.28, G/B 1.83 / 1.90, flicker 0.066 / 0.049, step 1.50 / 1.53, pops 0. X2 (1 0.66 0.5) within noise of X1. By eye at 1:1 pixels (it49_pixels): the same orange bodies with yellow cores and dark-red structure; what is left is structure (xemu's fewer, clustered bodies vs our longer sheet along each rafter - the framing exaggerates it) and a little flicker amplitude.
  Media: `firesmooth/it47_pair_xemu_K2_W1.png` (matched fire height), `it47_pixels_xemu_W1_2x.png` (nearest 2x),
  `it49_gable_xemu_vs_replica.mp4` (xemu | round 44 | now, 9 s, 60 fps), `it49_pair_xemu_K2_X1.png`, `it49_pixels_xemu_X1_2x.png`.
- **Game-wide roll-out (stage 2, round 48) - staged in pak_fire, not deployed.** `tools/fire_inventory_full.py` ->
  `eafire/fire_inventory_full.json` sweeps every retail + mod pak tik, every BSP entity lump (map-placed fires), the
  mod's scripts / tiks and lists the converter paths: 120 fire-named tiks, **46 on the replica, 74 excluded with a
  reason** (explosions / blasts = the Phase 2 agent's, candles / lanterns / torches, smoke-only, burnt props, sparks,
  build-mode lights, unused). `REPLICA = True`; `ea_replica.py cuts` (LOOK cut 0.12) into pak_fire; the old NV tongue
  textures stay unreferenced. New in gen_eafire_tiks: `map_fires_fx` (models/fx/sustainedFire + t2l4_fire, the same
  fx_1025 template), `stock_fires` (cube_CampFire e2l1, CG4Aglider_Bombed_fire e2l1, adam-firefill / animate inferno(_nosmoke)
  m6l3c-e, firescreen, the m2l3 finale hole fires coop_fin_fire_s/m/big): the flame + base-glow blocks are replaced IN
  PLACE by the EA system under the stock emitter's own kind / tag / name (one system per tik or tag), embers / smoke /
  everything else stock; `mesh_fires` (models/animate/fire.tik, the retail three-plane mesh, -> fire_big 0.9 on a dummy,
  emitters on its idle). The finale tiks are loose in the mod tree: pinned as shadows in fx_pak_manifest.json. Omaha is
  untouched (no Omaha fire tik is in the set). Clips: `firesmooth/it48_alltypes_night.mp4` (m6l2b),
  `it48_alltypes_day.mp4` (m5l2b): 90 s each, 9 shots: small + medium, large + wreck, beam + spread large, map fire + tehao, inferno + t2l4, sustainedFire + cube_CampFire, the mesh fire + adam-firefill, firescreen + finale hole fire, the e2l1 glider (eaf11 / eaf12, round 51 playbacks at SF_AVIQ 85). QA: every type draws the replica (orange bodies, dark-red structure, no white blob); by day orange with the darkening, not cream. Known: the glider's flames sit inside its fuselage from this camera (barely seen); smoke of one shot drifts into the next (3 s clear); the night camera has the lamp post in the middle (same spot as rounds 9-28 for comparability).
  **Converters:** EA 1_11 keeps converter 0.7.67 (FIRE_MASK_TEX + the U11b compensation); the replica never replaces
  disc pixels in the player's pak. Frontline: its additive fire sprites carry no `qer_hzmFireMask` yet - recipe:
  flpfx.write_sprites emits a `_fire` variant (additive + the keyword) for offsets used by templates matching /fire/i and
  not /exp/i, emitter_tik picks it; FIDELITY entry as engine-difference compensation; re-convert + byte check. NOT done.
- **Living fire + charring (stages 3-4, round 50).** firespread.scr (still staged in proto/, NOT in the mod tree: its
  look needs the unshipped smokefire-eng renderer / cgame and the staged pak_fire / pak_p1 layers - shipping it alone
  would spawn tiks the shipped pak does not have) gained: `fs_mapSources` (map-placed fires are spread sources,
  matched on the BSP model path; coop_fireSpreadMapFires 0 = off), `fs_char` (a burnt-out fire drops one coop_char decal;
  one that grew to m / l also leaves a CHAR LIGHT, coop_fs_charlt.tik = a NEGATIVE dynamic light that soot-darkens every
  surface near it - ground, walls, crates, hay, wrecks, bodies; ring of coop_fireCharMax 6), `fs_corpses` (a body
  lying in an m / l fire gets burning.scr::burn_corpse: flames, the char skin, the smoulder; needs coop_burn >= 1; runs
  in modes 1 and 2). The actor sweep now runs in mode 1 too. Decal art `tools/gen_char.py` (procedural: charcoal core,
  ash drifts, singed ring, lobed outline; QA sheet `H:/hzm_work/smokefire/char/char_sheet.jpg`). cgame (smokefire-eng
  44db90dc): coop_char* marks pick a variant, rotate, live coop_charTime 300 s, cap coop_charMax 24. **Round 50-53 results** (merged build sfvs_build = volsmoke-eng + smokefire-eng 44db90dc, scratch merge clean): fs29 m5l2b street (stills `runs/fs29/SC`, sheet `media/firesmooth/it50_spread_street_sheet.jpg`): one ignition grows s -> m -> l on the replica look, spreads to 8 fires in ~35 s, all out by ~105 s; 8 `FIRESPREAD char` lines, the ring reused slots 1-2; no script error; the wall beside the burnt patches reads darker after (diff of t 0 vs 105 s). fs30 / fs32 m3l3 church: the lit German burns (burning.scr mode 2, replica torso) and dies; burning.scr already chars him, so fs_corpses correctly skips him - **the fs_corpses path itself (a body killed otherwise, lying in a spread fire) is NOT yet exercised in a capture.** coop_burn 1 in a variant's sets did not stick (BURN on mode 2: the cfg default execs later). Charring before / after on one camera (m6l2b bench): `it52_char_before_burning_after.jpg` (char light -0.32 / 170 u: bench -15 % luma, snow -3 % - too weak at night) -> round 53 at -0.55 / 200 u, camera on the spot: round 53 (-0.55 / 200 u) darkened the spot 10 %, round 55 (-0.9 / 210 u, `it55_char_before_burning_after.jpg`) 15 % - **but REJECTED: the negative light turned a pine trunk WHITE and drew a red-yellow rainbow streak on another** (negative lighting through the tone pass). fs_char now spawns no char light by default (coop_fireCharMax 0); it needs an engine char-light type whose darkening is clamped at zero light. **The burnt-ground decal does not show yet** (rounds 53-55): the carrier particle's alpha 0.01 made a 1 % mark (fixed to alpha 1, scale 0.01, bug log) and it still did not appear on the m6l2b snow - next: check whether the drop reaches CG_ImpactMarkSimple / which terrain surface it hits (a decal that drops on terrain under snow may need r_marksOnTriangleMeshes like bug-11761), and test on BSP ground first. **Stage 4 status: corpse char works through burning.scr (its own burn_char on a man burnt in the fire); ground char and prop char are NOT working yet.** Next for props: decals on world surfaces only reach brushes; crates / hay / wrecks that are static models need the engine char light done right (clamped).

- **Rounds 56-60 (coordinator 2026-11-29: structure, Frontline mask, spread look, charring).**
  - **Structure (eag43-45, it57_structure_xemu_X1_S6_S8.mp4):** the decoded levers do not make xemu's fewer bodies. EA's own
    grouping at our rate (60 x 4, 30 x 8 vs the converter's 15 x 16): within noise of X1 (tongues 11.5-11.7, crisp
    0.73-0.74) - without clustering a burst's particles are spread along the whole line anyway. Clustered bursts
    (`convfx cluster` 0.15-0.4, fewer bigger bursts, with harder fringe cuts) bring tongues per row to 5.3-8.5 (xemu 6.4)
    and the width wobble to xemu's (0.042 / 0.040) but every one loses crispness (0.44-0.59 vs 0.75): overlapping tongues
    sum smooth, and 7.5 x 32 turns into soft yellow blobs. A tighter emit box across the rafter (x0.45, S6) keeps crisp
    0.72 at 10.5 tongues. By eye all are close; the remaining sheet-vs-bodies gap is mostly the VIEW (xemu sees the
    rafters nearly end-on, our camera side-on). **Nothing adopted** (X1 stays; S6 is a deviation from the decoded box for
    a small gain).
  - **Frontline fire mask (FIDELITY S19, commit 60140218):** flpfx `_fire` / `_addfire` shader copies + qer_hzmFireMask for
    fire templates (and 1_3 record 780). Byte check by full re-conversion, mask vs FL_FX_FIREMASK=0
    (H:/hzm_work/smokefire/conv_flmask/diff_1_1.txt / diff_1_3.txt): 1_1 2143 / 2148 identical, 1_3 1851 / 1860; only
    the fire tiks' sprite names and the pfx shader file change. Note: FL systems are all alpha-blended in our conversion
    (blend byte 0 / 2, never 1), so the mask is on the alpha-blended copies. Explosion fire bodies are included (the
    original had no bloom). Not re-converted into the live install.
  - **Spread look (fs36 / fs38, it60_spread_grass_verge_char.mp4, it58_street_firebreak_sheet.jpg):** grass burns as a LOW,
    WIDE band (coop_fs_fire_g_s / g_m: the small fire's flames in a 2.2-3.4x wider, 0.3x lower box, no lift, unlit);
    wood and hay start as that band and build up to m / l. Firebreaks by SHADER NAME (tools/fs_firebreaks.py ->
    proto/coop_mod/firespread_breaks.scr, every campaign BSP: stone, cobble, road, pave, brick, gravel, metal, water ...),
    checked BEFORE any fuel zone: the it50 street with the test hay zone now never ignites (the cobbles stay clear); on
    the m5l2b verge the fire creeps over the grass in low bands and stays off the road.
  - **Charring:** the burnt-ground decal now drops for real (the carrier used `velocity 0 0 -600`, but `velocity` is a
    SCALAR forward speed - it never moved; now `randvel 0 0 -600` + accel; NB the mod's blast tiks use the same scalar
    form - for the Phase 2 owner to check) and drops when a fire reaches m (the patch is there while it burns). Prop /
    everything char: **smokefire-eng 0becdf0d, the CHAR pass** - an all-negative dlight is collected, not lit, and the
    HDR scene is MULTIPLIED by 1 - strength x falloff from the depth buffer before fog / bloom / tone (can only darken,
    sky untouched; the global-fog program in a new mode, no uniform-table change). it58_char_before_burning_after.jpg:
    the burnt spot by the m6l2b bench goes 57 -> 25 luma, no whitened trunks or streaks (round 55's negative light). On
    the verge the overlapping spots (6, -0.6 over 220 u) read as one large dark burnt area - maybe strong; tune
    CHAR_LIGHT / coop_fireCharMax on the user's look. Still open: the fs_corpses path in a capture.

- **Rounds 61-69 (coordinator 2026-11-29: camera proof, object char, blast scorch, corpse).**
  - **Structure PROVEN to be the camera (eag46-48).** xemu's eye (348 -1811 -467) found by landmarks (A-frame at 0.81 of
    the 4:3 width, 0.39 of the height, rubble, house, moon): view yaw 8, fov 90 on 16:9 = xemu's ~60 deg vertical, the
    4:3 centre crop is its frame; r_znear 48 cuts the settled roof slab the eye sits in. From there (xemu / replica at
    tone gain 1.15): tongues per row 6.36 / 6.13, width 0.024 / -, fill 0.154 / 0.138, crisp 0.77 / 0.76, core 159 /
    160, bright 219 / 222, flicker 0.066 / 0.067, aspect 0.69 / 0.63 - the "sheet vs bodies" was the side-on camera.
    The same view showed the old gain 1.35 too hot (energy 1.31x): **r_hzmFireToneGain default 1.15** (smokefire-eng
    63e09d20). Left by eye: the end-on left leg reads a little yellower at its core; the alpha-tested tree behind the
    gable speckles (not fire). Media: `it67_gable_from_xemu_viewpoint_g115.mp4`, `it67_pair_xemu_vs_replica_same_view_g115.png`,
    first take `it64_*`.
  - **Blast scorch: NOT broken, nothing changed.** With real explosions (f1grenadeexplosion + explosioneffect grenade /
    heavyshell; a `*_base` tik spawned alone draws nothing) the shipped pak already leaves both scorches
    (`it68_blast_scorch_before_after_6000.jpg`: before = shipped, after = `randvel`, the same marks). The blast scorch
    comes through a path that does not need the carrier to fall; the 39-file edit was reverted. (The burnt-ground
    decal's own carrier did need alpha 1 - round 54 - and the fall is kept.)
  - **Object char (smokefire-eng 35c85792, char pass v2).** Horizontal falloff around the spot, strongest at the base
    (fades over 160 u of height), upright faces full strength, flat ground 35 % (it has the burnt decal); overlapping
    spots MERGE (radius grows to at most 1.6x, strongest strength) instead of multiplying. m6l2b
    `it69_object_char_before_burning_after.jpg`: the crate, the cart, the ammo crate and the bench next to a large fire
    come out scorch-dark, the ground shows the ragged burnt patch, no black blob, no whitened trunks. Verge retake:
    `it69_spread_verge_char_v2.mp4`: no more near-black field where the grass fires overlapped - now the burnt grass reads only faintly (ground 35 %, the small grass decals are hard to see at 500 u); tune upward on the user's look if wanted (gen_eafire_tiks CHAR_LIGHT, the shader's 0.35).
  - **Dead body in a spread fire:** **captured** (fs47, `it69_corpse_catches_in_spread_fire.jpg`): a German killed by a non-fire hit (dev `coop_fireIgniteAIKill 1`), the fire lit beside him spreads, 16 s later `FIRESPREAD corpse 825 in 1` -> `BURN corpse ent 825`: the body takes burning.scr's flames, char skin and smoulder. Fix on the way: the catch radius is a body-length beyond the damage radius (m 110, l 160 u; the fire had landed 128 u from the body). Dead actors were always in the sweep - the round 63 miss was distance.

### Ship list for v1.10.93 (coordinator 2026-11-29)
**Nothing of the fire work is in the mod tree's shipped paks or deployed today.** What .93 could take, as a set (the
paks depend on the engine; shipping one without the other draws the old look or ignores the new lines):
- **Engine, smokefire-eng (client only: renderer_opengl2 + cgame), merges clean with volsmoke-eng:** fire mask
  (`r_hzmFireMask 1`), fire tone 2 (`r_hzmFireTone 2`, `r_hzmFireToneGain 1.15`), day darkening (`cg_hzmFireDarken -1`,
  `cg_hzmFireDarkenK 0.5`), convfx extensions (`cg_hzmConvFxAll 1`, entityaxis / pulse / cluster), flipbook cross-fade and
  random phase (`r_hzmFlipBlend 1`, `r_hzmFlipRandPhase 1`), burnt-ground marks (`coop_charTime 300`, `coop_charMax 24`),
  char pass (`r_hzmCharLight 1`, `r_hzmCharGain 1`). Needs the merged (volsmoke + smokefire) build like the sfvs test
  build, and the exe / game / cgame / renderer set deployed together per TRAPS T10.
- **coop_fx pak with layers p1 + fire** (`gen_fx_pak.py build --layer p1 --layer fire` into the mod tree): the replica on
  every fire type (46 tiks), the stock / mesh / finale overrides, the burnt-ground decals. Not yet built into the mod tree.
- **Converters (ship with the engine + an HZMCONV_VERSION bump, then re-convert):** EA 0.7.67 fire mask + U11b
  compensation; Frontline flpfx fire mask (FIDELITY S19).
- **STAYS STAGED: fire spread** (proto/coop_mod/firespread.scr, firespread_breaks.scr, wind.scr). The 6b route checks
  (maptest walk of every required route with spread forced on, escorts, no blocked objective) have NOT run, so per the
  coordinator's rule it does not ship, not even visual-only. When it does: `coop_fireSpread 1` (visual), coop_fireSpreadMax
  10, coop_fireSpreadTotal 120, coop_fireSpreadDisc 0, coop_fireSpreadMapFires 1, coop_fireChar 1, coop_fireCharMax 6;
  hooks in main.scr (wind + firespread init) and fxwreck.scr (source) as fs_testpak.py applies them.
- Not decided by me: whether .93 takes the engine + paks at all (it is a large visual change the user has seen only in
  clips); the user's install also needs the matching exe (T10).

## 7. Texture sourcing and licences

- **Default: our own renders.** Blender (GPL; outputs are ours) Mantaflow smoke/fire + Cycles volume, and the fx_1025
  procedural tools (`procfire.py`, `procsmoke.py`, `flipbook.py`, `mk_fx.py` in `fx_1025/tools`). Render emission and
  density separately so the fireball's dark shell and bright core can be graded independently; render each smoke set
  with a top light so the billows have form even with flat sprite lighting.
- **CC0 only if a specific asset's CC0 deed is verified and recorded** in `CREDITS_FX.md` (source URL, deed, date). No
  "free for use" packs without a licence file, **no asset from any other game** (HLL included), no AI-generated texture
  from a model trained on unknown data without the user's OK.
- Disc missions: converter output only (section 6).
- QA every sheet for clipping, seams at loop wrap, square embers, tan/cyan cores, frame-0 brightness (fx_1025 found all
  of these) - memory `no-ai-slop-visual-qa`.

---

## 8. Risks

| risk | where | mitigation |
|---|---|---|
| intensity overshoot (third time) | gun smoke, impacts, columns | same counts/alpha for muzzle + impacts; user checkpoint per round; presets |
| pak-order loss again (D1 class) | every new tik | build-time winner check over the live stack |
| shader rule confusion (last wins, not first) | overrides | new names for new art; winner check covers shaders too |
| gl1 shader load failure | `nosoftparticles`, any new stage keyword | new keywords only as `qer_*`; gl1 boot + one map |
| look change of all sprites | sort fix, grid lighting gate | own cvar, default old until signed off |
| dlight starvation | fires vs blasts vs muzzle | priority, cap fx at 12, `noshadow` on fires |
| overdraw / fill rate on mid GPUs | wreck columns, smoke banks | caps, LOD, soft fade near camera, test at high resolution |
| VRAM / first-use hitch | 512 px 64-frame sets | DXT5 precompressed, precache spawns, 256 LOD set |
| capacity family | sprites, haze | raise nothing; if ever raised, build break in the same commit (T4) |
| disc footprint drift (modern effect bigger / longer than the original) | FL/EA | converter self-check (>1.5x fails), three-column proof vs xemu, `coop_flDiscFx` / `coop_eaDiscFx` A/B |
| parallel sessions | shared engine/mod trees | check mtimes, buglog ids, branch per phase; worktree sessions cannot edit mod/engine/buglog - stage fixers in `docs/proposals` |
| public servers block deploys | release | coordinate the release window |
| release strip deletes fx sources again (D0) | `split_tex.py`, release commits | exclude fx tiks from the strip; winner check in the release gate |
| binary set mismatch | new tik keywords, haze format, wind | ship cgame/gl2/game.dll together; prefer cvar/command/keyword designs (no API bump) |
| incremental cgame build silently falls back to the GOG DLL | engine phases | hash-check the deployed DLL and grep it for the new strings (bug-fx1025-5, prefs) |
| Omaha regression | VSS/linger retargets | Omaha excluded; tinted emitters keep mean brightness; m3l1b in perf runs |
| camera shake stacking / ADS aim divergence | shake | own offset, ADS scale, suppressed during earthquakes, default 0 |

---

## 9. Decisions for the user (before any code)

1. Approve the order (Phase 0 -> 1 -> 2, Phase 3 only if wanted)?
2. M18: should the thrown M18 show any smoke besides the yellow marker plume (D5)?
2b. Omaha (m3l1a/m3l1b): stay excluded from the new smoke art (default), or include?
3. Retail tiks that say `spritegridlighting` will become lit (D7) - OK after an A/B?
4. Camera shake by distance: wanted, and how strong (HLL is strong)?
5. Wreck columns lingering minutes: cap 3 full columns on high - enough?
6. ~~Disc missions: colour over life~~ - superseded 2026-11-24: modern visuals on the original's events (section 6).
7. A mid-range test machine available, or accept the high-resolution fill-rate proxy?

---

## 10. Vetting record (2026-11-24)

Two independent read-only reviews, each given the plan and the code/history, not the conclusions:

- **Engine / renderer lens** (eng-hotfix13661): confirmed the 64-frame cap, fixed sprite UVs, per-start-time draw split,
  first-come `MAX_DLIGHTS`, the `nosoftparticles` gl1 failure, the VSS sprite lever and D7. Corrected and folded in: sort key
  (squared, clamped, order-only; the two-bucket fix was wrong), D6 (needs `GL_SRC_ALPHA GL_ONE` + `alphaGen vertex`), shadow-view
  sprites starving the main view (D9, moved to Phase 0), `viewkick` is recoil and cannot be reused, explosion messages miss
  tik blasts, haze depth needs a 5th component, wind is a velocity target, `r_softParticles` is not a live-A/B precedent,
  `re.RemapShader` gives a live texture A/B, `MAX_DRAWIMAGES` (D10), binary coupling. Re-rated: random start, haze depth,
  camera shake low -> low-med; wind -> med; per-corner lighting -> med; sort -> med-high; atlas+crossfade -> high.
- **Project history lens** (buglog, TRAPS, DECISIONS, prefs, FEATURES, OPEN): found D0 (fx_1025 sources deleted by
  `1a4cddf50`, verified with `git show --stat`), widened D1 (split_tex root; shipped-set winner check; snow-grenade flash
  regression; D1 is a look change), D5 reframed (bugs 1847, 2201, 484), D7 vs bug-10524, Omaha exclusion (bugs 2201, 2529,
  3481, 3477), disc missions' neutral display chain and `HZMCONV_VERSION`, camera-shake stacking (bug-2204) and the rejected
  "too cinematic" variants, cvar archive trap (T7, bug-1200), presets folded into the existing row (bug-3484), fixes-pak
  fragility (bugs 11370, 11328, 4149, 1892, 1893), `corona_util` excluded (bug-2946), shader-priority wording (bug-2485),
  engine baseline `rel-1.10.38-engine`, records missing for fx_1025, testing discipline.

Open after vetting (needs a measurement, not more reading): which `grenexp_base` actually loads (D1), what darkened
bug-10524's snow cards (D7), whether FL `flupscale.py` already upscales `textures/fl/<level>/pfx`, and the real
`IMAGECAP` headroom on e3l4 / t2l4.
