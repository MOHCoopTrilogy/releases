"""eafull r8: FIDELITY - C330 (a) and C331 updated in place (user via coordinator 2026-12-06: the faithful options),
C335 (cover stand exit) added after C334."""
p = r"H:\hzm_work\eafull\root\docs\proposals\eapolish_2026-11-10\FIDELITY.md"
s = open(p, encoding="utf-8", newline="").read()
NL = "\r\n" if "\r\n" in s else "\n"


def rep(a, b):
    global s
    if s.count(a) != 1:
        raise SystemExit("nomatch %d %s" % (s.count(a), a[:60]))
    s = s.replace(a, b)


rep("DEVIATIONS [PROV]: "
    "(a) OW_ENTER is picked because our men are placed standing on the point (the original picks by the pose he arrives "
    "in; its bridge starts turned ~115 deg off the hide, so a placed man swings into it); (b)",
    "[r8: (a) the entry is picked by the pose he arrives in, as the original (ea_rig_in: crouched -> ENTER, else "
    "OW_ENTER; a placed man stands, so he takes the bridge and its ~115 deg swing into the hide - faithful; user via "
    "coordinator 2026-12-06)] DEVIATIONS [PROV]: (b)")
rep("Not wired here: MMG enter / exit (C331), cover CROUCH entry / exit and COVER_STAND_EXIT_STAND "
    "(decoded, no caller in ea_cover.scr yet) | M |",
    "MMG enter / exit wired in r8 (C331), COVER_STAND_EXIT_STAND in r8 (C335); cover CROUCH entry / exit not wired "
    "(C335) | M |")
rep("LABELS FIXED (eaanimconv MMG_ONE; ea_mmg_enter / exit and ea_mmgp_* now the "
    "graph's own) and in level.ea_rigIo['ea_mmg|enter / exit']. NOT PLAYED: the map seats the gunner on the gun at once "
    "and hands him to the engine's turret think in the same frame - playing the 0.7 s mount needs his AI held for it "
    "(decision for the user: wire the mount / dismount, or leave the instant seat) | D |",
    "LABELS FIXED (eaanimconv MMG_ONE; ea_mmg_enter / exit and ea_mmgp_* now the "
    "graph's own) and in level.ea_rigIo['ea_mmg|enter / exit']. PLAYED (r8, user via coordinator 2026-12-06: the "
    "faithful mount): maps/coop_ea_1_11.scr ea_mmg_io plays the crew's ENTER on the seat (the clip is in the gun's frame: "
    "he steps the 0.58 m in) with his AI held (disable_ai) before the gun is handed to him (mg42_active), and EXIT when "
    "his gun is vanished (origin put at the clip's end, ~32u back), then plain combat (ea_mmg_off). r8a: three railgun / "
    "nest crews mounted through it (0.70 s), 0 Script Errors. [PROV: the original's other dismount causes (gun Disable, "
    "the crew called off) not decoded: only Vanish plays it; a gunner killed on the gun keeps his death clips (C135)]. "
    "coop_eaMmgMount 0 = the instant seat. No GIF yet (the harness camera did not reach a gun in r8a) | C |")
row = ("| C335 Cover rig stand exit and crouch entry / exit (eafull r8 2026-12-06; high: graph table; PROV: when) | "
       "CoverPoint rig 4cc9a9c1 exit COVER_STAND_EXIT_STAND (27bb84c5) = the cover graph 6c9b378b core pose 811, reached "
       "from every held pose by <pose>_TO_cover_stand_exit_stand (16 moves; the pose is named 'stand_exit_stand' off "
       "the table: its first transition is cover_stand_enter_stand_TO_stand_exit_stand); entry / exit CROUCH (5114d806 "
       "/ 86e899a4) | a man who left his cover spot without running blended out of the hide / aim into his stand | "
       "WIRED: converter _cvd_want writes the 11 moves from our held poses (ea_cvd_<pose>_811, level.ea_cvd['<pose>|"
       "stand_exit_stand']; EA_CVDXS=0 = none); anim/ea_cover.scr::exitstand plays the one from the pose he holds when "
       "his think comes back to the plain stand idle within 4 s of his last cover move and within 24u of the spot "
       "(anim/idle.scr; coop_eaCoverExitStand 0 = off). [PROV: when the original asks for this exit rather than a run "
       "exit is not decoded: ours = no leg to run]. r8a: no man left cover that way in 150 s (not yet seen in game). "
       "NOT WIRED: CROUCH entry / exit - our cover path never has a man arrive or leave crouch-walking | M |")
lines = s.split(NL)
for i, l in enumerate(lines):
    if l.startswith("| C334 "):
        lines[i + 1:i + 1] = [row]
        break
else:
    raise SystemExit("no C334")
open(p, "w", encoding="utf-8", newline="").write(NL.join(lines))
print("ok")
