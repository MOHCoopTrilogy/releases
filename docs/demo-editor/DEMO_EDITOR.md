# Demo Editor - Field Manual

Play back any recorded demo, step out of the soldier's eyes, fly a free camera around the fight,
lay down smooth camera paths, hide the HUD and put a film look over the picture. It is all built
into the game: nothing to install, nothing external. Run it from the numeric keypad or the console.

![Free camera on a recorded soldier](media/freecam-body.jpg)

## Quick start

1. **Record while you play.** Press **F9** to start and stop (hosting, each recording gets its own dated
   name, `srv_<map>_<date>_<time>`), or type `record mynight` in the
   console (`~` or `§`) and `stoprecord` when you are done.
2. **Play it back** with `demo mynight`. The editor is on for every demo.
   Demos recorded before v1.10.94 do not play in the current version; use the game version that
   recorded them.
3. **Press KP 0** to leave the soldier's eyes. Fly with **W A S D** and the mouse; **Space** goes
   up, **Ctrl** goes down.
4. **Press Del** to pause, **KP 4 / KP 6** to jump 5 seconds back or forward. At the end, the demo
   holds on its last frame instead of quitting.
5. **Press F1** for the menu: every tool in one place.

## The menu (F1)

**F1** opens the demo editor's menu over the picture. Every tool is listed there by section -
Camera, Path, Playback, Picture, Overlays, and the rest - each line with its shortcut key beside it:

- **Switches** (ON / OFF): click to turn the tool on or off.
- **Values** (zoom, tilt, speed, letterbox shape, filter strength ...): click **-** or **+**, or drag
  the slider.
- **Buttons** (GO): run the action, like adding a waypoint or jumping to the next highlight. For a
  caption, click GO beside **Add caption**, then type.

The mouse has its own cursor while the menu is open, and the shortcut keys keep working. The
**mouse wheel** scrolls when the list is longer than the screen. **F1**, **Esc** or the **X** in
the corner closes it. The menu is never in an F10 render.

The menu and every demo key only exist while a demo plays. In a game, F1, G, 1 - 4 and the
rest do exactly what you bound them to - your weapon slots, your grenade key, your vote key - and
nothing in your config is changed.

## The keypad

| Key | Does |
|---|---|
| F1 | The menu: every tool, switch and setting |
| KP 0 | Free camera on / off |
| KP 4 / KP 6 | Back / forward 5 seconds; hold to scrub, faster the longer you hold (2x up to 32x) |
| KP 5 | Step one snapshot (pauses) |
| Del or KP . | Pause / resume |
| KP 1 / 2 / 3 / 7 / 9 | Speed 0.5x / 1x / 2x / 4x / 5x |
| KP Enter | Add a camera waypoint |
| KP + | Play / stop the camera path |
| KP - | HUD: full, player names only, none |
| KP * / KP / | Next / previous filter |
| H | Clean shot: no HUD, crosshair, gun, arms or name tags |
| L | Letterbox bars |
| PgDn / PgUp | Next / previous highlight |
| KP 8 | Build and play the highlight reel |
| I / O | Corner view on / off, next player in it |
| G | Auto-director on / off |
| Z / X | Zoom in / out (free camera FOV; Shift for 1-degree steps) |
| , / . | Tilt the free camera left / right (Shift for 1-degree steps) |
| 1 / 2 / 3 / 4 | Kill feed / chat / compass / objectives on / off |
| [ / ] | Mark a clip's start / end on the timeline |
| \ | Save the marked clip as its own demo |
| Y | Add a caption here (opens a text box) |
| Del | With a clip bracket or caption selected: remove it (otherwise pause) |
| M | Sound in renders on / off |
| J / Shift+J | Depth of field on / off, stronger |
| K / Shift+K | Motion blur on / off, stronger |
| B | Outlines through walls: off, players, players + AI |
| V | Show the camera path (dots, numbered waypoints, aim ticks) |
| N / Shift+N | Select the next / previous waypoint; Enter moves it to the camera, Shift+Enter also retimes it |
| U / Shift+U | Undo / redo (path, clip points, captions) |
| Q / Shift+Q | Follow the soldier, vehicle or projectile nearest the middle (Q again: the next one) / stop |
| C | The montage editor |
| F | Photo (2x or 3x, saved to `photos/`) |
| R / Shift+R | Next render preset / make a GIF |
| E / Shift+E | Timeline preview pictures on / off / collect them for this level |
| 5 | Stats: corner, end card, both, off |
| 6 / 7 | Weather / time of day (Shift goes back) |
| W A S D, Space, Ctrl | Fly the free camera (Shift 3x faster, Alt slower) |
| Mouse | The timeline cursor; in the free camera, look around (works while paused) |
| Right mouse (hold) | In the free camera: the timeline cursor instead of looking |
| Esc | Leave the demo |

