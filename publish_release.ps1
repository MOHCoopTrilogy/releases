# Medal of Honor Ultimate Assault - one-command release publisher
# Design: _research/auto_update.md section 6.
# Usage:  .\publish_release.ps1 -Version 1.1.0 [-Notes "..."] [-DryRun]
# Flow: preflight -> build -> stage -> manifest w/ asset reuse -> gh release (draft->publish)
#       -> record manifests/ in this repo.
param(
    [Parameter(Mandatory = $true)][string]$Version,
    [string]$Notes = "",
    # [2026-08-14] PREFER -NotesFile OVER -Notes for anything containing non-ASCII. v1.2.9 published
    # with a BOM and every em-dash mangled to "a-circumflex-euro" in BOTH the GitHub notes and the
    # Discord post. The send paths were innocent: the caller did `Get-Content -Raw` with no
    # -Encoding, and PowerShell 5.1 defaults that to ANSI, so $Notes was ALREADY mojibake in memory
    # and both channels transmitted the corruption faithfully. -NotesFile hands the path straight to
    # `gh --notes-file` with no PowerShell string round-trip, so there is nothing to mis-decode.
    [string]$NotesFile = "",
    [switch]$DryRun,
    [switch]$SkipBuild,
    # [v1.10.102] tree whose docs/tools + hzm-mohaa-coop-mod + openmohaa-hzm describe the SHIPPED code (an int worktree
    # with junctions to the release mod/engine worktrees). Default = this checkout, whose engine may lag the release.
    [string]$CatalogueRoot = "",
    # [v1.10.68] the bring-your-own-disc converter, built by docs/tools/frontline/build_hzmconv.py (our code + LGPL /
    # permissive runtimes, no disc data); installer/byo_convert.ps1 unpacks it beside the exe on first use
    # [bug-13970] no default: the old one pointed at a December 2 package
    [string]$HzmconvZip = "",
    # [bug-13970] folder with the five engine binaries that passed the gates. They used to be taken from the GOG root,
    # which holds whatever was deployed last (at v1.10.113 it still held .112)
    [string]$EngineDir = "",
    # [bug-14285] the build folders the programs of -EngineDir come from (a late single DLL may have its own): their PDBs are archived
    [string[]]$SymbolDirs = @(),
    # [2026-11-24] absence gate override: a non-empty reason publishes past a failing absence gate (printed as a
    # warning). For an emergency hotfix that does not touch the disc missions - never to ship a known absence bug.
    [string]$AbsenceGateOverride = ""
)
$ErrorActionPreference = "Stop"

$repoOwner = "MOHCoopTrilogy"
$repoName  = "releases"
$repoSlug  = "$repoOwner/$repoName"
$tag       = "v$Version"

$dev  = "C:\mohaa-coop-dev"
$gog  = "G:\GOG\Medal of Honor - Allied Assault War Chest"
$bin  = "$dev\openmohaa-hzm\.cmake"
$mod  = "$dev\hzm-mohaa-coop-mod"
$gh   = "$env:LOCALAPPDATA\Programs\GitHub CLI\gh.exe"
if (-not (Test-Path $gh)) { $gh = "C:\Program Files\GitHub CLI\gh.exe" }
if (-not (Test-Path $gh)) { throw "gh CLI not found" }

# --- 1. preflight ---
# [bug-13970] what ships is named by the caller, never taken from a default place
if (-not $HzmconvZip -or -not (Test-Path -LiteralPath $HzmconvZip -PathType Leaf)) { throw "name the converter: -HzmconvZip <hzmconv.zip of this release> (given: '$HzmconvZip')" }
$engineNames = @('omohaaded.exe', 'openmohaa.exe','cgame.dll','game.dll','renderer_opengl1.dll','renderer_opengl2.dll')
if (-not $EngineDir) { throw "name the engine: -EngineDir <folder with the gated $($engineNames -join ', ')>" }
foreach ($n in $engineNames) {
    if (-not (Test-Path -LiteralPath "$EngineDir\$n" -PathType Leaf)) { throw "-EngineDir $EngineDir has no $n" }
    Write-Host ("engine {0} {1}" -f (Get-FileHash -LiteralPath "$EngineDir\$n").Hash.ToLower().Substring(0,12), $n)
}
$eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
& $gh auth status *> $null
if ($LASTEXITCODE -ne 0) { $ErrorActionPreference = $eap; throw "gh not authenticated - run: gh auth login" }
$ErrorActionPreference = $eap
if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw "Version must be SemVer (e.g. 1.1.0)" }
$eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
& $gh release view $tag --repo $repoSlug *> $null
$tagExists = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $eap
if ($tagExists) { throw "release $tag already exists - never overwrite a published tag; bump the version" }

# [2026-11-11] CONVERTER VERSION GATE. A player's converted disc missions are re-converted only when the shipped
# converter's version word differs from the one their missions were written by. A converter change shipped under the
# same HZMCONV_VERSION therefore never reaches anybody who already converted a disc - the user played a first-day
# Sealed Orders for that reason. conv_guard.py compares the converter sources with the last shipped ones
# (docs/tools/frontline/conv_shipped.json) and also refuses an hzmconv.zip older than those sources.
& python "$dev\docs\tools\frontline\conv_guard.py" check $HzmconvZip
if ($LASTEXITCODE -ne 0) { throw "converter version gate failed (see above)" }

# [2026-11-24] ABSENCE GATE (bug-11583 invisible jeep, bug-11569 bullets blocked over railings, bug-11568 stairs only
# crouched, bug-11586 enemies that never spawn). "The mission runs" missed all four. docs/tools/byoaudit/absence_gate.py
# run proves on the paks the CURRENT converter made that every placed entity draws, bullets pass over what you can see
# over, every stair/door is walked standing and every record the original spawns appears in a walk. `check` refuses
# when that stamp is missing, failing, or older than the converter sources (any converter change voids it).
& python "$dev\docs\tools\byoaudit\absence_gate.py" check --staged $mod
if ($LASTEXITCODE -ne 0) {
    if ($AbsenceGateOverride) { Write-Warning "ABSENCE GATE OVERRIDDEN: $AbsenceGateOverride" }
    else { throw "absence gate failed (see above) - run docs\tools\byoaudit\absence_gate.py run; fix or waive each finding" }
}

# [bug-14285] a crash dump of this release can only be read with the symbols of THIS build: checked before anything is published
if (-not $SymbolDirs) { throw "name the build folders of the programs: -SymbolDirs <folder>[,<folder>]" }
& python "$PSScriptRoot\docs\tools\archive_symbols.py" $EngineDir --check @SymbolDirs
if ($LASTEXITCODE -ne 0) { throw "no matching debug symbols for the programs of $EngineDir (see above)" }

