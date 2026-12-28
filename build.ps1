# -AllowTexPakChange: let a DELIBERATE change of the 1.3 GB assets_tex pk3 through the TEX PAK BASELINE GATE below
# (every player re-downloads it). Same as $env:HZM_ALLOW_TEX_PAK_CHANGE = '1', which also works through
# publish_release.ps1. After publishing, re-pin: python docs/tools/check_tex_pak_baseline.py --write-baseline
param([switch]$AllowTexPakChange)
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$srcDir     = "C:\mohaa-coop-dev\hzm-mohaa-coop-mod"

# [user 2026-08-05] PARSE-KILLER GATE (detector rank 1, static half): a single BOM/em-dash/odd
# quote silently kills a whole .scr - the map then runs with no script. Never ship one again.
python "C:\mohaa-coop-dev\docs\tools\scrlint.py" $srcDir
if ($LASTEXITCODE -ne 0) { exit 1 }
# An assignment with no value parses as 'take the next statement as the value' and then
# dies on that statement's own '=', killing the WHOLE file (bug-1908). scrlint cannot see
# it: the braces balance and there is no BOM.
python "C:\mohaa-coop-dev\docs\tools\check_empty_rhs.py" $srcDir
if ($LASTEXITCODE -ne 0) { exit 1 }
# A tik naming a surface its mesh does not have leaves that surface untextured AND kills
# every frame command targeting it - which is how the Panzerfaust lost its fire animation
# commands for a whole session while the engine printed the reason on every load (bug-1912).
python "C:\mohaa-coop-dev\docs\tools\check_tik_surfaces.py" $srcDir
if ($LASTEXITCODE -ne 0) { exit 1 }

# [user 2026-09-01] THE "IT PLAYED, IT JUST DIDN'T LOOK OR SOUND LIKE IT" GATES. Three separate
# reports this session were all the same shape: the thing was wired, reachable and running, and still
# produced nothing the player could see or hear. Static reachability checks could not catch any of
# them, because nothing was missing - the TIMING or the TARGET was wrong.
#
#   check_anim_dwell  - `anim X` followed by a `wait` LONGER than X actually lasts. A one-shot fires
#                       ANIMDONE and the actor reverts to its idle, which for a standing human is
#                       STANDING. rifle_pain_flooridle runs 2.70s and was waited on for up to 6.80s,
#                       so every wounded man stood up in the open for four seconds (bug-2295). This
#                       is the measurable core of ~8 separate "guys just standing around" reports.
#   check_say_aliases - every `say` line a map speaks, checked three ways: alias declared, its `maps`
#                       field admits this map, AND the .wav it points at actually ships in this
#                       edition. Found eight silent lines on m3l1a including the captain's, all of
#                       which animate a mouth and make no sound with no console error (bug-2296).
# Both read the real SKC headers and the real pak contents rather than trusting a manifest.
python "C:\mohaa-coop-dev\docs\tools\check_anim_dwell.py"
if ($LASTEXITCODE -ne 0) { exit 1 }
# [2026-09-05, bug-2481] check_anim_rootless - an `anim <clip>` whose clip has no 'Bip01 pos' or foot channel
# is an ACTION clip driven through the MOTION slot: the root falls to (0,0,0) and the man is buried
# (the bazooka team, three reports). Resolves every alias through the map's real tik chain.
python "C:\mohaa-coop-dev\docs\tools\check_anim_rootless.py" --map m3l1a --script "C:\mohaa-coop-dev\hzm-mohaa-coop-mod\maps\m3l1a\coopified.scr"
if ($LASTEXITCODE -ne 0) { exit 1 }
# NOTE: say-alias check is a WARNING, not a blocker - five m3l1a lines have no audio in War Chest
# under any name, so this can never reach zero without replacing retail content. It must stay visible
# so a NEW break is noticed among the known ones.
python "C:\mohaa-coop-dev\docs\tools\check_say_aliases.py" | Out-String | Write-Host

