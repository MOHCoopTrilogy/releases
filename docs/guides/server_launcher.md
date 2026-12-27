# Field guide: hosting with the server launcher

Want a co-op server for your friends? Medal of Honor Ultimate Assault comes with a server launcher: one window where you pick the missions, set the rules and press start. You do not have to edit any config files.

![The Missions tab of the server launcher: full campaign, one mission or your own rotation.](../screenshots/server-window.png)

*The Missions tab of the server launcher: full campaign, one mission or your own rotation.*

## Quick start

1. Start the game once from its normal shortcut, so all files are there.
2. Open the server launcher shortcut on your desktop.
3. On the **Server** tab, choose **Dedicated server** and type a server name.
4. On the **Missions** tab, choose **Full campaign**.
5. Click **Start server**. The window moves to the **Status** tab and shows the server coming up.
6. Start the game and join through **Multiplayer**.

If you play on the same PC, start the server first and the game second. An open game can hold the port the server wants.

## Dedicated, or host and play?

**Dedicated server** runs on its own, with no game window. It can keep running when you stop playing. You join it like everyone else.

**Host and play (on this PC)** starts the full game and hosts from inside it. Map rotation, automatic restart and the Discord join and leave messages need the dedicated server.

## The Server tab

- **Server name**: what players see, with a preview below it.
- **Join password**: leave it empty for an open server. If you set one, give it to your friends.
- **Admin (rcon) password**: for controlling the server. Leave it empty and the launcher makes a random one and keeps it for you. Do not share it.
- **Max players**: starts at 4. The launcher shows a suggestion for your PC next to it. The campaigns are built for four players. More can join, but expect some issues.
- **Visibility**: **Public** lists the server for everyone. **LAN / friends by IP only** keeps it off the list. New servers start unlisted.

You can keep several setups as **profiles**, with **New**, **Copy** and **Delete** at the top of the window. Two profiles can run side by side if each has its own ports.

## Pick your missions

- **Full campaign** begins in the campaign lobby and plays every mission in order.
- **One mission** starts on the mission you add from the list. When you win it, the story carries on to the next one.
- **Map rotation** plays your own list. Select a mission and click **Add**, then drag to reorder.

**Add a whole group** puts in a complete chapter or campaign at once. Use **Save list as...** to keep the list as a playlist, and tick **Shuffle** or **Loop** if you like.

Some missions are converted from your own Frontline or European Assault disc. Players who join those need to convert their own disc too.

## Set the rules

The **Gameplay** tab holds the mod's server settings, sorted into groups, with a **Search** box. Hover over a name to see more about it. Good ones to know:

- **Gore**, in the group **Gore and blood**: **Off**, **Low (explosions only)** or **Full**. This decides about lost limbs and open wounds for everyone on your server.
- **Blood**, in the same group: turn it off and all blood is gone. Gore then goes off as well, whatever you picked.
- **Player health**: how much damage players can take.
- **Last-man-standing lives**: 0 means off.
- **Downed-but-not-out revive**: when on, players who go down can be helped up.
- **Friendly fire**: off unless you turn it on.
- **Dynamic weather**: on unless you turn it off.

Tick **Changed only** to see what you have altered. **Reset all to defaults** takes you back. Click **Save**, and restart the server if it is already running.

## Let your friends in

Players on your own network can join right away. For friends on the internet, open **Advanced**, then **Network**:

1. Click **Add Windows Firewall rule...** The launcher asks first, then Windows asks for administrator rights. The rule is for the dedicated server.
2. Click **Forward ports on my router (UPnP)...** If your router does not support that, forward the ports by hand on the router's own page.
3. Click **Show my public IP** to see the address to send to your friends.
4. With the server running, click **Test from this PC**. "Open" is good news. "Can't tell" does not mean closed, because many routers cannot answer this test. A friend joining is the real proof.

The standard ports are **12203 UDP** for the game and **12300 UDP** for the server list. Keep 12203 if you can: your friends then type only your address. With any other port they must add a colon and the port number after it.

So a friend needs four things: the mod installed, the same version as the server, your address, and the join password if you set one. If your server is public, they can pick it from the server list instead.

## While it runs

The **Status** tab shows who is playing, the chat and the server console. You can **Kick** a player, **Ban IP**, send a message with **Say**, or type a console command.

Under **Advanced** you can also set a message of the day, a whitelist and Discord messages. **Reliability** has the automatic restart after a crash, a daily restart, and starting the server when you sign in to Windows.

The server records its matches by default. Find them on the **Demos** tab.

When you close the window, the launcher asks whether to stop the server too. Choose **No** and it keeps running in the background. Open the window again to stop it.

## After a mod update

Servers and players should update together. Stop every server first. Then go to **Advanced**, **Reliability** and click **Update the server files now**. When the updater is done, start the server again.

You can also tick **Check for mod updates before each start** on the same page. The check is skipped while another server from the same install is running.

## If something goes wrong

The live log is on the **Status** tab, and the **History** tab lists past events. The log files are in **%LOCALAPPDATA%\MOHCoopServer\logs**, with one folder per profile. Paste that into the address bar of a Windows folder to get there. Logs are kept for 14 days unless you change it.

To report a problem, click **Crash report...** on the Status tab. It saves a zip in your Documents folder. Your server passwords and the Discord webhook are removed from it, but it still holds logs, so look through it before you post it in public.

Ask for help or find players on [Discord](https://discord.gg/ukumnzBAhK), or open an issue on [GitHub](https://github.com/MOHCoopTrilogy/releases/issues).

*Every player needs their own copy of the games. Get the mod at [github.com/MOHCoopTrilogy/releases](https://github.com/MOHCoopTrilogy/releases).*

Written for v1.10.119.
