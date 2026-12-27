# HISTORY — condensed chronology

One line per item. Status codes: `V` verified · `U` unverified · `D` code-disabled · `R` reverted ·
`O` open · `P` planned. Full detail in [FEATURES.md](FEATURES.md); open items in [OPEN.md](OPEN.md).

**⚠️ Coverage boundaries.** `.wolf/buglog.json` (the only structured record) begins **2026-06-26** at
`bug-535`; bugs 1-534 are absent, and ~28 ids cited in source (bug-237/239/241) have no entry. Git
history reaches 2020 but in snapshot-shaped batches, so it cannot be bisected. "Since day one" means
since 2026-06-21; earlier dates are lineage, not record.

---

## Before the buglog (2020-01 -> 2026-06-20)

Moved to **[archive/history-pre-2026-06-26.md](archive/history-pre-2026-06-26.md)** on
2026-08-17 to keep this file under budget: pre-history, the current era's opening, and the
pre-buglog months.

## 2026-06-26 -> 07-10  (archived)

Moved to [archive/history-2026-06-26-to-07-10.md](archive/history-2026-06-26-to-07-10.md) on
2026-08-24 to keep this file inside its ceiling. The buglog begins; the coop framework, officer
waves and the first engine fixes land.

## 2026-07-11 → 07-20  (archived)

Moved to [archive/history-2026-07-11-to-07-20.md](archive/history-2026-07-11-to-07-20.md)
on 2026-09-08 to keep this file inside its ceiling. Weapons-on-back, the armory and
loadout system, the entity-pool saga, and the first ADS work.

## 2026-07-21 → 07-29 (archived)

Moved to [archive/history-2026-07-21-to-07-29.md](archive/history-2026-07-21-to-07-29.md)
on 2026-09-14 to keep this file inside its ceiling. Addon-spawner restore, engine constant
limits, gl2 migration, combat-verification rig, doc set commissioning.

---

## Release line

| Version | Note |
|---|---|
| 1.1.33 (07-05) | Spawn protection, DBNO corpse-revive, sniper 3P parallax, What's New pipeline |
| 1.1.36 (07-06) | HUD fade batch |
| 1.1.39 | DBNO cinematic anims, 3P free cam |
| 1.1.40 | Cover system (EXPERIMENTAL) |
| 1.1.45 (07-11) | e1l4 alarm |
| 1.1.48 | Weapons-on-back, cut dialogue, battle chatter, 150 death cries, 7 ambience beds, helmet switcher, armory, lobby — **all in one commit** |
| 1.1.49 (07-18) | Shipped. `zzzzz_xw_weapons.pk3` sourced from here. |
| **1.2.0** | **Notes finalised 07-18, NEVER PUBLISHED.** The `_final.md` file is unmarked and reads as authoritative — a trap. |
| 1.1.50 | `renderer_opengl1.dll` still sourced from here in the current manifest |
| 1.1.51 (07-21) | `openmohaa.exe`, `cgame.dll`, `renderer_opengl2.dll` still sourced from here |
| 1.1.52 – 1.1.54 | |
| **1.1.55** (07-26) | **Current.** `game.dll` from here; everything else older. |

---

## What the timeline shows

1. **Velocity is high, verification is not** — ~75 systems in ~5 weeks, ~15 recorded confirmations; the backlog is playtests, not features.
2. **The most expensive bugs were all silent** (entity-pool stomp, grenade veto, grade uniform, `Hunk_Clear` static, snapshot discard); the biggest wins came from *proving execution*, not reading code.
3. **Two records systems degraded predictably**: the append-only ones (`memory.md`, `cerebrum.md`) became unreadable; the structured `buglog.json` kept working. **Structure + a lookup key is the whole difference.**

---

## 2026-08-02 -> 08-10  (archived)

Moved to [archive/history-2026-08-02-to-08-10.md](archive/history-2026-08-02-to-08-10.md) on 2026-09-25: the PDF
defect sweep, the limp, AA emplacement crews, squad survivability, and m2l2a stealth phases A-C.