# [user 2026-08-18] DRIFT GATES ("how can we ensure we do not miss anything like that again"):
# every cross-source invariant gets an audit that BLOCKS the deploy. unlock_audit = every roster
# gun has an enforced path (free/challenge/rank) and the hover text matches it (7 hovers lied for
# weeks). ads_audit = every aimable gun resolves to a sight tune (exact/strip/donor).
python "C:\mohaa-coop-dev\docs\tools\unlock_audit.py"
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by unlock_audit" -ForegroundColor Red; exit 1 }
# [mpprog, bug-10912] the MULTIPLAYER twin: every MP challenge stat has a writer and is persisted, every target is reachable,
# every reward points at a real tile/finish, every non-starter MP tile has an unlock, the record page reads only live indices,
# and the carried record's stufftext/userinfo channel can actually carry it (it was quoted + ';'-delimited and never survived).
python "C:\mohaa-coop-dev\docs\tools\mp_unlock_audit.py"
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by mp_unlock_audit" -ForegroundColor Red; exit 1 }
python "C:\mohaa-coop-dev\docs\tools\ads_audit.py"
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by ads_audit" -ForegroundColor Red; exit 1 }
# [user 2026-09-13, bug-2577] The armory pages are GENERATED from docs/tools/loadout_weapons.tsv plus MV_HOSTS. wire_mv2
# grew MV_HOSTS on 2026-08-19 without regenerating them, and 11 coop VARIANT buttons stayed dark for four weeks because
# nothing ran the generator's own check. `check` is read-only and exits 1 on any byte difference.
python "C:\mohaa-coop-dev\docs\tools\gen_loadout.py" check
# [v1.10.37] HZM_SKIP_LOADOUT_CHECK=1: the generator has moved ahead to the UNRELEASED Armory B redesign (fb1de1b2..),
# so `check` reports drift against the shipped v1.10.36 loadout files. A release from the shipped files sets this for
# that one run; `gen_loadout.py build` would pull Armory B into the release. Never set it for a normal build.
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_loadout check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (release from shipped loadout files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_loadout check - regenerate with: python docs/tools/gen_loadout.py build" -ForegroundColor Red; exit 1 }
# [user 2026-09-25] main-menu version label: DERIVED from the What's New card title (the one version string
# publish_release.ps1 already gates), so it is regenerated here rather than checked - it cannot drift.
python "C:\mohaa-coop-dev\docs\tools\gen_version_cfg.py" build
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_version_cfg check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_version_cfg (card has no UPDATE vX.Y.Z title)" -ForegroundColor Red; exit 1 }
# [bug-10394, v1.10.60] every animation the coop LEGS statemap names must exist in the anims_shared.txt that actually loads
# (the last-sorting pak wins - coop_stress / coop_fixes2 carry whole-file copies). A missing legs anim state-loops and drops the player.
python "C:\mohaa-coop-dev\docs\tools\check_anim_aliases.py"
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by check_anim_aliases (a statemap anim is missing from the winning anims_shared.txt)" -ForegroundColor Red; exit 1 }
# [user 2026-09-13] The two MP-only armory screens (Allied + Axis), their cfg trees and the side rosters are
# GENERATED from docs/tools/mp_armory_roster.tsv by gen_mp_armory.py. Same discipline as gen_loadout: `check`
# is read-only and exits 1 on any byte difference, so a hand-edit or a stale build cannot ship. This tool
# writes ONLY coop_mp[ax]_ files and never touches the coop armory (gen_loadout stays 615/615 above).
python "C:\mohaa-coop-dev\docs\tools\gen_mp_armory.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_mp_armory check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_mp_armory check - regenerate with: python docs/tools/gen_mp_armory.py build" -ForegroundColor Red; exit 1 }
# [MP challenges] the MP challenge table (coop_mod/mp_challenges.scr) is generated from the roster + an
# authored spec by gen_mp_challenges.py. Same byte-identical discipline - a hand-edit or stale build fails.
python "C:\mohaa-coop-dev\docs\tools\gen_mp_challenges.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_mp_challenges check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_mp_challenges check - regenerate with: python docs/tools/gen_mp_challenges.py build" -ForegroundColor Red; exit 1 }
# [2026-09-25] the two menu generators (Field Settings / Host Rules, and the post-FX / advanced-graphics sheets) -
# their .urc files are GENERATED; a hand edit or a shared-constant change is drift and must block the build.
python "C:\mohaa-coop-dev\docs\tools\gen_menu_fieldsettings.py" check
# (no HZM_SKIP_LOADOUT_CHECK way round this one: its only failure was line endings, bug-13673, and it was skipped through two releases)
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_menu_fieldsettings check - regenerate with: python docs/tools/gen_menu_fieldsettings.py build" -ForegroundColor Red; exit 1 }
python "C:\mohaa-coop-dev\docs\tools\gen_menu_graphics.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_menu_graphics check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_menu_graphics check - regenerate with: python docs/tools/gen_menu_graphics.py build" -ForegroundColor Red; exit 1 }
# [BaseBuilder] coop_mod/mp_basebuild_stations.scr is GENERATED from docs/tools/basebuild_stations.tsv (the 39
# BaseBuilder maps' real alienx/basebuild.scr::main args + station placements, harvested verbatim from UberMod
# v8.00). The buildabase MP mode LOADS the real basebuild mod off this data; a hand-edit or stale build fails
# byte-identical. MP-only - names no coop token, never runs on a coop map.
python "C:\mohaa-coop-dev\docs\tools\gen_basebuild_maps.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_basebuild_maps check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_basebuild_maps check - regenerate with: python docs/tools/gen_basebuild_maps.py build" -ForegroundColor Red; exit 1 }
# [Cyber Attack / Search & Destroy] coop_mod/mp_cybersnd_stations.scr is GENERATED from cybersnd_sites.tsv (the
# 41 maps' real UberMod bomb-site data). The snd/cyberattack modes LOAD the real ubermode/cybersnd.scr off it.
python "C:\mohaa-coop-dev\docs\tools\gen_cybersnd_maps.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_cybersnd_maps check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_cybersnd_maps check - regenerate with: python docs/tools/gen_cybersnd_maps.py build" -ForegroundColor Red; exit 1 }
# [Arena spawns] coop_mod/mp_arena_spawns.scr is GENERATED by REUSING the authored Base Assault + Push team
# spawns, so bb/snd/cyberattack can run on the 11 SP campaign maps launched as script-less arenas.
python "C:\mohaa-coop-dev\docs\tools\gen_arena_spawns.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_arena_spawns check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_arena_spawns check - regenerate with: python docs/tools/gen_arena_spawns.py build" -ForegroundColor Red; exit 1 }
# [Arena map picker] ui/hzm_arenamaps.urc (the shared 18-map force-arena picker for bb/snd/cyberattack) is
# GENERATED from the canonical map list - the single source of truth for which maps these modes offer.
python "C:\mohaa-coop-dev\docs\tools\gen_arenamaps_menu.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_arenamaps_menu check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_arenamaps_menu check - regenerate with: python docs/tools/gen_arenamaps_menu.py build" -ForegroundColor Red; exit 1 }
# [Countdown] htr/countdown_maps.scr (per-map radio spawn origins for the imported Countdown mode) is
# GENERATED from countdown_radios.tsv (harvested from the upstream countdown mod). Byte-identical discipline.
python "C:\mohaa-coop-dev\docs\tools\gen_countdown_maps.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_countdown_maps check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_countdown_maps check - regenerate with: python docs/tools/gen_countdown_maps.py build" -ForegroundColor Red; exit 1 }
# [Admin panel] ui/coopAdmin.urc (the 8-slot admin roster panel) is GENERATED by gen_admin_menu.py.
python "C:\mohaa-coop-dev\docs\tools\gen_admin_menu.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_admin_menu check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_admin_menu check - regenerate with: python docs/tools/gen_admin_menu.py build" -ForegroundColor Red; exit 1 }
# [2026-09-28, bug-3251] The loading-art pool images ship in their own out-of-band pak (see the deploy loop), built
# from docs/tools/assets/loadart by gen_loadart_pak.py. `check` = the pak on disk is byte-identical to a rebuild and
# matches every image scripts/coop_loadart.shader names.
python "C:\mohaa-coop-dev\docs\tools\gen_loadart_pak.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_loadart_pak check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_loadart_pak check - regenerate with: python docs/tools/gen_loadart_pak.py build" -ForegroundColor Red; exit 1 }
# [mission tile art, bug-3274] The coop mission-select tile art ships in its own out-of-band pak (gen_tileart_pak.py,
# sources docs/tools/assets/tileart); `check` = byte-identical to a rebuild and every image the coop_start cfgs name.
python "C:\mohaa-coop-dev\docs\tools\gen_tileart_pak.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_tileart_pak check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_tileart_pak check - regenerate with: python docs/tools/gen_tileart_pak.py build" -ForegroundColor Red; exit 1 }
# [the Bench 2026-12-23] the co-op Armory's drawn art (felt table, paper, buttons) ships in its own out-of-band pak
# (docs/tools/gen_bench_art.py); `check` = drawn by this version of the generator and exactly the pictures the four screens ask for.
python "C:\mohaa-coop-dev\docs\tools\gen_bench_art.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_bench_art check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_bench_art check - regenerate with: python docs/tools/gen_bench_art.py build" -ForegroundColor Red; exit 1 }
# [2026-10-05, weapon HD] The weapon HD paks (zzzzzzzzzz_coop_hd_wpn_*.pk3, docs/tools/weapon_hd) are out of band like
# the tile art; `check` = every pak present matches its committed manifest, and the wear pak's generated TIK copies
# still match a regeneration from today's effective TIKs (so a TIK edit elsewhere can never be silently shadowed).
python "C:\mohaa-coop-dev\docs\tools\weapon_hd\gen_weapon_hd_pak.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_weapon_hd_pak check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_weapon_hd_pak check - see docs/tools/weapon_hd/gen_weapon_hd_pak.py" -ForegroundColor Red; exit 1 }
# [2026-09-28, bug-3251] OVERRIDES pak: an asset-bucket file fixed after a release ships in zzzzzzzzzz_coop_fixes.pk3
# (source docs/tools/assets/fixes/<relpath>) while the mod tree keeps the RELEASED copy, same bytes AND mtime, so the
# ~1.3 GB assets_tex pk3 stays a cache hit (same sha256 = no re-download). `check` fails if that pinned base copy was
# edited or touched (edit the docs/tools/assets/fixes copy instead; `restore` puts the base back) or the pak drifted.
python "C:\mohaa-coop-dev\docs\tools\gen_fixes_pak.py" check
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_fixes_pak check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_fixes_pak check - see its message (build / restore)" -ForegroundColor Red; exit 1 }
# [smoke & fire 2026-11-24] SMOKE/FIRE COVERAGE GATE: every smoke and fire asset the shipped set can load is classified
# upgraded / excluded (with a reason) / todo in docs/tools/assets/fx/fx_coverage.json, and every "upgraded" one must WIN
# on pak order (fx_1025's grenade lost to hd_fxfix for nine releases unseen). Report: `fx_coverage.py report`.
# [smoke & fire Phase 0, 2026-11-24] zzzzzzzzzzzzz_coop_fx.pk3 is GENERATED (pinned base + docs/tools/assets/fx/pak + repairs +
# sprite sizes): check it matches its sources before the coverage gate reads it. Fix: python docs/tools/gen_fx_pak.py build
python "C:\mohaa-coop-dev\docs\tools\gen_fx_pak.py" check
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_fx_pak check - run: python docs/tools/gen_fx_pak.py build" -ForegroundColor Red; exit 1 }
python "C:\mohaa-coop-dev\docs\tools\fx_coverage.py" check
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by fx_coverage check - classify the new asset in docs/tools/assets/fx/fx_coverage.json, or fix the pak order" -ForegroundColor Red; exit 1 }
# [burning 2026-11-24] zzzzzzzzzzzzzzzzz_coop_burn.pk3 is GENERATED (docs/tools/gen_burn_pak.py: the generic human re-derived
# from whichever copy wins today + the burn anim include, char skins on the axis tiks, the flame tiks, the screams). It is
# REBUILT on every build, so it can never shadow a newer generic human (TRAPS T12). The scream aliases are generated too.
python "C:\mohaa-coop-dev\docs\tools\gen_burn_screams.py" check
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_burn_screams check - run: python docs/tools/gen_burn_screams.py" -ForegroundColor Red; exit 1 }
python "C:\mohaa-coop-dev\docs\tools\gen_burn_pak.py" build
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_burn_pak build - see its message" -ForegroundColor Red; exit 1 }
# [v1.10.113] zzzzzzzzzz_coop_smallfix.pk3 (docs/tools/gen_smallfix_pak.py): small assets the released paks left out (the
# Panzerfaust warhead's clip, one action icon). Rebuilt from its sources on every build.
python "C:\mohaa-coop-dev\docs\tools\gen_smallfix_pak.py" build
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_smallfix_pak - see its message" -ForegroundColor Red; exit 1 }
# [v1.10.113, bug-13924] every .tik of ours must find its mesh and clips: a model the engine refuses is silent in play (the
# Panzerfaust fired nothing for six weeks). About 30 s. Known gaps: docs/tools/tik_sweep_baseline.json.
python "C:\mohaa-coop-dev\docs\tools\tik_sweep.py" check
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by tik_sweep - a model file is missing (see its lines); fix the path or ship the file" -ForegroundColor Red; exit 1 }
# [user 2026-08-18] WIRING GATE: every exec resolves to a real file (exact case), every vstr
# in our namespaces is assigned somewhere, every bus token is registered AND dispatched.
python "C:\mohaa-coop-dev\docs\tools\ui_wiring_audit.py"
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by ui_wiring_audit" -ForegroundColor Red; exit 1 }
# [user 2026-08-18] SR pages are DERIVED, so derive them on every build - the checked-in copy
# shipped 3 ghost challenge rows for days because regeneration relied on memory. Idempotent and
# fast; a failure blocks the deploy like any other gate.
python "C:\mohaa-coop-dev\docs\tools\gen_service_record.py" build
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_service_record check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_service_record" -ForegroundColor Red; exit 1 }
# [v1.10.63 dailies] Daily Orders: coop_mod/daily_gen.scr (pool + 364-day schedule) and the baked order strips /
# lobby panel art (textures/hud/coop_dly, *.tga is git-ignored, so the build regenerates them). Asserts every string
# is wire- and parse-safe and the schedule rules hold; a failure blocks the deploy.
python "C:\mohaa-coop-dev\docs\tools\gen_daily_orders.py"
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_daily_orders" -ForegroundColor Red; exit 1 }
# [user 2026-08-18] variant->base reverse map, derived from the skin table on every build
python "C:\mohaa-coop-dev\docs\tools\gen_skinbase.py"
if ($LASTEXITCODE -ne 0 -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') { Write-Host "WARNING: gen_skinbase check failed - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1 (generator ahead of the shipped files)" -ForegroundColor Yellow; $global:LASTEXITCODE = 0 }
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_skinbase" -ForegroundColor Red; exit 1 }
# [v1.10.68, bug-10724] every skin FINISH variant aims with its base gun's sight row - its own row in cg_adssights.h or a generated
# alias in cg_adssights_alias.h (the cgame lookup is exact-name, so a finish without either got no sight picture). Gate only: the
# header is engine source, rebuilt with the cgame.
python "C:\mohaa-coop-dev\docs\tools\gen_sight_alias.py" check
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by gen_sight_alias (a finish variant without sight rows)" -ForegroundColor Red; exit 1 }
# [user 2026-09-01, bug-2297] THE VO OVERRIDE BLOCK. 179 PlaySound errors in one of the user's own
# sessions, all "needs an alias" for allied attack/cover callouts that ARE declared - 3,654 times -
# but where every declaration carries a `maps` field that never lists m3l1a. That field is a LOAD
# FILTER, so the whole pool was absent on Omaha and the few lines that did load repeated, which is
# exactly the "I hear allies repeating lines like 'He's hit' over and over" report: one bug, not two.
# Regenerated from the pk3s every deploy so it can never name a file that does not ship.
python "C:\mohaa-coop-dev\docs\tools\gen_coop_vo_override.py"
if ($LASTEXITCODE -ne 0) { exit 1 }
# [user 2026-09-01, bug-2314] Brush indices for the steel obstacles, so the engine can OR SURF_METAL
# into them at clipmap load and bullets spark off tank traps instead of thudding. Derived from the
# BSP's own static-model origins so it regenerates rather than rotting - and it is the ONLY way to
# change that surface type, which was baked into the map in 2001 and is read from the BSP's shader
# lump, not from any .shader the mod could override.
python "C:\mohaa-coop-dev\docs\tools\gen_metal_brushes.py"
if ($LASTEXITCODE -ne 0) { exit 1 }
# [user 2026-09-02, bug-2316] Same-name aliases are DISCARDED by the engine, not pooled: alias.c:326
# logs "DUPLICATE ALIASES" and returns WITHOUT adding. Both coop voice files built their pools that
# way, so every pool resolved to exactly one line - which is the "its just Hes hit constantly, zero
# variety" report, and 1,530 recorded lines the engine was throwing away. A real pool is name+DIGITS.
# --check fails the build if they ever drift back to same-name form.
python "C:\mohaa-coop-dev\docs\tools\fix_vo_pools.py" --check
if ($LASTEXITCODE -ne 0) { exit 1 }

# [user 2026-09-09] "I cannot stress this enough we need to make sure this does not in any way
# impact the coop mod or experience itself." The MP loadout shares the armory, the give chain and
# several level vars with coop, so the isolation is a CONTRACT and this is the test of it.
# [ISO track 2026-09-13] It runs HERE, before packing: it used to run after the pk3s and DLLs were
# already copied to every install, so a leak was reported only once it had shipped - and it skipped
# silently when the checker was missing. The self-test runs first, because a checker that cannot fail
# proves nothing (TRAPS T14); it is stamped, so it costs minutes only after a checker edit.
# It THROWS rather than `exit 1`: publish_release.ps1:67 calls this script with & and never checks the
# exit code, so an exit 1 here let a release go on to stage and publish the previous build's pk3s. The
# native calls run under a local 'Continue' (publish_release.ps1:35-38's recipe) so one stderr line
# cannot decide the result inside a Stop-mode caller; LASTEXITCODE starts at 99 so a python that never
# ran cannot read as a pass.
# >>> MP-ISOLATION GATE
$mpi     = "C:\mohaa-coop-dev\docs\tools\check_mp_isolation.py"
$mpiSelf = "C:\mohaa-coop-dev\docs\tools\check_mp_isolation_selftest.py"
foreach ($tool in @($mpi, $mpiSelf)) {
    if (-not (Test-Path -LiteralPath $tool -PathType Leaf)) {
        Write-Host "BUILD BLOCKED: $tool is missing - the MP/coop isolation contract cannot be checked." -ForegroundColor Red
        throw "BUILD BLOCKED: MP isolation tool missing"
    }
}
$mpiEap = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
$global:LASTEXITCODE = 99
$mpiSelfOut = & python $mpiSelf --if-changed 2>&1
$mpiSelfCode = $LASTEXITCODE
$ErrorActionPreference = $mpiEap
$mpiSelfOk = ($mpiSelfCode -eq 0) -and (@($mpiSelfOut | Where-Object { "$_" -match '^selftest: (ok|unchanged)\b' }).Count -eq 1)
foreach ($line in $mpiSelfOut) { if ($mpiSelfOk) { Write-Host "  $line" -ForegroundColor DarkGray } else { Write-Host "  $line" -ForegroundColor Red } }
if (-not $mpiSelfOk) {
    Write-Host "BUILD BLOCKED by check_mp_isolation_selftest - nothing was packed or deployed." -ForegroundColor Red
    throw "BUILD BLOCKED: MP isolation self-test"
}
$ErrorActionPreference = 'Continue'
$global:LASTEXITCODE = 99
$mpiOut = & python $mpi 2>&1
$mpiCode = $LASTEXITCODE
$ErrorActionPreference = $mpiEap
$mpiOk = ($mpiCode -eq 0) -and (@($mpiOut | Where-Object { "$_" -match '^\d+ passed, \d+ pending, 0 FAILED$' }).Count -eq 1)
# [v1.10.37] HZM_SKIP_LOADOUT_CHECK=1 (release from the shipped files): the coop_loadout.urc lock points at the UNRELEASED
# armory-next layout; the release ships the v1.10.36 file unchanged. Only a failure made SOLELY of [6b] lock-CHANGED lines passes.
if (-not $mpiOk -and $env:HZM_SKIP_LOADOUT_CHECK -eq '1') {
    $mpiFails = @($mpiOut | Where-Object { "$_" -match '^\s+FAIL\s' })
    if ($mpiFails.Count -ge 1 -and @($mpiFails | Where-Object { "$_" -notmatch '\[6b\] ui/coop_loadout\.urc locked file CHANGED' }).Count -eq 0) {
        Write-Host "WARNING: MP isolation [6b] coop_loadout.urc lock (armory-next) - SKIPPED by HZM_SKIP_LOADOUT_CHECK=1; file equals v1.10.36" -ForegroundColor Yellow
        $mpiOk = $true
    }
}
foreach ($line in $mpiOut) { if ($mpiOk) { Write-Host "  $line" -ForegroundColor DarkGray } else { Write-Host "  $line" -ForegroundColor Red } }
if (-not $mpiOk) {
    Write-Host "BUILD BLOCKED: the MP loadout has leaked into coop - nothing was packed or deployed." -ForegroundColor Red
    throw "BUILD BLOCKED: MP isolation contract"
}
# <<< MP-ISOLATION GATE

# >>> TEX PAK BASELINE GATE [bug-3901]. zzzzzz_co-op_hzm_mod_assets_tex.pk3 (1.3 GB) is reused by the updater only while
# its sha256 equals the released one, and the packer below is deterministic over (path, size, mtime) of every file under
# textures/ models/ gfx/ env/. v1.10.22 let 318 new files into those folders and every player re-downloaded the pak.
# The checker compares the tree with docs/tools/tex_pak_baseline.tsv (pinned from the released pak) and names every
# added / removed / changed / touched file. New art ships in the fixes pak (docs/tools/gen_fixes_pak.py) instead.
# Override for a deliberate tex pak release: build.ps1 -AllowTexPakChange or $env:HZM_ALLOW_TEX_PAK_CHANGE = '1', then
# `python docs/tools/check_tex_pak_baseline.py --write-baseline` once it is published. Same throw / exit-code recipe as
# the MP-isolation gate above.
# [v1.10.44] HZM_SPLIT_TEX=1: the generators above (gen_service_record and friends) can write new/changed art into textures/ AFTER
# a pre-build split, so split here, right before the gate: every added/changed tex file goes to the assets_tey side pak (copied
# into the mod root, which the out-of-band deploy loop ships) and the tree gets the released bytes back.
if ($env:HZM_SPLIT_TEX -eq '1') {
    & python -I (Join-Path $PSScriptRoot "docs\tools\split_tex.py")
    if ($LASTEXITCODE -ne 0) { throw "BUILD BLOCKED: split_tex failed" }
    Copy-Item -LiteralPath "H:\hzm_work\rel1038\paks\zzzzzz_co-op_hzm_mod_assets_tey.pk3" -Destination (Join-Path $srcDir "zzzzzz_co-op_hzm_mod_assets_tey.pk3") -Force
    Write-Host "  split_tex: generator output moved to the assets_tey side pak" -ForegroundColor DarkGray
}
$texGate = "C:\mohaa-coop-dev\docs\tools\check_tex_pak_baseline.py"
if (-not (Test-Path -LiteralPath $texGate -PathType Leaf)) {
    Write-Host "BUILD BLOCKED: $texGate is missing - the tex pak baseline cannot be checked." -ForegroundColor Red
    throw "BUILD BLOCKED: tex pak baseline tool missing"
}
$texArgs = @($texGate)
if ($AllowTexPakChange -or $env:HZM_ALLOW_TEX_PAK_CHANGE -eq '1') { $texArgs += '--allow-change' }
$texEap = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
$global:LASTEXITCODE = 99
$texOut = & python @texArgs 2>&1
$texCode = $LASTEXITCODE
$ErrorActionPreference = $texEap
$texOk = ($texCode -eq 0) -and (@($texOut | Where-Object { "$_" -match '^tex pak baseline: (ok|OVERRIDDEN)\b' }).Count -eq 1)
$texOverridden = @($texOut | Where-Object { "$_" -match '^tex pak baseline: OVERRIDDEN\b' }).Count -gt 0
foreach ($line in $texOut) { if ($texOk -and -not $texOverridden) { Write-Host "  $line" -ForegroundColor DarkGray } elseif ($texOk) { Write-Host "  $line" -ForegroundColor Yellow } else { Write-Host "  $line" -ForegroundColor Red } }
if (-not $texOk) {
    Write-Host "BUILD BLOCKED: the assets_tex pk3 would change and every player would re-download 1.3 GB - nothing was packed or deployed." -ForegroundColor Red
    throw "BUILD BLOCKED: tex pak baseline"
}
# <<< TEX PAK BASELINE GATE

# >>> CFG SIZE GATE [bug-2908]. `exec` inserts a whole file into the engine command buffer, and a file that
# does not fit is DROPPED ENTIRE with one "Cbuf_InsertText overflowed" line that prints before
# qconsole.log opens. autoexec.cfg crossed the old 128 KB buffer in v1.8.8 and every install silently
# lost its binds, one-shots, the What's New card and the Report a Bug webhook for four releases.
# MAX_CMD_BUFFER (qcommon/cmd.c) is now 1 MiB; refuse any cfg past half of it, leaving room for
# whatever else is queued when it is exec'd.
$cfgLimit = 512KB
$bigCfgs = Get-ChildItem -Path $srcDir -Recurse -Filter *.cfg -File | Where-Object { $_.Length -gt $cfgLimit }
if ($bigCfgs) {
    foreach ($c in $bigCfgs) { Write-Host "  $($c.FullName): $($c.Length) bytes (limit $cfgLimit)" -ForegroundColor Red }
    Write-Host "BUILD BLOCKED: a cfg is too big for the engine command buffer - exec would drop it whole." -ForegroundColor Red
    throw "BUILD BLOCKED: cfg size"
}
# <<< CFG SIZE GATE

# >>> GFX PAIRING GATE [2026-09-25, gl2 MSAA/shadow plan section 3.5]. The anti-aliasing menu row and the gl2 renderer
# ship as a PAIR: an advanced_graphics.urc that links r_msaa needs a renderer_opengl2.dll built with the flip defaults
# (ASCII marker HZM_GFX_DEFAULTS=flip), and a flip DLL needs that urc - either one alone gives a menu row that sets
# nothing, or an Auto default with no menu to turn it off. A DLL with no marker is legacy. Refused here, before
# anything is packed or deployed to the live install; publish_release.ps1 runs the same pairing on what it stages.
$gfxUrc    = Join-Path $srcDir "ui\advanced_graphics.urc"
$gfxDll    = "C:\mohaa-coop-dev\openmohaa-hzm\.cmake\code\renderercommon\renderergl2\Release\renderer_opengl2.dll"
$gfxLatin1 = [System.Text.Encoding]::GetEncoding(28591)
$gfxUrcMsaa = (Test-Path -LiteralPath $gfxUrc) -and ([System.IO.File]::ReadAllText($gfxUrc, $gfxLatin1) -match '\br_msaa\b')
$gfxDllFlip = (Test-Path -LiteralPath $gfxDll) -and $gfxLatin1.GetString([System.IO.File]::ReadAllBytes($gfxDll)).Contains('HZM_GFX_DEFAULTS=flip')
if ($gfxUrcMsaa -ne $gfxDllFlip) {
    Write-Host "BUILD BLOCKED: advanced_graphics.urc links r_msaa=$gfxUrcMsaa but renderer_opengl2.dll flip=$gfxDllFlip - the anti-aliasing menu and the renderer must ship together." -ForegroundColor Red
    throw "BUILD BLOCKED: gfx menu/renderer pairing"
}
# <<< GFX PAIRING GATE

# >>> VCL TEST-DLL GUARD [2026-09-28, volumetric clouds plan 2.1]. Builds from the isolated openmohaa-hzm-vcl tree carry
# the ASCII marker HZM_VCL=test and are run ONLY as renderer_opengl2vcl.dll. Such a build must never be deployed under
# the fixed name renderer_opengl2.dll (it would reach the live install). The P4 flip commit removes the marker.
if ((Test-Path -LiteralPath $gfxDll) -and $gfxLatin1.GetString([System.IO.File]::ReadAllBytes($gfxDll)).Contains('HZM_VCL=test')) {
    Write-Host "BUILD BLOCKED: $gfxDll carries HZM_VCL=test - a volumetric-clouds test build under the fixed renderer name." -ForegroundColor Red
    throw "BUILD BLOCKED: vcl test renderer"
}
# <<< VCL TEST-DLL GUARD

$deployDir  = "G:\GOG\Medal of Honor - Allied Assault War Chest\maintt"
$appDataDir = "$env:APPDATA\openmohaa\maintt"
$gogRoot    = "G:\GOG\Medal of Honor - Allied Assault War Chest"
$cfgSrc     = Join-Path $srcDir "autoexec.cfg"
$cacheDir   = "C:\mohaa-coop-dev\build_out"   # last-built pk3 per bucket + input digest

# Packing must be DETERMINISTIC (bug-237): auto-update asset reuse compares pk3 sha256
# against the released manifest, so an unchanged bucket must produce the identical file.
# Rules: sorted entries, entry mtime = source file mtime (never "now"), git files excluded,
# and a digest cache that skips repacking entirely when a bucket's inputs are unchanged.
$packerVersion = "packer-v2-mtime-sorted-gitless"

# --- 3-way pk3 split (auto-update research, _research/auto_update.md section 5) ---
# Load order preserved: assets_snd < assets_tex < code (ASCII), all in the monolith's old
# alphabetical slot between zzzzzz-HRRTM_* and zzzzzz_hd_*. Code overrides assets.
$oldMonolith = "zzzzzz_co-op_hzm_mod_mohaa.pk3"
$paks = @(
    @{ Name = "zzzzzz_co-op_hzm_mod_assets_snd.pk3"; Dirs = @("sound") },
    @{ Name = "zzzzzz_co-op_hzm_mod_assets_tex.pk3"; Dirs = @("textures","models","gfx","env") },
    @{ Name = "zzzzzz_co-op_hzm_mod_code.pk3";       Dirs = @() }   # everything else (catch-all)
)
$assetDirs = @("sound","textures","models","gfx","env")
# [2026-08-31] _terrain_pack joins the never-ship list. It is the STAGING dir for the CC0 terrain
# replacements, and it was adding 37.6 MB to the code pk3 under the path prefix "_terrain_pack/",
# which the engine never looks at - the real textures ship separately in zzzzzzzzz_coop_terrain.pk3,
# copied verbatim further down. Every byte of it was unreachable dead weight pushed to each client.
$excludeTop = @("_notes", "_research", "_terrain_pack")   # dev notes, research, terrain staging: never ship
$excludeNames = @(".gitignore", ".gitattributes", "README.md")   # repo housekeeping never ships

# HZM coop [user 2026-08-24] NEVER SHIP THE PRE-UPSCALE BACKUPS.
# 1,252 files / 200 MiB on disk / ~87 MiB inside zzzzzz_co-op_hzm_mod_assets_tex.pk3 were packed and
# pushed to every client on connect, for art the engine can NEVER load - ".pre_upscale_nobuild" is
# not an extension R_LoadImage ever probes (it tries .dds, .jpg, .tga and stops).
# The filenames literally end in "nobuild", so the intent to exclude them was DOCUMENTED IN THE NAME
# and never implemented anywhere. A convention nothing enforces is not a rule.

function Get-TopDir($relPath) {
    $i = $relPath.IndexOf('/')
    if ($i -lt 0) { return "" }
    return $relPath.Substring(0, $i)
}

# NEVER deploy under a running game: the engine memory-maps the pk3s at launch, and
# overwriting them mid-session makes it read garbage at stale offsets (bug-241: phantom
# 'label does not exist' errors and a watchdog server crash mid-playtest).
# bug-2943: match RENAMED copies too (openmohaa_gfxtest.exe raced the 18:42 deploy on 2026-09-25, read a
# half-written code pk3 and drew every menu label as a black box), and dedicated servers (soak/test servers
# read the same GOG pk3s - bug-241's watchdog crash). Stop them first; nothing here is safe to overwrite under them.
$gameProcs = Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'openmohaa*.exe' -or $_.Name -like 'omohaaded*.exe' }
if ($gameProcs) {
    $list = ($gameProcs | ForEach-Object { "$($_.Name) (pid $($_.ProcessId))" }) -join ', '
    Write-Host "ABORTED: game/server running - close it before deploying: $list" -ForegroundColor Red
    exit 1
}

