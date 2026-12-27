# Medal of Honor Ultimate Assault - launch-time updater
# Design: _research/auto_update.md section 4. Rules that must never break:
#   1. NEVER block play: any failure -> launch the existing install immediately.
#   2. Never install an unverified file (sha256 checked before any swap).
#   3. Never re-hash the full install at launch: diff remote manifest vs installed_manifest.json.
# Runs hidden via launch_coop.vbs; shows a progress window only when there is work to do.
# -NoLaunch [servergui 2026-11-22]: update only, never start the game (the Ultimate Assault Server window uses it to update
# the server files; its servers are stopped first, since a running omohaaded.exe holds its files open).
# MOHCOOP_UPDATER_TEST_DESKTOP (env, sandbox tests only): shortcuts go to that folder instead of the Desktop, and no
# window or popup is shown (a test must never take the screen or focus). Players never set it.
param([switch]$NoLaunch)
$script:testDesk = $env:MOHCOOP_UPDATER_TEST_DESKTOP
# Continue, not Stop: native stderr (curl) must never become a terminating error in PS 5.1.
$ErrorActionPreference = "Continue"

$app = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $app "updater.log"

function Log($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    Add-Content -Path $log -Value $line -ErrorAction SilentlyContinue
}

# rolling log: keep it under ~200 KB
try {
    if ((Test-Path $log) -and (Get-Item $log).Length -gt 200KB) {
        Get-Content $log -Tail 200 | Set-Content $log
    }
} catch {}

# ensure Windows saves a crash dump if openmohaa.exe hard-crashes, so Report-a-Problem can attach it.
# Per-user (HKCU) registry, no admin needed; DumpType 1 = minidump (small, has the call stack).
try {
    $wer = "HKCU:\SOFTWARE\Microsoft\Windows\Windows Error Reporting\LocalDumps\openmohaa.exe"
    if (-not (Test-Path $wer)) { New-Item -Path $wer -Force | Out-Null }
    $dumps = Join-Path $env:LOCALAPPDATA "CrashDumps"
    if (-not (Test-Path $dumps)) { New-Item -ItemType Directory -Path $dumps -Force | Out-Null }
    New-ItemProperty -Path $wer -Name "DumpFolder" -Value $dumps -PropertyType ExpandString -Force | Out-Null
    New-ItemProperty -Path $wer -Name "DumpType"   -Value 1 -PropertyType DWord -Force | Out-Null
    New-ItemProperty -Path $wer -Name "DumpCount"  -Value 5 -PropertyType DWord -Force | Out-Null
} catch { Log "crash-dump registry setup skipped: $_" }

# single instance: a second double-click must not fight the first - two concurrent
# downloads writing the same .tmp corrupt it (seen in the field 2026-07-05). The first
# instance owns the update AND the game launch; extras just leave.
$updMutex = New-Object System.Threading.Mutex($false, "Local\MOHCoopTrilogyUpdater")
$gotMutex = $false
try { $gotMutex = $updMutex.WaitOne(0) } catch { $gotMutex = $true }  # abandoned = holder died; take over
if (-not $gotMutex) { Log "another updater instance is already running - exiting"; exit }

# --- read updater.ini (written by the installer) ---
$ini = @{}
try {
    foreach ($line in Get-Content (Join-Path $app "updater.ini")) {
        $i = $line.IndexOf('=')
        if ($i -gt 0) { $ini[$line.Substring(0, $i).Trim()] = $line.Substring($i + 1).Trim() }
    }
} catch { Log "updater.ini unreadable: $_" }