## 2026-08-17 -> 08-26  (archived)

Moved to [archive/history-2026-08-17-to-08-26.md](archive/history-2026-08-17-to-08-26.md) on 2026-09-28 (08-27 and 09-02 lines followed on 2026-10-06): MV/Leon skin waves, v1.4.0-v1.4.5, the m1l1 notarget root cause, head tracking, prone made playable.

- **2026-08 / 09** - archived to `docs/archive/history-2026-08-27-to-09-30.md`.
- **2026-10-04** - archived to `docs/archive/history-2026-10-04.md` (14 items).
- **2026-10-05 -> 10-31** - archived to `docs/archive/history-2026-10-05-to-10-31.md` (12 items, 2026-12-05, to keep this file inside its ceiling).

- **2026-11-01 -> 11-04** - archived to `docs/archive/history-2026-11-01-to-11-04.md` (14 items, 2026-12-18, ceiling).
- **2026-11-08 -> 11-30** - archived to `docs/archive/history-2026-11-08-to-11-30.md` (2026-12-24, ceiling).
- **2026-12-01** - **v1.10.94 Squad Ghosts** (engine rel-1.10.94-engine 23e9cfc3; MAX_SOUNDS 4096 / HZM_WIRE 2: exe + cgame + game ship together; renderer f9c9e35b; converter 1.10.94.1, gate PASS). Recipe: build.ps1 stops on gen_fx_pak drift (bug-11944); cut the converter from a clean export and freeze converter commits until publish (bug-11945).
- **2026-12-01** - **v1.10.95 Living Fire PUBLISHED** (engine post94-eng 4c0b68dc: fidsmall, own-grenade bug-11947, badplace crash bug-11952; HZM_WIRE unchanged; renderer c7421ca3; mod 4e6ec437d; converter 1.10.95.1, absence gate PASS). Crate pocket snag = auto cover (bug-12008); tours 0 anim Cache full (bug-12009).
- **2026-12-02** - **post-1.10.95 integration merged, not deployed / published** (root main: shrapnel-root, squadatk, ealeft, discfx, flgroups (+flbulk), lipsync; mod hotfix-1.10.53: shrapnel-mod, squadatk-mod, ealeft-mod, flgroups-mod, lipsync-mod + Dying Breath AI-vs-AI halving removed (user "Remove it", bef600249); engine post95-eng = post94-eng + shrapnel / squadatk / flgroups / discfx-eng + MAX_TIKI_ALIASES 16384 bc74999d (bug-12021); converter 1.10.96.1, discfx dirt plume impacts held back (bug-12022); tours 1_1 / 1_3 0 Cache full, 0 Script Errors; exact audit raw / real-gaps FL 1_1 69.7 / 72.5, 1_3 64.0 / 66.2, EA 62.9 / 64.3).
- **2026-12-02** - **v1.10.96 Hot Metal PUBLISHED** (engine post95-eng bc74999d, six binaries; renderer da4678be; converter 1.10.96.1, gate PASS; bugs 12025-12027).
- **2026-12-02** - **v1.10.97 Clear Sights PUBLISHED** (cgame wt_badgeocc 7ce26d2a: own volley = start within 48 u of the eye (bug-12034), badge hidden behind bodies, mod impact wisps on disc maps; converter 1.10.97.1 FL disc impacts off (FX3d), gate PASS; coop_stress pistol row). Recipe: squad wavs out, shipped tey pak back (bug-12030/12031).
- **2026-12-04** - **v1.10.99 Steady Hands BUILT + SMOKED + GATED, not published** (engine rel-1.10.99-engine a94e3cf7 = rel-1.10.98-engine + eagunbass / flplay98 / reflectdef / wirewpn / ealoco / flbehav / flmg99-eng, no wire change; renderer 7ecb433e registered; converter 1.10.99.2 (FL reconverted for flmg99; EA walk carried from .1), gate PASS; root + mod merges of silpisads .. flbehav + flmg99 (FL MG crews, sv_hzmFlMg / coop_flMgGun); EA FIDELITY gunsync C119 -> C131, wirewpn C123 -> C132; tey / snd / tex byte-identical, gunsync bodies in coop_stress (bug-12109)).
- **2026-12-05** - **v1.10.100 Up From Cover BUILT + SMOKED + GATED, not published** (flanim100 / sndwire100 / ea100, no engine change, converter 1.10.100.1; gate PASS on re-walks: the first FL 1_1 walk stalled, not reproduced alone twice, bug-12138; broken-prop draw flake bug-12139; exact audit SO 88.56 / A&A 90.93 / EA 90.74).
- **2026-12-05** - **v1.10.101 Grenades Out BUILT, not published** (int101: trace101 / sndhooks101 / nativeai101 / eaanim101 + round 102 eaclips102 / flrest102 / left102 / eng102; converter 1.10.101.2; FL dive get-up after a killed resume bug-12141; bug-12136 EA head / helmet hits = test artifact; FIDELITY renumbered: EA flrest102 C165-C168 -> C182-C185, FL int101 AN56 -> AN63; absence-gate clients moved off the stale Nov 23 engine, bug-12167; gate PASS on 1.10.101.2 after removing a stale Nov 29 sogate overlay from the gate homes and keeping the draw client on net_port, bug-12190; decode audit raw SO 88.81 / A&A 91.16 / EA 91.31).
- **2026-12-06** - **v1.10.102 Rolling Steel BUILT, not published** (int102: flfull 34933fc1 / 796455450 / 1144650a + flsnd ead15e8c / f82b33534 + eafull ab3694e3 / 79a357871 / f3bd6050, gunfix 60203fe8 + C338 row, C337 09651137d / 8740c6d5, tagqa left hand f1aa313f (C339), no FIDELITY renumbering; engine rel-1.10.102-engine e5fb19da: game / cgame / openmohaa.exe / omohaaded.exe (FL hit shapes), renderers unchanged; converter 1.10.102.3; gen_disc_stubs check CRLF bug-12836; EA dev walk looped on C319 re-arm triggers bug-12837; gate PASS (EA Tombstones_18 broken before the draw camera, waived); decode audit raw SO 89.31 / A&A 91.59 / EA 91.85).
- **2026-12-08** - **v1.10.103 Right Size BUILT, not published** (hotfix on shipped v1.10.102; int103: engine 2d016d4a MAX_TIKI_LOAD_MODEL_BUFFER 8192 -> 32768 + overflow via TIKI_Error, ships openmohaa.exe / omohaaded.exe only; root 5a2098c4 gen_burn_pak per-line EOL, scope-aware skins, scale hoist, 8-skin gate; mod 5e60ebb44 card; burn-pak setup overflow had made the AA officer 1.92x and cut the body-carrying weapon cases = floating heads + hands; verified 0 overflow / 0 too-many-skins over 2581 human+player tiks, m2l3 actor sweep, m1l1 / t1l1 / e1l1 boots).
- **2026-12-08** - **v1.10.104 Into the Night BUILT + VERIFIED, not published** (Spearhead t1l1 night drop: mod int104 c37b35e8d = sh-drop dd05873d3 (1bff5b016 + r31 spawns never in view) + card 18b113d70; root 6c70d0a6 = sh-drop 3e8872c7 (five new out-of-band paks: groundportal / t1l1ring / t1l1trees / t1l1sky2 / t1l1drop, green German smoke in the fx pak) + README c5c65c81 + flip gate 14b2d18a; engine int104 125100e4 = int103 + sh-drop-eng ce92e388, ships cgame.dll + renderer_opengl2.dll 7f19a22d only; separate-install verify: ded t1l1 + m2l3 0 Script Errors, client drop fall / ground median 60 fps, troopers land / die, near pass, SPAWNVIS 15 spawns 0 in view (5 re-placed), cut loose, barn walk out).
- **2026-12-12** - **v1.10.105 Torn Open BUILT + VERIFIED** (Spearhead t1l1: flak tears the tail off the player's C-47, joiners seated, fleet nose-first; Frontline triggers / start facing / gear + disc-map look; Bastogne halftrack, Schmerzen train, respawn warper on 11 maps. Mod int105 742f0a19b; root int105 4a6a0394 + absence gate PASS converter 1.10.105.3; engine int105 530fb0cc ships cgame.dll 78f30225, renderer_opengl2.dll cc2264e2, game.dll 1a7d8c3f; paks: code, t1l1drop (carries the breakup's 7 models), t1l1sky2, stress (disc-gun melee / switch sounds missed since v1.10.102). Client drop + breakup 59 fps min).
- **2026-12-14** - **v1.10.106 Under Canopy BUILT + VERIFIED** (Spearhead t1l1: every player under his own canopy, joiners steer inside the map, no gun until cut loose, no half-rate stepping; disc missions' scripted scenes: Sealed Orders, U-Boat Base, Dying Breath; EA one-shot effect bursts. Mod int106 e72475bed, root int106, converter 1.10.106.3, engine unchanged (int105); paks: code, stress). User 12-14: disc missions finish only when every category passes; never port the original objective UI.
- **2026-12-18** - **v1.10.107 Sticks in the Wind PUBLISHED 2026-12-19** (Spearhead t1l1 drop zone: seven objectives, house crash, gliders, town, boom lights, HD paras, chal107; gore: limb cuts, shotguns take legs, living cuts writhe and bleed out, physics limbs and heads, pools/splatter/wall blood, Gore row in Host Rules, waist split and craters OFF; Nijmegen 3_1 = 3rd Frontline mission, Holland board, campaign 1_3 -> 3_1; disc texture work; 23 new challenges. Engine int107 a923b4e3 (dismember-eng + 859a8d22 + eawire-eng-da, new exe for the D3 speech reverb); mod int107; root int107; converter 1.10.107.5 (digest 3adba0d6, FL hd31 gates PASS); stump-cap textures never committed -> new asset-reference gate in the publish preflight (bug-13477); briefingfl3.scr added (flwire-50). 3_1 plays the theatre loading clip (mapclips inputs lost).
- **2026-12-19** - **v1.10.108 Sticks in the Wind (hotfix) PUBLISHED**: byo_convert.ps1 killed the silent Frontline re-convert at 30 min and 3 levels need ~40 (bug-13479) - now a progress watchdog (20 min idle / 240 min cap), Nijmegen named; e2e 106.3 -> 107.5 in 40.3 min, longest quiet 7.8 min; code pak differs from .107 only in the card + version cfg.
- **2026-12-20** - **v1.10.109 Hold the Road PUBLISHED 2026-12-20 17:00 CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.109, manifest df585fcf; gates rerun on the staged paks, bug-13509) (Spearhead t1l1 drop-zone fixes; t1l2 ambush-the-convoy objective (coop_t1l2Convoy 1); gore109: pellet-driven limb tears, flat limbs, spreading pools, head damage, ally parity + goreprotect (coop_omahaGore 0); EA: end-node fallback pathing, Panzer-clear squads, cover, re-arm; FL: hearing, cover, talkers, Nijmegen textures + six challenges (coop_fl31Scale 0). D3 speech bus gain reverted. Engine int109 73442d47, mod int109 235ca3f53, converter 1.10.109.1. The absence gate needs a private client folder with the release engine + the int109-drawaudit renderer (bug-13504); files deleted from the mod stayed in the tey seed (bug-13505)).
- **2026-12-21** - **v1.10.110 Orders Received PUBLISHED 2026-12-21 10:59 PM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.110, manifest 15ca5858; mod int110 461e4425f, engine int110 e87b9a12, converter 1.10.109.1 unchanged; gates on the staged paks: 5 dedicated + 4 disc boots clean, absence gate PASS on all four disc maps (1_3 spawn axis 67 waived for this converter, bug-13713), check --staged rc 0): objectives panel with distance and direction, A&A truck compass marks (13541), lobby keeps the mission load screen (13510), FL variants in the Armory (13531), drop river/land seams, disc hand-offs A&A -> Nijmegen -> next, convoy halftrack gunner killable + hull trim, prone brace for portable MGs (13518), recruits take squad orders, unseen spawns (13532, 90 s cap); gorefloat engine code shipped dark (r_goreMarks 0 / coop_magRest 0); ladder 3f73cfbad reverted (13537 open).
- **2026-12-22** - **v1.10.111 Hotfix PUBLISHED 2026-12-22 6:57 PM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.111, manifest 03a80e63; mod hotfix1101 69266290f, engine hotfix1101 7eda6b4d, converter 1.10.109.1 unchanged; only game.dll, cgame.dll and the code pak differ from .110; gates: 6 dedicated + 4 disc boots clean, absence gate PASS on all four disc maps): script trigger_use boxes no longer block players (m3l1a radioman, 13846), smoke stays behind barbed wire (13848), joiners no longer predict against corpses (13847, not confirmed with a real joiner).
- **2026-12-27** - **v1.10.120 Under a New Name PUBLISHED 2026-12-27 2:36 PM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.120, manifest f548190e; mod int120 e9f16421a, engine int120 b98360ad1, converter 1.10.116.3 unchanged, no new disc conversion; 19 changed files, 48 MB): the public name is Medal of Honor Ultimate Assault (window, menus, server window, icon, installer, shortcuts renamed by the updater; file names, folders and addresses stay), t1l2 squad calm during the radio call, convoy sounds, convoy men reach the road (bug-14497, 14498, 14500, 14501), m4l3 truck ride reworked for late joiners but not confirmed (bug-14521), boards over the main menu (bug-14599, 14600). Three hats still float, taken out again (bug-14470).
- **2026-12-27** - **v1.10.119 In Stride PUBLISHED 2026-12-27 1:17 AM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.119, manifest 4b27531f; mod int119 a9db0797c, engine int119 fb2b6e796, converter 1.10.116.3 unchanged, no new disc conversion; 6 changed files, 218 MB): sleeves in first person follow the uniform, crouched sprint and launcher sprint of their own, better crawl and downed reload, flat foot after the revive, no freeze after a reload on the run (bug-14391), men who lost you search the last known place, no team menu after the last life (bug-14351), t1l1 row 3 waits for the Horsa (bug-14491). Frame time gate logs the load and replaces disturbed rounds (bug-14483).
- **2026-12-26** - **v1.10.118 Firm Footing PUBLISHED 2026-12-26 3:51 PM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.118, manifest b8dc59d8; mod int118 6133ca48c, engine int118 0b4d3ce0, converter 1.10.116.3 unchanged, no new disc conversion; 6 changed files, 200 MB): sprint clips with real lower legs (bug-14413), no black screen after an early join (bug-14361), the gun stays in the right hand on a uniform change (bug-14376), a head comes off once (bug-14367), no team after the last life (bug-14351), Caltagirone gunner no longer on the hood, church shells, rifle blows (bug-14259), nearer goals for retreating men (bug-14353). Test runs now each get their own folder, pak name and port (own.py).
- **2026-12-26** - **v1.10.117 On Your Feet PUBLISHED 2026-12-26 5:28 AM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.117, manifest ff333d76; mod int117 46f247bae, engine int117 5a55ab4c, converter 1.10.116.3 unchanged, no new disc conversion; 6 changed files, 207 MB): get-up in one movement with no damage until the player can move, downed on back and belly, a sprint per weapon class and a crouched sprint, pistols in both hands; Bizerte Harbor truck, sirens and disguise after a rejoin; Caltagirone gunner; five Sealed Orders challenges that never counted; full spawn protection. Held back: new sprints for rocket tubes and grenades, the healing movement (mod e15c4bfc3 took it out). Frame time gate: one clean round (worst +0.12 ms), confirming round with .118.
- **2026-12-25** - **v1.10.116 Rising Tide PUBLISHED 2026-12-25 10:57 PM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.116, manifest aa00505c; mod int116 c1d8a02ab, engine int116 d00ad77a, converter 1.10.116.3 = players convert both discs again; 11 changed files, 305 MB): Omaha sea with waves that lift boats, players and bodies, soldiers clear of the obstacles; ride fixes e2l2, e3l1, e3l3, t2l2, t3l2; disc missions: two-handed holds, comrades make room, original blast damage, closed traps. Taken out of the set before release: 420 newly blocked moves in Nijmegen (bug-14257), men running on the spot (bug-14219), disc soldiers hitting 1.8 to 2.7 times as often (bug-14261).
- **2026-12-25** - **v1.10.115 Show Your Colors PUBLISHED 2026-12-25 6:00 AM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.115, manifest 76346973; mod int115 0d0cd41a1, engine int115 4a1a4f5e, converter 1.10.113.1 unchanged = no new conversion; 11 changed files, 163 MB, all verified by hash, real updater run from .114; disc gates PASS on all four maps, frame time and night smoke gates PASS solo): finish emblems show (14037/14077), M1903 without scope or zoom, own scopes for three rifles, Bren / Thompson / SMLE / Garand pictures, rain drops that run (14011), dark night smoke (14020), ladders and wrecks no longer trap players, respawn places in the disc missions, NaN damage dropped (14128), lost paratroopers wait for room (14141), e1l4 truck exit. The pack was blocked once by the Armory lock's line ends (14157); a blocked build now empties its output (14158).
- **2026-12-24** - **v1.10.114 Kit Check PUBLISHED 2026-12-24 5:34 PM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.114, manifest bdfdabd8; mod int114 1e1869e15, engine int114 d4434080, converter 1.10.113.1 unchanged = no new conversion; 13 changed files, 214 MB, all verified by hash, real updater run): the Bench (new co-op Armory), first-start setup, a new player's first pick works, no client close on a model without a name (14058) or a mount prompt over a map change (14051), Nijmegen charges by hand, bazooka men flinch, muzzle light without the white frame. Tested on gl2 only; gl1 built and shipped untested. Held back once: the frame time gate had measured the 125 cap (14097); four uncapped rounds PASS. For .115: head damage, 14067, 14097, 14037, 14013.
- **2026-12-23** - **v1.10.113 Man the Gun PUBLISHED 2026-12-23 7:50 PM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.113, manifest 38a0cf62; mod int112 3838dba89, engine int112 b6fcf5c4, converter 1.10.113.1 = players convert both discs again; 12 changed files, 217 MB, all verified by hash): machine guns can be manned, taken along and put down, Panzerfaust warhead back, squad .30 cal sets up where sent, silent MG 42 nests fire, Berlin tanks wait and the third tank's launcher, Airborne drop rework (leg bags, gliders, windmill), Foxhound compound objective + radio man's Bren, four more Frontline guns + Schnellfeuer, wound size and side. Absence gate PASS on all four disc maps: 1_3 axis 67 waived for this converter, 1_1 spawn part on one repeat walk (first walk had an undeployed test client, 13966). Engine published from the gated set, not the GOG root (13970). For .114: 13966-13970, 13932, 13951.
- **2026-12-23** - **v1.10.112 Road to Foxhound PUBLISHED 2026-12-23 2:30 AM CST** (https://github.com/MOHCoopTrilogy/releases/releases/tag/v1.10.112, manifest f4d9c75e; mod int111 fa639457f, engine int111 9f97e230, converter 1.10.109.1 unchanged; new paks coop_t1l2edge and coop_stings; gates: 6 dedicated + 4 disc boots clean, absence gate PASS on all four disc maps): t1l2 always finishable + solid convoy, squad .30 cal man obeys while set up and nobody waits behind a player, 38 random objective endings + random loading music, Automatic Updates switch, Gore Off keeps heads and limbs, painted wounds, alarm targets with slot 0 empty. Known: wounds too dark on converted European Assault faces (13897, fix in .113).
