# Feature records moved out of FEATURES.md

Moved 2026-12-21 (v1.10.110 budget prune), verbatim. Both still in the code.

## Ragdoll physics (v1.4.0 opt-in, v1.4.1 ON by default) - SHIPPED, NEWEST SYSTEM

`cg_ragdoll.c`, client-side. A Verlet solver over the character skeleton: 18 angular joint
limits, world and brush-entity collision, per-bone collision radii, and a settle branch in
which the **authored death animation owns the fall and physics owns the landing** - which is
what stopped bodies looking like dropped puppets. Shoot a corpse and the struck limb moves and
KEEPS where the bullet put it (`coop_ragdollStick`, bounded by `coop_ragdollStickMax`);
explosions vary per limb rather than translating the whole body.

Hard-won ragdoll lessons (Verlet impulses, torso twist, wall latch, why the default flip needed no migration, TRAPS T7): [`archive/features-ragdoll-lessons.md`](archive/features-ragdoll-lessons.md).

Status: `SHIPPED` and on by default, but the least-settled system in the mod - odd poses and
occasional over-spin are expected. `coop_ragdoll 0` reverts to retail death animations cleanly.

## AI maneuver mover (AI section)

**AI maneuver mover** — `SHIPPED-CODE-DISABLED`. Every 2 s, engaged flank/cover troopers do
`enableEnemy 0` → lateral `runto` → reengage. Bot-measured: repositioned 0.1 → 1.7 (m1l1) / 3.1
(m2l1), avgDist 43–63u → 147–240u = **17–31× more repositioning**. Gated by the same `coop_aiDynamic`
at `main.scr:250`. ⚠️ Previously recorded `SHIPPED-VERIFIED` — but it was verified **only by the bot
rig, which sets the gate cvar itself.** It has never run for a player. Also: bug-1069 found it had a
silent parse error, so every *earlier* "enemies don't move" measurement was reading a dead script.
*Anchor:* `coop_mod/aimaneuver.scr`.

## AI records moved 2026-12-21 (v1.10.110 budget prune, second batch), verbatim

All four still in the code, gated by cvars no shipped cfg seeds.

**AI dynamics — global enemy personality** — `SHIPPED-CODE-DISABLED`. Root cause it addresses:
MOHAA's default combat think is `THINK_TURRET` (plant and fire) and `THINK_COVER` needs authored
cover PathNodes coop maps lack — enemies were stand-and-shoot turrets. Applies an aggr/cover/flank/
prone role roll to **base map** enemies. Measured: baseline none=35 → aggr=17/cover=12/flank=6/none=0.
Master cvar **`coop_aiDynamic` — seeded in no shipped cfg** (`main.scr:247`). *Anchor:* `aihandler.scr::actorHandler`.


**AI squad brain + last-known-position search** — `SHIPPED-CODE-DISABLED`. SB1 greedy-clusters live
Germans (~900u) and finds a shared threat; SB2 alerts un-engaged cluster members; SS1/SB4 advances a
German that lost its target to `coop_lastKnown` and sweeps. Verified *firing* on m1l1 (5–7 clusters,
33 alerts/run, 13 search moves/run). Cvars `coop_aiSquad`, `coop_aiSearch`, `coop_squadDensity` —
**none seeded** (`main.scr:255`). *Anchor:* `coop_mod/aisquad.scr`.


**Squad morale break** — `SHIPPED-CODE-DISABLED`. A force whittled below `coop_moraleFrac` (0.5) of
peak makes engaged survivors falter (~70%, forced retreat) or berserk (~30%, aggr charge); one
reaction per actor, 4/tick cap. Verified firing on m1l1 (peak 21→12). Cvars `coop_moraleEnable`,
`coop_moraleFrac` — **not seeded** (`main.scr:257`). *Anchor:* `coop_mod/morale.scr`.