# [user 2026-10-11, bug-3472] A FAILED FIRST INSTALL MUST SAY SO. Rule 1 ("never block play: any failure -> launch the
# existing install") assumes there IS an install. On a first install there is none, so every failure path ended in
# LaunchGame starting an exe that does not exist yet: no window, no error, no game - only updater.log knew.
# Each failure site sets $script:failWhy (plain words for the player) before it calls LaunchGame; LaunchGame shows this
# box only when openmohaa.exe is missing, so an existing player keeps today's behaviour (the game he has just starts).
# Nothing is lost on a failure: verified files stay as .tmp and a partial one resumes (curl -C -), which the box says.
$script:failWhy = ""
function Show-InstallFailure {
    $why = $script:failWhy
    if (-not $why) { $why = "The install could not be completed." }
    Log "first install not completed - telling the player: $why"
    $script:failChoice = ""
    try {
        Add-Type -AssemblyName System.Windows.Forms
        Add-Type -AssemblyName System.Drawing
        $f = New-Object System.Windows.Forms.Form
        $f.Text = "Medal of Honor Ultimate Assault - install not finished"
        $f.Size = New-Object System.Drawing.Size(520, 250)
        $f.StartPosition = "CenterScreen"
        $f.FormBorderStyle = "FixedDialog"
        $f.MaximizeBox = $false; $f.MinimizeBox = $false
        $f.TopMost = $true
        $l = New-Object System.Windows.Forms.Label
        $l.Location = New-Object System.Drawing.Point(14, 14)
        $l.Size = New-Object System.Drawing.Size(480, 140)
        $l.Text = "The game could not be installed yet.`n`n$why`n`n" +
                  "Nothing is lost: everything downloaded so far is saved, and the install continues where it stopped.`n`n" +
                  "Click Retry to try again now, or Close and start Medal of Honor Ultimate Assault from your desktop later."
        $bR = New-Object System.Windows.Forms.Button
        $bR.Text = "Retry"; $bR.Location = New-Object System.Drawing.Point(296, 168); $bR.Size = New-Object System.Drawing.Size(92, 28)
        $bR.Add_Click({ $script:failChoice = "retry" })
        $bC = New-Object System.Windows.Forms.Button
        $bC.Text = "Close"; $bC.Location = New-Object System.Drawing.Point(398, 168); $bC.Size = New-Object System.Drawing.Size(92, 28)
        $bC.Add_Click({ $script:failChoice = "close" })
        $f.Add_FormClosing({ if (-not $script:failChoice) { $script:failChoice = "close" } })
        $f.Controls.Add($l); $f.Controls.Add($bR); $f.Controls.Add($bC)
        $f.AcceptButton = $bR
        # same hidden-launch rule as the progress window (bug-3471): the first Show() of the process is swallowed,
        # and this box can BE the first window (offline / disk space fail before any progress window exists)
        $f.Show()
        $f.Visible = $false; $f.Visible = $true; $f.Activate(); $f.Refresh()
        while (-not $script:failChoice) {
            [System.Windows.Forms.Application]::DoEvents()
            Start-Sleep -Milliseconds 80
        }
        try { $f.Close() } catch {}
    } catch { Log "install-failure box could not open: $_"; $script:failChoice = "close" }
    if ($script:failChoice -eq "retry") {
        Log "player chose Retry - restarting the updater"
        try { $updMutex.ReleaseMutex() } catch {}
        $vbs = Join-Path $app "launch_coop.vbs"
        if (Test-Path $vbs) {
            Start-Process -FilePath "$env:SystemRoot\System32\wscript.exe" -ArgumentList "`"$vbs`"" -WorkingDirectory $app
        } else {
            Start-Process -FilePath "powershell.exe" -WindowStyle Hidden -WorkingDirectory $app `
                -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $app 'updater.ps1')`""
        }
    }
}

# [v1.10.69] BYO RE-CONVERT. Missions converted from the player's OWN Frontline / European Assault disc are local paks
# (never in the manifest). Before the game starts: (1) move paks a hidden re-convert left in home\maintt\byo_pending
# into place (the game held the old ones open); (2) start byo_convert.ps1 -Reconvert detached, hidden, below normal
# priority - it re-converts only the discs remembered in byo_images.txt whose paks an OLDER converter wrote
# (byo_converted.txt vs `hzmconv version`), and exits at once otherwise. Every step is try/catch'd and nothing waits
# on it: it can never block, fail or roll back an update or the launch.
function ByoMaintain {
    try {
        $mt = Join-Path $app "home\maintt"
        $pd = Join-Path $mt "byo_pending"
        if (Test-Path -LiteralPath $pd) {
            foreach ($f in @(Get-ChildItem -LiteralPath $pd -File -Filter "zzzz_*.pk3")) {
                try { Move-Item -LiteralPath $f.FullName -Destination (Join-Path $mt $f.Name) -Force; Log "byo: pending $($f.Name) moved in" }
                catch { Log "byo: pending $($f.Name) still locked" }
            }
        }
        $ps1 = Join-Path $app "byo_convert.ps1"
        if (-not (Test-Path -LiteralPath (Join-Path $mt "byo_images.txt")) -or -not (Test-Path -LiteralPath $ps1)) { return }
        $base = ""
        $infoFile = Join-Path $app "install_info.txt"
        if (Test-Path $infoFile) {
            $m = Select-String -Path $infoFile -Pattern "^GogPath=(.*)$"
            if ($m) { $base = $m.Matches[0].Groups[1].Value.Trim() }
        }
        if (-not $base -and $ini["LaunchArgs"] -match 'fs_basepath "([^"]+)"') { $base = $Matches[1] }
        if (-not $base) { Log "byo: no game folder known - re-convert skipped"; return }
        $p = Start-Process -FilePath "powershell.exe" -WindowStyle Hidden -PassThru -WorkingDirectory $app -ArgumentList @(
            "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", "`"$ps1`"",
            "-Reconvert", "-GameHome", "`"$mt`"", "-MohaaBase", "`"$base`"")
        try { $p.PriorityClass = "BelowNormal" } catch {}
        Log "byo: re-convert check started (pid $($p.Id))"
    } catch { Log "byo: skipped ($_)" }
}

