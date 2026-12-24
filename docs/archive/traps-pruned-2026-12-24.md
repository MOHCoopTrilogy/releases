# Moved out of docs on 2026-12-24 (size ceiling)

**Clip boxes (bug-3210, the m3l3 rocks).** (1) **A `script_model`'s box TURNS with its angles** - `ScriptSlave`
sets `EF_LINKANGLES` (`scriptslave.cpp:768`) and `CM_TransformedBoxTrace` rotates it, so a `getmins`/`getmaxs`
box is a crate around the anim bounds, and a clip sized "Y-long for yaw 90" lies ACROSS its target.
(2) **An asymmetric `setsize` is predicted as a SYMMETRIC box** (`IntegerToBoundingBox` keeps only maxs x/y,
~28u off): centre each clip on its own origin with integer half-extents. (3) **`disconnect_paths` on the full box
strands the nodes beside it** (`Path not found`, the actor stands still; `NearestStartNode` lifts its trace
32u): cut with the box inset by the hull half-width (15u), then restore it. Recipe: `gen_m3l3_rock_clips.py`.


**Wall props are placed by TRACE, never by eye (bug-4038).** Hand-snapped switches sat in doorways. Use `docs/tools/alarm_place.py` over `bsptrace.py`: origin = wall hit + normal * 3.3, yaw =
atan2(normal) exactly, z = floor + 52 (measured on vanilla; bell same wall +56); one flat plane
(57x48 patch, visible shader), 96 u clear in front, >= 56 u from every `func_*`/`script_object` mover (doors, windows,
ladders are NOT in the world brushes, a trace cannot see them), a pathnode near the stand spot, >= 700 u from spawns
(`info_player_start` is not the coop spawn). Defend zones likewise: `gen_counter_zones.py` (pathnodes float
0-110 u over the floor; outdoor ground is `terrain_z`, not a brush).

