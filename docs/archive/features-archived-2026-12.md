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
