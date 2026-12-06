P = r"H:\hzm_work\eafull\mod\maps\coop_ea_1_11.scr"
s = open(P, encoding="latin-1", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(a, b, n=1):
    global s
    a2, b2 = a.replace("\n", nl), b.replace("\n", nl)
    if s.count(a2) != n:
        raise SystemExit("count %d != %d: %s" % (s.count(a2), n, a[:100]))
    s = s.replace(a2, b2)


rep('''//level.ea_rigIo["<rig alias>|<state>"] = n clips, "#k" alias, "T#k" seconds, "F#k" / "L#k" the pelvis travel): the
//original's character enters a rig through its entry state and leaves it through its exit state. A single-frame pose
//(T < 0.05) is held 0.1 s with no blend (C316's rule); a clip plays its length, then he is moved by its travel (the clips
//move the body, not the origin). coop_eaRigIo 0 = off. Returns the number of clips played
ea_rig_play local.key:{''',
'''//level.ea_rigIo["<rig alias>|<state>"] = n clips, "#k" alias, "T#k" seconds, "F#k" / "L#k" the pelvis travel over the
//clip, "EF#k" / "EL#k" where the pelvis ends against the rig point): the original's character enters a rig through its
//entry state and leaves it through its exit state. A single-frame pose (T < 0.05) is held 0.1 s with no blend (C316's
//rule). The clips stand in the rig's own frame (the converter roots them on the rig point, not per clip), so the origin
//stays on the point while they play; local.mv: 0 = no move (entries: they end where the scene clips start), 1 = after
//the last clip onto where its pelvis ends against the point (an exit from a man held on the point), 2 = by each clip's
//travel (an exit after an action list that already moved him that way). coop_eaRigIo 0 = off. Returns clips played
ea_rig_play local.key local.mv:{''')
rep('''		}else{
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
}end local.n''',
'''		}else{
			self anim local.a
			wait local.t
			if( self == NULL ){ end local.n }
		}
		local.f = NIL
		if( local.mv == 2 ){
			local.f = level.ea_rigIo[( local.key + "F#" + local.i )]
			local.l = level.ea_rigIo[( local.key + "L#" + local.i )]
		}else if( local.mv == 1 && local.i == local.c ){
			local.f = level.ea_rigIo[( local.key + "EF#" + local.i )]
			local.l = level.ea_rigIo[( local.key + "EL#" + local.i )]
		}
		if( local.f != NIL && local.l != NIL ){
			local.y = self.angles[1]
			local.d = ( ( angles_toforward ( 0 local.y 0 ) ) * local.f ) + ( ( angles_toforward ( 0 ( local.y + 90 ) 0 ) ) * local.l )
			self.origin = self.origin + local.d
		}
		local.n++
	}
}end local.n''')
rep('''	local.r = waitthread ea_rig_play local.key
}end local.r

//the exit: EXIT, unless the action list he just played ended on it''',
'''	local.r = waitthread ea_rig_play local.key 0
}end local.r

//the exit: EXIT, unless the action list he just played ended on it''')
rep('''		if( local.lact == local.last ){ end 0 }
	}
	local.r = waitthread ea_rig_play local.key
}end local.r''',
'''		if( local.lact == local.last ){ end 0 }
	}
	local.m = 1
	if( local.played == 1 ){ local.m = 2 }
	local.r = waitthread ea_rig_play local.key local.m
}end local.r''')
open(P, "w", encoding="latin-1", newline="").write(s)
print("ok")
