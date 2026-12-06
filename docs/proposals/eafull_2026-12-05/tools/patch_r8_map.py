"""eafull r8 map patch: C330a entry by arrival pose; C331 MMG mount / dismount."""
p = r"H:\hzm_work\eafull\mod\maps\coop_ea_1_11.scr"
s = open(p, encoding="latin-1", newline="").read()
NL = "\r\n" if "\r\n" in s else "\n"


def rep(a, b):
    global s
    a = a.replace("\n", NL)
    b = b.replace("\n", NL)
    if s.count(a) != 1:
        raise SystemExit("nomatch %d %s" % (s.count(a), a[:70]))
    s = s.replace(a, b)


rep('''	local.key = local.ics + "|ow_enter"
	if( level.ea_rigIo[local.key] == NIL ){ local.key = local.ics + "|enter" }''',
    '''	local.key = local.ics + "|ow_enter"
	//[eafull r8] (C330a) picked by the pose he arrives in, as the original: OW_ENTER (the stand-alert bridge) for a man
	//standing, ENTER (the hide pose itself) for one already crouched
	if( self.position == "crouch" || self.position == "crouchwalk" ){ local.key = local.ics + "|enter" }
	if( level.ea_rigIo[local.key] == NIL ){ local.key = local.ics + "|enter" }''')

rep('''				if( local.g.ea_spotOk == 1 ){
					local.g.ea_seat = waitthread ea_mg_seat local.g.origin level.ea_mg_yaw[local.k] local.g.ea_spot[2]
					if( local.e.flags["ea_mmg"] == 1 && ( level.ea_mmgSeatBack != 62.4 || local.g.ea_pole == 1 ) ){ local.g.ea_seat = waitthread ea_mmg_seat local.g level.ea_mg_yaw[local.k] }
					local.e.origin = local.g.ea_seat
					local.e.angles = ( 0 level.ea_mg_yaw[local.k] 0 )
				}
''', '''				if( local.g.ea_spotOk == 1 ){
					local.g.ea_seat = waitthread ea_mg_seat local.g.origin level.ea_mg_yaw[local.k] local.g.ea_spot[2]
					if( local.e.flags["ea_mmg"] == 1 && ( level.ea_mmgSeatBack != 62.4 || local.g.ea_pole == 1 ) ){ local.g.ea_seat = waitthread ea_mmg_seat local.g level.ea_mg_yaw[local.k] }
					local.e.origin = local.g.ea_seat
					local.e.angles = ( 0 level.ea_mg_yaw[local.k] 0 )
				}
				//[eafull r8] (EA FIDELITY C331) the disc crew's mount clip on the seat before the gun is his
				if( ( local.e waitthread ea_mmg_io "enter" ) == 1 ){
					if( local.e == NULL || !( isalive local.e ) ){ continue }
					local.e exec global/enable_ai.scr
				}
''')

rep('''				if( local.gn != NIL && local.gn != NULL && isalive local.gn ){
					local.gn type_idle idle
					local.gn type_attack cover
					local.gn exec global/enable_ai.scr
				}''', '''				if( local.gn != NIL && local.gn != NULL && isalive local.gn ){
					//[eafull r8] (C331) a disc crew climbs off through his EXIT clip first
					local.gn thread ea_mmg_off
				}''')

rep('''//[eaprops] a pole-mount gun whose gunner is not a disc crew''', '''//[eafull r8 2026-12-06] (EA FIDELITY C331) the disc gunner's mount / dismount: MMG.aso / MMGTower.aso ENTER 647c2159 /
//EXIT 58f52873, the two states the MMG rig's entry / exit definitions name. The clips are in the gun's frame like the idle
//grid (he stands on the seat: ENTER starts 0.58 m back and steps onto the grip, EXIT ends ~32u back, where his origin is
//put after it). His AI held for the clip. local.kind "enter" / "exit"; 1 = played. coop_eaMmgMount 0 = the instant seat
ea_mmg_io local.kind:{
	if( getcvar "coop_eaMmgMount" == "0" || level.ea_rigIo == NIL ){ end 0 }
	if( self == NULL ){ end 0 }
	if( !( isalive self ) ){ end 0 }
	if( self.flags["ea_mmg"] != 1 || self.flags["ea_mmgPre"] == NIL ){ end 0 }
	local.key = "ea_mmg|" + local.kind
	if( level.ea_rigIo[local.key] == NIL ){ end 0 }
	local.t = level.ea_rigIo[( local.key + "T#1" )]
	local.a = self.flags["ea_mmgPre"] + local.kind
	self exec global/disable_ai.scr
	println( "^~^~^ EARIGIO " + self.entnum + " " + local.key + " " + local.a + " " + local.t + " s at " + self.origin + " t " + level.time )
	self anim local.a
	wait local.t
	if( self == NULL ){ end 0 }
	if( local.kind == "exit" && ( isalive self ) ){
		local.f = level.ea_rigIo[( local.key + "F#1" )]
		local.l = level.ea_rigIo[( local.key + "L#1" )]
		local.y = self.angles[1]
		self.origin = self.origin + ( ( angles_toforward ( 0 local.y 0 ) ) * local.f ) + ( ( angles_toforward ( 0 ( local.y + 90 ) 0 ) ) * local.l )
	}
}end 1

//[eafull r8] (C331) a gunner whose gun is taken away: his EXIT clip, then plain combat (mg42_gunner_death's spotter recipe)
ea_mmg_off:{
	waitthread ea_mmg_io "exit"
	if( self == NULL ){ end }
	if( !( isalive self ) ){ end }
	self type_idle idle
	self type_attack cover
	self exec global/enable_ai.scr
}end

//[eaprops] a pole-mount gun whose gunner is not a disc crew''')
open(p, "w", encoding="latin-1", newline="").write(s)
print("ok")