# [2026-08-11] WHAT'S NEW CARD GATE. v1.2.6 shipped with the card still titled v1.2.5-era content,
# and the stealth route was flipped ON minutes after publishing - so the next release could have
# gone out announcing the wrong thing entirely. A note in a doc would not have caught that; an
# assertion does. Same discipline as the packer's count/balance asserts (TRAPS T2): make the
# generator fail loudly rather than trusting the releaser to remember.
# The card is baked into the code pk3 and is the FIRST thing a player sees after updating, so a
# stale one is not cosmetic - it describes a build that is not the one they just downloaded.
$cardPath = "$mod\ui\coop_whatsnew.urc"
if (Test-Path $cardPath) {
    $cardTitle = Select-String -Path $cardPath -Pattern 'title\s+"UPDATE v([0-9.]+)' | Select-Object -First 1
    if (-not $cardTitle) { throw "What's New card has no 'UPDATE vX.Y.Z' title line: $cardPath" }
    $cardVer = $cardTitle.Matches[0].Groups[1].Value
    if ($cardVer -ne $Version) {
        throw "What's New card still says v$cardVer but you are publishing v$Version. Update the title AND the six FIX:/NEW: lines in $cardPath to describe THIS release, then re-run."
    }
    Write-Host "What's New card matches v$Version"
}
# [2026-12-07] the README's "What's new" (the GitHub front page) was hand-updated per release and silently stopped at
# v1.10.92 for ten releases. Require this release's entry before publishing.
if (-not $DryRun) {
    $readmeHit = Select-String -Path "$dev\README.md" -Pattern ("^### v" + [regex]::Escape($Version) + " ") -Quiet
    if (-not $readmeHit) { throw "README.md has no '### v$Version - <name>' entry under What's new (the GitHub front page). Add it, then re-run." }
    Write-Host "README What's new has v$Version"
}

# [2026-12-19, bug-13477] ASSET REFERENCE GATE. v1.10.107's stump-cap images (coop_limbcap.tga / coop_limbwet.tga) were
# never committed - .gitignore *.TGA hid them and the branch's one-by-one -f add missed two - and no gate looked inside a
# shader. Every map/clampmap/animMap image of every shipped shader, and every shader/image a .tik or .urc names, must
# resolve in some pak (the mod tree's paks as staged + the GOG main / mainta / maintt dirs). Pre-existing holes (stock
# shaders copied whole-file, unused generated shaders) are listed in docs/tools/asset_refs_known.json.
& python "$dev\docs\tools\check_asset_refs.py" --staged $mod --resolve "$gog\main" --resolve "$gog\mainta" --resolve "$gog\maintt" --known "$dev\docs\tools\asset_refs_known.json"
if ($LASTEXITCODE -ne 0) { throw "asset reference gate failed (see above) - a shipped shader/.tik/.urc names an image no pak holds (a .tga under the *.TGA ignore rule not force-added?)" }

# --- 2. build ---
if (-not $SkipBuild) {
    Write-Host "== build.ps1 (3-way pk3 split) =="
    # [ISO track 2026-09-13] build.ps1 fails two ways: the MP-isolation gate THROWS, every other gate does
    # `exit 1` - which & never turns into an error, so a failed build used to go on to stage and publish the
    # previous build's pk3s. Catch the first, check the second (build.ps1 ends with `exit 0`).
    $global:LASTEXITCODE = 0
    try {
        & "$dev\build.ps1"
    } catch {
        throw "build.ps1 failed - release aborted, pk3s would be stale ($_)"
    }
    if ($LASTEXITCODE -ne 0) { throw "build.ps1 failed - release aborted, pk3s would be stale" }
}