# [servergui 2026-11-22] "Ultimate Assault Server" ("MOH Coop Server" before the rename) desktop shortcut, ONCE: the first launch that finds the server host window
# (hzm_server_gui.ps1, shipped through the manifest) creates it and writes servergui_shortcut.done. The marker is never
# removed, so a player who deletes the shortcut does not get it back. The installer writes the same marker when it makes
# the shortcut itself. Never blocks, never fails a launch.
function EnsureServerShortcut {
    try {
        $marker = Join-Path $app "servergui_shortcut.done"
        if (Test-Path -LiteralPath $marker) { return }
        $vbs = Join-Path $app "hzm_server_gui.vbs"
        if (-not (Test-Path -LiteralPath (Join-Path $app "hzm_server_gui.ps1")) -or -not (Test-Path -LiteralPath $vbs)) { return }
        $name = "Ultimate Assault Server.lnk"
        $desk = [Environment]::GetFolderPath("Desktop")
        $pub = [Environment]::GetFolderPath("CommonDesktopDirectory")
        if ($script:testDesk) { $desk = $script:testDesk; $pub = "" }
        $have = (Test-Path -LiteralPath (Join-Path $desk $name)) -or ($pub -and (Test-Path -LiteralPath (Join-Path $pub $name)))
        if (-not $have -and $desk) {
            $ws = New-Object -ComObject WScript.Shell
            $lnk = $ws.CreateShortcut((Join-Path $desk $name))
            $lnk.TargetPath = "$env:SystemRoot\System32\wscript.exe"
            $lnk.Arguments = "`"$vbs`""
            $lnk.WorkingDirectory = $app
            $ico = Join-Path $app "mohcoop_server.ico"
            if (-not (Test-Path -LiteralPath $ico)) { $ico = Join-Path $app "mohcoop.ico" }
            $lnk.IconLocation = "$ico,0"
            $lnk.Description = "Host Medal of Honor Ultimate Assault: dedicated server or host-and-play"
            $lnk.Save()
            Log "created the Ultimate Assault Server desktop shortcut"
        }
        Set-Content -LiteralPath $marker -Value "Ultimate Assault Server shortcut made $(Get-Date -Format s) - delete the shortcut freely, it is not recreated" -Encoding ascii
    } catch { Log "server shortcut skipped: $_" }
}

# [rebrand 2026-12-26] the mod is now "Medal of Honor Ultimate Assault": the shortcuts an earlier installer made get the new
# names, ONCE (rebrand_shortcuts.done, also written by the new installer). Only a shortcut that starts THIS install is touched;
# one the player renamed or deleted is left as it is; the new name already there and ours = the old one goes. The target, the
# folder and the icon file stay the same, so a failure leaves a working old shortcut. Never blocks, never fails a launch.
function RenameShortcuts {
    try {
        $marker = Join-Path $app "rebrand_shortcuts.done"
        if (Test-Path -LiteralPath $marker) { return }
        $dirs = @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs"))
        if ($script:testDesk) { $dirs = @($script:testDesk) }
        $names = @(@("MOH Trilogy Coop", "Medal of Honor Ultimate Assault"),
                   @("MOH Trilogy Coop - Report a Problem", "Medal of Honor Ultimate Assault - Report a Problem"),
                   @("MOH Coop Server", "Ultimate Assault Server"))
        $ws = New-Object -ComObject WScript.Shell
        $here = $app.TrimEnd("\")
        $done = 0
        foreach ($d in $dirs) {
            if (-not $d) { continue }
            foreach ($n in $names) {
                try {
                    $old = Join-Path $d ($n[0] + ".lnk"); $new = Join-Path $d ($n[1] + ".lnk")
                    if (-not (Test-Path -LiteralPath $old)) { continue }
                    if ($ws.CreateShortcut($old).WorkingDirectory.TrimEnd("\") -ne $here) { continue }
                    if (Test-Path -LiteralPath $new) {
                        if ($ws.CreateShortcut($new).WorkingDirectory.TrimEnd("\") -ne $here) { continue }
                        Remove-Item -LiteralPath $old -Force -ErrorAction Stop
                    } else {
                        Rename-Item -LiteralPath $old -NewName ($n[1] + ".lnk") -ErrorAction Stop
                    }
                    if ($n[0] -eq "MOH Coop Server") { $l = $ws.CreateShortcut($new); $l.Description = "Host Medal of Honor Ultimate Assault: dedicated server or host-and-play"; $l.Save() }
                    $done++
                } catch { Log "shortcut '$($n[0])' left as it is: $_" }
            }
        }
        if ($done) {
            Log "renamed $done shortcut(s) to Medal of Honor Ultimate Assault"
            # Windows keeps the old picture of mohcoop.ico until it is told to look again
            if (-not $script:testDesk) { try { Start-Process -FilePath "$env:SystemRoot\System32\ie4uinit.exe" -ArgumentList "-show" -WindowStyle Hidden } catch {} }
        }
        Set-Content -LiteralPath $marker -Value "shortcuts checked for the new name $(Get-Date -Format s)" -Encoding ascii
    } catch { Log "shortcut rename skipped: $_" }
}

function LaunchGame {
    RenameShortcuts
    EnsureServerShortcut
    if ($NoLaunch) { Log "-NoLaunch: update pass done, game not started"; exit }
    try {
        # never start a second copy (a game launched mid-update, or by another shortcut)
        if (Get-Process openmohaa -ErrorAction SilentlyContinue) { exit }
        ByoMaintain
        $exe = Join-Path $app "openmohaa.exe"
        # nothing to launch = a first install that did not finish: say why instead of failing in silence
        if (-not (Test-Path $exe)) { Show-InstallFailure; exit }
        $args = $ini["LaunchArgs"]
        if (-not $args) {
            # last-resort reconstruction from install_info.txt
            $gog = ""
            $infoFile = Join-Path $app "install_info.txt"
            if (Test-Path $infoFile) {
                $m = Select-String -Path $infoFile -Pattern "^GogPath=(.*)$"
                if ($m) { $gog = $m.Matches[0].Groups[1].Value }
            }
            $args = "+set fs_basepath `"$gog`" +set fs_homepath `"$app\home`" +set com_target_game 2"
        }
        # [user 2026-09-04] ALWAYS gl2, on the command line, for new installs AND updated old ones.
        # cl_renderer defaults to "opengl1" in the engine (cl_main.cpp:3231) and nothing ever set it,
        # so every player who installed the mod has been running gl1 - losing the whole gl2 visual
        # layer (the underwater pass is renderergl2-only) and, on gl1, hitting a DDS upload crash on
        # Omaha. The configs carry the same value, but $args here normally comes from updater.ini,
        # which the INSTALLER wrote and which therefore still holds the old renderer-less string on
        # every existing install. Appending fixes those without rewriting updater.ini, and setting it
        # on the command line beats the CVAR_LATCH delay: the player is on gl2 for THIS launch, not
        # the next one. -notmatch keeps it idempotent so it cannot accumulate.
        if ($args -notmatch "cl_renderer") { $args = "$args +set cl_renderer opengl2" }
        # [bug-3278] tell the in-game Report a Bug this launch came through the updater; a report from a game
        # started with openmohaa.exe directly then says so (the player may not be up to date). coop_report*
        # cannot be written by a server (cmd_filter.c), and +set does not archive it.
        if ($args -notmatch "coop_reportLauncher") { $args = "$args +set coop_reportLauncher updater" }
        Start-Process -FilePath $exe -ArgumentList $args -WorkingDirectory $app
    } catch {
        Log "LaunchGame FAILED: $_"
    }
    exit
}

