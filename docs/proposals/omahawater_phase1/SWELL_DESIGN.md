# Omaha: the swell with real height, and the men it lifts (design, 2026-12-22)

User: "Shouldn't waves also have more depth? Maybe make it so players are kinda lifted up by then slightly so they don't
end up under the water." Omaha (m3l1a) only. Textures and skybox untouched. **Switch: `sv_omahaSwell`, default 1
since 2026-12-25 (.116; not saved in any config, so an old 0 cannot linger).**

## One formula
`code/qcommon/hzm_swell.h`: height above the still water = f(x, y, server time). Written in C once and repeated in
`hzmwater_vp.glsl`; the shader's text is compiled as C++ and compared (`H:\hzm_work\omahawater\ctest\mk.py`): 400,000 random
places and times, largest difference 0.01 u. No textures and no hash, periodic in the water pass's 1000 s clock.

| zone (y) | what | crest / trough |
|---|---|---|
| beyond -4400 | the open sea's three long waves (what the sea mesh heaved by before) | +23 / -23 u |
| -4400 .. -2800 | hand-over to the breakers | |
| -2800 .. -2000 | steep swell, highest here | up to +58 / -17 u |
| -2000 .. -1300 (obstacles) | breaks at 0.78 of the depth, runs on as a bore | +52 falling to +24 u |
| -1300 .. -800 | wash, down to nothing at the still-water edge | |

One wave (`HzmSwell_Shape`): a steep front and a long round back, each half a cosine over its own stretch, flat at the crest
and in the trough (until 2026-12-23 one narrow peak, the same on both sides: a tent roof). Its crest is neither level nor
straight: hummocks 210 to 1300 u long, up to two thirds up or down, and a line that wanders some 20 u to and fro, both its
own for each wave. It breaks first where it stands highest, and passes into whole water over a long run, without a notch.

## Who uses it
- **Renderer (gl2).** The waterline sheet has three rows of vertices, so the pass draws its own fine grid over it (built at
  map load); the open-sea mesh is displaced as it comes, except its first eight rows: an apron grid stands in for them,
  since 124 u triangles cut a breaker off and left a step along y -2160, where the craft land. Foam, breaking and lighting ride on the same crests.
  The lighting uses the true slope of the drawn water at every view angle (faded out for a low eye, the backs of the waves
  were flat mirrors: smooth pale sheets). Foam is a coverage: nearly closed at the lip, torn into rags down the face, a
  thinning trail behind that wanders sideways as it ages, old patches in the wash. It has body: a film at the bubbly edge
  that closes further in, brightest when new, greyer and full of holes in the trail, heaps and hollows lit from the sky side.
  Two finer ripple layers within 320 u of the eye tilt the mirror only; they do not paint the water light and dark.
- **Drops on the view.** Shells that burst in the water wet the view. On Omaha the rain pass draws its own drops for that
  (`raindrops_fp`, u_Color.w = 2): they cling, run, tear and dry one by one. The rain's beads stood in the sky as fixed round spots.
- **Client game.** Drowned bodies float on it; round splashes sit on it; the under-water view follows the drawn surface
  (under a crest = under, in a trough = out). Spray: up to 160 soft puffs off the breaking lips near the eye
  (`cg_hzmSwellSpray`, own images; no state, the same on every client and in a demo).
- **Server.** Script command `coop_swell x y ahead`; the landing craft follow it (height, pitch, roll) every quarter second.

## The lift: drawn, not moved
A man standing on the sea bed in water at least waist deep goes up with the crest (levels off at 20 u, about 1.7 ft) and is
set down again; a rare crest that would still close over his eyes carries him higher, as far as keeps them 14 u clear. His origin, hit box and movement on the server do not change. So prediction cannot drift, there is no fall
to be hurt by, and nothing can push him into a wall or under a hull. His shots do leave the lifted eye, because the client
sends its eye height with every packet (as one signed byte, so the reported eye is capped at 126.4: at the very highest
crests a shot starts at most about 7 u below the drawn eye, bug-14182). Measured on the host and
on a guest with 100 ms ping, trough to crest (lift up to 35 u): every hit within 0.5 u of the crosshair at 92, 292, 1492 and some 3900 u. The use key starts at the lifted eye too; a team revive goes by the distance of the two men on the server. In first person the eye is built twice a frame; the lift has to go into the second
(`CG_OffsetFirstPersonView`), with the same amount as his model, or the gun leaves the view while the eye goes under. Not lifted: anyone on a deck, wreck, beam or ladder, prone, on a gun, or with
something solid over his head. Offline, 1.5 million places and times: never under a crest,
least clearance 14 u; the lift is 21 u or less 99 % of the time, 52 u at the very most (deep water, highest crest).

