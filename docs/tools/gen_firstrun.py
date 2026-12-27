#!/usr/bin/env python3
"""gen_firstrun.py - the first-launch setup: ui/coop_setup.urc, ui/setup/*.cfg and its pictures (ui/setup/*.tga, *.jpg).

    python docs/tools/gen_firstrun.py build      writes the menu, the cfgs and the pictures into the mod tree
    python docs/tools/gen_firstrun.py check      exit 1 when the files on disk are not what this script writes, or a rule below fails

Four pages of settings the player already has elsewhere (HOME says where; `check` proves each one has a widget there). Opened once by
autoexec.cfg (FIRST-LAUNCH SETUP) and again from Options > Gameplay > SETUP and Field Settings. Nothing is written until a button is pressed.

The pictures live in ui/setup, not in textures/: a new file under textures/ would re-hash the 1.3 GB assets pak (bug-3251). *.tga and *.jpg are
git-ignored in the mod repo: add them with `git add -f`. English only, like the other generated menus. 640 x 480 menu units stretched over the
screen: a line of text is a THIRD WIDER on a 4:3 screen, so every line is checked against its box at that width.
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MOD = os.path.join(ROOT, "hzm-mohaa-coop-mod")
ART = "ui/setup"
MENU = "ui/coop_setup.urc"
BACKDROP = os.path.join(HERE, "assets", "firstrun_backdrop.jpg")

INK, INK2, CREAM, GOTXT = (0.161, 0.090, 0.031), (0.361, 0.255, 0.149), (0.937, 0.902, 0.804), (1.0, 0.965, 0.875)
AMBERINK, RULE = (0.165, 0.102, 0.020), (0.541, 0.451, 0.275)
BIG, SMALL = "facfont-20", "verdana-12"
CLICK, BACK = "sound/menu/scroll.wav", "sound/menu/back.wav"
CARD = (62, 20, 516, 440)
X0, X1 = 88, 552                # the text column inside the card
TOP, ROW, BH, GAP = 86, 48, 27, 5
NOTE_Y, FOOT_Y = 386, 416
T43 = 4.0 / 3.0

# ------------------------------------------------------------------ what the pages hold
# option = (caption, command, [conditions that light it]); two conditions = either one
def onoff(cv, off="Off", on="On"):
    return [(off, "seta %s 0" % cv, ["!" + cv]), (on, "seta %s 1" % cv, [cv])]


# False takes the Picture quality row out (coordinator 2026-12-23: it stays only if Faster measurably shortens the frames of a busy scene; not measured yet, so it is out)
PICTURE_ROW = False
PIC = [("Faster", 2, "medium"), ("Balanced", 3, "high"), ("Best", 4, "ultra")]
PAGES = [
    ("Welcome, soldier", "Action", "This is how Ultimate Assault is set. Change anything you like.", [
        ("Free aim", "The gun moves a little before your view does", onoff("cg_freeAim")),
        ("Camera movement", "Shake from explosions and running",
         [("Steady", "seta coop_camMotion 0", ["!coop_camMotion"]), ("Normal", "seta coop_camMotion 1", ["coop_camMotion==1"]),
          ("Strong", "seta coop_camMotion 2", ["coop_camMotion==2"])]),
        ("Weapon movement", "Sway, bob and small idle moves of the gun in your hands",
         [("Light", "seta coop_weaponFeel 0; seta cg_weaponLag 0.2; seta cg_sprintLower 0; seta coop_idleInspect 0",
           ["!coop_weaponFeel cg_weaponLag<=0.25 !cg_sprintLower !coop_idleInspect"]),
          ("Full", "seta coop_weaponFeel 1; seta cg_weaponLag 0.7; seta cg_sprintLower 1; seta coop_idleInspect 1",
           ["coop_weaponFeel cg_weaponLag>=0.65 cg_sprintLower coop_idleInspect"])]),
        ("Battle stress", "The picture darkens when you are badly hurt or under fire",
         [("Off", "seta r_ppLowHealth 0; seta r_ppSuppression 0", ["!r_ppLowHealth !r_ppSuppression"]),
          ("On", "seta r_ppLowHealth 1; seta r_ppSuppression 1", ["r_ppLowHealth r_ppSuppression"])]),
    ], ["You can change these later as well: Options, then Gameplay or Effects."]),
    ("Your screen", "Screen", "What you see while you fight.", [
        ("Compass", "A bar along the top, or the round one from 2002", onoff("coop_compassBar", "Classic", "Modern")),
        ("Hit markers", "A small mark when your shot lands", onoff("coop_hitMarker")),
        ("Damage direction", "Shows where you are being shot from", onoff("coop_dmgIndicator")),
        ("Hide the display when it is quiet", "Health and ammo fade out after a few seconds", onoff("coop_hudFade")),
    ], ["You can change these later as well: Options, then Gameplay."]),
    ("Your game", "Game", "How it looks, and how it stays up to date.", [
        ("Picture quality", None, [(c, "seta coop_gfxPreset %d; exec coop_mod/cfg/gfx_preset_%s.cfg; set ui_suPic %d" % (n, f, n), None) for c, n, f in PIC]),
        ("Automatic updates", "Get new versions when you start the game", onoff("coop_autoUpdate")),
        ("Frontline or European Assault disc", "Extra missions and weapons from a disc you own",
         [("Set up later", "", ["!coop_flHave_1_1 !coop_eaHave_1_11"]), ("Set up now", "pushmenu coop_byodisc", [])]),
    ], ["You can change these later as well: Options, then Video for the picture,", "or Gameplay and its SETUP key for the rest."]),
    ("When you host", "When you host", "These count in games you host. When you join, the host decides.", [
        ("Gore", "Lost limbs, open wounds, blood trails",
         [("Off", "seta coop_gore 0; seta coop_bloodTrail 0", ["!coop_gore", "coop_gore com_blood==0"]),
          ("Low", "seta coop_gore 1; seta coop_bloodTrail 1; seta com_blood 1", ["coop_gore==1 com_blood!=0"]),
          ("Full", "seta coop_gore 2; seta coop_bloodTrail 1; seta com_blood 1", ["coop_gore==2 com_blood!=0"])]),
        # game.dll Player::CoopCoverAutoJudge (coop_coverAutoAware): only in danger; standing at a wall's edge he walked into, or crouched at a low one
        ("Take cover by itself", "In a fight: stop at a corner, or crouch behind low cover", onoff("coop_coverAuto")),
        ("Reviving teammates", "Off: whoever falls dies at once and respawns", onoff("coop_dbno")),
        ("Difficulty that adapts", "Easier when you struggle, harder when you do well", onoff("coop_ddaEnabled")),
        ("Enemy alarms", "Alarms bring more enemies, and a last attack at the end",
         [("Off", "seta coop_alarm 0; seta coop_counter 0", ["!coop_alarm !coop_counter"]),
          ("On", "seta coop_alarm 1; seta coop_counter 1", ["coop_alarm coop_counter"])]),
        ("Fire", "Burning enemies, and fire that spreads",
         [("Off", "seta coop_burn 0; seta coop_fireSpread 0", ["!coop_burn"]), ("Bodies only", "seta coop_burn 1; seta coop_fireSpread 0", ["coop_burn==1"]),
          ("Full", "seta coop_burn 2; seta coop_fireSpread 1", ["coop_burn==2"])]),
    ], ["You can change these later as well: Options, then Gameplay and its SETUP key,", "or Host Rules when you start a game."]),
]
if not PICTURE_ROW:
    PAGES[2] = PAGES[2][:2] + ("How it stays up to date.", PAGES[2][3][1:], ["You can change these later as well: Options, then Gameplay and its SETUP key."])
# every cvar the pages write -> its shipped value ("Play as recommended" shows only while ALL of them stand at it)
DEFAULT = {"cg_freeAim": "1", "coop_camMotion": "1", "coop_weaponFeel": "1", "cg_weaponLag": "0.7", "cg_sprintLower": "1", "coop_idleInspect": "1",
           "r_ppLowHealth": "1", "r_ppSuppression": "1", "coop_compassBar": "1", "coop_hitMarker": "1", "coop_dmgIndicator": "1", "coop_hudFade": "1",
           "coop_autoUpdate": "1", "coop_gfxPreset": "3", "coop_gore": "2", "com_blood": "1", "coop_bloodTrail": "1", "coop_coverAuto": "1", "coop_dbno": "1",
           "coop_ddaEnabled": "1", "coop_alarm": "1", "coop_counter": "1", "coop_burn": "2", "coop_fireSpread": "1"}
# where the line at the foot of each page sends the player: the menu files that must hold a widget for the cvar
HOME = {"ui/hzm_radio_gameplay.urc": ["cg_freeAim", "coop_camMotion", "coop_weaponFeel", "cg_weaponLag", "cg_sprintLower", "coop_idleInspect",
                                      "coop_compassBar", "coop_hitMarker", "coop_dmgIndicator", "coop_hudFade", "coop_setup"],
        "ui/hzm_radio_effects.urc": ["r_ppLowHealth", "r_ppSuppression"], "ui/hzm_radio_video.urc": ["coop_gfxPreset"],
        "ui/coop_hostrules.urc": ["coop_gore", "coop_bloodTrail", "coop_coverAuto", "coop_dbno", "coop_ddaEnabled", "coop_alarm", "coop_counter", "coop_burn",
                                  "coop_fireSpread"],
        "ui/coop_settings.urc": ["coop_autoUpdate", "coop_setup"]}
if not PICTURE_ROW:
    del DEFAULT["coop_gfxPreset"], HOME["ui/hzm_radio_video.urc"]
# LATCH or restart-only values keep reading the old number until the next start: ui_suPic (this session's pick) lights the button meanwhile
SKIP_MATCH = {"coop_gfxPreset"}
BOOL = {"r_ext_texture_filter_anisotropic", "r_drawSun", "r_flares", "cg_footprints"}       # 0 / 1 switches: the short form (the parser stops at 511 characters)


def rd(p):
    return open(os.path.join(MOD, p), encoding="latin-1").read().replace("\r\n", "\n")


def preset_values(name):
    """[(cvar, literal)] of the preset file, the literals the way enabledcvar can compare them"""
    out = []
    for c, v in re.findall(r"^seta (\S+) (\S+)", rd("coop_mod/cfg/gfx_preset_%s.cfg" % name), re.M):
        if c in SKIP_MATCH:
            continue
        if "." in v and float(v) > 2:
            v = str(int(float(v)))                       # 487.050842: the whole part, no float equality on a long literal
        out.append((c, v))
    return out


def preset_match(name):
    """the conditions that say 'the game stands exactly at this preset' (read from the preset file itself)"""
    return " ".join("!" + c if v == "0" else c if c in BOOL and v == "1" else "%s==%s" % (c, v) for c, v in preset_values(name))


# ------------------------------------------------------------------ widgets
def width(s, font):
    import ritualfont
    return ritualfont.measure(font, s, 12.0 if font == SMALL else 20.0, 1.0) * 0.69


def need(s, w, font):
    n = width(s, font) * T43
    assert n <= w + .5, "text too wide for a 4:3 screen: %r needs %d, has %d" % (s, round(n), w)


class Menu:
    def __init__(self):
        self.out, self.n, self.art, self.boxes = [], 0, set(), []

    def raw(self, typ, rect, **k):
        self.n += 1
        L = ["\tname \"su%s%d\"" % (typ[0], self.n), "\trect %d %d %d %d" % rect]
        fg = k.get("fg", (1, 1, 1))
        L += ["\tfgcolor %.3f %.3f %.3f 1.00" % fg, "\tbgcolor %.3f %.3f %.3f %.2f" % (k["bg"] if k.get("bg") else (0, 0, 0, 0)), '\tborderstyle "NONE"']
        if "title" in k:
            L += ['\ttitle "%s"' % k["title"], '\tfont "%s"' % k.get("font", SMALL), "\ttextalign %s" % k.get("align", "left"), "\tdontlocalize"]
        if k.get("noclip"):
            L.append("\tnoparentclip")
        if k.get("en"):
            assert len(k["en"]) < 500 and all(len(t) < 120 for t in k["en"].split()), ("enabledcvar too long for the parser", len(k["en"]))
            L.append('\tenabledcvar "%s"' % k["en"])
        if k.get("shader"):
            L.append('\tshader "%s/%s"' % (ART, k["shader"]))
        if k.get("hover"):
            L.append('\thovershader "%s/%s"' % (ART, k["hover"]))
        if typ == "Button":
            L += ['\tclicksound "%s"' % k.get("sound", CLICK), '\tstuffcommand "%s"' % k["cmd"]]
        self.out.append("resource\n%s\n{\n%s\n}\n" % (typ, "\n".join(L)))

    def pic(self, kind, x, y, w, h, en=None):
        self.art.add((kind, w, h))
        self.raw("Label", (x, y, w, h), shader="%s_%dx%d.tga" % (kind, w, h), en=en)

    def text(self, x, y, w, s, col, big=False, align="left", en=None):
        f = BIG if big else SMALL
        need(s, w, f)
        self.raw("Label", (x, y, w, 18 if big else 13), title=s, font=f, fg=col, align=align, en=en)

    def button(self, x, y, w, h, s, kind, cmd, en, sound=CLICK):
        """drawn button (dark, go, on). The caption is its own label: a Button tints its picture with the text colour"""
        need(s, w - 8, BIG)
        self.pic(kind, x, y, w, h, en)
        self.text(x, y + (h - 18) // 2, w, s, {"btn": CREAM, "go": GOTXT, "on": AMBERINK}[kind], True, "center", en)
        self.art.add(("hot", w, h))
        self.raw("Button", (x, y, w, h), title="", cmd=cmd, sound=sound, en=en, hover="hot_%dx%d.tga" % (w, h))


def bw(s):
    return max(66, int(width(s, BIG) * T43 + 14))


def build_menu():
    m = Menu()
    m.raw("Label", (-249, 0, 1138, 480), shader="backdrop.jpg", noclip=True)
    m.pic("paper", *CARD)
    for pi, (title, short, sub, rows, notes) in enumerate(PAGES, 1):
        pg = "ui_suPage==%d" % pi
        m.raw("Label", (X0, 32, 300, 32), shader="title%d.tga" % pi, en=pg)
        m.text(X0 + 304, 40, X1 - X0 - 304, "%d of %d: %s" % (pi, len(PAGES), short), INK2, align="right", en=pg)
        m.text(X0, 66, X1 - X0, sub, INK2, en=pg)
        y = TOP
        for label, hint, opts in rows:
            m.raw("Label", (X0, y, X1 - X0, 1), bg=RULE + (.55,), en=pg)
            ws = [bw(o[0]) for o in opts]
            bx = X1 - sum(ws) - GAP * (len(ws) - 1)
            m.text(X0, y + 7, bx - X0 - 6, label, INK, True, en=pg)
            if hint:
                m.text(X0, y + 28, bx - X0 - 4, hint, INK2, en=pg)
            for (cap, cmd, lit), w in zip(opts, ws):
                by = y + (ROW - BH) // 2 + 1
                if lit is None:                          # picture quality
                    n, f = next((n, f) for c, n, f in PIC if c == cap)
                    lit = ["ui_suPic==%d coop_gfxPreset==%d" % (n, n), "!ui_suPic coop_gfxPreset==%d %s" % (n, preset_match(f))]
                m.button(bx, by, w, BH, cap, "btn", cmd or "set ui_suLater 1", pg)
                for c in lit:
                    m.pic("on", bx, by, w, BH, pg + " " + c)
                    m.text(bx, by + (BH - 18) // 2, w, cap, AMBERINK, True, "center", pg + " " + c)
                    m.art.add(("hot", w, BH))
                    m.raw("Button", (bx, by, w, BH), title="", cmd=cmd or "set ui_suLater 1", en=pg + " " + c)
                bx += w + GAP
            if hint is None:                             # picture quality: the line under the name says which of three things is true
                hw, hy = X1 - sum(ws) - GAP * 2 - X0 - 6, y + 28
                m.text(X0, hy, hw, "Your own settings. They stay as they are.", INK2, en=pg + " !ui_suPic")
                for c, n, f in PIC:
                    g = pg + " !ui_suPic coop_gfxPreset==%d %s" % (n, preset_match(f))
                    m.art.add(("patch", hw, 13, X0, hy))
                    m.raw("Label", (X0, hy, hw, 13), shader="patch_%dx%d.tga" % (hw, 13), en=g)
                    m.text(X0, hy, hw, "Pick Faster if the game stutters", INK2, en=g)
                m.text(X0, hy, hw, "Restart the game to see all of it", INK2, en=pg + " ui_suPic")
            y += ROW
        assert y <= NOTE_Y - 2, (title, y)
        m.raw("Label", (X0, y, X1 - X0, 1), bg=RULE + (.55,), en=pg)
        ny = NOTE_Y if len(notes) == 1 else NOTE_Y - 7
        for s in notes:
            m.text(X0, ny, X1 - X0, s, INK2, en=pg)
            ny += 14
        # foot
        if pi == 1:
            for g, s in (("coop_setupAuto", "Play as recommended"), ("!coop_setupAuto", "Close")):
                m.button(X0, FOOT_Y, bw("Play as recommended"), 30, s, "btn", "exec ui/setup/close.cfg", pg + " " + g, BACK)
            w = bw("Play as recommended")
            # any value that is not the shipped one: the honest name for the same button. The picture values count too: a player whose
            # config came from the retail game (common.c takes unnamedsoldier.cfg as the template) has his own there.
            for c, v in list(DEFAULT.items()) + [cv for cv in (preset_values("high") if PICTURE_ROW else []) if cv[0] not in DEFAULT]:
                for gg in ["%s coop_setupAuto %s!=%s" % (pg, c, v)]:
                    m.art.add(("cap", w - 6, 22))
                    m.raw("Label", (X0 + 3, FOOT_Y + 4, w - 6, 22), shader="cap_%dx22.tga" % (w - 6), en=gg)
                    m.text(X0, FOOT_Y + 6, w, "Keep my settings", CREAM, True, "center", gg)
        else:
            m.button(X0, FOOT_Y, bw("Back"), 30, "Back", "btn", "set ui_suPage %d" % (pi - 1), pg, BACK)
        if pi < len(PAGES):
            w = bw("Next") + 14
            m.button(X1 - w, FOOT_Y, w, 30, "Next", "go", "set ui_suPage %d" % (pi + 1), pg)
        else:
            w = bw("Start playing") + 6
            for g, s in (("coop_setupAuto", "Start playing"), ("!coop_setupAuto", "Done")):
                m.button(X1 - w, FOOT_Y, w, 30, s, "go", "exec ui/setup/close.cfg", pg + " " + g)
    head = ("// HZM coop - FIRST-LAUNCH SETUP. GENERATED by docs/tools/gen_firstrun.py: do not edit.\n"
            'menu "coop_setup" 640 480 NONE 0\nborderstyle NONE\nbgcolor 0 0 0 0\nalign centerx centery\nvirtualres 1\nfullscreen 0\n'
            'escapecommand "exec ui/setup/close.cfg"\n\n')
    return head + "".join(m.out) + "end.\n", m


CFG = {
    "ui/setup/push.cfg": """// GENERATED by docs/tools/gen_firstrun.py. Run by the alias coop_setupNext (end of autoexec.cfg) while the setup is due: it goes on top of the main menu and of the
