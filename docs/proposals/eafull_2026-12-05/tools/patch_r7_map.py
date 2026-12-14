"""eafull r7 map patch (EA FIDELITY C330): ICS scenes enter through the rig's entry state and leave through its exit state."""
P = r"H:\hzm_work\eafull\mod\maps\coop_ea_1_11.scr"
s = open(P, encoding="latin-1", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(a, b, n=1):
    global s
    a2, b2 = a.replace("\n", nl), b.replace("\n", nl)
    if s.count(a2) != n:
        raise SystemExit("count %d != %d: %s" % (s.count(a2), n, a[:100]))
    s = s.replace(a2, b2)


HELP = r'''//[eafull r7 2026-12-06] (EA FIDELITY C330) the rig entry / exit definitions (LEVEL_A.STR RuntimeRigEntryDefinitionType /
//RuntimeRigExitDefinitionType: a state name of the rig's graph each; converter eaanimconv RIG_IO_OUT ->
//level.ea_rigIo["<rig alias>|<state>"] = n clips, "#k" alias, "T#k" seconds, "F#k" / "L#k" the pelvis travel): the
//original's character enters a rig through its entry state and leaves it through its exit state. A single-frame pose
//(T < 0.05) is held 0.1 s with no blend (C316's rule); a clip plays its length, then he is moved by its travel (the clips
//move the body, not the origin). coop_eaRigIo 0 = off. Returns the number of clips played
ea_rig_play local.key:{
	local.n = 0
	if( getcvar "coop_eaRigIo" == "0" || level.ea_rigIo == NIL ){ end 0 }
	local.c = level.ea_rigIo[local.key]
	if( local.c == NIL ){ end 0 }
	for( local.i = 1; local.i <= local.c; local.i++ ){
		if( self == NULL ){ end local.n }
		if( !( isalive self ) ){ end local.n }
		local.a = level.ea_rigIo[( local.key + "#" + local.i )]
		local.t = level.ea_rigIo[( local.key + "T#" + local.i )]
		println( "^~^~^ EARIGIO " + self.entnum + " " + local.key + " " + local.a + " " + local.t + " s at " + self.origin + " t " + level.time )
		if( local.t < 0.05 ){
			self.blendtime = 0
			self anim local.a
			wait 0.1
		}else{
			self anim local.a
			wait local.t
			if( self == NULL ){ end local.n }
			local.y = self.angles[1]
			local.f = level.ea_rigIo[( local.key + "F#" + local.i )]
			local.l = level.ea_rigIo[( local.key + "L#" + local.i )]
			local.mv = ( ( angles_toforward ( 0 local.y 0 ) ) * local.f ) + ( ( angles_toforward ( 0 ( local.y + 90 ) 0 ) ) * local.l )
			self.origin = self.origin + local.mv
		}
		local.n++
	}
}end local.n

//the entry: OW_ENTER where the rig has one (HideJumpOver01-03, HidingInCover01 / 2: the stand-alert bridge down into the
//hide, then ENTER's hide pose - the entry whose first pose fits a man who arrives standing, as ours do), else ENTER. Not
//when the rig's action list already opens on it (KickOpenGate, JumpIntoChurch01 / 02: their ACT lists start on ENTER)
ea_rig_in local.ics:{
	if( getcvar "coop_eaRigIo" == "0" || level.ea_rigIo == NIL ){ end 0 }
	local.key = local.ics + "|ow_enter"
	if( level.ea_rigIo[local.key] == NIL ){ local.key = local.ics + "|enter" }
	if( level.ea_rigIo[local.key] == NIL ){ end 0 }
	if( level.ea_icsActN != NIL && level.ea_icsActN[local.ics] != NIL ){
		local.last = level.ea_rigIo[( local.key + "#" + level.ea_rigIo[local.key] )]
		local.first = local.ics + level.ea_icsActS[( local.ics + "#1" )]
		if( local.first == local.last ){ end 0 }
	}
	local.r = waitthread ea_rig_play local.key
}end local.r

//the exit: EXIT, unless the action list he just played ended on it
ea_rig_out local.ics local.played:{
	if( getcvar "coop_eaRigIo" == "0" || level.ea_rigIo == NIL ){ end 0 }
	local.key = local.ics + "|exit"
	if( level.ea_rigIo[local.key] == NIL ){ end 0 }
	if( local.played == 1 && level.ea_icsActN != NIL && level.ea_icsActN[local.ics] != NIL ){
		local.last = level.ea_rigIo[( local.key + "#" + level.ea_rigIo[local.key] )]
		local.lk = local.ics + "#" + level.ea_icsActN[local.ics]
		local.lact = local.ics + level.ea_icsActS[local.lk]
		if( local.lact == local.last ){ end 0 }
	}
	local.r = waitthread ea_rig_play local.key
}end local.r

ea_ics_loop local.ics local.k:{'''
rep("ea_ics_loop local.ics local.k:{", HELP)

# entry in ea_ics_loop
rep('''	//[eafull r3] the rig's ENTER pose first (EA FIDELITY C316)
	waitthread ea_ics_pose local.ics "enter"''',
'''	//[eafull r3] the rig's ENTER pose first (EA FIDELITY C316); [eafull r7] the rig's entry state (C330) where decoded
	self.flags["ea_icsRig"] = local.ics
	local.inP = waitthread ea_rig_in local.ics
	if( local.inP == 0 ){ waitthread ea_ics_pose local.ics "enter" }''')
# exit at the end of an action list with no hold
rep('''	if( local.n > 0 && ( level.ea_icsHold == NIL || level.ea_icsHold[local.ics] == NIL ) ){
		//done: back to his AI on the floor where the clip left him (the pose still holds him until his squad's order)
		self.flags["ea_icsOn"] = 0''',
'''	if( local.n > 0 && ( level.ea_icsHold == NIL || level.ea_icsHold[local.ics] == NIL ) ){
		//[eafull r7] (C330) the rig's exit state when the action list did not end on it (HideJumpOver03)
		waitthread ea_rig_out local.ics 1
		if( self == NULL ){ end }
		if( !( isalive self ) ){ end }
		//done: back to his AI on the floor where the clip left him (the pose still holds him until his squad's order)
		self.flags["ea_icsOn"] = 0''')
# exit on release from a held rig
rep('''	if( self.flags["ea_icsOn"] == 1 ){
		self.flags["ea_icsOn"] = 0
		if( isalive self ){
			//[dbfix] never back to physics inside the bench or cot he sat on: out to the nearest free floor first''',
'''	if( self.flags["ea_icsOn"] == 1 ){
		//[eafull r7] (EA FIDELITY C330) he leaves the rig through its exit state
		if( isalive self && self.flags["ea_icsRig"] != NIL ){ waitthread ea_rig_out self.flags["ea_icsRig"] 0 }
		if( self == NULL ){ end }
		self.flags["ea_icsOn"] = 0
		if( isalive self ){
			//[dbfix] never back to physics inside the bench or cot he sat on: out to the nearest free floor first''')
# scripted scenes: entry and exit
rep('''		//[eafull r3] the rig's ENTER pose first (EA FIDELITY C316), then the scene clip blends out of it
		local.e waitthread ea_ics_pose local.ics "enter"''',
'''		//[eafull r3] the rig's ENTER pose first (EA FIDELITY C316), then the scene clip blends out of it; [eafull r7] the rig's
		//entry state (C330) where decoded
		local.e.flags["ea_icsRig"] = local.ics
		local.inP = local.e waitthread ea_rig_in local.ics
		if( local.inP == 0 ){ local.e waitthread ea_ics_pose local.ics "enter" }''')
rep('''	if( local.e != NULL && local.e.flags["ea_icsOn"] == 1 ){
		local.e.flags["ea_icsOn"] = 0
		if( local.e.flags["ea_icsTurn"] != NIL ){''',
'''	if( local.e != NULL && local.e.flags["ea_icsOn"] == 1 ){
		//[eafull r7] (EA FIDELITY C330) the scene's rig is left through its exit state
		if( isalive local.e && local.e.flags["ea_icsRig"] != NIL ){ local.e waitthread ea_rig_out local.e.flags["ea_icsRig"] 0 }
		if( local.e == NULL ){ end }
		local.e.flags["ea_icsOn"] = 0
		if( local.e.flags["ea_icsTurn"] != NIL ){''')
open(P, "w", encoding="latin-1", newline="").write(s)
print("ok")
