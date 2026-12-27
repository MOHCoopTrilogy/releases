# Medal of Honor Ultimate Assault

<p align="center"><img src="docs/badge.png" width="100%" alt="Medal of Honor Ultimate Assault: Allied Assault, Spearhead and Breakthrough in co-op"></p>

**Play the complete Allied Assault, Spearhead and Breakthrough campaigns in co-op, plus missions from Medal of Honor: Frontline and European Assault, with more planned.**

> *Medal of Honor Ultimate Assault is a love letter to the early Medal of Honor franchise.*

Formerly MOH Coop Trilogy.<br>
Unofficial fan-made mod. Not affiliated with or endorsed by Electronic Arts.

<p align="center"><img src="docs/screenshots/00-norway-banner.jpg" width="100%" alt="Norway: the facility goes up as the train pulls out"></p>

<p align="center">
<a href="https://github.com/MOHCoopTrilogy/releases/releases/latest/download/MOHCoopTrilogy-WebSetup.exe"><img src="https://img.shields.io/badge/Download%20%26%20Install-2ea44f?style=for-the-badge&logo=github&logoColor=white" alt="Download and install"></a>
&nbsp;
<a href="https://discord.gg/ukumnzBAhK"><img src="https://img.shields.io/badge/Join%20the%20Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white" alt="Join the Discord"></a>
&nbsp;
<a href="#install"><img src="https://img.shields.io/badge/How%20to%20install-24292f?style=for-the-badge" alt="How to install"></a>
</p>
<p align="center"><sub>One ~3 MB installer · needs a GOG copy of MOH: Allied Assault War Chest · <b><a href="https://github.com/MOHCoopTrilogy/releases/releases/latest">Release notes</a></b></sub></p>

