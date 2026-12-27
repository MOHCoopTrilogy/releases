# Field guide: recording and editing your own films

Medal of Honor Ultimate Assault has a film studio built in. Record a mission, step out of your soldier's eyes, fly a camera around the fight and render the result as a video. There is nothing extra to run beside the game. This guide gets you from first recording to first film in about ten minutes.

![The Film Room: every recording, replay and clip as a card, ready to play or turn into a video.](../screenshots/v11062-demo-filmroom-cards.jpg)

*The Film Room: every recording, replay and clip as a card, ready to play or turn into a video.*

## Quick start

1. **Record.** Press **F9** while you play. Press **F9** again to stop.
2. **Missed it?** Press **HOME**. The last two minutes are saved, even if you were not recording.
3. **Open the Film Room.** Click the film projector in the main menu. Every demo is a card with its picture.
4. **Play.** Select a card and click **PLAY**. The demo opens in the editor.
5. **Press F1.** The menu lists every tool, with its shortcut key beside it. If you remember only one key, make it this one.

The editor keys only work while a demo plays. In a normal game your own key bindings stay as they are.

## What gets recorded

When **you host**, F9 records the whole map: every player, every soldier, every shot. You can fly the camera to places you never visited. Each recording gets its own name with the map, date and time, so a new one never overwrites the last.

On **someone else's server**, F9 records what you saw yourself, and each new F9 recording there replaces the last one. Rename a good one in the Film Room before you record again. While you are on a server, the Film Room also shows **GET THIS SERVER'S LAST MATCH**. It downloads the newest finished recording of that server, unless its owner turned this off.

You can set the instant replay length at the bottom of the Film Room: off, 30 seconds, or 1, 2 or 5 minutes.

## The keys worth learning first

KP means the numeric keypad.

- **F1**: the menu with every tool
- **KP 0**: free camera on or off
- **W A S D** and the mouse: fly and look. **Space** goes up, **Ctrl** goes down, **Shift** is faster, **Alt** is slower
- **Del**: pause and resume
- **KP 4** and **KP 6**: back or forward 5 seconds. Hold to scrub
- **KP 1, 2, 3**: half, normal and double speed
- **PgDn** and **PgUp**: next or previous highlight
- **KP Enter**: add a camera waypoint
- **KP +**: play or stop the camera path
- **H**: clean shot, with no HUD, gun or name tags
- **Q**: follow the soldier, vehicle or projectile nearest the middle. **Shift+Q** lets go
- **U**: undo the last change to the path, clip points or captions

## The timeline

The bar at the bottom works like the one in a video player. Click to jump, drag to scrub, hover to see a small preview picture. Green ticks are enemies killed. Orange ticks are player and allied deaths. A gold square is an objective. Click a marker to go to that moment.

In the free camera the mouse turns the view, so **hold the right mouse button** to get the cursor back.

To cut out a good part, press **[** at its start and **]** at its end. Then press **\** to save it as a demo of its own. It shows up in the Film Room under CLIPS.

## Make your first camera path

1. Press **KP 0** for the free camera and **Del** to pause.
2. Fly to where the shot should begin. Press **KP Enter**.
3. Go forward a few seconds with **KP 6**. Place the camera again and press **KP Enter**.
4. Repeat for as many points as you like.
5. Jump back to the start and press **KP +**. The camera glides through every point, in step with the action.

Move forward in time between waypoints. Two waypoints on the same moment turn the whole path into a fly-through that ignores the demo's clock. If that happens by accident, press **U**.

Press **Z** or **X** to zoom before you add a waypoint and the path will ease the zoom too. To fix a point, press **N** to select it, move the camera, then press **Enter**.

No time for a path? Press **G**. The auto-director picks the shots and cuts between them for you.

## Give it a look

- **KP *** and **KP /** step through thirteen film looks, from newsreel to Technicolor.
- **L** adds letterbox bars.
- **Y** adds a caption. Type it, then press **Enter**.
- **6** changes the weather and **7** the time of day, without recording again.
- **J** is depth of field and **K** is motion blur. Both need the newer gl2 renderer.
- **F** takes a high-resolution photo and saves it in the **photos** folder.

## Render a video

1. For MP4 files, install the free tool [ffmpeg](https://ffmpeg.org). On Windows you can put it in the game's own folder. Without it you get a much larger AVI file.
2. While the demo plays, press **R** to pick a preset: YouTube 1080p60, 4K 30, a vertical short for phones, or a GIF.
3. Leave the demo with **Esc**, select it in the Film Room and click **MAKE VIDEO**.
4. Wait until it stops by itself. You hear nothing during a render, but the sound is in the file.
5. Find the result in the **videos** folder.

To render only a marked clip, turn on **Render range only** in the F1 menu. **F11** ends a render early.

## Cut a montage

Press **C** while a demo plays. Your demos are on the left and the montage is on the right. **Enter** adds a clip. On the montage side it changes the transition: cut, fade to black or crossfade. **M** picks the music and **R** renders everything into one MP4. This needs ffmpeg.

In a hurry? **Shift+C** finds the best moments of the demo and builds a montage for you.

## Share a demo

For most people, send the rendered video. To let a friend fly around in it, send the demo itself. Look in the **demos** folder inside your game's **maintt** home folder and send these:

- the **.dm_17** file, which is the recording
- the **.animtab** file with the same name, so animations play right on another PC
- from **demos/cameras**, the **.cam** file if you made a camera path, and the **.cap** file if you wrote captions

Your friend puts them in the same folders. Demos from before v1.10.94 do not play in the current version.

## Go further

Bullet time, split screen, drawing on the picture, stats cards and every console command are in the [full manual with pictures](https://github.com/MOHCoopTrilogy/releases/blob/main/docs/demo-editor/DEMO_EDITOR.md). Show us your films on [Discord](https://discord.gg/ukumnzBAhK), and report problems on [GitHub](https://github.com/MOHCoopTrilogy/releases/issues).

*You need your own copy of the games to play. Get the mod at [github.com/MOHCoopTrilogy/releases](https://github.com/MOHCoopTrilogy/releases).*

Written for v1.10.119.
