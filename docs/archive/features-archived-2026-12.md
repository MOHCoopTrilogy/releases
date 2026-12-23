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

