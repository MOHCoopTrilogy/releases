"""[flmg99] maps/coop_fl_1_3.scr fl_mgrun13: the man who reaches the point runs the disc gun machine (anim/fl_mg.scr)"""
R = r"H:/hzm_work/wt_flmg99_mod/"


def sub(fn, old, new):
    t = open(R + fn, newline="").read()
    old = old.replace("\n", "\r\n")
    new = new.replace("\n", "\r\n")
    if t.count(old) != 1:
        raise SystemExit("%s: found %d: %r" % (fn, t.count(old), old[:80]))
    open(R + fn, "w", newline="").write(t.replace(old, new))


sub("maps/coop_fl_1_3.scr", """		if( local.g == NULL ){ end }
		local.best targetname ( "fl_mg" + local.k + "_gunner" )
		local.best gun "MG42"
""", """		if( local.g == NULL ){ end }
		//[flmg99 2026-12-03] SoldierA_Roamer's own gun machine (b0 20 / 22 / 25, b1 970-997): the mount clip, the alert
		//idles, the disc's burst / pause counts with the rounds on the fire clip's marks, hits, death on the gun and the
		//leave when the target is more than 30 degrees off the gun (anim/fl_mg.scr, FL FIDELITY AN44). The gun type
		//(GETWAYPOINTINFO(point, 1, 6)): 559 = 1, 560 / 568 = 2 (MMGPoint word 28) when the pak has no fl_mmg_t
		if( ( waitthread anim/fl_mg.scr::ok ) == 1 ){
			local.gt = 2
			if( local.pt[0] > -100 && local.pt[0] < 100 ){ local.gt = 1 }
			local.gt = waitthread anim/fl_mg.scr::gtype local.pt local.gt
			local.y = 0
			if( level.fl_mg_yaw[local.k] != NIL ){ local.y = level.fl_mg_yaw[local.k] }
			local.best targetname ( "fl_mg" + local.k + "_gunner" )
			local.best.fl_covNo = 1		//on his gun
			println( "^~^~^ FLSET fx13 mg " + local.k + " manned by axis " + local.bi + " (disc gun machine, type " + local.gt + ")" )
			local.best waitthread anim/fl_mg.scr::man local.g local.gt local.y
			if( local.best != NULL && ( isalive local.best ) ){
				local.best targetname ( "fl_mg" + local.k + "_left" + local.bi )
				local.best.fl_covNo = 0
				level.fl_axisMg13[local.bi] = 0
				println( "^~^~^ FLSET fx13 mg " + local.k + " axis " + local.bi + " left the gun: the point is free" )
				wait 2
				continue
			}
			if( local.best != NULL ){ local.best targetname ( "fl_mg" + local.k + "_gunner_dead" + local.bi ) }
			println( "^~^~^ FLSET fx13 mg " + local.k + " gunner down: the point is free" )
			continue
		}
		local.best targetname ( "fl_mg" + local.k + "_gunner" )
		local.best gun "MG42"
""")
print("ok")
