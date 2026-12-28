# Medal of Honor Ultimate Assault

<p align="center"><img src="docs/badge.png" width="100%" alt="Medal of Honor Ultimate Assault: Allied Assault, Spearhead and Breakthrough in co-op"></p>

> *Medal of Honor Ultimate Assault is a love letter to the early Medal of Honor franchise.*

**Play the complete Allied Assault, Spearhead and Breakthrough campaigns in co-op, plus missions from Medal of Honor: Frontline and European Assault, with more planned.**

<p align="center">
<a href="https://github.com/MOHCoopTrilogy/releases/releases/latest/download/MOHCoopTrilogy-WebSetup.exe"><img src="https://img.shields.io/badge/Download%20%26%20Install-2ea44f?style=for-the-badge&logo=github&logoColor=white" alt="Download and install"></a>
&nbsp;
<a href="https://discord.gg/ukumnzBAhK"><img src="https://img.shields.io/badge/Join%20the%20Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white" alt="Join the Discord"></a>
&nbsp;
<a href="https://www.moddb.com/mods/medal-of-honor-ultimate-assault"><img src="https://img.shields.io/badge/ModDB-b8232f?style=for-the-badge" alt="ModDB page"></a>
</p>
<p align="center"><sub>One ~3 MB installer · you need your own GOG copy of MOH: Allied Assault War Chest · <b><a href="#install">How to install</a></b> · <b><a href="https://github.com/MOHCoopTrilogy/releases/releases/latest">Release notes</a></b></sub></p>

<p align="center"><img src="docs/screenshots/00-norway-banner.jpg" width="100%" alt="Norway: the facility goes up as the train pulls out"></p>

- **Three campaigns, 50+ missions**, built for 4 players (more than 4 can play, but expect some issues, and please report them): objectives, cutscenes, escorts and most vehicle rides work with your squad.
- **Four missions from Frontline and European Assault**, converted on your PC from your own disc.
- **A dozen multiplayer modes** with friends or bots, for up to 16.
- **New gunplay, smarter enemies, ragdolls, a full sound overhaul, HD visuals** and an Armory where everything is earned by playing.
- **Free, updates itself, and never touches your original game.**

Formerly MOH Coop Trilogy.<br>
Unofficial fan-made mod. Not affiliated with or endorsed by Electronic Arts.