Rejected: raising the player's origin (fights gravity, ground checks, prediction, fall damage) and raising `viewheight`
(whole numbers only: visible steps; stance code compares it).

## Known limits
- A lifted man's hit box stays where he stands (as far below what is drawn as he is lifted: see above).
- A player whose machine draws no waves (older renderer, Water Reflections off in the graphics menu, which the Low and Medium
  presets also do, or `r_hzmWaterSwell 0`) is not lifted on his own screen and sees nobody lifted; players who do draw them see him float in
  their waves. The craft still ride the server's swell, so for him they rise and fall up to 23 u over a flat sheet.
- The switch reaches clients through the server's system info, like `pmove_msec`; it can be changed during a game.

## Boats and light things (2026-12-22, second order)

User: "how would these waves impact the higgins boats that are near the shore and lightweight objects?", "implement that too".
Everything is behind `sv_omahaSwell` and is drawn only, from the same formula and clock (`code/cgame/cg_hzmfloat.c`). Server
origins, clips, AI paths and triggers are untouched.

| Thing | What it does | Limits |
|---|---|---|
| Hull at rest on the sand | bow stays, stern lifts as a crest passes, small roll; slosh or creak, quiet, stock sounds | stern 6 u, roll 1 degree, scaled by depth at the stern (0 at 8 u, full at 46 u) |
| Wreck, or a hull lying askew | the same, a third of it | 2 u |
| Hull lying still in deep water | rides the swell slowly | pitch 2.6, roll 2 degrees |
| Men, bodies, ramp, fire, smoke inside a hull | drawn with the hull's own shift | an open ramp stays on the sand |
| Life preservers, twelve pieces set adrift | ride and tilt, forward on a crest and back in the trough, in to the wash line over minutes, round posts and hulls | 17 u to and fro; helmets sink after 3 to 7 minutes |
| Helmets knocked off men in the water | every other one floats crown up until the game removes it (30 s) | |
| Severed pieces that fall in | float awash and ride, 2 u deep (bug-14193); a cut arm no longer shows the ranger's hidden bangalore tube (bug-14195) | |
| Blood on the water, blood clouds, bubbles | lie on and follow the drawn surface (bug-14187, bug-14194) | |
| Shell plumes, bullet spouts and spray set off by scripts, a shell or grenade that bursts in the water | start at the drawn surface (bug-14194) | |
| Flat ripple rings of the original game | left out while the swell is drawn: a level ring cuts through a wave (bug-14194) | |
| Foam collar round men and posts | next to the eye its edge is ragged, no hard tiles (bug-14196) | |
| Posts, hedgehogs, ramps, crates of the map | do not move; foam collar, broken water behind, spray as a crest strikes | |

Frozen (eased out in 0.8 s): while a script drives the hull and for 1.5 s after, and while any player is inside it.
No water is drawn inside an intact hull, at rest or under way (a crest stood in the well).
Off switches: `cg_hzmSwellHulls 0`, `cg_hzmSwellFloats 0`, `cg_hzmSwellSpray 0`, script `level.coop_adriftOn 0`.
Rifles, ammunition and the bodies the map lays on the bed stay sunk (user, 2026-09-02).

- The six later landing craft of m3l1a land their men as in v1.10.115: a man can appear in view (bug-14185). Two landings with
  the swell on: 20 and 23 men (v1.10.115: 29 and 19), ramps down at the same times. Real men aboard: .117, last section.

## Cost (measured 2026-12-25, 1:02 to 1:15 AM CST, machine alone, vsync off)

Card time per frame, demo `swell1`, two spots, 2 to 6 windows of 4 s each. "Without" = `r_hzmWaterSwell 0`, "old water" = the
water before phase 1.