**AI tactical retreat under fire** — `SHIPPED-CODE-DISABLED`. Mid-HP band or pain-streak triggers
`enableEnemy 0` → `runto` ~500u away → reengage; crash-safe upright `runto` only,
concurrency-capped. bug-1104: the engaged-check required `self.enemy`, a formal target lock scripted
damage never sets, so it never committed — fixed with a nearest-living-player flee-from fallback.
Cvar `coop_retreatEnable` — **not seeded**. *Anchor:* `wounded.scr::coop_checkTacticalRetreat`.

---

# Moved from FEATURES.md on 2026-12-25 (full text; the short entries there are the current state)

## Gun Bracing, v1.10.33 quick update

Both records moved verbatim to [`archive/features-dated-2026-08.md`](archive/features-dated-2026-08.md) (2026-11-22). Both still ship; neither is superseded.

### Modern scope view - bug-3462, VERIFIED IN HARNESS 2026-10-12, NOT RELEASED (engine `scopes-next` 17e118ad)
Every rifle scope (not binoculars) gets its optic's reticle (8 optics / 15 weapon names; `docs/tools/gen_scope_reticles.py`
builds `zzzzzzzzzz_coop_scopes.pk3`), its real magnification (client fov only, `cg_scopeTrueMag`), an eased scope in/out
and a scope shadow; gl2 adds the `RB_HZMScope` lens pass, housing flat black (`r_ppScopeOuter 1`; below 1 = the old
blurred share that read as a grey smudge). gl1 / no post chain: opaque 2D masks. No pak or `cg_hzmScope 0` = retail,
whole. Its rifles never run the iron-sight ADS view. Frame generation steps aside while scoped (the reticle quad).
Evidence + harness: `docs/proposals/scopes_2026-10-05/` (`tools/run_scopes2.py`, `media/v2_*`).

**Medals & Badges** — `SHIPPED-UNVERIFIED` (2026-08-07). New Service Record tab, 12 campaign-wide
meta-achievements (one per category + a "complete everything" capstone) purely DERIVED from the
challenge system's own `coop_chalD_<cid>` flags — no new stat tracking, no risk of drifting from
what challenges.scr already knows. `coop_mod/medals.scr::medal_checkAll` runs after every challenge
completion (`chal_grant`) and on load (`chal_ensure`); persistence and toast notification both reuse
challenges.scr's own mechanisms verbatim (`coop_medals_<id>` cvar + file, `chal_notify`). 3×4 icon
grid, each medal a procedurally-drawn ribbon+medallion (PIL, no external assets) with a dark
lock-scrim overlay (`coop_uiML<i>`) until earned. ⚠️ Two deliberate scope cuts, flagged to the user
rather than silently shipped: placeholder art, not the real WW2 medal photography originally
envisioned (needs a verified-public-domain sourcing pass); name+description are always visible
rather than hover-only (same tradeoff as the challenge rows below). *Anchor:* `coop_mod/medals.scr`;
`docs/tools/gen_service_record.py`'s `medals_page_bg`/`draw_medal_icon`.

**Service Record / challenges** — `SHIPPED-UNVERIFIED`. 299 challenges in 11 categories including
90 per-weapon (45 families × 2 tiers sharing one `wpn_<id>` stat). Two surfaces: an in-game live panel
hard-capped at 18 rows, and a paged disconnected menu. **Tab strip reorganized 2026-08-07 (v1.2.2):**
23 category tabs collapsed to **9**, with the 5 weapon categories sharing one WEAPONS tab and a
wraparound pager (`Page x/y` + both arrows always emitted at fixed x, so every page is laid out
identically). `catspec` carries a 5th "tab group" field; `catGroups`/`groupPageIdxs` are built in
catspec order. Last-known progress bridges via archived
`coop_uiB<i>`/`coop_uiN<i>` — ⚠️ **never seed those in autoexec (wipes last-known progress).**
⚠️ bug-461: tabs must flip `enabledcvar` cvars, **not** `popmenu;pushmenu` (`MenuManager m_lock` drops
the push). Reward ("Unlocks: X") is a HOVER reveal (2026-08-07, bug-1532) — not baked into the row at
all, after three earlier same-night attempts to share the row with the description all fell short.
Hovering the row (the same `pinbtn<gi>` Button that already covers it for click-to-pin, since it's
already the frontmost widget receiving mouse events there) swaps in a small pre-baked PNG via
`hovershader` (`textures/mohmenu/coop_sr_reward/r<gi>.tga`, `gen_service_record.py::bake_reward_hover`).
*Anchor:* `coop_mod/challenges.scr`; `ui/coop_sr.urc`; `docs/tools/gen_service_record.py`.

