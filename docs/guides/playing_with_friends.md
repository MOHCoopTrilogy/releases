# Field guide: playing with friends

One player hosts, the others join. You can find a game in the server list or type a friend's address. This guide covers both sides, and what to check when it does not work.

## Before you start

- Everyone needs the mod and their own copy of the game.
- Everyone needs the same version. The game updates itself when you start it from the desktop shortcut, so let every player restart once. Servers and players should update together.
- The missions are built for four players. More can play, but expect some issues, and please report them.

## Join from the server list

1. In the main menu choose **MULTIPLAYER**, then **JOIN GAME**.
2. Pick a tab: **INTERNET**, **LAN** or **FAVOURITES**.
3. Click a server, then **JOIN**.

**CO-OP ONLY**, **HIDE FULL** and **HIDE EMPTY** make the list shorter. **REFRESH** loads it again. **FAVOURITE** keeps a server for next time. Our public co-op servers are in the same list.

<!-- PICTURE: v10120-join-game.jpg - the page JOIN GAME with the server list -->

## Join by address

Type your friend's address in the **ADDRESS** field on the same page and click **CONNECT**.

You can also use the console. Open it with the key above **Tab** and type `connect` and the address. If the host uses another port than 12203, add a colon and the port number.

If the server has a password, type `password` and the word in the console first. Then connect.

## Host from inside the game

This is the quick way for one evening.

1. Choose **MULTIPLAYER**, **HOST GAME**, then **Medal of Honor Ultimate Assault (Co-op)**.
2. Pick a mission. Set the server name, a password and **Max players** if you like. It starts at four.
3. Click **LAUNCH MISSION**.

Everyone meets in the lobby. When all players have pressed **F**, the mission starts. If someone never gets ready, it starts after five minutes anyway.

This kind of server runs inside your game, so it ends when you quit. With **DEDICATED SERVER** ticked, your game starts a separate server and then joins it. **HOST RULES** on the same page sets gore, reviving, alarms and more. See [Host rules](host_rules.md).

## Host with the server launcher

Do you want a server that keeps running, or one on another PC? Use the **Ultimate Assault Server** window. It has its own guide: [hosting with the server launcher](server_launcher.md).

![The Ultimate Assault Server window with its tabs and settings](../screenshots/server-window.png)
*The server launcher keeps every setting in one window.*

## Open the port

Friends on your home network do not need this. For friends on the internet, forward **12203 UDP** on your router to the PC that hosts. That one port is all a game needs.

A server from the launcher that should also show in the public server list needs **12300 UDP** as well. Friends who type your address never need that one.

Also let the game through the Windows firewall when it asks. Then give your friends your public address, not the one from your home network.

The launcher can try to forward the ports for you. Inside the game you do it by hand on your router's own page. If you run several servers on one PC, each needs ports of its own.

## Play on a home network

Host as usual. The others open **JOIN GAME** and the **LAN** tab. If the server is not there, they type the address of the hosting PC in the **ADDRESS** field.

## Join late

You can join while a mission is running. There is one exception. The host can play with a limited number of lives, and can turn off **LMS: Late Joiners Can Spawn**. Then a player who comes in more than three minutes after the start waits for the next mission.

If you lose the connection in a game with limited lives, come back. The server remembers how many you had left.

## When joining fails

- **The message speaks of an older or a newer build.** Your versions differ. The player or the server named in the message has to update.
- **OWN DISC NEEDED.** The server is on a Frontline or European Assault mission. You need to convert your own disc first. See [Frontline and European Assault missions](disc_missions.md).
- **Invalid password.** Set the password in the console again, then connect.
- **No answer.** Check the address and the port. Ask the host whether 12203 UDP is forwarded and the firewall lets the game through.
- **Not in the list.** Turn off the filters and click **REFRESH**. Servers from the launcher start unlisted, so try the address.
- **The server is full.** The host can raise **Max players** and start again.

Still stuck, or looking for a squad? Come to [Discord](https://discord.gg/ukumnzBAhK), or open an issue on [GitHub](https://github.com/MOHCoopTrilogy/releases/issues).

*Every player needs their own copy of the games. Get the mod at [github.com/MOHCoopTrilogy/releases](https://github.com/MOHCoopTrilogy/releases).*

Written for v1.10.120.