Your own key bindings are untouched, F10 and F11 included. More keys are under
[More tools](#more-tools).

## Timeline

A bar along the bottom of the screen, like a video player's, shows up by itself whenever a demo
plays with the full HUD. It shows the time played and the demo's full length, across map changes.

![Scrubbing the timeline](media/timeline-scrub.gif)

- **Click** anywhere on the bar to jump there. **Drag** to scrub: the picture follows the mouse.
- **Hover** to see the time under the mouse. The **mouse wheel** over the bar jumps 5 seconds.
- **The play button** on the left pauses and resumes; the speed is shown next to it.
  Clicking in the picture also pauses and resumes.
- **Markers:** green ticks are enemy soldiers killed (by anyone), orange ticks are player and
  allied deaths, a red flag is the recording player's own death, a gold square is an objective
  added or completed, and a blue tick below the bar is a camera waypoint. Hover a marker to see
  what happened; click it to jump to that moment.
- **Highlights:** your kills, multi-kills, close explosions, wrecked vehicles and completed
  objectives are marked too. **PgDn** jumps to the next one, **PgUp** to the one before.
- **Long demos** scrub as fast as short ones: once a stretch has been played or jumped through,
  jumping back into it is instant.
- **Map changes** split the bar (L1, L2 ...). The map that is loaded is lightly shaded. A drag
  stays inside it; let go past the split and the other map loads.
- **In the free camera** the mouse turns the camera, so hold the **right mouse button** to get the
  cursor.
- The bar is never in a clean picture: it hides with the KP - modes, and neither the bar nor the
  editor panel is in an F10 render. `demo_timeline 0` turns it off.
- **F10** (press it twice) renders your newest recording, once you have made one with F9 in this
  session; it leaves the current game. **F11** ends the render early and returns to the menu. To
  render any other demo, select it in the [Film Room](#the-film-room) and click **MAKE VIDEO**.
- **Renders** play steady at 60 fps, or the render preset's rate, however slow the PC renders, and stop
  by themselves at the demo's last frame. With [ffmpeg](https://ffmpeg.org) installed (on your PATH, in
  the game's own folder on Windows, or named by `cl_ffmpegPath`) the result is a small
  `videos/videoNNNN.mp4`; without it you get the AVI as before. `cl_aviMp4 2` keeps both, `0` AVI only.
  The video carries the game's sound (see Render sound below).

**Preview pictures.** Hover over the timeline, or drag along it, and a small picture of that moment
shows above the time, like a video site's scrub preview. The pictures are collected as you watch and
scrub. A moment you have not seen yet shows the nearest picture, or says *no preview yet*. **Shift+E**
collects every picture of the level that is loaded in one go: the demo steps through it, paused, and
comes back to where you were. **E** turns the preview on or off.

## Trim and save clips

Mark a piece of the demo and keep it as its own demo.

- **[** marks the clip's start at the playback time, **]** its end. They show on the timeline as green
  brackets, with the range between them shaded.
- **Click a bracket** to select it (it turns white and the picture jumps to that frame); **drag it** to
  move it, and the picture follows while you drag. **Del** with a bracket selected clears it (the start
  clears both).
- **\\** saves the range as a new demo, `demos/<demo>_clipN.dm_17`, which the Film Room lists. If you
  dragged a bracket, the editor first visits the start and end to mark them (the bar says SAVING
  CLIP...) and then brings you back. Captions inside the range go with the clip.
- **Render range only** (F1 menu, Timeline): with it on, a render of this demo (F10 or the Film Room's
  render) records only the marked range and finishes the video at its end. It wins over a saved
  highlight reel.
- The points are kept per demo, in `demos/cameras/<demo>.clip`.

## Titles and captions

Put text on screen at a moment of the demo; it burns into renders.

- **Y** opens a text box at the playback time (the picture holds still) - with the F1 menu open
  too, or from the menu's **Add caption** (which closes the menu first). Type, **Enter** keeps it,
  **Esc** drops it. Left / Right / Home / End / Backspace / Delete edit as usual.
- A caption shows lower centre for **Caption length** seconds (F1 menu, Timeline; default 4), fading in
  and out.
- Each caption is a lilac tab under the timeline, with a band for how long it shows. **Click** it to
  select it (the picture jumps there), **click again** or press **Enter** to edit it, **Del** removes it.
  Emptying the text and pressing Enter removes it too. Changing Caption length while a caption is
  selected changes that one.
- Captions are kept per demo, in `demos/cameras/<demo>.cap`; deleting the demo in the Film Room removes
  them. Rename a film before you add captions or clip points: those do not follow the new name.

## Highlight reel

**KP 8** builds a reel of about a minute from the demo's best highlights, plays it and saves it. To
render just the reel, select the demo in the [Film Room](#the-film-room) and click **MAKE VIDEO**; F10
does it too when the demo is your newest recording. `demo_reel clear` goes back to the whole demo.

## Free camera

Away from the soldier's eyes, every player is drawn as his full character, from any angle and
distance: his uniform, helmet, gear, the gun in his hands and the ones on his back, every armory
skin and every armory gun, animating exactly as recorded - sprinting, sliding, prone, leaning,
aiming, reloading, throwing, dying. Weather falls around the camera and the soldier's own sounds
come from where he stands.

The camera ignores whatever happens to the soldier's own view. When he scopes in or aims down his
sights, the camera keeps its own field of view and no scope overlay is drawn:

| His eyes, scoped | The free camera, same moment |
|---|---|
| ![Scoped first person](media/scope-firstperson.jpg) | ![Free camera, no scope](media/scope-freecam.jpg) |

To frame a particular player, use his slot number from `demo_names`:
`demo_camera chase 200 90 80 1` puts the camera 200 units from player 1, 90 degrees round from
where he faces, 80 units up.

![Two players from the free camera](media/two-players.jpg)

**Follow anything.** **Q** locks the camera onto a target: the soldier, vehicle, projectile, aircraft
or explosion nearest the middle of the picture first, then the next one each time you press it. You can
also click a target in the picture (hold the right mouse button for the cursor). **Shift+Q** lets go. A
small gold bracket marks the target while you edit.

- **Aim** (the default): the camera stays where you put it and turns to keep the target in the middle.
  W A S D still move it.
- **Chase**: the camera rides behind and above the target as it moves. An explosion is always filmed
  with Aim.
- **Projectile cam**: a grenade, rocket or tank shell always gets this. The camera rides right behind
  it, looking along its flight. When it bursts, the camera holds on the impact for 3 seconds, then lets go.

It all runs on the demo's own time, so slow motion slows the ride too - a quarter-speed rocket ride
looks the way you want it to. The target also becomes the path's aim lock, so a playing camera path
keeps it in the middle.

| Command | Does |
|---|---|
| `demo_follow next` / `stop` | Next target / let go (Q / Shift+Q) |
| `demo_follow 214` | Follow entity 214 (`demo_follow list` shows them) |
| `demo_follow style aim` / `chase` | How the camera follows |
| `demo_follow kinds soldiers` | Only soldiers (`vehicles`, `projectiles`, `aircraft`, `explosions`, `all`) |
| `demo_followDist 200` | How far behind a chase rides (default 160; vehicles: about twice that, aircraft: five times) |

## Camera paths

Pause, place the camera, press **KP Enter**; move on in the demo, place it again, press KP Enter
again. **KP +** flies the camera through every waypoint on a smooth curve, in step with the demo's
own time. Waypoints added at the same moment play as a fly-through instead
(`demo_pathSegTime` seconds per leg).

Two waypoints on the same moment are enough to turn the whole path into a fly-through. Its markers
then sit at the start of the timeline and cannot be dragged. If you did not mean it, press **U** to
undo the last change.

![A camera path](media/path.gif)

| Command | Does |
|---|---|
| `demo_waypoint add` | Adds a waypoint at the camera, now |
| `demo_waypoint update 2` | Moves waypoint 2 to the camera (`retime` also moves its time) |
| `demo_waypoint delete 2` | Deletes waypoint 2 |
| `demo_waypoint goto 2` | Jumps to waypoint 2 |
| `demo_waypoint list` | Lists them |
| `demo_camera_clear` | Deletes them all |

**Slow motion.** Give a waypoint its own speed and the path slows into it and speeds back out:

```
demo_waypoint speed 2 0.25     // waypoint 2 plays at quarter speed
demo_waypoint speed 0.5        // the waypoint nearest the camera, half speed
```

The change is eased from one waypoint to the next, so nothing jolts. `demo_waypoint list` shows each
waypoint's speed, and the status line shows the speed as it ramps.

**Keep someone in shot.** While the path flies the camera, it can keep aiming at a player or a spot:

| Command | Does |
|---|---|
| `demo_path follow 1` | Keep player 1 centred (`demo_names` lists the slots) |
| `demo_path lookat` | Keep aiming at whatever the centre of the view is on now |
| `demo_path lookat 120 -340 64` | Keep aiming at that point |
| `demo_path follow off` | Back to the waypoints' own aim (`lookat off` does the same) |

Speeds and the aim lock are saved with the path.

**Zoom and tilt.** **Z** zooms the free camera in and **X** out; **,** and **.** tilt it left and
right. Each press shows the new value for a moment (hold **Shift** for 1-degree steps). Set them
before **KP Enter** and the waypoint keeps them: the path then eases the zoom and the tilt from one
waypoint to the next, the same way it eases the speed. The menu has a slider for each.

**See the path.** **V** shows the path in the free camera: the curve the camera will fly as a dotted
line, and a numbered marker at every waypoint with a short tick along where it looks. The selected
waypoint is white. The path is never drawn in a render, while it plays, or with the HUD hidden.

**Edit a waypoint.** On the timeline every waypoint is a marker. Click one to select it; drag it left
or right to change its time (it stays between its neighbours; a fly-through's markers cannot be
dragged). **N** selects the next waypoint and puts the camera on it, **Shift+N** the previous one. With
a waypoint selected:

| Key | Does |
|---|---|
| **Enter** | Moves it to where the camera is now (with the camera's zoom and tilt) |
| **Shift+Enter** | The same, and moves its time to the moment on screen |
| **Del** | Deletes it |

**Undo.** **U** undoes the last change to the path, the clip points or the captions - whether you made
it with a key, the menu, the timeline or the console. **Shift+U** redoes it. The editor remembers 48
steps for each demo.

| Command | Does |
|---|---|
| `demo_wp next` / `prev` / `3` | Select the next / previous / third waypoint and jump to it |
| `demo_wp move` / `retime` / `delete` | Move the selected waypoint to the camera / and retime it / delete it |
| `demo_wp show` | Path on / off (V) |
| `demo_undo` / `demo_redo` | Undo / redo (U / Shift+U) |

## More tools

| Key | Does | Command and defaults |
|---|---|---|
| T | Tactical view from above: W A S D pan, Space / Ctrl change the height, T again leaves it | `demo_tactical` |
| P | Watch through the next player's own eyes, full screen | `demo_pov next`, `demo_pov <slot>`, `demo_pov off` |
| 8 | Bullet time here: the moment freezes while the camera swings around it; 8 again on the mark removes it | `demo_bullet`; `demo_bulletSec` 3 (seconds), `demo_bulletOrbit` 120 (degrees) |
| Shift+8 | Speed key here, with the speed set now; again on the key removes it | `demo_speedkey`; `demo_speedCurve` 1 (`0` ignores the keys) |
| 9 | Newsreel 1944 look on / off | `filter 11` |
| Shift+9 | Title card here: type `#TITLE\|a line under it`, Enter keeps it | `demo_caption card` |
| 0 / Shift+0 | Next / previous music track under renders | `demo_music next` / `prev` / `none`; `demo_musicVolume` 0.35 |
| - | Split screen: off, 2, 3 or 4 players | `demo_split` 0 |
| = | Trails of where the players went, then a heatmap, then off | `demo_trails` 0 |
| ; | Draw on the picture, on / off | `demo_draw`; `demo_drawSec` 4 (seconds a drawing shows) |
| Shift+; | Take the last drawing back | `demo_draw undo` |
| ' | Handheld camera shake: off, light, medium, heavy | `demo_handheld` 0 (up to 1) |
| Shift+C | Cut the best moments into a montage | `demo_autoreel`; `demo_reelMax` 6 (1 to 12 clips), `demo_reelLongShot` 1600 |

- **Other players' eyes** (P, the corner view and the split screen) need a recording that holds them:
  one you made as the host, or one made by a server.
- **Bullet time** swings around the target you follow with Q, or what the path aims at, or whatever is
  in the middle of the picture. It plays in renders too. `demo_bullet clear` removes every mark.
- **Speed keys** ease the playback from one key's speed to the next. Set the speed with KP 1 / 2 / 3 /
  7 / 9 or `demo_speed` first, then press Shift+8. `demo_speedkey clear` removes them all.
- **Drawing** pauses the demo and brings up the cursor. Drag with the left button for an arrow, with the
  right button for a circle, or click to type a label. Drawings go into renders. `demo_draw clear`
  removes them all.
- **Music under renders** goes into the MP4, so it needs ffmpeg. It drops when the game gets loud.
  Montages keep their own music.
- **Trails and heatmap** go into renders too, except those bigger than your screen (see Render presets).
- **Shift+C** picks multi-kills, headshots, long shots, vehicles and aircraft, puts the clips in the
  montage editor with crossfades and music, and opens it. **R** there renders it.

**Death camera.** When the player you are watching dies, the camera pulls back and circles slowly
around them until they respawn. **KP 0** starts the free camera from there.
`demo_deathCam 0` turns it off.

**Limits.** A demo holds up to 128 waypoints, 64 captions of 95 characters, 64 speed keys, 32
bullet-time marks and 96 drawings. Zoom goes from 10 to 130 degrees, tilt up to 60 degrees each way.
**U** takes back path, clip and caption changes only, not speed keys, bullet-time marks or drawings.

## The auto-director

**G** hands the camera to the auto-director. It frames one player at a time - over the shoulder,
side on, low from the front, high and wide - and cuts to a new shot every few seconds. Just before
a highlight, a kill or a death it cuts to the player it is about: wide for explosions, vehicles and
multi-kills, close for one man's kill. It pulls the camera in rather than look through a wall.

It runs on the demo's own clock, so the highlight reel (KP 8) and an F10 render get the same cuts
every time, and a jump on the timeline re-frames at once. **G** again, **KP 0** or playing a camera
path hands the camera back.

## A clean picture, and filters

**KP -** hides every HUD element - in play too, including while F9 records, and it stays hidden
through map changes and into an F10 render. The scope and iron-sight picture stays: it is the view,
not the HUD. The console command is `cleanhud`.

| Full HUD | KP - |
|---|---|
| ![Full HUD](media/hud-full.jpg) | ![Clean](media/hud-clean.jpg) |

**KP *** and **KP /** step through thirteen film looks, in play or in a demo. The name shows for a
moment, unless the HUD is hidden, so it never lands in a clean recording.

![Ten of the thirteen filters](media/filters.jpg)

The three not in the picture are **Newsreel 1944**, **Sepia newsreel** and **Kodachrome**.

**H** is the clean shot: no HUD, crosshair, gun, arms, name tags or icons over heads, just the
scene. Through a scope the scope view stays. Press **H** again to get back what you had.

**L** adds black letterbox bars for a 2.39:1 picture. `demo_letterbox 1.85` picks another shape,
`demo_letterbox 0` turns them off. Both stay on through an F10 render.

`filter list` prints them, `filter sepia` or `filter 2` picks one, `filter off` clears it, and
`r_ppFilterStrength 0.5` softens any of them. Cinematic adds 2.39:1 bars on screens narrower than
that.

**Weather and time of day.** Re-light a shot without recording it again:

- **6** steps through the weather: as recorded, clear, rain, heavy rain, snow, blizzard, fog.
  **Shift+6** goes back.
- **7** steps through the time of day: as recorded, dawn, day, dusk, night. **Shift+7** goes back.

Rain and snow are the mod's own, so they fall around the camera just as they do in a game. Fog closes
the distance in grey. The time of day colours the picture and the fog. On the older gl1 renderer only
the fog colour changes. Both settings are saved with the camera path and come back with the demo;
seeking keeps them. "As recorded" on both puts everything back exactly as it was.

| Command | Does |
|---|---|
| `demo_weather snow` | `recorded`, `clear`, `rain`, `heavy`, `snow`, `blizzard`, `fog`, or `next` / `prev` |
| `demo_time dusk` | `recorded`, `dawn`, `day`, `dusk`, `night`, or `next` / `prev` |

**Photo mode.** **F** takes a high-resolution still of the frame on screen: twice the screen's size
each way by default (4K from a 1080p screen), up to 6 times (`demo_photoScale`, or the menu). It uses
everything you set up - free camera, zoom, tilt, filter, depth of field, clean shot - and puts the
letterbox on the finished picture. The HUD, the timeline, the menu, captions, drawings and the corner
view are left out, and a photo has no motion blur. The demo pauses for a moment while it is taken and
then plays on.

Photos are saved as PNG in `photos/`. To get a JPG as well, turn on *Photo as JPG too* in the menu, or
type `demo_photoFormat jpg`. The JPG needs ffmpeg (see Recording everything).

## Film effects for renders

**Depth of field (J)** blurs what is nearer or farther than the focus point, like a film camera.
**Shift+J** makes it stronger one step at a time (0.1 to 1.0, then back round); stronger means a
shallower sharp band. At **Focus distance** 0 (F1 menu) the focus is automatic: on the player or
point a camera path's aim lock holds, otherwise the nearest thing around the centre of the screen.
Set a distance to fix it there. The first-person gun always stays sharp.

**Motion blur (K)** smears the picture along the camera's movement. **Shift+K** makes it stronger.
Playback shows a quick preview; an F10 or Film Room render does the full effect by blending several
in-between frames into each video frame (`demo_mblurFrames`, default 4), so the render takes that many
times longer.

**Outlines (B)** draw the players - or, one press later, the players and every AI soldier - as
coloured outlines you can see through walls: blue for the Allies, red for the Axis, with a faint fill
where a wall hides them. They go into renders while they are on, and only cover the soldiers the demo
carries.

All three need the gl2 renderer; in gl1 the switches do nothing. Their strengths and the focus
distance have sliders in the F1 menu (Render, Players).

## Stats

**5** steps the stats through off, corner, end card, and both. They are worked out from the demo itself,
for the recorded player:

- **Kills.** The server's kill confirmations. On hardcore, which sends none, an enemy who dies just after
  the player fired counts.
- **Deaths.** The player's own deaths in the kill feed.
- **Accuracy.** Hits (the server's hit confirmations) out of rounds fired.
- **Highlights.** Multi-kills and the best streak, vehicles destroyed, objectives, and the three best moments.

The **corner** panel counts up to the moment on screen. The **end card** is a summary over the last
frame. A render of the marked range or the whole demo holds its last frame for 4 seconds with the card
on it before the video ends (`demo_statsCardSec` sets how long). The card also shows when the editor
holds a demo's last frame. Both burn into renders, like captions.

## Render sound

F10 and Film Room renders record the game's sound with the picture, and the MP4 gets it too.
While a render runs the sound goes into the video file instead of your speakers, so you hear nothing
until it finishes. Picture and sound stay in step however long the render, through jumps and map
changes. A jump back into an earlier map in the middle of a render reloads the demo and carries on
in the same video.

- **M** (while a demo plays) turns render sound on or off; it is on to begin with.
- Your game volume does not matter: a muted game still records full sound. **Render volume** in the
  F1 menu (Render) sets the file's level, 0 to 2x.
- Turned off during a render, the rest of that video is silent; turned on during a render that started
  without sound, it applies from the next render.

**Pick what stays on screen.** With the full HUD up, **1** turns the kill feed off and on, **2** the
chat, **3** the compass and **4** the objective cards and panel - each on its own, so you can keep
the compass and lose the chat. They stay as you leave them, for every demo; in a game they change
nothing.

## Other players, map changes

Every player in the demo, not only the one who recorded it, plays back with his own skin, helmet
and guns. A demo that changes map part-way plays straight through: the clock runs on across the
change, seeking works everywhere, and jumping back into an earlier map reloads the demo for you.
You can start another demo with `demo name` while one is playing.

**I** opens a corner view through another player's eyes while you watch; **O** switches it to the
next player. It sits on top of letterbox bars and filters stop at its edge.

![An aimed reload, free camera](media/reload.gif)

## Renaming players

```
demo_names
demo_setname 0 "Sgt. Demo Tester"
demo_setname 0 -          // back to the recorded name
```

The new name shows over his head, on the scoreboard and in the kill feed.

## Every command

| Command | Does |
|---|---|
| `demo_seek 1:30` | Jump to a time (seconds or minutes:seconds) |
| `demo_seekby -10` | Jump relative to now |
| `demo_step 3` | Pause and step 1 (or 3) snapshots |
| `demo_pause` | Toggle pause; `1` / `0` sets it |
| `demo_speed 0.25` | Playback speed, 0.05 to 16 |
| `demo_camera ...` | `on`, `off`, `fov 70`, `speed 500`, `chase`, `where`, `set`, `save`, `load` |
| `demo_waypoint ...` | See Camera paths |
| `demo_path` | Play / stop the path (`play`, `stop`) |
| `demo_hidehud` | Cycle the demo HUD modes, or `0` / `1` / `2`; `3` is the clean shot |
| `cleanhud` | Hide / restore every HUD element |
| `filter ...` | Pick a filter |
| `demo_names` | List the players by slot |
| `demo_setname 3 "Name"` | Rename slot 3 (`-` restores) |
| `demo_waypoint speed [n] <x>` | Playback speed at a waypoint, 0.05 to 16 |
| `demo_path follow <slot>` / `lookat [x y z]` | Aim lock while the path plays (`off` clears) |
| `demo_clean` | Clean shot on / off (H) |
| `demo_letterbox_toggle` | Letterbox bars on / off (L) |
| `demo_mark next` / `prev` | Jump to the next / previous highlight |
| `demo_reel` | Build and play the highlight reel; `play`, `clear` |
| `encodevideo <name>` | Encode `videos/<name>.avi` to MP4 |
| `demo_zoom +` / `-` / `<fov>` | Zoom the free camera (Z / X) |
| `demo_tilt +` / `-` / `<deg>` | Tilt the free camera (. / ,) |
| `demo_director` | Auto-director on / off (G); `on`, `off` |
| `demo_overlay <killfeed\|chat\|compass\|objectives> [0\|1]` | One overlay on / off (1 - 4) |
| `demo_clip in` / `out` / `save [name]` / `clear` | Trim and save a clip ([ ] \\) |
| `demo_caption new` / `add <sec> <text>` / `edit` / `del` / `len <sec>` / `clear` / `list` | Captions (Y) |
| `demo_audio [toggle\|0\|1]`, `demo_audioVolume <0-2>` | Sound in renders (M) |
| `demo_dof [on\|off\|toggle\|step]`, `demo_dof strength <0.1-1>`, `demo_dof focus <units>` | Depth of field (J) |
| `demo_mblur [on\|off\|toggle\|step]`, `demo_mblur strength <0.1-1>`, `demo_mblur frames <1-8>` | Motion blur (K) |
| `demo_outline [next\|0\|1\|2]` | Outlines (B) |
| `demo_wp ...` | Select / move / retime / delete a waypoint (see Camera paths) |
| `demo_undo` / `demo_redo` | Undo / redo an edit (U / Shift+U) |
| `demo_follow ...` | Follow a soldier, vehicle or projectile (Q) |
| `demo_thumbs build` | Collect every timeline preview picture of this level (Shift+E) |
| `demo_weather ...` / `demo_time ...` | Weather / time of day (6 / 7) |
| `demo_photo` | Take a photo (F); `demo_photoScale 3` for 3x |
| `demo_preset next` / `0` - `4` | Render preset (R) |
| `demo_gif` | GIF of the marked clip, or the whole demo (Shift+R) |
| `demo_stats next` / `0` - `3` | Stats overlay (5); `demo_stats print` writes them to the console |
| `demo_montage ...` | The montage editor (C) |
| `demo_recnames` | How recordings are named, and the name of this demo |

| Setting | Default | Meaning |
|---|---|---|
| `demo_fov` | 90 | Free camera field of view |
| `demo_camSpeed` | 320 | Free camera flying speed |
| `demo_pathSegTime` | 2 | Seconds per leg of a fly-through path |
| `r_ppFilterStrength` | 1 | How strongly the filter is applied |
| `demo_editor` | 1 | `0` plays demos the old way |
| `demo_timeline` | 1 | `0` hides the timeline bar |
| `demo_letterbox` | 0 | Letterbox aspect; 0 is off |
| `demo_thumbs` | 1 | Timeline preview pictures (E) |
| `demo_pathShow` | 1 | The camera path drawn in the free camera (V) |
| `demo_startPaused` | 0 | `1` starts a demo paused on its first frame |
| `demo_pipCorner` | 1 | The corner view's corner: `0` top left, `1` top right, `2` bottom left, `3` bottom right |
| `demo_pipSize` | 0.3 | The corner view's share of the screen, 0.15 to 0.5 |
| `demo_statsCardSec` | 4 | Seconds a render holds the stats end card |
| `demo_ovKillfeed`, `demo_ovChat`, `demo_ovCompass`, `demo_ovObjectives` | 1 | Overlays shown in demos (1 - 4) |
| `demo_renderRange` | 0 | `1` renders only the marked clip |
| `demo_captionLen` | 4 | Seconds a new caption shows |
| `cl_aviAudio` | 1 | Sound in renders |
| `cl_aviVolume` | 1 | The render's sound level, 0 to 2 |
| `demo_mblurFrames` | 4 | In-between frames blended per video frame |
| `cl_aviMp4` | 1 | `1` = MP4 only, `2` = MP4 and AVI, `0` = AVI only |
| `cl_ffmpegPath` | | Full path to ffmpeg.exe when it is not on your PATH |

## Recording everything

A normal demo only holds what the game sent *you*: the players, soldiers and effects near you. Fly
the free camera somewhere you never looked and that part of the map is empty. When **you host**,
F9 records **the whole map** instead: every player, every soldier, every shot, explosion and sound,
wherever it happens. Nothing to type and nothing to switch on: host a game, press **F9**, play,
press **F9** again. It keeps going across map changes, and F10 renders it as before.

**Every recording keeps its own name.** Hosting, each F9 recording is saved as
`demos/srv_<map>_<date>_<time>` - for example `srv_m2l3_2026-11-04_21-40-27` - so a new one never
overwrites the last. To pick the name yourself, type `record <name>` in the console instead of pressing
F9. Stop it with `stoprecord`; F9 would start a new recording. A name that is taken gets `_2`, `_3` ...
added. The Film Room lists them under their names and can rename any of them. F10 renders the newest
recording once you have made one with F9 in this session. (On someone else's server F9 still writes
`demos/lastclip`.) The F1 menu's **Recording names** line shows the name of the demo playing.

![A U-boat pen worker far from the host, only in a whole-map demo](media/record-everything.jpg)

- **On someone else's server** F9 records the normal demo of what you saw (only the server can
  see everything).
- **Dedicated servers record every map by themselves** into `demos/auto_<date>_<time>_<map>`, and
  delete the oldest ones so the disk never fills. Server owners can tune it; players never need to:

| Setting | Default | Does |
|---|---|---|
| `sv_autoRecord` | `1` | `1` = dedicated servers record every map, `2` = listen servers too, `0` = off |
| `sv_autoRecordMax` | `30` | Keep at most this many auto demos |
| `sv_autoRecordMaxMB` | `2048` | ...and at most this many MB of them |
| `cl_recordFull` | `1` | `0` = F9 on your own server makes a normal demo |

`sv_record <name>`, `sv_stoprecord` and `sv_recordstatus` do it by hand from the server console.
The recorder costs the server 0.1 to 0.2 ms a frame. A whole-map demo is less than twice the size
of a normal one: roughly 40-50 MB an hour on a coop map.

**Render presets.** **R** steps through the presets for the next render. The status toast and the menu
show which one is picked:

| Preset | Comes out as |
|---|---|
| Custom | Your own settings (`cl_aviFrameRate`, the screen's size) |
| YouTube 1080p60 | 1920 x 1080, 60 fps |
| 4K 30 | 3840 x 2160, 30 fps |
| Vertical short | 1080 x 1920, 30 fps - the middle of the picture, for phones |
| GIF | A looping GIF, 15 fps, 480 wide |

When the preset needs more pixels than your screen has (4K, or a vertical short's 1920 lines on a
1080p screen), every frame is rendered in pieces and joined into one sharp frame, the way photos are.
That render takes longer. Captions, the stats card and the letterbox come out right on the big frame.
Motion blur is left off for those presets. ffmpeg then scales or crops the video to the preset's size.

**GIFs.** **Shift+R** makes a GIF of the marked clip (the `[` `]` range), or of the whole demo when
nothing is marked. The GIF preset also turns any render into a GIF. GIFs are saved in `videos/` beside
the videos and need ffmpeg.

## Instant replay

Something good just happened and you were not recording? Press **HOME**, or type `savereplay` in the
console, and the last 2 minutes are saved as `demos/replay_<date>_<time>_<map>`. `savereplay <name>`
picks the name. When you host it holds the whole map, on someone else's server what you saw.

Set the length in the Film Room, or with these (in seconds, `0` is off):

| Setting | Default | Does |
|---|---|---|
| `sv_replay` | 120 | Length kept while you host |
| `cl_replay` | 120 | Length kept on someone else's server |

## The Film Room

The Film Room is where Medal of Honor Ultimate Assault keeps all your demos. Click the film projector
in the main menu to open it. Every demo is a card with its picture; select one to see its maps, length,
date and players.

- **Filters:** ALL, RECORDINGS, REPLAYS, CLIPS and SERVER (what a server recorded).
- **PLAY** (or **Enter**) plays the selected demo in the editor.
- **MAKE VIDEO** renders it. A demo with a saved highlight reel renders the reel, and *Render range
  only* renders the marked clip.
- **RENAME:** type a new name first. Letters, digits, `-` and `_` are kept, spaces become `_`. The
  camera path and the renamed players go along; captions, clip points, the reel, weather, speed keys and
  drawings do not.
- **DELETE** (or **Del**) asks first.
- **CREDITS** plays the credits.
- **INSTANT REPLAY:** **<** and **>** set its length: off, 30 seconds, 1, 2 or 5 minutes.
- **GET THIS SERVER'S LAST MATCH** shows while you are on someone else's server. It downloads the
  server's newest finished demo, and the game holds still until it is in. You find it under SERVER.
  `getdemo last` does the same from the console, `demolist` asks the server for its list and
  `getdemo <name>` gets one of them. Server owners can turn this off with `sv_allowDemoDownload 0`
  (default `1`).

## Montages

**C** opens the montage editor: every demo in your `demos/` folder on the left, saved clips included,
the montage on the right in playing order, each clip with the transition into the next one. A montage
holds up to 24 clips.

| Key (while it is open) | Does |
|---|---|
| **Up / Down**, **Left / Right** | Move in a list / go to the other list |
| **Enter** | On a clip: add it to the end of the montage. On the montage: change its transition (cut, fade to black, crossfade) |
| **Del** | Take it out of the montage |
| **PgUp / PgDn** | Move it earlier / later |
| **M** | Music: none, then each of the game's own tracks |
| **S** / **L** | Save the montage / load a saved one (each L loads the next) |
| **R** | Render it |
| **C** or **Esc** | Close |

**R** renders every clip in turn, the way F10 renders a demo: with its captions, the stats card, the
render preset's frame rate and size, and render sound. ffmpeg then joins them into one MP4 in `videos/`.
Fades and crossfades last half a second, picture and sound together. The music plays under the game
sound and fades out at the end. Once the MP4 is written, the clips' own videos are removed. Montages
are always MP4: pick a preset other than GIF.

| Command | Does |
|---|---|
| `demo_montage add mynight_clip2` | Add a clip |
| `demo_montage trans 1 cross` | Transition after clip 1 (`cut`, `fade`, `cross`) |
| `demo_montage music next` / `none` | Pick the music |
| `demo_montage save bestof` / `load bestof` | Save / load `demos/montages/bestof.mtg` |
| `demo_montage render` | Render it |
| `demo_montage list` | Show it |
| `demo_montage open` | Open / close the editor (C) |
| `demo_montage remove 2` / `move 2 -1` | Take clip 2 out / move it one place earlier (`1`: later) |
| `demo_montage clear` | Empty the montage |

## Where things are saved

| File | Holds |
|---|---|
| `demos/mynight.dm_17` | The recording |
| `demos/cameras/mynight.cam` | Its camera path |
| `demos/cameras/mynight.names` | Its renamed players |
| `demos/cameras/mynight.wx` | Its weather and time of day |
| `demos/cameras/mynight.clip` | Its clip start and end |
| `demos/cameras/mynight.cap` | Its captions and title cards |
| `demos/cameras/mynight.reel` | Its highlight reel |
| `demos/cameras/mynight.spd` | Its speed keys and bullet-time marks |
| `demos/cameras/mynight.tel` | Its drawings |
| `demos/mynight.dmi` | Its details for the Film Room: maps, date, length, players |
| `demos/mynight.jpg` | Its picture in the Film Room |
| `demos/mynight.animtab` | The names of its animations, so they play right on another PC |
| `demos/montages/bestof.mtg` | A montage: its clips, transitions and music (plain text) |
| `photos/mynight_01-23.png` | A photo taken at 1:23 |
| `videos/bestof.mp4` | A rendered montage |
| `videos/video0003.gif` | A GIF |

They live in your game's `maintt` home folder. The `.cam` and `.names` files are plain text: send
them with a demo to share a finished camera move. Send the `.animtab` file as well, and the `.cap`,
`.spd`, `.tel` and `.wx` files if you used them.