# --- 3. stage: the complete shippable file set (manifest path -> source file) ---
$stage = [ordered]@{}
# engine binaries (root of {app}); grouped last by the updater on swap.
# [bug-13970] from -EngineDir, the set that passed the gates (the GOG root before that, v1.1.51 .. v1.10.112)
$stage["openmohaa.exe"]        = "$EngineDir\openmohaa.exe"
$stage["cgame.dll"]            = "$EngineDir\cgame.dll"
$stage["game.dll"]             = "$EngineDir\game.dll"
$stage["renderer_opengl1.dll"] = "$EngineDir\renderer_opengl1.dll"
$stage["renderer_opengl2.dll"] = "$EngineDir\renderer_opengl2.dll"
# [user 2026-08-10] SHIP THE DEDICATED SERVER. Without this a downloader cannot host a working
# dedicated server at all: the binary they already have predates bug-1664 (Cbuf_Execute could not
# retire a `wait N`, so the command buffer stalled forever and the server booted to silence, loading
# no map) and bug-1667 (timeBeginPeriod sat inside #ifndef DEDICATED, so every 25ms frame quantised
# to ~31.2ms and the "slow server" icon stayed lit). game.dll already shipped, so the server-side
# game fixes reached hosts - the executable meant to run them did not.
$stage["omohaaded.exe"]        = "$EngineDir\omohaaded.exe"      # [v1.10.114] from the gated set too: it is built from the same source
# [2026-08-13] THE GAME'S SUPPORT DLLs. The installer ships these but nothing tracked them, so
# once installed they could never be updated - if the engine is ever rebuilt against a newer SDL
# or OpenAL, every existing install keeps the old DLL forever and there is no mechanism that would
# even notice. Tracked now so a future engine bump reaches players who already installed.
# The VC runtimes (vcruntime140*.dll, msvcp140.dll) are deliberately NOT here: they are stable,
# install-time concerns, and having the updater rewrite CRT DLLs underneath a running PowerShell
# updater is a risk with no payoff. A new CRT is a reason to ship a new installer, not a patch.
$stage["SDL2.dll"]             = "$gog\SDL2.dll"
$stage["OpenAL64.dll"]         = "$gog\OpenAL64.dll"
$stage["libcurl.dll"]          = "$gog\libcurl.dll"
# A worked example of how to actually start one. coop_mod/start_server.cfg cannot be reused as-is:
# it ends in `ui_startdmmap 2`, a CLIENT-only UI command that does not exist on a dedicated server,
# so a host copying it gets a server that loads nothing.
$stage["home/maintt/dedicated_example.cfg"] = "$mod\coop_mod\cfg\dedicated_example.cfg"
# updater self-update
$stage["updater.ps1"]     = "$dev\updater\updater.ps1"
$stage["launch_coop.vbs"] = "$dev\updater\launch_coop.vbs"
$stage["report_problem.ps1"] = "$dev\installer\report_problem.ps1"   # secret-free: webhook comes from updater.ini
# the game icon: in the manifest since the rename, so that existing installs get the new one for their shortcuts
$stage["mohcoop.ico"] = "$dev\installer\mohcoop.ico"
# mod pk3s (freshly built by build.ps1)
foreach ($p in @("zzzzzz_co-op_hzm_mod_assets_snd.pk3","zzzzzz_co-op_hzm_mod_assets_tex.pk3","zzzzzz_co-op_hzm_mod_code.pk3")) {
    $stage["home/maintt/$p"] = "$mod\$p"
}
# autoexec (ours; users edit omconfig, not this)
# [2026-08-30] The CC0 terrain pak (bug-2164, CC0 ground replacement). Built out-of-band by docs/tools/build_terrain_pack.py and deployed by build.ps1, but it reached NEITHER the release manifest NOR the installer, so it only ever existed on the dev machine.
# Players updating had the old AI-upscaled ground; fresh installs had it too.
$stage["home/maintt/zzzzzzzzz_coop_terrain.pk3"] = "$mod\zzzzzzzzz_coop_terrain.pk3"
# [2026-09-09] THE SAME TRAP, TWICE MORE. Both of these are built out-of-band (by
# docs/tools/upscale_m3l1a.py and docs/tools/fix_dds_shadowing.py) and copied by build.ps1 exactly
# the way the terrain pak above is - so exactly like it, they were deployed on the dev machine and
# absent from the release manifest. The v1.5.3 dry run listed 40 staged files and neither of these
# was among them: the whole 4x upscale would have shipped to nobody. If you add another
# out-of-band pk3 to build.ps1, ADD IT HERE IN THE SAME COMMIT.
$stage["home/maintt/zzzzzzzzzz_coop_hd_m3l1a.pk3"]    = "$mod\zzzzzzzzzz_coop_hd_m3l1a.pk3"
$stage["home/maintt/zzzzzzzzzz_coop_hd_shadowfix.pk3"] = "$mod\zzzzzzzzzz_coop_hd_shadowfix.pk3"
# [2026-11-15, bug-11243/11244] Stock-HD pak for the own-disc missions (docs/tools/upscale_discstock.py) - copied by build.ps1 the same way.
$stage["home/maintt/zzzzzzzzzz_coop_hd_discstock.pk3"] = "$mod\zzzzzzzzzz_coop_hd_discstock.pk3"
# [v1.10.107] HD paratroopers pak (docs/tools/hd_paras/pack.py, mod branch paras107) - copied by build.ps1 the same way.
$stage["home/maintt/zzzzzzzzzz_coop_hd_paras.pk3"] = "$mod\zzzzzzzzzz_coop_hd_paras.pk3"
# [2026-09-25] HD sky pak (docs/tools/gen_sky_hd.py), copied by build.ps1 the same way - added HERE in the same
# change, per the warning above. Inert unless renderer_opengl2.dll has the r_skyHD hook and r_skyHD is on.
$stage["home/maintt/zzzzzzzzzz_coop_hd_skies.pk3"]    = "$mod\zzzzzzzzzz_coop_hd_skies.pk3"
# [2026-09-26] Tile-wrap seam repair pak (docs/tools/gen_tilefix_pak.py, bug-2984) - copied by build.ps1 the same way.
$stage["home/maintt/zzzzzzzzzz_coop_hd_a_tilefix.pk3"]  = "$mod\zzzzzzzzzz_coop_hd_a_tilefix.pk3"
# [2026-09-28, bug-3224] Foliage-shadow lightmap patches (maps/<map>.hzmlm; foliage_shadows_2026-09-28) - copied by
# build.ps1 the same way. Inert without the renderer hook (r_hzmFoliageShadows) - ships with the v1.10.4 renderers.
$stage["home/maintt/zzzzzzzzzz_coop_foliage_lm.pk3"]  = "$mod\zzzzzzzzzz_coop_foliage_lm.pk3"
# [2026-09-28, bug-3251] Loading-art pool images (docs/tools/gen_loadart_pak.py) - copied by build.ps1 the same way;
# kept out of the assets_tex pk3 so it is not re-downloaded. Inert without the v1.10.4 exe's picker (ui_loadArtOn).
$stage["home/maintt/zzzzzzzzzz_coop_loadart.pk3"]  = "$mod\zzzzzzzzzz_coop_loadart.pk3"
# [mission tile art, bug-3274] Coop mission-select tile art (docs/tools/gen_tileart_pak.py) - copied by build.ps1 the
# same way; out of the assets_tex pk3 so it is not re-downloaded.
$stage["home/maintt/zzzzzzzzzz_coop_tileart.pk3"]  = "$mod\zzzzzzzzzz_coop_tileart.pk3"
# [the Bench 2026-12-23] the co-op Armory's drawn art (docs/tools/gen_bench_art.py) - copied by build.ps1 the same way.
$stage["home/maintt/zzzzzzzzzz_coop_bench.pk3"]  = "$mod\zzzzzzzzzz_coop_bench.pk3"
# [srecord 2026-12-28] the Service Record's drawn art (docs/tools/gen_service_record.py) - copied by build.ps1 the same way.
$stage["home/maintt/zzzzzzzzzz_coop_record.pk3"]  = "$mod\zzzzzzzzzz_coop_record.pk3"
# [2026-09-28, bug-3251] Overrides pak (docs/tools/gen_fixes_pak.py) - post-release fixes of asset-bucket files, so the
# assets_tex pk3 keeps its released sha256. Must ship WITH the matching code/tex paks; copied by build.ps1 the same way.
$stage["home/maintt/zzzzzzzzzz_coop_fixes.pk3"]  = "$mod\zzzzzzzzzz_coop_fixes.pk3"
# [2026-09-29, m3l2 ground] m3l2 courtyard/barnyard/road ground + patched m3l2.bsp (docs/proposals/m3l2_ground_2026-09-29)
# - copied by build.ps1 the same way. Ship it to players and servers together (pure-pak alignment; the map checksum field is unchanged).
$stage["home/maintt/zzzzzzzzzz_coop_m3l2ground.pk3"]  = "$mod\zzzzzzzzzz_coop_m3l2ground.pk3"
# [2026-12-06, t1l1 drop ground] HD skybox ground for the Spearhead night drop (docs/tools/gen_groundportal_hd.py) - copied
# by build.ps1 the same way; staged only if built (client-side art only, a server without it is fine).
if (Test-Path "$mod\zzzzzzzzzz_coop_groundportal.pk3") { $stage["home/maintt/zzzzzzzzzz_coop_groundportal.pk3"] = "$mod\zzzzzzzzzz_coop_groundportal.pk3" }
# [2026-12-07, sh_drop] t1l1 drop countryside ring + 3D-tree t1l1_sml.bsp (gen_t1l1_ring.py / gen_t1l1_trees.py) - copied by
# build.ps1 the same way; staged only if built. The bsp keeps its header checksum: a server or client without the pak still
# matches (it just shows the retail card trees). Ship to players and servers together all the same (pure-pak alignment).
# [sh_drop r24] + zzzzzzzzzz_coop_t1l1sky2.pk3 (build_t1l1_sky2.py) and zzzzzzzzzz_coop_t1l1drop.pk3 (build_t1l1_drop.py: the drop's
# fx tikis + coop_c47_dive.wav). The drop pak is REQUIRED by the code pak's t1l1 drop scripts - build it before publishing.
# [v1.10.112] + zzzzzzzzzz_coop_t1l2edge.pk3: REQUIRED by the code pak's t1l2 scripts, so a missing one stops the release.
if (-not (Test-Path "$mod\zzzzzzzzzz_coop_t1l2edge.pk3")) { throw 'zzzzzzzzzz_coop_t1l2edge.pk3 is missing in the mod tree (t1l2 needs it)' }
# [v1.10.113] + zzzzzzzzzz_coop_smallfix.pk3 (gen_smallfix_pak.py): without it a fired Panzerfaust is no projectile at all, so it is required.
if (-not (Test-Path "$mod\zzzzzzzzzz_coop_smallfix.pk3")) { throw 'zzzzzzzzzz_coop_smallfix.pk3 is missing in the mod tree (run python docs/tools/gen_smallfix_pak.py build)' }
# [v1.10.114] + zzzzzzzzzzzzzzz_coop_radiokey.pk3 (gen_radiokey_pak.py): the SETUP key on the 3D Gameplay radio.
if (-not (Test-Path "$mod\zzzzzzzzzzzzzzz_coop_radiokey.pk3")) { throw 'zzzzzzzzzzzzzzz_coop_radiokey.pk3 is missing in the mod tree (run python docs/tools/gen_radiokey_pak.py build)' }
foreach ($t1Pak in @('zzzzzzzzzz_coop_t1l1ring.pk3', 'zzzzzzzzzz_coop_t1l1trees.pk3', 'zzzzzzzzzz_coop_t1l1sky2.pk3', 'zzzzzzzzzz_coop_t1l1drop.pk3', 'zzzzzzzzzz_coop_t1l2edge.pk3', 'zzzzzzzzzz_coop_smallfix.pk3', 'zzzzzzzzzzzzzzz_coop_radiokey.pk3')) {
    if (Test-Path "$mod\$t1Pak") { $stage["home/maintt/$t1Pak"] = "$mod\$t1Pak" }
}
# [2026-10-05, weapon HD] Weapon HD texture paks (docs/tools/weapon_hd/gen_weapon_hd_pak.py) - copied by build.ps1 the same
# way; each staged only if it was built. Large (hundreds of MB in total): the release notes must say so.
foreach ($wpnPakName in @('zzzzzzzzzz_coop_hd_wpn_1low.pk3', 'zzzzzzzzzz_coop_hd_wpn_2hd.pk3', 'zzzzzzzzzz_coop_hd_wpn_3var.pk3',
                          'zzzzzzzzzz_coop_hd_wpn_4fin.pk3', 'zzzzzzzzzz_coop_hd_wpn_5wear.pk3')) {
    if (Test-Path "$mod\$wpnPakName") { $stage["home/maintt/$wpnPakName"] = "$mod\$wpnPakName" }
}
# [2026-10-13, v1.10.22, bug-3462] Modern scope view assets (docs/tools/gen_scope_reticles.py) - copied by build.ps1 the
# same way, added HERE in the same change. Inert without the v1.10.22 cgame (it probes for the pak).
$stage["home/maintt/zzzzzzzzzz_coop_scopes.pk3"]  = "$mod\zzzzzzzzzz_coop_scopes.pk3"
# [v1.10.37] out-of-band paks from the test copies - copied by build.ps1 the same way, added HERE in the same change.
# [v1.10.68] + zzzzzzzzzz_coop_finishes_hd.pk3 (the finishes2 set, ~190 MB; its own file so the updater re-downloads it only on change).
foreach ($xp in @('zzzzzz_co-op_hzm_mod_assets_tey.pk3', 'zzzzzzzzzz_coop_maps.pk3', 'zzzzzzzzzzzzz_coop_snd.pk3', 'zzzzzzzzzzzzzzz_coop_scopeglass.pk3', 'zzzzzzzzzzzz_coop_fixes2.pk3', 'zzzzzzzzzzzzz_coop_fx.pk3', 'zzzzzzzzzzzzzzzzz_coop_burn.pk3', 'zzzzzzzzzzzzz_coop_music.pk3', 'zzzzzzzzzzzzz_coop_stings.pk3',
                  'zzzzzzzzzzzzz_coop_stress.pk3', 'zzzzzzzzzzzzzz_coop_late.pk3', 'zzzzzzzzzzzzzz_hzm_menus3d.pk3', 'zzzzzzzzzz_coop_mapclips.pk3', 'zzzzzzzzzz_coop_finishes_hd.pk3', 'zzzzzzzzzzzzzzzz_coop_wpnfix.pk3')) {
    if (Test-Path "$mod\$xp") { $stage["home/maintt/$xp"] = "$mod\$xp" }
}
$stage["home/maintt/autoexec.cfg"] = "$mod\autoexec.cfg"
# What's New card trigger seed (constant content = constant hash = downloaded once ever).
# Lives in installer/ (NOT the mod tree) so build.ps1 never packs it into a pk3 - a pk3 copy
# could shadow the loose file the updater blanks, re-showing the card forever.
$stage["home/maintt/whatsnew_pending.cfg"] = "$dev\installer\whatsnew_seed.cfg"
# HD companion pk3s (rarely change; canonical deployed copies)
$hdPaks = @(
    "zzzzz-AA_HD_Project_Pak1.pk3","zzzzz-AA_HD_Project_Pak2.pk3","zzzzz-AA_HD_Project_Pak3.pk3",
    "zzzzz-AA_HD_Project_Pak4.pk3","zzzzz-hd_gunsounds.pk3","zzzzz_geared_soldiers.pk3",
    "zzzzz_hd_foliage.pk3","zzzzzz-HRRTM_Pak1_Models.pk3","zzzzzz-HRRTM_Pak2_Models_misc.pk3",
    "zzzzzz-HRRTM_Pak3_Textures.pk3","zzzzzz-HRRTM_Pak4_Weapons.pk3","zzzzzz-HRRTM_Pak4c_WeaponTGA.pk3",
    "zzzzzz_hd_charskins.pk3","zzzzzz_hd_fx.pk3","zzzzzz_hd_skybox.pk3","zzzzzz_hd_world.pk3",
    "zzzzzzz-HRRTM_Blood_effects_Addon.pk3","zzzzzzz_dds_override.pk3"
)
foreach ($p in $hdPaks) { $stage["home/maintt/$p"] = "$gog\maintt\$p" }
# v1.1.34 DXT memory pack: dds siblings for every HD texture lacking one - engine loads
# .dds first and DXT stays compressed in RAM (the m1l2a-era OOM pressure fix)
$stage["home/maintt/zzzzzzz_dds_hdmem.pk3"] = "$gog\maintt\zzzzzzz_dds_hdmem.pk3"
# [user 2026-08-17] bullet-impact FX repair (bug-1190, completed by bug-1892). This was built
# 07-28 and never shipped, so no player has ever had it - their bullet impacts still throw the
# oversized dirt/smoke plumes, and six of the bh_*.tik carried a stray paren that broke the
# effect's animation entirely on wood, dirt and mud. The EIGHT z's are load-bearing: paks load
# alphabetically and the last one wins, so this must sort after zzzzzz_hd_fx.pk3 to override it.
# Never place a *_bak.pk3 beside it - '.' sorts before '_', so a backup outranks the real pak
# and silently reinstates whatever it was backing up (bug-1893).
$stage["home/maintt/zzzzzzzz_hd_fxfix.pk3"] = "$gog\maintt\zzzzzzzz_hd_fxfix.pk3"
# v1.1.43 imported WW2 weapons (S93 pack, cleaned) - standalone pk3, NOT part of the coop 3-way split
$stage["home/maintt/zzzzz_xw_weapons.pk3"] = "$gog\maintt\zzzzz_xw_weapons.pk3"
# [v1.10.68] YOUR OWN DISCS: the converter window (Settings -> YOUR OWN DISCS, engine coop_byoconvert) and the converter.
# Both live at the install root beside openmohaa.exe. The converted paks are NEVER staged (BYO guard below).
$stage["byo_convert.ps1"] = "$dev\installer\byo_convert.ps1"
$stage["hzmconv.zip"]     = $HzmconvZip
# [v1.10.88, servergui 2026-11-22] the Ultimate Assault Server window (dedicated / host-and-play host GUI), beside the exe like
# byo_convert.ps1, so EXISTING players get it through the updater; updater.ps1 makes its desktop shortcut once
# (servergui_shortcut.done). hzm_server_settings.json is the GENERATED settings catalogue (docs/tools/docgen.py build ->
# docs/generated/server_settings.json): never hand-edit it, and it must match the code being shipped (checked below).
$serverGuiKeys = @('hzm_server_gui.ps1', 'hzm_server_gui.vbs', 'mohcoop_server.ico', 'hzm_server_settings.json')
$stage["hzm_server_gui.ps1"]       = "$dev\installer\servergui\hzm_server_gui.ps1"
$stage["hzm_server_gui.vbs"]       = "$dev\installer\servergui\hzm_server_gui.vbs"
$stage["mohcoop_server.ico"]       = "$dev\installer\servergui\mohcoop_server.ico"
if (-not $CatalogueRoot) { $CatalogueRoot = $dev }
$catFile = "$CatalogueRoot\docs\generated\server_settings.json"
$stage["hzm_server_settings.json"] = $catFile
# KUN weapons pack (Surgical Ops KUN HD guns) removed per design - no longer built or shipped.
# NOTE: omconfig default is deliberately NOT in the update manifest - the installer seeds it
# once; auto-updates never stomp player settings.