// What's New card. The menus are locked for a moment after every push (uimenu.cpp MenuManager::Lock) and a push then is dropped without a word,
// so it is tried again; a second push of the menu that is already on top does nothing. close.cfg ends the tries.
// pushmenu_sp refuses while a server runs or the game is connecting. That test reads cg_gametype, 0 until the first game (cgame sets it).
set coop_setupAuto 1
wait 300
set cg_gametype 2
set ui_suPage 1
alias coop_setupTry "exec ui/setup/show.cfg"
coop_setupTry
uiafter 0.4 coop_setupTry
uiafter 1.0 coop_setupTry
uiafter 2.0 coop_setupTry
""",
    "ui/setup/show.cfg": """// GENERATED by docs/tools/gen_firstrun.py. The veil: a menu over a 3D room that is still loading would stay black.
pushmenu_sp coop_setup
uiveil 0 0.2
""",
    "ui/setup/open.cfg": """// GENERATED by docs/tools/gen_firstrun.py. The setup, opened again by the player.
set coop_setupAuto 0
set ui_suPage 1
pushmenu coop_setup
""",
    "ui/setup/close.cfg": """// GENERATED by docs/tools/gen_firstrun.py. Every way out of the setup (Play as recommended, Start playing, ESC). The saved config keeps the alias.