Write-Host "Packing $srcDir (3-way split, deterministic)..."
if (-not (Test-Path $cacheDir)) { New-Item -ItemType Directory -Path $cacheDir -Force | Out-Null }
$allFiles = Get-ChildItem -Path $srcDir -Recurse -File | Where-Object {
    $_.Extension -ne '.bak' -and $_.Extension -ne '.pk3' -and
    $_.Extension -ne '.mp4' -and   # [bug-2570] source videos for the menu themes: the engine cannot play mp4, and the
                                   # four at the mod root would have added ~70 MB to the code pk3 for nothing
    $_.FullName -notmatch '\\\.git(\\|$)' -and
    $excludeNames -notcontains $_.Name -and
    $_.Name -notlike '*.pre_upscale_nobuild'
}

# bucket files
$buckets = @{}
foreach ($p in $paks) { $buckets[$p.Name] = New-Object System.Collections.ArrayList }
foreach ($file in $allFiles) {
    $rel = $file.FullName.Substring($srcDir.Length + 1).Replace('\', '/')
    $top = Get-TopDir $rel
    if ($excludeTop -contains $top) { continue }
    if ($top -eq "sound") { [void]$buckets[$paks[0].Name].Add(@($rel, $file)) }
    elseif ($assetDirs -contains $top) { [void]$buckets[$paks[1].Name].Add(@($rel, $file)) }
    else { [void]$buckets[$paks[2].Name].Add(@($rel, $file)) }
}

$sha = [System.Security.Cryptography.SHA256]::Create()
foreach ($p in $paks) {
    $list = @($buckets[$p.Name] | Sort-Object { $_[0] })
    # input digest: relpath|size|mtime of every member (this is exactly what the zip stores,
    # so digest-equal implies byte-equal output)
    $lines = @($packerVersion) + @($list | ForEach-Object { "{0}|{1}|{2}" -f $_[0], $_[1].Length, $_[1].LastWriteTimeUtc.Ticks })
    $digest = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes(($lines -join "`n")))).Replace("-", "").ToLower()

    $outPath   = Join-Path $srcDir $p.Name
    $cachePk3  = Join-Path $cacheDir $p.Name
    $cacheSig  = Join-Path $cacheDir ($p.Name + ".inputs")
    $cachedSig = if (Test-Path $cacheSig) { (Get-Content $cacheSig -Raw).Trim() } else { "" }

    if ($cachedSig -eq $digest -and (Test-Path $cachePk3)) {
        Copy-Item $cachePk3 $outPath -Force
        $sizeMB = [math]::Round((Get-Item $outPath).Length / 1MB, 2)
        Write-Host ("  Cache hit  {0} files -> {1} ({2} MB, unchanged)" -f $list.Count, $p.Name, $sizeMB)
        continue
    }

    $stream  = [System.IO.File]::Open($outPath, [System.IO.FileMode]::Create)
    $archive = New-Object System.IO.Compression.ZipArchive($stream, [System.IO.Compression.ZipArchiveMode]::Create)
    foreach ($pair in $list) {
        $entry = $archive.CreateEntry($pair[0], [System.IO.Compression.CompressionLevel]::Optimal)
        $entry.LastWriteTime = [DateTimeOffset]$pair[1].LastWriteTime   # source mtime, not build time
        $es = $entry.Open()
        $fs = [System.IO.File]::OpenRead($pair[1].FullName)
        $fs.CopyTo($es)
        $fs.Dispose()
        $es.Dispose()
    }
    $archive.Dispose()
    $stream.Dispose()
    Copy-Item $outPath $cachePk3 -Force
    Set-Content -Path $cacheSig -Value $digest -Encoding ascii
    $sizeMB = [math]::Round((Get-Item $outPath).Length / 1MB, 2)
    Write-Host ("  Packed {0} files -> {1} ({2} MB)" -f $list.Count, $p.Name, $sizeMB)
}
$sha.Dispose()