> [!IMPORTANT]
> ### You must own the games
> This mod does **not** include Medal of Honor: Allied Assault, Spearhead, Breakthrough, Frontline or European Assault,
> and we do not provide them, their disc images or keys.
> - **The three campaigns** need your own copy of [MOH: Allied Assault War Chest](https://www.gog.com/game/medal_of_honor_allied_assault_war_chest) from GOG. The mod reads it from your PC.
> - **The Frontline and European Assault missions** need your own original disc of that game. They are converted on your PC from your disc and exist nowhere else. Without a disc, those missions are simply not there.

> [!IMPORTANT]
> ### 🎖️ Testers wanted - solo players and whole squads
> This is an **early alpha**, and we need people to play it. Grab some friends (or come find a squad), play
> through missions, and tell us what breaks, what feels off and what you love.
> **[Join the Discord](https://discord.gg/ukumnzBAhK)** to find games and send feedback. If something breaks, Start menu →
> **Medal of Honor Ultimate Assault - Report a Problem** sends us your logs in one click (up to v1.10.119 it is called
> *MOH Trilogy Coop - Report a Problem*).

> [!NOTE]
> **The name is new, the mod is the same.** Up to v1.10.119 the game, its shortcuts and its server app said *MOH Coop Trilogy*, *MOH Trilogy Coop* and *MOH Coop Server*; v1.10.120 renames them. The download files and web addresses keep `MOHCoopTrilogy`, so every install keeps updating.

## Install

1. **[Download the installer](https://github.com/MOHCoopTrilogy/releases/releases/latest/download/MOHCoopTrilogy-WebSetup.exe)** (~3 MB) and run it. It finds your GOG game and creates a **Medal of Honor Ultimate Assault** shortcut (up to v1.10.119: *MOH Trilogy Coop*). No admin rights needed.
2. **Launch from the shortcut.** The first launch downloads about 12 GB of game files from GitHub, with a progress bar. After that, each launch fetches only what changed.
   **Other downloads** (every file has a SHA-256 on the release page; see [WINDOWS_SECURITY.md](docs/public/WINDOWS_SECURITY.md) if Windows blocks something):
   - **WebSetup.exe**: pick this for a normal install (it finds your game and downloads everything).
   - **NoInstaller zip** (several parts, unzip all into your game folder; INSTALL.txt inside): pick this if Windows blocks the installer or you prefer to unzip by hand. Then always start the game with `Medal of Honor Ultimate Assault.bat`, which lands next to `openmohaa.exe`: `openmohaa.exe` started by itself is the plain original game, with no co-op.
   - **ModFilesOnly zip** (only on releases that do not change the exe/dll files): pick this if you already run the previous release and just want the new mod files.
3. **Host:** Multiplayer → Host Game → **Medal of Honor Ultimate Assault (Co-op)** (the top row; up to v1.10.119: *MOH Coop Trilogy (HZM)*), pick a mission, Launch Mission. **Join:** Multiplayer → Join Game, or `connect <ip>` in the console.

**Needs:** Windows, a GOG install of [MOH: Allied Assault War Chest](https://www.gog.com/game/medal_of_honor_allied_assault_war_chest), an internet connection, and about 10 GB free.

<details>
<summary>Your existing game is safe</summary>

The mod installs into its own folder (you pick it; the default is `%LOCALAPPDATA%\MOH Coop Trilogy`). It only *reads* your GOG game and never writes to it, and setup refuses any folder that would overwrite a game install. Uninstalling removes only the mod's folder.
</details>

<details>
<summary>Developer and debug tools are switched on</summary>

They ship enabled so testers can get unstuck (`coop_dev 1`: noclip, god, heal, teleport and more). There is no anti-cheat, so on public servers it's an honour system.
</details>

**Public co-op servers:** #1 and #2 run all three campaigns back to back, #3 plays Norway on repeat (listed as *MOH Coop Trilogy* until they are renamed). Find them in Multiplayer → Join Game.

## The missions, together

<table>
<tr>
<td width="50%" valign="top"><img src="docs/screenshots/v10116-sea.gif" width="100%" alt="Landing craft rising and falling on the waves off Omaha Beach"><br><b>Omaha Beach - The Landing</b><br>Ride in on a moving sea that lifts the boats, the players and everything that floats, then fight up the beach.</td>
<td width="50%" valign="top"><img src="docs/screenshots/v10106-canopies.gif" width="100%" alt="Paratroopers under their canopies between the searchlights"><br><b>Sticks in the Wind</b><br>Flak tears the tail off your C-47. The whole squad jumps into Normandy at night, each under their own parachute, then secures the drop zone and holds the windmill.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/screenshots/v10112-convoy.jpg" width="100%" alt="Foxhound at night: the convoy halftrack burns on the road"><br><b>Foxhound</b><br>A new objective: ambush a German supply convoy at night with PIATs, planted charges and a Bren for everyone.</td>
<td width="50%" valign="top"><img src="docs/screenshots/v11055-norway-boarding.jpg" width="100%" alt="Norway: holding the station until the train is boarded"><br><b>Escape from Trondheim</b><br>A rebuilt finale: rig the facility, radio the train, hold the station through a blizzard and leave as it all goes up.</td>
</tr>
</table>

**Frontline and European Assault, from your own disc.** Four missions so far: **Sealed Orders**, **Anchor & Anvil** and **Nijmegen Bridge** from *Frontline*, and **Their Dying Breath** from *European Assault*. The mod converts them on your PC from your own disc image; no disc content is in the download. They are still being finished, and more are planned.

### Vehicle rides with the whole squad

Rides the original made for one player now carry several:

- **Omaha Beach - The Landing** and **Sticks in the Wind**: everyone is in the landing craft, everyone is in the plane.
- **Special Delivery**: the squad rides the halftrack and the truck through Bastogne.
- **Operation Torch - Bizerte Harbor**: the truck takes several players through the gate, and one of them showing papers is enough.
- **Operation Husky - Caltagirone**: one player mans the jeep's gun. If they leave, someone else takes over.
- **Battle of Anzio**: the armored car drives on with several players aboard.

Not every ride is there yet: on **Invasion of Monte Cassino - Part 1** the others wait at the camp while the jeep drives, and with eight players the jeep on **Grounding the Airfield** can leave the first one behind.

### The objectives panel

<img src="docs/screenshots/objectives-panel.jpg" width="60%" alt="The objectives panel on Anchor and Anvil: five objectives, the current one marked with its distance and direction">

Press **O** to see every objective of the mission in one list, with the current one marked, how far away it is and in which direction. The compass bar points the way.

### Host your own server

<img src="docs/screenshots/server-window.png" width="80%" alt="The server window: pick the full campaign, one mission or a map rotation, and press Start server">

A **server launcher** comes with the mod, with its own desktop icon. No config files needed:

- Run a **dedicated server**, or **host and play** on the same PC.
- Pick the full campaign, one mission, or your own playlist of missions.
- Every co-op setting in plain words, with a search.
- It opens the firewall and router for you (it asks first), restarts the server after a crash, and can post to your Discord.
- See who is playing, how the server runs and what it recorded.

<sub>Shown with its new name, Ultimate Assault Server. Up to v1.10.119 it is called MOH Coop Server.</sub>

<!-- only the newest version stays here; at each release move the previous one to the top of docs/public/CHANGELOG.md -->
## What's new

Every earlier version: **[the full changelog](docs/public/CHANGELOG.md)**.

### v1.10.122 - For the Record

**Your Service Record is now a personnel file.** Rank, medals and progress are on the first page, and every challenge is one click away, sorted by category. There are pages for your guns and their finishes, the blueprints you have found and the orders of the day. Pin up to five challenges and they show in the mission. It opens from the main menu, in the lobby and in the middle of a mission.

**The corner with your ammunition is new.** It shows the clip, magazine, drum or belt your gun is fed from, with the rounds leaving it as you fire and the spares beside it. On a mounted machine gun you also see the barrel getting hot. Where you can use a mounted gun or rest your weapon, a key and a small picture tell you. To change it, open **Field Settings > Ammo**: Off, Simple or Detailed.

**Grenades and coming back**

- **I Despise Trains, Hold the Line** and **Heart of the Empire:** after a death you come back with the hand grenades you had. If you threw them all, you come back with none.
- Picking up a gun no longer adds or takes away grenades.
- With one long gun and no pistol, you no longer come back with empty hands.
- **The Command Post, Operation Husky - Gela** and **Invasion of Monte Cassino - Part 1:** your hands stay empty during the opening ride. Your gun comes up by itself when it ends.

**Fighting**

- **Taking cover at a wall:** every kind of gun is held in its own way, with both hands on it.
- **Leaning right while aiming:** other players see your cheek at the stock. Before, the rifle sank below your chin.
- **Heart of the Empire:** the soldier on the balcony is no longer invisible, and he keeps firing.
- **Enemies** who were only a head and two hands now wear their uniform.
- **Firing at night:** with the newer renderer, a soldier's back stays dark. Before, it turned pale with every shot.
- **Down on the ground:** the red light goes out while someone treats you, and comes back if they stop.
- **Desert Road** and **Grounding the Airfield:** the jeep no longer leaves without a gunner, and no longer leaves the first player behind.

**Joining and menus**

- Typing reconnect, or joining another server from inside a game, no longer throws you back to the main menu.
- **Service Record:** a new player who opens it for the first time inside a mission now sees the right numbers. Before, every challenge showed 0.
- **Pinned challenges:** when you clear them all inside a mission, or take off the last one, they stay off. Before, they came back.
- The lobby lists every objective once. Before, "Exfiltrate" could be there twice.
- The objectives panel no longer flickers.
- **Armory:** you can look through the finishes of as many guns as you like. Before, further finishes stayed empty after about 45 guns, and soldiers and shells in the mission could turn invisible. On a Frontline mission the game could end behind the Armory page, without a message, after about 30 guns.
- **Film editor:** you can hide the icons and names over players' heads. The choice is saved with the recording. Waypoints stay at the moment you set them, and Ctrl+Z takes back the last step.

Servers and players should update together.

You do not need to convert your discs again if you did so for v1.10.116.

## Screenshots

<table>
<tr>
<td width="50%"><img src="docs/screenshots/01-pressure.jpg" width="100%" alt="Feel the pressure of combat"></td>
<td width="50%"><img src="docs/screenshots/02-cinematic.jpg" width="100%" alt="New cinematic set-pieces"></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/03-progression.jpg" width="100%" alt="New progressions and ways to complete missions"></td>
<td width="50%"><img src="docs/screenshots/04-officers.jpg" width="100%" alt="Eliminate High Ranking Officers to win support"></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/05-challenges.jpg" width="100%" alt="Unlock skins, weapons and equipment through Service Record challenges"></td>
<td width="50%"><img src="docs/screenshots/v10114-bench.jpg" width="100%" alt="The new Armory: your kit lies on a workbench, and everything is earned by playing"></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/07-paratroopers.jpg" width="100%" alt="Your paratrooper squad holds the line and sets up a .30 cal you can take over"></td>
<td width="50%"><img src="docs/screenshots/08-storms.jpg" width="100%" alt="Storms you can feel: rain that reaches the ground, wet streets, lightning and blizzards"></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/09-pistol.jpg" width="100%" alt="Aim two-handed, and reload without ever leaving your sights"></td>
<td width="50%"><img src="docs/screenshots/10-double-barrel.jpg" width="100%" alt="New guns to earn, like the Double Barrel, each with finishes and variants"></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/v10107-drop-zone.gif" width="100%" alt="The Normandy drop zone: canopies and C-47s in the flak"></td>
<td width="50%"><img src="docs/screenshots/v10107-wall-blood.gif" width="100%" alt="Gore: limbs come off and blood marks the ground and walls"></td>
</tr>
</table>

## Features

<details>
<summary><b>Full-campaign co-op</b></summary>

- 50+ missions across all three campaigns with working objectives, cutscenes, escorts and vehicle rides
- **Down-But-Not-Out**: go down instead of dying, crawl, shoot from your back, and get revived by a teammate or your own medkit
- **Squad orders**: tell your paratroopers and recruits to follow, hold, take cover or attack where you point
- A squad lobby before every mission, and joining in the middle of one
- Optional **Last Man Standing** lives pool, spawn protection, and enemy counts that scale with your squad
- **Officer bosses** that radio in reinforcement waves; kill them for airstrike binoculars and supply-drop smoke
- Allied escorts go down instead of dying and can be revived
</details>

<details>
<summary><b>Multiplayer, modes and bots</b></summary>

- A dozen modes with friends or bots: Push, Base Assault, Domination, King of the Hill, CTF, Countdown, Assassination, Demolition, Gun Game, Freeze Tag, Prop Hunt, Last Man Standing
- Modifiers: One-Shot, One-Ammo, Hardcore, Realism
- Bots that play the objective
- Campaign maps playable in Push and Base Assault; XP and challenges carry across co-op and multiplayer
- Kept fully separate from co-op by an automated check on every build
</details>

<details>
<summary><b>The Armory and unlocks</b> (F7)</summary>

- Choose two primaries, a sidearm and a grenade from 70+ weapons, with live 3D previews
- Hundreds of weapon finishes and credited community model variants, plus helmets, uniforms and skins
- Everything is **earned, never bought or random**: through rank, challenges and hidden blueprints
- Changes made mid-mission land in your hands in seconds
</details>

<details>
<summary><b>Weapon feel and movement</b></summary>

- Guns have weight: recoil, recovery, sway and breathing scale with what you carry
- Aim down sights on its own key, with **reloads and bolt / pump work that keep you on target**
- Sprint and stamina, lean, go prone, vault, weapon bash, quick draw, take cover *(experimental)*
- Take over machine guns: man them, or carry them to a better spot
- First person, third person and a free camera on one key; emotes; deployable ammo boxes and sandbags
</details>

<details>
<summary><b>Enemies, ragdolls and gore</b></summary>

- Germans take cover, go prone, flank, retreat when hurt, and sometimes surrender (and can be recruited)
- AI grenades work again (an engine bug had blocked almost all of them)
- **Ragdolls** on by default: bodies land on what's under them and react to bullets and blasts (`coop_ragdoll 0` turns them off)
- **Gore** as a host setting (Off, Low, Full): wounds where you hit, blood on walls and ground, limbs that come off
- Enemies kick grenades away or throw them back
</details>

<details>
<summary><b>Audio</b></summary>

- Re-recorded guns from licensed sound libraries, 60 new explosions, and handling sounds for your hands
- Reverb by room type, occlusion through walls, HRTF for headphones, distant gunfire that sounds distant
- Near-miss cracks, tinnitus after close blasts, 1,389 unused retail voice lines restored
- A real mixer (Master, Music, SFX, Ambience, Dialogue) and an output-device picker
</details>

<details>
<summary><b>Visuals and weather</b></summary>

- Bundled HD texture, character, world, FX and sky packs
- Bloom, ambient occlusion, sharpening, MSAA and optional Frame Generation (beta)
- Rain, snow, dust storms and lightning with wet ground, puddles and water reflections
- Fire that spreads through grass and wood, thick smoke and new explosions
- Layered vehicle deaths, restored headlight glow, teammate and officer icons
</details>

<details>
<summary><b>HUD, progression and settings</b></summary>

- **Demo Studio**: record a mission, then film it with a free camera, slow motion, camera paths and photo mode
- A HUD that fades when things are quiet; Coop Settings, Advanced Graphics and Post-FX menus
- Persistent XP with 22 WW2 US Army ranks, 1,500+ challenges, Daily Orders, medals, and pinned challenge tracking
- A What's New report after each update and a Report a Bug button in game
</details>

<details>
<summary><b>Map and engine work</b></summary>

- Every campaign map repaired for co-op: objective failsafes, rebuilt convoy and jeep rides, the U-boat stealth mission made a real stealth mission, ~550 missing German soldiers restored on Spearhead and Breakthrough
- Engine limits raised (entities, models, sounds) with guards so they can't silently regress; dozens of crash fixes
- 2,000+ fixes logged with root causes: **[every fix, by area](docs/public/BUGFIXES.md)**
</details>

Look things up: **[Challenges](docs/public/CHALLENGES.md)** · **[Unlockables](docs/public/UNLOCKABLES.md)** · **[Maps](docs/public/MAPS.md)** · **[Demo Studio manual](docs/demo-editor/DEMO_EDITOR.md)**

## Known issues

The known issues listed under v1.10.122 in **[the changelog](docs/public/CHANGELOG.md)** still apply. **Newest and least tested:** the four own-disc missions, the U-boat pens and Norway finales, the multiplayer modes and bots, take cover, and the machine-gun seat on tanks.

Found something else? Use **Report a Problem**, post on [Discord](https://discord.gg/ukumnzBAhK), or open an [issue](https://github.com/MOHCoopTrilogy/releases/issues).

## What comes next

No dates and no promises: more missions from *Frontline* and *European Assault*, and better versions of what is already here.

## Want to contribute?

We are accepting community-made skins, weapons, maps and more, and we're always looking for testers, animators, mappers and artists. Feel free to post what you've made on **[Discord](https://discord.gg/ukumnzBAhK)**.

- Please send only work that is your own, or that you have its author's permission to share.
- **Note:** no one gets paid, including the developer. It's a passion project.

## Links

- **Discord:** https://discord.gg/ukumnzBAhK
- **ModDB:** https://www.moddb.com/mods/medal-of-honor-ultimate-assault
- **Downloads and release notes:** https://github.com/MOHCoopTrilogy/releases/releases
- **Field guides:** [all twenty-three, in this repository](docs/guides/README.md) · on ModDB: [getting started](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-getting-started) · [the missions](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-the-missions) · [challenges and medals](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-challenges-medals-and-the-service-record) · [unlockables](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-everything-you-can-unlock) · [hosting a server](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-hosting-with-the-server-launcher) · [recording and editing films](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-recording-and-editing-your-own-films) · [the Armory](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-the-armory) · [daily orders and the war map](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-daily-orders-and-the-war-map) · [disc missions](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-frontline-and-european-assault-missions) · [multiplayer modes](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-multiplayer-modes-and-bots) · [host rules](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-host-rules) · [controller](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-playing-with-a-controller) · [the TAB wheel](https://www.moddb.com/mods/medal-of-honor-ultimate-assault/tutorials/field-guide-the-tab-wheel)
- **Full lists:** [challenges](docs/public/CHALLENGES.md) · [unlockables](docs/public/UNLOCKABLES.md) · [missions](docs/public/MAPS.md) · [demo editor manual](docs/demo-editor/DEMO_EDITOR.md)

## Credits

- **chrissstrahl, Smithy (1337Smithy) and HaZardModding** - the original [HZM Coop Mod](https://github.com/HaZardModding/hzm-mohaa-coop-mod) this project builds on, and its testers and community ([hazardmodding.com](http://www.hazardmodding.com))
- **The OpenMOHAA team** - the open-source [engine](https://github.com/openmoh/openmohaa)
- **HD packs** by their authors: *MOHAA HD Project*, *HRRTM - HD Realism Texture Mod* (and its blood addon), HD gun sounds, geared soldiers and HD foliage packs, plus in-house upscales made for this project
- **Weapon models and finishes** by their original authors, credited individually in game; the Double Barrel shotgun mesh by **Jean PFP** (OpenGameArt, CC0). Archive-era content is included with attribution and removed on request
- **Sound design** from licensed professional sound libraries
- **2015, Inc. / Electronic Arts** - the original *Medal of Honor: Allied Assault* trilogy

## Legal

*Medal of Honor Ultimate Assault is an independent, non-commercial fan project, not affiliated with or endorsed by Electronic Arts, 2015 Inc. or any other Medal of Honor rights holder. "Medal of Honor" and all related names, marks and game assets remain the property of their owners.*

- **You must own the games.** The mod does not include Allied Assault, Spearhead, Breakthrough, Frontline or European Assault, and we do not provide them, their disc images or keys. It needs your own GOG copy of the trilogy, and your own original disc for the Frontline and European Assault missions.
- **Free, now and always.** No sales, no paid access, no ads and no donations. The project is paid for by its developer alone.
- **It is a mod, not a replacement.** It does not run without the original game and never changes your copy of it.
- **Rights holders:** if anything here concerns you, [open an issue](https://github.com/MOHCoopTrilogy/releases/issues) or reach the team on [Discord](https://discord.gg/ukumnzBAhK). We will answer quickly and remove what you ask us to.

## License

- **Engine fork** - GPLv2, source at [MOHCoopTrilogy/openmohaa](https://github.com/MOHCoopTrilogy/openmohaa) (upstream [openmoh/openmohaa](https://github.com/openmoh/openmohaa))
- **Mod scripts and content** - the original HZM Coop Mod's terms; see `hzm_legal.txt` in the [mod repo](https://github.com/MOHCoopTrilogy/hzm-mohaa-coop-mod)
- **Game assets** - remain their owners' property

## For developers

| Repo | Holds |
|---|---|
| [MOHCoopTrilogy/releases](https://github.com/MOHCoopTrilogy/releases) | This repo: downloads, the update manifest, the build and installer pipeline (`build.ps1`, `installer/`, `updater/`, `publish_release.ps1`) |
| [MOHCoopTrilogy/hzm-mohaa-coop-mod](https://github.com/MOHCoopTrilogy/hzm-mohaa-coop-mod) | Mod source: scripts, UI, configs, assets |
| [MOHCoopTrilogy/openmohaa](https://github.com/MOHCoopTrilogy/openmohaa) | Engine fork source (GPLv2) |
