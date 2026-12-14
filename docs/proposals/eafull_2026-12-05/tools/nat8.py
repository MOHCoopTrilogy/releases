"""[eaclips102, from eaanim101 nat101.py; ports 12631/12632] NATURAL fights on coop_ea_1_11 (LOCAL test only): no forced clip, no throw-test cvar. The level's own disc
spawn points (the area's German squads and a few partisans) fight on the normal AI while the (god) player walks a route
through the area; the client's view follows the disc soldier that just did something (a pose switch, a hit recovery,
a throw, a cover move, a start / stop / step / turn) and bursts frames of OUR window for GIFs.
  nat101.py TAG ROUTE ON SECS     ROUTE 1 village west, 2 village south (haystack 2 / church), 3 graveyard
                                  ON 1 = ealoco set on (coop_eaLoco 1, coop_eaCoverDirect 1), 0 = off
Measures (server log): QSTALL / QSLIDE (game.dll pathdistleft: a man with path left who does not move for 4 s; a man
whose rest spot is > 32u from the goal he had), Script Errors, SCRTHREADS (coop_scrthreads every 15 s), com_speeds gm
(the game module's ms a frame).
env ANIM_PAK = converted pak; CAST_FOLDER = binaries; BYO_TEST_RES; QA_SHOTS=0 = no bursts
Ports 12611 / 12612, homes under H:/hzm_work/eaanim101/run (distinct from every other agent)."""
import math
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile

