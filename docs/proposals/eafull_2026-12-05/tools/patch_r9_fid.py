"""eafull r9: FIDELITY rows C331 (GIF), C334 (wired), C335 (crouch branch, peek step, seen in game)"""
P = r"H:\hzm_work\eafull\root\docs\proposals\eapolish_2026-11-10\FIDELITY.md"
s = open(P, encoding="utf-8", newline="").read()


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


rep("coop_eaMmgMount 0 = the instant seat. No GIF yet (the harness camera did not reach a gun in r8a) | C |",
    "coop_eaMmgMount 0 = the instant seat. GIFs r9 (eafull/gifs/r9_C331_mmg6_exit_enter.gif, r9_C331_mmg7_exit_enter.gif: "
    "the railgun crews' EXIT then ENTER on the deck, staged by the QA harness (nat8.py QA_MMGCYC: gun disabled, exit, "
    "re-seat, enter, under timescale 0.25), 0 Script Errors) | C |")

a = s.index("| C334 Panzer wheels and treads turning")
b = s.index("\n", a)
s = s[:a] + ("| C334 Panzer wheels and treads turning (eafull r7 plan, WIRED r9 2026-12-06; high: joint table + skin) | C325: the "
             "disc tank's joint table 97d07bbc has 16 road-wheel and 4 sprocket / idler joints the mesh skins its wheels to "
             "(sub-mesh 3: 16 x 49 verts, r 0.20 m; sub-mesh 2: 4 x 57, r 0.38 / 0.29 m) and the tread loops TREAD_LEFTShape / "
             "RIGHTShape (sub-meshes 0 / 1, V round the loop ~1.48 / m; the sheet's scroll scale 1.35); the sheet drives them "
             "(treadWheel / suspensionBone / sourceBone) | our Panzer is retargeted onto the stock PanzerIV skeleton (every hull "
             "vertex on 'tank'), so no wheel could turn and the tread was static | WIRED: converter eaprops._build_panzer puts "
             "each disc wheel joint on its own JT_ROTATION bone under 'tank' (offset = its vertices' centre; no channel = rest), "
             "one one-turn clip per radius ea_wheels_0..2 (33 frames about the axle, length = circumference / 100) in "
             "models/vehicles/PanzerIV_w/ea_<level>_wheels_<n>.skc, inserted after idle in the base tik, and the tread surfaces "
             "a copy of their shader with tcMod scroll 0 (1.35 / m in that clock) (EA_PZWHEELS=0 = the old hull); cgame "
             "CG_EaTankTreads (coop_ea_ maps): the lerped origin's signed distance along the hull's forward axis drives those "
             "clips' times in free top frameInfo slots and the entity shaderTime (renderers scroll on floatTime - shaderTime), "
             "so gear and tread follow the ground covered; coop_eaTreads 0 = off (treads frozen), 2 = QA print. r9k: the "
             "Panzer3 leg drove 3398u, clock and slots advanced with it (EATREADS), 0 Script Errors. [PROV: the sign of the "
             "scroll (bottom run moving back) and the per-radius turn are from the mesh, the sheet's suspension / sourceBone "
             "sag not ported; the road wheels' hubs are near-symmetric, so the GIF (gifs/r9_C334_panzer_wheels_treads.gif) "
             "does not show the turn plainly: needs a close in-game look]. Needs the eafull cgame (an older cgame scrolls the "
             "tread by the clock) | C |") + s[b:]

rep("(anim/idle.scr; coop_eaCoverExitStand 0 = off). [PROV: when the original asks for this exit rather than a run exit is "
    "not decoded: ours = no leg to run]. r8a: no man left cover that way in 150 s (not yet seen in game).",
    "(anim/idle.scr; coop_eaCoverExitStand 0 = off). [PROV: when the original asks for this exit rather than a run exit is "
    "not decoded: ours = no leg to run]. r9: two gaps fixed - idle.scr's CROUCH branch asks too (a man who loses his enemy "
    "in a crouch cover pose idles crouched; the move ends standing, position stand), and a man caught in a side aim / peek "
    "(stepped 25-51u along the cover) passes at 72u; EACVXSNO logs a refusal. Seen r9h (enemy dropped by the harness, "
    "nat8.py QA_CVLOSE): 311 stand_hide -> stand_exit_stand ea_cvd_1_811, GIF gifs/r9_C335_cover_stand_exit.gif, 0 Script "
    "Errors.")
open(P, "w", encoding="utf-8", newline="").write(s)
print("ok")
