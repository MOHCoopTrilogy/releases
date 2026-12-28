# Field guide: getting started

You need your own copy of the game and one small setup program. The setup finds your game, downloads the rest and puts a shortcut on your desktop. This guide takes you from there to your first mission.

![The main menu, an attic with a map table, radios and a long bench](../screenshots/v10120-menu.jpg)
*The main menu is a room. Click the things in it.*

## What you need

- A Windows PC with an internet connection
- Your own GOG copy of **Medal of Honor: Allied Assault War Chest**, installed
- About 10 GB of free space

## Install with the setup program

1. Download [MOHCoopTrilogy-WebSetup.exe](https://github.com/MOHCoopTrilogy/releases/releases/latest/download/MOHCoopTrilogy-WebSetup.exe) and run it. It is about 3 MB and does not need administrator rights.
2. Setup looks for your GOG game. If it cannot find it, it asks you to point at the folder.
3. Pick a folder for the mod. It must be a folder of its own, not your game folder.
4. If you own the Xbox disc of Frontline or European Assault, you can add it on the next page. You can also skip this and do it later.
5. Leave the last box ticked and finish. The download starts.

The mod only reads your GOG game. It never changes it.

## If Windows shows a warning

Our files are not signed, so Windows may say **Windows protected your PC**. Click **More info**, then **Run anyway**.

If there is no such button, right-click the file, choose **Properties**, tick **Unblock** and click **OK**. Smart App Control on Windows 11 is stricter and has no button to go on. Our [Windows security page](https://github.com/MOHCoopTrilogy/releases/blob/main/docs/public/WINDOWS_SECURITY.md) explains what you can do then, and how to check that your file is the real one.

Only download the mod from our GitHub releases page.

## The first start

Always start the game from the shortcut **Medal of Honor Ultimate Assault**. The first time it downloads several gigabytes, and a window shows how far it is. The game starts by itself when this is done.

If the connection drops, click **Retry**, or start the shortcut again later. The download goes on where it stopped.

## The settings screen

At the first start the game shows four short pages. Every row already has a setting, so you can click **Play as recommended** on the first page and be done.

![The first of four settings pages. Play as recommended keeps every row as it is.](../screenshots/v10120-setup-page1.jpg)
*The first of four settings pages. Play as recommended keeps every row as it is.*

- **Action**: free aim, camera movement, weapon movement and battle stress
- **Screen**: compass, hit markers, damage direction, and whether the display hides when it is quiet
- **Game**: automatic updates, and your own Frontline or European Assault disc
- **When you host**: gore, take cover, reviving, difficulty, enemy alarms and fire

You can change all of it later. Open **OPTIONS**, turn to **GAMEPLAY** and press **SETUP** to see the same pages again.

## Your first mission, alone

1. In the main menu choose **MULTIPLAYER**, then **HOST GAME**.
2. Click the top row, **Medal of Honor Ultimate Assault (Co-op)**.
3. Pick a campaign on the left, then a mission.
4. Click **LAUNCH MISSION**.

![HOST A CO-OP GAME: campaigns on the left, missions in the middle, your server on the right.](../screenshots/v10120-host-coop.jpg)
*HOST A CO-OP GAME: campaigns on the left, missions in the middle, your server on the right.*

You need this route even when you play alone. Other players can still join you, unless you set a password.

First you stand in the lobby. Press **A** and **D** to change your uniform. Press **F** when you are ready. The countdown runs from five, and the mission loads. Alone, only you need to be ready.

<!-- PICTURE: v10120-lobby.jpg - the lobby with one player who is ready -->

The first tile of a campaign is a briefing film, not a mission. It moves on to the mission when everyone has pressed **F**.

New to this? Try **Training Camp** first. After that, [Staying alive](staying_alive.md) explains being downed, reviving and medkits.

## How updates arrive

Each time you use the shortcut, it looks for a new version. It downloads only the files that changed, then starts the game. No connection? Then the version you have starts.

If the main menu says that an update is available, close the game and start it again from the shortcut. If it also says that automatic updates are off, turn them on again on the third settings page.

## Installing by hand

If you do not want to use the setup program, take the **NoInstaller** zip files from the [release page](https://github.com/MOHCoopTrilogy/releases/releases/latest). Download every part.

1. Read **INSTALL.txt** in the first part.
2. Make a backup of the files it names.
3. Unzip all parts into your War Chest folder, the one with **MOHAA.exe**. This does overwrite files there.
4. Start the game with **Medal of Honor Ultimate Assault.bat**. You find it next to **openmohaa.exe**.
5. Always use this start file. **openmohaa.exe** started by itself is the plain original game, with no co-op.

Rather have a shortcut of your own? Make one to **openmohaa.exe**. In its **Properties**, add this to the end of **Target**, after a space: `+set com_target_game 2`

A copy installed by hand does not update itself. For each new version you download the parts again. The settings screen does not open by itself either, so look for it under **GAMEPLAY**, **SETUP**.

Stuck? Ask on [Discord](https://discord.gg/ukumnzBAhK) or open an issue on [GitHub](https://github.com/MOHCoopTrilogy/releases/issues).

*Every player needs their own copy of the games. Get the mod at [github.com/MOHCoopTrilogy/releases](https://github.com/MOHCoopTrilogy/releases).*

Written for v1.10.120.
