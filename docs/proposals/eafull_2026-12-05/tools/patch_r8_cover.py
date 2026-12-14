"""eafull r8: C335 cover COVER_STAND_EXIT_STAND (converter cvd pair + ea_cover.scr exitstand + idle.scr call)."""
def patch(p, pairs, enc="utf-8"):
    s = open(p, encoding=enc, newline="").read()
    NL = "\r\n" if "\r\n" in s else "\n"
    for a, b in pairs:
        a = a.replace("\n", NL); b = b.replace("\n", NL)
        if s.count(a) != 1:
            raise SystemExit("nomatch %s %d %s" % (p, s.count(a), a[:60]))
        s = s.replace(a, b)
    open(p, "w", encoding=enc, newline="").write(s)


patch(r"H:\hzm_work\eafull\root\docs\tools\ea\eaanimconv.py", [(
    '''    if a == "crouch_aim_over" and b in ("crouch_aim_left", "crouch_aim_right") and os.environ.get("EA_CVD101", "1") == "1":
        return True
''', '''    if a == "crouch_aim_over" and b in ("crouch_aim_left", "crouch_aim_right") and os.environ.get("EA_CVD101", "1") == "1":
        return True
    # [eafull r8 2026-12-06] (EA FIDELITY C335) the cover rig's exit COVER_STAND_EXIT_STAND (RuntimeRigExitDefinitionType
    # 27bb84c5): from the pose he holds straight up into the stand alert, for a man who leaves the spot without a run
    # (anim/ea_cover.scr::exitstand). EA_CVDXS=0 = not written
    if a in CVD_HOLD and b == "cover_stand_exit_stand" and os.environ.get("EA_CVDXS", "1") == "1":
        return True
''')])

patch(r"H:\hzm_work\eafull\mod\anim\ea_cover.scr", [(
    '''// a low-cover man with no line over the top: "left" / "right" when''',
    '''// [eafull r8 2026-12-06] (EA FIDELITY C335) the cover rig's other exit, COVER_STAND_EXIT_STAND (RuntimeRigExitDefinition
// 27bb84c5; the run exits are exitclip's): a man who leaves the spot he held WITHOUT a run - his think back on the plain
// stand idle within 4 s of his last cover move, still within 24u of the spot - goes up out of the pose he held through
// the graph's own move <pose>_TO_cover_stand_exit_stand (converter cvd pair). [PROV: when the original asks for this exit
// (vs a run exit) is not decoded: ours = no leg to run]. coop_eaCoverExitStand 0 = off
exitstand:{
	if( getcvar "coop_eaCoverExitStand" == "0" ){ end 0 }
	if( self.flags["ea_cvg"] == NIL || self.flags["ea_cvPose"] == NIL || self.flags["ea_cvPos"] == NIL ){ end 0 }
	if( self.flags["ea_cvT"] == NIL ){ end 0 }
	if( level.time - self.flags["ea_cvT"] > 4 ){ end 0 }
	local.dd = self.origin - self.flags["ea_cvPos"]
	local.dd[2] = 0
	if( ( vector_length local.dd ) > 24 ){ end 0 }
	local.p = self.flags["ea_cvrP"]
	if( local.p == NIL || self.flags["ea_cvrT"] == NIL ){ local.p = self.flags["ea_cvPose"] + "_hide" }
	else if( level.time - self.flags["ea_cvrT"] > 4 ){ local.p = self.flags["ea_cvPose"] + "_hide" }
	local.d = waitthread cvd local.p "cover_stand_exit_stand"
	if( local.d == NIL ){ end 0 }
	self.flags["ea_cvPos"] = NIL
	println( "^~^~^ EACVXS " + self.entnum + " " + local.p + " -> cover_stand_exit_stand " + local.d + " at " + self.origin + " t " + level.time )
	self.blendtime = 0
	self setmotionanim local.d
	self waittill flaggedanimdone
	if( !self ){ end 0 }
}end 1

// a low-cover man with no line over the top: "left" / "right" when''')], enc="latin-1")

patch(r"H:\hzm_work\eafull\mod\anim\idle.scr", [(
    '''				if (self.ea_cve != NIL)
					waitthread anim/ea_cover.scr::enterplay
''', '''				if (self.ea_cve != NIL)
					waitthread anim/ea_cover.scr::enterplay
				//[eafull r8 2026-12-06] a Dying Breath disc soldier who left his cover spot without a run: the cover rig's
				//stand exit (anim/ea_cover.scr::exitstand, EA FIDELITY C335)
				else if (self.flags["ea_cvg"] != NIL && self.flags["ea_cvPos"] != NIL)
					waitthread anim/ea_cover.scr::exitstand
''')], enc="latin-1")
print("ok")
