# Where the old name was, and what became of it

Old names: MOH Coop Trilogy, Medal of Honor Coop Trilogy, MOH Trilogy Coop, MOH Coop Server.
New: **Medal of Honor Ultimate Assault**, short **Ultimate Assault**. Branches: `rebrand-120` (root, mod), `rebrand-120-eng`.

## Changed

| Place | Old | New |
|---|---|---|
| README, docs/public, badge | MOH Coop Trilogy | Medal of Honor Ultimate Assault, once "Formerly MOH Coop Trilogy" |
| Game window title, dedicated console title | OpenMoHAA | Medal of Honor Ultimate Assault |
| Icon of the exe, window, shortcuts, installers, server window | three old icons | icon D, Allied star (`docs/tools/brand/gen_brand.py`) |
| Main menu board (attic) | MEDAL OF HONOR in chalk | MEDAL OF HONOR / ULTIMATE ASSAULT |
| Multiplayer > Start Game, top row | MOH Coop Trilogy (HZM) | Medal of Honor Ultimate Assault (Co-op) |
| Host a co-op game, foot line | MOH Trilogy Coop - based on the HaZardModding (HZM) Coop Mod | Ultimate Assault - based on the HaZardModding (HZM) Coop Mod |
| Join Game, network line | Load MOH Trilogy Coop Network-Client Configuration | Load Ultimate Assault Network-Client Configuration |
| Loading hint | ... > MOH Coop Trilogy (HZM), then pick a mission. | ... > Medal of Honor Ultimate Assault. Pick a mission. |
| What's New card | release name only | name line, "Formerly MOH Coop Trilogy", the campaign line |
| First-launch setup, page 1 | This is how your game is set. | This is how Ultimate Assault is set. |
| Credits | starts with HZM Primary Development | new first section: name, unofficial fan-made mod, not affiliated with EA. All credits unchanged |
| Update notice in the menu | restart via the MOH Coop Trilogy shortcut | restart from the desktop shortcut |
| Problem reports (game, desktop, freeze) | MOH Coop ... report | Medal of Honor Ultimate Assault report / Ultimate Assault report |
| Server window: title, heading, dialogs, Discord name | MOH Coop Server | Ultimate Assault Server |
| Server name a new profile starts with | MOH Coop Server | Ultimate Assault Server (existing profiles keep theirs) |
| Server name when the game host has none | HZM Coop Server | Ultimate Assault Server |
| Shortcuts | MOH Trilogy Coop; ... - Report a Problem; MOH Coop Server | Medal of Honor Ultimate Assault; ... - Report a Problem; Ultimate Assault Server |
| Setup programs: name, all texts, entry in Windows' app list | MOH Coop Trilogy (HZM Extended) | Medal of Honor Ultimate Assault |
| Updater windows and messages | MOH Coop Trilogy | Medal of Honor Ultimate Assault |
| Release title, INSTALL.txt, Discord post | MOH Coop Trilogy ... | Medal of Honor Ultimate Assault ... |

## Kept

| Place | Reason |
|---|---|
| github.com/MOHCoopTrilogy and every address made from it | every updater reads its update list there |
| Download names MOHCoopTrilogy-WebSetup.exe, MOHCoopTrilogy-NoInstaller-..., -ModFilesOnly-... | the updater does not look for them (it follows the addresses in the update list), but the README's permanent download link, links on other sites and the download counter do |
| Default folder `%LOCALAPPDATA%\MOH Coop Trilogy`, AppId | existing installs live there; the AppId makes a new setup find the old one |
| `%LOCALAPPDATA%\MOHCoopServer`, its start-with-Windows entry, firewall rule and router entry names | existing server profiles, passwords and rules would be lost or doubled |
| `mohcoop.ico`, `mohcoop_server.ico` (file names) | existing shortcuts point at them |
| MOHCoop-Report-*.zip, the tag in reports, the updater's lock name | checked by the uploader; the tag must stay the same for one PC |
| OpenMoHAA as product name in the version string | sent on the wire, and a credit |
| pk3, cvar, command, branch names; "HZM" in them | technical |
| "HZM Coop Mod", "HZM CO-OP SERVER" (Join Game) | HaZardModding's own mod and server |
| MEDAL OF HONOR / BREAKTHROUGH in the classic room's picture | the original game's picture |
| Converter sources and `byo_convert.ps1` (first comment line) | not visible; a change would make every player convert again |
| Old release notes and `docs/public/CHANGELOG.md` | history |
| `public_servers/` server names (MOH Coop Trilogy #1 to #3) | live servers, not mine to touch: new text "Ultimate Assault #1 - discord.gg/ukumnzBAhK" |

## Pictures

| Picture | State |
|---|---|
| `docs/badge.png`, `installer/mohcoop.ico`, `installer/servergui/mohcoop_server.ico`, `misc/openmohaa.ico` + `code/sdl/sdl_icon.h` (engine) | made again |
| `docs/tools/assets/radiokey/textures/menu/hzm_atc_chalk.jpg` | made again, ships in the radiokey pak |
| `docs/screenshots/v11069-owndiscs.jpg`, `v11043-attic-chalkboard.jpg` | show the old menus, only used in the changelog: kept |
| `docs/screenshots/server-window.png`, `objectives-panel.jpg` | new |