> [!IMPORTANT]
> ### 🎖️ Testers wanted - solo players and whole squads
> This is an **early alpha**, and we need people to play it. Grab some friends (or come find a squad), play
> through missions, and tell us what breaks, what feels off and what you love.
> **[Join the Discord](https://discord.gg/ukumnzBAhK)** to find games and send feedback. If something breaks, Start menu →
> **Medal of Honor Ultimate Assault - Report a Problem** sends us your logs in one click (up to v1.10.119 it is called
> *MOH Trilogy Coop - Report a Problem*).

All three campaigns are **built for 4 players** (multiplayer modes scale to 16). Built on the [HaZardModding Coop Mod](https://github.com/HaZardModding/hzm-mohaa-coop-mod) and a custom fork of the [OpenMOHAA](https://github.com/openmoh/openmohaa) engine, then heavily extended: weighty guns, aimed reloads, ragdolls, an unlockable Armory, smarter enemies, a full audio overhaul and HD visuals. Updates install themselves at every launch, and your original game is never touched.

**Frontline and European Assault:** four missions so far - Sealed Orders, Anchor & Anvil and Nijmegen Bridge from *Frontline*, Their Dying Breath from *European Assault*. They are converted on your PC from your own disc image; no disc content is in the download. They are still being finished, and more are planned.

> [!NOTE]
> **The name is new, the mod is the same.** Up to v1.10.119 the game, its shortcuts and its server app still say *MOH Coop Trilogy*, *MOH Trilogy Coop* and *MOH Coop Server*; the next update renames them. The download files and web addresses keep `MOHCoopTrilogy`, so every install keeps updating.

## Install

1. **[Download the installer](https://github.com/MOHCoopTrilogy/releases/releases/latest/download/MOHCoopTrilogy-WebSetup.exe)** (~3 MB) and run it. It finds your GOG game and creates a **Medal of Honor Ultimate Assault** shortcut (up to v1.10.119: *MOH Trilogy Coop*). No admin rights needed.
2. **Launch from the shortcut.** The first launch downloads about 8 GB of game files from GitHub, with a progress bar. After that, each launch fetches only what changed.
   **Other downloads** (every file has a SHA-256 on the release page; see [WINDOWS_SECURITY.md](docs/public/WINDOWS_SECURITY.md) if Windows blocks something):
   - **WebSetup.exe**: pick this for a normal install (it finds your game and downloads everything).
   - **NoInstaller zip** (several parts, unzip all into your game folder; INSTALL.txt inside): pick this if Windows blocks the installer or you prefer to unzip by hand.
   - **ModFilesOnly zip** (only on releases that do not change the exe/dll files): pick this if you already run the previous release and just want the new mod files.
3. **Host:** Multiplayer → Start Game → **Medal of Honor Ultimate Assault** (the top row; up to v1.10.119: *MOH Coop Trilogy (HZM)*), pick a mission, Apply. **Join:** Multiplayer → Join Game, or `connect <ip>` in the console.

**Needs:** Windows, a GOG install of [MOH: Allied Assault War Chest](https://www.gog.com/game/medal_of_honor_allied_assault_war_chest), an internet connection, and about 10 GB free.

<details>
<summary>Your existing game is safe</summary>

The mod installs into its own folder (you pick it; the default is `%LOCALAPPDATA%\MOH Coop Trilogy`). It only *reads* your GOG game and never writes to it, and setup refuses any folder that would overwrite a game install. Uninstalling removes only the mod's folder.
</details>

<details>
<summary>Developer and debug tools are switched on</summary>

They ship enabled so testers can get unstuck (`coop_dev 1`: noclip, god, heal, teleport and more). There is no anti-cheat, so on public servers it's an honour system.
</details>

## What's new

### v1.10.118 - Firm Footing

<img src="docs/screenshots/v10118-feet.gif" width="80%" alt="Slow motion of a sprinting player, v1.10.117 on the left with a foot folded up against the shin, v1.10.118 on the right with the feet moving as they should">

- **Sprinting:** since v1.10.117, feet bent wrongly while sprinting. That is fixed.
- **Joining a server right after starting the game** no longer leaves you with a black screen.
- **Changing your uniform in the Armory** keeps the gun in your right hand. Before, other players could see it hanging from the left one.
- **After your last life** you stay a spectator. Picking a team no longer lists you with the Allies.
- **Operation Husky - Caltagirone:** other players see the jeep's gunner at the gun, no longer standing on the hood.
- **Close shotgun hits** take a head off only once. Before, a second one could fly off and leave the collar open.
- **The Nebelwerfer Hunt:** shells no longer hurt you deep inside the church.
- **Rifle blows:** a soldier's blow hits the man he strikes at. Before, it could hurt someone far away.
- **Soldiers who fall back** now head for a place nearby instead of one far out of reach.

Servers and players should update together.

You do not need to convert your discs again if you did so for v1.10.116.

Known issues:

- Omaha Beach - The Landing: one of the later boats can come in empty, and men of the later boats can appear in view.
- Omaha Beach - The Landing: there is less blood on the water further from the shore than in v1.10.115.
- Omaha Beach - The Landing: from a free camera, when spectating or in recordings, a white gap can show in the sea beside a moving landing craft, and grey strips behind your own boat.
- Frontline missions: the barrel of a manned MG 42 can still jerk to a wrong angle for a moment while it fires.
- Their Dying Breath: a Panzer can destroy itself with its own shell.
- Their Dying Breath: in the crypt you can slide into a narrow gap beside the sand and not climb out. Type kill in the console (~) and you come back at the last checkpoint.
- Grounding the Airfield: with eight players, the jeep can leave the first one behind, and riders can float behind the jeep.
- After your last life, the team menu can still open. Picking a team there does nothing.
- Two Nagant revolvers and the Welrod each have one finish that still shows no emblem.

### v1.10.117 - On Your Feet

<img src="docs/screenshots/v10117-getup.gif" width="60%" alt="A revived player gets up from the ground in one movement">

<img src="docs/screenshots/v10117-sprint1.gif" width="49%" alt="A player sprints with a submachine gun"> <img src="docs/screenshots/v10117-sprint2.gif" width="49%" alt="A player sprints while crouched and stays low">

- **Getting revived:** in co-op you now get up in one movement, from the ground to your feet. You take no damage until you can move again.
- **When you are down:** you lie on your back to aim and shoot, and crawl forward on your belly. Reloading a revolver on the ground has its own movements.
- **Sprinting:** with a rifle, submachine gun, machine gun, shotgun or pistol, players now have a run of their own. If you are already crouched, sprint keeps you low. Crouching out of a sprint still starts a slide.
- **Pistols:** players aim them with both hands, and everyone else can see it.
- **Operation Torch - Bizerte Harbor:** the truck gets through the first gate with several players aboard. One player showing papers is enough, and it does not matter who. The empty truck no longer runs players over. Whoever comes back while everyone is still in uniform keeps the disguise.
- **Operation Torch - Bizerte Harbor:** when the alarm is switched off, all sirens fall silent.
- **Operation Husky - Caltagirone:** whoever comes off the jeep's gun during the ride gets back on. If that player has left, someone else takes the gun.
- **Sealed Orders:** five challenges that never counted can now be earned: Breakthrough, Sniper's Last Stand, Several Bridges Too Far, Patterson's Promise, and Signed, Sealed, Delivered.
- **Sealed Orders:** a hit on the tank at the bridge no longer leaves black smoke standing over it.
- **Clear Skies** on Nijmegen Bridge now gives you five minutes instead of two.
- **Pole Position** in The Hunt for the King Tiger - Destroyed Village counts all three poles.
- **After every spawn** you are protected for the full time. Before, a hit could get through after about two seconds.

Servers and players should update together. With different versions, some movements of other players look wrong.

You do not need to convert your discs again if you did so for v1.10.116.

Known issues:

- Omaha Beach - The Landing: one of the later boats can come in empty, and men of the later boats can appear in view.
- Omaha Beach - The Landing: there is less blood on the water further from the shore than in v1.10.115.
- Omaha Beach - The Landing: from a free camera, when spectating or in recordings, a white gap can show in the sea beside a moving landing craft, and grey strips behind your own boat.
- Frontline missions: the barrel of a manned MG 42 can still jerk to a wrong angle for a moment while it fires.
- Their Dying Breath: a Panzer can destroy itself with its own shell.
- Their Dying Breath: in the crypt you can slide into a narrow gap beside the sand and not climb out. Type kill in the console (~) and you come back at the last checkpoint.
- Grounding the Airfield: with eight players, the jeep can leave the first one behind, and riders can float behind the jeep.
- After your last life, the team menu can still list you with the Allies. You keep watching until the mission restarts.
- Operation Husky - Caltagirone: other players can briefly see the jeep's gunner standing on the hood while it drives.
- If you join a server from the console before the main menu has finished loading, right after starting the game or right after leaving a server, the screen can stay black. Open the console (~) and type uiveil 0 0.
- Two Nagant revolvers and the Welrod each have one finish that still shows no emblem.

### v1.10.116 - Rising Tide

<img src="docs/screenshots/v10116-sea.gif" width="99%" alt="Landing craft rising and falling on the waves off Omaha Beach">

<img src="docs/screenshots/v10116-boat.jpg" width="49%" alt="A landing craft on the moving sea"> <img src="docs/screenshots/v10116-water.jpg" width="49%" alt="A soldier wading through the waves at Omaha Beach">

- **Omaha Beach - The Landing has a moving sea.** Waves now lift the boats, the players, the bodies and everything that floats. With the Low or Medium graphics preset, or with Water Reflections off, the sea stays flat, but the landing craft still rise and fall.
- **Omaha soldiers keep clear of the beach obstacles** and no longer get stuck in them or stand on top of them.
- **Invasion of Monte Cassino - Part 1:** players who wait at the camp no longer stop the jeep, and nobody is pushed through the ground after the truck crash. The others still wait at the camp during the ride.
- **Battle of Anzio:** the armored car drives on with several players aboard. At the end of the ride everyone lands on solid ground.
- **Operation Husky - Caltagirone:** the jeep no longer stops for good beside a truck.
- **Drop the Span:** you can look around and use your weapons from the start.
- **Special Delivery and Drop the Span:** a player who joins or comes back during the ride no longer destroys the truck or the tank.
- **Disc missions:** soldiers hold their guns with both hands, and their guns look sharper.
- **Disc missions:** comrades make room for you in doorways and on stairs.
- **Sealed Orders, Anchor & Anvil and Nijmegen Bridge:** enemy grenades and rockets hurt as in the original game.
- **Sealed Orders:** the snipers at the bridge stay at their posts.
- **Places where you could get stuck are fixed:** the rubble yard in Sealed Orders, and the small dark room there with no way out: you can no longer jump in through its low window. The hole behind the train in Anchor & Anvil is closed.
- **Nijmegen Bridge:** the mounted machine guns stand on their tripods.
- **Their Dying Breath:** the graveyard gate opens the right way, into the graveyard, and no longer blocks the gateway.
- **Their Dying Breath:** the tanks fire only within the range of the original game, and not the moment they see you.
- **Anchor & Anvil:** soldiers on balconies often did not fire at you. Now they do.
- **Armory:** the Gewehr 98, G98 Scoped, C96 and Webley have proper wood and metal instead of plain beige.

**Please convert your discs again**, Frontline and European Assault. Old conversions keep working, but without the fixes for the disc missions.

Known issues:

- Omaha Beach - The Landing: one of the later boats can come in empty, and men of the later boats can appear in view.
- Omaha Beach - The Landing: there is less blood on the water further from the shore than in v1.10.115.
- Omaha Beach - The Landing: from a free camera, when spectating or in recordings, a white gap can show in the sea beside a moving landing craft, and grey strips behind your own boat.
- Frontline missions: the barrel of a manned MG 42 can still jerk to a wrong angle for a moment while it fires.
- Their Dying Breath: a Panzer can destroy itself with its own shell.
- Their Dying Breath: in the crypt you can slide into a narrow gap beside the sand and not climb out. Type kill in the console (~) and you come back at the last checkpoint.
- Operation Torch - Bizerte Harbor: the truck can stay at the first gate, most often when several players ride along. When it stops, everyone aboard should press fire right away to show their papers; that gives you the best chance. If the gate stays shut, restart the mission.
- Grounding the Airfield: with eight players, the jeep can leave the first one behind, and riders can float behind the jeep.
- Sealed Orders: after the first rocket hits the tank at the bridge, thick black smoke stays over it. Five challenges cannot be earned: Breakthrough, Sniper's Last Stand, Several Bridges Too Far, Patterson's Promise, and Signed, Sealed, Delivered.
- Clear Skies on Nijmegen Bridge can hardly be done within its two minutes, and Pole Position in The Hunt for the King Tiger - Destroyed Village only counts one pole per playthrough.
- Two Nagant revolvers and the Welrod each have one finish that still shows no emblem.

### v1.10.115 - Show Your Colors

- **Finish emblems show.** The five finishes that come with an emblem (Airborne, Airborne 101st, Afrika Korps, Parade and Trench Art) now show it on the workbench, in your hands, on other players' guns and on dropped guns. The Armory switch "Emblem that came with the finish" takes it off again.
- **The M1903 has no scope and no longer zooms.** You now aim over its iron sights. It shoots as accurately as the Springfield M1903, in co-op and multiplayer.
- **SMLE Scoped, G98 Scoped and Silenced Mosin** aim through their own scope.
- **Better gun pictures.** The Bren is dark steel instead of pale blue-grey. The drum Thompson is no longer nearly black. The SMLE Scoped and the M1903 have brown wood and blued steel. The sniper and silenced Garands match the normal Garand, and the gap at the back is closed.
- **Anchor & Anvil:** the warehouse door opens every time. The low sill behind the truck garage no longer stops you. The walkway that comes down no longer closes around a player who stands in it.
- **Their Dying Breath:** a wreck no longer closes around you if you stand beside the radio tower, the railgun or a Panzer when it blows up.
- **Coming back after a death** no longer puts the team in a place it cannot leave, in Sealed Orders and Anchor & Anvil.
- **Their Dying Breath:** grenades and tank shells hurt as in the original game. Close by they are as deadly as before, farther away they hurt less, and cover protects you.
- **Sealed Orders and Anchor & Anvil:** ladders no longer set you down inside a soldier standing at the top.
- **Sticks in the Wind and Foxhound:** the smoke of big explosions is dark now, to match the night.
- **Rain on the view:** raindrops now cling, run down and dry instead of sitting there as pale beads. You see a few when you look ahead, more when you look up, and none under a roof.
- Soldiers no longer lose their animations when you play several disc missions one after the other.
- In rare cases, a bullet that went through an object could make a soldier impossible to kill. That's fixed.
- Paratroopers who get lost are no longer set down right next to you where there's no room. On Sealed Orders, that could block the low passage to the clipboard.
- Operation Torch - Bizerte Harbor: if nobody was alive or connected when the truck ride ended, players could get stuck on the truck. That's fixed.

<img src="docs/screenshots/v10115-emblems.jpg" width="49%" alt="Six guns on the workbench, each with the emblem of its finish"> <img src="docs/screenshots/v10115-garand.jpg" width="49%" alt="The M1 Garand in the Airborne finish with the 82nd Airborne patch on its stock">

Also in this update:

- In the Armory, the Bren and the Vickers-Berthier lie the right way up.
- The ring of a rifle scope is solid. Bright walls no longer glow through it.

Known issues:

- Places where you can still get stuck in the disc missions, among others (restarting the mission helps):
  - Their Dying Breath: a narrow corner of the crypt.
  - Sealed Orders: the rubble yard below the broken wooden floor, in the ruin with the stained glass window, and the small dark room behind the low window across from the green double door.
- Battle of Anzio: with a second gunner on the armored car, it only drives while both gunners hold the forward key, and it stops for good if both gunners die. With three or more players, some can be stuck in the ground after the jump at the end of the ride; coming back after a death should free them.
- Invasion of Monte Cassino - Part 1: the medic jeep can get stuck if another player stands in front of it when the ride starts, and the mission doesn't go on. Keep the road ahead of it clear.
- Their Dying Breath: the graveyard gate opens the wrong way and can block the gateway.
- Frontline missions: the barrel of a manned MG 42 can still jerk to a wrong angle for a moment while it fires.
- Two Nagant revolvers and the Welrod each have one finish that still shows no emblem.

You do not need to convert your discs again.

### v1.10.114 - Kit Check

- **A new Armory.** Your gun lies on a workbench and you turn it with the mouse. Finishes, engraving, emblems and your soldier are all in one place. It opens with F7 in a game and from the LOADOUT button in the lobby.
- **A short setup on your first start.** Four pages with 16 settings, each with a plain explanation. You see it once. Later you find it under Options, Gameplay, SETUP, and in Field Settings.
- **Host Rules are in a clearer order**, with the same names as before. A dedicated server started from the menu now takes over all of them.
- **Joining works at once.** Pick Allies and you are in, also when you come back from Spectator. A player who is out of lives stays out until the round ends.
- **Airborne drop to Foxhound:** the radio man also hands every player a PIAT with four rockets. If you chose a bazooka in the Armory, you keep the bazooka.
- **Foxhound:** grenades and shells now hit the convoy trucks instead of flying through them.
- **Nijmegen:** the charges under the bridge can now be defused on foot, so the mission can be finished.
- **Airborne drop:** the plane that crashes at the house is solid now. The Germans from the west now climb the fence where it is low.
- **Auto cover knows where you are.** A narrow hallway no longer pulls you against the wall. Real cover works as before.

<img src="docs/screenshots/v10114-bench.jpg" width="49%" alt="The new Armory: a soldier, a gold BAR with an emblem, a Thompson and a Colt on the workbench"> <img src="docs/screenshots/v10114-engraving.jpg" width="49%" alt="Placing the 82nd Airborne patch on the receiver of the BAR">

Also in this update:

- The game could close when a head came off in a busy fight. That is fixed.
- A crash when the map changed while you were at a gun mount is gone.
- Men with a bazooka or a PIAT react when they are hit. They used to freeze.
- A shot fired close to a man lights him without a white flash.

Known issues:

- The Armory switch "Emblem that came with the finish" saves, but shows nothing yet.
- The Bren and the Vickers-Berthier lie upside down in the Armory. In your hands they are right.
- Frontline missions: the barrel of a manned MG 42 can still jerk to a wrong angle for a moment while it fires.
- Anchor & Anvil: the second warehouse door can stay shut.

You do not need to convert your discs again.

### v1.10.113 - Man the Gun

- **Take the machine guns.** When a machine gun's crew is gone, walk up to it and press Use to man it, or hold Use to take it with you. Hold Use for a second to put it down again. It keeps its rounds. This works for German MG 42s and for your own squad's .30 cal.
- **The Panzerfaust fires its warhead again**, on every map.
- **Your squad's .30 cal man sets up where you send him**, and he no longer waits behind a standing player.
- **MG 42 nests on the Spearhead and Breakthrough maps open fire.** They stayed silent before. A nest also fires on after a reload, and turns to another player when it has lost sight of the first.
- **Berlin: tanks give you a chance.** A tank needs a good two seconds from seeing you to firing, and it ignores a player who waits to respawn.
- **Berlin: the rocket launcher at the third tank** lies where you can reach it and hit the tank. Every player can take a supply launcher, every time.
- **Airborne drop.** Your leg bag tears off as you break through the barn roof, falls in view and lies on the floor before you cut loose. In co-op every jumper now loses his own bag, with his own banner and marker. The bag objective stays ticked. The whistle works with two or more players. Your own paratroopers land on the ground and walk on from there. No more square steps in the fog.
- **Airborne drop: gliders.** They come down when the squad stands in front of the barn. The men of the first one run to the front of the barn. Both gliders are solid once they are down, and the trees in their way fall. The plane that hits the house fells and burns the trees in its path too.
- **Airborne drop: the windmill.** Attackers and an MG 42 team now also come from the west. The paratrooper hanging on the sail bleeds on, and his uniform turns bloody.
- **Foxhound: a new objective, Assault the compound.** A machine gun nest behind the wagon and short German positions at the edges.
- **Airborne drop to Foxhound:** the radio man hands every player a Bren with 120 rounds, on top of the guns you carry. You keep it on Foxhound.
- **Smoke grenades** have soft smoke at the canister instead of hard round discs.

Your own disc missions:

- **Four more guns from the Frontline disc:** Kar98k, Lee-Enfield, Sten and MG 42, and the Mauser Schnellfeuer.
- **Wounds on faces and uniforms** have the size of real bullet holes and stay on the side that was hit. Known issue: a hit in the exact middle of a face can still show on both sides.
- The Frontline MG 42s you can man look right in your own view. Frontline machine gunners who could not get to their guns now walk there and man them.
- **Please convert both discs again**, Frontline and European Assault. Old conversions keep working, but without these guns and fixes.

Also in this update:

- Foxhound: players on the slope beside the convoy road are no longer pushed down it. The second 88's crew reacts when one of them falls. A vehicle destroyed by the explosion next to it counts for the player who set that off.
- An aimed MG 42 reload keeps the gun on the target.
- Looking over your weapon when you stand idle no longer pushes the gun into the camera.
- Men who die while wounded or crawling fall down instead of staying upright.

Known issues:

- Airborne drop, windmill: the men clip through the top rail when they climb the fence.
- Airborne drop: the plane that crashes at the house is not solid.
- Foxhound: grenades can fly through the convoy trucks. Throw them beside the trucks.
- Frontline missions: the barrel of a manned MG 42 can still jerk to a wrong angle for a moment while it fires.

### v1.10.112 - Road to Foxhound

- **Foxhound can always be finished.** The gates, the upstairs door, the 88 crew and the way out no longer wait for something that cannot happen any more. Gate and doors open by themselves or when you press Use, and the way out tells you what is still open.
- **Foxhound: a real convoy to destroy.** The vehicles are solid, the cargo sits on the truck beds, and rockets, the PIAT or a planted charge destroy them. Known issues: the Panzerfaust does not fire its warhead in this version, on any map, and grenades that hit a convoy truck directly can fly through it, so throw frags at the ground right beside it. While it is there, everyone starts with a PIAT and four rockets, more PIATs lie ready under a light, and red marks on every vehicle show where you can plant a charge. The squad holds at the first 88 until the convoy is gone.
- **Foxhound: the objectives are listed in the order you play them.**
- **Your squad's .30 cal man obeys every order**, also while he is setting up or firing. He packs up the gun, carries it on his back and sets off at once.
- **Squad men walk round you** when you stand in their way.
- **New music when you complete an objective.** 38 full endings from the Medal of Honor scores, picked at random. The mission's own music steps back while one plays.
- **A different piece of music on every mission load.**
- **Automatic Updates can be switched off** in Coop Options > Field Settings. The main menu still tells you when an update is out.
- **Gore Off keeps heads and limbs on.** The server app has a Gore choice too: Off, Low or Full.

Also in this update:

- Wounds are painted onto skin and uniform at the size of real bullet holes, instead of a patch that floats over the body. Known issue: on faces from your own European Assault disc, two or three hits still turn the face too dark.
- Dropped magazines come to rest on what is under them, and ride along on a moving truck or lift.
- The convoy halftrack's gunner can now be hit in the chest from road level too. The windscreen and the armour plates still stop bullets.
- The "New Objective" heading no longer goes missing when a kill popup is on the screen.
- When the alarm goes off after the first player has left the game, the men it sends now attack the players who are still there.
- Fewer script errors when a player leaves the game while downed.
- Foxhound: the reflections include all the trees and lamps.

<img src="docs/screenshots/v10112-convoy.jpg" width="49%" alt="Foxhound at night: the convoy halftrack burns on the road after two PIAT shots"> <img src="docs/screenshots/v10112-wounds.jpg" width="49%" alt="A wound on a soldier's face: before, a dark patch floats beside his cheek; now it is painted on the skin">

### v1.10.111 - Hotfix

A small, quick update from player reports. The host needs it too: the first fix runs on the machine that hosts the game.

- **Omaha Beach: you can no longer get stuck in the dead radioman.** The spot where you use his radio was an invisible block that closed around anyone standing there. The same change applies to the matching use spots for objectives and pickups on other missions.
- **Omaha Beach: smoke behind barbed wire stays behind it**, instead of being drawn over the wire.
- Reworked, not yet confirmed: when you join another player's game, your own machine no longer treats bodies on the ground as solid, which could make your movement stutter.

<img src="docs/screenshots/v10111-wire.jpg" width="70%" alt="Barbed wire on Omaha Beach with smoke behind it: before, the smoke wipes out the strands; now they stay in front">

### v1.10.110 - Orders Received

- **The loading screen stays on your mission.** Starting a campaign mission from the lobby keeps that mission's own loading screen and film all the way in, instead of switching back to the lobby's.
- **Frontline weapon variants equip in the Armory** once you have converted your own Frontline disc. Before, the Armory said they were not unlocked yet.
- **New objectives panel.** Every objective in the mission is listed, with the current one marked and how far away it is and in which direction.
- **Drop zone: the river and the land join cleanly** all the way down the jump. The creek banks no longer drop out while you fall.
- **Your own disc missions lead on to the next one.** Anchor & Anvil goes through its debrief to the Nijmegen Bridge briefing, and Nijmegen Bridge goes on to the next briefing, instead of starting over.
- **The convoy halftrack's gunner can be killed** (he had 1000 health). The alarm halftracks on other missions use the same gunner. The halftrack's collision box is lower, so its gunner is easier to hit from above (windows, high ground); from road level his chest is still partly shielded, work on that continues. The convoy halftrack has its engine and tread sounds.
- **Lying prone braces the portable MG42 and .30 cal.**
- **Recruits take your squad orders**: follow, hold, send and recall work on them as on your own squad.

Also in this update:

- Flak bursts over the drop zone that showed only smoke now flash.
- The yellow smoke where the British paratroopers land by the windmill rises from the start instead of first sinking.
- Sealed Orders: the bazooka by the bridge is taken by holding Use, a fresh one appears on its spot as soon as it is taken, and a carrier who dies drops it where they fell.
- Anchor & Anvil: every supply truck still standing is marked on the compass.
- Sealed Orders and Anchor & Anvil: enemies no longer appear at a spot a nearby player is watching; they wait for it to be unwatched, 90 seconds at most.
- The debrief, kill feed, scoreboard and objectives header show each mission's own title (Sealed Orders, Anchor & Anvil, Nijmegen Bridge, Their Dying Breath, and the Spearhead missions).
- The terrain mark limit is raised, and the "exceeded max terrain marks" warning prints at most once a second.
- The challenges card stays up longer when you complete a mission, long enough to read every page.
- Fewer hitches in fights on the Frontline missions; gore effects now load with the map on every mission.
- The drop zone squad follows you from the glider field to the windmill side.
- Fewer script errors when a downed player disconnects.
- Reworked, not yet confirmed: the "New Objective" heading that sometimes went missing; the height of the sandbagged MG42s on Anchor & Anvil.
- Still under investigation: climbing down the ladder from the hatch on Anchor & Anvil.

<img src="docs/screenshots/v10110-objpanel.jpg" width="49%" alt="The new objectives panel on Anchor and Anvil: five objectives, the current one marked 180 m north-west"> <img src="docs/screenshots/v10110-drop.jpg" width="49%" alt="Falling over the Normandy drop zone at night: searchlights, flak and parachutes over the creek and woods">

<img src="docs/screenshots/v10110-nijmegen-debrief.jpg" width="60%" alt="The mission debrief for Nijmegen Bridge before the next briefing">

### v1.10.109 - Hold the Road

- **Ambush the German supply convoy (Spearhead, after the drop zone).** A new objective on the road out of the village: ambush and destroy every truck in the German supply convoy. The German officer now runs things from a house, with his radio beside him, and fires burn in the distance.
- **Drop zone fixes.** Paratroopers sit in the plane before the jump, the engines drone in the cabin, the music starts once you land, and the parachute prompt works. The gliders come in, the MG42 nest has its gunner, the allies in the barn are armed, and the house fire burns in the windows.
- **Gore.** Shotguns tear limbs where the pellets hit; leg shots no longer take heads off. Close range takes the whole limb; past a few metres it tears at the knee or elbow. Severed limbs lie flat on the ground. Blood pools spread out from under the body instead of popping in, and show red on snow. Heads and faces are more badly torn. Allies get exactly the same gore as Germans; allies the story keeps alive are protected.
- **European Assault: smarter soldiers.** They find a path on every map even when the spot they want is awkward to reach, squads wait for the Panzer to be cleared before they move in, they use cover better, and a soldier who loses his gun picks up another.
- **Officer radios** are placed where the officer can reach them on more maps.
- **Frontline.** Soldiers hear you more like the original, take cover better, and the talkers in each mission chat as they should. Nijmegen Bridge has sharper textures where some looked wrong.
- **Six new Nijmegen challenges**, including "Cold Fingers".
- **Your own disc missions convert again** the next time the game starts after this update.

Known issue: a convoy truck that gets stuck at the road entrance drops off the counter after two minutes. You can still finish the objective.

<img src="docs/screenshots/v10109-convoy.jpg" width="49%" alt="A German supply truck explodes on the night road as the convoy is ambushed"> <img src="docs/screenshots/v10109-mg42-nest.jpg" width="49%" alt="A German gunner manning the MG42 in its sandbag nest at the drop zone">

<img src="docs/screenshots/v10109-gore.jpg" width="60%" alt="Nine views of fallen soldiers: severed limbs lying flat and blood pools spreading out from under the bodies">

<img src="docs/screenshots/v10109-nijmegen-textures.jpg" width="60%" alt="Nijmegen Bridge textures side by side: as shipped in v1.10.107 on the left, fixed in v1.10.109 on the right">

### v1.10.108 - Sticks in the Wind (hotfix)

- **Frontline owners: your missions now finish updating, including Nijmegen.** After v1.10.107 the automatic re-convert of your own Frontline disc was stopped after 30 minutes, before it could finish. It now runs to the end as long as it is making progress. It happens by itself the next time the game starts.

### v1.10.107 - Sticks in the Wind

- **Spearhead: the Normandy drop zone, "Sticks in the Wind".** After the night jump: find your leg bag, secure the drop zone, meet the glider troops, report to the British captain, knock out the tank with the AA gun and hold the windmill. A burning house, crashed gliders, the town and the flak light up the night.
- **Gore.** Bullets and blasts take limbs off. Shotguns take legs. A soldier who loses a limb and lives writhes on the ground and bleeds out. Severed limbs and heads fall and roll as physics objects, and heads come off disfigured. Blood pools under the dead, splatters the ground and runs down nearby walls.
- **The Gore setting is in Host Rules** (Off, Low, Full). Players who join see the host's choice.
- **Nijmegen Bridge is the third Frontline mission** (own disc). It has its own Holland board, and the Frontline campaign runs on to it after Anchor & Anvil.
- **Texture work on the disc missions.** Sharper textures for Frontline and European Assault, including Nijmegen.
- **New challenges** for the drop zone, Anchor & Anvil, Their Dying Breath, and ten for gore.
- **HD paratroopers.** The US and British paratroopers' uniforms are repainted in high resolution.
- **Your own disc missions convert again** the next time the game starts after this update.

<img src="docs/screenshots/v10107-drop-zone.gif" width="60%" alt="Paratroopers come down over the drop zone as a C-47 passes through the flak">

<img src="docs/screenshots/v10107-head-off.gif" width="49%" alt="A shotgun blast takes off a soldier's head"> <img src="docs/screenshots/v10107-wall-blood.gif" width="49%" alt="A blast takes off a soldier's arms and legs and throws blood up the wall behind him">

<img src="docs/screenshots/v10107-nijmegen.jpg" width="60%" alt="Nijmegen, 1944: the road onto the bridge at night, past concrete blocks and shell craters, the steel arch ahead">

### v1.10.106 - Under Canopy

- **Everyone gets a parachute on the Spearhead night jump.** The whole squad leaves the C-47 and comes down under its own canopy, hands on the straps, spread out across the sky.
- **Steer your own fall.** Joining players can drift a little on the way down. You can't leave the drop zone or steer into the planes. Player one gets the same view, but still comes down on the barn.
- **No gun until your chute is cut.** Your weapon comes up once you are on the ground and free.
- **Smoother night sky.** The planes, parachutes, searchlights and fires move evenly instead of in small steps, and distant parachutes hang the right way up.
- **Their Dying Breath: scripted scenes play like the original.** The bridge can be blown up, the house corner collapses as you walk up, soldiers wait at their posts for their cue, and the mission ends on the original's closing shot.
- **Explosions from your European Assault disc show up.** Short bursts of fire, sparks and debris from the disc never played before.
- **Sealed Orders: the jeep and the radio.** The jeep crew sits in its seats and rocks over the bumps, and the field phone plays the right call. Five voice lines the original never plays are gone.
- **Escape the U-Boat Base: more of the original.** The supply trucks drive past, and a pulsing marker shows where each truck charge goes.
- **Your own disc missions convert again** the next time the game starts after this update.

<img src="docs/screenshots/v10106-canopies.gif" width="60%" alt="Paratroopers come down under their canopies between the searchlights">

### v1.10.105 - Torn Open

- **A flak hit tears the tail off your own C-47.** It happens just before the Spearhead night jump: the whole stick is sucked out of the back in a storm of fire, debris and screams, and you are dragged out after them into the spinning night sky.
- **Co-op players get the plane ride too.** Players who join while the mission is loading now ride the C-47 and jump with the host.
- **The other planes fly nose-first.** The C-47s around you no longer drift sideways across the sky.
- **Frontline missions trigger like the original.** Doors, loudspeakers and events fire where they do on the disc, you start facing the same way, and every soldier wears the same kit as in the original.
- **Your own disc missions look like the disc.** Same brightness and field of view as the original, without the extra blur and shading.
- **Bastogne: no more getting stuck after the halftrack.** Leaving the halftrack ride no longer leaves the mission unable to continue.
- **Schmerzen: the escape train leaves.** No more endless bunker explosion at the end, and no elevator softlock after dying.
- **Respawn warper fixed on 11 maps.** You respawn at the mission's own checkpoints again instead of back where you died.
- **Frontline guns sound right.** The guns from your Frontline disc play their own melee and weapon-switch sounds.

<img src="docs/screenshots/v10105-tail-breakup.gif" width="60%" alt="Flak tears the tail off the C-47 and the paratroopers are pulled out into the night">

### v1.10.104 - Into the Night

- **The Spearhead night drop, rebuilt.** The jump into Normandy is a real night battle now: flak bursting around the planes, crashing planes that burn and light up the ground, searchlights sweeping the sky, German squads moving under flares in the distance, a German flare over the barn, and fallen paratroopers waiting after you leave the barn.
- **You are not falling alone.** Real paratroopers drop around you, land and fight beside you - and the Germans can shoot them in the air. A C-47 roars past and only just misses you, a searchlight catches you on the way down, bullets whizz past, and one trooper is caught on a crashing plane.
- **Green German smoke again.** The German signal smoke at the barn is green, as in the original.
- **No rain on the night drop.** That mission stays dry, as it should.
- **No more flickering sky.** The sky on the night drop no longer flips between blue and black.
- **Smoother when the alarm sounds.** The frame rate stays steady when the German reinforcements arrive.

### v1.10.103 - Right Size

- **No more giant or half-invisible enemies.** Some German soldiers and officers - most often the officer who arrives with reinforcements - could appear about twice normal height, or show only a floating head and hands. Every enemy now has his full body at the right size.
- **Burned uniforms on every enemy.** A few enemy types (the colonel, naval troops, motorcycle troops and others) lost some of their burn and blood looks; they show them properly now.

### v1.10.102 - Rolling Steel

- **Frontline missions:** soldiers throw grenades (two each, as in the original), run and slide into cover, get out of a grenade's way, use the original's hit boxes, and pistol soldiers crouch and go prone the original's way. Sealed Orders gunners take over the machine guns.
- **Their Dying Breath:** soldiers hold their guns the right way up, the Panzers' wheels and treads move, and squads move on through the battle as the original orders.
- **More of the original sounds** on both games: glass, grenades, empty guns, melee, dives and varied gunfire.

### v1.10.101 - Grenades Out

- **Frontline missions:** soldiers fight by the original's rules - diving from close threats, firing from a crouch, getting blown off their feet by blasts - and machine-gunners aim and take over guns like the original.
- **Their Dying Breath:** grenades on the original's count and timing, helmet hits, smoother movement, the tower gunner falls when killed, and more of the original sounds.

### v1.10.100 - Up From Cover

- **Frontline missions:** soldiers rise from cover and react to hits in every pose the original way, with the original's movement sounds; the Sealed Orders MG42s fire with the original's sound.
- **Their Dying Breath:** the original's aim poses and single shots, grenades thrown from cover, machine-gunner deaths, the original's MG42 and objective chimes, and steadier soldiers.

### v1.10.99 - Steady Hands

- **Real Reflections is back in the options** (GRAPHICS, new REFLECTIONS page), on by default.
- **Every disc gun's reload sounds** match the reload you see, hip or aimed, loaded or empty.
- **Enemies judge where a grenade will land** on every map, and run, kick, throw back or dive on it accordingly.
- **Water ripples** are back to their proper size and shape.

### v1.10.98 - Faces Under Fire

- **Their Dying Breath:** more of the original sounds, the original's cover reactions, bodies that fall clear of cover, and each kind of soldier fighting his own way.
- **Frontline missions:** faces change with what soldiers are doing, hit reactions in every pose, and sounds at the original's pitch.
- **Sounds play at their intended volumes** everywhere (explosions are louder, as they should be).

### v1.10.97 - Clear Sights (hotfix)

- **Frontline missions:** your own gun smoke no longer covers your view, bullet impacts are the mod's own again, and the silenced pistol no longer racks by hand.
- **Squad attack marker** no longer shows through walls and squadmates.

### v1.10.96 - Hot Metal

- **Shrapnel:** grenades, shells and rockets throw fragments that cover stops (off on Omaha Beach and the disc missions; `coop_shrapnel 0` turns it off).
- **Squad commands:** a clear attack marker, spoken orders with lip movement, and attack orders that pick cover with a line of fire.
- **Disc missions:** lip-sync, Sealed Orders gun crews and groups, the original's impacts and muzzle smoke.

### v1.10.95 - Living Fire

- **Fire spreads** to grass, wood and hay, then burns out (never next to players or spawns; `coop_fireSpread 0` turns it off).
- **Enemies finish their grenade throws and reloads,** and P38 soldiers reload.
- **Disc missions:** much more of the original soldiers' behaviour and timed gun sounds.

### v1.10.94 - Squad Ghosts

**Everyone has to update, server hosts included.**

- **See your squad's moves before you give them:** hold the squad key for a ghost of each man where he will go.
- **Enemies kick grenades away and throw them back** on every map.
- **Wall blood can run** down to ledges and floors.
- **The Bridge** can no longer stall at the tank stage, and the server app always frees its port.

### v1.10.93 - Smoke and Fire

- **New fire everywhere,** with charring and scorched ground; **enemies can catch fire** and burn, run and roll.
- **Better explosions,** a little camera shake, thick smoke over wrecks, and **blood on the walls.**
- **Squad ATTACK order:** your squad picks cover near the target and attacks.

### v1.10.92 - Anchor & Anvil (fixes)

- **Anchor & Anvil:** enemies and the opening conversation are there from the start, the fire escape climbs standing, you can shoot over railings and low walls, sharper textures with readable signs.
- **Sealed Orders:** the jeep is back, lighter smoke, every enemy the original has, the bridge hold keeps you at the bridge.
- **Their Dying Breath:** the church defence no longer stalls when players die.

### v1.10.91 - Anchor & Anvil

- **New bring-your-own-disc mission: Anchor & Anvil** (Frontline): the Lorient harbour, the trucks, the walkway ramp, the U-boat sinking, alarms with the original's bell.
- **Their Dying Breath:** the original's AI routes and cover, enemy toughness and drops, Panzers that fire, the original's sky, clouds and sounds.
- **Sealed Orders:** the original's explosions, barks and vehicle sounds; snipers and the church tower MG fixed; breaking window glass.
- **Everyone:** no more sliding down hills, tanks fire on the Spearhead maps, disc guns stay picked on EQUIP, safe respawn checkpoints on the disc missions.
- **Server app:** TPS and lag log, crash report, reachability test, player admin, demo library, playlists (whole chapters and campaigns), session history, resource monitor, plain setting names.

### v1.10.90 - Own Your Arsenal (hotfix)

- **No more crash when joining a server from the main menu** on the default OpenGL 2 renderer.
- **Server app:** 0 keeps every demo, start with Windows with the window open, the real port shown (and no silent move off 12203 when the game is open), new profiles on 12203, automatic restart after an error, timeout up to 3600 s.
- **Menu bird calls play again.**

### v1.10.89 - Own Your Arsenal

- **Guns from your own discs:** converting Frontline or European Assault unlocks that game's guns (15 + 22) with their original sounds and full aimed sights, in the Armory and on the weapon rack. Nothing from the discs ships with the mod.
- **New gun:** the silenced Sten Mk II(S).
- **Their Dying Breath:** fight from night to dawn as the sun rises; snow really falls, with more snow and blizzards; no more phantom charge-planting sound.
- **Your squad:** takes cover first, then fights from it; squad orders have randomized voice lines from the trilogy.
- **Mission start:** the title card appears instantly and the typewriter clicks for every letter.

### v1.10.88 - Host and Hold

- **New Server app** (desktop icon): easy setup, every coop setting, dedicated or host-and-play, pick the CPU thread the server runs on, automatic per-map recording, router and firewall setup (asks first), auto-restart, Discord notices.
- **Disc missions:** no more invisible low walls to jump, and the crawl tunnels and crouch spots work.
- **Sealed Orders:** hold the bridge until the paratroopers land, the far-bank wave waits for the tower MG, snipers in real cover, a proper officer fight.
- **Their Dying Breath:** hold the church until a friendly squad arrives; the partisan leader faces the room and holds his PPSh; people lit from the original game's own light, with its soft indoor haze.
- **Also:** dogs fight without errors, the officer's binoculars are easy to spot, and Frontline owners hear its pistol cock in the Armory.

### v1.10.87 - Steady Aim

- **M1 Garand and Mosin aimed reloads** stay in your shoulder and on target, with the action in view, in every stance.
- **Sealed Orders:** MG gunners knocked off their gun pick up an MP40, shop windows have the original's frames and glass, nest MG42s sit on their sandbags, and the 25-point health pickup is the original's medkit case.
- **Their Dying Breath:** the church defence always ends (no more "2 remaining" hang), partisans turn their heads to you as in the original, and the glowing-partisan and cut-line script errors are fixed.

### v1.10.86 - Squad Orders

- **Squad orders:** tap N to switch your squad between following and holding (they take cover), hold N for a placement marker that sends them into cover there. A squad icon by your item icons and on the ability wheel shows what they're doing. Squadmates attack enemies in sight instead of standing still.
- **New default keys never replace yours.** If v1.10.81-.84 put the squad command over something you had on N, rebind it in Options > Controls (the Squad row).
- **Join Game cards show your own coop soldier**, and scoped finish skins use the rifle's scoped animations.
- **Sealed Orders:** take the bridge yourselves (a respawning bazooka against the Panzer, more defenders and snipers), new Secure the Bridge and Defend the Bridge objectives, Pvt Castro as a secondary objective, the officer in cover from the start, the house doors and windows back.
- **Their Dying Breath:** board up the church windows (pick up planks, hold Use at a window), an enemies-remaining counter with Germans pushing in, an officer after the cellar, a tower sniper, mist hiding the distant town, and no more stalls at the end.

### v1.10.85 - Hold the Bridge (fixes)

- **Multiplayer progression fixed:** finish picks work again, kills with finished guns count again, and your per-gun stats are back on the right guns (converted automatically once).
- **Mounted guns get the credit** for their kills, not the weapon in your hands.
- **Their Dying Breath:** no floating MG42s, the comm tower charge is always there, the church counter-attack comes to you, revived partisans fight again, partisans speak and turn to you as in the original, footsteps match the ground.
- **Sealed Orders:** bullets pass the invisible walls along the canal and bridge, footsteps match the ground, and eight new Service Record challenges.

### v1.10.84 - Hold the Bridge

- **Sealed Orders' bridge is a fight now:** three snipers on upper floors and roofs, a gunner on the church-tower MG42, an officer in the square calling reinforcements, and Germans rushing you when you take the jeep's .30 cal (now a 150-round belt).
- **Sealed Orders' own Panzer IV, MG42, canteen, medkit and field phone**, from your disc.
- **Playtest fixes:** the bridge water reflects on both sides, no invisible wall around the burnt-out Panzer, see-through bushes and hedges no longer block you.
- **Their Dying Breath:** machine-gun nests at the original's height, gunners crouching or standing with their aim.
- **One spinning medal** on the intro and loading screens.

### v1.10.83 - The Original Cast (fixes)

- **Their Dying Breath's ending follows the original:** the comm tower charges unlock when the original allows, the church objective appears only after the railgun falls, the church scene waits for the allied squad, and the mission ends when both counter-attack squads are wiped out.
- **Downed squadmates lie down** while they wait to be revived (all maps).
- **Sealed Orders:** the original's overcast sky from your own disc, the background ambience, allies no longer stuck on a roof, and soft smoke plumes instead of black blobs.
- Your disc missions are converted again automatically to pick up the fixes.

### v1.10.82 - The Original Cast (hotfix)

- **Disc mission voice lines no longer go silent.** Conway at the tower, the interrogation and the enemy shouts play again in Sealed Orders.
- **Sealed Orders: the roster objective completes at the clipboard** again, not at the tower MG.
- Your disc missions are converted again automatically to pick up the fix.

### v1.10.81 - The Original Cast

#### Squad commands (both disc missions, and paratroopers everywhere)
- **Hold N to send your squad** to where you are aiming: they spread out, take cover and hold there. **Tap N to call them back.** Rebind it under Options > Controls; on a gamepad it is a new "Squad" slot on the hold-Y wheel.
- **Green stars on the compass** mark your squadmates and turn grey when one dies.
- **In co-op the squad is shared out**: each player commands only his own men.
- **Paratroopers can be commanded the same way** when they drop.

#### Their Dying Breath (bring-your-own-disc mission)
- **Soldiers move like the original.** Running, walking, hits, crouching, reloading, corner cover and deaths use the game's own animations; deaths depend on where a soldier is hit.
- **Faces talk.** Mouths move with the voice, the way the original does it.
- **The original's MG crews** man their guns with their own animations, and the tank is the original's white winter Panzer.
- **The night looks like the original:** a burning city glows on the horizon, cold blue mist lies in the creek, and the sky is dark.
- **The original's sounds** for fires, barbed wire and the plunger, plus a quieter sound mix indoors and a soft indoor glow.
- **Tombstones and crosses** break after the original's amount of damage. Collapsed building corners now sit where they settle in the original.
- **Sharper textures** throughout, including a new tiled roof and sharper fire and smoke.

#### Sealed Orders (bring-your-own-disc mission)
- **All 20 of the original's soldiers** in their own models, with their own faces, sharper textures and the original's head shapes. The jeep crew rides in and fades out as on the disc.
- **Soldiers fight like the original:** they use the original's cover spots, walk their own patrol routes, and calm down from alert to idle on the original's timers.
- **The mission journal** from the original is shown when you first spawn.
- **The original's fire and smoke** at their own sizes, sharper brick and wood, and the original's shouts in combat.

#### Both disc missions
- **Your disc missions are converted again automatically** with the new converter. Nothing from the disc ships with the mod.
- **Stock items borrowed by the missions** (crates, sandbags, trees, fire and smoke, uniforms) are now in HD.

#### Still needs playtesting
- Squad commands in co-op, the talking faces, and the new sounds and indoor mix.
- Both disc missions start to finish.

### v1.10.80 - Fire and Fog

#### Their Dying Breath (bring-your-own-disc mission)
- **The original cast.** All six of the mission's characters now use their own disc models: German infantry and officers, the SS officer, the partisan leader, the partisans and the partisan woman. Their textures are upscaled and their bodies smoothed.
- **Your squad.** After the leader's plan, his three partisans join you and follow you, as on the disc. If one goes down, hold Use beside them to get them back on their feet. Leave them too long and they are lost.
- **The night looks like the original.** Low mist lies in the creek and you can see over it from the ridge. Fires glow on the horizon, the village fires light the walls and snow around them, and the overall darkness is matched to the original.
- **The missing pieces are back:** barbed wire, grass and wheat, snow along wall tops, and ground decals. The graveyard's tombstones and crosses break when shot.
- **Real winter trees.** The lone orchard trees are 3D trees with solid trunks, and more trees stand along the edges of the map. The snowy ground uses a sharper snow texture, the sky is four times sharper, and the moon no longer has a bright outline.
- **Fixes:** the partisans can now leave their cellar, the AI can find its way through the graveyard and church, soldiers no longer get stuck in a barn or under the railgun, and the railgun hull and radio tower look right.

#### Sealed Orders (bring-your-own-disc mission)
- **Fire and smoke from the original:** the burning car and its smoke column, street flames, and smoke at the bombed house, which now visibly loses its wall.
- **The hedgerows** use the original's own dark hedge texture, sharpened, with no gaps to see through.
- **The door** opens and closes properly and shows the use icon.
- **Soldiers fight with the original's own combat lines** for each area.
- **The mission is as dark as the original**, and the lane trees are no longer yellow.

#### Both disc missions
- **More players, more enemies.** With one player the fight is exactly the original's. With more players each wave grows (up to 2.5 times), and the extra soldiers always spawn out of sight. Story characters are never copied.
- **No copied enemies and no end-of-mission waves** from the mod's own systems.
- **Your disc is converted again automatically** with the new converter. Nothing from the disc ships with the mod.

#### Water
- **Ripples from bullets and explosions**, rain rings on open water, and wakes behind boats.
- **Softer shore edges** where water meets walls and quays.
- Omaha keeps its current water.

#### Weapons
- **Thompson sights:** you can see through the rear sight on every variant. The 1928 has a raised Lyman-style peep sight.

#### Still needs playtesting
- Dying Breath's squad (following, reviving) and the creek mist and fires at night.
- Both disc missions from start to finish with several players, to check the extra enemies.

### v1.10.79 - Field Orders

- **Sealed Orders follows the original's six objectives**, including manning the church-tower MG
- **The jeep ambush, the bombed street and the wall breach play like the disc** - shoot the barrels or light the rag
- **Allies hold, push and follow like they did on the disc**, and every mounted gun can be reached on foot
- **Their Dying Breath gains more of its scenes** - gun crews, the checkpoint Halt, partisans warning of Panzers
- **Only the original voices, and no officer waves** on the disc missions
- **Needs playtesting** - both disc missions start to finish

### v1.10.78 - Set Pieces

- **Sealed Orders plays its set pieces like the disc** - the jeep ambush with a .30 cal you can take over, the wall breach, and bombers at the original's speed
- **Their Dying Breath gains more of its scripted scenes** - loudspeaker calls, machine-gun squads, and tanks that take two rockets like the original
- **Liberation is fairer** - a tougher hunter, less precise Germans, played contracts leave the war map
- **Co-op missions have no time limit any more**
- **One cold-sea look for all water**, out to the horizon, and **Real Reflections** on windows and metal (Post-FX menu, on by default)
- **Engraving: click anywhere on the gun** to place it
- **Needs playtesting** - both disc missions start to finish, and reflections and water across the maps

### v1.10.77 - Night Watch

- **Their Dying Breath is a real night now** - the village is dark, the snow keeps its detail, and tanks and soldiers take the night light instead of glowing
- **Ground fog, distant fires and scorched shell craters** all show as they should
- **Your disc is converted again automatically** on update; nothing from the disc ships with the mod
- **Needs playtesting** - the full mission with human players under the new lighting

### v1.10.76 - Liberation

- **New contract: LIBERATION** - a solo hunt in Field Operations. You go in alone against 12 to 25 dug-in Germans who never respawn, with one life and a clock
- **Your co-op kit comes with you** - weapons, finishes, gloves and engraving from the Armory
- **Double XP for a win**, nothing for a loss, with a radio briefing to send you in
- **The war map reaches 18 places** (it was 9), and 16 maps are in the Liberation pool
- **Needs playtesting** - a full hunt won by real kills, the out-of-time ending, and whether the time limits feel fair

<p align="center"><img src="docs/screenshots/v11076-liberation.jpg" width="70%" alt="A Liberation hunt begins: the objective and the radio caption on screen"></p>

### v1.10.75 - Real Steel

- **Real recoil and fire rates** - every gun kicks and cycles like the real thing, for players and the AI alike. Sustained fire climbs; the MG42 is a buzzsaw, the BAR is slow and heavy
- **USE key flipped** - tap to take ammo from a dropped weapon, hold to swap to it
- **New Escape menu** - cleaner layout in co-op, multiplayer and single player, a SCOREBOARD row, and DISCONNECT asks first
- **The attic has weather** - real rain and fog over the rooftops, rain you can hear, and a ladder hatch to quit. The main menu also opens faster, and every loading clip is now HD
- **Multiplayer unlock progress saves**, and Field Operations always put you on the Allies
- **Own-disc missions rebuilt** - Sealed Orders and Their Dying Breath follow the original levels much more closely
- **Needs playtesting** - both disc missions end to end, and how the new recoil feels in long firefights

<p align="center"><img src="docs/screenshots/v11075-escmenu.jpg" width="49%" alt="The new Escape menu with its SCOREBOARD row"> <img src="docs/screenshots/v11075-atticrain.jpg" width="49%" alt="Heavy rain over the rooftops from the attic window"></p>

### v1.10.72 - Live Fire

- **Live Operations** - timed Team Deathmatch and Objective contracts pop up as pins on the New Game war map, Payday-style. Open a dispatch card, DEPLOY into a match against bots, and earn bonus XP (half if the operation fails). Contracts are seeded by the clock, so your friends see the same ones; no unlocks needed
- **Advanced Training at The Farmhouse** - eleven stations covering every co-op addition: medkits, patching and searching, down-but-not-out, sandbags and ammo boxes, MG heat, the supply drop and the bombing run, ending in a live final. A practice target on an easel in the attic opens Basic or Advanced Training
- **Customize bench** - drag to tilt the gun as well as turn it, slide engravings and emblems across a whole face, bigger move steps, and ZOOM steps from gun to face to close-up
- **Loading clips for every mission** re-rendered from the widened war map, now including Sealed Orders and Their Dying Breath
- **Needs playtesting** - planting in Live Operations Objective rounds and the Advanced Training movement drills have only had automated tests

<p align="center"><img src="docs/screenshots/v11072-liveops.jpg" width="49%" alt="A Live Operations dispatch card on the war map"> <img src="docs/screenshots/v11072-training.jpg" width="49%" alt="The Training easel in the attic and the course choice"></p>

### v1.10.70 - Sealed Orders

- **SEALED ORDERS and THEIR DYING BREATH are fully playable** in co-op and single player, from your own Medal of Honor: Frontline / European Assault Xbox (USA) disc image converted on your PC (Settings -> OWN DISCS). Nothing from those games ships with the mod. They run through the Full and Chronological campaigns in their place in the war
- **New challenge: Saving Private Castro** - find out how in Sealed Orders
- **Main menu** - OWN DISCS now has a home in the attic (the film cans by the projector), and the war map reaches east to Stalingrad
- **Fixes** - no more host crash when a mission starts from the lobby, enemy callouts on the disc missions, and the single-player script errors at Saint-Lo
- **Needs playtesting** - both disc missions have only been through automated tests so far. If you have the disc, play them and tell us how they feel on Discord or with Report a Bug

<p align="center"><img src="docs/screenshots/v11070-warmap.jpg" width="49%" alt="The war map reaching Stalingrad, with the disc missions pinned"> <img src="docs/screenshots/v11070-filmcans.jpg" width="49%" alt="The OWN DISCS film cans by the projector"></p>

### v1.10.69 - Home front

- **The Bren is back** - rebuilt iron sights on the gun itself (offset left of the magazine like the real one), its own aim pose, and aimed reloads that keep you on target
- **The join-game room is lived in** - four real 1942-43 Allied posters, a NOTICES board for daily orders, your Service Record and promotions, a field radio that changes the music, a soldier playing cards by the stove, and the weapons rack on the left wall
- **Main menu** - the projector faces a new pull-down screen that plays a looping newsreel, PLAY in the film room flies the camera to the screen with the projector running, and the horizon outside the window gets real woods and hedgerows
- **Frontline and European Assault missions from your own disc** - SEALED ORDERS (St. Mathieu, 1944) and THEIR DYING BREATH (Stalingrad, 1943). Point Settings -> OWN DISCS at your own Xbox (USA) disc image and the mission is converted on your PC; nothing from those games is shipped. Until then the tiles show a padlock; once converted they play like any other map and join the Full and Chronological campaigns

<p align="center"><img src="docs/screenshots/v11069-room.jpg" width="49%" alt="The furnished join-game room"> <img src="docs/screenshots/v11069-bren.jpg" width="49%" alt="The Bren's rebuilt aperture sight"></p>
<p align="center"><img src="docs/screenshots/v11069-projector.jpg" width="49%" alt="The projector running onto the new pull-down screen"> <img src="docs/screenshots/v11069-owndiscs.jpg" width="49%" alt="Frontline and European Assault in co-op map select, locked until your disc is added"></p>

### v1.10.68 - Make it yours

- **13 new gun finishes** - Whitewash, Afrika Korps, Kriegsmarine, Airborne, Splinter, Pea Dot, Telo, Amoeba, Airborne 101st, Battle-Worn, Trench Art, Parade and Captured, earned with kills on each gun and shown as a second row in the Armory
- **Two new guns** - the MP 28 (unlock with 60 MP40 kills) and the single-shot Panzerfaust 60 (unlock with 10 Panzerschreck kills), both with the full set of finishes
- **Customize bench** - press CUSTOMIZE in the Armory to knife-cut your own words into any gun and add insignia, medals and emblems; move, tilt, resize and save a design for each gun, and see it on the gun in your hands
- **The town outside the attic window, rebuilt** - terraced streets, cleaner banners, and a new distance of hills, fields, woods and the church
- **Fixes** - finished guns aim through the same sights as the plain gun, the war map is no longer covered by desk props, and the game no longer traps your mouse when its window is out of focus

<p align="center"><img src="docs/screenshots/v11068-finishes.jpg" width="49%" alt="New finishes at the hip: Splinter, Amoeba, Whitewash, Trench Art, Captured, Battle-Worn"> <img src="docs/screenshots/v11068-town.jpg" width="49%" alt="The rebuilt town outside the attic window at golden hour"></p>
<p align="center"><img src="docs/screenshots/v11068-engrave.jpg" width="98%" alt="The Customize bench: your words knife-cut into a Garand receiver"></p>

### v1.10.67 - A view outside

- **The attic window looks out onto an occupied town** - rooftops, chimney smoke, a church spire, an oak by the window and banners on the buildings
- **It follows your clock and the weather** - dawn, day, golden hour, dusk and night with lit windows, stars and moon; fair skies, overcast, rain on the glass and the odd thunderstorm with lightning
- **LOOK OUTSIDE and LOOK UP** - a close view of the town, and a new roof skylight to look straight up through. Planes cross the skyline every few minutes, and sometimes a formation passes overhead
- **The sounds of the town** - rain, wind, birds or crickets, a church bell on the hour, a passing tank, soldiers talking below and a loudspeaker, muffled behind the glass. SOUND in the window view sets it to off, low or medium
- **No more guns cut open by the camera** - guns and hands no longer slice open when they come close to the screen during reloads, bolt work, switches and sprints, checked on all 70 guns
- **Fixes** - the multiplayer map list names Remagen and Algiers correctly, and the double-barrel reload keeps your hand further from your face

<p align="center"><img src="docs/screenshots/v11067-look-outside.jpg" width="49%" alt="LOOK OUTSIDE: the town from the attic window"> <img src="docs/screenshots/v11067-night.jpg" width="49%" alt="The town at night with lit windows"></p>
<p align="center"><img src="docs/screenshots/v11067-attic-night.jpg" width="49%" alt="The attic main menu at night with the skylight"> <img src="docs/screenshots/v11067-day-night.jpg" width="49%" alt="The window view by day and by night"></p>

### v1.10.66 - Every campaign, one war map

- **All three campaigns start in single player again** - Allied Assault, Spearhead and Breakthrough, from the 3D map or the classic menu
- **A new campaign war map** - one map of Europe and North Africa with every mission pinned at its real location. A small switch picks **Chronological** (the default, historical order) or **Vanilla** (each campaign's own order); missions unlock as you finish them, with separate progress for each order
- **New loading screens** - the war map pushes in to the mission's real location and the title, unit, place and date type in. Loads are 1-2 seconds faster, and the soldiers that used to glitch over the old clips are gone
- **Main menu** - the same war map on the attic wall and in the classic room, much sharper desk props (readable phone dials, books, lamp, typewriter), real 3D records on the gramophone, a U-boat blueprint on the general's table, and a live clock in the multiplayer room
- **New FG 42 model** - both FG 42s get a detailed wood-stock model, a clean diopter ring on the iron sights and a fine ZFG 42 reticle on the scope (model by Shorty_Digitan, CC BY 4.0)
- **Fixes** - the Armory previews are framed correctly at 21:9 and 3440x1440, a controller's Y button no longer opens the Windows on-screen keyboard from a background window, and a single-player mission end no longer throws a script error

<p align="center"><img src="docs/screenshots/v11066-war-map.jpg" width="49%" alt="The new campaign war map"> <img src="docs/screenshots/v11066-loading.jpg" width="49%" alt="A new map loading screen: Whiteout, Trondheim"></p>
<p align="center"><img src="docs/screenshots/v11066-attic.jpg" width="49%" alt="The attic main menu with the new war map and desk props"> <img src="docs/screenshots/v11066-fg42.jpg" width="49%" alt="The new scoped FG 42"></p>

### v1.10.65 - A finish for every gun

- **189 new weapon finishes** - the 27 guns that had none (the M1 Carbine, the scoped and silenced rifles and snipers, the silenced SMGs, the M1919, MG42 and Lewis, and the pistols) now get gold, chrome, blued, bloody, woodland, winter and desert, unlocked by kills with that gun like the rest. Kills you already have count
- **Fixed:** kills with the M1 Carbine, the Lewis Gun, the silenced Colt and the BAR M1918 variants now count toward their challenges

<p align="center"><img src="docs/screenshots/v11065-finishes.jpg" width="80%" alt="New finishes on the MG42, the Lewis and the pistols"></p>

### v1.10.64 - Chronological Campaign, heavy machine guns and title cards

- **Chronological Campaign** - a new button under Begin Full Campaign plays Allied Assault, Spearhead and Breakthrough in the order the events happened, from Operation Torch to Berlin, with Continue or Start Over when you come back
- **Title cards** - join with nobody alive to watch and you get a black screen with the level's title, your rank and name, your unit, the place and the date and time, typed in one line at a time; you follow a teammate once one is alive
- **Heavy machine guns** - the Lewis Gun is its own heavy weapon, and the Lewis, DP-28, Breda and Vickers-Berthier heat up and cook off like the MG42 (the BAR doesn't). The Thompson Drum gets its own variants and finishes, and the two M38s are one Beretta M38A
- **Cover** - proper throws from cover (round the corner, overhand, over the top) that land at your aim marker, an over-the-shoulder view so you can see where you aim mid-wall, and low arcs for short throws
- **Smarter Germans** - a squadmate behind or beside a German no longer blocks his shot, on every map
- **Fixes** - your player name saves between restarts, Bastogne's mortars spread across the squad, spawn protection lasts its full 8 seconds, script errors fixed on three levels, the scoped M1903 and G98 are visible again, and grenades on snow throw white powder

<p align="center"><img src="docs/screenshots/v11064-title-card.jpg" width="49%" alt="The join title card on Bastogne"> <img src="docs/screenshots/v11064-lewis-gun.jpg" width="49%" alt="The Armory heavy tab with the Lewis Gun"></p>

### v1.10.63 - Daily Orders, the weapon rack and a fully 3D attic

- **Daily Orders** - five new orders every day, the same for everyone, built around what makes this mod different: revives, the ammo crate, officers, objectives, fighting while downed, cover, braced MGs and kicked grenades. Real XP toward your rank (400 / 750 / 1,250, +1,500 for clearing the day), a progress panel in every lobby, an ORDERS OF THE DAY page in the Service Record, and a pop-up when you finish one. Coop and multiplayer
- **Weapon rack and viewer** - a lit rifle rack in the attic (move the mouse right, or use the RACK tab); click it to turn every gun, finish and skin in the mod in 3D, with its history, who made it and how to unlock it
- **Records and briefing in 3D** - the vanilla medal box on the records desk, the briefing at the big wall map, and the camera flies to Field Report, Report a Bug and Records. The projector runs, and the gramophone has two more records
- **Cover** - aim anywhere the cover allows on either side of the wall, hold the trigger to empty an automatic weapon, and grenades thrown from cover land where you aim
- **Five more emotes**, a readable Survive card in the Norway blizzard, no more soldiers stuck behind the halftracks, and server demo recordings that are saved by map and date instead of overwriting each other

<p align="center"><img src="docs/screenshots/v11063-weapon-rack.jpg" width="49%" alt="The attic's rifle rack under its picture lamp"> <img src="docs/screenshots/v11063-daily-orders.jpg" width="49%" alt="Orders of the Day in the Service Record"></p>

### v1.10.62 - Emotes, a new debrief, Demo Studio and a livelier attic

- **Emotes** - a new EMOTES page on the Tab wheel (coop). Everyone starts with the salute; the rest unlock through rank and Service Record challenges, each with its own icon and a padlock until earned
- **A new mission debrief** - a service-record sheet with a rank bar that fills as your XP counts up, a PROMOTED stamp, each unlock on its own card one at a time, and the challenges you completed that mission. Challenges now pay XP too (100 to 600, +250 for an Elite)
- **Demo Studio: ten new tools** - bullet time, an auto highlight reel, newsreel looks with title cards, a music bed, split screen, a handheld camera, drawing on the picture, trails and heatmaps, a free camera that rides planes, and a Film Room of picture cards. [Demo Editor field manual](docs/demo-editor/DEMO_EDITOR.md)
- **Cover** - the mouse or stick turns the view from cover, and blind fire goes where you look, with a marker for where the rounds land
- **Norway** - rooftop snipers and MG42 nests placed where they can actually hit the defence by the tracks, MG teams that keep coming, snow kicking up under bullets and grenades, and placed guns that pick up and drop like a German's
- **Sounds** - a real bullet-into-flesh hit and a heavier kill confirm (headshots still clank on top), artery hits with a wet impact and an audible bleed-out, and a pickup sound for every weapon off the ground
- **The attic** - a wall clock on your PC's time, a turning fan, the gramophone's arm and record that move, a Field Report board on the wall and a Report-a-Bug toolbox on the desk, the multiplayer door matching on both sides, and Escape in a game now opens the 3D attic and multiplayer room

<p align="center"><img src="docs/screenshots/v11062-attic-menu.jpg" width="49%" alt="The attic main menu: wall clock, fan, gramophone, Field Report board"> <img src="docs/screenshots/v11062-debrief.jpg" width="49%" alt="The new mission debrief: rank bar, PROMOTED stamp, citations"></p>

### v1.10.59 - v1.10.61 - The Norway finale, cover fixes, 3D multiplayer menus

- **Norway: the train defence** (v1.10.61) - radio the train crew, call sign **Snowplow**, over a broken, static-filled line, then hold the station until the train comes. Partway through, a blizzard rolls in, the train stops and your objective changes to **Survive** while the Germans push in under the snow. Assault waves come in along real routes from cover, halftracks and MG teams arrive out of sight, Stukas strafe the yard (shoot them down with the new flak gun by the station entrance) and the facility's air-raid siren sounds over it all. Your two allies come in by the gates and hold the train platform
- **Norway: the ending** (v1.10.61) - the facility blows apart in a chain of explosions from the roof to the fuel store; windows and walls blow out, the tall structure comes down in chunks, and fires keep burning in every blast hole
- **Norway: first mission** (v1.10.61) - after Grillo dies, report in to the extraction team from the radio in his guard tower; radio messages across the Norway missions now show in the text feed
- **Cover** (v1.10.59 - v1.10.61) - the wall-cover camera looks out past the corner so you can see what you blind-fire at, low cover sits higher so you can see over it, a new low-cover blind-fire pose, a proper round-the-corner pose on right-hand corners, and **v1.10.60 fixed a crash** when taking cover with the open side to your right
- **3D multiplayer menus** (v1.10.61) - the camera flies to Join Game, Host Game, Armory and Service Record in the multiplayer room; a server browser with internet, LAN and favourites plus a co-op-only filter; the room's exit is the same attic door you came in by. Click the attic gramophone to change the menu music
- **Fixes** - placed guns on Norway pick up with Use, the flak gun and halftracks sound right, leaving a game no longer leaves the 3D menus empty, and a "Norway train finale" test start for testers

### v1.10.57 - v1.10.58 - Seamless cover, the full demo studio

- **Cover, rebuilt** (v1.10.58) - walk into a wall and you take cover; glide along it, stop at door jambs and corners, blind fire round the corner or over the top (never into the wall), aim out with RMB and settle back, all with a third-person camera that eases in and never clips the wall. Works with ping and on a controller
- **Demo studio** (v1.10.58) - press **F1** in any demo for a menu with every tool: sound in renders, trim and save clips, captions, zoom and tilt on camera paths, an auto-director, depth of field, motion blur, see-through outlines, and kill feed / chat / compass / objectives toggles. [Demo Editor field manual](docs/demo-editor/DEMO_EDITOR.md)
- **Fix** (v1.10.57) - demos with camera paths saved before v1.10.56 open again

<p align="center"><img src="docs/screenshots/v11058-cover-doorway.gif" width="70%" alt="Cover: glide along the wall, stop at the door jamb, sprint across"></p>

### v1.10.53 - v1.10.56 - Demo studio, Film Room, a new Norway ending

- **Demo studio** (v1.10.56) - slow-motion camera paths, a camera that follows a player, H for a clean shot and L for letterbox bars, highlights you jump between with PgDn / PgUp, an automatic highlight reel (KP 8), a corner view through another player's eyes (I / O) and F10 renders straight to MP4 when ffmpeg is installed. Hold KP 4 / KP 6 to scrub. [Demo Editor field manual](docs/demo-editor/DEMO_EDITOR.md)
- **Film Room** (v1.10.54) - open it from the projector in the attic menu: every demo you have recorded, with a picture and details; play, render, rename or delete. HOME saves an instant replay of the last moments
- **New gun textures** (v1.10.56) - every base gun's wood and metal rebuilt from free CC0 scans, with the camo, blood and metal finishes re-baked to match
- **Norway: a new ending in one unbroken shot** (v1.10.54) - giant roof blasts and fireballs that hang in the air, holes blown across the facade, the yard's small buildings burning and blowing apart, and a shockwave racing across the snow to the train
- **Norway: the hold at the station** (v1.10.55 - v1.10.56) - the Axis push for the boarding platform and hit hardest as the train comes in; two halftracks every time; snipers on the near rooftops; the Allied help hangs back by the train instead of doing the work for you
- **Braced MGs** (v1.10.54) - brace on any waist-high cover and the bipod sits on top of it; the carried MG42 and .30 cal show a heat meter
- **Mission 1** (v1.10.53) - the extra North Africa objectives that could lock a mission's ending are gone

<table>
<tr>
<td width="50%"><img src="docs/screenshots/v11054-ending-roof-blasts.jpg" width="100%" alt="Norway ending: roof blasts and fireballs over the facility as the train pulls out"></td>
<td width="50%"><img src="docs/screenshots/v11054-ending-facade.jpg" width="100%" alt="Norway ending: holes blown across the facade, fires inside"></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/v11055-norway-boarding.jpg" width="100%" alt="Norway: holding the station until the train is boarded"></td>
<td width="50%"><img src="docs/screenshots/v11056-demo-slowmo-path.gif" width="100%" alt="Demo editor: a slow-motion camera path that follows a soldier"></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/v11056-demo-clean-letterbox.jpg" width="100%" alt="Demo editor: H clean shot with L letterbox bars"></td>
<td width="50%"><img src="docs/screenshots/v11056-demo-pip-corner.jpg" width="100%" alt="Demo editor: the corner view through another player's eyes"></td>
</tr>
</table>

<p align="center"><img src="docs/screenshots/v11056-guns-before-after.jpg" width="85%" alt="New gun textures: M1 Garand, Springfield, Gewehr 43 and trench gun, before and after"></p>

### v1.10.48 - v1.10.52 - Demo editor, Norway rebuilt

- **Demo editor** (v1.10.52) - play back any demo and step out of the soldier's eyes: a free camera you fly with WASD and the mouse, a YouTube-style timeline you can click and drag, smooth camera paths, a clean HUD and film filters. When you host, F9 records the whole map - every player, soldier and effect - so the camera can go anywhere. Full guide: [Demo Editor field manual](docs/demo-editor/DEMO_EDITOR.md)
- **Norway station finale rebuilt** - fuel tanks, charges and the explosives pickup laid out by hand; the storage room is now the armory, with its own objective to plant charges; no invisible walls round the fuel tanks
- **The Axis really push the Norway holdout** - waves from both roadblocks and the facility door, out of sight, through the blizzard; snipers and MG nests on the grey facility
- **MG nests** - walk straight into the sandbag semicircle; the bags block where the bags are, not as one big invisible box
- **Carried MG42 and .30 cal** - braced on the bipod they barely kick, and they overheat like the mounted MG42s
- **Fixes** - no soldiers spawning inside props, freed POWs leave the map instead of standing there, no suppression from bullets behind a wall

<table>
<tr>
<td width="50%"><img src="docs/demo-editor/media/timeline-scrub.gif" width="100%" alt="Demo editor: drag the timeline to any moment"></td>
<td width="50%"><img src="docs/demo-editor/media/path.gif" width="100%" alt="Demo editor: a smooth camera path through a recorded fight"></td>
</tr>
<tr>
<td width="50%"><img src="docs/demo-editor/media/freecam-body.jpg" width="100%" alt="Free camera on a recorded soldier"></td>
<td width="50%"><img src="docs/demo-editor/media/filters.jpg" width="100%" alt="Film filters: newsreel, sepia, noir, Technicolor and more"></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/v11050-mg-nest-walk-in.gif" width="100%" alt="Walk straight into an MG nest's sandbag semicircle"></td>
<td width="50%"><img src="docs/screenshots/v11051-armory-explosives.jpg" width="100%" alt="Norway: the explosives waiting in the armory"></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/v11051-fuel-tanks.jpg" width="100%" alt="Norway: the fuel tanks you rig to blow"></td>
<td width="50%"></td>
</tr>
</table>

### v1.10.44 - v1.10.47 - Weapon wheel, controllers and the Norway holdout

- **Norway holdout** - secure the defensive line before the prep countdown; the Axis push into the line and on to the train platform (blizzard or not), a second MG halftrack through the east roadblock, respawns behind cover, a shorter storm, storage-room guns picked up with F
- **Controller feel** - round deadzone sized for your pad, exponential look curve, a light aim-assist slowdown over enemies; in cover L3 goes to the sights and R3 swaps shoulders

- **Weapon wheel** - hold Tab (or Y on a controller) and point at a slot: every slot shows the exact gun you carry, with its ammo; carry two of a kind and the mouse wheel or D-pad picks which. Right-click or LB / RB flips to the abilities wheel - ammo box, sandbags, medkit, airstrike, paradrop - with how many you have
- **New keys** (set once, rebind any time) - scoreboard on B, 8 medkit, 9 sandbags, 0 ammo box
- **Controllers** - PlayStation, Xbox and generic pads are recognised automatically and show their own buttons; a Controller Layout page (Options > Controls > AIM / SENSITIVITY) shows your pad and lets you rebind every button; the touchpad / Share button opens the objectives
- **U-boat missions** - radio the Assault team from the pens and the U-boat, and a hidden way onto the U-boat: the Seaside Stowaway challenge
- **Holding your breath** through a scope now costs stamina

### v1.10.38 - v1.10.43 - Two new finales and a 3D attic menu

- **U-boat pens finale (early access)** - destroy two U-boats by defending crane drops, then hold the radio room while reinforcements push in
- **Norway station finale (early access)** - grab the demolition charges (and the weapons in the storage room), rig the comms gear and fuel tanks, kill the station commander, then hold the station through a building blizzard until the train arrives - with snipers and MG42 nests on the rooftops
- **The 3D attic is the main menu** - fly to the doors, the map, the desk or the radio shelf; the chalkboard names what you point at, and Manon and General Weathers work the room
- **Officer reinforcements and enemy voice lines work again** (broken since v1.10.38), and the menu cursor no longer sticks in the lobby
- **Fixes** - Spearhead's parachute cut in the barn, Omaha's beach crowd no longer drowns the mix, New Objective cards match the objective list, dropped MG42s can be picked up again
- **Scopes (work in progress)** - coated glass on the lens from the hip, the live view when you aim

<img src="docs/screenshots/v11043-attic-cast.gif" width="100%" alt="The attic main menu: General Weathers leans over a table with his hands on two clipboards while Manon works at the map">
<sub>The attic main menu: General Weathers at his table, Manon at the map.</sub>

<img src="docs/screenshots/v11043-attic-chalkboard.jpg" width="100%" alt="The chalkboard under Medal of Honor showing Options, Multiplayer, New Game, Briefing and Records as each spot is pointed at">
<sub>Point at a door or the radio shelf and the chalkboard names it.</sub>

### v1.10.23 - v1.10.37

- **v1.10.37** - 3D Options attic with a radio shelf, soldiers react to blasts, burning wrecks and scorch marks, bolts that cycle, realistic shell ejection, stress reloads, soft-lock fixes on m4l1-m4l3, m5l1a and m5l2b
- **v1.10.36** - a WW2 radio room for the settings, full HD loading movies, real gamepad button icons, an alarm switch-off
- **v1.10.35** - a new 3D main menu (the Breakthrough attic), keyboard-driven menus, alarm snipers on eight maps
- **v1.10.34** - bolts and cocking handles that move on every shot, hand-on-bolt reloads, new gun finishes
- **v1.10.32 - 33** - a squad lobby before every mission, the Showroom Armory, a busier battlefield, cutscenes without crosshairs, text sized right on every screen
- **v1.10.29 - 31** - smarter Germans (squad tactics, alarms they run for, counter-attacks after the main objective), a cleaner HUD, a better Armory
- **v1.10.23 - 28** - your XP, rank, challenges and unlocks follow you to any server; smooth joins and play on dedicated servers at any frame rate; briefing and lobby fixes

**Public co-op servers:** #1 and #2 run all three campaigns back to back, #3 plays Norway on repeat (listed as *MOH Coop Trilogy* until they are renamed) - find them in Multiplayer > Join Game.

### v1.10.22 - Eyes on Target

- **Aimed reloads that stay on target** - BAR, StG 44, DP-28, the MP40s, 17 pistols (now aimed **two-handed**), the bolt-action rifles, and a pump shotgun with real sights that pumps while you aim
- **Two new guns** - the **Gewehr 43 with iron sights** and a **Double Barrel shotgun**
- **Looting** with the Use key - pick up enemy guns and ammo, search bodies
- **A paratrooper squad** that holds a line and sets up a .30 cal you can man
- **Rain that reaches the ground**, plus rare blizzards and downpours
- **New scope view** with each optic's own reticle, clouds on by default, smoother Frame Generation (beta)

<table>
<tr>
<td width="50%"><img src="docs/screenshots/v11022-bar-reload-aimed.gif" width="100%" alt="BAR reloaded while aiming, the sights stay on the target"><br><sub>BAR reload without leaving the sights</sub></td>
<td width="50%"><img src="docs/screenshots/v11022-stg44-reload-aimed.gif" width="100%" alt="StG 44 reloaded while aiming"><br><sub>StG 44, same idea</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/v11022-shotgun-pump-aimed.gif" width="100%" alt="Pump shotgun fired three times while aiming, pumping between shots"><br><sub>The shotgun pumps between shots while you aim</sub></td>
<td width="50%"><img src="docs/screenshots/v11022-double-barrel-reload.gif" width="100%" alt="Double Barrel shotgun reloaded while aiming"><br><sub>New Double Barrel shotgun (mesh by Jean PFP, CC0)</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/v11022-pistol-reload-aimed.gif" width="100%" alt="Colt 45 held two-handed and reloaded while aiming"><br><sub>Pistols aim two-handed and reload on target</sub></td>
<td width="50%"><img src="docs/screenshots/v11022-paratrooper-30cal.gif" width="100%" alt="A paratrooper sets up a .30 cal on sandbags, fires, and packs it up"><br><sub>Paratroopers set up a .30 cal on cover</sub></td>
</tr>
</table>

<img src="docs/screenshots/v11022-downpour-before-after.gif" width="100%" alt="A downpour before and after: the rain now reaches the ground">
<sub>Downpour, before and after: the rain now falls all the way to the ground.</sub>

<details>
<summary><b>Earlier releases</b> (full notes for every version are on the <a href="https://github.com/MOHCoopTrilogy/releases/releases">Releases page</a>)</summary>

- **v1.10.21 - All Cores Forward** - big battles much faster (Omaha ~31 → ~75 fps on our test PC), a Graphics Quality control with a Recommended button, exact frame-rate limits, Frame Generation (beta), an enemies-remaining counter
- **v1.10.20 - Clear the Beach** - Omaha ~19 → ~31 fps, Quality Presets, join-in-progress crash fixed, U-boat / Omaha bunker / church-defence blockers fixed
- **v1.10.17-19 - Steady Aim** - first reloads while aiming (Garand, PPSh, Thompson, Moschetto, then most guns) and bolts worked while aiming
- **v1.10.14 - Quick Hands** - fast quick draw, smarter sprint, authentic belt / drum / pan reloads, a cleaner HUD and mission debrief, visible paratrooper planes, nation-matched voices
- **v1.10.4 - On Target** - iron sights that line up in every stance, MSAA on by default, footprints, briefing films for joiners
- **v1.10.3 - Storm Front** - realistic lightning, water reflections and puddles, bodies that react to blasts
- **v1.10.0-2** - HD skies and moving clouds, dust storms, multiplayer weather, 116 loading tips, headlights, and a tribute to Vince Zampella

<table>
<tr>
<td width="50%"><img src="docs/screenshots/v11021-video-quality-recommended.jpg" width="100%" alt="Options > Video with the Quality control and the Recommended button"><br><sub>v1.10.21: one Quality control with a Recommended button</sub></td>
<td width="50%"><img src="docs/screenshots/v11021-enemies-remaining.jpg" width="100%" alt="Enemies remaining counter on a clear-out objective"><br><sub>v1.10.21: enemies-remaining counter</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/v1014-quickdraw.gif" width="100%" alt="Quick draw, old left, new right"><br><sub>v1.10.14: quick draw (old left, new right)</sub></td>
<td width="50%"><img src="docs/screenshots/v1014-reload-30cal.gif" width="100%" alt="The .30 cal belt reload"><br><sub>v1.10.14: the .30 cal takes a belt</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/v1014-paradrop.gif" width="100%" alt="C-47s cross the sky and paratroopers jump"><br><sub>v1.10.14: paratrooper C-47s you can see</sub></td>
<td width="50%"><img src="docs/screenshots/v1104-ironsights-all-stances.gif" width="100%" alt="Garand sights lined up in every stance"><br><sub>v1.10.4: sights line up in every stance</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/v1103-lightning-day-bolt.gif" width="100%" alt="A lightning bolt reaches the skyline"><br><sub>v1.10.3: realistic lightning</sub></td>
<td width="50%"><img src="docs/screenshots/v1103-rain-wet-ground.gif" width="100%" alt="Rain rolls in and the ground gets wet"><br><sub>v1.10.3: wet ground in rain</sub></td>
</tr>
</table>
</details>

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
<td width="50%"><img src="docs/screenshots/06-hero.jpg" width="100%" alt="Build your hero through unlocks and progression"></td>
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
- **Down-But-Not-Out**: go down instead of dying, crawl, and self-revive with a medkit or bleed out
- Optional **Last Man Standing** lives pool, spawn protection, and enemy counts that scale with your squad
- **Officer bosses** that radio in reinforcement waves; kill them for airstrike binoculars and supply-drop smoke
- Allied escorts go down instead of dying and can be revived
</details>

<details>
<summary><b>Multiplayer, modes and bots</b></summary>

- A dozen modes with friends or bots: Push, Base Assault, Domination, King of the Hill, CTF, Countdown, Assassination, Demolition, Gun Game, Freeze Tag, Prop Hunt, Last Man Standing
- Modifiers: One-Shot, One-Ammo, Hardcore, Realism
- Bots that play the objective; drivable tanks and jeeps, mountable Flak 88s and Nebelwerfers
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
- Sprint and stamina, lean, vault, weapon bash, quick draw, take cover *(experimental)*
- First person, third person and a free camera on one key; emotes; deployable ammo boxes and sandbags
</details>

<details>
<summary><b>Enemies, ragdolls and gore</b></summary>

- Germans take cover, go prone, flank, retreat when hurt, and sometimes surrender (and can be recruited)
- AI grenades work again (an engine bug had blocked almost all of them)
- **Ragdolls** on by default: bodies land on what's under them and react to bullets and blasts (`coop_ragdoll 0` turns them off)
- Blood trails, wounds and pools on a strict budget; helmets that fly off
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
- Layered vehicle deaths, restored headlight glow, teammate and officer icons
</details>

<details>
<summary><b>HUD, progression and settings</b></summary>

- A HUD that fades when things are quiet; Coop Settings, Advanced Graphics and Post-FX menus
- Persistent XP with 13 WW2 US Army ranks, 445 challenges, medals, and pinned challenge tracking
- A What's New report after each update and a Report a Bug button in game
</details>

<details>
<summary><b>Map and engine work</b></summary>

- Every campaign map repaired for co-op: objective failsafes, rebuilt convoy and jeep rides, the U-boat stealth mission made a real stealth mission, ~550 missing German soldiers restored on Spearhead and Breakthrough
- Engine limits raised (entities, models, sounds) with guards so they can't silently regress; dozens of crash fixes
- 2,000+ fixes logged with root causes: **[every fix, by area](docs/public/BUGFIXES.md)**
</details>

Full generated reference: **[Features](docs/public/FEATURES.md)** · **[Maps](docs/public/MAPS.md)** · **[Challenges](docs/public/CHALLENGES.md)** · **[Unlockables](docs/public/UNLOCKABLES.md)** · **[Roadmap and known issues](docs/public/ROADMAP.md)**

## Known issues

<details>
<summary>Read before reporting</summary>

**Newest and least settled:** the U-boat pens and Norway finales (early access), the 3D attic main menu, the scopes, the multiplayer modes and bots (little human playtesting yet), ragdolls, take cover, the free camera, the jeep and tank machine-gun seats, and squad AI behaviour.

**Open bugs:**
- e3l4: a jeep passenger can fail the first supply run (failsafes still complete the mission)
- t2l2: some extra MG42 nests go unmanned and one German vehicle can fail to appear (the map still plays through)
- m1l1: a couple of Rangers on the opening truck can render with mangled limbs
- The down-but-not-out crawl animation plays backwards
- Reload magazines keep the stock skin on a finished gun
- Pinned challenges have no in-mission panel yet
- OpenGL2 renderer: some animated lights pulse red, and distant objects can pop through fog
- Dedicated servers crash on plain deathmatch maps (listen servers are fine)

Found something else? Use **Report a Problem**, post on Discord, or open an [issue](https://github.com/MOHCoopTrilogy/releases/issues).
</details>

## Roadmap

No dates promised: online play without port forwarding, skill trees (Ranger, Corpsman, Pathfinder), a carryable MG42, new player animations, a wave-survival mode, and in-game update notices.

**Want to help?** We're looking for animators, mappers and artists (new weapons and skins, aimed animations, map ports). It's a passion project and nobody is paid, including me. Say hi on **[Discord](https://discord.gg/ukumnzBAhK)**.

## Credits

- **chrissstrahl, Smithy (1337Smithy) and HaZardModding** - the original [HZM Coop Mod](https://github.com/HaZardModding/hzm-mohaa-coop-mod) this project builds on, and its testers and community ([hazardmodding.com](http://www.hazardmodding.com))
- **The OpenMOHAA team** - the open-source [engine](https://github.com/openmoh/openmohaa)
- **HD packs** by their authors: *MOHAA HD Project*, *HRRTM - HD Realism Texture Mod* (and its blood addon), HD gun sounds, geared soldiers and HD foliage packs, plus in-house upscales made for this project
- **Weapon models and finishes** by their original authors, credited individually in game; the Double Barrel shotgun mesh by **Jean PFP** (OpenGameArt, CC0). Archive-era content is included with attribution and removed on request
- **Sound design** from licensed professional sound libraries
- **2015, Inc. / Electronic Arts** - the original *Medal of Honor: Allied Assault* trilogy

*Medal of Honor Ultimate Assault is an independent, non-commercial fan project, not affiliated with or endorsed by Electronic Arts, 2015 Inc. or any other Medal of Honor rights holder. All trademarks and assets remain their owners' property. A legitimate copy of the game is required.*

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