# [v1.10.68] BRING-YOUR-OWN-DISC GUARD: nothing converted from (or copied off) a Frontline / European Assault disc may
# be packed or deployed - those missions exist only on a PC that converted its own disc (docs/tools/byo_guard.py).
python "C:\mohaa-coop-dev\docs\tools\byo_guard.py" $srcDir
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD BLOCKED by the bring-your-own-disc guard" -ForegroundColor Red; exit 1 }

# --- Deploy pk3s to both targets; retire the old monolith ---
foreach ($destDir in @($deployDir, $appDataDir)) {
    foreach ($p in $paks) {
        Copy-Item -Path (Join-Path $srcDir $p.Name) -Destination (Join-Path $destDir $p.Name) -Force
    }
    $mono = Join-Path $destDir $oldMonolith
    if (Test-Path $mono) {
        Remove-Item $mono -Force -Confirm:$false
        Write-Host "  Retired old monolith -> $mono"
    }
    # [2026-08-28] The CC0 terrain replacement pak. Built out-of-band by
    # docs/tools/build_terrain_pack.py (it downloads from ambientCG), so it is copied rather than
    # repacked here. THE NAME IS LOAD-BEARING: paks sort alphabetically and the LAST one wins, and the
    # HD packs reach zzzzzzzz_hd_seamfix (eight z). Nine beats it. Rename this below that and the
    # AI-upscaled ground silently wins again with no error anywhere.
    $terrainPak = Join-Path $srcDir 'zzzzzzzzz_coop_terrain.pk3'
    if (Test-Path $terrainPak) {
        Copy-Item -Path $terrainPak -Destination (Join-Path $destDir 'zzzzzzzzz_coop_terrain.pk3') -Force
        Write-Host "  Deployed terrain pak -> $destDir"
    }
    # [2026-09-26] Tile-wrap seam repair pak (bug-2984), built out-of-band by docs/tools/gen_tilefix_pak.py, so it is
    # copied rather than repacked. THE NAME IS LOAD-BEARING: '_a_' sorts it after hdmem/override (7 z), fxfix (8 z) and
    # the terrain pak (9 z), whose seamed copies it replaces, and BEFORE _m3l1a/_shadowfix/_skies (it never overrides them).
    $tilefixPak = Join-Path $srcDir 'zzzzzzzzzz_coop_hd_a_tilefix.pk3'
    if (Test-Path $tilefixPak) {
        Copy-Item -Path $tilefixPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_hd_a_tilefix.pk3') -Force
        Write-Host "  Deployed tile-wrap fix pak -> $destDir"
    }
    # [2026-09-08] The m3l1a 4x upscale pak. Built out-of-band by docs/tools/upscale_m3l1a.py, so it
    # is copied rather than repacked (build.ps1:146 already excludes .pk3 from the pack sweep).
    # THE NAME IS LOAD-BEARING, AND IT NEEDS TEN z. 40 of its 145 textures are currently won by
    # zzzzzzz_dds_hdmem / zzzzzzz_dds_override (seven z), zzzzzzzz_hd_seamfix (eight) or
    # zzzzzzzzz_coop_terrain (nine) - the terrain pak above. Anything at nine or below loses to one
    # of those and the upscale is silently invisible, which is the exact failure the 2026-08 audit
    # found 21 live instances of. Ten beats every one of them.
    $hdPak = Join-Path $srcDir 'zzzzzzzzzz_coop_hd_m3l1a.pk3'
    if (Test-Path $hdPak) {
        Copy-Item -Path $hdPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_hd_m3l1a.pk3') -Force
        Write-Host "  Deployed m3l1a HD pak -> $destDir"
    }
    # [2026-09-08] The DDS-shadowing fix pak, built out-of-band by docs/tools/fix_dds_shadowing.py.
    # Contains NO new art: 57 HD textures that are already installed on this machine but never load,
    # because .dds is probed before .jpg/.tga so a stock small .dds beats a large HD .jpg. Re-encoded
    # as DXT .dds and shipped here, where nothing out-sorts it. Ten z, and it sorts after the m3l1a
    # pak ('s' > 'm'), which is intended - they do not overlap, and where they would, this is newer.
    $shadowPak = Join-Path $srcDir 'zzzzzzzzzz_coop_hd_shadowfix.pk3'
    if (Test-Path $shadowPak) {
        Copy-Item -Path $shadowPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_hd_shadowfix.pk3') -Force
        Write-Host "  Deployed shadow-fix pak -> $destDir"
    }
    # [2026-11-15, bug-11243/11244] Stock-HD pak for the own-disc missions (Sealed Orders, Their Dying Breath), built
    # out-of-band by docs/tools/upscale_discstock.py on the m3l1a recipe (our ESRGAN 4x of the winning stock file, DXT
    # .dds full mips) and copied like it. Ten z so its .dds out-sort dds_hdmem/dds_override/hd_fx; its sprite shaders
    # (scripts/zz_hd_discstock.shader) re-scale every upscaled sprite AND the oversized zzzzzz_hd_fx sprites back to
    # stock size. Add any rename to publish_release.ps1 in the same commit.
    $discPak = Join-Path $srcDir 'zzzzzzzzzz_coop_hd_discstock.pk3'
    if (Test-Path $discPak) {
        Copy-Item -Path $discPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_hd_discstock.pk3') -Force
        Write-Host "  Deployed disc-mission stock HD pak -> $destDir"
    }
    # [v1.10.107] HD paratroopers (US/UK para coats + pants at 2048, coat gore variants, air_helm 2048 POT), built out of band
    # by docs/tools/hd_paras/pack.py (mod branch paras107). Not in git, like the other ten-z paks. Listed in publish_release.ps1.
    $parasPak = Join-Path $srcDir 'zzzzzzzzzz_coop_hd_paras.pk3'
    if (Test-Path $parasPak) {
        Copy-Item -Path $parasPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_hd_paras.pk3') -Force
        Write-Host "  Deployed HD paratroopers pak -> $destDir"
    }
    # [2026-09-25] The HD sky pak, built out-of-band by docs/tools/gen_sky_hd.py (Real-ESRGAN, cached), so it is
    # copied rather than repacked. Its members are NEW names (env/hzmhd/<box>_<suf>.tga) that only the gl2
    # r_skyHD hook asks for, so pak order cannot hide or override them; the ten z just keep it beside its
    # siblings. gl1 and an older renderer_opengl2.dll never request these names - inert without the hook.
    # `gen_sky_hd.py check` re-validates the shipped members against the pinned sources and every gate.
    $skyPak = Join-Path $srcDir 'zzzzzzzzzz_coop_hd_skies.pk3'
    if (Test-Path $skyPak) {
        Copy-Item -Path $skyPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_hd_skies.pk3') -Force
        Write-Host "  Deployed HD sky pak -> $destDir"
    }
    # [2026-09-28, bug-3224] Foliage-shadow lightmap patches (docs/proposals/foliage_shadows_2026-09-28, tools/
    # batch_foliage_lm.py), built out-of-band, so it is copied rather than repacked. Its members are NEW names
    # (maps/<map>.hzmlm) that only a renderer with the HZM_ApplyLightmapPatch hook reads (r_hzmFoliageShadows, default 1),
    # keyed on an exact lightmap-lump length + FNV-1a, so pak order cannot hide or override them; an older renderer
    # never asks for them. Listed in publish_release.ps1's staging in the same change.
    $foliagePak = Join-Path $srcDir 'zzzzzzzzzz_coop_foliage_lm.pk3'
    if (Test-Path $foliagePak) {
        Copy-Item -Path $foliagePak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_foliage_lm.pk3') -Force
        Write-Host "  Deployed foliage-shadow pak -> $destDir"
    }
    # [2026-09-28, bug-3251] Loading-art pool images (7 x 2048x1024 jpg, textures/mohmenu/hzmload/). NOT in the mod
    # tree: under textures/ they would land in zzzzzz_co-op_hzm_mod_assets_tex.pk3 and the per-pak sha256 reuse would
    # make every player re-download that ~1.3 GB pak for 3.3 MB of art. Built by docs/tools/gen_loadart_pak.py from
    # docs/tools/assets/loadart; NEW names only the hzmLoadArt_* shaders (code pak) ask for, so order cannot hide them.
    # Listed in publish_release.ps1's staging in the same change.
    $loadartPak = Join-Path $srcDir 'zzzzzzzzzz_coop_loadart.pk3'
    if (Test-Path $loadartPak) {
        Copy-Item -Path $loadartPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_loadart.pk3') -Force
        Write-Host "  Deployed loading-art pak -> $destDir"
    }
    # [mission tile art, bug-3274] Coop mission-select tile art (textures/mohmenu/hzmtile/, 512 jpg). Out of the mod
    # tree for the same reason as the loading art (bug-3251). Listed in publish_release.ps1 in the same change.
    $tileartPak = Join-Path $srcDir 'zzzzzzzzzz_coop_tileart.pk3'
    if (Test-Path $tileartPak) {
        Copy-Item -Path $tileartPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_tileart.pk3') -Force
        Write-Host "  Deployed tile-art pak -> $destDir"
    }
    # [the Bench 2026-12-23] the co-op Armory's drawn art (textures/mohmenu/bench/), out of the mod tree for the same reason as the
    # loading art (bug-3251). Listed in publish_release.ps1 in the same change.
    $benchPak = Join-Path $srcDir 'zzzzzzzzzz_coop_bench.pk3'
    if (Test-Path $benchPak) {
        Copy-Item -Path $benchPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_bench.pk3') -Force
        Write-Host "  Deployed Armory art pak -> $destDir"
    }
    # [srecord 2026-12-28] the Service Record's drawn art (textures/mohmenu/srec/, docs/tools/gen_service_record.py), git-ignored for the
    # same reason. Listed in publish_release.ps1 in the same change.
    $recordPak = Join-Path $srcDir 'zzzzzzzzzz_coop_record.pk3'
    if (Test-Path $recordPak) {
        Copy-Item -Path $recordPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_record.pk3') -Force
        Write-Host "  Deployed Service Record art pak -> $destDir"
    }
    # [2026-09-28, bug-3251] Overrides pak (docs/tools/gen_fixes_pak.py): the post-release fix of an asset-bucket file
    # (today models/human/new_generic_human.tik, bug-3196). THE NAME IS LOAD-BEARING: ten z sorts it after
    # zzzzzz_co-op_hzm_mod_assets_tex.pk3, whose released copy it must override (last-sorted pak wins,
    # qcommon/files.cpp FS_AddGameDirectory2). Listed in publish_release.ps1's staging in the same change.
    $fixesPak = Join-Path $srcDir 'zzzzzzzzzz_coop_fixes.pk3'
    if (Test-Path $fixesPak) {
        Copy-Item -Path $fixesPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_fixes.pk3') -Force
        Write-Host "  Deployed overrides pak -> $destDir"
    }
    # [2026-09-29, m3l2 ground] m3l2's courtyard / barnyard / road ground (docs/proposals/m3l2_ground_2026-09-29,
    # built by its tools/gen_m3l2ground_pak.py). Ships maps/m3l2.bsp with a patched SHADER lump only (road faces ->
    # textures/hzm_m3l2/road, courtyard faces -> farmyard, late-barn barnyard faces -> farmyard_b) plus those NEW-name textures and
    # scripts/hzm_m3l2_ground.shader. The only other m3l2.bsp is retail main/Pak5.pk3, so any maintt pak wins. The BSP
    # header checksum field is untouched (CM_Checksum returns it as-is), so an unpatched client still joins and just sees
    # the old ground. Listed in publish_release.ps1's staging.
    $m3l2GroundPak = Join-Path $srcDir 'zzzzzzzzzz_coop_m3l2ground.pk3'
    if (Test-Path $m3l2GroundPak) {
        Copy-Item -Path $m3l2GroundPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_m3l2ground.pk3') -Force
        Write-Host "  Deployed m3l2 ground pak -> $destDir"
    }
    # [2026-12-06, t1l1 drop ground] Spearhead night drop: HD ground under the parachute (docs/tools/gen_groundportal_hd.py).
    # 16 upscaled skybox-diorama tiles + the gPortal_1..17 shader override, in ONE pak so the override never ships without
    # its art (no pak = the retail look). Out of band so the assets_tex pk3 keeps its sha256. Staged by publish_release.ps1.
    $groundPortalPak = Join-Path $srcDir 'zzzzzzzzzz_coop_groundportal.pk3'
    if (Test-Path $groundPortalPak) {
        Copy-Item -Path $groundPortalPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_groundportal.pk3') -Force
        Write-Host "  Deployed t1l1 drop-ground pak -> $destDir"
    }
    # [2026-12-07, sh_drop] t1l1 night drop, out of band like the ground pak above (each copied only if built):
    #  - zzzzzzzzzz_coop_t1l1ring.pk3 (docs/tools/gen_t1l1_ring.py): the 3D countryside ring of sky-room script_models with
    #    stock 3D tree meshes; maps/t1l1.scr (code pak) spawns coop_t1l1Ring1..34 from it. Client art only.
    #  - zzzzzzzzzz_coop_t1l1trees.pk3 (docs/tools/gen_t1l1_trees.py): maps/t1l1_sml.bsp with the card pines hidden (draw
    #    faces only; brushes, collision and sight untouched) and stock 3D tree static models in their place. The BSP header
    #    checksum field is untouched (CM_Checksum returns it as-is), so client and server never disagree with or without
    #    the pak - same scheme as the m3l2 ground pak.
    #  - [sh_drop r24] zzzzzzzzzz_coop_t1l1sky2.pk3 (docs/tools/build_t1l1_sky2.py): the air war seen from the ground (sky room 2).
    #  - [sh_drop r24] zzzzzzzzzz_coop_t1l1drop.pk3 (docs/tools/build_t1l1_drop.py): the drop's fx tikis + coop_c47_dive.wav,
    #    out of models/ and sound/ so the tex / snd paks keep their sha256. The code pak's drop scripts NEED it: ship together.
    #  - [v1.10.112] zzzzzzzzzz_coop_t1l2edge.pk3 (mod _research/t1l2edge/gen_t1l2_edge.py): t1l2's road edge and solid convoy vehicles.
    #    The code pak's t1l2 scripts NEED it (the convoy cannot pass the south wire without it): ship together.
    #  - [v1.10.114] zzzzzzzzzzzzzzz_coop_radiokey.pk3 (docs/tools/gen_radiokey_pak.py): the SETUP key on the 3D Gameplay radio; goes
    #    when hzm_menus3d is next rebuilt with the key. The key runs ui/setup/open.cfg of the code pak: ship together.
    foreach ($t1Pak in @('zzzzzzzzzz_coop_t1l1ring.pk3', 'zzzzzzzzzz_coop_t1l1trees.pk3', 'zzzzzzzzzz_coop_t1l1sky2.pk3', 'zzzzzzzzzz_coop_t1l1drop.pk3', 'zzzzzzzzzz_coop_t1l2edge.pk3', 'zzzzzzzzzz_coop_smallfix.pk3', 'zzzzzzzzzzzzzzz_coop_radiokey.pk3')) {
        $t1Path = Join-Path $srcDir $t1Pak
        if (Test-Path $t1Path) {
            Copy-Item -Path $t1Path -Destination (Join-Path $destDir $t1Pak) -Force
            Write-Host "  Deployed $t1Pak -> $destDir"
        }
    }
    # [2026-10-05, weapon HD] Weapon HD texture paks (docs/tools/weapon_hd/gen_weapon_hd_pak.py): low-res class, HD class,
    # skin variants, finishes, per-instance wear. Out of band so the assets_tex pk3 keeps its sha256. Listed in
    # publish_release.ps1's staging. Each is optional - only the ones built are copied.
    foreach ($wpnPakName in @('zzzzzzzzzz_coop_hd_wpn_1low.pk3', 'zzzzzzzzzz_coop_hd_wpn_2hd.pk3', 'zzzzzzzzzz_coop_hd_wpn_3var.pk3',
                              'zzzzzzzzzz_coop_hd_wpn_4fin.pk3', 'zzzzzzzzzz_coop_hd_wpn_5wear.pk3')) {
        $wpnPak = Join-Path $srcDir $wpnPakName
        if (Test-Path $wpnPak) {
            Copy-Item -Path $wpnPak -Destination (Join-Path $destDir $wpnPakName) -Force
            Write-Host "  Deployed $wpnPakName -> $destDir"
        }
    }
    # [2026-10-13, v1.10.22, bug-3462] Modern scope view assets (docs/tools/gen_scope_reticles.py): reticles, aperture and
    # eyebox masks, scripts/coop_scope.shader. Out of band so the assets_tex pk3 keeps its sha256. cgame probes for it
    # (cg_hzmscope.c CG_HzmScopeOn): without the pak the scope view is the retail one, whole. Listed in
    # publish_release.ps1's staging in the same change.
    $scopesPak = Join-Path $srcDir 'zzzzzzzzzz_coop_scopes.pk3'
    if (Test-Path $scopesPak) {
        Copy-Item -Path $scopesPak -Destination (Join-Path $destDir 'zzzzzzzzzz_coop_scopes.pk3') -Force
        Write-Host "  Deployed scopes pak -> $destDir"
    }
    # [v1.10.37] out-of-band paks assembled in the test copies (fixes2 = bolts/shells/grips superset of the fixes pak,
    # fx = fire/explosion flipbooks, music = Frontline music, stress = stress reloads, late = merged weapon tiks,
    # hzm_menus3d = the 3D OPTIONS attic). Copied verbatim; listed in publish_release.ps1's staging in the same change.
    # [v1.10.68] + coop_finishes_hd = the finishes2 set (variant tiks, coats, masks, tiles, shaders; docs/tools/finishes2.py).
    foreach ($xp in @('zzzzzz_co-op_hzm_mod_assets_tey.pk3', 'zzzzzzzzzz_coop_maps.pk3', 'zzzzzzzzzzzzz_coop_snd.pk3', 'zzzzzzzzzzzzzzz_coop_scopeglass.pk3', 'zzzzzzzzzzzz_coop_fixes2.pk3', 'zzzzzzzzzzzzz_coop_fx.pk3', 'zzzzzzzzzzzzzzzzz_coop_burn.pk3', 'zzzzzzzzzzzzz_coop_music.pk3', 'zzzzzzzzzzzzz_coop_stings.pk3',
                      'zzzzzzzzzzzzz_coop_stress.pk3', 'zzzzzzzzzzzzzz_coop_late.pk3', 'zzzzzzzzzzzzzz_hzm_menus3d.pk3', 'zzzzzzzzzz_coop_mapclips.pk3', 'zzzzzzzzzz_coop_finishes_hd.pk3', 'zzzzzzzzzzzzzzzz_coop_wpnfix.pk3')) {
        $xpPath = Join-Path $srcDir $xp
        if (Test-Path $xpPath) {
            Copy-Item -Path $xpPath -Destination (Join-Path $destDir $xp) -Force
            Write-Host "  Deployed $xp -> $destDir"
        }
    }
    Write-Host "  Deployed 3 pk3s -> $destDir"
}

