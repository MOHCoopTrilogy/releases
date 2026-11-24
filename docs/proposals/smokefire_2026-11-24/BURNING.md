# Burning soldiers - set enemies on fire, make them react and burn up (2026-11-24, PLANNING ONLY)

User (2026-11-24): *"research how to set enemies on fire too, and how to get them to react to it and burn up,
including how the gore system fits."* Part of the smoke & fire update ([PLAN.md](PLAN.md); the living-fire design is
section 6b, the prototype is `coop_mod/firespread.scr`). **gl2 only** (user: no gl1 work; gl1 must only not crash).
No code ships with this file. Vetting record at the end (section 11).

---

## 0. The short version

- **MOHAA has the hooks but no feature.** The means of death `MOD_FIRE` (21) and `MOD_ON_FIRE` (23) exist and the
  engine already treats them as *no bleed, no gib, unblockable*, and prints "was burned up by". Sentient even has
  the members of a burn system inherited from FAKK2 (`on_fire`, `on_fire_stop_time`, `on_fire_tagnums[3]`, events
  `onfire` / `stoponfire`) - but every function body is a stub that prints *"not implemented. Needs fixed"*.
  There is no flamethrower, no molotov weapon, no scream sound and no burning-soldier script anywhere in AA, SH or BT.
- **The content we need is mostly there:** an unused retail death anim `death_fire.skc`, the panic run-intro anims
  (already used by `wounded.scr`), a dive roll, a writhing idle, ~270 German pain/death lines, our own fire emitters
  with a built-in flickering fire light, and a per-surface skin ladder with exactly the room a char look needs.
- **The mod already burned one man once:** `finale_m2l3_cine.scr::cin_victim_burn` attaches `coop_fire_s.tik` to
  `Bip01 Spine1`, runs him a few steps and drops him. The MVP is that recipe made general, capped and safe.
- **Recommended MVP: script + content only, no new binary.** A server-side `coop_mod/burning.scr` that ignites
  enemies standing in grown fires and some enemies caught by blasts on fuel, drives a 4-8 s panic (scream, flail,
  erratic run, collapse or drop-and-roll), kills through the real damage path with `MOD_ON_FIRE`, chars the body
  with a new skin family, and leaves a smouldering corpse. Behind one server setting, default off until verified.
  The review (section 12) found five ways the first draft would have broken: a bullet-proof burner, a badplace that
  never expires, the 16-children attach cap, kill credit, and drivers outside the shared guard - all folded in.
- **Later phases** add game.dll gore gates (no fresh blood on burnt bodies, charred gibs), a smooth gl2 char
  progression through the already-networked `shader_data`, and - only if the user wants it - players catching fire.

---

## 1. What MOHAA (and this mod) already has

### 1a. Engine (`H:\hzm_work\eng-hotfix13661`, branch `rel-1.10.38-engine`)

| fact | anchor |
|---|---|
| `MOD_FIRE` = 21, `MOD_ON_FIRE` = 23 (enum order; script `damage ... 21` already used by the firespread poll) | `fgame/bg_public.h:579-581` |
| both never bleed and never gib; `MOD_ON_FIRE` cannot be blocked at all, `MOD_FIRE` not by a small block | `fgame/sentient.cpp:5117-5119` (ShouldBleed), `:5166-5168` (ShouldGib), `:2299/:2313` (CanBlock) |
| obituary text "was burned up by" for LAVA / FIRE / ON_FIRE - **players only** (`Player::Obituary`); an actor's burning death prints nothing | `fgame/player.cpp:3357, 3455, 3785` |
| an attached child is capped: **`MAX_MODEL_CHILDREN` 16 per entity**, `attach` returns false silently when full; an actor already spends ~12 (8 wound props, drip, held + holstered gun, grenade). `~Entity` removes all children with the parent | `fgame/entity.h:193`, `entity.cpp:3879-3898, 1884-1890`, `sentient.cpp:4888-4892` |
| `Actor::HandlePain` returns at once when `enablePain` is off, and runs `global/pain.scr` (our handler) and enters `THINKSTATE_PAIN` only when `nolongpain` is off | `fgame/actor.cpp:5757, 5776-5785` |
| `level badplace name origin radius [team] [lifespan]`: the lifespan is an **absolute `level.time`** and needs the team argument, which accepts only american/allies/german/axis (anything else throws) - so a team-less badplace has no lifespan; remove it with `level removebadplace` (what firespread does) | `fgame/level.cpp:614-625, 2559-2577, 2652` |
| FAKK2 burn state on every Sentient: `on_fire`, `on_fire_stop_time`, `next_catch_on_fire_time`, `on_fire_tagnums[3]` (three tags meant to carry flames), archived | `fgame/sentient.h:240-243`, `sentient.cpp:912-917, 5468-5473` |
| `TryLightOnFire`, `OnFire` ("called every frame when the sentient is on fire"), `StopOnFire`: **stubs**, print "not implemented"; the only call site is inside a commented-out block | `sentient.cpp:5768-5780`, `:1909` |
| Player: `if (on_fire) Sound("snd_onfire")` every 4 s - **no `snd_onfire` alias exists in any pak**, so enabling it as-is would log the "needs an alias" error (bug-2280 class) | `fgame/player.cpp:8324` |
| per-surface skin index is **3 bits (0-7)**: bits 0-1 + bit 6 (`skin4`), reachable from script as `surface <name> "+skin4"` (quotes mandatory - unquoted `+` is a parse killer) | `qcommon/q_shared.h:2258-2262`, `fgame/entity.cpp:4373` (bug-2080) |
| a surface can declare **at most 8 skins** (`MAX_TIKI_SHADER` 8, mirrored by `MAX_TIKI_LOAD_SHADERS`, bug-2082) - indices 0-7 fit exactly, nothing more | `tiki/tiki_shared.h:113`, `qcommon/tiki.h:65` |
| an index past a surface's skin count draws **skin 0** (clean) - a model missing the new skins degrades silently, never crashes | `renderergl2/tr_model.cpp:1894-1897` |
| every gore skin writer **preserves bit 6**: they mask only bits 0-1 (`~(BIT0|BIT1)`) - blood tiers, the disfigured head, gib skins, heal, the decap head gib | `sentient.cpp:2963, 3018, 3489, 3611, 4178` |
| `setshaderdata d0 d1` (vanilla script command) writes `entityState.shader_data[2]`, networked as floats; for skeletal entities cgame passes them to the refEntity when non-zero (else `tag_num` / `skinNum`); gl2's only reader is `tcMod ... fromEntity` | `entity.cpp:1263, 5807`; `qcommon/msg.cpp:1474`; `cgame/cg_modelanim.c:3662-3672`; `renderergl2/tr_shade.c:286` |
| per-entity `shaderTime` reaches the renderer **only for vehicles** (`CG_ModelAnim(cent, qtrue)` for `ET_VEHICLE` only) - a time-driven char shader would not start per actor | `cgame/cg_ents.c:619-633` |
| client ragdoll serves **tag orientations** to attachments ("Hook B"), so a flame entity attached to a bone rides the ragdolled corpse; 17 sim bones incl. Spine1/2, both forearms, both calves, head | `cgame/cg_ragdoll.c:19-24, 74-100` |
| `Vars()->GetVariable("deathanim")` - game.dll already reads a script entity variable on a Sentient; the pattern for a C++ gore gate on `coop_burnt` | `sentient.cpp:4652` |
| actor think states: no burning / panic state. `THINK_BADPLACE` (actors flee a badplace by themselves) is the engine-native "get away from the fire"; note the getter name swap with grenade (bug-2484) | `fgame/actor.h:352-388` |

### 1b. Game assets (read-only scan of `main`, `mainta`, `maintt`)

**Animations** (all `SKAN` v13, the same human skeleton):

