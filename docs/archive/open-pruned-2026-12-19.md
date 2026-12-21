# OPEN.md entries moved out 2026-12-19 (v1.10.107 integration, OPEN over its 50 KiB ceiling)

The sky/tile paks shipped long ago (`zzzzzzzzzz_coop_hd_skies.pk3` is in every release); the 2026-09-09 m4l3 round is three months
shipped with no report against it. Kept verbatim for history.

### Sky upscale + ground/tile texture paks - STAGED for the next deploy window (2026-09-26)
`STAGED` · *bug-2937/2938/2942/2987/2991/2994* — clouds ON; box seam pass done, `HZM_SKYHD_AUTO 1` in renderer
cee3a940 (not deployed). Staged in the mod folder: skies seam pak, tilefix v2 (120 tex, `5712772b`), terrain v4
(`a7fd6d81`, +19 MP-only ground + relief siblings; rebuild it if tilefix changes). In progress: corner rebuild for
mohnight1/lighthousesky/mohday1/mohday2/nordawn. Check in game: mp_stadt_dm church floor, mp_bazaar_dm, mohdm4
riverbed. **Omaha rule: dday2, e3l1sky, e3l2sky and all Omaha maps permanently excluded.**

### 2026-09-09 m4l3 + engine round — four fixes shipped, none seen in play yet
- **Alarm bell** (bug-2545) now carries to 6000 u with a 0.28 floor, was 1400/0.2. `^~^~^ ALARMBELL
  range= vol=` prints while it rings: if that shows and it is still inaudible, the cause is
  client-side, not the curve.
- **Guards posed armed with empty hands** (bug-2546). `CoopAuditHeldWeapon` re-attaches an active
  main weapon parented to nothing; `^~^~^ WEAPHEAL` names the weapon, tag and state, which is what
  identifies WHICH producer fires after four fixes failed to pin it.
- **Stuck in prone on slopes** (bug-2547). Watch that nobody rises THROUGH something: the escape is
  capped at 40 u out and 18 up and the destination still traces, but the reachability trace is
  skipped while embedded. `^~^~^ PRONEUNBURY` marks the last resort.
- **m4l3 barn see-through** (bug-2549). `cull none` dropped from `jh_fence1`. Check the stall fences
  read from BOTH sides - the pairing scan covers all 160 maps but is a static argument, not a look.