# --- Deploy cfgs. THREE targets: the live launch profile uses fs_homepath G:\mohaa-gl2\home, and a
#     homepath cfg SHADOWS the basepath copy - stale cfgs there silently ate deployed changes (bug-1633). ---
$gl2HomeDir = "G:\mohaa-gl2\home\maintt"
# [2026-11-24] the burning add-on hand-placed in the live home ahead of a full deploy (user: "just go ahead and add the
# enemy burning feature"): its script pak SHADOWS the code pk3's copies of main/aihandler/officer/pain/... (homepath
# wins), so every real deploy removes it - the code pk3 and the burn pk3 deployed here carry the same feature.
foreach ($ov in @("zzzzzzzzzzzzzzzzz_coop_burn_scripts.pk3", "zzzzzzzzzzzzzzzzz_coop_burn.pk3",
                  "zzzzzzzzzzzzzzzzz_coop_journal.pk3")) {   # + the FL journal hold-Use add-on (same day)
    $ovp = Join-Path $gl2HomeDir $ov
    if (Test-Path $ovp) { Remove-Item -LiteralPath $ovp -Force; Write-Host "  Removed hand-placed $ov from $gl2HomeDir" }
}
$cfgTargets = @($deployDir, $appDataDir)
if (Test-Path $gl2HomeDir) { $cfgTargets += $gl2HomeDir }
foreach ($destDir in $cfgTargets) {
    Copy-Item -Path $cfgSrc -Destination (Join-Path $destDir "autoexec.cfg") -Force
}
Write-Host "  Deployed autoexec.cfg -> $($cfgTargets.Count) targets"