| anim | where | aliased for actors? | use |
|---|---|---|---|
| `deaths/death_fire.skc` (57 KB, longer than `death_chest`'s 39 KB) | `main/Pak0` | **no** - only in the orphan `models/human/deaths.tik`, which no model includes | the burning death. Unused retail content: **check it by eye first** (could be unfinished) |
| `walks_runs/scared_run_intro(_b,_c)` = `scared_run_intro` random group | `new_generic_human.tik:720` | yes (`wounded.scr` uses it, "one second of visible panic") | ignition flinch / panic start |
| `death_run01-03` (`death_run`) | stock | yes | a running burning man dropping |
| `death_gassing02` (`death_frontchoke`) | stock | yes | fallback choking/clawing death |
| `misc/PANICidle(01)` (`facial_idle_panic`) | stock | yes (facial) | screaming face while burning |
| `24A207_DiveRoll` | `level_t2l4.tik` (mainta/maintt) | only via that map's include | drop-and-roll candidate |
| `A_11_writhing_idle` | `level_e1l1.tik` (maintt) | map include | on-the-ground burning before death |
| `A_21_passenger1_panic` | `level_e2l1.tik` (maintt) | map include | flailing candidate (upper body; check) |
| `rifle/pistol/grenade_prone_roll_left/right` | weapon packs | yes | **not usable**: prone-pose anims on an AI, and AI prone is a rejected crash road (DECISIONS) |

The scripted-pack anims reach every map the way `coop_wounded.tik` did (bug-1818): a new
`models/human/animation/scripted/coop_burning.tik` `$include`d in our `new_generic_human.tik` override's
unconditional block. Never per model TIK (DECISIONS, `MAX_TIKI_ALIASES`). ~6 aliases against `MAX_TIKI_LOAD_ANIMS`
8192 - ample; the m1l1 truck ride stays the regression canary.

**Sounds:** no scream, burn or "Feuer" alias exists. German lines: `snd_den_pain_generic1-99` and
`snd_den_death_generic1-99` (`sound/dialogue/Generic/G/...`, `dialog streamed`, range 300-1000/4000). Measured: 272
loose generic pain/death WAVs, median **0.60 s**; the longest German ones are `pain/hit_014g` 2.21 s,
`death/den_death_27` 2.04 s, `death/dth_001f17` 1.92 s, `dth_001d30` 1.83 s, `dth_001d14/17` 1.70 s, `hit_g_005a`
1.63 s. A burning man's screaming is therefore a **chain** of 2-3 of the longest lines, or a sourced scream set
(user picks audio by ear - put candidates on a page). Fire models stay **silent** (bug-2313, user).

**Effects:** `models/emitters/coop_fire_s/m/l.tik` (`docs/tools/assets/fx/pak/`) - flame + embers + smoke +
`firelight 1.0 0.5 0.18 445 0.22` (the flicker light, culled at `coop_fireLightDist`); the `cfx_flame` fade fix
(bug-11548). Retail flame sprite flipbooks `flamer_01-25` (not a flamethrower - a sprite in `sprites.shader`).
Charred retail textures exist for vehicles only (`carburnt`, `bmw_char`, `charred`, `decals/char.tga`).

**Ignition-relevant content:** `global/firedeath.scr` (m6l3c: a player in a fire trigger for 0.5-1 s gets an
`explosion_conflagration` and `radiusdamage 4000`) - the only vanilla "death by fire", and player-only. Fuel props
(`fuel_tank(s)`, `fuel_coupler`, `_d` destroyed variants) in mainta/maintt; exploding barrels; the Sealed Orders
molotov barrels (`coop_fl_1_1`, bugs 10953 / 11087). **No flamethrower and no molotov weapon in any of the three
games** (PLAN.md inventory agrees).

### 1c. This mod

| system | what we reuse | anchor |
|---|---|---|
| living fire prototype | fire registry (`level.coop_fsOrg/Stage/State`), the shared 0.5 s damage poll, the sliced actor sweep, no-fire volumes, map / MP / disc / Omaha gates, `traced` material test | `coop_mod/firespread.scr` (`fs_damage` :377, `fs_sweepActors` :431, `fs_blocked` :39) |
| damage handler | every pain arrives with `meansofdeath`; rank-and-file HP is buffered (`coop_aiBuffer`, 1000 if unset, bug-1733) and the real HP is `flags["coop_actorActualHealth"]`; kills go through `damage 150000`; kill credit reads `self.fact.attacker`, written only on pain (`:1083`, `:1791-1797`); same-frame pain events are dropped (`global/pain.scr` `coop_painFrame`); actors with `coop_actorStopPainHandler` never reach it - and that flag is NOT a boss marker (also detached handlers `:1145`, the unsponge sweep `:540`, limpers, VIPs) | `aihandler.scr::actorPainHandler` :1067, `handlePain` :1192 |
| panic / flee recipe | `enableEnemy 0` + `forceactivate` + `anim_scripted scared_run_intro` + `wait 1.1` + **`anim "idle"`** + `enableEnemy 0 -> 1` + `forceactivate` + `runto`, poll-and-reissue; the **un-buffer step** before `nolongpain` (real HP back into `health`, `coop_actorStopPainHandler 1`) so the actor stays killable; kill through the real death path, never `remove` | `coop_mod/wounded.scr:222-230, 323-332` |
| special death anims | `self.deathanim` is honoured by our `anim/killed.scr:81` (`global/setdeathanim.scr` sets it) | `anim/killed.scr` |
| scene-actor guard | `officer.scr::coop_isProtectedActor` - the ONE shared "leave this actor alone" test (TRAPS "Coop systems that touch EVERY actor") | `officer.scr:2278` |
| corpses | persist (`coop_corpseLife` FORCED 0, `autoexec.cfg:441`); shootable; corpse gore keeps running | `coop_mod/corpse.scr`, bug-1321/1975 |
| gore | T1 blood skin tiers, T2 drip + pool, T3 bone wound props, T4 renderer UV wounds (gl2 GPU compositor), headshot face, chunks, decap, artery | [gore PLAN](../gore_2026-10-05/PLAN.md) section 1; `sentient.cpp` `CoopGore*` |
| burning one man | flame on `Bip01 Spine1`, runto, drop, the body smoulders | `finale_m2l3_cine.scr::cin_victim_burn` (~:2130) |
| AI avoidance | `level badplace <name> <origin> <radius>` with **no team argument**, removed by name with `level removebadplace` (firespread does exactly this, `firespread.scr:256, 282`); PLAN.md 6b's "every badplace gets a duration" cannot work without a team - see 1a | PLAN.md 6b; `level.cpp:614` |
| per-actor drivers outside the shared test | `officer.scr::coop_wave_hunt` re-pushes every 1.5 s unless `coop_retreating` / `coop_smokeHold` / `coop_assault` (`:1515`, bug-3976); `reinf.scr:349, 591`; the surrender / arrival-slide / prone bouncers check `coop_surrendered` / `coop_aiDisabled` (`officer.scr:2667, 2906, 6018, 6046, 6136`); `blastreact.scr::arm` on blast hits; the HURT branch (hp < 40: `type_attack cover` + canteen, `aihandler.scr:573`) | the smoke-hold recipe sets the flags they honour |

---

## 2. Ignition - what sets a man alight, and how we detect it

Detection is **registered or delivered, never discovered by polling the world** (the 6b rule). Three entry points,
all ending in one function `burning.scr::ignite <actor> <igniter> <cause>`:

| source | detection | default chance |
|---|---|---|
| **standing in a grown fire** (living-fire spread fires, burning wrecks, map fire emitters, burning barrels) | firespread's existing `fs_damage` poll already knows which actors stand in which fire (`fs_in`); add one `thread ignite` call there. Works even with `coop_fireSpread 1` (visual) if burning is on - the poll is split into "who is in a fire" (always) and "apply damage" (mode 2 only) | 35 % per 0.5 s in an `l` fire, 15 % in `m`, 0 in `s` |
| **fire / burn damage** from anything else (a map's own `damage ... 21`, Dying Breath's burning house, future molotov) | `global/pain.scr::start` (not `actorPainHandler`: actors with `coop_actorStopPainHandler` never reach that) with `meansofdeath == 21 or 23` - **excluding `$world` mod 21**, which is firespread's own poll (else every fire, even an `s` one, lights everyone at 100 % and overrides row 1's table) | 100 % (21 means fire) |
| **close explosion on fuel** | the same hook with an explosive mod (9 explosion, 10 explodewall, 14 grenade, 16 rocket, 17 impact-of-a-shell, 28 AA gun, 29 landmine - the `CoopGoreModIsExplosive` set, `sentient.cpp:3531`) **and** the victim within 160 u of a registered fuel source (fuel tank / barrel / wreck / a fire) or on flammable ground (`traced` mask 1 surface bits, the 6b material test). Same-frame pain events are dropped (`coop_painFrame`), so a blast landing with a bullet in one frame can be missed - accepted | 25 % near fuel, 4 % on flammable ground, 0 elsewhere |
| **explosion kill** (the victim dies in the blast) | same hook on the death path -> **corpse burn only** (no panic): a body thrown burning from a fuel blast | 30 % near fuel |
| **a burning man** touching another (spread) | the burn thread's own tick: an un-burning actor within 56 u for 1 s | 15 %, chain depth 1 |
| **burning vehicles** | already registered as fire sources by `fxwreck.scr` -> case 1 | - |
| **map `trigger_hurt` fires** (e1l1's burning wrecks: `trigger_hurt`, not MOD_FIRE - bug-2926) | at map start, register a `trigger_hurt` whose box overlaps a fire emitter as a fire zone (firespread's emitter scan already lists them) | as case 1 |
| flamethrower / molotov weapon | **none exist in the games**; a future weapon would arrive as case 2 for free | - |