# one-time migration: older patches baked the report webhook into report_problem.ps1;
# newer reporters read it from updater.ini. If the ini lacks the key, harvest it from the
# local legacy file BEFORE any update replaces that file with the secret-free version.
try {
    if (-not $ini["ReportWebhook"]) {
        $rp = Join-Path $app "report_problem.ps1"
        if (Test-Path $rp) {
            $m = Select-String -Path $rp -Pattern 'Webhook = "(https://discord[^"]+)"'
            if ($m) {
                $wh = $m.Matches[0].Groups[1].Value
                Add-Content -Path (Join-Path $app "updater.ini") -Value "ReportWebhook=$wh"
                $ini["ReportWebhook"] = $wh
                Log "migrated report webhook into updater.ini"
            }
        }
    }
} catch {}

# In-game "Report a Bug": export the webhook into a loose maintt cfg the game execs at launch
# (coop_reportwebhook.cfg). Kept OUT of the public pk3; regenerated here each launch so it tracks
# updater.ini. Empty/missing = the in-game reporter just says "not configured".
try {
    $wh = $ini["ReportWebhook"]
    if ($wh) {
        # [user 2026-08-22, bug-2030] WAS "$app\maintt", which does not exist. The game runs with
        # fs_homepath "$app\home" (see LaunchGame above) and every manifest file downloads to
        # "$app\home\maintt\", so the cfg was written nowhere - Test-Path failed, the `if` skipped
        # silently, and because this whole block sits in a try{} with no else it did not even log.
        # autoexec.cfg execs coop_reportwebhook.cfg faithfully; the file simply never existed, so
        # coop_reportWebhook stayed "" and the IN-GAME reporter was dead for every player since it
        # shipped. Create the directory rather than requiring it: on a fresh install this can run
        # before the first pk3 download.
        $mt = Join-Path $app "home\maintt"
        try { if (-not (Test-Path $mt)) { New-Item -ItemType Directory -Path $mt -Force | Out-Null } } catch {}
        if (Test-Path $mt) {
            Set-Content -Path (Join-Path $mt "coop_reportwebhook.cfg") -Encoding ASCII -Value @(
                "// AUTO-GENERATED by updater.ps1 from updater.ini - Discord webhook for in-game Report a Bug.",
                ('set coop_reportWebhook "' + $wh + '"'))
            Log "wrote coop_reportwebhook.cfg for in-game reporter"
            # [bug-3277] `seta` archived the URL into configs\omconfig.cfg, which the desktop reporter then uploaded raw.
            # The new exe reads this file (and updater.ini) directly; autoexec.cfg no longer execs it. Remove the line an
            # older build archived - from omconfig.cfg AND its omconfig.cfg.bak_* copies - case-insensitively.
            try {
                $l1 = [Text.Encoding]::GetEncoding(28591)
                $ocs = @(Join-Path $mt "configs\omconfig.cfg") + @(Get-ChildItem (Join-Path $mt "configs") -Filter "omconfig.cfg.bak_*" -File -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
                foreach ($oc in $ocs) {
                    if (Test-Path $oc) {
                        $t = [IO.File]::ReadAllText($oc, $l1)
                        $n = [regex]::Replace($t, '(?im)^[ \t]*seta?[ \t]+coop_reportWebhook[ \t][^\r\n]*(\r?\n)?', '')
                        if ($n -ne $t) { [IO.File]::WriteAllText($oc, $n, $l1); Log "removed the archived webhook line from $(Split-Path -Leaf $oc)" }
                    }
                }
            } catch { Log "WARN omconfig webhook cleanup failed: $_" }
        } else {
            Log "WARN could not create $mt - in-game reporter will say 'not configured'"
        }
    } else {
        Log "no ReportWebhook in updater.ini - in-game reporter will say 'not configured'"
    }
} catch { Log "WARN webhook seed failed: $_" }

# safety net: any unexpected terminating error still launches the game (functions above are defined)
trap { Log "UNEXPECTED: $_"; if (-not $script:failWhy) { $script:failWhy = "Something unexpected went wrong while installing." }; LaunchGame }

# 0. never fight a running game
if (Get-Process openmohaa -ErrorAction SilentlyContinue) { Log "game already running - skip update"; LaunchGame }

$manifestUrl  = $ini["ManifestUrl"]
$fallbackUrl  = $ini["ManifestUrlFallback"]
if (-not $manifestUrl) { Log "no ManifestUrl configured"; $script:failWhy = "The installer settings (updater.ini) are missing the download address. Please run the Medal of Honor Ultimate Assault installer again."; LaunchGame }

$curl = "$env:SystemRoot\System32\curl.exe"
if (-not (Test-Path $curl)) { $curl = "curl.exe" }

# 1. fetch remote manifest. Fetch BOTH the primary (GitHub CDN latest/download) and the fallback
# (raw.githubusercontent, git-backed = instant) and use whichever advertises the NEWER version.
# The CDN caches the "latest" redirect per-region and can serve a stale pointer for many minutes
# after a publish; without this a user's updater would see the old version and never update.
$tmpPrimary  = Join-Path $env:TEMP "mohcoop_manifest_p.json"
$tmpFallback = Join-Path $env:TEMP "mohcoop_manifest_f.json"
$tmpManifest = Join-Path $env:TEMP "mohcoop_manifest.json"
Remove-Item $tmpPrimary, $tmpFallback, $tmpManifest -Force -ErrorAction SilentlyContinue

function TryFetch($url, $out) {
    if (-not $url) { return $null }
    & $curl -fsSL --connect-timeout 4 --max-time 20 $url -o $out 2>$null
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $out)) { return $null }
    try { return Get-Content $out -Raw | ConvertFrom-Json } catch { return $null }
}
function VerKey($v) {
    # "1.1.32" -> comparable [version]; tolerates missing/odd values
    try { return [version]("$($v.version)".Trim()) } catch { return [version]"0.0.0" }
}
function SafeRelPath($p) {
    # the updater must never write outside its own install dir: reject absolute/rooted
    # paths and any '..' traversal. This protects the user's GOG install (including a
    # separately installed vanilla OpenMOHAA) from a malformed or tampered manifest.
    if (-not $p) { return $false }
    if ("$p" -match '\.\.') { return $false }
    if ("$p" -match '^[A-Za-z]:' -or "$p".StartsWith('\') -or "$p".StartsWith('/')) { return $false }
    return $true
}

$mp = TryFetch $manifestUrl  $tmpPrimary
$mf = TryFetch $fallbackUrl  $tmpFallback
if (-not $mp -and -not $mf) { Log "manifest fetch failed (offline?)"; $script:failWhy = "The download server could not be reached. Please check your internet connection."; LaunchGame }

$remote = $mp
Copy-Item $tmpPrimary $tmpManifest -Force -ErrorAction SilentlyContinue
if (-not $mp -or ($mf -and (VerKey $mf) -gt (VerKey $mp))) {
    $remote = $mf
    Copy-Item $tmpFallback $tmpManifest -Force
    if ($mp) { Log "fallback manifest ($($mf.version)) newer than CDN ($($mp.version)) - using fallback" }
}
if (-not $remote -or $remote.manifestVersion -gt 1) { Log "manifest version unsupported"; $script:failWhy = "This installer is too old for the current release. Please download the newest Medal of Honor Ultimate Assault installer."; LaunchGame }

# [srvperf 2026-10-04] "latest seen": the newest release this updater has seen, as plain text in the game's homepath.
# openmohaa.exe (v1.10.13+) reads it once at startup and shows "Update vX available - restart from the
# desktop shortcut" on the main menu while the RUNNING mod (coop_modVersion) is older - e.g. the update failed or was deferred
# below, or the game was started without this shortcut. The game makes no network call; an older exe never opens it.
try {
    $lsv = "$($remote.version)".Trim()
    if ($lsv -match '^[0-9]{1,4}(\.[0-9]{1,4}){0,3}$') {
        $lsd = Join-Path $app "home\maintt"
        if (-not (Test-Path $lsd)) { New-Item -ItemType Directory -Path $lsd -Force | Out-Null }
        Set-Content -Path (Join-Path $lsd "coop_latest_seen.txt") -Value $lsv -Encoding ASCII -NoNewline
    }
} catch { Log "latest-seen write skipped: $_" }

# 2. diff against the installed manifest (never full-disk hashing)
$installedPath = Join-Path $app "installed_manifest.json"
$installedMap = @{}
if (Test-Path $installedPath) {
    try {
        $inst = Get-Content $installedPath -Raw | ConvertFrom-Json
        foreach ($f in $inst.files) { $installedMap[$f.path] = $f.sha256 }
    } catch { Log "installed manifest unreadable - treating all as unknown" }
}

$work = @()
foreach ($f in $remote.files) {
    if (-not (SafeRelPath $f.path)) { Log "unsafe manifest path skipped: $($f.path)"; continue }
    $diskPath = Join-Path $app ($f.path -replace "/", "\")
    $disk = Get-Item $diskPath -ErrorAction SilentlyContinue
    $known = $installedMap[$f.path]
    if (-not $disk) { $work += $f; continue }
    if ($known -ne $f.sha256) { $work += $f; continue }
    # size sanity only for files users never edit (skip cfg: user settings may legitimately differ)
    if ($f.path -notlike "*.cfg" -and $disk.Length -ne $f.size) { $work += $f }
}
$deletes = @()
if ($remote.delete) { $deletes = @($remote.delete | Where-Object { (SafeRelPath $_) -and (Test-Path (Join-Path $app ($_ -replace "/", "\"))) }) }

if ($work.Count -eq 0 -and $deletes.Count -eq 0) {
    Copy-Item $tmpManifest $installedPath -Force -ErrorAction SilentlyContinue
    # clear the one-shot What's New trigger: the card shows on the first launch after an
    # update and stays hidden from then on (autoexec.cfg execs this file every launch)
    try { Set-Content -Path (Join-Path $app "home\maintt\whatsnew_pending.cfg") -Value "// up to date - no announcement" -Encoding ascii } catch {}
    Log "up to date (v$($remote.version))"
    LaunchGame
}

# [user 2026-12-22] AUTOMATIC UPDATES OFF (Coop Options > Field Settings, cvar coop_autoUpdate, archived by the game in
# omconfig.cfg). Only the launch-time update stops: a first or broken install still completes, the Ultimate Assault Server window's
# own update button and check box (-NoLaunch) are the host's separate choice, and the "latest seen" file above still lets
# the main menu say that an update is out. No readable setting = on, as always.
function AutoUpdateOff {
    try {
        $oc = Join-Path $app "home\maintt\configs\omconfig.cfg"
        if (-not (Test-Path -LiteralPath $oc)) { return $false }
        $m = @(Select-String -LiteralPath $oc -Pattern '^\s*seta?\s+"?coop_autoUpdate"?\s+"?([^"\s]*)"?')
        return ($m.Count -gt 0 -and $m[-1].Matches[0].Groups[1].Value -eq "0")
    } catch { Log "auto-update setting unreadable, updating as usual: $_"; return $false }
}
if (-not $NoLaunch -and (Test-Path (Join-Path $app "openmohaa.exe")) -and $installedMap.Count -gt 0 -and (AutoUpdateOff)) {
    Log "v$($remote.version) is out, automatic updates are off - starting the installed version"
    # as in the up-to-date case: the What's New card of the last update is a one-time card
    try { Set-Content -Path (Join-Path $app "home\maintt\whatsnew_pending.cfg") -Value "// automatic updates off - no announcement" -Encoding ascii } catch {}
    LaunchGame
}

$totalBytes = ($work | Measure-Object -Property size -Sum).Sum
$totalMB = [math]::Round($totalBytes / 1MB, 1)
Log "update to v$($remote.version): $($work.Count) file(s), $totalMB MB, $($deletes.Count) delete(s)"

# 3. preflight disk space (download volume + 200MB slack)
try {
    $drive = (Get-Item $app).PSDrive
    $freeMB = [math]::Round($drive.Free / 1MB)
    if ($freeMB -lt ($totalMB + 200)) {
        Log "disk space low ($freeMB MB free) - skipping update"
        $script:failWhy = "Not enough free disk space on drive $($drive.Name): the download needs about $([math]::Round(($totalMB + 200) / 1024, 1)) GB and $([math]::Round($freeMB / 1024, 1)) GB is free. Free up some space and try again."
        LaunchGame
    }
} catch {}

# progress UI (visible only when there is work). TopMost so it cannot open buried behind
# other windows, and the download loop pumps messages so it never ghosts to "Not Responding".
$ui = $null
try {
    if ($script:testDesk) { throw "sandbox test: no window" }
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $form = New-Object System.Windows.Forms.Form
    $form.Text = "Medal of Honor Ultimate Assault - updating to v$($remote.version)"
    $form.Size = New-Object System.Drawing.Size(480, 140)
    $form.StartPosition = "CenterScreen"
    $form.FormBorderStyle = "FixedDialog"
    $form.MaximizeBox = $false
    $form.TopMost = $true
    $form.ControlBox = $false   # no X: closing would not stop the update anyway
    $label = New-Object System.Windows.Forms.Label
    $label.Location = New-Object System.Drawing.Point(12, 15)
    $label.Size = New-Object System.Drawing.Size(440, 34)
    $label.Text = "Preparing... ($totalMB MB). The game starts by itself when this is done."
    $bar = New-Object System.Windows.Forms.ProgressBar
    $bar.Location = New-Object System.Drawing.Point(12, 58)
    $bar.Size = New-Object System.Drawing.Size(440, 24)
    $bar.Maximum = [int][math]::Max([math]::Ceiling($totalBytes / 1KB), 1)
    $form.Controls.Add($label); $form.Controls.Add($bar)
    $form.Show(); $form.Refresh()
    # [player report 2026-10-11, bug-3471] "the first install showed no progress bar, I had to open update.log to figure
    # out it was working in the background". launch_coop.vbs starts this script with window style 0 (hidden), and Windows
    # applies the launcher's show state to the FIRST window a process shows - so the Show() above was swallowed and the
    # progress window never appeared, on any update (only the later "Update Complete" box did). Sandbox repro: 13 s of
    # download with no window; with the re-show below it is up after 0.5 s. Hide + show again = a second show call,
    # which Windows honours.
    $form.Visible = $false; $form.Visible = $true; $form.Activate(); $form.Refresh()
    [System.Windows.Forms.Application]::DoEvents()
    $ui = @{ form = $form; label = $label; bar = $bar }
} catch { $ui = $null }

function Set-Progress($doneKB, $text) {
    if ($ui) {
        try {
            $ui.bar.Value = [math]::Min([int]$doneKB, $ui.bar.Maximum)
            $ui.label.Text = $text
            [System.Windows.Forms.Application]::DoEvents()
        } catch {}
    }
}

# 4. download everything to .tmp first, verify each. curl runs as a child process while
# this loop keeps the window painted and shows real byte progress.
$doneBytes = 0
$idx = 0
foreach ($f in $work) {
    $idx++
    $diskPath = Join-Path $app ($f.path -replace "/", "\")
    $tmpPath = "$diskPath.tmp"
    $dir = Split-Path -Parent $diskPath
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    $name = Split-Path -Leaf $f.path
    $fileMB = [math]::Round($f.size / 1MB, 1)

    $ok = $false
    foreach ($attempt in 1..2) {
        # a complete .tmp from an earlier interrupted run needs no download - just verification
        # (also avoids curl failing a resume of an already-complete file with HTTP 416)
        $have = 0
        if (Test-Path $tmpPath) { $have = (Get-Item $tmpPath).Length }
        if ($have -lt $f.size) {
            Log "downloading $($f.path) from $($f.url)"
            $curlArgs = "-fsL --retry 3 --retry-delay 2 -C - -o `"$tmpPath`" `"$($f.url)`""
            $p = Start-Process -FilePath $curl -ArgumentList $curlArgs -WindowStyle Hidden -PassThru
            while (-not $p.HasExited) {
                $cur = 0
                try { $cur = (Get-Item $tmpPath -ErrorAction SilentlyContinue).Length } catch {}
                $overall = $doneBytes + $cur
                Set-Progress ($overall / 1KB) ("Downloading $name  ($fileMB MB)  [file $idx of $($work.Count)]`n" +
                    "$([math]::Round($overall/1MB)) / $([math]::Round($totalBytes/1MB)) MB total")
                Start-Sleep -Milliseconds 250
            }
            if ($p.ExitCode -ne 0) {
                # resume of an already-complete file reports an error - let the hash decide then
                $have = 0
                if (Test-Path $tmpPath) { $have = (Get-Item $tmpPath).Length }
                if ($have -lt $f.size) { Log "curl exit $($p.ExitCode) on $($f.path) (attempt $attempt)"; continue }
            }
        } else {
            Log "reusing complete download for $($f.path)"
        }
        $fh = Get-FileHash -Path $tmpPath -Algorithm SHA256 -ErrorAction SilentlyContinue
        if ($fh -and $fh.Hash.ToLower() -eq $f.sha256.ToLower()) { $ok = $true; break }
        Log "hash mismatch on $($f.path) (attempt $attempt) - re-downloading from scratch"
        Remove-Item $tmpPath -Force -ErrorAction SilentlyContinue
    }
    if (-not $ok) {
        Log "download failed for $($f.path) - aborting update, launching existing install"
        $script:failWhy = "A file could not be downloaded after several tries ($name). This is usually a dropped or slow connection."
        if ($ui) { try { $ui.form.Close() } catch {} }
        LaunchGame
    }
    $doneBytes += $f.size
    Set-Progress ($doneBytes / 1KB) "Verified $name  [$idx/$($work.Count)]"
}

# if the game was started while we downloaded, do not swap files under it; the verified
# .tmp files stay put and the next launch applies them without re-downloading.
if (Get-Process openmohaa -ErrorAction SilentlyContinue) {
    Log "game started during download - update will apply on next launch"
    if ($ui) { try { $ui.form.Close() } catch {} }
    exit
}

# 5. swap: content first, engine binary group last (all verified, game not running)
Set-Progress ($totalBytes / 1KB) "Applying update..."
$engineFirst = @("openmohaa.exe", "cgame.dll", "game.dll", "renderer_opengl1.dll", "renderer_opengl2.dll")
$ordered = @($work | Where-Object { $engineFirst -notcontains $_.path }) + @($work | Where-Object { $engineFirst -contains $_.path })
foreach ($f in $ordered) {
    $diskPath = Join-Path $app ($f.path -replace "/", "\")
    $tmpPath = "$diskPath.tmp"
    $moved = $false
    foreach ($try in 1..3) {
        try { Move-Item -Force $tmpPath $diskPath -ErrorAction Stop; $moved = $true; break }
        catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $moved) { Log "SWAP FAILED for $($f.path) - next launch will retry"; $script:failWhy = "A downloaded file could not be put in place ($($f.path)). Another program may be holding it open - close it and try again."; if ($ui) { try { $ui.form.Close() } catch {} }; LaunchGame }
}
foreach ($d in $deletes) {
    Remove-Item (Join-Path $app ($d -replace "/", "\")) -Force -ErrorAction SilentlyContinue
    Log "retired $d"
}

# 6. persist state, then play
Copy-Item $tmpManifest $installedPath -Force
# arm the in-game What's New card (ui/coop_whatsnew.urc, changelog baked into the pk3 we just
# installed): autoexec.cfg execs this cfg every launch; the wait defers the pushmenu until the
# main menu is up. The next up-to-date launch rewrites this file empty = shown once per update.
try {
    Set-Content -Path (Join-Path $app "home\maintt\whatsnew_pending.cfg") -Value @"
// one-shot post-update announcement (cleared by the next up-to-date launch)
wait 300
pushmenu coop_whatsnew
"@ -Encoding ascii
} catch {}
Log "updated to v$($remote.version) OK"
if ($ui) { try { $ui.form.Close() } catch {} }
# always confirm a completed update with the version received - shown even when the
# progress-bar UI could not open. Auto-dismisses after 15s so it can never block play.
try {
    if ($script:testDesk) { throw "sandbox test: no popup" }
    $pop = New-Object -ComObject WScript.Shell
    $tail = if ($NoLaunch) { "The server files are up to date." } else { "The game will now start." }
    [void]$pop.Popup("Medal of Honor Ultimate Assault updated to v$($remote.version).`n`n$tail", 15, "Medal of Honor Ultimate Assault - Update Complete", 64)
} catch {}
LaunchGame
