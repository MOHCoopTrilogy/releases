"""eafull r9: nat8.py from nat7.py - route 6 (the railgun guns 6 / 7), QA_MMGCYC=k@t (gun k's crew: EXIT then ENTER under
timescale 0.3, the camera beside him), QA_CVLOSE=1 (a German who just made a cover move loses his enemy: enableEnemy 0,
so his think drops to idle and anim/idle.scr can play the C335 stand exit), EAQFOCUS events steer the camera / bursts."""
s = open("nat7.py", encoding="utf-8").read()


def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)


rep('''    5: (["JA_NPCSpawnPoint_Allies_SQ01_01",''', '''    # [eafull r9] the railgun (guns 6 / 7 on its deck, crews MMG_Railgun1 / 2), the village west squads for a fight
    6: (["JA_NPCSpawnPoint_Village_SQ01_01", "JA_NPCSpawnPoint_SQ01_Village_01", "JA_NPCSpawnPoint_Village_SQ02_01",
         "JA_NPCSpawnPoint_Take_Cover_Mid1_01"], [(-700, -2300), (-700, -2500), (-650, -2650), (-650, -2400)]),
    5: (["JA_NPCSpawnPoint_Allies_SQ01_01",''')
rep("ZH = {1: -505, 2: -515, 3: -490, 4: -520, 5: -480}[ROUTE]", "ZH = {1: -505, 2: -515, 3: -490, 4: -520, 5: -480, 6: -380}[ROUTE]")
rep('''	if( getcvar "qa_hits" != "" && getcvar "qa_hits" != "0" ){ thread qa_hits }''',
    r"""	if( getcvar "qa_hits" != "" && getcvar "qa_hits" != "0" ){ thread qa_hits }
''' + "".join("\tthread qa_mmgcyc %s %s\n" % tuple(x.split("@")) for x in os.environ.get("QA_MMGCYC", "").split() if "@" in x) + ("\tthread qa_cvlose\n" if os.environ.get("QA_CVLOSE") == "1" else "") + ("\tthread qa_pzcam\n" if os.environ.get("QA_PZCAM") == "1" else "") + r'''""")
rep('''qa_hits:{''', r'''qa_pzcam:{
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

qa_hits:{''')
rep("|EAICSPOSE|EARIGIO) (\\d+) ([^\\n]*)\")", "|EAICSPOSE|EARIGIO|EAQFOCUS|EACVXS) (\\d+) ([^\\n]*)\")")
# the camera follows a focus line at once (no burst wait): EAQFOCUS sets the focus even mid-burst
rep('''            if SHOTS and evs and pl and time.time() > burst_until:''',
    '''            for kind, ent in evs:
                if kind == "EAQFOCUS":
                    focus = ent
                    last_face = 0
                    if SHOTS and time.time() > burst_until:
                        burst_until = time.time() + float(os.environ.get("QA_BURST", "2.5"))
                        nb += 1
                        print("burst", nb, kind, focus, "(focus)", flush=True)
            if SHOTS and evs and pl and time.time() > burst_until:''')
# a burst may start on a focus line even when the man is not yet in pos (gunners log EAQPOS too)
rep('''R = r"H:\\hzm_work\\eafull\\run_nat"''', '''R = os.environ.get("QA_RUNDIR", r"H:\\hzm_work\\eafull\\run_nat")''')
# QA_NOSPAWN=1: no extra squads, no refill (the gun crews alone; nothing throws at the camera)
rep("""		waitthread qa_spawnpt level.qa_gn[local.k] 3 NIL
	}""", """		if( getcvar "qa_nospawn" != "1" ){ waitthread qa_spawnpt level.qa_gn[local.k] 3 NIL }
	}""")
rep("""	waitthread qa_spawnpt "JA_NPCSpawnPoint_Allies_SQ01_01" 3 ( local.p0 + ( -96 0 0 ) )
	waitthread qa_spawnpt "JA_NPCSpawnPoint_Allies_SQ02_01" 3 ( local.p0 + ( -96 -160 0 ) )""", """	if( getcvar "qa_nospawn" != "1" ){
		waitthread qa_spawnpt "JA_NPCSpawnPoint_Allies_SQ01_01" 3 ( local.p0 + ( -96 0 0 ) )
		waitthread qa_spawnpt "JA_NPCSpawnPoint_Allies_SQ02_01" 3 ( local.p0 + ( -96 -160 0 ) )
	}""")
rep("""	thread qa_refill
""", """	if( getcvar "qa_nospawn" != "1" ){ thread qa_refill }
""")
open("nat8.py", "w", encoding="utf-8").write(s)
print("ok")