**Never ignite** (one check at the top of `ignite`, then a latch):
- anyone `coop_isProtectedActor` says to leave alone (scripted scene cast, AI-disabled scenery, `anim_scripted`,
  `threatbias ignoreme`) - **the shared test, not a private one** (TRAPS);
- allies and squadmates by default (`coop_burnAllies 0`): an allied actor dying to fire breaks escorts and scripted
  squads, and same-team damage is filtered in every gametype (TRAPS T21);
- officers / bosses / bodyguards / waves, **marked explicitly** (`level.coop_officer`, the wave flags) - not by
  `coop_actorStopPainHandler`, which also sits on many ordinary soldiers: they get the flames and the damage but
  **no panic** (a boss that runs screaming is a softlock risk and an anticlimax) - flames go out after 3 s;
- MG-nest gunners on a turret (`coop_isMannedGunner` / `.turret != NULL` - the think state is not readable from
  script, bug-2976), vehicle riders and crews, dogs (no human anims), actors
  already latched by `wounded.scr` (`flags["coop_limping"] == 1` - an origin-stepped crawler must not get a second
  driver); these may still **corpse-burn** if they die in fire;
- actors underwater or standing in water (`traced` contents);
- the gates firespread already has: SP, MP framework on campaign maps (`coop_mpRun`, not `inCoopMode` -
  bug-2968), lobby, training, Omaha m3l1a/b (user rule), the disc missions unless `coop_burnDisc 1` (fidelity rule).

Caps: `coop_burnMax` 4 living burners at once, `coop_burnCorpseMax` 6 smouldering corpses, a global one ignition
per 0.75 s, `next_burn` per actor 10 s (an extinguished man is not re-lit instantly).

---

## 3. Burning visuals

### 3a. Flames on the bones

**Two, at most three, attached `script_model` effect entities** per burning man - the FAKK2 design
(`on_fire_tagnums[3]`) and the `cin_victim_burn` / gore-drip pattern (`sentient.cpp:2765` attaches to a tag with
`attach(entnum, tagnum, ...)`). The ceiling is `MAX_MODEL_CHILDREN` 16 per actor, of which wound props, the drip and
the guns already take ~12 (1a); a failed `attach` is silent and leaves the flame standing where it spawned, or makes
a later wound prop or gun re-attach fail. So: torso always, one arm, one leg at stage 3 only if a slot is free;
**check every `attach` result** (remove the flame on failure); `use_angles 0` so flames stay upright (bug-535: 1
tilted a head prop). More visible flame comes from the emitters (wider offsets on the torso tik), not more
entities. New silent tiks, derived from `coop_fire_s.tik`:

| tik | tag | contents |
|---|---|---|
| `coop_burn_torso.tik` | `Bip01 Spine1` | flame, embers, trailing smoke, **the only `firelight`** on the man (`noshadow`: a moving flicker makes dlight shadows pulse, PLAN.md section 2) |
| `coop_burn_limb.tik` | `Bip01 L Forearm` or `Bip01 R Forearm` (random) | small flame, few embers, no light, no smoke (stage 2) |
| `coop_burn_limb.tik` | `Bip01 L Calf` or `Bip01 R Calf` | as above (stage 3, only with a free child slot) |
| (head) | `Bip01 Head` | not proposed - the slot budget goes to the limbs |

All tags are ragdoll sim bones, so the flames follow the corpse after death (Hook B). `originemitter` particles
spawn in **world space**, so a running man leaves a flame-and-smoke trail by itself.

**Growth:** stage 1 torso at ignition (entity `scale` 0.6), stage 2 one arm at +1 s (torso -> 1.0), stage 3 one leg
at +2.5 s if a child slot is free; on the corpse, torso swaps to `coop_burn_smoulder.tik` after 8 s. Two rules from TRAPS T9: step the
`spawn` / `model` / `attach` over frames, and a `.tik` `model` swap re-solidifies (`notsolid` after it). Whether an
emitter's size follows entity `scale` is **unverified** (`cin_victim_burn` sets 0.7 but nobody measured it) - if not,
grow by swapping s/m tiks instead.

**Tracked:** the burn thread owns its effect entities in a per-actor list and removes them on every exit path. When
the corpse is removed by another system, `~Entity` deletes the children with it - the risk is then a **stale
reference** in the burn thread's list, so it tests each entry `!= NULL` before touching it. Same discipline as
decap's "free wound-prop slot only, never an untracked attachment" (DECISIONS).

### 3b. Smoke

Sprites from the torso tik (world-space trail, dark, 4-6 s life, `spritegridlighting`). **Not volumetric** while he
runs: the gl2 volume pass is built for big static banks and columns, capped 4 + 4 per view
(`HZM_VOLSMOKE_KINDMAX`, VOLUMETRIC.md) and ranked by size - a moving man would evict a wreck column. A smouldering
corpse may get a small column marker (kind 0) **only when a slot is free** (rank lowest), else sprites.

### 3c. Light

The torso tik's `firelight` (orange, 3-sine flicker, radius ~300 on a man, `coop_fireLightDist` cull). One dlight
per burning man, one per corpse for its first 10 s. `MAX_DLIGHTS` is 32 first-come and **must not be raised**
(PLAN.md capacity note) - 4 burners + 6 corpses worst case = 10, shared with muzzle flashes; the dlight priority item
in PLAN.md Phase 2 protects them.

### 3d. Char / blackening

What the engine supports, cheapest first:

1. **A char skin family on skin indices 4-7 (recommended for the MVP; content only).** Bit 6 (`skin4`) selects the
   charred family; bits 0-1 still carry the gore blood tier, and every gore writer already preserves bit 6 - so the
   two systems **compose without a code change**: index 4 = charred, 5-7 = charred with the old blood cooked dark. A
   burn sets it from script: `self surface "all" "+skin4"` (vetted: `"all"` sets `do_all`, the `+` inside the quoted
   argument is parsed, `skin4` is bit 6, and it is an `Entity` command - `entity.cpp:4335-4379`; `T1L1_PlaneRide.scr:71`
   already uses `"all"`; gear surfaces without 8 skins fall back to skin 0, harmless). **Caveat:** `Actor::setModel`
   wipes every surface bit on a composite rebuild (a gun give, the sidearm swap bug-2170) unless `coop_surfCarry 1`
   (`actor.cpp:11927-11971`) - the burn re-applies `+skin4` after any weapon change, and the corpse keeps it.
   - Content: every override body TIK lists 8 shaders per body surface (today 4: clean + `_blood1/2/3`). 8 is the hard
     cap (`MAX_TIKI_SHADER`); nothing else can ever be added to those surfaces afterwards - record that.
   - Art: a **two-stage shader** per base diffuse (stage 0 the existing diffuse, so the gl2 gore instance still binds
     its wounded copy; stage 1 a shared char overlay, `blendFunc GL_DST_COLOR GL_ZERO` + an ember mask) - ~150
     shaders and 2-3 new images instead of ~450 baked textures (`MAX_DRAWIMAGES` 4096, PLAN.md D10). **gl2 risk:**
     a deform-free shader can collapse into LIGHTALL and drop a stage (TRAPS T7, bug-2486) - the first gate is a gl2
     still of one charred soldier; the fallback is baked composited textures from `gen_gore_skins.py`.
   - Generators: `docs/tools/gen_gore_skins.py` / `gen_gore_tiks.py` / `audit_gore_skins.py` extended, with an
     assertion gate (every body surface of every override TIK has exactly 8 skins, indices 4-7 resolve) - DECISIONS
     "assertion gates, not review". The head surface already has 4 skins (`_blood3` face): its 4-7 = charred face.
   - Player hand surfaces use 4-7 for **gloves** (bug-2080): players are not charred in the MVP; if Phase 4 chars
     players, the hand surface is skipped.
   - Limit: one step (clean -> charred). The flames hide the body while he burns; the skin flips at ~60 % of the burn.
2. **Smooth progression (Phase 3, gl2 renderer DLL only).** The server writes `setshaderdata` (vanilla, networked,
   already handed to skeletal refEntities when non-zero). A new gl2 stage keyword `qer_hzmCharFromEntity` sets the
   char overlay stage's alpha from `shader_data[1]` with a sentinel encoding (e.g. value `2 + amount`, anything
   outside [2,3] = 0) so a model's own `skinNum` fallback can never read as char. `qer_` so gl1 ignores it (an
   unknown STAGE keyword fails the whole shader in gl1, PLAN.md). No cgame change, no API bump, no exe. Add an ember
   glow in the cracks with the planned `qer_hzmEmissive`.
3. Rejected: vertex-colour darkening (`rgbGen entity` - human shaders do not use it, and `constantLight` already
   min-tints `cent->color`, `cg_ents.c:128`); per-entity `shaderTime` flipbook (actors get none, 1a); painting char
   into the T4 gore instance (whole-texture GPU passes per frame, LRU-stolen instances, client-only divergence).

### 3e. The burnt corpse

Charred skin (index 4-7), `coop_burn_smoulder.tik` on the torso (embers + thin smoke, faint light for 10 s) for
`coop_burnSmoulder` 45 s, then smoke-only for 60 s, then the effects are removed. Corpses persist in coop
(`coop_corpseLife` 0), so the char stays; the smoulder is the part that ends. Smoulder count capped by
`coop_burnCorpseMax`; the oldest smoulder goes smoke-only early.

---

## 4. Behaviour and reactions

### 4a. The burning man (one thread per burner, capped at 4)

The panic is a scripted sequence on top of the AI, using only recipes already proven in this mod:

```
t = 0      latch flags["coop_burning"] = 1; self.coop_burnt = 1 (Phase 2 C++ gate); remember the igniter
           set the flags the other drivers honour: coop_retreating 1, coop_smokeHold 1, coop_aiDisabled 1
           (the smoke-hold recipe: coop_wave_hunt, reinf, surrender/prone bouncers all skip him)
           UN-BUFFER first (wounded.scr:323-332): health = coop_actorActualHealth, coop_actorStopPainHandler 1,
           THEN nolongpain 1  - bullets now hit his real HP through the engine and can kill him;
           NEVER enablePain 0 (HandlePain returns at once: he would be bullet-proof, actor.cpp:5757)
           enableEnemy 0, ignorebadplaces 1, forceactivate, holster (no anim, no wait - actor.cpp:12347)
           anim_scripted scared_run_intro ; wait 1.1 ; anim "idle"                         (wounded.scr:222-230)
           first scream (longest German pain line), torso flame, one named badplace at the spot (radius 160,
           no team), removed by name 4 s later from a separate cleanup thread
t = 1.1    PANIC RUN: 2-3 legs, each a runto to a fresh info_waypoint 150-300 u away at a random angle
           (the TRAPS T16 recipe: works where the map baked no pathnodes), POLLED every 0.25 s and abandoned
           after 2 s - never "waittill movedone" / "turndone" (T16: a failed runto pins THINK_RUNNER forever)
           scream every 1.4-2.2 s (no repeat), arm flames at +1 s, legs at +2.5 s, char at 60 %
           water check every tick -> extinguish
t = 4-8 s  END (rolled once):
   70 %    COLLAPSE: self.deathanim = death_fire ONLY if that alias is confirmed in the pack (killed.scr:81-86
           does setmotionanim + waittill flaggedanimdone: a missing alias hangs the death handler, bug-1921);
           else death_run / death_frontchoke
           self.fact.attacker = <igniter>, self.fact.meansofdeath = 23   (addKillToPlayer reads self.fact,
           which is written only on pain - aihandler.scr:1083, 1791-1797 - else the kill goes to $world or
           whoever last hurt him)
           self damage <igniter> 150000 <igniter> ... mod 23         (the real death path - never remove, T21)
   30 %    DROP AND ROLL: stop the run, anim_scripted the roll IN PLACE with AI off and no nav
           (standing-root anim; prone AI is a rejected crash road), then
             50 %  extinguished: flames out, smoke wisps 10 s, char stays; release in full - unholster
                   (the bug-3052 holster hold re-holsters every frame until a script unholster, actor.cpp:
                   12513-12560), nolongpain 0, clear coop_retreating / coop_smokeHold / coop_aiDisabled /
                   coop_burning, enableEnemy 1, forceactivate, attackPlayer funnel - a scorched survivor
                   (his HP stays un-buffered, like a limper's)
             50 %  dies on the ground (writhing idle 1-2 s, then the death above)
```

- **Can't fight:** `enableEnemy 0` for the whole burn, weapon holstered; `nolongpain` (after the un-buffer) keeps a
  hit from dropping him into `THINKSTATE_PAIN` mid-run, while the engine still subtracts real HP - he can be shot
  dead sooner, and that death credits the shooter normally.
- **No DoT through `damage`:** with the un-buffer done, `handlePain` no longer runs for him; but any path that
  still reaches it would start the wounded retreat, the tactical retreat, `coop_hitReact`, `blastreact.scr::arm`
  and the HURT branch (hp < 40: `type_attack cover` + the canteen thread, `aihandler.scr:573`). The burn is a **timed
  death**, not a damage-over-time. While `coop_burning` is set every one of those hooks skips him: add the check to
  `coop_isProtectedActor` (12 real callers; the one side effect is that a burner is blind to bust witnessing,
  `bust.scr:78/456` - acceptable) **and**, because that test can be switched off (`coop_disgAggroParity 0` returns
  0), as the first line of each survival hook. The drivers that never ask the shared test (1c) are covered by the
  three smoke-hold flags. Never read `enableEnemy` (write-only, bug-2034).