alias coop_setupNext "set coop_setupAuto 0"
alias coop_setupTry "set coop_setupAuto 0"
popmenu 0
""",
}


# ------------------------------------------------------------------ pictures
def pictures(m):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    import ritualfont
    if not os.path.isfile(os.path.join(ritualfont.MOD, "gfx", "fonts", BIG + "@3x.tga")):     # *.tga is git-ignored: a worktree reads the base checkout's
        ritualfont.MOD = os.environ.get("HZM_BASE_MOD") or sys.exit("no font pictures here: set HZM_BASE_MOD to the base checkout of the mod")
        ritualfont._cache.clear()
    SX, SY = 4.5, 3.375                                  # 1:1 at 2880 x 1620
    C = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
    STY = {"btn": ("#41352f", "#2b221e", "#15100d", 24), "go": ("#3f7a4c", "#2a5535", "#152d1b", 34), "on": ("#f0bd48", "#cf952a", "#6b4a10", 34)}
    out = {}

    def rr(w, h, r):
        im = Image.new("L", (w * 2, h * 2), 0)
        ImageDraw.Draw(im).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], r * 2, fill=255)
        return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255

    def pot(v):
        p = 1
        while p < v * .8:
            p *= 2
        return min(p, 1024)

    def tga(name, rgb, a, size=None):
        im = Image.fromarray(np.uint8(np.clip(rgb, 0, 255)))
        im.putalpha(Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255)))
        im = im.resize(size or (pot(im.width), pot(im.height)), Image.LANCZOS)
        px = np.asarray(im)[::-1, :, [2, 1, 0, 3]]        # type 2, 32 bit, bottom-up: the plainest TGA there is
        out[name] = bytes([0, 0, 2] + [0] * 9 + [im.width & 255, im.width >> 8, im.height & 255, im.height >> 8, 32, 8]) + px.tobytes()

    def shadowed(rgb, a, mg, k, blur):
        H, W = a.shape
        sh = np.asarray(Image.fromarray(np.uint8(np.roll(a, 3, 0) * 255)).filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255 * k
        al = a + sh * (1 - a)
        return rgb * (a / np.maximum(al, 1e-4))[..., None], al

    px, py, pw, ph = CARD
    PW, PH, mg = int(pw * SX), int(ph * SY), 8
    y, x = np.mgrid[0:PH, 0:PW].astype(np.float32)
    t = np.clip(x / PW * .45 + y / PH * .55, 0, 1)[..., None]
    paper = C("#ecdfbf") * (1 - t) + C("#dccb9f") * t
    paper += np.asarray(Image.fromarray(np.uint8(np.clip(np.random.default_rng(4).normal(128, 30, (40, 60)), 0, 255))).resize((PW, PH), Image.BICUBIC)).astype(np.float32)[..., None] * .015 - 1.9
    A = np.zeros((PH, PW), np.float32)
    A[mg:-mg, mg:-mg] = rr(PW - 2 * mg, PH - 2 * mg, 7)
    for spec in sorted(m.art, key=str):
        kind, w, h = spec[:3]
        W, H = int(w * SX), int(h * SY)
        name = "%s_%dx%d.tga" % (kind, w, h)
        if kind == "paper":
            rgb, al = shadowed(paper, A, mg, .6, 5)
            tga(name, rgb, al, (1024, 1024))
        elif kind == "patch":
            sx, sy = int((spec[3] - px) * SX), int((spec[4] - py) * SY)
            tga(name, paper[sy:sy + H, sx:sx + W], np.ones((H, W), np.float32))
        elif kind == "hot":
            a = np.zeros((H, W), np.float32)
            a[3:-3, 3:-3] = rr(W - 6, H - 6, 6)
            tga(name, np.ones((H, W, 3), np.float32) * C("#ffe9a8"), a * .22)
        else:
            top, bot, bor, light = STY["btn" if kind == "cap" else kind]
            g = 3
            full = H if kind != "cap" else int(30 * SY)
            tt = np.linspace(0, 1, full - 2 * g)[:, None, None]
            col = (C(top) * (1 - tt) + C(bot) * tt) * np.ones((1, W, 1), np.float32)
            if kind == "cap":                            # the plain middle of the dark button: hides one caption under another
                o = int(4 * SY) - g
                tga(name, col[o:o + H], np.ones((H, W), np.float32))
                continue
            col = col[:, :W - 2 * g]
            o, i = rr(W - 2 * g, H - 2 * g, 6), np.zeros((H - 2 * g, W - 2 * g), np.float32)
            i[2:-2, 2:-2] = rr(W - 2 * g - 4, H - 2 * g - 4, 4)
            col[2:4] += light
            col = col * i[..., None] + C(bor) * (1 - i[..., None])
            rgb, a = np.zeros((H, W, 3), np.float32), np.zeros((H, W), np.float32)
            rgb[g:-g, g:-g], a[g:-g, g:-g] = col, o
            rgb, al = shadowed(rgb, a, g, .5, 2)
            tga(name, rgb, al)
    for i, p in enumerate(PAGES, 1):
        im = Image.new("RGBA", (int(300 * SX), int(32 * SY)), (41, 23, 8, 0))
        ritualfont.draw(im, (2, 4), p[0], BIG, 100, tuple(int(c * 255) for c in INK), "l")
        a = np.asarray(im).astype(np.float32)
        tga("title%d.tga" % i, np.ones(a.shape[:2] + (3,), np.float32) * np.array(INK, np.float32) * 255, a[..., 3] / 255, (1024, 128))
    bd = Image.open(BACKDROP).convert("RGB").resize((1024, 432), Image.LANCZOS).filter(ImageFilter.GaussianBlur(9))
    bd = Image.fromarray(np.uint8(np.asarray(bd).astype(np.float32) * .42)).resize((1024, 512), Image.LANCZOS)
    b = io.BytesIO()
    bd.save(b, "JPEG", quality=88, subsampling=0)
    out["backdrop.jpg"] = b.getvalue()
    return out


# ------------------------------------------------------------------ rules
def rules(menu):
    bad = []
    defaults = rd("coop_defaults.cfg")
    auto = rd("autoexec.cfg")
    written = set(re.findall(r"seta (\w+)", " ".join(o[1] for p in PAGES for r in p[3] for o in r[2])))
    for c in sorted(written):
        if c not in DEFAULT:
            bad.append("%s: no shipped value listed in DEFAULT" % c)
            continue
        m = re.findall(r"^seta %s\s+\"?([^\s\"]+)" % c, defaults, re.M)
        if len(m) != 1 or float(m[0]) != float(DEFAULT[c]):
            bad.append("%s: coop_defaults.cfg seeds %s, this script says %s" % (c, m, DEFAULT[c]))
        if re.search(r"^\s*set[aus]?\s+%s\s" % c, auto, re.M):
            bad.append("%s: autoexec.cfg writes it on every start, a choice would not survive" % c)
    homes = {c for v in HOME.values() for c in v}
    for c in sorted(written - homes - {"com_blood"}):    # (com_blood goes with the gore choice)
        bad.append("%s: no place in the other menus listed" % c)
    for f, cs in HOME.items():
        t = rd(f)
        for c in cs:
            pat = r"ui/setup/open\.cfg" if c == "coop_setup" else r"\b%s\b" % c
            if not re.search(pat, t):
                bad.append("%s has nothing for %s" % (f, c))
    if auto.rstrip().split("\n")[-1].strip() != "vstr coop_reportLauncher":
        bad.append("autoexec.cfg must end with vstr coop_reportLauncher")
    for n in re.findall(r"^\s*(?:exec|pushmenu(?:_sp)?) (\S+)", "\n".join(CFG.values()), re.M):
        if n.endswith(".cfg") and n not in CFG:
            bad.append("%s is not written here" % n)
    if menu.count("{") != menu.count("}") or "\u2014" in menu:
        bad.append("menu text: braces or a dash the parser cannot read")
    return bad


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    menu, m = build_menu()
    files = {MENU: menu.replace("\n", "\r\n").encode("latin-1")}
    files.update({k: v.replace("\n", "\r\n").encode("latin-1") for k, v in CFG.items()})
    pics = pictures(m)
    if mode == "build":
        os.makedirs(os.path.join(MOD, ART), exist_ok=True)
        for f in os.listdir(os.path.join(MOD, ART)):
            if f.endswith((".tga", ".jpg")) and f not in pics:
                os.remove(os.path.join(MOD, ART, f))
        for k, v in list(files.items()) + [(ART + "/" + k, v) for k, v in pics.items()]:
            open(os.path.join(MOD, k), "wb").write(v)
        print("wrote %s (%d widgets), %d cfgs, %d pictures (%d KB)" % (MENU, m.n, len(CFG), len(pics), sum(map(len, pics.values())) // 1024))
    bad = rules(menu)
    for k, v in files.items():
        p = os.path.join(MOD, k)
        if not os.path.isfile(p) or open(p, "rb").read().replace(b"\r\n", b"\n") != v.replace(b"\r\n", b"\n"):
            bad.append("DRIFT " + k)
    have = set(f for f in os.listdir(os.path.join(MOD, ART)) if not f.endswith(".cfg")) if os.path.isdir(os.path.join(MOD, ART)) else set()
    if have != set(pics):
        bad.append("pictures missing or left over: %s" % sorted(have ^ set(pics)))
    print("\n".join("FAIL " + b for b in bad) or "PASS first-launch setup: %d widgets, %d settings rows" % (m.n, sum(len(p[3]) for p in PAGES)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
