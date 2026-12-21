# Ragdoll lessons (moved out of FEATURES.md 2026-10-18)

Built over six review rounds (r8-r13) across 2026-08-19..21, ~30 commits. The hard-won ones:
bullet impulses must ROTATE a limb, not translate it; the flesh-hit "direction" was never a
direction until it was torque-coupled; a correction that moves `pt` without `ptPrev` INJECTS
velocity, because in Verlet velocity *is* `pt - ptPrev` (this caused a universal slow spin and
forced the torso-twist limit to be reverted outright); and a wall must not latch the body
rotation.

**Default flip was migration-free, and the reason is worth keeping:** `coop_ragdoll` is
CVAR_ARCHIVE, so a saved config normally beats a changed engine default. It did not here only
because the cvar first existed 2026-08-19, two days AFTER v1.3.1 was cut - no shipped client
had ever registered it. Any future default flip on an already-shipped archive cvar needs a
one-shot migration instead (see `docs/TRAPS.md` T7, and bugs 1940 / 2017).