foreach ($k in $stage.Keys) { if (-not (Test-Path $stage[$k])) { throw "staged file missing: $($stage[$k])" } }

# [v1.10.114] every file the mod changed since the last release must be what the player loads (a later pak with an old
# copy wins silently: anims_shared.txt, v1.10.111)
& python "$dev\docs\tools\pak_shadow.py" check @($stage.Values | ForEach-Object { [string]$_ } | Where-Object { $_ -like '*.pk3' }) --mod $mod
if ($LASTEXITCODE -ne 0) { throw "PUBLISH BLOCKED by pak_shadow: a changed file is not what the player loads" }
# the server GUI's catalogue must describe the mod being shipped: regenerate it in memory (~10 s) and compare
& python "$CatalogueRoot\docs\tools\gen_server_catalogue.py" --check $catFile
if ($LASTEXITCODE -ne 0) { throw "docs/generated/server_settings.json is stale - run: python docs\tools\docgen.py build" }

# >>> GFX FLIP GUARD [2026-09-25, gl2 MSAA/shadow plan section 3.5]. That work is built in an isolated engine copy
# (openmohaa-hzm-gfx) and tested ONLY as G:\mohaa-gl2\renderer_opengl2flip.dll. Nothing from it may ship before its
# post-merge gate passes: (1) no staged file may be a test-named *opengl2flip* DLL; (2) a renderer_opengl2.dll that
# carries the flip defaults (ASCII marker HZM_GFX_DEFAULTS=flip) ships only if that gate recorded its SHA-256 in
# docs/tools/gfx_flip_gate.json ({"flip_dll_sha256": ["<hex>", ...]}); (3) menu and DLL must PAIR - an
# advanced_graphics.urc that links r_msaa needs a flip DLL, and a flip DLL needs that urc. No marker = legacy.
# build.ps1 runs the same pairing (3) before it deploys anything to the live install.
function Test-GfxFlipGuard {
    param([System.Collections.IDictionary]$Stage, [string]$GateFile)
    $bad = New-Object System.Collections.Generic.List[string]
    foreach ($k in @($Stage.Keys)) {
        if ("$k" -like '*opengl2flip*' -or "$($Stage[$k])" -like '*opengl2flip*') { $bad.Add("test renderer staged: $k <- $($Stage[$k])") }
    }
    $latin1 = [System.Text.Encoding]::GetEncoding(28591)
    $isFlip = $false
    if ($Stage.Contains('renderer_opengl2.dll')) {
        $dll = [string]$Stage['renderer_opengl2.dll']
        $isFlip = $latin1.GetString([System.IO.File]::ReadAllBytes($dll)).Contains('HZM_GFX_DEFAULTS=flip')
        if ($isFlip) {
            $sha = (Get-FileHash -LiteralPath $dll -Algorithm SHA256).Hash.ToLowerInvariant()
            $okList = @()
            if (Test-Path -LiteralPath $GateFile) {
                try { $okList = @((Get-Content -LiteralPath $GateFile -Raw | ConvertFrom-Json).flip_dll_sha256 | ForEach-Object { "$_".ToLowerInvariant() }) }
                catch { $bad.Add("gate file unreadable: $GateFile") }
            }
            if ($okList -notcontains $sha) { $bad.Add("flip-defaults renderer_opengl2.dll $sha is not in $GateFile - its post-merge gate has not passed") }
        }
    }
    # the urc exactly as it ships: inside the staged code pk3
    $urcMsaa = $false
    $pk3Key = 'home/maintt/zzzzzz_co-op_hzm_mod_code.pk3'
    if ($Stage.Contains($pk3Key)) {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [System.IO.Compression.ZipFile]::OpenRead([string]$Stage[$pk3Key])
        try {
            $e = $zip.Entries | Where-Object { $_.FullName -ieq 'ui/advanced_graphics.urc' } | Select-Object -First 1
            if ($e) {
                $sr = New-Object System.IO.StreamReader($e.Open(), $latin1)
                try { $urcMsaa = ($sr.ReadToEnd() -match '\br_msaa\b') } finally { $sr.Dispose() }
            }
        } finally { $zip.Dispose() }
    }
    if ($urcMsaa -ne $isFlip) { $bad.Add("menu/renderer mismatch: advanced_graphics.urc links r_msaa=$urcMsaa but renderer_opengl2.dll flip=$isFlip") }
    return ,$bad
}
$gfxBad = Test-GfxFlipGuard -Stage $stage -GateFile "$dev\docs\tools\gfx_flip_gate.json"
if ($gfxBad.Count -gt 0) {
    foreach ($b in $gfxBad) { Write-Host "  $b" -ForegroundColor Red }
    throw "PUBLISH BLOCKED by the gfx flip guard ($($gfxBad.Count) problem(s))"
}
Write-Host "gfx flip guard: pass"
# <<< GFX FLIP GUARD