# --- Deploy coop_defaults.cfg LOOSE (the engine execs it before the saved config so option changes
#     persist; deployed loose like autoexec to guarantee it's found at Com_Init, not just in the pk3) ---
$defSrc = Join-Path $srcDir "coop_defaults.cfg"
if (Test-Path $defSrc) {
    foreach ($destDir in $cfgTargets) {
        Copy-Item -Path $defSrc -Destination (Join-Path $destDir "coop_defaults.cfg") -Force
    }
    Write-Host "  Deployed coop_defaults.cfg -> $($cfgTargets.Count) targets"
}

# --- Deploy engine DLLs. TWO roots (bug-1634): the LIVE install the user launches is
#     G:\mohaa-gl2\openmohaa.exe, which loads game.dll/cgame.dll/renderer from G:\mohaa-gl2\.
#     The GOG root is kept in sync for release-packaging parity, but deploying ONLY there
#     meant a full day of engine builds (auto-cover included) never actually loaded. ---
$gl2Root = "G:\mohaa-gl2"
$binRoots = @($gogRoot)
if (Test-Path (Join-Path $gl2Root "openmohaa.exe")) { $binRoots += $gl2Root }

$binaries = @(
    # [user 2026-08-13, bug-1798] The CLIENT executable. Same gap as bug-1796 (gl2) and bug-1634 (GOG
    # root only): omohaaded.exe was deployed but openmohaa.exe never was, so any change in code/client
    # - the sound system, the UI bridge, input - built cleanly and then simply did not reach the game
    # the player launches. publish_release.ps1 stages it FROM the GOG root, so nothing downstream
    # noticed either. Deployed with the rest now.
    @{ Name = "openmohaa.exe";        Src = "C:\mohaa-coop-dev\openmohaa-hzm\.cmake\Release\openmohaa.exe" },
    @{ Name = "cgame.dll";            Src = "C:\mohaa-coop-dev\openmohaa-hzm\.cmake\code\client\cgame\Release\cgame.dll" },
    @{ Name = "game.dll";             Src = "C:\mohaa-coop-dev\openmohaa-hzm\.cmake\code\server\fgame\Release\game.dll" },
    @{ Name = "game.pdb";             Src = "C:\mohaa-coop-dev\openmohaa-hzm\.cmake\code\server\fgame\Release\game.pdb" },
    @{ Name = "renderer_opengl1.dll"; Src = "C:\mohaa-coop-dev\openmohaa-hzm\.cmake\code\renderercommon\renderergl1\Release\renderer_opengl1.dll" },
    # [user 2026-08-13, bug-1796] THE GL2 RENDERER WAS NEVER DEPLOYED. Only gl1 was listed here, but
    # the live install runs gl2 (cl_renderer "opengl2", and G:\mohaa-gl2\PLAY-GL2.bat force-sets it),
    # so every renderer-side engine change silently failed to reach the running game - the same shape
    # as bug-1634, where deploying to the GOG root alone never reached the live install. Both renderers
    # ship now, so a renderer fix lands whichever one the player is on.
    @{ Name = "renderer_opengl2.dll"; Src = "C:\mohaa-coop-dev\openmohaa-hzm\.cmake\code\renderercommon\renderergl2\Release\renderer_opengl2.dll" },
    # [user 2026-08-10] The DEDICATED server binary. It was never deployed here, so every engine
    # build silently left omohaaded.exe stale - and it is what a self-hosting player runs. It also
    # carries two fixes without which a dedicated server does not work AT ALL: bug-1664 (the command
    # buffer never ran, so it booted to silence and loaded no map) and bug-1667 (the Windows timer
    # was never raised, pinning the "slow server" icon on). publish_release.ps1 ships it too.
    @{ Name = "omohaaded.exe";        Src = "C:\mohaa-coop-dev\openmohaa-hzm\.cmake\Release\omohaaded.exe" },
    # [user 2026-11-11] THE DISC CONVERTER WAS NEVER DEPLOYED HERE. Players get byo_convert.ps1 + hzmconv.zip from the
    # updater; the dev install has no updater, so its converted disc missions stayed on the conversion that first wrote
    # them (the user played a first-day Sealed Orders). With these beside the exe the game's own start-up check
    # (CL_ByoReconvertStart) re-converts them whenever the converter's version moves, exactly as for a player.
    @{ Name = "byo_convert.ps1";      Src = "C:\mohaa-coop-dev\installer\byo_convert.ps1" },
    @{ Name = "hzmconv.zip";          Src = "H:\hzm_work\frontline_tools\hzmconv_release\hzmconv.zip" }
)
foreach ($bin in $binaries) {
    if (-not (Test-Path $bin.Src)) { continue }
    foreach ($root in $binRoots) {
        try {
            Copy-Item -Path $bin.Src -Destination (Join-Path $root $bin.Name) -Force -ErrorAction Stop
            Write-Host "  Deployed $($bin.Name) -> $root"
        } catch {
            Write-Host "  WARNING: could not deploy $($bin.Name) to $root (game running?)"
        }
    }
}

