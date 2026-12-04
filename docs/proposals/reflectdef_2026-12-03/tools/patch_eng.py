import sys, os
E = sys.argv[1]
def edit(rel, a, b):
    p = os.path.join(E, rel)
    s = open(p, newline="").read(); crlf = "\r\n" in s; s = s.replace("\r\n", "\n")
    assert s.count(a) == 1, (rel, a[:60], s.count(a)); s = s.replace(a, b)
    open(p, "w", newline="").write(s.replace("\n", "\r\n") if crlf else s)
R = "code/renderergl2/tr_hzm_reflect.c"
edit(R, '''  r_hzmReflect        -1 = auto (1). 0 off, 1 probes, 2 probes + the planar view. Level 0 <-> 1/2 needs the next map
                      load (the probes are baked there); 1 <-> 2 is live.''',
'''  r_hzmReflect        -1 = auto (HZM_REFLECT_AUTO, 2 since 2026-12-03). 0 off, 1 probes, 2 probes + the planar view.
                      Level 0 <-> 1/2 needs the next map load (the probes are baked there); 1 <-> 2 is live.''')
edit(R, '''int R_HZM_ReflectLevel( void )
{''', '''// [2026-12-03, user: "It should be on real plus you by default"] what -1 (AUTO, the seeded default) means: 2 = Real + You,
// so every profile still on -1 gets the mirrored pane view. cgame's mirror-only body (cg_modelanim.c) reads the same rule.
#define HZM_REFLECT_AUTO 2

int R_HZM_ReflectLevel( void )
{''')
edit(R, '''	if ( v < 0 ) {
		v = 1;
	}
	return v > 2 ? 2 : v;''', '''	if ( v < 0 ) {
		v = HZM_REFLECT_AUTO;
	}
	return v > 2 ? 2 : v;''')
W = "code/renderergl2/tr_hzm_water.c"
edit(W, '''	// (the old default), 1 = always.
	if ( r_hzmWaterPlanar->integer == 0 ? R_HZM_ReflectLevel() < 2
	     : r_hzmWaterPlanar->integer < 0 ? ( R_HZM_ReflectLevel() < 2
	                                        && ( R_HZM_ReflectLevel() < 1 || (unsigned)( tr.frameCount - s_waterSeenFrame ) > 30u ) )
	     : qfalse ) {''', '''	// (the old default), 1 = always.
	// [2026-12-03] AUTO keeps the "water drawn in the last 30 frames" gate at Real + You too. Real + You is the default
	// now (HZM_REFLECT_AUTO 2), and without the gate every cold-preset map paid a whole second scene every frame with
	// no water on screen; the window panes' own view (tr_hzm_reflect.c) is not affected.
	if ( r_hzmWaterPlanar->integer == 0 ? R_HZM_ReflectLevel() < 2
	     : r_hzmWaterPlanar->integer < 0 ? ( R_HZM_ReflectLevel() < 1 || (unsigned)( tr.frameCount - s_waterSeenFrame ) > 30u )
	     : qfalse ) {''')
C = "code/cgame/cg_modelanim.c"
edit(C, '''    s_coopFpMirrorOnly = (!pOn->integer && pReflect->integer >= 2) ? qtrue : qfalse;''',
'''    // [2026-12-03] -1 (AUTO) is Real + You on gl2 now (tr_hzm_reflect.c HZM_REFLECT_AUTO); gl1 has no mirrored view, so no copy there
    s_coopFpMirrorOnly = (!pOn->integer && (pReflect->integer >= 2 || (pReflect->integer < 0 && CG_HZM_RendererIsGl2()))) ? qtrue : qfalse;''')
print("patched")