# >>> VCL TEST-DLL GUARD [2026-09-28, volumetric clouds plan 2.1]. Nothing test-named may ship: no staged
# renderer_opengl2<anything>.dll (opengl2vcl, opengl2flip, ...), and no renderer_opengl2.dll that carries the
# volumetric-clouds test marker HZM_VCL=test (removed only by the P4 flip commit).
$vclBad = New-Object System.Collections.Generic.List[string]
foreach ($k in @($stage.Keys)) {
    $leaf = Split-Path -Leaf "$k"
    $src  = Split-Path -Leaf "$($stage[$k])"
    if ($leaf -like 'renderer_opengl2?*.dll' -or $src -like 'renderer_opengl2?*.dll') { $vclBad.Add("test-named renderer staged: $k <- $($stage[$k])") }
    if (($leaf -like 'renderer_opengl2*.dll') -and (Test-Path -LiteralPath $stage[$k])) {
        $txt = [System.Text.Encoding]::GetEncoding(28591).GetString([System.IO.File]::ReadAllBytes([string]$stage[$k]))
        if ($txt.Contains('HZM_VCL=test')) { $vclBad.Add("volumetric-clouds TEST build staged: $k <- $($stage[$k]) (HZM_VCL=test)") }
    }
}
if ($vclBad.Count -gt 0) {
    foreach ($b in $vclBad) { Write-Host "  $b" -ForegroundColor Red }
    throw "PUBLISH BLOCKED by the vcl test-DLL guard ($($vclBad.Count) problem(s))"
}
Write-Host "vcl test-DLL guard: pass"
# <<< VCL TEST-DLL GUARD

