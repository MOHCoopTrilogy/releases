"""gen_custom_urc.py - ui/coop_custom.urc: the ENGRAVING tab of the Bench's looks screen (engrave PLAN 2026-11-09; the Bench 2026-12-23).

Opened with `hzmcust open; pushmenu coop_custom` (ui/loadout/bench/engrave.cfg). It edits the gun on the looks screen (coop_loPrev). Every control is
the client command `hzmcust` (client/cl_engrave.cpp); the command publishes the bench's state as display cvars (cl_cust*Txt, cl_custItem<n>,
cl_custState) and the unsaved choices as cl_custEdit, which the preview here and the gun in hand both draw. Leaving keeps the work
(`hzmcust done` = save + popmenu 0), also with ESC. The first view has the words, one emblem and Done; "Fine-tune" shows all the other controls.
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
    s.t(112, 36, 320, "Click the gun to place it. Drag to turn the gun.", col=SUB, name="pvHint", en="cl_custHasGun cl_custZoom==0")
    # why a click was refused ("NOT ON THE SCOPE", "NO ROOM THERE"): four seconds
    s.t(300, 20, 320, link="cl_custPickNote", col=YEL, align="right", name="pvNote")
    s.pic("lookSh", 100, 190, 440, 34, "textures/mohmenu/bench/shadow.tga")
    s.new("Label", "pvGun", (73, 50, 494, 190), link="cl_custModel", enable="cl_custHasGun", order=20,
          extra=[("modelxformcvar", '"cl_custXfm"'), ("rendermodel", "1"), ("rendermodelfit", "1"), ("modelfitaspect", FIT_ASPECT), ("modeloffset", '"0 0 0"'),
                 ("modelrotateoffset", '"0 0 0"'), ("modelangles", '"0 90 180"'), ("modelscale", "1.00"), ("modelanim", "idle"), ("modelspincvar", '"cl_custSpin"'),
                 ("modeltiltcvar", '"cl_custTilt"'),                      # the drag tilts too (+-60, engine-clamped)
                 ("modelclickcommand", '"hzmcust click"')])               # a click that is not a drag puts the selected piece there
    for r in ((71, 47, 498, 2), (71, 239, 498, 2), (71, 47, 2, 194), (567, 47, 2, 194)): s.fill(*r, (.16, .10, .06), en="cl_custZoom")     # close up the gun fills its box: a frame round it
    s.t(120, 130, 400, "This gun has no place for engraving yet.", col=SUB, align="center", en="cl_custNoGun", name="pvNone")
    s.btn(20, 240, 88, 27, "Versions", "hzmcust done ; exec ui/loadout/bench/lk0.cfg", name="ltab0")
    s.btn(114, 240, 88, 27, "Finish", "hzmcust done ; exec ui/loadout/bench/lk1.cfg", name="ltab1")
    s.btn(208, 240, 88, 27, "Engraving", "set coop_loNop 0", "tabon", name="ltabon2")
    # two views of the same screen: coop_bnEf 0 = words, emblem, Done (what the drawing shows); 1 = every fine control
    E0, E1 = "coop_bnEf==0", "coop_bnEf==1"
    s.btn(532, 240, 88, 27, "Fine-tune", "set coop_bnEf 1", en=E0, name="fineOn")
    s.btn(532, 240, 88, 27, "Fine-tune", "set coop_bnEf 0", "tabon", en=E1, name="fineOff")
    s.btn(436, 240, 88, 27, "Turn over", "hzmcust turn", en=E1, name="turn")
    s.btn(340, 240, 88, 27, "Zoom", "hzmcust zoom", en=E1 + " cl_custZoom==0", name="zoom")
    s.btn(340, 240, 88, 27, "Zoom", "hzmcust zoom", "tabon", en=E1 + " cl_custZoom", name="zoomOn")
    s.btn(436, 240, 88, 27, "Look closer", "hzmcust zoom", "tabon", en=E0 + " cl_custZoom", name="zoom0On")
    s.btn(436, 240, 88, 27, "Look closer", "hzmcust zoom", en=E0 + " cl_custZoom==0", name="zoom0")     # words are small on a whole rifle: whole gun -> the part -> the piece -> whole gun
    # the menu opens with the keyboard in the words field (showcommand runs when the menu shows)

    def field(name, x, y, w, h, link, en):
        """a name of its own per view; the engine types into defWordsField / gunWordsField (hzmcust focus)"""
        s.new("Field", name, (x, y, w, h), fg=INK, bg=(1.0, 0.98, 0.94), title="", font="facfont-20", align="left", link=link, sound=gu.CLICK, border="INDENT_BORDER",
              enable=en, extra=[("SetMaxChars", "20")])

    # ---------------------------------------------------------------- first view, left: the words (one field: the words this gun shows)
    s.art("paper", 14, 268, 300, 164, E0)
    s.t(28, 277, 130, "Your words", col=INK, big=True, en=E0)
    s.t(150, 281, 150, "On every gun", col=INK2, align="right", en=E0 + " cl_custWordsMode==0", name="scopeAll")
    s.t(150, 281, 150, "Only on this gun", col=INK2, align="right", en=E0 + " cl_custWordsMode==1", name="scopeGun")
    field("defWordsField", 28, 301, 272, 27, "cl_engraveText", E0 + " cl_custWordsMode==0")
    field("gunWordsField", 28, 301, 272, 27, "cl_custWords", E0 + " cl_custWordsMode==1")
    s.t(28, 334, 272, "Up to 20 letters, cut into the metal.", col=INK2, en=E0 + " !cl_custHidden", name="wordsHint")
    s.t(28, 334, 272, "They are hidden on this gun.", col=gu.RED, en=E0 + " cl_custHidden", name="wordsHid")
    s.btn(28, 389, 272, 30, "Choose a place for the words", "hzmcust item 0", en=E0 + " !cl_custItem0", name="placeWords")
    s.btn(28, 389, 272, 30, "Now click the gun to place the words", "set coop_loNop 0", "tabon", en=E0 + " cl_custItem0", name="placeWordsOn")
    # ---------------------------------------------------------------- first view, right: one emblem
    s.art("card", 326, 272, 294, 156, E0)
    s.t(340, 277, 130, "Emblem", big=True, en=E0)
    s.t(450, 281, 156, "Badges, medals, trench art", col=SUB, align="right", en=E0)
    s.btn(340, 301, 28, 27, "<", "hzmcust item 1;hzmcust emblem -1", en=E0, name="pickM")
    s.t(372, 308, 202, link="cl_custEmb1Txt", align="center", en=E0, name="pickV")
    s.btn(578, 301, 28, 27, ">", "hzmcust item 1;hzmcust emblem 1", en=E0, name="pickP")
    s.t(340, 334, 266, "Use the arrows to choose one.", col=SUB, en=E0)
    s.btn(340, 389, 266, 30, "Choose a place for the emblem", "hzmcust item 1", en=E0 + " !cl_custItem1", name="placeEmb")
    s.btn(340, 389, 266, 30, "Now click the gun to place the emblem", "set coop_loNop 0", "tabon", en=E0 + " cl_custItem1", name="placeEmbOn")

    # ---------------------------------------------------------------- second view: everything there is, for one piece at a time
    s.art("card", 14, 272, 606, 156, E1)
    for i, lab in enumerate(("Words", "Emblem 1", "Emblem 2")):
        x = 26 + i * 94
        s.btn(x, 278, 88, 24, lab, "hzmcust item %d" % i, en="%s !cl_custItem%d" % (E1, i), name="tab%d" % i)
        s.btn(x, 278, 88, 24, lab, "hzmcust item %d" % i, "tabon", en="%s cl_custItem%d" % (E1, i), name="tabOn%d" % i)
    W0 = E1 + " cl_custItem0"
    for k, (x, lab, cmd) in enumerate(((26, "On every gun", "hzmcust words default ; set cl_custWordsMode 0"), (164, "Only on this gun", "set cl_custWordsMode 1"))):
        s.btn(x, 312, 132, 22, lab, cmd, en="%s cl_custWordsMode==%d" % (W0, 1 - k), name="words%d" % k)
        s.btn(x, 312, 132, 22, lab, "set coop_loNop 0", "tabon", en="%s cl_custWordsMode==%d" % (W0, k), name="wordsOn%d" % k)
    field("defWordsFine", 26, 341, 270, 23, "cl_engraveText", W0 + " cl_custWordsMode==0")
    field("gunWordsFine", 26, 341, 270, 23, "cl_custWords", W0 + " cl_custWordsMode==1")
    s.btn(26, 372, 132, 22, "Hide the words", "hzmcust item 0;hzmcust text", en=W0 + " !cl_custHidden", name="textHide")
    s.btn(26, 372, 132, 22, "Show the words", "hzmcust item 0;hzmcust text", en=W0 + " cl_custHidden", name="textShow")
    s.t(168, 377, 130, "Hidden on this gun", col=YEL, en=W0 + " cl_custHidden", name="wordsHid2")
    for i in (1, 2):
        e = "%s cl_custItem%d" % (E1, i)
        s.btn(26, 312, 26, 24, "<", "hzmcust emblem -1", en=e, name="emb%dM" % i)
        s.t(56, 318, 210, link="cl_custEmb%dTxt" % i, align="center", en=e, name="emb%dV" % i)
        s.btn(270, 312, 26, 24, ">", "hzmcust emblem 1", en=e, name="emb%dP" % i)
        s.t(26, 346, 270, "Choose one, then click the gun to place it.", col=SUB, en=e)
    s.btn(214, 400, 86, 22, "Take it off", "hzmcust finish", en=E1 + " !cl_custNoFin", name="finOff")
    s.btn(214, 400, 86, 22, "Put it on", "hzmcust finish", en=E1 + " cl_custNoFin", name="finOn")
    s.t(28, 405, 180, "Emblem that came with the finish", col=SUB, en=E1, name="finState")
    # where and how
    s.t(326, 318, 40, "Place", en=E1)
    s.btn(370, 312, 26, 24, "<", "hzmcust spot -1", en=E1, name="spotM")
    s.t(400, 318, 178, link="cl_custSpotTxt", align="center", en=E1, name="spotV")
    s.btn(582, 312, 26, 24, ">", "hzmcust spot 1", en=E1, name="spotP")
    s.t(326, 348, 40, "Move", en=E1)
    # a step of a quarter unit, a fast step of 1.5 to cross the gun, up / down in tenths; the engine keeps the whole piece on usable face
    for q, (lab, cmd) in enumerate((("<<", "move -1.5 0"), ("<", "move -0.25 0"), (">", "move 0.25 0"), (">>", "move 1.5 0"), ("^", "move 0 0.1"), ("v", "move 0 -0.1"))):
        s.btn(370 + q * 27, 342, 25, 24, lab, "hzmcust " + cmd, en=E1, name="mv%d" % q)
    s.btn(536, 342, 72, 24, "Centre", "hzmcust center", en=E1, name="center")
    s.t(326, 378, 40, "Tilt", en=E1)
    s.btn(370, 372, 25, 24, "-", "hzmcust rot -5", en=E1, name="rotM")
    s.btn(397, 372, 25, 24, "+", "hzmcust rot 5", en=E1, name="rotP")
    s.t(438, 378, 34, "Size", en=E1)
    s.btn(474, 372, 25, 24, "-", "hzmcust scale -0.25", en=E1, name="scM")      # 25 % a press, 50..200 %, the face caps it
    s.btn(501, 372, 25, 24, "+", "hzmcust scale 0.25", en=E1, name="scP")
    s.btn(536, 372, 72, 24, "Mirror", "hzmcust mirror", en=E1, name="mirror")
    s.t(326, 405, 282, link="cl_custSizeNote", col=YEL, en=E1, name="sizeNote")   # as big as this place allows / the smallest size

    # ---------------------------------------------------------------- the oak edge
    s.btn(20, 443, 88, 28, "Start over", "hzmcust reset", name="reset")
    s.t(120, 450, 220, "Leaving keeps your work.", col=SUB, name="keepHint")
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
