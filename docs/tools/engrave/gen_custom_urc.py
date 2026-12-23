"""gen_custom_urc.py - ui/coop_custom.urc: the ENGRAVING tab of the Bench's looks screen (engrave PLAN 2026-11-09; the Bench 2026-12-23).

Opened with `hzmcust open; pushmenu coop_custom` (ui/bench/engrave.cfg). It edits the gun on the looks screen (coop_loPrev). Every control is
the client command `hzmcust` (client/cl_engrave.cpp); the command publishes the bench's state as display cvars (cl_cust*Txt, cl_custItem<n>,
cl_custState) and the unsaved choices as cl_custEdit, which the preview here and the gun in hand both draw. Leaving keeps the work
(`hzmcust done` = save + popmenu 0), also with ESC.
Two sets of words: cl_engraveText for every gun, cl_custWords for this one (empty = it uses the words for every gun).

Called from gen_loadout.py (gen_bench.build); on its own:
    HZM_MOD=<mod checkout> python docs/tools/engrave/gen_custom_urc.py [--check]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
FIT_ASPECT = "1.7778"            # the hero transforms (coop_loXfmHero) were measured at 16:9 in a box of 332 x 128; the preview keeps that shape


def build():
    import gen_armory_urc as gau
    import gen_bench_urc as gu
    if gu.BASE is None:
        gu.BASE = gau.read_base()[1]
    s = gu.Scr("coop_custom", "hzmcust done", "engraving and emblems (docs/tools/engrave/gen_custom_urc.py)")
    INK, INK2, SUB, YEL = gu.INK, gu.INK2, gu.SUB, gu.YELLOW
    s.btn(20, 17, 80, 28, "< Back", "hzmcust done", sound=gu.BACK, name="back")
    s.t(112, 17, 180, link="coop_bnNm", big=True)
    s.t(112, 36, 320, "Click the gun to place it. Drag to turn the gun.", col=SUB, name="pvHint", en="cl_custHasGun")
    # why a click was refused ("NOT ON THE SCOPE", "NO ROOM THERE"): four seconds
    s.t(300, 20, 320, link="cl_custPickNote", col=YEL, align="right", name="pvNote")
    s.pic("lookSh", 100, 190, 440, 34, "textures/mohmenu/bench/shadow.tga")
    s.new("Label", "pvGun", (73, 50, 494, 190), link="cl_custModel", enable="cl_custHasGun", order=20,
          extra=[("modelxformcvar", '"cl_custXfm"'), ("rendermodel", "1"), ("rendermodelfit", "1"), ("modelfitaspect", FIT_ASPECT), ("modeloffset", '"0 0 0"'),
                 ("modelrotateoffset", '"0 0 0"'), ("modelangles", '"0 90 180"'), ("modelscale", "1.00"), ("modelanim", "idle"), ("modelspincvar", '"cl_custSpin"'),
                 ("modeltiltcvar", '"cl_custTilt"'),                      # the drag tilts too (+-60, engine-clamped)
                 ("modelclickcommand", '"hzmcust click"')])               # a click that is not a drag puts the selected piece there
    s.t(120, 130, 400, "This gun has no place for engraving yet.", col=SUB, align="center", en="cl_custNoGun", name="pvNone")
    s.btn(20, 240, 88, 27, "Versions", "hzmcust done ; exec ui/bench/lk0.cfg", name="ltab0")
    s.btn(114, 240, 88, 27, "Finish", "hzmcust done ; exec ui/bench/lk1.cfg", name="ltab1")
    s.btn(208, 240, 88, 27, "Engraving", "set coop_loNop 0", "tabon", name="ltabon2")
    s.btn(436, 240, 88, 27, "Zoom", "hzmcust zoom", name="zoom")
    s.btn(532, 240, 88, 27, "Turn over", "hzmcust turn", name="turn")

    # ---------------------------------------------------------------- left: the words
    s.art("paper", 14, 268, 300, 164)
    s.t(26, 275, 100, "Your words", col=INK, big=True)
    s.t(124, 279, 180, "Up to 20 letters, cut into the metal", col=INK2, align="right")
    # the menu opens with the keyboard in this gun's field (showcommand runs when the menu shows)
    s.new("Label", "focusGunWords", (0, 0, 1, 1), title="", extra=[("showcommand", '"hzmcust focus"')])

    def field(name, y, link, font):
        s.new("Field", name, (26, y, 276, 21), fg=INK, bg=(1.0, 0.98, 0.94), title="", font=font, align="left", link=link, sound=gu.CLICK, border="INDENT_BORDER",
              extra=[("SetMaxChars", "20")])

    s.t(26, 295, 120, "Only on this gun", col=INK)
    field("gunWordsField", 308, "cl_custWords", "facfont-20")
    s.t(26, 335, 120, "On every gun", col=INK)
    field("defWordsField", 348, "cl_engraveText", "facfont-20")
    s.btn(166, 330, 136, 17, "Use the ones below", "hzmcust words default", name="wordsDefault")
    s.btn(26, 375, 130, 20, "Show or hide words", "hzmcust item 0;hzmcust text", name="textToggle")
    s.t(164, 379, 142, link="cl_custWordsTxt", col=INK2, en="cl_custOwnWords", name="wordsState")
    s.t(164, 379, 142, link="cl_custWordsTxt", col=INK2, en="cl_custOwnWordsNot", name="wordsStateD")
    s.btn(26, 399, 130, 20, "Finish emblem on / off", "hzmcust finish", name="finToggle")
    s.t(164, 403, 142, link="cl_custFinTxt", col=INK2, name="finState")

    # ---------------------------------------------------------------- right: what to place, where, how
    s.art("paper", 326, 268, 300, 164)
    s.t(338, 275, 80, "Emblems", col=INK, big=True)
    s.t(408, 279, 208, "Two per gun: badges, medals, trench art", col=INK2, align="right")
    for i, lab in enumerate(("Words", "Emblem 1", "Emblem 2")):
        x = 338 + i * 94
        s.btn(x, 294, 88, 21, lab, "hzmcust item %d" % i, name="tab%d" % i)
        s.btn(x, 294, 88, 21, lab, "hzmcust item %d" % i, "tabon", en="cl_custItem%d" % i, name="tabOn%d" % i)

    def step(name, y, cap, link, cmd, en=None):
        s.t(338, y + 3, 50, cap, col=INK, en=en, name=name + "Cap")
        s.btn(392, y, 22, 18, "<", "hzmcust %s -1" % cmd, en=en, name=name + "M")
        s.t(418, y + 3, 172, link=link, col=INK, align="center", en=en, name=name + "V")
        s.btn(594, y, 22, 18, ">", "hzmcust %s 1" % cmd, en=en, name=name + "P")

    s.t(338, 321, 50, "Words", col=INK, en="cl_custItem0")
    s.t(392, 321, 224, link="cl_custEmbTxt", col=INK2, en="cl_custItem0", name="textState")
    for i in (1, 2):
        step("emb%d" % i, 318, "Emblem", "cl_custEmbTxt", "emblem", "cl_custItem%d" % i)
    step("spot", 338, "Place", "cl_custSpotTxt", "spot")
    s.t(338, 362, 50, "Move", col=INK)
    # a step of a quarter unit, a fast step of 1.5 to cross the gun, up / down in tenths; the engine keeps the whole piece on usable face
    for j, (lab, cmd) in enumerate((("<<", "move -1.5 0"), ("<", "move -0.25 0"), (">", "move 0.25 0"), (">>", "move 1.5 0"), ("^", "move 0 0.1"), ("v", "move 0 -0.1"))):
        s.btn(392 + j * 24, 359, 22, 18, lab, "hzmcust " + cmd, name="mv%d" % j)
    s.btn(544, 359, 72, 18, "Centre", "hzmcust center", name="center")
    s.t(338, 383, 50, "Tilt", col=INK)
    s.btn(392, 380, 22, 18, "-", "hzmcust rot -5", name="rotM")
    s.btn(416, 380, 22, 18, "+", "hzmcust rot 5", name="rotP")
    s.t(450, 383, 34, "Size", col=INK)
    s.btn(484, 380, 22, 18, "-", "hzmcust scale -0.25", name="scM")      # 25 % a press, 50..200 %, the face caps it
    s.btn(508, 380, 22, 18, "+", "hzmcust scale 0.25", name="scP")
    s.btn(544, 380, 72, 18, "Mirror", "hzmcust mirror", name="mirror")
    s.t(338, 402, 278, link="cl_custNudgeTxt", col=INK2, name="nudge")
    s.t(338, 414, 278, link="cl_custSizeNote", col=gu.RED, name="sizeNote")   # MAX FOR THIS SPOT / MIN SIZE

    # ---------------------------------------------------------------- the oak edge
    s.btn(20, 443, 88, 28, "Start over", "hzmcust reset", name="reset")
    s.t(120, 450, 220, "Leaving keeps your work.", col=SUB, name="keepHint")
    s.t(340, 450, 180, link="cl_custState", col=YEL, align="right", en="cl_custDirty", name="state")
    s.t(340, 450, 180, link="cl_custState", col=SUB, align="right", en="cl_custSaved", name="stateOk")
    s.btn(532, 440, 88, 33, "Done", "hzmcust done", "go", big=True, sound="sound/menu/apply.wav", name="save")
    return s.out()


def main():
    mod = os.environ.get("HZM_MOD") or os.path.join(HERE, "..", "..", "..", "hzm-mohaa-coop-mod")
    if "--mod" in sys.argv:
        mod = sys.argv[sys.argv.index("--mod") + 1]
    out = os.path.join(mod, "ui", "coop_custom.urc")
    data = build()
    if "--check" in sys.argv:
        ok = os.path.exists(out) and open(out, encoding="utf-8").read() == data
        print("coop_custom.urc", "ok" if ok else "STALE")
        sys.exit(0 if ok else 1)
    open(out, "w", encoding="utf-8", newline="\n").write(data)
    print("wrote", out)


if __name__ == "__main__":
    main()