# [user 2026-08-14] CHALLENGE REACHABILITY. A challenge that can never complete is
# indistinguishable from one nobody has finished yet, which is how 32 unearnable challenges
# reached players and sat there until somebody audited all 344 by hand. Run the check on every
# build so the count is in front of you, and a new one is noticed the day it is introduced
# rather than months later. --warn deliberately: there is a known backlog of unwired stats, and
# failing the build on it would just train everyone to ignore the failure.
$chk = "C:\mohaa-coop-dev\docs\tools\check_challenges.py"
if (Test-Path $chk) {
    $out = & python $chk --warn 2>&1
    # [2026-08-23] Surface the NO-OP REWARD header too. The filter used to show only the counts,
    # so a validator finding printed "3 challenge(s) cannot be completed as shipped" with no hint
    # of WHICH or WHY - a warning nobody can act on is a warning nobody reads.
    $summary = $out | Select-String -Pattern "^challenges:|cannot be completed|^OK - every|^NO-OP REWARD|^DEAD -|^SHORT -|^MISSING -"
    foreach ($line in $summary) { Write-Host "  $line" -ForegroundColor DarkGray }
    # [bug-13686] DEAD (a stat nothing ever writes) reads 0 since v1.10.111, so a new one fails the build (this check runs after the copy). SHORT stays advisory.
    if ($out | Select-String -Pattern "^DEAD -") {
        $out | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
        Write-Host "BUILD FAILED (files are already copied) by check_challenges: a challenge whose stat is never written (list above)" -ForegroundColor Red; exit 1
    }
} else {
    Write-Host "  WARNING: $chk is missing - challenge reachability was NOT checked" -ForegroundColor Yellow
}