# >>> BRING-YOUR-OWN-DISC GUARD [v1.10.68]. Nothing converted from (or copied off) a Frontline / European Assault disc
# ships - no zzzz_coop_fl_* / zzzz_coop_ea_* / zzzz_fl_* / zzzz_ea_* pak, no converter output path inside any pak, no raw
# disc container (docs/tools/byo_guard.py). Every staged file is checked, the converter zip included.
$byoArgs = @("$dev\docs\tools\byo_guard.py") + @($stage.Values | ForEach-Object { [string]$_ })
& python @byoArgs
if ($LASTEXITCODE -ne 0) { throw "PUBLISH BLOCKED by the bring-your-own-disc guard" }
# <<< BRING-YOUR-OWN-DISC GUARD

# --- 4. manifest: hash everything; carry forward URLs for unchanged assets ---
Write-Host "== hashing $($stage.Count) files =="
$prevManifest = $null
$prevPath = "$dev\manifests\latest.json"
if (Test-Path $prevPath) {
    try { $prevManifest = Get-Content $prevPath -Raw | ConvertFrom-Json } catch {}
}
$prevMap = @{}
if ($prevManifest -and $prevManifest.version -eq $Version) {
    # latest.json must always describe the last LIVE release. Same version here means an
    # aborted publish left its manifest behind - continuing would silently re-upload
    # everything (no reuse baseline). Fail loudly instead of wasting 5 GB.
    throw "manifests/latest.json is already $Version (leftover from an aborted publish). Restore it: Copy-Item manifests/manifest-<lastLiveVersion>.json manifests/latest.json"
}
if ($prevManifest) { foreach ($f in $prevManifest.files) { $prevMap[$f.path] = $f } }

$files = @()
$uploads = @{}   # asset filename -> source path (assets are flat in a release)
foreach ($k in $stage.Keys) {
    $src = $stage[$k]
    $hash = (Get-FileHash -Path $src -Algorithm SHA256).Hash.ToLower()
    $size = (Get-Item $src).Length
    $assetName = Split-Path -Leaf $k
    $prev = $prevMap[$k]
    if ($prev -and $prev.sha256 -eq $hash) {
        $url = $prev.url   # unchanged: reuse the old release's permanent asset URL
    } else {
        $url = "https://github.com/$repoSlug/releases/download/$tag/$assetName"
        if ($uploads.ContainsKey($assetName)) { throw "asset name collision: $assetName" }
        $uploads[$assetName] = $src
    }
    $files += [pscustomobject]@{ path = $k; size = $size; sha256 = $hash; url = $url }
    Write-Host ("  {0}  {1,10:N0}  {2}" -f $hash.Substring(0,10), $size, $k)
}

$manifest = [pscustomobject]@{
    manifestVersion = 1
    version = $Version
    created = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    files = $files
    delete = @("home/maintt/zzzzzz_co-op_hzm_mod_mohaa.pk3")   # monolith retirement (harmless once gone)
}

$totalUploadMB = 0
foreach ($src in $uploads.Values) { $totalUploadMB += (Get-Item $src).Length / 1MB }
Write-Host ("== release {0}: {1} changed asset(s), {2:N0} MB to upload ==" -f $tag, $uploads.Count, $totalUploadMB)

if ($DryRun) {
    Write-Host "DRY RUN - would upload:"
    foreach ($n in $uploads.Keys) { Write-Host "   $n" }
    Write-Host "DRY RUN - no manifest files written, nothing uploaded"
    return
}

# manifest goes to TEMP for the asset upload; manifests/ in the repo is only written AFTER
# the release is live (an aborted publish must never poison the next run's reuse baseline)
$manifestPath = Join-Path $env:TEMP "manifest-$Version.json"
$manifest | ConvertTo-Json -Depth 5 | Set-Content $manifestPath -Encoding utf8