- **Kill credit:** `self.fact` is set to the igniter before the final blow (above); the obituary text is player-only,
  so an actor's burning death needs no message. Bosses' burn damage goes through the normal handler.
- **Weather:** in rain or snow (`coop_weather` / m2l3 blizzard) burns are 40 % shorter and extinguish rolls likelier.

### 4b. Spreading from the man

- To ground: every 1 s, if firespread is active on this map and its caps allow, offer his position to `fs_add` as a
  small class-1 candidate - only if `fs_safe` (no-fire volumes, 384 u from players) and the material test pass. A man
  running through a hay yard lights it; a man on cobbles does not.
- To other actors: 15 % per second of contact (56 u), chain depth 1 (a man lit by a burning man cannot light a third),
  inside `coop_burnMax`.
- Caps are shared with firespread (`coop_fireSpreadMax` 10) - a burning man never adds a fire firespread refuses.

### 4c. Other AI react

- **Flee:** the engine already has it - an actor inside a `badplace` switches to `THINK_BADPLACE` and leaves. One
  short badplace at the ignition point (not a moving one: every add/remove rescans every path node and re-paths every
  pathing actor, `navigate.cpp:1187`, `actor.cpp:10562` - PLAN.md 6b rates it medium-high risk). No team argument,
  so no engine lifespan (1a): a named badplace removed by `level removebadplace` from a separate 4 s cleanup thread,
  and every burn exit path removes it too, so a dead burn thread cannot leave a permanent no-go. Fires themselves
  get their badplaces from firespread mode 2.
- **Shock:** actors within 200 u that are idle or curious get one `anim_scripted standshock`-family flinch at most once
  (the cut-content shock anims `rifle_stand_shock01-04` are aliased). Not on protected actors.
- **Bark (optional):** a German "Feuer!" line would sell it - none exists as an alias; needs a search of uberdialog
  or a sourced line (user picks by ear).
- **Stealth maps:** a screaming burning man should raise the alarm like a shot; on maps with the stealth system, the
  first ignition calls the existing alarm path, or burning is off there (decision 6).

### 4d. Mapping onto MOHAA actor states

| need | state / mechanism | gap |
|---|---|---|
| panic start | `anim_scripted` -> `THINK_ANIM` | none |
| erratic run | `runto info_waypoint` -> `THINK_RUNNER`, polled | runs with his combat run cycle (no flailing run exists); arm flames + scream carry it |
| flail | `A_21_passenger1_panic` / `death_fire` | both unverified on a standing actor; an upper-body clip played with `anim_scripted` once made an actor invisible (bug-10683) - play it as `upperanim` or check it in game first |
| roll | `24A207_DiveRoll` in place, `THINK_ANIM` | the only roll that is not prone; check root motion |
| burning death | `self.deathanim` -> `anim/killed.scr:81` -> `THINK_KILLED` | `death_fire` alias missing (add to `coop_burning.tik`) |
| others flee | `badplace` -> `THINK_BADPLACE` | cost; one per ignition only |
| no fight | `enableEnemy 0` | none |

Missing-anim safety (TRAPS T16, bug-1921): `setmotionanim` / `anim_scripted` with an alias the model lacks silently
no-ops and a following `waittill animdone` hangs forever - the burn thread uses **timed waits only**, never
`waittill animdone`, and every alias it plays is in `coop_burning.tik`, which is included unconditionally.

---

## 5. Gore integration