⚠️ **The row checkbox is `pinbox<gi>` + `pinmk<gi>` — an always-drawn `emptybox.tga` and a
`filledbox.tga` marker gated on `coop_uiP<gi>`. Do not "improve" this pair.** Six attempts at adding a
green completion tick (a `coop_uiD` marker, then a single `coop_uiC` shader-path box carrying all three
states) each replaced this working widget and each shipped worse: ticks on every row, then boxes that
did not appear until CLEAR PINS was pressed and no longer repainted on click. All six were reverted
(bug-1544, bug-1546). The root cause was never the widget — `CL_SyncSR_f` (`coop_srsync`) does not
execute from the disconnected menu, so every fix placed inside it was inert; see
[TRAPS.md T3](TRAPS.md#t3). Anything that must run on that menu belongs in `CL_Init`, which is proven
to run, or in `exec` + `seta` builtins (which is why CLEAR PINS works). **A completion tick is still
wanted — but it must be built alongside the working box and seen to render before the box is touched.**

**Named-NPC trilogy skins** — `SHIPPED-UNVERIFIED` (2026-08-07, bug-1521). 11 campaign characters
(Ramsey, McMartin, Johnson, Cappy, Hildebrandt, Wilson, Captain Ike, Claus, Burton, Gobbs, Whittaker)
ported from their retail AI-actor `.tik` into flattened `models/player/*.tik` armory skins, each gated
on a real survival/completion condition from the owning map's own script state (not invented). A skin
must be in all three of `helmet.scr`'s `coop_armorySkins[]`/`coop_cosmeticGatedTok[]` and `lobby.scr`'s
`coop_lobbySkins[]`, or the unlock has no effect. Richards + McDevitt share Ramsey's exact model, left
on their generic reward. ⚠️ A separate audit (`task_569adfb0`, not yet run) found ~48 *older* challenge
rewards pointing at `models/player/*.tik` paths absent on disk — unrelated, unfixed.
*Anchor:* `coop_mod/challenges.scr`; `gen_service_record.py`'s `REWARD_NAMES` for display names.

**Pinned challenges** — `SHIPPED-UNVERIFIED` (2026-08-04). Up to **five** challenges per player,
shown in-mission under the Secondary Objectives with live `x/y` progress and a checkbox that ticks on
completion. The left-edge **quarter-progress popup** (mini HD bar + title + N/T, 25/50/75% milestones,
3.5s fade) is gated to the player's pinned set only (`chal_pin_isPinned`, 2026-08-07 — was every
in-progress counter challenge, which let unrelated weapon-kill counters compete for the same slot).
The checkbox itself is now clickable too (2026-08-07, second Button in the same gutter, lower
ordernumber than the marker so it always wins the click), and a standalone `coop_pinCount` Label
("N/5 Pinned", `docs/tools/gen_service_record.py`) sits in the screen margin outside the panel, kept
in sync by both the connected path (`chal_pin_push`) and the disconnected one (`CL_PinToggle_f`,
`code/client/cl_main.cpp` — required an `openmohaa.exe` rebuild, cl_main.cpp isn't in cgame.dll).
A completed challenge can't be pinned (bug-1537) — three independent layers (`chal_pin_toggle`,
`CL_PinToggle_f`, and `chal_pin_byIndex`'s import-time force-unpin) each refuse it on their own, plus
`chal_grant` auto-unpins on completion — and shows a green checkmark in place of the pin checkbox
(`coop_uiD<gi>`, archived so it survives to the disconnected menu).

**Armory unlock-gate closes the native MP options menu** — `SHIPPED-UNVERIFIED` (2026-08-07). Retail
`ui/multiplayeroptions.urc`'s "Allies Player Model" button set `dm_playermodel` directly (`cl_ui.cpp:3512`),
blind to the Armory's unlocks; `manageAliveSpawning` healed the skin back, so the menu "granted" skins
that silently reverted. The mod overrides that one `.urc`: only that button changes, to `exec
ui/loadout/open.cfg`. *Anchor:* `ui/multiplayeroptions.urc`. **Pins are per player throughout** — held
in `self.flags["coop_pin1..5"]`, saved to that player's own `coop_pins_<id>.dat` and pushed with a
per-player `stufftext`; nothing is a `level.` var, so two players keep separate lists. Storage is
**cids, not catalogue indices** — file order means inserting one `chal_def` would re-point every saved
pin (bug-1362), so `chal_def` maintains `level.coop_chal_idx[cid]` for reverse lookup. **Two pin
surfaces**, both per player: the lobby Service Record (click a row) and the disconnected menu (invisible
full-row Buttons emit `,cp<catalogue index>` on the name bus token 47; the client cannot know cids so
the server resolves the baked index). Sixth pin refused with a prompt. In mission: Esc > SERVICE RECORD (same menu).
Server-side changes are mirrored into the client slots (bug-13570). *Anchor:* `chal_pin_*` in `coop_mod/challenges.scr`; generator
`docs/tools/gen_service_record.py` (never hand-edit `ui/coop_sr.urc`).

**MP armories (coop-clone)** — `SHIPPED-UNVERIFIED` (visual render playtest-gated). Generated MP-only armory
screens (Allied/Axis) + rosters, the live dispatcher (`mp_armory.scr`: name-bus poll, unlock/ban validation,
spawn-edge kit, auto-deploy, bot branch), defaults screens, side picker, and
engine hooks E1-E6 (`coop_mpRun`-gated, in `ENGINE_MP_HOOKS`; coop untouched — see ENGINE.md). **Rebuilt to the coop
loadout** (`gen_mp_armory.py`): each armory + appearance panel carry the **3D character viewer**, a clone
of `coop_loadout.urc` with per-side cvars (`coop_mp<side>_Char/Helm/Prev/CharSpin/CharAnim`);
a weapon tile sets the hold pose (`coop_hold_*`, not the `coop_lo*`-banned idle), a skin/helmet tile updates
the model (paths parsed from `mp_cosmetics.scr` so a preview can't show what the server won't wear).
**Cosmetics are marker-free** — they ride the userinfo carry alone, so ONE appearance panel
works in-match AND **disconnected from Multiplayer Options** (defaults screen gained APPEARANCE); the server
enforces the earned gate at spawn (`mp_cosmetics.scr::apply` checks `cosUnlocked` on the carried id —
bug-2633, closing the userinfo bypass). **No vstr.** **2026-09-20**: modern **Team Select**
(`ui/SelectTeam.urc`/`ObjSelectTeam.urc` — Allies/Axis + Spectate + faction icons; overrides stock, all
entry points incl. pause menu → loadout) and **loadout re-open redisplays saved state** (bug-2777: finish
`ACTIVE:` label, persisted cosmetic name, 3D preview shows saved skin/helmet via `mp_preview_defaults`).

**MP Service Record (coop-clone)** — `SHIPPED-UNVERIFIED`. `ui/coop_mp_record.urc` rebuilt as a **generated
progression ladder** (`gen_mp_armory.py::record_urc`; thresholds parsed from scripts): rank, each class
with live `coop_mpCnt_<class>` / the N-kill unlock
+ an **UNLOCKED badge** (`enabledcvar coop_mpUnlockC_<class>`), plus the cosmetic ladder.
progression ladder** (`gen_mp_armory.py::record_urc`; thresholds parsed from scripts; counts persist
only since bug-10912): rank, each class with live `coop_mpCnt_<class>` / the N-kill unlock
+ an **UNLOCKED badge** (`enabledcvar coop_mpUnlockC_<class>`), plus the cosmetic ladder (answers "progression
not clearly defined").

**Allied squad survivability (downed-not-dead)** — `SHIPPED-UNVERIFIED`. `coop_mod/allysquad.scr`.
Several retail missions fail when their allied NPC squad is wiped (t2l1's `check_squad_death`), a rule
balanced for **one** player while this mod duplicates enemy spawns by player count — the same three
~100hp NPCs face 2-4x the opposition they were authored against. Two paired changes: health scales on
the same axis enemy counts do (`coop_allyHealthMult`, per extra player), and at zero an ally goes
**DOWN** instead of dying — parked at 1hp with `nodamage` (never 0: bug-1323, an entity at <=0 that
never ran its death is unkillable), `disable_ai`, and playing the **player's own** DBNO animation
(`coop_dbno_collapse` -> `coop_dbno_idle`, shared anims). Findable by the `dbno.scr` medkit + glow, the cgame
overhead star (`+coopboss`) and an announcement. Revive = proximity, free. `coop_allyBleedOut` 120s, `coop_allyDownAt` / `ReviveDist` / `ReviveFrac`.
A down ally is still `isAlive`, so the retail wipe check does not fire while anyone is recoverable —
which is what made it safe to take the blast shield off.

**Crewed AA emplacements** — `SHIPPED-UNVERIFIED`. All three placeable AA guns now carry an
animated gunner, and the two mannable ones **yield to a player**: the moment someone mounts, the
cannon takes an owner, the script stops firing and the crewman is removed; both return on dismount.
The crew is deliberately **theatre** — there is no mounted-gun think for a flak (only
`machinegunner` mounts a `TurretGun`, and the crewed flak in the Breakthrough maps is scenery whose
actors carry `type_attack "turret"`, the ordinary hold-your-post think). Retail solves it the same
way: e2l1's `FlakGunSetup` `disable_ai`s the crew, poses them, and lets the script aim and fire.
Two mechanisms make this work at runtime: `QueryTurretSlotEntity 0` returns the cannon the base
TIKI's `spawnturret` created (a runtime cannon has no BSP targetname — retail uses the identical
idiom at `aaguns.scr::FlakGunSetup`), and the poses `flak88_driver` / `aagun_driver` live in
`models/player/base/anims_shared.txt`, which **every** human model shares, so no per-model animation
check is needed. Crew placement is cvar-tuned rather than guessed — `coop_aaCrewFwd` /
`coop_aaCrewSide` / `coop_aaCrewUp`, seeded nowhere, starting guesses 20 / 0 / 8, all scaling with
build scale. ⚠️ `startyaw` is re-stated after `.angles` because `m_fStartYaw` is captured when the
turret is *placed*. Each emplacement now costs gun + cannon + crew against the entity pool.

**Placeable AA emplacements** — `SHIPPED-UNVERIFIED`. Three distinct guns, and the distinction is
the whole point (bug-1581): `flak_emplacement` is the **AA-campaign 88**, a `VehicleTurretGun` with
**no seat** that the script aims and fires (`flak88turret.tik` is the only flak model carrying
`fire_scripted`); `aagun_emplacement` and `flak88_manned` are the **Breakthrough** guns from e2l1's
glider drop — the Flakvierling quad-20mm (`P_aagun_base.tik`, `$aagun1/3/5`) and the Flak 88
(`P_flak88.tik`, `$aagun2/4/6`) — both `FixedTurret : VehicleTank : Vehicle`, which is the class a
**player mans**. Each mannable gun is a single spawn: its base TIKI carries
`spawnturret 0 "statweapons/P_*_cannon.tik"` in its own init block, so the cannon attaches and its
slot opens from the TIKI at spawn — the reason this is safe at runtime, where a later `$ent model`
swap would never re-run `OpenSlotsByModel`. No usability wiring is needed (`m_bPlayerUsable` defaults
true, `vehicleturret.cpp:228`); e2l1's extra script exists to *restrict* them. Models live in
`mainta/pak1.pk3`, which mounts under `com_target_game 2`, so they work on AA and SH maps too.
⚠️ All three must stay on `coop_*` targetnames — `global/turret.scr` runs on every map and scans
literal `$flak88` / `$mg42` / `$nebel` arrays.

⚠️ `blueprint.scr:5-7` still carries an `INERT UNTIL WIRED: nothing threads into this file yet`
header — **it has 22 call sites** (18 in `buildmode.scr`, 4 in `bunker.scr`). The header is stale and
actively misleading. Related open defect: bug-1001, blueprints render as featureless squares.

**xw guns hip-fire** — `SHIPPED-UNVERIFIED`. Root cause: the S93 pack ships all 10 pistols with
`semiauto` commented out, so the engine treats them as full-auto and the hip route lands in
`CHECK_PRIMARY_ATTACK_FULLAUTO`, which only routed smg/mg classes — pistol/rifle-class autos bounce to
STAND forever. (ADS states don't test `semiauto`, hence "fires only in ADS.") Fixed at both ends (11
TIKs patched + rifle/pistol fallback rows in the statemap), which also fixed the StG44-scoped and the
vanilla FG42. ⚠️ **`MEMORY.md`'s index still flags this as OPEN while its own topic file records it
SOLVED the same day** — see [90-folklore.md](90-folklore.md). Diagnostic rig `coop_fireDebug 1` kept.

**Helmet unlock gate is now WEAR-time, not just pick-time** — `SHIPPED-UNVERIFIED` (bug-1578).
`armory_helmet_set`'s gate could only *decline* a locked pick; nothing re-checked what was already
equipped, and `helmet_apply` — the single choke point every spawn, revive and skin change passes
through — trusted `flags["coop_helmetIdx"]` with no range check and no unlock check. It now
re-validates and falls back to a **deterministic** index 1 (Standard Issue), never nearest-unlocked,
which would drift a player's look on every map load. The skin half of this was already fixed on the
other side (bug-803, `player.scr::manageAliveSpawning`). No live leak path was demonstrated — every
writer of the index is itself gated — so this closes the class; the **range** check does fix a real
crash-shaped case (a stale index above `coop_helmetCount` reads NIL and the tail `attachmodel` errors
on it). New `helmet_lockNotice` says "locked" once per **distinct** item: `loadoutpick.scr` resends
the archived `,hn` token on every join (:291) and every armory close (:483), so under the intended
SHOW-ALL-WITH-LOCK design a preview parked on a locked helmet used to repeat the same line forever.

**Bipod / supported aim** — `PLANNED`. Verdict: **build** a weapon-stance supported aim
(`Player::TickCoopBipod` cloning the `TickCoopCover` recipe + a ledge-top down-trace, yaw ±40 pitch
±15 clamp, spread hook in `Weapon::Shoot`), ~250 LOC game.dll + pk3. **Reject** the turret-swap
approach. Needs **no** new usercmd bit (RMB is bit 13 already), no new PMF (budget FULL), no new stat
(`STAT_MGHEAT` took the last slot). **⭐ Free future unlock:** retail `CarryableTurret`/`PortableTurret`
ships complete in maintt pak1, and the SH `mg42tripod_*` 3P mounted-pose anim grid is already there.