# bug-1803: the skeletor channel name table is a process-global static that is NEVER reset between
# maps, so its ceiling has to cover every model the whole game can load, not one session's worth.
# Overflow strands the player on a loading screen of an innocent map late in a long session - the
# most expensive possible symptom to diagnose. Re-measure the real asset requirement on every
# build (cached on pk3 fingerprint, so it costs nothing unless assets changed) and say so out loud
# while there is still headroom. This is T4's rule: turn the capacity rule into a build-time check
# instead of a comment nobody re-reads after adding a model pack.
$skel = "C:\mohaa-coop-dev\docs\tools\count_skel_channels.py"
if (Test-Path $skel) {
    $out = & python $skel --check 2>&1
    foreach ($line in $out) { Write-Host "  $line" -ForegroundColor DarkGray }
} else {
    Write-Host "  WARNING: $skel is missing - skeletor channel headroom was NOT measured" -ForegroundColor Yellow
}

# [2026-08-14] The README names the exact installer files a new player must download, with pinned
# URLs. It used to say "go to /releases/latest" instead, which quietly became impossible to follow
# the first time a release shipped without an installer (the full package is ~6.8 GB and is only
# published periodically). Nothing failed and nothing warned - the front door was simply broken.
# Five range-GETs on every build is a cheap price for knowing the install instructions still work.
$dl = "C:\mohaa-coop-dev\docs\tools\check_download_links.py"
if (Test-Path $dl) {
    $out = & python $dl 2>&1
    foreach ($line in $out) { Write-Host "  $line" -ForegroundColor DarkGray }
} else {
    Write-Host "  WARNING: $dl is missing - README download links were NOT checked" -ForegroundColor Yellow
}

Write-Host "Done."
# [ISO track 2026-09-13] Explicit, so a caller's $LASTEXITCODE is this script's verdict and never the leftover
# exit code of the last tool above (publish_release.ps1, maptest_watchdog.ps1 and auto_audit_recover.ps1 read it).
exit 0