| Resolution | Spot | Swell on | Without | Old water | Swell adds (median) | Slowest 1 %, on / without |
|---|---|---:|---:|---:|---:|---:|
| 1152 x 648 | low along the shore | 5.50 ms | 5.19 ms | 5.13 ms | +0.29 ms | 6.9 / 6.6 ms |
| 1152 x 648 | obstacles | 7.69 ms | 7.39 ms | 7.55 ms | +0.29 ms | 9.4 / 9.2 ms |
| 2304 x 1296 | low along the shore | 6.96 ms | 6.68 ms | 6.65 ms | +0.27 ms | 9.2 / 9.0 ms |
| 2304 x 1296 | obstacles | 10.24 ms | 9.85 ms | 9.62 ms | +0.31 ms | 12.7 / 12.4 ms |

- Four times the pixels do not make the swell dearer, so about 0.3 ms is expected at 3440 x 1440 as well (not measured there).
  Budget: 1.0 ms. Against the water before phase 1 the largest difference is 0.63 ms.
- Server time per server frame with the twelve floating things 1.19 ms, without them 1.17 ms (450 frames each): no difference.
- The 45 ms spikes of the earlier runs did not come back: slowest of 1295 frames 33 ms (28 s on the running beach). Those
  runs shared the machine with other jobs.
- One of the six windows at "obstacles", 2304 x 1296, has no reading for the swell and is left out.

## Two players (measured 2026-12-25, 100 ms ping, default switches)

- A copy of an existing player's settings and a brand-new profile, each once as host: swell on for both without touching anything.
- Same moment, same place, both machines: 824 comparisons, median difference 0.003 u, largest 0.14 u.
- Lift from frame to frame on the guest: 99 % of the changes of pace under 0.4 u, largest 2.1 u; no jitter seen.
- Side by side in the breakers, at an obstacle, at the boats, wading ashore, downed and revived by the other (5 s, his position on the server
  counts), dead in the water, back again: nobody in a hull, an obstacle or the ground; 0 script errors.
- Guest with Water Reflections off: lifted 0.0 in 324 readings; the host sees him float, up to 27 u. Row on again: lifted at once.

## Real men aboard the later boats (.117, branch omahaland-117-mod, 2026-12-25)

Switch `coop_omahaBoatMen` (default 1; 0 = the boats as in v1.10.115, fleet boats' places included). Scripts only, no engine
change. `maps/m3l1a/coopified.scr`, `coop_boatMenRun` and the labels after it; log lines `^~^~^ BOATMEN`.

- **The map's own recipe** (setup_higgins): five to seven real soldiers and a man at the wheel on the original eight places,
  `physics_off`, set with the hull every frame. The painted crew is gone from these boats. The lift is drawn by the client as
  for everything else in a hull's box.
- **She sets out at y -6300** and only while no player can see that spot (`coop_unseen`); after two minutes of waiting she is left out.
  170 units a second, then the old run-out onto the sand. She starts 14 s earlier, so the ramps open when they used to.
- **Out**: each man is carried over deck and ramp by script (the hull is not solid), down into the water, and let go on the sand.
  No search for a free spot, nobody is put down in view. One falls on the ramp, one in the water, the rest go up the beach.
- **Hittable** aboard and on the ramp; not solid while a player is within 60 units of him. A player in the way holds a man up
  for three seconds at most.
- **Lanes**: the fleet boats came to rest in the later lanes. Boats 1, 3, 4 and 5 now ride at x -3800, -1920, 2290 and 3500; the
  first later lane is -2262. Boats 3 and 4 no longer run through higgins4 and higgins6 (bug-14208).

Headless (tools in `H:/hzm_work/omahaland117`): two sets of six boats, 71 men aboard: 48 ashore, 16 shot on the ramp, 7 hit in the boat; every ramp opened, no man moved
more than 16 units in a frame, no script error. All men dead: ramp opens, lane free 1.2 s later. Second player joining on the way,
player under the ramp and in front of it, swell on and off, switch off: as they should be. Not yet: film, cost with a client.

## Idea for .117: men who wade in from the sea

The men who run up the beach are placed at the water's edge, out of every player's view. With a large group looking
about, few spots there are unseen (8 players, 2026-12-25: the middle of the beach almost none; bug-14224). Men could start in
the sea behind the players instead and wade in. That keeps the rule (never placed in view) and suits the landing.
To solve: the placing routine pushes everyone up to the dry edge (`coop_placeGround`), the charge legs assume dry sand,
and a player who looks back out to sea closes these spots too. Untested.