# --- 4b. [2026-10-19 user] ALTERNATIVE DOWNLOADS next to the installer (no installer needed) -------------------------------
# 1) NoInstaller zip, EVERY release: the HZM engine files (exe, ded, DLLs at the game-folder root) + every mod pak / cfg
#    (under maintt/) + INSTALL.txt. 2) ModFilesOnly zip: the maintt/ paks and cfgs only, built ONLY when every engine
#    binary hashes the same as in the previous release's manifest (a mod-only release); skipped otherwise.
# GitHub refuses release assets over 2 GiB and the full set is ~8 GB, so each zip is split into numbered PARTS of at most
# ~1.9 GB (a single file is never split; the biggest pak is 1.3 GB). Every asset gets a SHA-256 (SHA256SUMS.txt + the notes).
$engineKeys = @('openmohaa.exe','cgame.dll','game.dll','renderer_opengl1.dll','renderer_opengl2.dll','omohaaded.exe','SDL2.dll','OpenAL64.dll','libcurl.dll')
$sumLines = @()
function New-SplitZips($zipBase, $entries, $installTxt) {
    # $entries: ordered list of @{ name = <path inside the zip>; src = <file> }
    $limit = 1900MB
    $parts = @(); $cur = $null; $curSize = 0; $idx = 0
    $partNames = @()
    $groups = @(); $g = @(); $gs = 0
    foreach ($e in $entries) {
        $sz = (Get-Item -LiteralPath $e.src).Length
        if ($g.Count -gt 0 -and ($gs + $sz) -gt $limit) { $groups += ,$g; $g = @(); $gs = 0 }
        $g += $e; $gs += $sz
    }
    if ($g.Count -gt 0) { $groups += ,$g }
    $n = $groups.Count
    $out = @()
    for ($i = 0; $i -lt $n; $i++) {
        $leaf = if ($n -eq 1) { "$zipBase.zip" } else { "{0}-part{1}of{2}.zip" -f $zipBase, ($i + 1), $n }
        # [2026-11-10] release zips (~9 GB a release) go to H:, not TEMP - TEMP on C: grew to 365 GB of uploaded
        # zips and filled the drive. Falls back to TEMP if H: is missing.
        $zipDir = if (Test-Path 'H:\') { 'H:\hzm_archive\release_zips' } else { $env:TEMP }
        if (-not (Test-Path -LiteralPath $zipDir)) { New-Item -ItemType Directory -Force -Path $zipDir | Out-Null }
        $zp = Join-Path $zipDir $leaf
        if (Test-Path -LiteralPath $zp) { Remove-Item -LiteralPath $zp -Force }
        $za = [System.IO.Compression.ZipFile]::Open($zp, 'Create')
        try {
            if ($i -eq 0) {
                $ent = $za.CreateEntry("INSTALL.txt")
                $sw = New-Object System.IO.StreamWriter($ent.Open(), (New-Object System.Text.UTF8Encoding($false)))
                $sw.Write($installTxt.Replace("{PARTS}", "$n")); $sw.Close()
            }
            foreach ($e in $groups[$i]) {
                [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($za, $e.src, $e.name, [System.IO.Compression.CompressionLevel]::Optimal)
            }
        } finally { $za.Dispose() }
        $out += $zp
    }
    return $out
}
$extraNotes = ""
try {
    # [v1.10.121, bug-14670] openmohaa.exe started alone is plain Allied Assault; this start file passes com_target_game 2.
    # First in the list = in the first part of the zip.
    $startBat = @{ name = 'Medal of Honor Ultimate Assault.bat'; src = "$dev\installer\Medal of Honor Ultimate Assault.bat" }
    if (-not (Test-Path -LiteralPath $startBat.src)) { throw "start file for the NoInstaller zip is missing: $($startBat.src)" }
    $entriesAll = @($startBat); $entriesMod = @($startBat)
    foreach ($k in ($stage.Keys | Sort-Object)) {
        if ($k -in @('updater.ps1','launch_coop.vbs','report_problem.ps1','mohcoop.ico')) { continue }   # installer-only helpers
        if ($k -like 'home/maintt/*') {
            $e = @{ name = ("maintt/" + $k.Substring('home/maintt/'.Length)); src = $stage[$k] }
            $entriesAll += $e; $entriesMod += $e
        } elseif ($k -in $engineKeys -or $k -in @('byo_convert.ps1', 'hzmconv.zip') -or $k -in $serverGuiKeys) {   # [v1.10.68] beside the exe
            $entriesAll += @{ name = $k; src = $stage[$k] }
        }
    }
    $installFull = @"
Medal of Honor Ultimate Assault $Version - no-installer download ({PARTS} part file(s))

1. Close the game. Unzip ALL parts into the same folder: your Medal of Honor Allied Assault War Chest game folder
   (the GOG one that contains MOHAA.exe). Say yes to overwrite. Engine files land next to MOHAA.exe, mod files in maintt\.
2. Before you overwrite, keep a backup copy of your old openmohaa.exe, omohaaded.exe, cgame.dll, game.dll and the
   renderer_*.dll files, in case you want to go back.
3. Start the game with "Medal of Honor Ultimate Assault.bat" (it lands next to openmohaa.exe). Always use this file: openmohaa.exe
   started by itself runs plain Allied Assault, without the mod and the expansion packs.
   Rather have your own shortcut? Make one to openmohaa.exe and add a space and  +set com_target_game 2  at the end of its Target.
   If Windows blocks one of the files, read WINDOWS_SECURITY.md on the releases page (SmartScreen / Smart App Control).
4. Check each part against the SHA-256 on the release page before you unzip (PowerShell: Get-FileHash .\<file> -Algorithm SHA256).
"@
    $installMod = @"
Medal of Honor Ultimate Assault $Version - mod files only ({PARTS} part file(s)); NO program (.exe/.dll) files in here

Unzip ALL parts into your game folder (the one with MOHAA.exe) so the files land in maintt\. Say yes to overwrite.
Start the game with "Medal of Honor Ultimate Assault.bat" (it lands next to openmohaa.exe), not with openmohaa.exe itself.
Use this only on a version whose program files are unchanged from the previous release (the release notes say so).
Check each part's SHA-256 against the release page first.
"@
    $assetsZ = New-SplitZips "MOHCoopTrilogy-NoInstaller-$Version" $entriesAll $installFull
    foreach ($z in $assetsZ) { $uploads[(Split-Path -Leaf $z)] = $z }
    $descr = @("- **MOHCoopTrilogy-WebSetup.exe**: pick this for a normal install. It finds your game and downloads everything.",
               "- **MOHCoopTrilogy-NoInstaller-$Version (zip, $($assetsZ.Count) part(s))**: pick this if Windows blocks the installer, or you want to unzip by hand. Contains the engine files, all mod files and INSTALL.txt. Needs all parts.")
    $same = $true
    foreach ($k in $engineKeys) {
        if (-not $stage.Contains($k)) { continue }
        $pv = $prevMap[$k]; $cv = $files | Where-Object { $_.path -eq $k } | Select-Object -First 1
        if (-not $pv -or -not $cv -or $pv.sha256 -ne $cv.sha256) { $same = $false; break }
    }
    $modZ = @()
    if ($same -and $prevManifest) {
        $modZ = New-SplitZips "MOHCoopTrilogy-ModFilesOnly-$Version" $entriesMod $installMod
        foreach ($z in $modZ) { $uploads[(Split-Path -Leaf $z)] = $z }
        $descr += "- **MOHCoopTrilogy-ModFilesOnly-$Version (zip, $($modZ.Count) part(s))**: pick this only if you already run the previous release; it has just the mod files (no exe/dll), because the program files did not change."
        Write-Host "mod-only zip built (engine binaries identical to the previous release)"
    } else {
        Write-Host "mod-only zip SKIPPED (engine binaries differ from the previous release, or no previous manifest)"
    }
    $sumLines += "MOHCoopTrilogy-WebSetup.exe  " + ((Get-FileHash -LiteralPath "$dev\installer\MOHCoopTrilogy-WebSetup.exe" -Algorithm SHA256).Hash.ToLower())
    foreach ($z in @($assetsZ) + @($modZ)) { $sumLines += ((Split-Path -Leaf $z) + "  " + ((Get-FileHash -LiteralPath $z -Algorithm SHA256).Hash.ToLower())) }
    $sumLines += "manifest.json  " + ((Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLower())
    $sumPath = Join-Path $env:TEMP "SHA256SUMS.txt"
    [System.IO.File]::WriteAllText($sumPath, (($sumLines -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding($false)))
    $uploads["SHA256SUMS.txt"] = $sumPath
    $extraNotes = "`n`n### Which download?`n" + ($descr -join "`n") +
        "`n`nWindows blocked something? See [Windows security warnings and how to get past them](https://github.com/$repoSlug/blob/main/docs/public/WINDOWS_SECURITY.md).`n" +
        "`n### SHA-256 checksums`nCheck a download with ``Get-FileHash .\<file> -Algorithm SHA256`` in PowerShell; it must match exactly.`n```````n" + ($sumLines -join "`n") + "`n```````n"
} catch {
    Write-Host "WARNING: alternative-download step failed: $_" -ForegroundColor Red
    throw
}

# --- 5. publish (Continue mode: gh/git write progress to stderr; rely on exit codes) ---
$ErrorActionPreference = "Continue"
if ($NotesFile) {
    # straight through to gh - no PowerShell string round-trip, so nothing can mis-decode it
    if (-not (Test-Path $NotesFile)) { throw "-NotesFile not found: $NotesFile" }
    # [v1.10.62] resolve to a FULL path: Test-Path uses PowerShell's location, but .NET ReadAllText below uses the
    # process cwd, which can differ (v1.10.62 published with EMPTY notes because the shell was last in public_servers)
    $notesFile = (Resolve-Path $NotesFile).Path
    # decode properly for the Discord body further down (utf8 handles a BOM if one is present)
    $Notes = [System.IO.File]::ReadAllText($notesFile, [System.Text.Encoding]::UTF8).TrimStart([char]0xFEFF)
} else {
    $notesFile = Join-Path $env:TEMP "mohcoop_relnotes.md"
    $body = if ($Notes) { $Notes } else { "Medal of Honor Ultimate Assault $Version" }
    # NOT Set-Content -Encoding utf8: in PowerShell 5.1 that writes a BOM, and the BOM then shows up
    # as a stray glyph at the top of the rendered GitHub release notes (observed on v1.2.9).
    [System.IO.File]::WriteAllText($notesFile, $body, (New-Object System.Text.UTF8Encoding($false)))
}
if ($extraNotes) {
    $withExtra = Join-Path $env:TEMP "mohcoop_relnotes_full.md"
    $baseTxt = [System.IO.File]::ReadAllText($notesFile, [System.Text.Encoding]::UTF8).TrimStart([char]0xFEFF)
    [System.IO.File]::WriteAllText($withExtra, $baseTxt + $extraNotes, (New-Object System.Text.UTF8Encoding($false)))
    $notesFile = $withExtra
}
& $gh release create $tag --repo $repoSlug --draft --title "Medal of Honor Ultimate Assault $Version" --notes-file $notesFile
if ($LASTEXITCODE -ne 0) { throw "gh release create failed" }

foreach ($n in $uploads.Keys) {
    Write-Host "uploading $n ..."
    # gh names the asset after the SOURCE file. When the manifest asset name differs from the
    # source filename (e.g. whatsnew_seed.cfg -> whatsnew_pending.cfg), upload a temp copy
    # named correctly - a mismatch 404s every updater and silently blocks the whole update
    # (bug: v1.1.34 rollout stalled on this for hours).
    $srcLeaf = Split-Path -Leaf $uploads[$n]
    if ($srcLeaf -ne $n) {
        $tmpNamed = Join-Path $env:TEMP $n
        Copy-Item $uploads[$n] $tmpNamed -Force
        & $gh release upload $tag --repo $repoSlug $tmpNamed
    } else {
        & $gh release upload $tag --repo $repoSlug $uploads[$n]
    }
    if ($LASTEXITCODE -ne 0) { throw "upload failed: $n" }
}
& $gh release upload $tag --repo $repoSlug $manifestPath
if ($LASTEXITCODE -ne 0) { throw "manifest upload failed" }

# [2026-09-19] ALWAYS attach the from-scratch web installer, so
# https://github.com/$repoSlug/releases/latest/download/MOHCoopTrilogy-WebSetup.exe is a PERMANENT,
# always-current install link the README points at. bug-2734: full installers were only published
# occasionally (last was v1.4.6), so every release since shipped ONLY updater deltas - a new player
# following the download link landed on a release with no installer and could not install at all,
# while hundreds had the mod. The stub is version-agnostic (it pulls releases/latest/download/
# manifest.json and downloads the whole current game on first launch), so the SAME file is correct
# for every release. Kept in the repo at installer/MOHCoopTrilogy-WebSetup.exe. --clobber so a
# re-publish replaces it. A missing stub is a loud warning, never a silent release without an installer.
$webInstaller = "$dev\installer\MOHCoopTrilogy-WebSetup.exe"
if (Test-Path $webInstaller) {
    & $gh release upload $tag --repo $repoSlug $webInstaller --clobber
    if ($LASTEXITCODE -ne 0) { throw "web installer upload failed" }
    Write-Host "from-scratch web installer attached (releases/latest/download/MOHCoopTrilogy-WebSetup.exe)"
} else {
    Write-Host "WARNING: $webInstaller MISSING - this release has NO from-scratch installer for new players!" -ForegroundColor Red
}

& $gh release edit $tag --repo $repoSlug --draft=false
if ($LASTEXITCODE -ne 0) { throw "undraft failed" }
Write-Host "release $tag is LIVE"

# rename manifest asset to manifest.json (must be post-undraft: the tag does not resolve while draft)
$relJson = & $gh api "repos/$repoSlug/releases/tags/$tag" | ConvertFrom-Json
$asset = $relJson.assets | Where-Object { $_.name -eq "manifest-$Version.json" }
if ($asset) { & $gh api -X PATCH "repos/$repoSlug/releases/assets/$($asset.id)" -f name=manifest.json | Out-Null; Write-Host "manifest.json published" }
& python "$dev\docs\tools\pak_shadow.py" stamp $Version --mod $mod
& python "$dev\docs\tools\frontline\conv_guard.py" stamp $HzmconvZip   # what shipped is the new baseline for the converter version gate

# --- 6. record manifests in the repo (raw.githubusercontent fallback + audit trail) ---
# release is LIVE at this point, so NOW the local baseline may advance
New-Item -ItemType Directory -Path "$dev\manifests" -Force | Out-Null
Copy-Item $manifestPath "$dev\manifests\manifest-$Version.json" -Force
Copy-Item $manifestPath "$dev\manifests\latest.json" -Force
Set-Location $dev
git add manifests/ 2>$null
git commit -m "manifest $Version" 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Host "WARNING: manifest commit failed - fallback URL will be stale!" -ForegroundColor Red }
git push origin main 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Host "WARNING: manifest push failed - fallback URL is STALE until you push manifests/ manually" -ForegroundColor Red }
else { Write-Host "manifests committed + pushed" }
# --- 7. Discord announcement (optional). The webhook lives in publish_secrets.ini next to this
# script - NEVER in the repo (allowlist .gitignore keeps it untracked, same policy as the crash
# ReportWebhook). Missing file/key = skip silently; a failed post never fails the publish.
$hook = $null
$secretsPath = "$dev\publish_secrets.ini"
if (Test-Path $secretsPath) {
    $m = Select-String -Path $secretsPath -Pattern '^\s*AnnounceWebhook\s*=\s*(\S+)' | Select-Object -First 1
    if ($m) { $hook = $m.Matches[0].Groups[1].Value }
}
if ($hook) {
    $notesTrim = $Notes
    if ($notesTrim.Length -gt 1500) { $notesTrim = $notesTrim.Substring(0, 1500) + "`n..." }
    # format the MB in isolation first - do NOT run -f over the notes, whose text may contain { } (e.g. a
    # bugfix note describing a brace typo) which would break the format operator and skip the announcement
    $mb = "{0:N0}" -f $totalUploadMB
    $msg = ":flag_us: :rocket: **Medal of Honor Ultimate Assault v$Version is live!**`n`n$notesTrim`n`nUpdates automatically on your next launch ($mb MB download). Full notes: https://github.com/$repoSlug/releases/tag/$tag"
    # [2026-08-14] SEND THE BODY AS UTF-8 BYTES, not as a string. PowerShell 5.1 encodes a string
    # body as ISO-8859-1, so any non-ASCII character in the notes - an em-dash, a curly quote, an
    # accented name like Fallschirmjaeger - reaches Discord as mojibake inside otherwise-valid JSON
    # and the webhook answers 400. That failure is caught below and only warns, so the announcement
    # would be skipped SILENTLY while the publish reported success. Observed on the v1.2.8 post.
    $payload = @{ content = $msg } | ConvertTo-Json -Depth 3
    $payloadBytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
    try {
        Invoke-RestMethod -Uri $hook -Method Post -ContentType 'application/json; charset=utf-8' -Body $payloadBytes | Out-Null
        Write-Host "Discord announcement posted"
    } catch {
        Write-Host "WARNING: Discord announcement failed: $($_.Exception.Message)" -ForegroundColor Yellow
    }
} else {
    Write-Host "(no AnnounceWebhook in publish_secrets.ini - Discord announcement skipped)"
}

# --- 8. Archive matching PDBs for this exact build (bug-2663). A crash dump can only be symbolicated
# with the PDB whose GUID/age matches the shipped binary, so keep a per-version copy. These are local-
# only (symbols/ is gitignored - PDBs are large and not for the public repo). With symbols/<version>/
# next to a report's minidump, WinDbg/cdb turns "cgame.dll +0x159960" into a real function name.
# [bug-14285] from the build folders named in -SymbolDirs; openmohaa-hzm\.cmake is whatever was built there last
& python "$PSScriptRoot\docs\tools\archive_symbols.py" $EngineDir "$dev\symbols\$Version" @SymbolDirs
if ($LASTEXITCODE -ne 0) { Write-Host "WARNING: symbols of v$Version not archived - do it by hand (docs\tools\archive_symbols.py)" -ForegroundColor Yellow }

Write-Host ""
Write-Host "Done. Testers on the updater get v$Version on next launch."