R = os.environ.get("QA_RUNDIR", r"H:\hzm_work\eafull\run_nat")
MOD = os.environ.get("QA_MOD", r"H:\hzm_work\eafull\mod")
TAG, ROUTE, ON, SECS = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
PK = os.environ["ANIM_PAK"]
SHOTS = os.environ.get("QA_SHOTS", "1") == "1"
os.makedirs(R, exist_ok=True)
OV = os.path.join(R, "qa_overlay_%s.pk3" % TAG)
s = open(os.path.join(MOD, "maps", "coop_ea_1_11.scr"), encoding="latin-1", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
a = s.index("ea_womansheet:{")
b = s.index("}end", a) + 4

# route: German spawn point names, ally spawn point name, player path (x y), all from the data script's own points
ROUTES = {
    1: (["JA_NPCSpawnPoint_Village_SQ01_01", "JA_NPCSpawnPoint_SQ01_Village_01", "JA_NPCSpawnPoint_Village_SQ02_01",
         "JA_NPCSpawnPoint_Take_Cover_Mid1_01"], [(700, -1500), (980, -1440), (1250, -1350), (1450, -1450)]),
    2: (["JA_NPCSpawnPoint_SQ03_Village_01", "JA_NPCSpawnPoint_Haystack_Germans_02", "JA_NPCSpawnPoint_SQ02_EnterChurch_01",
         "JA_NPCSpawnPoint_Final_SQ01_01"], [(950, -2728), (1200, -2650), (1450, -2600), (1600, -2450)]),
    3: (["JA_NPCSpawnPoint_SQ02_Graveyard_01", "JA_NPCSpawnPoint_SQ04_Graveyard_01", "JA_NPCSpawnPoint_SQ09_01",
         "JA_NPCSpawnPoint_SQ07_01"], [(3500, -2050), (3700, -2100), (3850, -2000), (3950, -1900)]),
    # [eafull r3] the opening cellar scenes (PartisanLeaderEncounter 03-07: ExplainsPlan, SaysGoFight, PolishingWeapon,
    # TyingBootLaces, PartisanIdling): the player stands by them; the route 1 Germans are far off
    # [eafull r5] route 4 fixed: (-3300 -330) is outside the cellar (the player fell out of the world, r3b). A point with a
    # third value is reached by a jump to the floor traced from that z; the cellar scene points are -3387 -415 / -3404 -395 (z -658)
    4: (["JA_NPCSpawnPoint_Village_SQ01_01", "JA_NPCSpawnPoint_SQ01_Village_01", "JA_NPCSpawnPoint_Village_SQ02_01",
         "JA_NPCSpawnPoint_Take_Cover_Mid1_01"], [(-5040, 783, -520), (-3986, -156, -520), (-3395, -460, -640), (-3490, -395, -640)]),
    # [eafull r5] the C318 chain starts (QA_KEEPSQ=1: the men keep their squads and spawn on their own points) and Panzer3
    # (wakes within 3000u of the player; QA_FIRE=139@60 fires BR_Dispatcher_MovePanzer_Bazooka01 for its leg 2)
    # [eafull r9] the railgun (guns 6 / 7 on its deck, crews MMG_Railgun1 / 2), the village west squads for a fight
    6: (["JA_NPCSpawnPoint_Village_SQ01_01", "JA_NPCSpawnPoint_SQ01_Village_01", "JA_NPCSpawnPoint_Village_SQ02_01",
         "JA_NPCSpawnPoint_Take_Cover_Mid1_01"], [(-700, -2300), (-700, -2500), (-650, -2650), (-650, -2400)]),
    5: (["JA_NPCSpawnPoint_Allies_SQ01_01", "BR_NPCSpawnPoint_GermanWave1_1_01", "JA_NPCSpawnPoint_Allies_securechurch_01",
         "JA_NPCSpawnPoint_Protect_Tank_01"], [(2800, -600), (2700, -900), (2600, -1300), (2580, -1650)]),
}
GER, PATH = ROUTES[ROUTE]
ZH = {1: -505, 2: -515, 3: -490, 4: -520, 5: -480, 6: -380}[ROUTE]

SHEET = r'''ea_womansheet:{
	level.coop_eaTacLogOn = 1
	wait 20
	level.qa_gn[1] = "''' + GER[0] + r'''"
	level.qa_gn[2] = "''' + GER[1] + r'''"
	level.qa_gn[3] = "''' + GER[2] + r'''"
	level.qa_gn[4] = "''' + GER[3] + r'''"
	level.qa_px[1] = ''' + str(PATH[0][0]) + r'''
	level.qa_py[1] = ''' + str(PATH[0][1]) + r'''
	level.qa_px[2] = ''' + str(PATH[1][0]) + r'''
	level.qa_py[2] = ''' + str(PATH[1][1]) + r'''
	level.qa_px[3] = ''' + str(PATH[2][0]) + r'''
	level.qa_py[3] = ''' + str(PATH[2][1]) + r'''
	level.qa_px[4] = ''' + str(PATH[3][0]) + r'''
	level.qa_py[4] = ''' + str(PATH[3][1]) + r'''
''' + "".join("\tlevel.qa_pz[%d] = %d\n" % (i + 1, pt[2]) for i, pt in enumerate(PATH) if len(pt) > 2) + r'''
	while( $player[1] == NULL ){ wait 1 }
	local.p0 = waitthread qa_ground level.qa_px[1] level.qa_py[1] ''' + str(ZH) + r'''
	$player[1].origin = local.p0
	println( "^~^~^ EAQSTART route ''' + str(ROUTE) + r''' at " + local.p0 + " t " + level.time )
	//the area's German squads, 3 men a point, and three partisans by the player
	level.qa_ger = 0
	for( local.k = 1; local.k <= 4; local.k++ ){
		if( getcvar "qa_nospawn" != "1" ){ waitthread qa_spawnpt level.qa_gn[local.k] 3 NIL }
	}
	if( getcvar "qa_nospawn" != "1" ){
		waitthread qa_spawnpt "JA_NPCSpawnPoint_Allies_SQ01_01" 3 ( local.p0 + ( -96 0 0 ) )
		waitthread qa_spawnpt "JA_NPCSpawnPoint_Allies_SQ02_01" 3 ( local.p0 + ( -96 -160 0 ) )
	}
	thread qa_watch
	thread qa_cam
	thread qa_walk
	if( getcvar "qa_nospawn" != "1" ){ thread qa_refill }
''' + "".join("\tthread qa_fire %s %s\n" % tuple(x.split("@")) for x in os.environ.get("QA_FIRE", "").split() if "@" in x) + r'''	println( "^~^~^ EAQHITS cvar [" + ( getcvar "qa_hits" ) + "]" )
	if( getcvar "qa_hits" != "" && getcvar "qa_hits" != "0" ){ thread qa_hits }
''' + "".join("\tthread qa_mmgcyc %s %s\n" % tuple(x.split("@")) for x in os.environ.get("QA_MMGCYC", "").split() if "@" in x) + ("\tthread qa_cvlose\n" if os.environ.get("QA_CVLOSE") == "1" else "") + ("\tthread qa_pzcam\n" if os.environ.get("QA_PZCAM") == "1" else "") + r'''
	wait ''' + str(SECS) + r'''
	println( "^~^~^ EAQDONE t " + level.time )
}end

//[camera runs] rcon "set qa_cam N": the (notarget, god) player stands 170u off soldier N's side, looks at him for
//3.5 s, then goes back to the route spot. Prints EAQCAM with the view angles for the client.
qa_cam:{
	setcvar "qa_cam" "0"
	while( 1 ){
		waitframe
		local.n = int( getcvar "qa_cam" )
		if( local.n <= 0 ){ continue }
		setcvar "qa_cam" "0"
		local.e = NIL
		for( local.i = 1; local.i <= level.ea_actN; local.i++ ){
			local.a = level.ea_actE[local.i]
			if( local.a != NIL && local.a != NULL ){
				if( local.a.entnum == local.n ){ local.e = local.a }
			}
		}
		if( local.e == NIL ){ continue }
		if( !( isalive local.e ) ){ continue }
		level.qa_camOn = 1
		local.back = $player[1].origin
		local.best = NIL
		for( local.k = 0; local.k < 8; local.k++ ){
			local.y = local.e.angles[1] + 60 + local.k * 45
			local.fw = angles_toforward ( 0 local.y 0 )
			local.c = local.e.origin + ( local.fw * 170 ) + ( 0 0 40 )
			local.vis = sighttrace ( local.e.origin + ( 0 0 50 ) ) ( local.c + ( 0 0 20 ) ) 1
			if( local.vis == 1 && local.best == NIL ){ local.best = local.c }
		}
		if( local.best == NIL ){ local.best = local.e.origin + ( angles_toforward ( 0 ( local.e.angles[1] + 90 ) 0 ) * 170 ) + ( 0 0 40 ) }
		local.g = trace local.best ( local.best - ( 0 0 200 ) ) 1
		$player[1].origin = local.g + ( 0 0 2 )
		local.t0 = level.time
		while( level.time - local.t0 < 3.5 && local.e != NULL ){
			local.v = vector_toangles ( ( local.e.origin + ( 0 0 40 ) ) - ( $player[1].origin + ( 0 0 64 ) ) )
			println( "^~^~^ EAQCAM " + local.n + " " + local.v + " " + $player[1].origin )
			wait 0.4
		}
		$player[1].origin = local.back
		level.qa_camOn = 0
	}
}end

//[eaclips102] hits that land: every qa_hits seconds a live German within 1500u of the player takes a 15-point
//MOD_BULLET hit (a random head / torso / arm / leg location, the direction from the player) through the engine's damage
//event -> Actor pain -> anim/pain.scr, the live path (flanvil hzm_flfight.scr recipe)
qa_pzcam:{
	//[r9] the converted Panzers (level.ea_tk): their positions as EAQPOS lines; a tank that moves gets the camera
	//beside it (360u off its flank, on the ground) for 14 s, re-placed every 2.5 s
	local.n = 0
	while( local.n < 3 ){
		wait 0.5
		if( $player[1] == NULL || level.ea_tk == NIL ){ continue }
		local.pick = NIL
		for( local.i = 1; local.i <= 8; local.i++ ){
			local.t = level.ea_tk[local.i]
			if( local.t == NIL || local.t == NULL ){ continue }
			println( "^~^~^ EAQPOS " + local.t.entnum + " " + local.t.origin )
			if( level.qa_tkO[local.i] != NIL ){
				if( vector_length ( local.t.origin - level.qa_tkO[local.i] ) > 12 ){ local.pick = local.t }
			}
			level.qa_tkO[local.i] = local.t.origin
		}
		if( local.pick == NIL ){ continue }
		level.qa_camOn = 1
		local.back = $player[1].origin
		println( "^~^~^ EAQFOCUS " + local.pick.entnum + " panzer moving t " + level.time )
		local.t0 = level.time
		while( level.time - local.t0 < 14 && local.pick != NULL ){
			local.side = angles_toleft local.pick.angles
			local.fw = angles_toforward local.pick.angles
			local.c = local.pick.origin + ( local.side * 210 ) + ( local.fw * 130 ) + ( 0 0 120 )
			local.g = trace local.c ( local.c - ( 0 0 500 ) ) 1
			$player[1].origin = local.g + ( 0 0 2 )
			for( local.w = 0; local.w < 5; local.w++ ){
				println( "^~^~^ EAQPOS " + local.pick.entnum + " " + local.pick.origin )
				wait 0.5
				if( local.pick == NULL ){ break }
			}
		}
		$player[1].origin = local.back
		level.qa_camOn = 0
		local.n++
		wait 10
	}
}end

qa_view local.e local.r:{
	//[r9b] a spot on the man's own floor (within 48u of his height) with a clear line to him: radius r, then r +- 60
	local.best = NIL
	for( local.m = 0; local.m < 3; local.m++ ){
		local.rr = local.r + ( local.m * 60 ) - 60
		for( local.j = 0; local.j < 12; local.j++ ){
			if( local.best != NIL ){ continue }
			local.y = local.e.angles[1] + 60 + local.j * 30
			local.c = local.e.origin + ( angles_toforward ( 0 local.y 0 ) * local.rr ) + ( 0 0 40 )
			if( !( sighttrace ( local.e.origin + ( 0 0 50 ) ) local.c 1 ) ){ continue }
			local.q = trace local.c ( local.c - ( 0 0 400 ) ) 1
			local.dz = local.q[2] - local.e.origin[2]
			if( local.dz < 0 ){ local.dz = 0 - local.dz }
			if( local.dz < 48 ){ local.best = local.q }
		}
	}
	if( local.best == NIL ){
		local.c = local.e.origin + ( angles_toforward ( 0 ( local.e.angles[1] + 90 ) 0 ) * local.r ) + ( 0 0 40 )
		local.best = trace local.c ( local.c - ( 0 0 400 ) ) 1
	}
}end ( local.best + ( 0 0 2 ) )

qa_mmgcyc local.k local.t:{
	wait local.t
	local.e = $( "ea_mg" + local.k + "_gunner" )
	local.g = level.ea_mgGun[local.k]
	if( local.e == NULL || local.g == NIL || local.g == NULL ){
		println( "^~^~^ EAQMMG " + local.k + " no gunner t " + level.time )
		end
	}
	if( !( isalive local.e ) ){ end }
	level.qa_camOn = 1
	$player[1].origin = waitthread qa_view local.e 170
	println( "^~^~^ EAQFOCUS " + local.e.entnum + " mmg " + local.k + " view " + $player[1].origin + " t " + level.time )
	wait 0.6
	println( "^~^~^ EAQFOCUS " + local.e.entnum + " mmg " + local.k + " again t " + level.time )
	wait 1.4
	local.o = local.e.origin
	local.a = local.e.angles
	setcvar "timescale" "0.25"
	local.g waitthread global/mg42_active.scr::disable
	local.r = local.e waitthread maps/coop_ea_1_11.scr::ea_mmg_io "exit"
	println( "^~^~^ EAQMMG " + local.k + " exit " + local.r + " now " + local.e.origin + " t " + level.time )
	wait 0.6
	setcvar "timescale" "1"
	if( local.e == NULL ){ end }
	if( !( isalive local.e ) ){ end }
	setcvar "timescale" "0.25"
	local.e.origin = local.o
	local.e.angles = local.a
	local.r = local.e waitthread maps/coop_ea_1_11.scr::ea_mmg_io "enter"
	println( "^~^~^ EAQMMG " + local.k + " enter " + local.r + " t " + level.time )
	wait 0.4
	setcvar "timescale" "1"
	if( local.e != NULL ){
		local.e exec global/enable_ai.scr
		local.g thread global/mg42_active.scr::mg42
	}
	wait 2
	level.qa_camOn = 0
}end

qa_cvlose:{
	local.n = 0
	while( local.n < 4 ){
		wait 0.3
		if( $player[1] == NULL ){ continue }
		local.pick = NIL
		for( local.i = 1; local.i <= level.ea_actN; local.i++ ){
			local.a = level.ea_actE[local.i]
			if( local.a == NIL || local.a == NULL ){ continue }
			if( !( isalive local.a ) ){ continue }
			if( local.a.team == "american" || local.a.team == "allies" ){ continue }
			if( local.a.flags["ea_cvT"] == NIL || local.a.flags["ea_cvPos"] == NIL || local.a.flags["ea_cvg"] == NIL ){ continue }
			if( level.time - local.a.flags["ea_cvT"] > 0.6 ){ continue }
			if( local.a.enemy == NULL || local.a.enemy == NIL ){ continue }
			if( vector_length ( local.a.origin - $player[1].origin ) > 1300 ){ continue }
			local.pick = local.a
		}
		if( local.pick == NIL ){ continue }
		level.qa_camOn = 1
		local.back = $player[1].origin
		$player[1].origin = waitthread qa_view local.pick 190
		println( "^~^~^ EAQFOCUS " + local.pick.entnum + " cvlose pose " + local.pick.flags["ea_cvPose"] + " t " + level.time )
		wait 1.2
		if( local.pick != NULL ){
			if( isalive local.pick && local.pick.flags["ea_cvPos"] != NIL ){
				setcvar "timescale" "0.35"
				local.pick.enableEnemy = 0
				println( "^~^~^ EAQCVLOSE " + local.pick.entnum + " cvT " + ( level.time - local.pick.flags["ea_cvT"] ) + " t " + level.time )
				wait 2.2
				setcvar "timescale" "1"
				wait 3
				if( local.pick != NULL ){ local.pick.enableEnemy = 1 }
			}
		}
		$player[1].origin = local.back
		level.qa_camOn = 0
		local.n++
		wait 12
	}
	setcvar "timescale" "1"
}end

qa_hits:{
	local.per = int( getcvar "qa_hits" )
	if( local.per < 1 ){ local.per = 4 }
	println( "^~^~^ EAQHITS start every " + local.per + " s t " + level.time )
	while( 1 ){
		wait local.per
		if( $player[1] == NULL ){ continue }
		local.best = NIL
		local.bd = 4000
		for( local.i = 1; local.i <= level.ea_actN; local.i++ ){
			local.a = level.ea_actE[local.i]
			if( local.a == NIL || local.a == NULL ){ continue }
			if( !( isalive local.a ) ){ continue }
			if( local.a.team == "american" || local.a.team == "allies" ){ continue }
			//a man on the fixed-fire poses in the open (not in a cover pose this moment): his recovery is what is measured
			if( getcvar "qa_hitfs" == "1" ){
				if( local.a.flags["ea_fp"] == NIL ){ continue }
				if( local.a.flags["ea_cvT"] != NIL ){
					if( level.time - local.a.flags["ea_cvT"] < 3 ){ continue }
				}
			}
			local.d = vector_length ( local.a.origin - $player[1].origin )
			if( local.d < local.bd && ( randomint 3 ) != 0 ){
				local.best = local.a
				local.bd = local.d
			}
		}
		if( local.best == NIL ){ continue }
		local.r = randomint 6
		local.loc = 2
		if( local.r == 1 ){ local.loc = 3 }
		if( local.r == 2 ){ local.loc = 4 }
		if( local.r == 3 ){ local.loc = 9 }
		if( local.r == 4 ){ local.loc = 13 }
		if( local.r == 5 ){ local.loc = 0 }
		local.pos = local.best.origin + ( 0 0 40 )
		local.dir = vector_normalize ( local.pos - ( $player[1].origin + ( 0 0 56 ) ) )
		local.fp = local.best.flags["ea_fp"]
		if( local.fp == NIL ){ local.fp = "-" }
		println( "^~^~^ EAHIT " + local.best.entnum + " loc " + local.loc + " pos " + local.best.position + " fp " + local.fp + " hp " + local.best.health + " t " + level.time )
		local.best damage $player[1] 15 $player[1] local.pos local.dir ( 0 0 0 ) 0 0 18 local.loc
	}
}end

qa_ground local.x local.y local.z0:{
	local.q = trace ( local.x local.y ( local.z0 + 80 ) ) ( local.x local.y ( local.z0 - 500 ) ) 1
}end ( local.q + ( 0 0 2 ) )

qa_fire local.i local.t:{
	wait local.t
	println( "^~^~^ EAQFIRE " + local.i + " " + level.ea_lo_name[local.i] + " t " + level.time )
	waitthread maps/coop_ea_1_11.scr::ea_lo_fire local.i
}end

qa_spawnpt local.name local.n local.at:{
	local.ax = 0
	for( local.i = 1; local.i <= level.ea_sp_n; local.i++ ){
		if( level.ea_sp_name[local.i] == local.name ){ local.ax = local.i }
	}
	if( local.ax == 0 ){
		println( "^~^~^ EAQ nopoint " + local.name )
		end
	}
	local.sqx = level.ea_sp_sq[local.ax]
	''' + ("" if os.environ.get("QA_KEEPSQ") == "1" else 'level.ea_sp_sq[local.ax] = ""') + r'''
	local.base = level.ea_sp_pos[local.ax]
	if( local.at != NIL ){ local.base = local.at }
	for( local.m = 1; local.m <= local.n; local.m++ ){
		local.dx = ( local.m - 2 ) * 56
		level.ea_spAt[local.ax] = local.base + ( local.dx ( local.dx * 0.5 ) 0 )
		local.n0 = level.ea_actN
		waitthread maps/coop_ea_1_11.scr::ea_mk_actor local.ax
		if( level.ea_actN > local.n0 ){
			local.e = level.ea_actE[level.ea_actN]
			println( "^~^~^ EAQNAT " + local.e.entnum + " " + local.name + " team " + local.e.team + " grp " + local.e.weapongroup )
		}
		wait 0.3
	}
	level.ea_sp_sq[local.ax] = local.sqx
}end

//keep the fight going: a fresh German squad when fewer than four are alive (cap 40 spawned)
qa_refill:{
	local.tot = 0
	while( 1 ){
		wait 5
		local.live = 0
		for( local.i = 1; local.i <= level.ea_actN; local.i++ ){
			local.e = level.ea_actE[local.i]
			if( local.e != NIL && local.e != NULL ){
				if( isalive local.e && local.e.team != "american" && local.e.team != "allies" ){ local.live++ }
			}
		}
		if( local.live < 4 && local.tot < 28 ){
			local.k = 1 + randomint 4
			waitthread qa_spawnpt level.qa_gn[local.k] 3 NIL
			local.tot = local.tot + 3
		}
	}
}end

//the player walks the route and back (ground-traced steps, 110 u/s), dwelling 12-20 s at each point
qa_walk:{
	local.i = 1
	local.dir = 1
	while( 1 ){
		local.j = local.i + local.dir
		if( local.j > 4 || local.j < 1 ){
			local.dir = 0 - local.dir
			local.j = local.i + local.dir
		}
		local.to = waitthread qa_ground level.qa_px[local.j] level.qa_py[local.j] $player[1].origin[2]
		if( level.qa_pz[local.j] != NIL ){
			local.to = waitthread qa_ground level.qa_px[local.j] level.qa_py[local.j] level.qa_pz[local.j]
			while( level.qa_camOn == 1 ){ wait 0.5 }
			$player[1].origin = local.to
			local.i = local.j
			println( "^~^~^ EAQAT " + local.i + " " + $player[1].origin + " t " + level.time + " (jump)" )
			wait ( 12 + randomint 8 )
			continue
		}
		local.fr = $player[1].origin
		local.d = vector_length ( local.to - local.fr )
		local.ns = int ( local.d / 11 ) + 1
		for( local.s = 1; local.s <= local.ns; local.s++ ){
			local.q = local.fr + ( ( local.to - local.fr ) * ( local.s / ( local.ns * 1.0 ) ) )
			local.g = waitthread qa_ground local.q[0] local.q[1] $player[1].origin[2]
			if( local.g[2] > $player[1].origin[2] + 40 ){ break }
			while( level.qa_camOn == 1 ){ wait 0.5 }
			$player[1].origin = local.g
			wait 0.1
		}
		local.i = local.j
		println( "^~^~^ EAQAT " + local.i + " " + $player[1].origin + " t " + level.time )
		wait ( 12 + randomint 8 )
	}
}end

//every 0.5 s: positions for the camera, stalls and slides on the path getters (sv_hzmPathLeft 1)
qa_watch:{
	local.tick = 0
	while( 1 ){
		wait 0.5
		local.tick++
		if( $player[1] != NULL && ( local.tick % 2 ) == 0 ){ println( "^~^~^ EAQPL " + ( $player[1].origin + ( 0 0 56 ) ) ) }
		for( local.i = 1; local.i <= level.ea_actN; local.i++ ){
			local.e = level.ea_actE[local.i]
			if( local.e == NIL || local.e == NULL ){ continue }
			if( !( isalive local.e ) ){ continue }
			local.n = local.e.entnum
			if( ( local.tick % 2 ) == 0 ){ println( "^~^~^ EAQPOS " + local.n + " " + local.e.origin ) }
			local.pd = waitthread anim/ea_patheng.scr::left local.e
			if( local.pd == NIL ){ continue }
			if( local.e.turret != NIL && local.e.turret != NULL ){
				level.qa_stT[local.n] = NIL
				continue
			}
			//stall: path left, no ground covered for 4 s
			if( local.pd > 64 ){
				if( level.qa_stT[local.n] == NIL ){
					level.qa_stT[local.n] = level.time
					level.qa_stP[local.n] = local.e.origin
				}else if( vector_length ( local.e.origin - level.qa_stP[local.n] ) > 16 ){
					level.qa_stT[local.n] = level.time
					level.qa_stP[local.n] = local.e.origin
				}else if( level.time - level.qa_stT[local.n] >= 4 ){
					println( "^~^~^ QSTALL " + local.n + " pdl " + local.pd + " at " + local.e.origin + " think " + local.e.thinkstate + " t " + level.time )
					level.qa_stT[local.n] = level.time
				}
			}else{
				level.qa_stT[local.n] = NIL
			}
			//slide: the goal on the last leg, then where he comes to rest 1 s after the path ends
			if( local.pd > 0 && local.pd < 48 ){
				level.qa_goal[local.n] = local.e.nextcorner
			}
			if( local.pd > 0 ){
				level.qa_had[local.n] = 1
				level.qa_arrT[local.n] = NIL
			}else if( level.qa_had[local.n] == 1 ){
				if( level.qa_arrT[local.n] == NIL ){
					level.qa_arrT[local.n] = level.time
				}else if( level.time - level.qa_arrT[local.n] >= 1 ){
					level.qa_had[local.n] = 0
					if( level.qa_goal[local.n] != NIL ){
						local.dv = local.e.origin - level.qa_goal[local.n]
						local.ov = vector_length ( local.dv[0] local.dv[1] 0 )
						println( "^~^~^ QARRIVE " + local.n + " off " + local.ov + " t " + level.time )
						if( local.ov > 32 ){ println( "^~^~^ QSLIDE " + local.n + " off " + local.ov + " at " + local.e.origin + " goal " + level.qa_goal[local.n] + " t " + level.time ) }
					}
					level.qa_goal[local.n] = NIL
				}
			}
		}
	}
}end'''

s = s[:a] + SHEET.replace("\n", nl) + s[b:]
FILES = ("anim/attack.scr", "anim/ea_fire.scr", "anim/ea_cover.scr", "anim/ea_loco.scr", "anim/ea_patheng.scr",
         "anim/grenadethrow.scr", "anim/aim.scr", "anim/shoot.scr", "anim/pain.scr", "anim/reload.scr", "anim/idle.scr",
         "anim/runto_inopen.scr", "anim/runto_casual.scr", "anim/walk.scr", "coop_mod/eatactic.scr",
         "coop_mod/aihandler.scr", "global/weapon.scr", "anim/killed.scr", "anim/grenadekick.scr", "anim/grenadereturn.scr", "anim/motionblend.scr")
with zipfile.ZipFile(OV, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("maps/coop_ea_1_11.scr", s.encode("latin-1"))
    for _x in os.environ.get("QA_EXTRA", "").split():
        z.write(os.path.join(MOD, _x), _x)
    for f_ in FILES:
        if os.path.exists(os.path.join(MOD, f_)):
            z.write(os.path.join(MOD, f_), f_)
if os.environ.get("QA_BUILD_ONLY") == "1":
    sys.exit(0)

sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools\byoaudit")
sys.path.insert(0, r"H:\hzm_work\eacast\tools")
r = subprocess.run([sys.executable, r"H:\hzm_work\screen_slot.py", "acquire", "eafull", "15",
                    "eafull: EA natural fights (cover rig picks) %s (1 client, muted, secondary monitor, in_gamepad 0)" % TAG])
if r.returncode:
    sys.exit("no slot")
OUT = os.path.join(R, "shots_" + TAG)
os.makedirs(OUT, exist_ok=True)
VEC = r"\( ([-\d.]+) ([-\d.]+) ([-\d.]+) \)"
EV = re.compile(r"\^~\^~\^ (EAFPOSE|EAFTHROW|EAGREN|EAHIT|EACVD|EACVT|EATHROW|EALO\w*|EAFSHOT|EAPAUSE|EACV3|EACVB|EAICSPOSE|EARIGIO|EAQFOCUS|EACVXS) (\d+) ([^\n]*)")
GRABLOG = {"n": 0, "black": 0, "fixed": 0}


def grab(c, path):
    """[eafull r2] capture_png + a black-frame check: an all-black frame logs the window's state once (iconic / visible /
    rect) and, when the window was minimized, restores it with SW_SHOWNOACTIVATE (never activates) and captures again"""
    import ctypes
    from ctypes import wintypes as wt
    from PIL import Image, ImageStat
    GRABLOG["n"] += 1
    r_ = c.c.capture_png(path)
    if not r_:
        return r_
    if ImageStat.Stat(Image.open(path).convert("L")).mean[0] >= 1.0:
        return r_
    GRABLOG["black"] += 1
    u32 = ctypes.WinDLL("user32")
    h = c.c.hwnd()
    rc = wt.RECT()
    u32.GetWindowRect(h, ctypes.byref(rc))
    st = (bool(u32.IsIconic(h)), bool(u32.IsWindowVisible(h)), (rc.left, rc.top, rc.right, rc.bottom))
    if GRABLOG["black"] <= 3:
        print("grab black: iconic %s visible %s rect %s" % st, flush=True)
    if st[0]:
        u32.ShowWindow(h, 4)
        time.sleep(0.3)
        r_ = c.c.capture_png(path)
        if r_ and ImageStat.Stat(Image.open(path).convert("L")).mean[0] >= 1.0:
            GRABLOG["fixed"] += 1
    return r_


try:
    import castvis as cv
    import byoclient
    HOME, SHOME = os.path.join(R, "clhome"), os.path.join(R, "srvhome")
    for home in (HOME, SHOME):
        mt = os.path.join(home, "maintt")
        os.makedirs(mt, exist_ok=True)
        for fn in os.listdir(mt):
            if fn.lower().endswith(".pk3"):
                os.remove(os.path.join(mt, fn))
        shutil.copyfile(PK, os.path.join(mt, "zzzz_coop_ea_1_11_eafull.pk3"))
        shutil.copyfile(OV, os.path.join(mt, "zzzzzzzz_qa_overlay.pk3"))
    folder = os.environ.get("CAST_FOLDER")
    sets = [("coop_dev", "1"), ("coop_eatest", "17"), ("coop_dbno", "0"), ("developer", "1"), ("coop_health", "100000"),
            ("coop_eaLoco", ON), ("coop_eaCoverDirect", ON), ("com_speeds", "1"), ("qa_hits", os.environ.get("QA_HITS", "0"))] + [tuple(x.split("=", 1)) for x in os.environ.get("QA_SETS", "").split() if "=" in x]

    class Srv(byoclient.Server):
        def __init__(self):
            super().__init__("coop_ea_1_11", sets=sets, folder=folder, port=12721)
            self.home = SHOME
            self.maintt = os.path.join(SHOME, "maintt")
            self.log = os.path.join(self.maintt, "qconsole.log")

    cl = byoclient.Client("coop_ea_1_11", sets=[("cheats", "1")] + [tuple(x.split("=", 1)) for x in os.environ.get("QA_CSETS", "").split() if "=" in x], folder=folder, home=HOME, port=12722,
                          connect="127.0.0.1:12721", w=1280, h=720, name="eafull", cfg=['bind F8 "exec byostep.cfg"'])

    with Srv() as srv, cl as c:
        print("joined", byoclient.join_client(srv, c, "eafull", 400), flush=True)
        print("spawned", cv.spawn_in(srv, c), flush=True)
        cv.cstep(c, ["in_gamepad 0", "s_volume 0", "coop_tinnitusBaseVol 0", "coop_tinnitusMuffle 0", "dog", "com_maxfps 60",
                     "cg_drawviewmodel 0", "cg_drawhud 0"])
        if not srv.wait(r"EAQSTART", 400, clients=(c,)):
            raise RuntimeError("no start")
        t0 = time.time()
        pos, pl = {}, None
        off = len(srv.text())
        nshot, last_thr, last_face, focus, burst_until, nb, last_fire = 0, 0, 0, None, 0, 0, 0
        ger = set()
        while time.time() - t0 < SECS + 30:
            txt = srv.text()
            new, off = txt[off:], len(txt)
            for m in re.finditer(r"EAQPOS (\d+) " + VEC, new):
                pos[m.group(1)] = [float(x) for x in m.groups()[1:]]
            for m in re.finditer(r"EAQPL " + VEC, new):
                pl = [float(x) for x in m.groups()]
            for m in re.finditer(r"EAQNAT (\d+) \S+ team (\w+)", new):
                if m.group(2) == "german":
                    ger.add(m.group(1))
            if "EAQDONE" in new:
                break
            # the event worth filming: anything but a plain shot / pause, nearest the player first
            evs = [(m.group(1), m.group(2)) for m in EV.finditer(new) if m.group(1) not in ("EAFSHOT", "EAPAUSE")]
            if os.environ.get("QA_ONLY"):
                evs = [e_ for e_ in evs if e_[0] in os.environ["QA_ONLY"].split(",")]
            for kind, ent in evs:
                if kind == "EAQFOCUS":
                    focus = ent
                    last_face = 0
                    if SHOTS and time.time() > burst_until:
                        burst_until = time.time() + float(os.environ.get("QA_BURST", "2.5"))
                        nb += 1
                        print("burst", nb, kind, focus, "(focus)", flush=True)
            if SHOTS and evs and pl and time.time() > burst_until:
                best = None
                for kind, ent in evs:
                    if ent in pos:
                        d = math.dist(pos[ent][:2], pl[:2])
                        if d < float(os.environ.get("QA_NEAR", "1400")) and (best is None or d < best[0]):
                            best = (d, kind, ent)
                if best:
                    focus = best[2]
                    burst_until = time.time() + float(os.environ.get("QA_BURST", "2.5"))
                    nb += 1
                    print("burst", nb, best[1], focus, "d %.0f" % best[0], flush=True)
            if pl and time.time() - last_face > 0.8:
                tgt = pos.get(focus) if focus else None
                if tgt is None and pos:
                    near = sorted(pos.items(), key=lambda kv: math.dist(kv[1][:2], pl[:2]))
                    tgt = near[0][1] if near else None
                if tgt:
                    dx, dy, dz = tgt[0] - pl[0], tgt[1] - pl[1], (tgt[2] + 36) - pl[2]
                    pitch = -math.degrees(math.atan2(dz, math.hypot(dx, dy)))
                    try:
                        cv.cstep(c, ["face %.1f %.1f 0" % (pitch, math.degrees(math.atan2(dy, dx)))], timeout=8)
                    except RuntimeError:
                        pass
                    last_face = time.time()
                    # the player fights too: a short burst at a German he faces (every 8 s at most)
                    fe = focus if (focus in ger and focus in pos) else None
                    if fe and math.dist(pos[fe][:2], pl[:2]) < 1500 and time.time() - last_fire > 8:
                        try:
                            cv.cstep(c, ["+attack", "wait 25", "-attack"], timeout=8)
                        except RuntimeError:
                            pass
                        last_fire = time.time()
            if time.time() - last_thr > 15:
                with open(os.path.join(R, "thr_%s.txt" % TAG), "a") as tf:
                    tf.write("T %.0f\n%s\n" % (time.time() - t0, srv.rcon("coop_scrthreads 12", timeout=3)))
                last_thr = time.time()
            if SHOTS and time.time() < burst_until:
                grab(c, os.path.join(OUT, "b%03d_%s_%03d.png" % (nb, focus, nshot)))
                nshot += 1
                time.sleep(0.1)
            else:
                time.sleep(0.25)
        with open(os.path.join(R, "thr_%s.txt" % TAG), "a") as tf:
            tf.write("T %.0f\n%s\n" % (time.time() - t0, srv.rcon("coop_scrthreads 12", timeout=3)))
        c.keep_log(os.path.join(R, "qa_%s_cl.log" % TAG))
        shutil.copyfile(srv.log, os.path.join(R, "qa_%s_srv.log" % TAG))
finally:
    subprocess.run([sys.executable, r"H:\hzm_work\screen_slot.py", "release", "eafull"])
print("grabs", GRABLOG)
print("done")