| question | answer |
|---|---|
| fresh blood on the burning death? | none by construction: `MOD_ON_FIRE` never bleeds or gibs (`ShouldBleed` / `ShouldGib`), is not in `CoopGoreModIsExplosive` (no chunks, no decap) |
| blood already on him? | stays, cooked dark: char indices 5-7 are the blood tiers 1-3 under char (3d) |
| bullets into a burning man / a burnt corpse | T4 UV holes still paint (the char shader's stage 0 is the base diffuse the gore instance overrides); **MVP accepts** drips, pools, arteries, blood trails and T3 wound props on a burnt body. **Phase 2 (game.dll):** `CoopGoreTryDripAttach`, the pool, `CoopGoreTryArtery`, the blood trail and `CoopGoreTryWoundProp` skip a Sentient whose script var `coop_burnt` is set - read with `Vars()->GetVariable` (the `deathanim` pattern, `sentient.cpp:4652`), never `flags[...]` (`operator[]` inserts keys, bug-2921) |
| charred gibs | a burnt corpse blown apart: the decap head is a fresh `HeadGibObject` with its own `gi.setmodel` (`sentient.cpp:4051, 4097`), so its surface bytes start at zero and bit 6 does **not** carry - a charred head needs one line in Phase 2 (copy bit 6 when the corpse has it); chunks need a `coop_gorechunk_char.tik` chosen when `coop_burnt` is set (Phase 2, game.dll) |
| burnt dismemberment | limb removal is not built (gore PLAN 3a is a renderer bone-collapse design, unshipped); when it lands, its stump caps need a charred variant chosen the same way |
| corpse persistence | coop corpses persist (`coop_corpseLife` 0) and stay shootable; the char persists, the smoulder ends (3e) |
| settings / violence level | burning follows the **same master gates as gore**: `com_blood 0` -> no char skin, no charred gibs, no writhing / death_fire (he collapses with `death_run`), flames and smoke only; `coop_goreSkins 0` -> no char skin. There is no single gore-level setting yet (`coop_goreLevel` is proposed in the gore PLAN section 4, not built); burning adds one host rule (section 8) and, when `coop_goreLevel` lands, maps onto it: Off = flames on corpses only, Standard = full burn, Realistic = + head flame, charred gibs, ember glow |
| rating | retail MOHAA is a Teen title; men burning alive is Mature-tier content - say so in the release notes and the ModDB page (gore PLAN section 4) and keep the default conservative |
| MP gore isolation | gore on players is MP-session-only (`CoopMpGoreSession`); burning is off in MP entirely (section 7), so `check_mp_isolation` stays 22/22 |

---

## 6. Players

**Recommendation: players do not catch fire in the MVP.** They keep taking fire-zone damage exactly as today
(firespread mode 2: a % of `max_health` per 0.5 s, skipped when downed, `nodamage` or god). Reasons: 750 hp players
plus a timed death is either harmless or a griefing tool; friendly ignition by a burning ally is a coop-killer;
DBNO and the bleed-out are already the player's "down" state; and the screen effect needs binaries.

If the user wants it (Phase 4, opt-in `coop_burnPlayers 0` default, server setting, never in MP):
- ignite only from `l` fires and fuel blasts, never from a burning ally;
- damage over time (a % of `max_health` per 0.5 s, the fs_damage recipe) through `MOD_ON_FIRE`; going **DBNO
  extinguishes** (the "drop" in stop-drop-roll, and no burning bleed-out);
- extinguish by water (`waterlevel`), by **crouching still for 1.5 s** (MOHAA players cannot go prone), or by a
  teammate holding USE on him (the revive interaction from `dbno.scr`);
- screen: an orange edge vignette + the gl2 heat-haze spot - needs a server->cgame signal. Not stufftext (TRAPS T8:
  lossy, filtered). A playerstate stat bit set by game.dll and read by cgame (cgame + game.dll ship together),
  driving the existing post-FX haze spot; the `on_fire` member and `snd_onfire` path in `player.cpp:8324` become the
  sound (add the alias);
- his own flames: attached effects on the local player draw sprites at the camera - hide them for the owner
  (first-person) and show them to others;
- char: body surfaces only, **never the hand surface** (gloves use skins 4-7 there).

---

## 7. Multiplayer and networking

| server-authoritative (game logic, script) | client cosmetic (pk3 + cgame/renderer) |
|---|---|
| who burns, ignition rolls, timers, end roll, extinguish, death and kill credit | flame / ember / smoke sprites (tik emitters), the fire light |
| the panic behaviour, AI states, badplaces | ragdoll, flames riding the ragdoll (Hook B) |
| spread to ground and actors (shared caps with firespread) | char shader look (the skin index is networked; the shader is local) |
| skin bit 6, `setshaderdata` (Phase 3) | T4 UV wounds on char (client-side, accepted divergence) |

- **Wire cost per burning man:** 2-3 attached effect entities (state changes only when they spawn / swap), a scream
  every ~2 s, one surface byte change, one badplace. Nothing per particle crosses the wire.
- **Budgets:** worst case 4 burners x 3 + 6 corpses x 1 = 18 entities (`GENTITYNUM_BITS` 11; fine - the binding
  limit is the 16 children per actor, 3a); sprites ~40 per burner (flames 3-4 live, embers ~17, smoke ~9, two limb
  flames) and ~15 per smoulder: ~250 against what is LEFT
  of the shared `cg_max_tempmodels` 4000 on busy maps (bug-2303), so they share firespread's budget; dlights 10 of 32
  worst case; script threads 4 + 6 (no polling loops in one frame - the 'Command overflow' storms, bug-10495).
- **MP:** off on every MP framework map (`coop_mpRun`, not `inCoopMode`, bug-2968); bots bake hurt zones only at
  navmesh build (bug-2926) and cannot see dynamic fire. Dedicated / listen parity is a requirement (DECISIONS):
  nothing in the design reads the host player.
- **Binary coupling:** the MVP needs **no new binary** - it uses `surface "+skin4"` (bug-2080, already shipped) and
  vanilla commands; check that the two public servers' game.dll is a bug-2080 build (an older one warns "Unknown
  token" and the char simply never shows). Phase 2 is game.dll (public servers - coordinate), Phase 3 is
  `renderer_opengl2.dll` only, Phase 4 is game.dll + cgame.

---

## 8. Toggles and cvars

One **server** setting, a host rule in `ui/coop_hostrules.urc` beside Blood Trails ("a setting is a promise": the row
must drive something real):

| cvar | values | default | notes |
|---|---|---|---|
| `coop_burn` | 0 off / 1 corpses only (explosion and fire deaths burn as bodies, no living burn) / 2 full | **0** until the route and crash checks pass, then 2 (user call) | the host rule; consumed once at map init |
| `coop_burnMax` | living burners at once | 4 | tuning knobs get flags 0 so default changes ship (T7) |
| `coop_burnCorpseMax` | smouldering corpses | 6 | |
| `coop_burnTime` | seconds of panic before the end roll | 6 (+-2) | |
| `coop_burnChanceFire` / `coop_burnChanceFuel` / `coop_burnChanceSpread` | % | 35 / 25 / 15 | |
| `coop_burnRoll` / `coop_burnRollSave` | % that drop and roll / % of those that survive | 30 / 50 | |
| `coop_burnSmoulder` | seconds of corpse embers | 45 | |
| `coop_burnAllies` | 0 / 1 | 0 | |
| `coop_burnDisc` | 0 / 1 | 0 | own-disc missions keep the original's events (fidelity) |
| `coop_burnPlayers` | 0 / 1 | 0 | Phase 4 only; not created before it exists |
| `coop_burnIgnite` | dev: ignite the actor under the crosshair, resets to 0 | 0 | `coop_dev 1` / cheats, like `coop_fireIgnite` |

Master gates (no new cvar): `com_blood` and `coop_goreSkins` as in section 5. Seed every cvar in `coop_defaults.cfg`;
script reads use a fallback (`getcvar` creates the cvar empty, T7 bug-1669); none is archived on clients.
Machine-parseable `^~^~^ BURN ignite / end / extinguish / blocked` lines for the harness.

---

## 9. Phased plan

### Phase 0 - checks before any code (~0.5 day)
- Look at `death_fire`, `24A207_DiveRoll`, `A_21_passenger1_panic`, `A_11_writhing_idle` on a German in the gl2
  model viewer / in game (they are unused or map-only: could be unfinished, could carry odd root motion or extra
  channel names - extra names would spend the process-global skeletor channel budget, bug-1803).
- Measure the longest German lines in a chain; send the user 3 candidate scream chains (and optionally a sourced
  CC0 set) to pick by ear.
- One gl2 still of one soldier with a hand-written two-stage char shader on skin 4 (the LIGHTALL collapse question).
- Confirm `surface "all" "+skin4"`, entity `scale` on emitters, and `holster` on an actor in place.

### Phase 1 - MVP, script + content only (~3-4 days)
- `coop_mod/burning.scr` (own file, called once from `main.scr` init like firespread; never inside `main.scr::main`'s
  frame): `ignite`, the burn thread (4a), corpse burn, smoulder, caps, gates, `^~^~^ BURN` lines.
- Hooks: `firespread.scr::fs_damage` (who stands in a fire; split from the damage mode), `global/pain.scr::start`
  (mods 21/23 except firespread's own `$world` 21, explosive mods near fuel, death path -> corpse burn), the
  `coop_burning` skip in `coop_isProtectedActor` and in every survival hook (wounded, tactical retreat, hitReact,
  blastreact, the HURT branch), and the smoke-hold flags for the drivers that skip the shared test.
- Content: `coop_burn_torso/limb/smoulder.tik` (silent), `coop_burning.tik` anim pack + its `$include`, burn scream
  aliases, the char skin family (generator + assertion gate + shader + 2-3 images), override TIKs re-generated.
- Proof (gl2): GIFs of a man lit in a fire, the panic run, collapse, roll-and-survive, the smouldering corpse; a still
  pair clean / charred at the same camera. Harness: dedicated **and** listen boots, the maptest patrol on a fire-heavy
  map with `coop_burn 2` forced, Script Error count against a baseline, no `Command overflow`, burner and corpse
  counts at cap.

### Phase 2 - gore follows the char (game.dll, ~1.5-2 days)
- `coop_burnt` gates on drip / pool / artery / blood trail / wound props; charred chunk tik; the decap head gib copies
  bit 6 from a charred corpse (it starts from a fresh model today, so it would come off clean); the `coop_burnt` var
  set by `burning.scr` on ignition.

### Phase 3 - richer look (renderer, ~2 days)
- `qer_hzmCharFromEntity` smooth char from `setshaderdata`; ember glow (`qer_hzmEmissive`); a heat-haze spot on a
  burning man (one of the 8 haze spots - shares the family's cap).

### Phase 4 - players (optional, game.dll + cgame, ~3-4 days) - section 6.

**Optional later, only if the script version storms:** move the burn tick into game.dll by finally implementing the
FAKK2 stubs (`Sentient::OnFire` per frame, `on_fire_tagnums[3]`) - the members exist, so no struct change. Not
proposed now: script was enough for every comparable system (DECISIONS "Script was enough").

---

## 10. Risks (TRAPS-mapped)

| risk | trap | mitigation |
|---|---|---|
| one bad token kills the whole `burning.scr` (and the map runs without it) | T1 parse killers (em-dash, `(-1)`, BOM, unquoted `+skin4`) | own file; ASCII only; quoted `"+skin4"`; running-depth scan; `developer 1` boot and a `Script Error` grep |
| a missing anim stalls a burner forever | T16 / bug-1921 | timed waits only; every alias in the unconditional pack |
| a failed `runto` pins the actor | T16 / bug-1368 | info_waypoint targets, polled, 2 s per leg, no `turndone` |
| a bullet-proof burner (pain disabled = no HP loss) | vetting finding 1, `actor.cpp:5757` | un-buffer before `nolongpain`; never `enablePain 0` |
| flames float or wound props stop attaching | `MAX_MODEL_CHILDREN` 16 | 2-3 flames, check every `attach` result |
| a badplace that never expires | `level.cpp:2559-2577` | named + `removebadplace` on every exit path and from a cleanup thread |
| the kill credited to `$world` | `aihandler.scr:1791` | set `self.fact` before the final blow |
| the death handler hangs | bug-1921, `killed.scr:81-86` | `deathanim` only for an alias confirmed in the pack |
| an objective never completes | T21 | death through `damage 150000`; never `remove`; extinguished survivors are ordinary enemies |
| two systems drive one actor | "Coop systems that touch EVERY actor" | `coop_burning` in the shared test + every survival hook; the smoke-hold flags for wave hunt / reinf / surrender bouncers; skip crawlers, gunners, riders, scene actors |
| char lost on a weapon change | `actor.cpp:11927` (`coop_surfCarry`) | re-apply `+skin4` after any give / swap |
| AI prone / crouch crash | DECISIONS rejected road | no prone roll; the roll is a standing-root `anim_scripted` with AI off |
| badplace storms the pathfinder | PLAN.md 6b | one short badplace per ignition, never a moving one; profile on the patrol |
| entity / dlight / tempmodel exhaustion | T4 capacity family | caps (4 + 6), one light per man, share firespread's sprite budget; raise nothing |
| skin array is full | T4 (`MAX_TIKI_SHADER` 8) | the char family uses the last four slots - record that no later feature can add a skin to those surfaces |
| a generator corrupts the override TIKs | T2 | assertion gate; CRLF preserved (bug-259: a CRLF slip drops every alias) |
| server vs install mismatch | T6 / T10 | the pk3 carries tiks + shaders; public servers' game.dll must be a bug-2080 build for the char |
| DBNO | - | players are out of the MVP; Phase 4: downed extinguishes, the fire poll already skips downed players |
| a pass reads a write-only property | bug-2034 | never read `enableEnemy`; latch our own flag |
| cvar defaults lost | T7 / bug-1669 | seed in `coop_defaults.cfg`; script fallbacks |
| Omaha / disc / MP | user rules, bug-2968 | gates as firespread |
| it looks like a cheap game effect | user preferences ("zero obvious mistakes", no AI-slop QA) | per-round user checkpoint on intensity (DECISIONS gore round 4); zoom every still |

---

## 11. Open decisions for the user

1. **Who can burn:** enemies only (recommended), also allies, players later (Phase 4)?
2. **Ignition defaults:** fires + fuel blasts + fire damage (recommended); any HE blast at a small chance as well?
3. **How it ends:** collapse 70 % / drop-and-roll 30 % with half surviving scorched (recommended) - or always fatal?
4. **Screams:** a chain of retail German lines (no licence question) or a sourced scream set - pick by ear.
5. **Char look:** one-step char skin in the MVP, smooth gl2 char + ember glow in Phase 3?
6. **Stealth maps:** a burning man raises the alarm, or burning is off on stealth maps?
7. **Setting and default:** host rule Off / Corpses / Full - default Full, Corpses, or Off?
8. **Disc missions and Omaha:** off (recommended, fidelity and the beach rule)?
9. **Players:** skip (recommended) or build Phase 4?

---

## 12. Vetting record (2026-11-24)

One independent read-only review, lens **engine and actor risk + this project's bug history**, given the code and
not the conclusions. The three critical claims were spot-checked against the source before folding
(`entity.h:193`, `actor.cpp:5757-5785`, `level.cpp:2559-2577`). Folded in:

| # | finding | where it changed the plan |
|---|---|---|
| 1 | `nolongpain` / `enablePain 0` make a buffered actor **bullet-proof** - `HandlePain` returns or skips `pain.scr`, so real HP never drops | 4a: the wounded.scr un-buffer step first, never `enablePain 0` |
| 2 | a badplace lifespan is absolute `level.time` and needs a team argument the plan bans | 1a, 1c, 4a, 4c: named badplace + `removebadplace`; note that PLAN.md 6b's "every badplace gets a duration" has the same problem (firespread already removes by name) |
| 3 | `MAX_MODEL_CHILDREN` 16 per actor, ~12 already used; `attach` fails silently | 1a, 3a: 2-3 flames, check `attach` |
| 4 | kill credit reads `self.fact`, written only on pain; obituary text is player-only | 1a, 1c, 4a |
| 5 | most per-actor drivers (wave hunt, reinf, surrender / prone bouncers) skip the shared test | 1c, 4a: the smoke-hold flags |
| 6-7 | `surface "all" "+skin4"` works on an actor; gore writers keep bit 6 - but `Actor::setModel` wipes surface bits on a rebuild unless `coop_surfCarry` | 3d |
| 8 | the decap head gib starts from a fresh model - bit 6 does not carry | 5, Phase 2 |
| 9 | the wounded recipe has an `anim "idle"` step before `runto` | 1c, 4a |
| 10 | `holster` has no anim or wait, but the bug-3052 hold keeps him holstered until `unholster` | 4a release |
| 11 | `coop_actorStopPainHandler` is not a boss marker, and those actors never reach `actorPainHandler` | 1c, 2: hook in `global/pain.scr::start`, mark officers explicitly |
| 12 | firespread's own poll deals `$world` mod 21 | 2: excluded |
| 13 | missed survival-path threads: `blastreact.scr::arm`, the HURT branch | 4a, Phase 1 |
| 14 | `killed.scr` waits `flaggedanimdone` on `deathanim` | 4a |
| 15 | upper-body clips via `anim_scripted` made an actor invisible (bug-10683) | 4d |
| 16 | Hook B confirmed; `~Entity` removes children, so the risk is stale references; `use_angles 0` (bug-535) | 3a |
| 17 | Phase 3 `shader_data` path sound; nothing else uses it for actors; the sentinel encoding is right | 3d unchanged |
| - | small: buffer is `coop_aiBuffer` (1000 if unset); `MOD_AAGUN` 28 belongs in the explosive set; firespread anchors 377 / 431; 12 real callers of the shared test (bust witnessing the only side effect); gunners via `coop_isMannedGunner` (bug-2976); same-frame pain is dropped (`coop_painFrame`) | 1c, 2, 4a |

Not yet vetted: the look (needs the Phase 0 stills), the badplace cost on a crowded map (needs the patrol profile),
and the public servers' game.dll build (bug-2080).

---

## 13. Phase 0 results (2026-11-24, gl2, private test client, m3l3)

The user approved the plan with the coordinator's picks: enemies only; fires, fuel blasts and fire damage only (no
random-explosion chance); roll survival at the plan's share; **sourced CC0 / free-licence screams** (source and
licence per file, mixed like the retail barks); one-step char now; a burning man raises the alarm on stealth maps;
`coop_burn` default Off until the user has seen it; off on the disc missions, Omaha and MP; no player burning.

Test kit (never shipped): `burning/tools/burn_p0_pak.py` builds `zzzzzzzzzzzzzzzz_burn_p0.pk3` from the deployed paks
(anim pack + `$include`, char skins 4-7 on `german_wehrmact_soldier` + `german_young_heads`, the char shaders and
overlay, `coop_burn_torso/limb.tik`, `global/burn_p0.scr`); `burning/tools/scene_burn_p0.json` drives `tools/sf_run.py`
(`SF_CLIENT=G:\mohaa-burn`). Seven rounds, 0 Script Errors in the final ones. Stills and GIFs: `H:\hzm_work\burning\p0_out\`.

| check | verdict |
|---|---|
| `death_fire` (unused retail clip) | **use it** - hand to the face, stagger, drop to the knees, fall on his front; reads as a burning death. Alias in the pack, so `killed.scr`'s `waittill flaggedanimdone` is safe |
| `A_11_writhing_idle` | **use it** - on his back, twisting; it is the "rolling on the ground" pose (also the extinguish attempt) |
| `24A207_DiveRoll` | **reject** - a combat dive roll: ~200 u of root motion and it ends crouched aiming the rifle |
| `A_21_passenger1_panic` | **reject** - a seated truck-passenger pose; on a standing actor he sinks into a crouch |
| so "drop and roll" becomes | `scared_run_intro` -> run -> `writhing_idle` 2-3 s -> (extinguished) a get-up chain from the pain set (`*_pain_floortoknees` -> `*_pain_kneestostand`, to check) or (not) `death_fire`'s last pose / death |
| char on gl2 (two-stage shader on skin 4) | **works** - the multiply stage is NOT dropped by the LIGHTALL collapse. Overlay 0.22-0.72 keeps the cloth readable; gear surfaces (1-3 skins) padded to 4 so helmet and kit char too. `surface "all" "+skin4"` on a live actor works |
| flames | torso + one forearm + one calf; **`scalemin`/`scalemax` are absolute** (bug-11609): the torso flame is 0.11-0.19 (~30-50 u), the limb 0.06-0.11 |
| smoke | the torso tik's dark puffs read as smoke against the wall; a little heavy - lighten in Phase 1 |
| test-only artefacts seen | world-space particles from a removed actor linger ~0.5 s; the script must guard NIL as well as NULL (bug-11610, T5) |

**Screams: blocked on a download.** Three CC0 candidates found (Freesound, all CC0 1.0 per their pages; a Freesound
download needs an account, and downloading needs the user's go-ahead):

| file | uploader | length / format | content |
|---|---|---|---|
| [Man screaming.wav](https://freesound.org/s/325548/) | Archeos | 29.8 s, 44.1 kHz WAV, 3.8 MB | a 30-year-old male actor, a series of screams of pain and fear |
| [male scream pain torture.wav](https://freesound.org/s/530471) | martian | 30.8 s, 48 kHz mono WAV, 2.8 MB | a paid professional actor, pain screams |
| [Pain part 2: groan, torture, suffering](https://freesound.org/people/kentspublicdomain/sounds/344681) | kentspublicdomain | 47.5 s, 44.1 kHz stereo WAV, 8.0 MB | groans and suffering (the writhing / dying layer) |

Once downloaded: cut 8-12 one-shots (0.8-2.5 s), loudness-match to the retail `den_pain` lines, alias them
`snd_coop_burn_scream1..N` with the retail barks' `soundparms` and `dialog` channel, a per-file credits table, and a
montage for the user to approve by ear.

---

## 14. Phase 1 build (2026-11-24) - script + content, no binaries, `coop_burn` default 0 (off)

User: "Yes, build it" (Phase 0 look approved). Built, tested on a private client (gl2, m3l3), **not deployed, not
published**.

| piece | where |
|---|---|
| the system | `hzm-mohaa-coop-mod/coop_mod/burning.scr` (init threaded from `main.scr`, after the map's own main) |
| hooks | `global/pain.scr` (one level test, then `burning.scr::onPain`), `aihandler.scr::handlePain` survival path, `blastreact.scr::arm`, `officer.scr::coop_isProtectedActor` (before the parity switch) - each skips a man with `flags["coop_burning"]` |
| content pak | `zzzzzzzzzzzzzzzzz_coop_burn.pk3`, GENERATED by `docs/tools/gen_burn_pak.py` (rebuilt by every `build.ps1`, deployed and release-staged with the other out-of-band paks): the generic human re-derived from the winning copy + `coop_burning.tik` (burn_death_fire, burn_writhe, burn_getup_knees/_stand), char skins 4-7 on all 31 German / Italian override tiks + 5 heads tiks (2508 lines, 134 char shaders, none past 8 skins), the char overlay, `coop_burn_torso / _limb / _smoulder.tik` |
| screams | `ubersound/coop_burn.scr`, GENERATED by `docs/tools/gen_burn_screams.py` (build.ps1 `check` gate): **temporary** chain of the 8 longest retail German lines; drop the Freesound files into `H:\hzm_work\burning\screams_src\` and re-run it - it cuts 8-12 one-shots, loudness-matches them to the retail lines, writes `docs/tools/assets/burn/sound/coop_burn/` + `CREDITS.md` (source + licence per file) and repoints the aliases; `gen_burn_pak.py build` packs them |
| settings | `coop_defaults.cfg` (seta `coop_burn 0`; tuning knobs `set`), server app labels in `docs/tools/servergui_overlay.json` (all <= 40 chars; `coop_burnIgnite` hidden as dev-only) |

The sequence, as built: ignite -> scream + torso flame + a 4 s badplace at the spot -> `scared_run_intro` -> 2-3 panic
legs to fresh `info_waypoint`s (polled, 2 s each) with a forearm flame after 1 s -> char -> **70 %** collapse:
`burn_death_fire` through the real death path (mod 23, kill credit to the igniter) -> body flames die down to a 45 s
smoulder; **30 %** throw themselves down (`burn_writhe` 2-3 s, a calf flame): half die there, half are put out
(smoke wisps 10 s), get up (`floortoknees` -> `kneestostand`), unholster and fight on, scorched. Water puts a man out.
On stealth maps the first burning man escalates (`bust.scr::coop_bustGoLoud`). Rain/snow is NOT yet wired (the
weather flags it reads are guesses - harmless NIL until confirmed).

**Tested** (private client G:\mohaa-burn, test pak `burning/tools/burn_p1_testpak.py`, scene `scene_burn_p1*.json`):
0 Script Errors; `BURN ignite / end dead` and `BURN ignite / extinguish rolled` both ran end to end; a spawned German
read `team german`. GIFs: `H:\hzm_work\burning\p0_out\burn_p1_ignite_run_die.gif` (the full sequence, QA'd) and
`burn_p1_ignite_run_roll_getup.gif` (works, but he rolled behind a bush - framing, not a bug).
Gates: `gen_burn_pak.py check`, `gen_burn_screams.py check`, `fx_coverage.py check` (0 FAIL), `ui_wiring_audit.py`
(clean), `scrlint.py` (979 clean, warns pre-existing), `depthscan2` (burning.scr balanced), `check_servergui_labels.py`
(0 problems). `docgen.py build` could not write `docs/generated/CHRONOLOGY.md` (Errno 22) while two other sessions ran
docgen at the same time - the Stop hook regenerates; re-run `check` afterwards.

**Known / open:**
- the XP feed shows "+5 Long Shot" for a burn kill credited to a distant igniter - the long-shot rule reads distance,
  not the means of death; decide whether a burn kill should earn it (XP code is not this feature's);
- fire zones come from map emitters, wrecks and the living-fire registry only; m3l3 has none, so in normal play there
  it ignites only from fuel blasts and fire damage - by design;
- the CC0 screams wait on the download; the montage goes to the user by ear before they replace the temporary chain;
- never seen by the user in their own game yet: `coop_burn` stays 0 until they have.

### 5-minute in-game test (once deployed)
1. Console: `coop_burn 2`, `coop_dev 1`, then start a coop mission with Germans close by (e.g. M2L1 street or
   E1L1's burning-wreck field). The log line `^~^~^ BURN on mode 2` confirms it is live (`coop_burn` is read at map start).
2. Look at a German, console `coop_burnIgnite 1` - the nearest German catches fire: screams, flames on his back, runs
   two or three short bursts, blackens, then either drops with the burning death or throws himself down and rolls.
   Repeat 4-5 times to see both endings (about 1 in 7 gets back up, scorched, and fights on).
3. Shoot one while he burns - he must die from bullets (not a bullet sponge), and nobody else should "take over" him.
4. Throw a grenade at a German standing by a fuel barrel or a burning wreck - now and then he catches.
5. Watch a burnt body: flames shrink after ~8 s, then embers and thin smoke for ~45 s.
6. Report: anything floating off a body, a German frozen mid-run, a scream that is too loud or repeats, the char
   looking wrong on a uniform, or a Script Error in the console.
