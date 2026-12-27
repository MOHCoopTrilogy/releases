# FEATURES — every system built, with cvars and status

Status vocabulary in [SOURCE_OF_TRUTH.md](SOURCE_OF_TRUTH.md#status-vocabulary).
Anchors are bug ids or `file:line`. Cvars listed are the ones you would actually touch.

> **Read this first.** Of ~75 systems here, only about 15 carry a recorded human or probe
> confirmation. **The large majority are `SHIPPED-UNVERIFIED` — built, deployed, never playtested.**
> That is the single biggest signal in this record. Some of them were almost certainly tested and
> nobody wrote it down; the record cannot tell the two apart. See
> [SOURCE_OF_TRUTH.md § Confidence](SOURCE_OF_TRUTH.md#7-confidence).



## Domain index

[Core coop](#core) · [AI](#ai) · [Player movement & combat](#movement) · [Camera](#camera) ·
[Audio](#audio) · [Graphics & FX](#graphics) · [UI & HUD](#ui) · [Progression](#progression) ·
[Items & deployables](#items) · [Vehicles](#vehicles) · [World & maps](#world) ·
[Weapons & cosmetics](#weapons) · [Tooling](#tooling) · [Networking](#networking) ·
[HZM Multiplayer modes](#mp-modes)

---

<a name="core"></a>
## Core coop

**Coop HARDCORE** (Host Rules, `coop_hardcore`, latched per map) — `SHIPPED-UNVERIFIED` 2026-09-25, bug-2923.
Health = min(Player Health, 250); DBNO threshold x health/750; half bleed-out (headshot 22s); no self-revive while a
mate is up (USE hold gives up); 1 kit, no enemy drops; DDA floor 0.4, never saved; 20s respawn waves (game.dll hold of
the dead, corpse revive / first deploy exempt); no crosshair / health bar (health-only alpha, exe) / stamina / hit
markers / aim assist; MAGS only around a reload (MP Hardcore too); +100 XP unless vote-skipped. All in
`coop_mod/hardcore.scr` + serverinfo `g_coopHardcore`. ST_HC harness passes; HUD needs eyes.

**DBNO (Down-But-Not-Out)** — `SHIPPED-VERIFIED`. Downed state with bleedout timer, fade manager and
a movement penalty applied via `dbno_pistol.tik movementspeed 0.55` (not `setspeed`). E tap = medic
callout, E hold = give up, RMB hold = self-revive. Cinematic anim set added later
(`DBNO_COLLAPSE`→`DBNO_IDLE`↔`DBNO_CRAWL`→`DBNO_BLEEDOUT`, `SHIPPED-UNVERIFIED`), replacing a
crouch-walk overlay hack; torso is no longer forced so downed players can aim and fire.
`DBNO_MEDIC` is aliased and stated but **unwired** — reserved for teammate-revive.
Cvars `coop_dbno`, `coop_dbnoCorpseRevive` (10 s killed-while-downed window — **seeded nowhere**),
per-map override `level.coop_dbno_disabled` (jeep maps, t2l2). **Bleed-out HUD** (2026-10-05, `SHIPPED-UNVERIFIED`, bug-3422): wordless ring (cg_coopbleed.c, data on `beam_entnum`), tunnel/desat ramp, slowing heart, teammate medic icon; no text.
*Anchors:* `coop_mod/dbno.scr`; project_build_plan "PLAYER CONFIRMED ALL WORKING".
⚠️ Known open: the crawl animation plays **opposite** to movement — W crawls backward (bug-431).

**Medkit** — `SHIPPED-VERIFIED`. Standing heal (full restore, movement cancel, damage interrupt,
cloth + exhale sounds), self-revive from DBNO, HUD icon slot 36 + count 37, health-pack refill via
delta + 5 s timer scan, enemy drop frequency `level.coop_healthDropFreq = 10` kills.
*Anchor:* `coop_mod/medkit.scr`.

**Key-item preservation through DBNO** — `SHIPPED-UNVERIFIED`. `coop_key_guardian` re-gives an owned
binocular/smoke after any revive (`dbno_enter`'s `takeall` strips it and no revive re-gave it);
`coop_key_onDown` drops heavy weapons (panzerschreck/bazooka) to the world with a `trigger_use`
re-pickup. Deferred: source-tracking so a *given* heavy is restored rather than dropped, and
instant-death paths that skip DBNO. *Anchor:* `coop_mod/keyitems.scr`.

**Corpse persistence + despawn** — `SHIPPED-VERIFIED`. `coop_corpseLife` seconds then alpha fade and
remove; **default 0 = bodies stay forever** (the user's explicit choice). Two engine limiters had to
be fixed for that default to mean anything: `MAX_BODYQUEUE` 5→128 (`fgame/actor.h:306`) and the 10 s
`EV_DeathSinkStart` gated to `GT_SINGLE_PLAYER`. *Anchor:* `coop_mod/corpse.scr`.

**Exact-ammo respawn** — `SHIPPED-UNVERIFIED`. Snapshots combat ammo every 0.5 s while alive and
upright, re-applies 0.5 s after respawn (waiting out the async loadout give). Needed new Sentient
`getammo`/`setammo` events because the stock `ammo` event only **adds**. Reward items deliberately
excluded. Cvar `coop_exactAmmo 1`. *Anchor:* `sentient_combat.cpp`; `itemhandler.scr::coop_ammoSnapshotLoop`.

**Bindable coop command bus** — `SHIPPED-VERIFIED`. The infrastructure every coop bind rides on: a
keypress appends a marker to the player name, `manageNamechange` extracts it, `playerNameCommand`
dispatches. Indices in use: 15 noclip, 16 ammo box, 23–25 emotes, 26 take cover, 35/36 helmet
next/prev, 42–46 loadout. **⭐ Cheat-flavoured actions must route through script** (`self noclip`),
not a direct keybind — the cheat gate is `Entity::CheckEventFlags`, reachable only from the
console/clientcommand path, and `sv_cheats` is latched off on a coop listen server. Known failure
mode: one token per name change, so pileups lose later tokens.
*Anchors:* `ui/BIND.SCR`; `variables.scr::getNameAppendCommands`; `player.scr::playerNameCommand`.

**Coop Lobby (pre-mission staging)** — `SHIPPED-UNVERIFIED`. Mannequin lobby: static shared camera,
4 players, 76-skin A/D cycle, F = ready → 10 s countdown → briefing → m1l1. Input arrives via an
**engine usercmd bridge** (`Player::TickCoopLobbyInput` reads A/D/F) so it works for remote clients
with no binds. Generalised so each `co_lobbyN.scr` supplies its own cam/spawns/props/next-map.
Revert point: tag `checkpoint-lobby-working-20260708` in both repos. `game.dll` deploys **manually**.
⚠️ Every lobby map needs a `spawnlocations.scr` label or dispatch errors (bug-552).
*Anchor:* `coop_mod/lobby.scr`, `lobbyui.scr`, `maps/co_lobby1-3`.

**Per-map respawn loadout** — `OPEN`. The respawn loadout comes from a `switch(level.script)` in
`loadout.scr`, **not** from the map's own item calls — a map that arms via `replace.scr::item`
registers nothing and falls to the default (colt45 + M1 Garand), which is where stray Garands come
from. A per-map `coop_playerJustRespawned` callback races `managePlayerInventory` and usually loses.
Fix pattern: a `case "maps/<map>.scr":` entry. **t1l1 and t3l\* still have this latent.**
*Anchor:* bug-133; `coop_mod/loadout.scr`.

---

<a name="ai"></a>
## AI

> ⚠️ **Read [OPEN.md § Never ran](OPEN.md#never-ran) before trusting any status in this section.**
> Several of these are wired into `main.scr` behind gates testing `== "1"` on cvars that are seeded
> in **no shipped cfg** — they have never executed in a player session.

**Recruits take squad orders** (recruitsq) - `SHIPPED-VERIFIED` v1.10.110 (rsq probe 64 pass / 0 fail).

**Officer boss / reinforcement waves** — `SHIPPED-VERIFIED` (2026-06-21). High-HP officer radios
waves; killing him or the radio stops them. 8 wave types. **Post-06-21 tuning unverified.** Spawn policy
USER-APPROVED 2026-11-23: none / deferred maps as listed in `coop_officer_policy` (before a269485ba every
map ran combat: exec bug, bug-11471). *Anchor:* `coop_mod/officer.scr`.

**Officer wave scaling by player count** — `SHIPPED-UNVERIFIED`. Authored wave stats are a
**2-player baseline**; solo scales *down*, 3–4p scale *up* (health/accuracy/unit size). Sets
`coop_waveActor` so wave troops are excluded from the generic cloner (no double-dipping). Cvars
`coop_officerScale`, `coop_officerBasePc 2`, `coop_officerHealthPct 35`, `coop_officerAccPct 15`,
`coop_officerSquadPer 1`, `coop_officerBattalionPer 3`. *Anchor:* `officer.scr ~:1324`.

**Officer German VO, alarm variety, heal-retreat** — `SHIPPED-UNVERIFIED`. Numbered alias pools
(`coop_officer_idle1-4`, `coop_radio_german_reinf1-9`) — **same-name aliascache entries are REJECTED
as duplicates by the engine, never pool by name.** Heal-retreat picks a medkit *behind* the officer
via a dot-product test; thresholds 75%/50% call in place, 30% = battalion + retreat. Poll +
re-issue `runto` replaces `waittill movedone` (pain never fires a clean movedone). Heal count is now
budgeted — an officer breaking line of sight could previously heal to full 1200 HP **unlimited**
times, a plausible contributor to old "bullet sponge" reports. Cvar `coop_officerMaxHeals 2`
(0 disables, negative restores unlimited). *Anchors:* bug-1215; `coop_mod/officer.scr`.

**Enemy count-scaling** — `SHIPPED-UNVERIFIED`. Every German entering the world rolls a
per-extra-player chance to spawn a scattered replica. Excludes officer/waves/turret gunners/dogs.
Replicas inherit model/gun/pristine accuracy/real health but **not BSP keyvalues** (so no grenades).
Cvars `coop_aiScale 1`, `coop_aiScaleChance 50`, `coop_aiScaleTest 1` (solo counts as 2 — required to
see it alone), `level.coop_aiScaleHardCap 80` live actors. ⚠️ **All three cvars are seeded nowhere.**
*Anchor:* `aihandler.scr::coop_tryDuplicateActor`.

**AI dynamics (global personality), AI squad brain + last-known-position search, squad morale break, AI tactical retreat under fire** - all `SHIPPED-CODE-DISABLED` (gate cvars seeded in no shipped cfg); records in [`archive/features-archived-2026-12.md`](archive/features-archived-2026-12.md).

**AI maneuver mover** - `SHIPPED-CODE-DISABLED`; record in [`archive/features-archived-2026-12.md`](archive/features-archived-2026-12.md).

**Reactive Difficulty Director (DDA)** — `SHIPPED-UNVERIFIED` and **ON by default**. Hidden Ease
Index 0..1 from downs / quiet-time / team-HP / kill-rate, EWMA-smoothed with asymmetric rate limits
(ease fast 0.15, ramp slow 0.05), driving `coop_officerWaveCooldown`,
`coop_officerSquadPer`/`BattalionPer`, `coop_aiScaleChance`. Campaign-persistent via archived
`coop_ddaSkill`. ⚠️ **Records call this "PLANNED, DO NOT BUILD until the user answers 8 decisions."
The code says built, wired unconditionally at `main.scr:134`, and enabled by `autoexec.cfg:381 seta
coop_ddaEnabled 1`.** The inline comment at `main.scr:134` still reads "default OFF" and is itself
stale. It is modulating every live session's pacing with zero recorded feel verification.
*Anchor:* `coop_mod/director.scr` (10.6 KB); stamps at `dbno.scr:164`, `player.scr:1309`, `aihandler.scr:1102`.

**Engine AI combat tuning** — `SHIPPED-UNVERIFIED`. Retarget un-pin, suppress bypass, plant-band,
jink. Cvars `coop_aiRetargetMs` (5000 = vanilla), `coop_aiHideMinMs`/`MaxMs` (4000/15000),
`coop_aiSuppressChance 15`, `coop_aiRunawayRange`/`coop_aiChargeRange` (1.0 = vanilla). The
plant-band is verified *firing* at range edges by the feel rig. Crash-safe verified 100 s. **The
felt effect needs a listen-server playtest** — the bot's fixed ~350u anchor sits in the vanilla
mid-band. game.dll only. *Anchor:* `actor_turret.cpp:151`, `actor_cover.cpp:27`.

**ET3 engine jink** — `OPEN` (built, dormant). `coop_aiJinkMs` default 0 because the rig caught it
**never firing**: ~65% of enemies are on `THINK_COVER` roles, the aggressive band pulls the rest
into `RUN_AWAY`/`CHARGE`, and the un-pin already routes the dueled enemy through `STEP_SIDE`. Dead
member `m_iCoopJinkTime` remains. A re-do needs forcing it from the retarget path or gating to
aggr-role TURRET enemies. **This is the rig's headline catch** — see [TRAPS.md § T3](TRAPS.md#t3).

**AI grenade un-veto** — `SHIPPED-VERIFIED`. Upstream OpenMOHAA bug: `GrenadeWillHurtTeamAt`
compared `.length() < 65536` — any squadmate within 65,536 **units** (the whole map) vetoed the
throw, and actors auto-squad-merge at first shots → ~100% of offensive grenades and the entire
kick/return chain suppressed. Fixed to `.lengthSquared()` (256u blast radius).
*Anchor:* `fgame/actor.cpp:10361`; `actor_grenade.cpp:393/401/408/423`.
**Landing prediction** (v1.10.99, bug-12102, `SHIPPED-UNVERIFIED`): `Actor::GrenadeNotification` timed the fall as dz^2/g, not 2dz/g (landings 500-2300u off; all fled); now t = v/g + sqrt((v/g)^2 + 2dz/g).

**Disc soldiers v1.10.99-102** (`SHIPPED-UNVERIFIED`): FL MG crews AN44/45 (`coop_flMgGun 0` = off); stand-up + cover hits AN46-48; SO nest/jeep MG42 S45-47; EA aim poses, cover throws, MG deaths C133-137. v1.10.101: FL AN49-63 (native rules, dive get-up, `coop_flBlastKill 0`); EA C150-185 (grenades, sounds). v1.10.102 (`BUILT`): FL AN200-216 (cover runs, grenade run, knock-down, hit boxes, pistol poses, AI grenades `coop_flAiGrenN` 2), FC9 face store, SX1-26 sounds; EA C300-339 (objective chains, leash, rig / MG mount, stand exit, cellar snow `coop_rainDiscRoof`, Panzer treads `coop_eaTreads`).

**AI prone/crouch postures** — `OPEN`, globally disabled **on purpose**. `aipronechance` /
`aicrouchchance` are engine-reserved read-only stubs, and the crouch routine
`AttackLongRangeCrouch`→`AttackCrouchDodge` spins into "Command overflow. Possible infinite loop" =
**server crash** (repro: shoot the m1l1 barrels). Retail was prone 25% / crouch 60% at range; coop
forces both to 0. Only cosmetic `anim_scripted` prone (officer waves, ~12%) is safe. **Re-enabling
reintroduces the crash.** *Anchors:* `anim/attack.scr:48-62`; `fgame/actor.cpp:8274-8350`.

**Reinforcement natural behaviour** — `SHIPPED-UNVERIFIED`. Personality roll at spawn,
`coop_spread_pos` radius **capped** (was uncapped to ~1240u = the "battalions spawned inside walls"
bug), role-based standoff + lateral fan, `type_attack "runandshoot"` for marching battalions (the
real "storm in" fix), idle German chatter + `type_idle "patrol"` + `lookaroundangle 120` for dug-in
troops, and a hurt-trooper canteen heal (+60). *Anchor:* `officer.scr`, `aihandler.scr::coop_reinf_brain`.

**Bullet-sponge fix (`coop_unsponge`)** — `SHIPPED-UNVERIFIED`. Root cause: `nolongpain`/`enablepain`
left set by retreat scripts. Fixed as **one self-healing reconciliation sweep** folded into the
existing 1.5 s `coop_reinf_brain` loop rather than N per-site patches — explicitly because some
offending sites live in retail scripts the mod does not ship. ⭐ Good architectural precedent: prefer
a reconciling sweep over patching call sites you do not own. ⚠️ Cvar **seeded nowhere**; its
on-by-default status rests on a comment at `aihandler.scr:277` ("unset counts as 1").
*Anchor:* bug-1212.

**Addon-spawner restore** — `SHIPPED-VERIFIED`, the strongest measured win in the project. `addon_*`
markers carry their model in `$ai_model`, not `.model`, so `spawner_create` recorded NIL and the
engine spawned `models/nil.tik` in a loop. Fixed with an `ai_model` fallback + NIL-skip. Measured on
a real 2-player server: spawner storm ~7,000+ → 25 total, zero maps still storming; ~550 German AI
restored trilogy-wide. *Anchor:* `global/spawner.scr:95-138`.

**Alarm snipers** - `SHIPPED-UNVERIFIED` (2026-10-18, branch `alarmsnipers-next`, nothing deployed). When an alarm goes live
(`alarm.scr::alm_start` -> `alarmsnipers.scr::asn_alarm`) enemy snipers (vanilla sniper model, Kar98 sniper, accuracy 55 then
`coop_reinf_scale`) take BSP-traced high spots (roofs, upper floors, ledges; `docs/tools/gen_sniper_spots.py` -> generated
`alarmsnipers_spots.scr`, 104 spots, 26 maps). Count `coop_alarmSnipersBase` 2 + `Per` 1 per extra player, max `Max` 5; never two on a spot;
never in a player's view; hard solid-ground rule (world floor within 2 u, flat, bbox clear, 72 u headroom) re-run at spawn; they never
walk (leash 24); a sniper lifted by a mover is removed. Stealth / disguise / Omaha / own-alarm maps are gated by `alm_blocked`.
Proof and per-spot traces: `docs/proposals/alarm_snipers_2026-10-18/README.md`. Unverified: real alarm trigger, real player fire, 2+ real players.

---

<a name="movement"></a>
## Player movement & combat

Composure/stress scalar and sprint-to-slide: moved verbatim to [`archive/features-dated-2026-08.md`](archive/features-dated-2026-08.md) (2026-12-01); both still ship.

**Prone brace for portable MGs** (bug-13518) - `SHIPPED-VERIFIED` v1.10.110 (H1 203/203). **Gore marks on bodies + magazine rest** (gorefloat) - engine code ships **dark** in v1.10.110: `set r_goreMarks 0` / `set coop_magRest 0` in `coop_defaults.cfg`; the 0 path reads as .109; the in-game proof never landed a kill - unproven, .111.

**Blast shrapnel** - `MERGED-UNVERIFIED` (post95-eng + hotfix-1.10.53, 2026-12-02; not deployed). After the stock
`RadiusDamage` (unchanged) every grenade, rocket, shell and script blast throws server-side fragment traces (24 grenade /
36 shell spray + Poisson-aimed traces at each man in reach): cover stops them, a man in the open can be hit past the
blast radius, located damage with falloff via `Entity::Damage`, wall pocks via stock `CGM_BULLET_6`. Vehicles only ping. Off on disc
missions and m3l1a/b. `coop_shrapnel` 1, `coop_shrapnelDbg`. `weaputils.cpp CoopShrapnelBurst`.

**Quick grenade** — `SHIPPED-UNVERIFIED` (2026-08-24). `bind g "+coopnade"`: tap to throw without
hand-selecting, hold to charge (further) and cook. **A sequencer, not a mechanic** — distance
(`charge_fraction`, `weapon.cpp:2948`), the overcook warning and blowing up in your hand are all stock,
selection posts the same `EV_Sentient_UseWeaponClass "grenade"` the weapon key uses, return is
`EV_Sentient_UseLastWeapon`. A `+`/`-` console command — no usercmd button bits remain
([TRAPS T22](TRAPS.md#t22)); release only records key state, so a tap still throws. Bind is in
`coop_defaults.cfg` so a rebind survives. `coop_quickNade`, `coop_quickNadeReturn` 0.9.

**Hit flinch** — `SHIPPED-UNVERIFIED`. The view weapon jolts when you are hit, along the
real bearing (`STAT_DAMAGEDIR` is `damage_yaw` in TENTHS of a degree). Two edge detectors — health drop
AND bearing change — because either alone misses a case. Translation only (a flinch-scale rotation
pulls the gun out of the hands, bug-105). Cosmetic: never touches the aim vector. `coop_hitFlinch`.

**Directional damage ROLL restored** — `SHIPPED-UNVERIFIED` (bug-2092). `damage_angles.z`
was clamped from `.y`, discarding the computed roll, so `g_viewkick_roll` had never done anything.
Fixed; default retuned 0.15 → 0.08 since 0.15 was untested author intent.

**Sprint / walk / stamina** — `SHIPPED-UNVERIFIED`. Shift (not aiming) = sprint at `sv_runspeed *
coop_sprintMult` (autoexec 1.22); Shift aiming = breath-hold; Alt = walk. Pant, gear loop, `SPRINT_FORWARD`
legs state (clip rate x mult/`coop_sprintAnimRef` 1.12). Empty pool latches to run until `coop_sprintReArm`
0.2 + key release; latch = STAT_MGHEAT bit 128, drives the 1P gun-lower (bug-3372). Torso weapon-hold layering
**CLOSED** (needs a Blender anim). *Anchors:* `Player::TickSprint`, `BUTTON_COOPWALK (1<<12)`.

**ADS on its own button + bash restored** — `SHIPPED-UNVERIFIED`. ADS moved off secondary-fire onto
its own networked bit so the vanilla rifle-butt **bash** (which the AIM state had shadowed) works
again. Defaults: RMB = `+button13` ADS, V = `+attacksecondary` bash, Shift = sprint, Alt = walk.
⚠️ **HARD CONSTRAINT: `usercmd.buttons` is 16-bit and bit 13 was the LAST free bit** (12=COOPWALK,
14=BUTTON_ANY, 15=MOUSE, 7–11=weapon commands). A second custom button needs a protocol change.
*Anchor:* `BUTTON_COOPADS` bit 13; `player_conditionals.cpp CondCoopAds`.

**ADS iron-sight port + per-gun tune table** - `SHIPPED-VERIFIED` (45 guns hand-dialled). RMB raises the gun
via the fixed `charge` `viewmodelanim` token (**custom tokens fall through to idle**) + a cgame `CG_CalcFov`
zoom (server `fov`/`setfov` are dead ends). Per-gun stand/crouch pose in `cg_modelanim.c s_adsGunTune[]`. ⚠️ **A crouch re-bake edits ONLY the 5 crouch fields.**
**Aimed bolt** - Kar98k `COMMITTED, NOT DEPLOYED`: hand-keyed
`kar98_rechamber_ads` while aiming (`coop_vmAdsAnims`). `proposals/ads_bolt_2026-10-04`.

**Cover system (v3.2)** - `BUILT+HARNESS-VERIFIED` on `cover-seamless`, not merged. Walk into a wall (or
crouch at low cover) = auto cover; front camera, peeks past an edge. A/D
glides and stops at the end/doorway; RMB at an edge pops out (low: rises); fire =
blind fire, held until the barrel clears; S / stick back = step away. Probe `coop_coverProbe 1`
(COVER*/NADE*). DECISIONS.md "Cover v3". **v1.10.63** (shipped, bugs 10546-48): view held in
the blind-fire sector, full-auto holds, grenades land on the cue. *Anchors:* `PM_CoopCoverMove`,
`Player::TickCoopCover`, `CG_CoopCoverHugCam`; bug-10357..10363. The file is `coop_mod/takecover.scr` - **`cover.scr` is the sandbag deployable.**

**Player emotes** — `SHIPPED-UNVERIFIED`. `EMOTE_SALUTE`/`ATEASE`/`STRETCH` legs states reachable
only via `forcelegsstate`, bus indices 23–25, bindable in `ui/BIND.SCR`. Zero engine changes.
⚠️ `.st` parse errors **`ERR_DROP` the server** (opposite of `.scr` silent-fail), and
`LoadStateTable` needs a CLIENT so dedicated boots never parse it — the first *listen* launch after
any `.st` edit is the real test. *Anchor:* `coop_mod/player_legs.st`.

**Weapon weight / view-model lag** — `SHIPPED-UNVERIFIED`. Spring-eased positional yaw/pitch lag
driven by the wrapped delta of `cg.refdefViewAngles`, per-class weight (pistol 0.55 → MG 1.5),
**visual only** (origin nudge, never aim). Cvars `cg_weaponLag 0.7`, `cg_weaponLagMax 3.5`,
`cg_weaponLagStiffness 7`, `cg_weaponLagADS 0.35`. Phase 2 (movement drag + rotational muzzle swing)
not done. *Anchor:* `cg_view.c CG_OffsetFirstPersonView ~771-825`.

---

<a name="camera"></a>
## Camera

**3P free cam** — `SHIPPED-UNVERIFIED`. Mouse orbits 360° (pitch ±85) without turning the character;
ADS drops capture and eases behind the shoulder. **⭐ Key discovery:** the FAKK-era client globals
`camera_offset`/`camera_active` are never written by anything, but `cgi.get_camera_offset()` returns
a live `float*` = a **zero-ABI client→cgame bridge**. v2 auto-face turns the body toward
camera-relative input. Cvars `cl_freecamAutoFace` (default flipped to 1), `cl_freecamTurnRate 480`,
`cl_freecamAimPitch`. Ships as an **exe + cgame pair**. ⚠️ Cvars must be `CVAR_ARCHIVE`-registered in
`CL_Init` to survive quit (bug-317).

**Staged 3P shoulder ADS** — `SHIPPED-UNVERIFIED`. Holding ADS in 3P eases to an over-the-right-
shoulder view; wheel-up flies into full FP irons at `cg_adsFpFlip 0.7`, wheel-down backs out. MOUSE3
swaps shoulders (`cg_adsShoulderRight` — **never `seta` it in autoexec, it is a user preference**,
bug-258). **⭐ `CG_AdsForceFirstPerson` is the SINGLE decider** used by both 3P call sites — edit the
helper, never the sites. Scoped rifles **bypass** the stage via a name-matched zoom-TIK list;
**new zoom weapons MUST be added to that list.**

**Turret 3rd-person camera** — `SHIPPED-UNVERIFIED`. A correctly scoped turret-3P exists after an
earlier blanket override caused the "camera stuck in your body" regression across every coop turret.
Gate is `cg.renderingThirdPerson && PMF_TURRET`; world-gun visibility uses a `u_view3p`
`CVAR_USERINFO` mirror → `SVF_NOTSINGLECLIENT` toggle; vanilla 1P preserved bit-for-bit.
⚠️ **HARD RULE: a 3P feature spans `cg_view.c` (camera position) AND `cg_modelanim.c` (whether to
draw your own model) — they MUST move in lockstep.** A partial revert leaves exactly the orphan that
caused this. Vehicle-turret invisible-to-1P-driver fixed separately at bug-647 (game.dll only).

---

<a name="audio"></a>
## Audio

**Full audio mixer** — `SHIPPED-VERIFIED` (tuned across several user rounds). `s_volume`,
`s_musicvolume`, new HZM engine cvar `s_sfxvolume` 0–2 (scales every effect channel **except**
dialogue and menu/local), engine-native `s_ambientvolume`, `s_dialogscale`. Requires the HZM exe.
The engine now also sanitises `s_openaldevice` once per process so every launch opens the Windows
default device. *Anchor:* `snd_dma_new.cpp S_StartSound`.

**`s_sfxduck` + m3l1a Omaha ramp-drop cinematic** — `SHIPPED-VERIFIED`. A **music-exempt** effects
duck (music channel pointers compared out) plus `AL_MAX_GAIN 8.0` headroom so music can exceed the
master clamp. **⭐ Prerequisite discovery:** server-stuffed SETs of `CVAR_ARCHIVE` cvars are dropped
by `CG_IsSetVariableAllowed` unless whitelisted — two earlier attempts silently did nothing.
Reusable helpers `coop_setClientCvar` / `coop_cvarFade` in `replace.scr`.

**Death voice system** — `SHIPPED-VERIFIED`. Random human death grunt on every AI and player death;
pool 334 → **484** clips, plus 16 muffled distant screams between `coop_deathvox_range 1500` and
`coop_deathvox_farRange 3500`, native VO muted so they don't stack. **⭐ bug-822 root cause with log
proof:** `Actor::Remove` calls `Unregister(STRING_DEATH)`, so `self delete` on a **live scenic
actor** synchronously fires the parked `waittill death` — that is why grunts played at level start.
Health canNOT distinguish removal from a kill (Remove sets health=0); the reliable signal is the
**persistent corpse**. *Anchor:* `ubersound/coop_deathvox.scr`; `coop_mod/deathvox.scr:52`.

**Corpse gurgle + wet blood-leak loop** — `SHIPPED-UNVERIFIED`. A quiet under-body wet trickle on a
bleeding corpse for the tier-2 bleed-out window, forked from `gurgle.scr::play` so it rides every
real corpse on the same post-bug-822 hook. Proximity-gated (`coop_bloodleak_range 900`),
concurrency-capped (~5). pk3-only. *Anchor:* bug-849.

**Headshot kill cue + guaranteed headshot FX** — `SHIPPED-UNVERIFIED` (sandbox-verified 20/20 kills,
play rollout pending). **⭐ 2026-07-28 the hook MOVED from `BulletAttack` to `ArmorDamage`'s
alive→dead edge:** rank-and-file AI carry the `aihandler` 5000-health buffer, so their real killing
blow is `handlePain`'s scripted 150000 overkill, which never passes through `BulletAttack` — the cue
silently skipped most kills. Now also fires `CoopHeadshotKillFx` (blood burst + wall splat traced up
to 140u behind the head). Requires `AL_MAX_GAIN 8.0` in the exe for the alias volume 2.5 to matter.
Cvars `coop_headshotFx`, `coop_headshotFxSplatDist`/`Size`. *Anchor:* bug-1142.

**Tinnitus** — `SHIPPED-UNVERIFIED`. Ring tone + `s_volume` duck when a player loses ≥
`coop_tinnitusMinDamage 60` HP in one frame. 2026-07-18 added **engine** blast proximity because a
pure-script fix is impossible for the behind-cover case (`RadiusDamage`'s sight trace means zero
damage = zero script signal): `RadiusDamage` now stamps `coop_blastPing` on nearby players. Cvars
`coop_tinnitus`, `coop_tinnitusTime`, `coop_tinnitusMuffle`, `coop_tinnitusBaseVol 0.9`,
`coop_tinnitusBlast`/`BlastRange 500`/`BlastFull 0.5`. ⚠️ bug-948: a `VARIABLE_NONE` `floatValue`
throw in this blast-ping path killed `RadiusDamage` chains and stuck the e1l2 artillery objective.

**DBNO heartbeat + gasmask breath** — `SHIPPED-UNVERIFIED`. Per-client 2D loop via
`playlocalsound <alias> 1` so **only the downed player hears it** — an earlier 3D follower-emitter
was removed because teammates could hear it. Fades with the existing bleed-out `s_volume` duck.

**Environmental reverb, HRTF, occlusion, distance gun tails** — `SHIPPED-UNVERIFIED`.
**⭐ Headline: the auto-reverb driver was ALREADY built in the fork and forgotten**
(`coop_autoReverb` default 1) — the only blocker was `s_reverb` defaulting to 0. Shipped: reverb
enabled, HRTF boot log, 3-ray occlusion low-pass (`s_occlusion`, `s_occlusionStrength`), distance gun
tails (`coop_gunTail`, `coop_gunTailDist 1400`), CAS sharpen, corpse impulse. Verify via
`OpenAL: EFX EAXREVERB initialized` in `qconsole.log`. ⚠️ Known pitfall: 2D locals and VO streams
**do** get reverb via sticky send-routing, so DBNO heartbeat / tinnitus could sound wet indoors.
*Anchor:* `cg_view.c:362 CG_UpdateEnvReverb`.

**Fresh recorded gun audio + footsteps + impacts** — `SHIPPED-VERIFIED` (explicit user verdicts). 47
gun sounds across AA/SH/BT plus 13 of 18 imported guns re-sourced; 24 footstep surfaces, 44 surface
impacts, whizbys, casings, thunder, artillery beds; snow bullet impacts made real (stock
`snd_bh_snow` pointed at DIRT files). Distance model switched `INVERSE` →
`LINEAR_DISTANCE_CLAMPED` at context init, restoring Miles-era map-wide gunfire falloff.
⚠️ **Never name the commercial source library publicly — say "fresh recorded gun audio."**

**Warzone explosion variants + VFA wood footsteps** — `REVERTED`. Bombing-run explosion variants "too
cinematic/sub-heavy for close blasts" and VFA wood footsteps "sounded bad" backed out; artillery beds from
the same library **kept**. Close-explosion upgrades remain a wishlist needing a brighter library.

**MOH Frontline PS3 asset extraction** — `SHIPPED-UNVERIFIED`. Source is the PS3 HD remaster
decrypted in RPCS3, not a PS2 ISO. **⭐ Recipe:** `main.musx` = multiple EA SCHl songs concatenated →
split by chunk-walking → rename to `.asf` (vgmstream keys on extension) → `vgmstream-cli`. **ffmpeg's
`adpcm_ea_r1` cannot decode these.** SSH texture format cracked (48-byte header, ARGB32, PS3 Morton
swizzle — use OR folding, not XOR). 339 cues / 103 min + 175 ambience beds shipped. Still unmined: 495
`.abkx` SFX/VO banks.

---

<a name="graphics"></a>
## Graphics & FX

### Modern scope view (bug-3462) - `SHIPPED`
Every rifle scope (not binoculars) has its optic's reticle (`gen_scope_reticles.py` -> `zzzzzzzzzz_coop_scopes.pk3`), its real
magnification (client fov only, `cg_scopeTrueMag`), eased in/out and a scope shadow; gl2 adds the `RB_HZMScope` lens pass
(`r_ppScopeOuter 1` = flat black housing). No pak or `cg_hzmScope 0` = retail. Scoped rifles never run the iron-sight ADS view.
**v1.10.115:** the table is by gun: SMLE Scoped, G98 Scoped and Silenced Mosin have their own row; the M1903 has no scope, aims over
its irons with the Springfield's accuracy (`scope_table_check.py`, bug-14083, 14090). Bloom reads the finished picture, so no glow
over the eyepiece with MSAA (bug-14089). [Full record](archive/features-archived-2026-12.md).

**gl1 post-process suite** — `SHIPPED-VERIFIED`. Bloom and SSAO on by default with user-tuned values
baked (intensity 1.3, threshold 0.6); DoF, tonemap/grade and FXAA built and opt-in. **⭐ Root cause of
two failed attempts:** the pass used raw `qgl*` calls that desynced the engine's `glState` **cache**
— the fix was driving everything through `GL_State`/`GL_Bind`, **not** `glPushAttrib` (unlinkable in
this DLOPEN renderer). ⚠️ **gl1 only:** the 3D→2D hook lives in `Set2DWindow` (`tr_draw.c`), not
`RB_SetGL2D` - cgame enters 2D via `re.Set2DWindow`, so `RB_PostFxApply` effects are HUD-safe on gl1.
gl2's post chain differs; see `_research/gl2_render_upgrades_design.md`. *Anchor:* `renderergl1/tr_postprocess_gl1.c`.

**renderergl2** — `SHIPPED`: the mod ships gl2 and `G:\mohaa-gl2` is the live install ([SOURCE_OF_TRUTH §3](SOURCE_OF_TRUTH.md)); the 2026-07 sandbox notes are history.

**Footprints in snow, mud and soft dirt** — `COMMITTED, NOT DEPLOYED` (2026-10-04; harness-verified on m2l1/m5l3
gl2, playtest pending). `cgame/cg_footprints.c`, off the footstep trace: no network, players and AI (Axis hobnail,
Allied rubber). Flag + shader-name allowlist, Omaha refused; brushes via the bullet-mark clipper (also under m2l1's
`common/snowclip`), LOD terrain via a traced grid; multiplicative, 200-print ring, 45 s, none prone.
`cg_footprints` menu row. [Record](proposals/footprints_2026-10-04/README.md).

**Directional decal shadows + auto-sun bridge** — `SHIPPED-VERIFIED`, user-approved. One elongated
azimuth-rotated shadow decal per entity, with the renderer publishing each map's **real** sun
direction (`r_coopSunAz`/`El`/`Valid` from `tr.sunDirection`) so shadows follow the map automatically;
falls back to manual angles on sun-less/indoor maps. Cvars `cg_shadows 2` (required),
`coop_shadowDir`, `coop_shadowAuto`, `coop_shadowAz`/`El`/`Len`.
⚠️ **"Do NOT re-implement"** — this was nearly rebuilt from scratch once. Phase B/C real
shadow-mapping is **not started**.

**Better shadows + foliage shadows** — `SHIPPED` (commit 69cdb4d7, deploy pending). gl2 shadow cvars
raised via a one-time migration: 2048 shadow map, filter 2, 1024 character shadow distance, foliage
now casting. Before/after comparison awaits the next deploy.

**Player + AI gore** — `SHIPPED-UNVERIFIED` (all 4 tiers built + deployed, untested in-game).
T1 skin-bit blood tiers (178 composited textures, 51 override TIKs) driven by **accumulated damage,
not health fraction** — rank-and-file HP is faked at 5000. T2 drip + chained growing blood pool. T3
bone-attached wound props via `CM_GetHitLocationInfo`, cap 4. T4 renderer UV wounds.
⚠️ **Decals on skeletal models are IMPOSSIBLE** (`R_MarkFragments` walks world nodes only). Blood
colour authority is `#150200`. Ships **exe + cgame + renderer + game.dll together** (refexport/
refimport pairing). *Anchor:* `renderergl1/tr_gore.c` (836 lines, **untracked in git**).

**Blast decapitation** — `SHIPPED`. Reverted twice (bug-861, bug-892), re-added by bug-1875 on bug-866's
safe pattern (dead-gated, per-frame budget, tracked stump slot). Heads land only with the `gibs.cpp` recipe
verbatim (bugs 1903–1915). *Anchor:* `CoopGoreTryDecapitate`, `HeadGibObject`.

**Gore intensity** — `REVERTED`. Round 4 over-cranked coverage; user: *"way too much."* Reverted to the
moderate earlier coverage. ⭐ Lesson: **generated-asset intensity needs a user checkpoint per round, not per
feature.**

**Wounded-AI blood trails** — `SHIPPED-UNVERIFIED`. AI below `coop_bloodTrailHealthFrac 0.5` that is
moving drips ground decals. Throttled by time (0.45 s) **and** distance (56u) — deliberately **no
velocity gate**, because AI move by animation root motion so velocity reads ~0. **⭐ Key engine fact:**
a Decal is a 1-frame server edict (`ET_DECAL` + `PostEvent(EV_Remove, FRAMETIME)`); the client
renders a persistent mark from its auto-recycled pool, so only spawn **rate** needs managing.
Requires `com_blood 1`. game.dll only.

**Suppression screen FX** — `SHIPPED-UNVERIFIED`. Desaturate + dark tunnel vignette when enemy rounds
crack past. **⭐ Key reuse:** the engine's own bullet ZING system already computes each bullet's
closest approach and excludes the first/last 128u of flight — which excludes your own outgoing shots
for free. Cvars `r_ppSuppression 1`, `r_ppSuppressAmount 1.0`, `coop_suppressFade 0.9`. Ships
renderer + cgame.

**Lingering gun smoke** — `SHIPPED-UNVERIFIED`. Additive client-side wisp at `i_vBarrel` and at
bullet impacts, on top of the faint vanilla puff already inline in 34 weapon TIKs. **The LOOK is baked
in the tik** (repack to change size/life); only spawn frequency is live: `coop_smokeWhip 1`,
`coop_smokeWhipMuzzle 0.35`, `coop_smokeWhipImpact 0.35`.

**HD texture packs + DDS override pack** — `SHIPPED-UNVERIFIED`. Own ESRGAN ×4 packs fill the gaps
community packs left (169 char skins, 1133 world textures), plus `zzzzzzz_dds_override.pk3` (872 DXT
`.dds`, 485 MB). **⭐ Root cause that made 881 upscales dead:** `R_LoadImage` rewrites the extension
to `.dds` and tries `LoadDDS` **first** whenever texture compression is on — see
[TRAPS.md § T6](TRAPS.md#t6). Also: `r_uselod 0` (`CVAR_TEMP`, must be set every launch) is the real
max-geometry switch, **not** `r_lodscale`.

**Rain on the view (v1.10.115)** - `SHIPPED`, gl2 only: `raindrops_fp.glsl`, drops cling, run and dry instead of glowing beads (bug-14011).

**Night blast smoke (v1.10.115)** - `SHIPPED`. t1l1 / t1l2 blasts leave dark smoke: table `fx/byo/<map>.fxmap` (`model` line swaps a
server-spawned model on that map; `cg_hzmByoFx` 0 = off, 2 = log), 13 night copies from `gen_blast_smoke.py`. Table and cgame.dll go together (bug-14020).

---

<a name="ui"></a>
## UI & HUD

**Lobby keeps the mission load screen** (bug-13510) and **Frontline weapon variants in the Armory** (bug-13531) - `SHIPPED-VERIFIED` v1.10.110 (H1 carry, 2026-12-21).

**HUD fade** — `SHIPPED-VERIFIED` (four live-report bugs fixed). Health/ammo/weapons/items/hudList +
team logo + huddraw fade after `coop_hudFadeTime` (5) quiet seconds, snapping back on
fire/ADS/health/ammo/weapon/objective/suppression events. **COMPASS is exempt by explicit user
choice**; below 25% health never fades; `PMF_COOP_COVER` keeps it up. ⚠️ **Traps:**
`Menu::GetContainerWidget` returns only item #1 (a Menu is a **flat sibling list**); never fade via
`m_alpha` (urc `fadein` widgets re-pin it every frame) — use the post-Motion `SetHudFadeMul`. Needs
**exe + cgame together**.

**Coop objectives HUD** — `SHIPPED-VERIFIED`. 8 primary slots + dedicated side-objective cvars
`coop_so1`/`so2` (moved off slots 7/8 after a hard collision with e3l2/m4l2 primaries).
**⭐ 2026-07-12 the script-drawn panel was RETIRED** — the user saw both displays at once
("obnoxious"); `coop_objPanel 0` is now the autoexec default and wrapping is done **server-side** into
`coop_oN` + `coop_oNb`. A stale-objective wedge (a dead sender thread leaving
`flag[coopObjectivesSending]` latched forever) was fixed with a self-healing timestamp + NIL guard +
3-pass reconcile — **untested live**. O-key also unfades the whole HUD.
**v1.10.110:** the objectives panel shows each open objective with its distance and direction ("Current 75 m south") - `SHIPPED-VERIFIED` (H1/H4/H4n probes 2026-12-21). Several live targets on the compass: `coop_mod/objmarks.scr` (bug-13541).

**The Bench: the co-op Armory (v1.10.114)** - `SHIPPED`, seen in the merged harness (picks by mouse, map change, late joiner). F7 in a mission,
LOADOUT in the lobby: the gun on a workbench turned with the mouse, finishes, engraving, emblems, soldier. **Generated:** `gen_bench*.py`,
gate `test_bench.py`. Picks persist in archived client cvars and apply at every spawn (itemhandler tier 2). **It needs the exe of
bug-587** (`FindResponder` hit-tested stacked `enabledcvar` buttons in reverse order). Older "loadout not applied" causes: 758, 1204, 1205.
An empty unlock record (`coop_mod/save/unlocks_<hash>.dat`) denies every pick: **did an "Armory: X is LOCKED" line flash at spawn?**
**First-start setup (v1.10.114)** - four pages, 16 settings, once per player; again from Options > Gameplay > SETUP or Field Settings.
`gen_firstrun.py` -> `ui/coop_setup.urc`; a dedicated server started from the menu takes over all Host Rules.

**Medals & Badges** - `SHIPPED-UNVERIFIED`. Service Record tab, 12 campaign-wide meta-achievements DERIVED from the challenge
flags `coop_chalD_<cid>` (no stats of their own). `medals.scr::medal_checkAll` runs after `chal_grant` and in `chal_ensure`;
persistence and toast are challenges.scr's. Art is drawn placeholder; name and text always visible. [Full record](archive/features-archived-2026-12.md).

**Service Record / challenges** - `SHIPPED-UNVERIFIED`. 299 challenges, 11 categories, 90 of them per weapon (45 families x 2 tiers
on one `wpn_<id>` stat). In-game panel (max 18 rows) + paged disconnected menu, 9 tabs (`catspec` 5th field = tab group). Generated:
`gen_service_record.py`. Last-known progress sits in archived `coop_uiB<i>`/`coop_uiN<i>`: ⚠️ **never seed those in autoexec (wipes it).**
⚠️ Tabs flip `enabledcvar` cvars, **not** `popmenu;pushmenu` (`MenuManager m_lock` drops the push, bug-461). "Unlocks: X" is a hover
picture (`hovershader`, `bake_reward_hover`, bug-1532); three tries to fit it into the row failed. *Anchor:* `coop_mod/challenges.scr`. [Full record](archive/features-archived-2026-12.md).

⚠️ **Do not "improve" the row checkbox `pinbox<gi>` + `pinmk<gi>`** (box always drawn, marker gated on `coop_uiP<gi>`). Six tries at a
completion tick each broke it and were reverted (bugs 1544, 1546): `CL_SyncSR_f` does not execute from the disconnected menu
([TRAPS.md T3](TRAPS.md#t3)); what must run there belongs in `CL_Init` or in `exec` + `seta`. A new tick is built beside the
working box and seen to render before the box is touched. [Full record](archive/features-archived-2026-12.md).

**Named-NPC trilogy skins** - `SHIPPED-UNVERIFIED` (bug-1521). 11 campaign characters as `models/player/*.tik` armory skins, each
gated on a real condition of its map. ⚠️ A skin must be in all three of `helmet.scr`'s `coop_armorySkins[]` / `coop_cosmeticGatedTok[]`
and `lobby.scr`'s `coop_lobbySkins[]`, or the unlock has no effect. About 48 older rewards named missing tiks (audit never run). [Full record](archive/features-archived-2026-12.md).

**Pinned challenges** - `SHIPPED-UNVERIFIED`. Up to five per player, shown in the mission under the secondary objectives with live
`x/y`; the quarter-progress popup shows pinned ones only (`chal_pin_isPinned`). **Per player throughout:** `self.flags["coop_pin1..5"]`,
saved to `coop_pins_<id>.dat`, pushed by `stufftext`. ⚠️ Stored as **cids, not catalogue indices** (one new `chal_def` would re-point
every pin, bug-1362; `level.coop_chal_idx[cid]` is the reverse). Two surfaces: lobby Service Record / Esc > SERVICE RECORD, and the
disconnected menu (`,cp<index>` on name-bus token 47; `CL_PinToggle_f` is in the **exe**); server changes are mirrored back (bug-13570).
A completed challenge cannot be pinned: three independent refusals plus auto-unpin in `chal_grant` (bug-1537). *Anchor:* `chal_pin_*`. [Full record](archive/features-archived-2026-12.md).

**Armory unlock-gate closes the native MP options menu** - `SHIPPED-UNVERIFIED`. The mod overrides `ui/multiplayeroptions.urc`: its
"Allies Player Model" button set `dm_playermodel` past the unlocks, now it execs `ui/loadout/open.cfg`. [Full record](archive/features-archived-2026-12.md).

**Modern compass bar** — `SHIPPED` (runtime-verified m1l1/m2l1/m3l3: bar, toggle, objective marker,
MP isolation; bug-2581 area, engine commit d580485a). A top-of-screen 150-deg arc with
ticks/labels/cardinals, a boxed heading readout, a current-objective diamond showing metres, and
same-team chevrons; replaces the round ring while on, follows the HUD fade, hidden while
scoped/spectating. Coop-only via `coop_isCoopSession`; toggled by a "Modern Compass" row in Field
Settings. Design `_research/compass_bar_design.md`. Not yet verified: teammate markers, vehicle
seats, the resolution matrix.

**MP armories (coop-clone)** - `SHIPPED-UNVERIFIED`. Allied/Axis armory + appearance screens generated by `gen_mp_armory.py` (clone of
`coop_loadout.urc`, per-side cvars `coop_mp<side>_*`), dispatcher `mp_armory.scr` (name-bus poll, unlock/ban check, spawn kit, bots),
engine hooks E1-E6 (`coop_mpRun`-gated, ENGINE.md). A weapon tile sets `coop_hold_*`, never the banned `coop_lo*` idle; previews are
parsed from `mp_cosmetics.scr` so they cannot show what the server refuses. Cosmetics ride the userinfo carry alone, so one panel
works in a match and disconnected; `mp_cosmetics.scr::apply` checks the unlock at spawn (bug-2633). **No vstr.** Team Select =
`ui/SelectTeam.urc` / `ObjSelectTeam.urc`; reopening shows the saved state (bug-2777). [Full record](archive/features-archived-2026-12.md).

**MP Service Record (coop-clone)** - `SHIPPED-UNVERIFIED`. `ui/coop_mp_record.urc`, generated (`gen_mp_armory.py::record_urc`,
thresholds parsed from the scripts): rank, each class with `coop_mpCnt_<class>` / the N-kill unlock and an UNLOCKED badge
(`enabledcvar coop_mpUnlockC_<class>`), cosmetic ladder. Counts persist only since bug-10912. [Full record](archive/features-archived-2026-12.md).

**Field Settings (Coop Settings) + Host Rules sheets** - `SHIPPED-UNVERIFIED`; the 2026-09-13
redesign (bug-2578) is deployed and **not yet opened in game**. `ui/coop_settings.urc` is a two-column
sheet of 20 player-controlled rows (lamp plates under an invisible whole-row CheckBox; float
`cg_weaponLag`/`cg_tracerGlow` are sliders, as a CheckBox reads ints); host-decided rows are on
`ui/coop_hostrules.urc`, opened by HOST RULES on Start Game. **Generated, never hand-edit:**
`docs/tools/gen_menu_fieldsettings.py` `build`/`check`. Entry = the documents folder on the Options
workbench. ⚠️ **Both hotspot rects are eyeballed estimates over background art** — nudge if clicks
miss. Main-menu desk map: radio=options, doors=multiplayer, projector=credits, folder=briefing,
typewriter=records.

**In-game Report a Bug → Discord webhook** — `SHIPPED-VERIFIED` end-to-end. Main-menu button →
`ui/coop_report.urc` Field → engine cmd `coop_sendreport` writes the payload to a file and spawns a
no-window PowerShell that POSTs it. **This build has NO libcurl at all**, so the original `cl_curl.c`
version was an "Unknown command." ⚠️ **SECRET: the webhook URL lives ONLY as a loose
`maintt/coop_reportwebhook.cfg`, never in the repo or a pk3.** ⚠️ bug-519: an **unregistered font in
a `.urc` crashes the game at UI init** — only `verdana-12` and `facfont-20` are safe.

**Display mode selector** — `SHIPPED-UNVERIFIED`. Windowed / Borderless / Exclusive, setting
`r_fullscreen` + new `r_desktopfullscreen` + `r_noborder`, with hidden `linkcvar` watchers so
`Menu::CheckRestart` fires `vid_restart` on the latched change. Restyled once after the user said the
first version "looks really bad."

**What's New / field-report card** — `SHIPPED-VERIFIED`. Changelog is **baked per release** into the
urc (must be updated at every publish); `autoexec` execs `whatsnew_pending.cfg`, the updater arms it
on update and blanks it when up to date. Manual test: `pushmenu coop_whatsnew`.

**Overhead boss/actor icon** — `SHIPPED-UNVERIFIED`. Vanilla draws the team icon only for `ET_PLAYER`
and only same-team, so the officer never qualified — but **`EF_AXIS` is already set on every German
actor's entity state every frame**, so zero fgame changes were needed (a ~40-line cgame edit).
**There is NO script access to this system at all.** Known follow-up: HD upscaled icon art needs a
scale divisor.

**Menu art edit-kit + Start Game wall board** — `SHIPPED-UNVERIFIED`. Photoshop round-trip:
`menu_export.py` composes a 4× canvas + LAYOUT.json, `menu_stitch.py` slices back to strict type-2
bottom-up TGAs. **⭐ The board hover widget is a 1:1 TEXEL WINDOW, not a stretch** — "there was never a
second camera." Terminal method is erase-first then place content on a VP-consistent quad; **adjust
corners only, never re-measure.** (17-round saga.)

**Font atlas @3x pipeline** — `REVERTED`, then rebuilt. A font swap was **silently inert**:
`renderergl2/tr_font.cpp R_LoadFont_sgl` loads `fonts/<name>@3x.RitualFont` when present and resolves
the sheet as `gfx/fonts/<name>@3x.tga`. The shipped @3x atlases were **ESRGAN upscales of low-res
bitmaps** (invented detail, uneven strokes) and were regenerated from a real vector font (Bahnschrift)
into the existing cell rects. *Anchors:* bug-1182, bug-1185; cf. bug-157.

**Loading screen** - `SHIPPED-UNVERIFIED` (v1.10.1, bug-3013/3015; user check pending). `ui/loadingbar.txt`
overrides the retail file every loading menu includes: no bar; a medal looping old MOHAA icon <-> compass (next update:
`hzmLoadMedalMorph`, 6 layers, shader-only, 45 deg/s, 16 s, bug-3059) on a dark strip; 116 hints from `ui/loadhints.txt`
(`[C]`/`[M]`/`[G]`, a new one every `ui_loadHintSecs` 7). `ui_loadClassic 1` = stock bar; `ui_loadHints` -1/0/1;
`cl_loadProbe 1` = `^~^~^ LOADDRAW/GAP/HINT`. gl2 ticks per image, cgame per 64 aliases, redraw every
`ui_loadRedrawMs` 100: m3l2 frozen 10.3 -> 1.5 s, no load cost; loading draws stay out of renderer registration
(bug-3015). Tools `loadscreen_lint.py`, `loadscreen_preview.py`; research `docs/proposals/loading_screen_2026-09-26/`.

**Launch memorial** - `SHIPPED-UNVERIFIED` (built 2026-09-27, exe 13b1749b). "In Memory of Vince Zampella" on black
before the main menu, once per launch: an exe intro stage, so the menu, its music and the What's New card wait for it.
`cl_memorial` 1/0, `cl_memorialSkip` 1 (key/click after `cl_memorialSkipAfter` 1 s), `cl_memorialTimes "1 4 1"`;
`^~^~^ MEMORIAL` log lines. Text baked into the art (en dash, italics): `gen_memorial.py`, shader `hzmMemorial`.

---

<a name="progression"></a>
## Progression

**XP / rank system Phase 1** — `SHIPPED-UNVERIFIED` (built + deployed 2026-07-07, untested).
~470-line script-only system: kill/headshot/melee/long-range XP (base kill retuned 10 → 2), assists
(≥25% dmg / 10 s ledger), objective/revive/mission awards, support awards, 13 US ranks Pvt→Col
0–46k XP with 13 generated metallic emblem TGAs. Persistence via `fs_write_content` + `cl_guid`
identity (requires `seta cl_guidServerUniq 0` and the matching exe). HUD v3 = an 8-layer brass XP bar
on huddraw slots 62–69. ⚠️ **Deviation bug-298: the `player userinfo` script command does NOT exist** —
identity comes from an engine-pushed `self.coop_guid`. ⭐ Called threads **inherit `self`** —
`missioncomplete`'s `self` is the exit trigger. *Anchor:* `coop_mod/xp.scr` (68 KB).

**Weapon unlock progression** — `SHIPPED-UNVERIFIED`. Three routes: a rank table R1–R21, challenge
chains (100 kills base→variant, 175 tier-2, 50 pistol), and tree-gated reserves
(MG42/.30cal/bazooka/panzerschreck/PIAT left empty for the user's own tree). Free starters
Garand/Thompson/Colt/M2 frag. `coop_lockLoadout` armed (`server.scr` default 1). Locked armory tiles
show a padlock + hover requirement line.

**Cosmetic unlocks** — `SHIPPED-UNVERIFIED`. 28 armory skins + 34 helmets gated through the same
`coop_chal_unlocks` haystack (42 challenge + 15 rank unlocks, thematically matched). The 48
lobby-only extra skins stay FREE — only shared premium skins lock. Gates all three cycle paths.

**Locked-cosmetic visibility** — `REVERTED` (**design change, not defect**). Armory cycle first *skipped*
locked skins/helmets; reversed pre-release to cycle ALL entries with a lock icon + requirement text (cost:
two generator rewrites). ⭐ When classifying REVERTED, separate "it broke" from "the user changed their mind."

**Deployables skill tree** — `REJECTED` (2026-07-13, *"do not build mine"*). Durable finding: the engine
ships `CarryableTurret`/`PortableTurret` (`portableturret.cpp:65/481`), so a deployable .30cal is **wiring,
not new engine work**.

---

<a name="items"></a>
## Items & deployables

**Coop reward items (binoculars airstrike, signal smoke paradrop)** — `SHIPPED-VERIFIED` (fixes driven
by live coop bugs). Per-owner HUD fix (`ihuddraw_*` each target ONE client, so slots 50–53 were
wrongly drawing to everyone; non-owners are now actively cleared), drop-on-death re-pickup carrying
remaining strikes, a red under-glow beacon on the binoc pickup, radio chatter routed to all players.
**⭐ MP AUDIO RULE: for a sound EVERY player must hear regardless of position, use
`loopsound <alias> <vol> levelwide`** — normal minDist emitters are PVS-culled per client.

**Signal smoke stripping German grenades** - `SHIPPED-VERIFIED`, see `archive/features-dated-2026-08.md`.

**Squad ATTACK marker, aim + order voice / lips (squadatk)** - `SHIPPED-UNVERIFIED` (v1.10.96). Attack marker = a red shield badge over the target + an orange disc on him (cgame
`CG_SqDrawAtkMark`, art `gen_squad_atk_icons.py`); waits for the server's ATTACK preview; older cgame / no art /
`coop_sqAtkMark 0` = the ring. Attack order fixes: target hold `coop_sqOrderHold` (default off: A/B cut hits/min),
men take a cover node with a line to him first (`coop_sqAtkLine`); Dying Breath allies aim x0.54 miss share (`coop_eaAllyAim`,
FIDELITY C67b). Order shouts: the user's 12 takes, 5 orders (`my_*` pools, `coop_sqvOwn`), 3 s shared cooldown, 36 m falloff;
mouth moves via game.dll `coop_playertalk` (slot 12, face clips `gen_squad_talk.py`, `coop_mod/sqlip.scr`, `sv_hzmPlayerTalk`).

**Paratrooper squad brain + .30 cal** - `SHIPPED-UNVERIFIED` (bug-3322, mod 56c9359e). `coop_mod/parasquad.scr`: formation/bounding, cover, prone/crouch, gated grenades, room clearing, a manned `30cal.tik`. **Safety = the same-team filter in `Sentient::ArmorDamage`, which does NOT cover attacker == self or an ownerless grenade**; both are closed in script. Test: 0 friendly damage; grenade/prone/covered gun not yet seen. See `proposals/smart_paratroopers_2026-10-04/`.

**Deployable ammo box** — `SHIPPED-UNVERIFIED`. One `50cal_crate` per player per match (entnum-tracked), hold
USE to resupply, `coop_ammobox_refills 2`, `coop_ammobox_amount` (percent). HUD slots 45–47. ⚠️ HUD TGAs: type 2
uncompressed bottom-left (ffmpeg emits RLE top-down); a changed TGA needs a FULL GAME RESTART (cached at registration).

**MG42 / mounted turret overheat** — `SHIPPED-UNVERIFIED`. 6.0 s of fire = 10 s lockout (steam + centerprint;
both hardcoded). AI turrets: same cycle, damage `coop_mg42AiDamage 40` (% of TIK). `coop_mg42AiAccuracyScale` widens AI aim offset for small
squads (1p ×2.2, 2p ×1.6, 3+ vanilla). *Anchor:* `fgame/weapturret.cpp TurretGun::P_ThinkActive`.

**Deployable sandbag cover** — `SHIPPED-UNVERIFIED`. Notsolid bag + 9 `safesolid` boxes 64u tall (bullets stop:
`CONTENTS_SOLID` is in `MASK_SHOT`); off per map via `level.coop_noDeployables`. ⚠️ File `coop_mod/cover.scr`
(`takecover.scr` is the player cover system).

**Build mode: 14 geometry primitives + blueprints** — `SHIPPED-UNVERIFIED`. Textured box primitives
(stock `cube_CampFire.skd` + a per-variant shader) to fake the ~1,653 baked `func_crate` BSP brushes
that cannot be spawned as models. Blueprint format `bpv1`; user saves go to homepath `save/`,
**shipped** templates to `coop_mod/bp/` (a different prefix avoids a homepath twin, bug-960).
⚠️ **ENGINE LIMITS: no runtime shader swap** (script `surface` only toggles skin1/skin2/nodraw),
**uniform scale only** (a single float), no runtime BSP brush creation.
**Allied squad survivability (downed-not-dead)** - `SHIPPED-UNVERIFIED`. `coop_mod/allysquad.scr`. Retail fails a mission when the NPC
squad is wiped, balanced for one player. Ally health scales with players (`coop_allyHealthMult`), and at zero an ally goes **DOWN**:
1 hp + `nodamage` (never 0: such an entity is unkillable, bug-1323), `disable_ai`, the player's own `coop_dbno_*` animations, glow,
overhead star. Revive = stand close, free; `coop_allyBleedOut` 120, `coop_allyDownAt` / `ReviveDist` / `ReviveFrac`. A down ally is
still `isAlive`, so the retail wipe check waits: that is what made it safe to take the blast shield off. [Full record](archive/features-archived-2026-12.md).

**Blast shield narrowed to opt-in** — `SHIPPED-UNVERIFIED` (bug-1586). `sentient.cpp` used to drop
**all** world-attributed explosion damage to allied AI in coop, so mortars and artillery could not
wound, gib or scratch them — the damage never arrived and no gore path ran. Now a per-actor flag
(`blastshield 1`, `Sentient::EventCoopBlastShield`); t1l3's captain and private carry it, since that
is the case it was written for (script `radiusdamage` attributes the bombing run to `world`, and one
600-damage bomb one-shot a ~100hp escort NPC). **game.dll only.**

**New-objective toast** — `SHIPPED-UNVERIFIED`. Brief left-hand card when an objective first goes
ACTIVE, once per objective per player (the push is re-run by the reassert loop, the respawn watcher
and every late join). HUD slots **135-149**, the block `_research/hud_slot_map.md` reserves for mid
overlays: nothing else can be on screen in it (bug-553 was the debrief card and XP popup fighting over
62-69) and >=100 is **fade-exempt**, so it still shows if the HUD has faded after five quiet seconds —
exactly when a new objective tends to land. `coop_objToast` / `coop_objToastTime`.

**Ambient barrage** — `SHIPPED-UNVERIFIED`. `coop_ambience_barrage`: shells land 400-1400 units around
a random living player, whistle-in then a ground-traced burst, and **no `radiusdamage` at all** (user
call) so it can never cause an unavoidable death. Off until `coop_ambBarrage 1` or `level.coop_barrage`.
Distinct from the `coop_ambArtillery` sweetener, which is distant audio at 2000-4000 units with no impact.

**AA emplacements, placeable and crewed** - `SHIPPED-UNVERIFIED`. Three guns, not alike (bug-1581): `flak_emplacement` = the AA
campaign's 88, a `VehicleTurretGun` with **no seat** that the script fires; `aagun_emplacement` (Flakvierling) and `flak88_manned` = the
Breakthrough guns of e2l1, `FixedTurret`, which a **player mans**. Each is one spawn: the base TIKI's own `spawnturret` attaches the
cannon (a later `model` swap would never open the slot). The crew is theatre (`disable_ai` + pose, as e2l1 `FlakGunSetup`) and yields to
a player who mounts; `QueryTurretSlotEntity 0` returns the runtime cannon. Placement `coop_aaCrewFwd/Side/Up` (guesses). ⚠️ Set `startyaw`
again after `.angles`. ⚠️ Keep `coop_*` targetnames: `global/turret.scr` scans `$flak88` / `$mg42` / `$nebel` on every map. [Full record](archive/features-archived-2026-12.md).

**Baked build-mode structures per map** — `SHIPPED-UNVERIFIED`. Build mode is a **capture** tool,
not a persistence layer (bug-1554): it appends paste-ready blocks to `coop_mod/save/build_<map>.dat`
and nothing reads that file at runtime, so a placement is gone on the next map load until it is baked
into the map script. Baked so far: `m3l1b` 34 props + 1 manned MG42 nest (`coop_rear_props`),
`m3l2` **2 manned MG42 nests** (`coop_build_structs`, 2026-08-08). Bake from a label threaded at
**prespawn**, not from `main` — `mg_nest_manned` ground-traces and spawns a live actor. Rename the
`.dat` after baking or the next session's capture appends behind the old content and re-bakes it.

Blueprint shapes were never seen drawn after the root-roll patch (bug-1001).

---

<a name="vehicles"></a>
## Vehicles

**Frame time gate judges its own disturbance (v1.10.119)** - `docs/tools/frametime_gate.py`: 8 rounds, a load log every 10 s next to the result, a round in which another job used half a core or more is replaced (at most 2), verdict with and without the disturbed rounds; anything else is NOT DECIDED, never a pass.

**Joint-angle check of body clips (v1.10.118)** - release gate: `H:/hzm_work/getup/tools/jointcheck.py <pack>` must find nothing on `coop_sprint_*`; the rest is listed. The .117 sprints folded both feet up to 169 degrees against the shin and every other gate passed them.

**Get-up, downed, sprint and pistol movements (v1.10.117)** - `SHIPPED`: get-up in `dbno.scr::dbno_getup`; the engine command `coop_revivesafe 1/0` holds damage off and gives back afterwards what `nodamage`, `takedamage` or the spawn timer asked for meanwhile, so mod and `game.dll` ship together. Crouched sprint: `coop_crouchSprint` (default 1). Rocket tubes and grenades keep the .116 sprint. Adding clips changes the numbers clips are sent by, so `models/player/base/anims_shared.txt` in the stress pak must be generated again (`gen_stress_members.py`) or the new names do not load.

**Bizerte Harbor truck (v1.10.117)** - `SHIPPED`: in co-op it waits up to 20 s for a player in its path, then creeps, moves players aside and passes through whoever it cannot move, without damage. Whoever comes back in uniform keeps empty hands and the disguise.

**Omaha sea with waves (v1.10.116)** - `SHIPPED`: script command `coop_swell` gives the height the clients draw, so boats, players and bodies ride it; flat on Low / Medium or with Water Reflections off, craft still rise. Design and measurements: `docs/proposals/omahawater_phase1/SWELL_DESIGN.md`.

**Disc soldiers' bullet spread (v1.10.116)** - `SHIPPED`: a factor per Frontline mission keeps hits per shot at the .115 level (0.90 / 1.02 / 1.14), Dying Breath has none (bug-14261).

**Truck ride exit, e1l4 (v1.10.115)** - `SHIPPED`: the seat state ends even when nobody is alive or connected as the ride ends (bug-14150).

**t2l2 halftrack + truck coop seating** — `SHIPPED-VERIFIED` (finalized + committed 2026-07-01).
**⭐ SUPERSEDED HARD RULE: riders are now SOLID and take real damage — do NOT re-apply the old
notsolid workaround.** Enabled by engine fixes: glued riders immune to CRUSH/TELEFRAG/FALLING/VEHICLE,
and **⭐ the smooth-ride root cause** — the rider's VIEW was being interpolated independently of the
vehicle, fixed by `cg_predict.c::CG_LockRiderOriginToVehicle` pegging a `PMF_NO_MOVE` rider to the
nearest `ET_VEHICLE`'s own `lerpOrigin`. Seated crouch driven straight from the crouch axis. 16 seats,
ride reinforcements, German loadout; DBNO/deployables/medkit off.

**m1l3a / m1l3b jeep passenger seating** — `SHIPPED-UNVERIFIED` (untested multi-player). The
multi-passenger system was fully written then **disabled with early `end`s (dead code)** so only ONE
player rode. Re-enabled: invisible seat `script_model`s attached to the jeep's `passenger0` tag at
z=+55, glue on spawn, seat freed on death/respawn. Respawn-into-jeep works via a `script_origin`
attached to the jeep feeding all 8 coop spawn slots every second. Officer and DBNO both disabled on
the pure rail-ride maps.

**King Tiger 2nd-player MG gunner slot** — `SHIPPED-UNVERIFIED` (prototype). A second player mans
turret slot 1 while another drives, fixing "foot players get left behind by an escaping tank." Copied
from the confirmed-working jeep recipe (`attachturretslot` + `perferredweapon` + `detachturretslot`
to eject). Deliberately **exposed** — the gunner is not nodamage/notsolid/hidden. Safely no-ops where
slot 1 is absent. Needs in-game tuning on m5l2a/m5l2b. ⚠️ Runtime `$ent model` never re-runs
`OpenSlotsByModel`; explicit-pos `DetachTurretSlot` is **crew-eject only**.

**Jeep .30cal manning pose** — `PLANNED`, measure-first. World gun visible and correct, but the player
stands in a plain arms-hang idle with the weapon holstered on his back. Explicitly queued as
**measure-first**: instrument the live legs state on a turret, then fix the
`VEHICLE_TURRET_START`/`USING` entry edges in `player_Legs.st`, or force the state from
`EnterTurret`/`TurretMove`. Recorded instruction: *"Do NOT guess condition semantics — measure
first."* *Anchor:* bug-309.

---

<a name="world"></a>
## World & maps

**Converted disc missions, v1.10.115 (converter still 1.10.113.1)** - `SHIPPED`: a man is set down beside whoever stands over a ladder hatch, Sealed
Orders and Anchor & Anvil only (bug-13999); wrecks and pieces turn solid only once nobody stands in them (`coop_disc_solid`, bug-14068, 14098); respawn
points on the walked route (bug-14121); low sills (`bg_slidemove`, game + cgame pair, bug-14073); Dying Breath blasts fall off as on the disc
(`self.coop_blastFeet`, bug-14100); warehouse door always opens (bug-14064). **Paradrop men** wait until their place is clear (`paradrop.scr`, bug-14141).

**Spearhead t1l1 drop zone, "Sticks in the Wind"** — `SHIPPED` v1.10.107 (mod `t1l1-dz-combined`). Seven objectives
after the night jump (leg bag, drop zone, glider troops, British captain, AA gun on the tank, windmill, regroup), house crash, gliders, town, boom lights; per-player compass target (`coop_objpos`, `sv_hzmObjPos`).

**Nijmegen Bridge (Frontline 3_1, own disc)** — `SHIPPED` v1.10.107. Third Frontline mission, Holland board,
campaign 1_3 -> 3_1; converter 1.10.107.5. Loading clip: theatre (OPEN.md).

**Dynamic weather v2** — `SHIPPED-UNVERIFIED`. The custom v1 renderer was **retired**;
`coop_mod/weather.scr` is now a thin controller that resolves a theme and execs `global/weather.scr`
for **both** rain and snow, with a random-walk driver over `level.weatherpattern` so storms build and
fade unpredictably. ⚠️ **Never-fired bug:** `coop_weather_init` is threaded from inside
`main.scr::main` but maps set `level.coop_weatherTheme` on the **next** line, so the theme always read
NIL — fixed by waiting for prespawn first. Cvars `coop_dynWeather`, `coop_weatherForce`,
`coop_weatherPin`. Verify via `^~^~^ WEATHER coop=snow`.

**e1l2 invisible walls** — `SHIPPED-VERIFIED` (census-verified: all user trail points 0 blocks). Three
species, all fixed: (1) 33 `trigger_landmine` entities were `damageable=1` and `SetDamageable(true)`
calls `setContentsSolid` — every armed mine was an invisible solid box; changed to
`CONTENTS_WEAPONCLIP` (still in `MASK_SHOT` so shooting mines works, movement passes through, stepping
on one still detonates via trigger touch). (2) The 15cm artillery TIK ships
`setsize (-80 -80 0)(80 80 80)` and stays SOLID; tightened to (-48 -48 0)(48 48 80), cutting 56
blocked grid segments to 20. (3) A 225-segment retail SP-boundary playerclip web on the plateau.
**⭐ FINAL ARCHITECTURE:** regional clip-strip **zones were RETIRED** — see [DECISIONS.md](DECISIONS.md).
**⭐ The SERVER loads `maps/<name>_sml.bsp`**, so the suffix must be stripped. New wall reports are now
pak-only fixes. *Anchors:* `trigger.cpp:3240`, `cm_load.c:856`.

**Destroyable-objective failsafe** — `SHIPPED-UNVERIFIED`. Plant-to-destroy objectives only advance via
the `ThrobbingBox` demolition setthread, so a bombing run or tank shell killing the target **stalled
the mission**. The fix polls the target and fires the box's `BlowUp` (which runs the full canonical
wreck/FX/damage/objective sequence). Wired on t2l1 nebels + tank1, t1l2 flaks, t1l3 flakcannon, e2l1
aaguns, e3l2 cannons. Round 3 added nodamage-until-unlocked protection for objective-critical **tools**
so splash can't soft-lock a map. *Anchor:* `main.scr::coop_watchDestroyable`.

**m3l1b cut FLAK 88 objective** — `SHIPPED-UNVERIFIED`. The level was originally a
destroy-the-emplacements mission whose completion logic still exists in the base script but references
an entity set absent from the shipped BSP; the devs cut it with a block literally labelled
"TEMP TEMP TEMP PREMATURE POOPHEAD ENDING." Re-wired the two 88mm emplacements that **did** ship into
a real objective that gates the exit. v2 wants gun crews, back-field defenders and a plant animation.

**e1l4 alarm silencing** — `SHIPPED-UNVERIFIED`. e1l4 uses a bespoke alarm rather than
`global/alarm_system.scr` and made the switch `nottriggerable` the instant the alarm sounded, so
players could never shut off the sirens. Coop leaves the switch live and routes it through a debounced
toggle with a 3 s arm cooldown so a double-firing switch can't sound-then-silence.

**Aircraft call-ins (C-47 drop, P-47 strike, Stuka dive)** - `SHIPPED-UNVERIFIED` (bugs 3380-3384, mod a573e8a8,
engine 30ee0561). `coop_mod/aircraft.scr`: scaled-down planes at scaled real speed/height (look like 300-600 ft),
moved every server frame, `+broadcast` (above-sky planes were never sent), heights from the generated
`aircraft_envelope.scr`, C-47 V of three with jumpers from the doors, P-47 pair / 70-deg Stuka dive with
ballistic bombs, shootable Stukas that crash. cgame: Doppler, fog see-through. In engine: smooth (0 still
frames, was 22-61%); shoot-down seen (m2l3 flak, finair); Doppler, fog maps not yet. Traps: `archive/traps-aircraft.md`.

**Cut-content restoration wave 1** — `SHIPPED-UNVERIFIED`. Inventory of ~2,600 unused dialogue aliases,
317 never-aliased MP voice-command wavs, 7 unused music tracks, a cut player-mannable FLAK-88, a cut BT
rowboat assault, cut map t3l3, hidden MP player models. **⭐ The MP hitmarker is DISABLED at retail** —
the engine already plays alias `dm_hit_notify` on damage but it is aliased to `null.wav`, so one alias
line restores it. Wave 1 restored ~15 voiced lines across 5 maps. **⭐ Engine alias PREFIX rule:**
calling `dfr_call_ap4357` auto-randomizes takes 04/05/06.

**Retail objective strand risks** — `OPEN`, no P0s. Two P1s, both on SH **t2l1** — the only genuinely
strandable retail map: the nebelwerfers are immune only to bullet/bash and their objective flag is set
**only** by the sticky-plant path (a grenade kill blocks endlevel forever), and Tiger tank #1 has no
death-thread equivalent to tank2's. The coop throbbox `BlowUp` failsafe covers t2l1 — **verify it
covers grenade-kills before re-fixing.** Fixed in the same pass: `maps/m2l2b.scr:87` called a label
that never existed (retail typo), killing the init thread on the majority path. ⚠️ **Audit gap:** SH
`gags/` sources are absent from the original-scripts tree, so t1l1/t1l3/t2l4 endings are unaudited.

**Unimplemented `addon_*` entity classes** — `OPEN`. ~1,000 entities across ~140 distinct `addon_*`
classes on all 9 SH + 11 BT maps (AA has zero — expansion-era tech); OpenMOHAA implements **none**.
Three fallback tiers: TIKI-declared classname spawns a working class but loses addon extras
(soundset prefix, crew keys, facing); model-only = a visible statue with zero behaviour; no model =
invisible nothing. Highest risk: `turretweapon_german_mg42` ×49 across 13 maps, and large `ai_*`
placements (e2l3 ×50 Italians) that could mean empty battles. **These are candidates prioritised by
playtest reports, not 1,000 confirmed bugs.** e3l3 is the fix template.

---

<a name="weapons"></a>
## Weapons & cosmetics

**18 extra WW2 weapons (S93 pack)** — `SHIPPED-VERIFIED`. 18 net-new guns with zero overwrite of
vanilla/coop assets, each given a unique name/weapontype/weapongroup. Ships as a **standalone
`zzzzz_xw_weapons.pk3` that `build.ps1` does not manage** — source lives at
`C:\mohaa-coop-dev\_xw_weapons\` (untracked, outside both git repos) with its own hand-rolled
`_pre_<feature>_bak` chain, and `publish_release.ps1` stages it from the **deployed** maintt copy, so
source and shipped artefact can silently diverge. **⭐ bug-494 (found in play — only 39 of 71 guns were
reachable): the TIK `rank <order> <power>` FIRST number is a GLOBAL weapon-select slot shared across
weapontypes**, and every import had copied its parent's order. **Any future import must get a unique
order.** ⚠️ Non-Boom sounds are ripped from other games and must be swapped before any public release.

**xw guns hip-fire** - `SHIPPED-UNVERIFIED`. The S93 pack ships its pistols with `semiauto` commented out, so the hip route landed in
`CHECK_PRIMARY_ATTACK_FULLAUTO`, which knew only smg/mg classes. Fixed at both ends: 11 TIKs + rifle/pistol fallback rows in the
statemap (also the scoped StG44 and the FG42). Probe `coop_fireDebug 1`. [Full record](archive/features-archived-2026-12.md).

**Visible holstered weapons ("weapons on back")** — `SHIPPED-VERIFIED` (dedicated boot m1l1:
`WEAPDBG ATTACH holster=1 tag=Bip01 Spine2`). **EA shipped the complete visible-holster system and
disabled it with comment slashes** — 79 retail TIKs have commented `holstertag`/`holsteroffset` lines.
Uncommented 27 mod TIKs + class templates for 10 more + all 32 xw pack TIKs. Engine fix:
`holsterOffset` was stored but never passed to `attach()`. **Bonus: idle map AI now visibly carry slung
rifles.** Known minor: a weapon given but never drawn stays hidden until first cycled.

**Helmet unlock gate at WEAR time** - `SHIPPED-UNVERIFIED` (bug-1578). `helmet_apply`, the one place every spawn, revive and skin change
passes, checks range and unlock and falls back to index 1, never "nearest unlocked" (looks would drift per map load). A stale index
above `coop_helmetCount` used to break the attach. `helmet_lockNotice` speaks once per item, as the archived `,hn` token is resent. [Full record](archive/features-archived-2026-12.md).

**Live helmet switcher** — `SHIPPED-UNVERIFIED`. 12 options; hides the model's baked
`surface us_helmet` and attachmodels a skeleton-less static helmet prop to `Bip01 Head` — both
replicate through entityState so teammates see it. Re-applied every spawn (`InitModel` wipes surfaces
and attachments). **⭐ The definitive placement came from copying the gear helmet that already works:**
`us_helmet.skd`'s 147 verts are all single-weighted to bone 8, so its weight offsets **are** exact
head-local coordinates. ⚠️ bug-533: `surface us_helmet -nodraw` **unquoted** parse-killed `helmet.scr`
and cascaded to kill the **entire name-command bus** (helmet + sandbag + medkit + emotes all silently
dead).

**Helmet pop-off** — `SHIPPED-VERIFIED` (dedicated probe). **Not cut content** — 131 human TIKs carry
`sethelmet`, and pops were firing all along but invisible (5 s despawn, silent, never settled, half the
lateral toss lost). Fixed: `EV_Stop` wired to `HelmetTouch` (`G_Impact` skips `SOLID_NOT` so `EV_Touch`
never arrives), lifetime cvar `g_helmetlife 30`, landing clank, and a vanilla `VectorScale`→`VectorMA`
bug that discarded the first lateral velocity component. Reusable probe: `coop_helmtest 1`.
⚠️ **NOT-POSSIBLE correction: helmet pop can never strip a PLAYER's helmet** — zero of the mod's 28
`models/player/*.tik` carry `sethelmet`, so `WearingHelmet()` is always false. The earlier "verified
working in coop" note was about **actors**.

**Gun bracing (bipod / supported aim)** - `SHIPPED` v1.10.33, prone since .110 (bug-13518). `Player::TickCoopBrace`, `coop_brace*` cvars,
no turret swap. Record: [`archive/features-dated-2026-08.md`](archive/features-dated-2026-08.md); the plan it came from is archived. [Full record](archive/features-archived-2026-12.md).
**Finish emblems + gun pictures (v1.10.115)** - `SHIPPED-VERIFIED` on the player's own gun; on other players' guns seen on BAR and Johnson,
partly on Garand, Thompson, MP40. The five finishes that promise an emblem (Airborne, Airborne 101st, Afrika Korps, Parade, Trench Art) show
it: places per gun from `gen_finish_spots.py`, also on comrades' and dropped guns; "Take it off" is kept and sent (bug-14037). ⚠️ A finish gun is
`<gun>_fs2_<finish>.tik` in `zzzzzzzzzz_coop_finishes_hd.pk3`: a table keyed on the plain name misses it. Gun pictures and meshes live in the
small-fixes pak (`gen_smallfix_pak.py`; bugs 14026, 14028, 14036, 14082, 14115, 14139); Bench turn of the Bren and Vickers-Berthier: bug-14106.

**Limb dismemberment (Gore)** — `SHIPPED` v1.10.107 (`dismember-eng` / `-mod`). Renderer cuts the
mesh along the limb isoline and caps the stump (`renderercommon/hzm_limb_core.inl`, gl1 + gl2); 12 cuts plus the neck
(decap = cut 13, the head is a limb piece); pieces are physics objects that never leave the map; shotguns take legs;
a living cut writhes and bleeds out (`coop_mod/dismember.scr`, `coop_maim_*` aliases in `coop_wounded.tik` - the late
pak carries a whole-file copy, rebuild it with any edit); pools, splatter and wall blood share one look. Host Rules row
**`coop_gore` 0/1/2** (Off / Low = blasts on the dead only / Full); `com_blood 0` forces Off. **Waist split
(`coop_limbWaist`) and craters (`coop_limbCraters`) ship OFF** - not QA'd. Plan: `docs/proposals/gore_2026-10-05/PLAN.md`.

---

<a name="tooling"></a>
## Tooling

**Map-rotation test harness** — `SHIPPED-VERIFIED`. `coop_maptest 1` = load-time smoke test, `2` =
teleporting patrol through AI areas; `coop_maptest_dwell` tunes dwell. Banners prefixed `^~^~^`.
Launch method and the `g_scriptcheck` crash gotcha: see CLAUDE.md § Running and testing.

**Regression harness** — `SHIPPED-VERIFIED` (produced bugs 1218–1220 on 2026-07-29). Lives at
`C:\mohaa-coop-dev\_research\regression\` (`regress.ps1`, `regress.py`, `hzmreg/`, `roster.json`,
`baselines/`, `runs/`). **Currently the project's only working automated verification** - promote it
out of `_research` ([TRAPS T12](TRAPS.md#t12)).

**Autonomous combat-verification rig** — `SHIPPED-VERIFIED`. `coop_botInput 1` injects the HOST
client's usercmd — aims at the nearest visible German and **fires real bullets**, which is what makes
AI genuinely engage (a script `damage` event does **not** — damage attribution is not target
acquisition). Pair with `coop_aiCombat 1/2` and `coop_aiBehav 1/2`. Reliable metric is **cumulative
displacement**, not instantaneous counts. **⭐ Key lesson: an autonomous feel-rig's real value is
catching a feature that SILENTLY DOESN'T FIRE** — which "looks-right, go-check" never would.
⚠️ The documented revert path (`scratchpad/coopaudit/REVERT_botinput.md`) is **gone**, and the engine
change is still live in `player.cpp`.

**Coop self-test suite** — `SHIPPED-UNVERIFIED`, undocumented in every index. **11 files**:
`coop_selftest.scr` (base: `weaptest_run`, `dbnotest_run`, `dbnoteam_run`, `xptest_run`,
`scaletest_run`, `wintest_run`) plus 10 per-subsystem —
`{dbno, engine, keyitems, objectives, officer, scaling, triggers, vehicles, weapons, xp}`. 23
references in `main.scr` across the gated block at `:171-238`. (There is no `_loadout`, `_ai` or
`_medkit` module — earlier records claiming 12/13/14 files are wrong.)

**Coop test menu** - `PLANNED`, 94 tests across 10 subsystems; state in
[OPEN.md](OPEN.md#planned). One finding in it worth permanent watch: `replace.scr:485`
`player_origin` is an **intentional infinite `while(1)` crash trap** that hangs the server rather than
erroring (*"outdated func used, crashed game on purpose"*).

**`md5_2_skX` model converter** — `SHIPPED-VERIFIED`, round-trip validated. Unblocks importing
CC0/Blender models with no 3ds Max. The 2012 tool needed a self-contained `skx_format.h` redeclaring
su44's struct names with byte-identical layouts. ⚠️ **RAW OUTPUT IS ENGINE-LETHAL (bug-1002):** it
writes `ofsCollapse`/`ofsCollapseIndex` = 0 and the engine reads both unconditionally →
`TIKI_SortLOD` stack OOB → access violation in `Entity::setModel`. **Every converted skd must go
through `skd_add_collapse.py` + `skx_validate.py`.** It also hardcodes a −90 X roll on the root bone.

**Blender sprint carry-pose edit** - `PLANNED`, paused by the user ([OPEN.md](OPEN.md#planned)). The
pipeline works; bug-295: **MOHAA rigs have 3 roots** (`Bip01` plus both feet as IK goals).

**Installer** — `PLANNED`, **do not execute until explicitly asked**. Inno Setup 6,
`PrivilegesRequired=lowest` so it installs to `%LOCALAPPDATA%\MOH Coop Trilogy` with no UAC, GOG
registry detection via Pascal scripting, desktop shortcut, built-in uninstaller. Git-tracked in the
allowlist repo (so it has real history, unlike the mod).

**Coop dev tools** — `SHIPPED-VERIFIED`. `coop_dev 1` enables dev features. Cheat-flavoured actions
route through script events (`self noclip` / `self nodamage`) to bypass the latched `sv_cheats` gate.
A give-next-weapon cycle per category covers the imported guns.

**MP/coop isolation gate** - `SHIPPED-VERIFIED` (bug-2579, 2026-09-13). `docs/tools/check_mp_isolation.py`
runs in `build.ps1` BEFORE packing and throws on a failure, a missing tool or no `0 FAILED` summary;
`publish_release.ps1` aborts on a failed build and the watchdogs do not relaunch on stale pk3s.
`check_mp_isolation_selftest.py` proves the checker can fail.

---

<a name="networking"></a>
## Networking

**NAT hole-punch rendezvous, Phase 1** — `SHIPPED-UNVERIFIED` (signaling verified end-to-end locally;
no real-world friend test). **⭐ Our stack was already punch-friendly:** one shared UDP socket, the
server answers `getchallenge` from any address, and the **client re-latches the server address to
whoever answers** (`cl_main.cpp:2347`), so NAT port remaps are handled for free. Daemon + engine hooks
built; a fake joiner received a real punch burst from game port 12203. NAT exe deployed but **dormant
by default**. Blocked on the user having no VM. Honest odds 75–85%; symmetric NAT and CGNAT still need
port forwarding. ⚠️ MOHAA OOB packets are `4×FF` + a **direction byte** — omit it and the server
silently runs nothing (bug-1143). ⚠️ The engine-side commit records an unresolved **dedicated-server
crash under investigation** with no follow-up found.

**Public name (v1.10.120)**: Medal of Honor Ultimate Assault, formerly MOH Coop Trilogy. What deliberately keeps the old name (GitHub address, download names, install and server data folders, firewall rule, icon file names, report zip): `docs/proposals/rebrand_2026-12-26/INVENTORY.md`. `updater.ps1::RenameShortcuts` renames an install's old shortcuts once.

**Ultimate Assault Server window** (was MOH Coop Server) - `SHIPPED-UNVERIFIED` (v1.10.88; harness-tested). Shortcut "Ultimate Assault Server" -> `installer/servergui/hzm_server_gui.ps1` (WPF). Unconverted disc boards greyed (bug-11616). Dedicated (hidden WMI supervisor, bug-11282) or listen (iGPU = gl1 + Low). Settings pages = `docs/generated/server_settings.json`; only changes are written. `updater.ps1` makes the shortcut once. Records matches (sv_autoRecord). Rig: `H:\hzm_work\servergui\tools\selftest.ps1`.

**Server-command filter hardening (SEC1)** - layer 1 `SHIPPED-VERIFIED` (bug-2580, runtime-verified
2026-09-13): `cg_servercmds_filter.cpp` splits statements exactly like `Cbuf_Execute` and checks what a
server-stuffed `vstr` would expand to, failing closed (rules: [TRAPS T8](TRAPS.md#t8)). **Layer 2**
(bug-2580 follow-up, commit dab3af77) is `BUILT+SELF-TESTED`, runtime covtrace pass pending: exe-side
filtering of every server-origin command via per-byte origin tags, a shared `cmd_filter.c` with the
cgame filter, a refuse/validate guard list, and a cgame API handshake bumped v3->4.

---

<a name="mp-modes"></a>
## HZM Multiplayer modes

Eleven competitive modes selectable from the HZM MP menu, isolated from the coop mod by the
`check_mp_isolation.py` contract (22 clauses). All modes run under `g_gametype 2` (Team Match)
with the engine's frag/round/time limits zeroed and the mode script driving the win condition.
Mode selection sets `coop_mpMode` via bridge cfgs under `ui/coop_mpmenu/`; `mp.scr` dispatches
into each mode's script through three seam labels (`mp_modeGiveKit`, `mp_modeTick`,
`mp_modeOnDeath`). Weapon kits come from `mp_armory.scr::giveKit` (MP-isolated armory).

| Mode | Script | Status | Win condition |
|---|---|---|---|
| Gun Game | `mp_gungame.scr` | SHIPPED | Cycle through weapon tiers on kills; first to finish wins |
| King of the Hill | `mp_koth.scr` | SHIPPED | Hold the hill zone; first team to time threshold wins |
| Last Man Standing | `mp_lms.scr` | SHIPPED | Limited lives; last team alive wins |
| Freeze Tag | `mp_freezetag.scr` | SHIPPED | Freeze enemies on kill; thaw allies by standing near; win = all enemies frozen |
| Push | `mp_push.scr` | SHIPPED | Attackers push through objective zones; defenders hold |
| Search & Destroy | `mp_snd.scr` | SHIPPED | Round-based; plant/defuse a bomb at target sites |
| Demolition | `mp_demolition.scr` | SHIPPED (symmetric 2026-09-15) | Either team plants on the enemy's spawn-derived site; no-respawn rounds; gt2 team board (bug-2645) |
| Capture the Flag | `mp_ctf.scr` | SHIPPED | Carry enemy flag to your base; first to score limit wins |
| Build-A-Base | `mp_buildabase.scr` | SHIPPED-UNVERIFIED | Real AlienX port: carry from spinning stations, USE-aim laser, FIRE to place; then FIGHT behind your cover (bug-2635) |
| Base Assault | `mp_baseassault.scr` | SHIPPED | 3 bases/team (1-3 on SP maps) from spawns or authored; plant to destroy enemy bases, defuse yours; SP-map treatment bug-2639 |
| Prop Hunt | `mp_prophunt.scr` | SHIPPED-UNVERIFIED | AXIS hide as statics ([USE] cycles), ALLIES hunt after a hide phase (bug-2641) |

**Shared infrastructure:** `mp_bots.scr` (bot seeding), `mp_rounds.scr` (round manager for
round-based modes), `mp_hardcore.scr` (Hardcore modifier — 50 HP, no crosshair/stamina/HUD, MAGS on reload), `mp_medkits.scr`
(medkit self-heal, ceiling = real max_health, bug-2642),
`mp_dbno.scr` (DBNO in MP: **never downs anyone**, Host Rules row hidden, bug-3092), `mp_spawnprotect.scr` (post-spawn invulnerability, drops
on fire; default-on `coop_mpSpawnProtect`, bug-2640), `mp_vehicles.scr` (vehicle/emplacement framework,
below), `mp_realism.scr` (realism settings). **Build-A-Base** is a faithful port of the real AlienX
`basebuild.scr` (bug-2635, `SHIPPED-UNVERIFIED`): spinning pickup stations → carry a ghost → USE-aim a
`func_beam` laser → FIRE to place solid cover, then FIGHT; deferred remover-laser/lifts/teleporters/turrets.

**MP vehicle system** (2026-09-15, framework `SHIPPED`, interactive loops playtest-gated; bug-2643) — host
toggle `coop_mpVehicles` (default off), 5 SP arena maps, placements harvested from UberMod (generated
`mp_vehicle_maps.scr`). Five `veh_*`: team-aware **AT pickups** (allies→bazooka, axis→panzerschreck),
**flak88 + nebelwerfer** (mannable `FixedTurret`s, native use/aim/fire), **drivable
jeep + tank** (native `attachdriverslot`/`attachturretslot` crewing; tanks immune to all but rocket/falling,
so only the AT pickups kill them). All 5 spawn-verified; board/drive/fire need a playtest. **Freeze Tag**
gained a **meltgun** thaw (bug-2644): aim+fire to weld a frozen teammate free.

**Base Assault** (2026-09-14; SP-map treatment 2026-09-15) — bases plant/defuse (USE 15s/10s) + 60s fuse,
destroy-all-enemy-bases to win, 30-min cap. Derived from spawns on stock maps; on the 5 SP
arena maps it script-spawns authored spawns + hand-placed bases (generated `mp_baseassault_maps.scr`, dynamic
1-3 base count, bug-2639) via a Campaign-Maps picker.

**Speed fix** (bug-2629) — coop's `sv_dmspeedmult 0.6` leaked into MP; `mp.scr` resets `sv_dmspeedmult 1.1` + `sv_runspeed 287`, `start_server.cfg` restores coop on return.

**Bot leak fix** (bug-2630) — `sv_maxbots`/`sv_numbots`/`sv_minPlayers` leaked MP→coop; `start_server.cfg` now zeros them.

---

## Archived feature records (2026-08 / 09)

Low-health limp, AI voice nationality, the covtrace/covwalk coverage sweep, the m1l1 corkboard loading screen, the 2026-08-30 inert-feature sweep (bugs 2176-2182), the Omaha batch and m2l2a Phase C contain, and the m2l2a stealth foundations (v1.2.5, verified in play): full write-ups in [`archive/features-dated-2026-08.md`](archive/features-dated-2026-08.md). All still ship; none is superseded.

## Ragdoll physics (v1.4.0 opt-in, v1.4.1 ON by default) - SHIPPED

`cg_ragdoll.c`; `coop_ragdoll 0` = retail deaths. Record: [`archive/features-archived-2026-12.md`](archive/features-archived-2026-12.md).
