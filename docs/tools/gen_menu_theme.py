#!/usr/bin/env python
"""Generate the WAR ROOM menu theme (menu-system remaster, Phase 3) from the tables the classic menus already use.

WHY THIS EXISTS
[user 2026-09-29, approved] Every menu becomes a rendered "war room" station in the lamp-lit style of the remastered
main room; the 54 screens consolidate into 6 tabbed stations + 4 cards; Classic keeps today's menus exactly; the
"Menu Style" row (ui_menuRoom) switches the whole set. Plan: docs/proposals/menu_system_remaster_2026-09-29/
(README.md, IA_PLAN.md, THEME.md, ENGINE_UI_DEEPDIVE.md). This generator owns checkpoint 1: the OPTIONS station.

THE OPTIONS STATION (ONE menu: hzm_options)
The six tabs VIDEO | GRAPHICS | EFFECTS | AUDIO | CONTROLS | GAMEPLAY are stacked pages in ONE menu, switched by
`set ui_hzmOptTab N` - the mod's proven stacked-page idiom (coop_mpa_armory). Not six sibling menus (IA_PLAN idiom 2):
a tab switch would be `popmenu 0 ; pushmenu X`, and MenuManager::PopMenu LOCKS the menu manager until a posted unlock
event, so the push in the same command is refused. In one menu the switch is instant and the engine's per-menu
bookkeeping covers the whole station: SaveCVars on open, BACK = `popmenu 1` reverts the visit, APPLY's
`ui_checkrestart` sees a latched change made on ANY tab. Not inside options_main either (checkpoint-1 review): Classic's
ESC there is `popmenu 1`, and RestoreCVars walks every widget, gated or not, so the station's cvars would be reverted
behind the classic sub-menus. The remastered room's OPTIONS hotspot opens hzm_options (gen_main_urc.py twin door);
Classic keeps `pushmenu options_main`, and no classic menu file is written here. EFFECTS (Post-FX 1-4) and GAMEPLAY
have sub-tabs (`ui_hzmFxTab`, `ui_hzmPlayTab`). The CONTROLS tab carries its own bind list (wrC_bindlist, look from
ui/hzm_bind.scr + the E4 widget keywords); the classic `controls` menu is untouched.

    ui/hzm_options.urc    the station (menu hzm_options)
    ui/hzm_bind.scr       ui/BIND.SCR's bind items with the War Room look, RETAIL keywords only (the loader throws)
    scripts/hzm_theme.shader, fonts/verdana-12wr(.RitualFont + @3x) and verdana-14wr (trimmed glyph cells, same atlas)
    ui/hd_texel_scale.cfg  + the slider pieces' factors (E3), between markers
    coop_mod/cfg/coop_theme.cfg       `set ui_themeColors` - the War Room column of the E2 colour table
    coop_mod/cfg/coop_wr_<tab>defaults.cfg   each tab's DEFAULTS (the shipped seeds of that tab's rows only)
    autoexec.cfg            + `exec coop_mod/cfg/coop_theme.cfg` (between markers)

ONE TABLE: VIDEO/GRAPHICS/EFFECTS rows come from gen_menu_graphics.py (ADV_SECTIONS, PFX_PAGES, its pulldown specs),
GAMEPLAY/AUDIO coop rows from gen_menu_fieldsettings.py (SETTINGS_SECTIONS), and the retail rows (resolution, display
mode, texture quality, volumes, speakers, device, console, subtitles, crosshair, view model, terrain, ...) are PARSED
from the classic .urc they live in, so a station control always carries the same cvars and commands as the classic
one. The art (textures/mohmenu/hzm_theme/*) is exported by the proposal's phase3/tools/export_art.py.

    python docs/tools/gen_menu_theme.py check   # regenerate in memory, byte-compare, run every gate
    python docs/tools/gen_menu_theme.py build   # write, then gate

GATES (fatal): byte drift . classic identity (no classic menu written; options_main carries nothing of ours) .
IA coverage (every interactive control of the 12 merged classic screens has a station control with the same cvar or
the same command set) . text fit (live RitualFont metrics, the trimmed wr fonts included) . canvas / sheet margins .
interactive overlap unless the gates are disjoint . a Label declared after a control it covers . unique names .
brace/quote balance . ASCII . every shader the station names is defined, every texture it maps exists, power of two,
<= 2048, one format per stem . hd_texel_scale count <= 128 (HZM_HDUI_MAX) and (int)(px/scale) = the layout width .
"""
import hashlib
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = HERE if os.path.exists(os.path.join(HERE, "gen_menu_graphics.py")) else r"C:\mohaa-coop-dev\docs\tools"
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import gen_menu_fieldsettings as fs  # noqa: E402
import gen_menu_graphics as gmg  # noqa: E402

ROOT, MOD = gmg.ROOT, gmg.MOD


def mp(*a):
    return os.path.join(MOD, *a)


OPTIONS_MAIN = mp("ui", "options_main.urc")
STATION_INC = mp("ui", "hzm_options.inc")      # retired (the station was an include of options_main)
STATION_URC = mp("ui", "hzm_options.urc")
WR_BIND = mp("ui", "hzm_bind.scr")
BIND = mp("ui", "BIND.SCR")
SHADER = mp("scripts", "hzm_theme.shader")
TEXEL = mp("ui", "hd_texel_scale.cfg")
THEME_CFG = mp("coop_mod", "cfg", "coop_theme.cfg")
AUTOEXEC = mp("autoexec.cfg")
VIDEO_URC = mp("ui", "video options.urc")
AUDIO_URC = mp("ui", "audio options.urc")
ADVOPT_URC = mp("ui", "advancedoptions.urc")
COOPCTL_URC = mp("ui", "coop_controls.urc")
TEXREL = "textures/mohmenu/hzm_theme/"
INC_REL = "ui/hzm_options.inc"
# the art staged by phase3/tools/export_art.py; after apply it lives in the mod tree
ART_STAGE = os.path.join(ROOT, "docs", "tools", "assets", "fixes")   # new art ships in the fixes pak (gen_fixes_pak.py)

CLASSIC_MARK = "// [HZM WR]"
INC_BEGIN = "// >>> BEGIN gen_menu_theme.py - the War Room OPTIONS station (generated, do not hand-edit)"
INC_END = "// <<< END gen_menu_theme.py"

# The station is its own menu, reached only from the remastered room: its widgets carry no Menu Style gate (the
# twin door in ui/main.urc carries it). Switching Menu Style inside the station keeps the station until BACK.
WR = ""
WR_GATE = "ui_menuRoom ui_menuRoom>0"
CL = "!ui_menuRoom ui_menuRoom<1"
TABCV, FXCV, PLAYCV = "ui_hzmOptTab", "ui_hzmFxTab", "ui_hzmPlayTab"

# ---------------------------------------------------------------- palette (THEME.md; fs house palette where shared)
INK, RUST, MUTED, AMBER = fs.INK, fs.RUST, fs.MUTED, fs.AMBER
CREAM = (0.93, 0.88, 0.74, 1.0)
OFFTXT = (0.62, 0.57, 0.45, 1.0)
RULE_FAINT = (0.47, 0.34, 0.20, 0.30)
WELL = (0.93, 0.89, 0.78, 1.0)          # printed entry box on the sheet
CHEV = (0.16, 0.11, 0.07, 1.0)          # its bakelite chevron tab
WHITE, CLEAR = fs.WHITE, fs.CLEAR

# E2: the War Room column of the UI colour table, in uiThemeColor_t order (uilib/uitheme.h). "-" = keep classic.
THEME_COLORS = [
    ("LIST_HEADER_BG", (0.10, 0.07, 0.04, 1)), ("LIST_HEADER_FG", (0.93, 0.88, 0.74, 1)),
    ("LIST_SEL_BG", (0.55, 0.38, 0.12, 1)), ("LIST_SEL_FG", (1.00, 0.95, 0.80, 1)),
    ("SRV_ROW_BG", (0.90, 0.86, 0.74, 1)), ("SRV_ROW_FG", (0.16, 0.09, 0.03, 1)),
    ("SRV_SEL_BG", (0.42, 0.22, 0.06, 1)), ("SRV_SEL_FG", (0.98, 0.93, 0.80, 1)),
    ("SRV_NEW_BG", (0.84, 0.80, 0.68, 1)), ("SRV_NEW_FG", (0.36, 0.26, 0.15, 1)),
    ("SRV_NEWSEL_BG", (0.42, 0.22, 0.06, 1)), ("SRV_NEWSEL_FG", (0.98, 0.93, 0.80, 1)),
    ("SRV_FAIL_BG", (0.84, 0.74, 0.66, 1)), ("SRV_FAIL_FG", (0.55, 0.10, 0.05, 1)),
    ("SRV_FAILSEL_BG", (0.55, 0.10, 0.05, 1)), ("SRV_FAILSEL_FG", (0.98, 0.93, 0.80, 1)),
    ("SCROLL_BG", (0.16, 0.12, 0.08, 1)), ("SCROLL_BORDER", (0.07, 0.05, 0.03, 1)),
    ("SCROLL_THUMB", (0.55, 0.44, 0.24, 1)), ("SCROLL_ARROW", (0.93, 0.88, 0.74, 1)),
    ("POPUP_BG", (0.90, 0.86, 0.74, 1)), ("POPUP_FG", (0.16, 0.09, 0.03, 1)),
    ("POPUP_SEL_BG", (0.42, 0.22, 0.06, 1)), ("POPUP_SEL_FG", (0.98, 0.93, 0.80, 1)),
]

# ---------------------------------------------------------------- art (names minted here, files from export_art.py)
BACKDROPS = {"bd_desk_c": "bd_desk_c.jpg", "bd_desk_s": "bd_desk_s.jpg", "bd_radio_c": "bd_radio_c.jpg", "bd_radio_s": "bd_radio_s.jpg",
             "bd_coop_c": "bd_coop_c.jpg", "bd_coop_s": "bd_coop_s.jpg",
             "bd_mp_c": "bd_mp_c.jpg", "bd_mp_s": "bd_mp_s.jpg",
             "bd_board_c": "bd_board_c.jpg", "bd_board_s": "bd_board_s.jpg"}
for _n in range(6):      # menu-next2: the MP locker room, idle + one lit frame per hotspot, centred (64:27) and stretched (16:9 crop)
    for _l in "cs":
        BACKDROPS["bd_mpl%d_%s" % (_n, _l)] = "bd_mpl%d_%s.jpg" % (_n, _l)   # menu-next2: the COOP OPERATIONS cork board (gen_menu_coop.py)
for _l in "cs":      # menu-next2: the option RADIOS (gen_menu_radio.py): the radio room (idle + AUDIO lit) and the detailed AUDIO radio tiles
    BACKDROPS["bd_optradio0_" + _l] = "bd_optradio0_%s.jpg" % _l
    BACKDROPS["bd_optradio4_" + _l] = "bd_optradio4_%s.jpg" % _l
    BACKDROPS["bd_rbc_" + _l] = "bd_rbc_%s.jpg" % _l
BACKDROPS["bd_rbc_w"] = "bd_rbc_w.jpg"
PIECES = {"btn": "btn.tga", "btn_h": "btn_h.tga", "btn_pri": "btn_pri.tga", "btn_pri_h": "btn_pri_h.tga",
          "tog_on": "tog_on.tga", "tog_off": "tog_off.tga", "sl_track": "sl_track.tga", "sl_thumb": "sl_thumb.tga",
          "sl_left": "sl_left.tga", "sl_right": "sl_right.tga", "tile_hl": "tile_hl.tga", "coop_badge": "coop_badge.tga"}
for _r in ['none', 'bandA_0', 'bandA_1', 'bandA_2', 'bandA_3', 'bandB_0', 'bandB_1', 'bandB_2', 'glass', 'knob_00', 'knob_01', 'knob_02', 'knob_03', 'knob_04', 'knob_05', 'knob_06', 'knob_07', 'knob_08', 'knob_09', 'knob_10', 'lamp_off', 'lamp_on', 'needle_00', 'needle_01', 'needle_02', 'needle_03', 'needle_04', 'needle_05', 'needle_06', 'needle_07', 'needle_08', 'needle_09', 'needle_10', 'tog_off', 'tog_on']:   # menu-next2: the detailed AUDIO radio's moving parts (blender/radio_bc.py)
    PIECES["rbc_" + _r] = "rbc_" + _r + ".tga"
HD = [("hzm_th_sl_thumb", "6.4", 10), ("hzm_th_sl_left", "4.266", 15), ("hzm_th_sl_right", "4.266", 15)]
TEXEL_BEGIN = "// >>> BEGIN gen_menu_theme.py (War Room slider pieces, engine change E3: thumb/arrow width / this factor)"
TEXEL_END = "// <<< END gen_menu_theme.py"
AUTO_BEGIN = "// >>> BEGIN gen_menu_theme.py: the War Room UI colour table (E2)"
AUTO_END = "// <<< END gen_menu_theme.py"
AUTO_ANCHOR = "exec ui/coop_version.cfg\n"


def sh(name):
    return "hzm_th_" + name


# ---------------------------------------------------------------- geometry (virtual 640x480; THEME / IA_PLAN)
TABS = ["VIDEO", "GRAPHICS", "EFFECTS", "AUDIO", "CONTROLS", "GAMEPLAY"]
TAB_X0, TAB_PITCH, TAB_Y, TAB_W, TAB_H = 28, 99, 6, 96, 22
FOOT = {"back": (8, 448, 96, 24), "defaults": (272, 448, 96, 24), "apply": (536, 448, 96, 24)}
SHEET = (34, 42, 606, 424)              # the typed sheet in the desk render (x0 y0 x1 y1)
COLX = {0: 52, 1: 332}
COLW = 256
TOP, TOP_SUB, BOTTOM = 90, 108, 416
SUB_Y, SUB_H, SUB_W, SUB_PITCH = 78, 20, 130, 134
T_PITCH, S_PITCH, ROW_H = 21, 31, 20   # [menu-next2] 24/34 overflowed GRAPHICS once Menu Style + Frame Generation joined (same 22 as Advanced Graphics)
PLATE_W, PLATE_H = 48, 20
SLIDER_X, SLIDER_W, SLIDER_H = fs.SLIDER_X, fs.SLIDER_W, fs.SLIDER_H
ARROW_W, THUMB_W = fs.ARROW_W, fs.THUMB_W
PD_X = gmg.PD_X
CENTRED_RECT = (-249, 0, 1138, 480)     # the 64:27 centred-layout backdrop around the 640x480 frame (noparentclip)
# CONTROLS: the radio's baked plates (theme/station_layouts.py CONTROLS, which the Blender render was built from)
CTL = {"bindlist": (32, 132, 352, 272), "sens": (410, 138, 204, 16),
       "rows": [("m_invert_pitch", 160), ("m_filter", 186), ("cl_run", 212)], "row_x": 408, "row_w": 208,
       "pad": [(268, "in_joystick"), (296, "coop_aimAssist"), (324, None)]}


# ---------------------------------------------------------------- the classic sources, parsed
def urc_blocks(path):
    """[(kind, body_lines)] of every resource, comments stripped (the classic files are hand-made)."""
    lines = [fs.strip_comment(ln).rstrip() for ln in fs.rd(path).replace("\r\n", "\n").split("\n")]
    out, i = [], 0
    while i < len(lines):
        if lines[i].strip() == "resource":
            j = i + 1
            while not lines[j].strip():
                j += 1
            kind = lines[j].strip()
            k = j + 1
            while lines[k].strip() != "{":
                k += 1
            body = []
            k += 1
            while lines[k].strip() != "}":
                if lines[k].strip():
                    body.append(lines[k].strip())
                k += 1
            out.append((kind, body))
            i = k
        i += 1
    return out


def bval(body, key):
    for ln in body:
        m = re.match(r'%s\s+"?([^"]*)"?\s*$' % key, ln, re.I)
        if m:
            return m.group(1)
    return None


def popups(body):
    return [(m.group(1), m.group(2)) for m in (re.match(r'addpopup\s+"MENU"\s+"([^"]*)"\s+command\s+"(.*)"\s*$', ln)
                                               for ln in body) if m]


def linkstrings(body):
    return [ln for ln in body if ln.startswith("linkstring")]


def find(blocks, kind=None, name=None, cvar=None, popup_has=None):
    hits = []
    for k, b in blocks:
        if kind and k != kind:
            continue
        if name is not None and bval(b, "name") != name:
            continue
        if cvar is not None and bval(b, "linkcvar") != cvar:
            continue
        if popup_has is not None and not any(popup_has in c for _l, c in popups(b)):
            continue
        hits.append(b)
    assert len(hits) == 1, ("classic source lookup", kind, name, cvar, popup_has, len(hits))
    return hits[0]


def slider_spec(body, capL, capR, seeds, engdef):
    cv = bval(body, "linkcvar")
    lo, hi = [float(v) for v in bval(body, "setrange").split()]
    d = seeds.get(cv)
    if d is None:
        dv = engdef.get(cv, set())
        d = next(iter(dv)) if len(dv) == 1 else lo
    try:
        d = float(d)
    except ValueError:
        d = lo
    return fs.S(bval(body, "slidertype"), lo, hi, float(bval(body, "stepsize")), min(max(d, lo), hi), capL, capR)


def ctoggle(blocks, cvar, key, caption):
    """a retail CheckBox as a station toggle; its polarity comes from its art (Full Entity Lighting shows CHECKED
    when r_fastentlight is 0: checked_shader = the unchecked art)."""
    body = find(blocks, "CheckBox", cvar=cvar)
    spec = fs.T(0)
    spec["invert"] = "unchecked" in (bval(body, "checked_shader") or "")
    cmds = [ln for ln in body if ln.startswith(("checked_command", "unchecked_command"))]
    if cmds:
        spec["cb_extra"] = cmds
    return (key, "toggle", caption, cvar, spec)


def classic_pd(body_pd, body_val, valcvar):
    """A retail pulldown kept exactly: its popup commands and its readout's linkstrings."""
    return dict(type="classic_pd", popups=popups(body_pd), linkstrings=linkstrings(body_val) if body_val else [],
                display_cvar=valcvar)


# ---------------------------------------------------------------- the station table
def station_pages(seeds, engdef):
    """{tab: [(sub_index_or_None, sub_title, [(col, title, items)])]} + extras (hidden watchers)."""
    T, S = fs.T, fs.S
    V = urc_blocks(VIDEO_URC)
    A = urc_blocks(AUDIO_URC)
    O = urc_blocks(ADVOPT_URC)

    # ---- VIDEO: the classic Video Options rows + the DISPLAY rows of Advanced Graphics (incl. Menu Style)
    res_pd = find(V, "PulldownMenuContainer", popup_has="r_customwidth")
    res = dict(type="res_pd", popups=popups(res_pd))
    dmode = classic_pd(find(V, "PulldownMenuContainer", name="dispmodelist"), find(V, "Label", cvar="ui_displaymode"),
                       "ui_displaymode")
    picmip = classic_pd(find(V, "PulldownMenuContainer", name="texturequalitylist"), find(V, "Label", cvar="r_picmip"),
                        "r_picmip")
    texmode = classic_pd(find(V, "PulldownMenuContainer", popup_has="r_texturemode"), find(V, "Label", cvar="r_texturemode"),
                         "r_texturemode")
    preset = classic_pd(find(V, "PulldownMenuContainer", popup_has="coop_gfxPreset"), find(V, "Label", cvar="coop_gfxPreset"),
                        "coop_gfxPreset")
    rec = dict(find(V, "Button", name="recbutton") and {}, title="RECOMMENDED", cmd=bval(find(V, "Button", name="recbutton"), "stuffcommand"))
    gamma = slider_spec(find(V, "Slider", cvar="r_gamma"), "DARK", "BRIGHT", seeds, engdef)
    fov = slider_spec(find(V, "Slider", cvar="fov"), "NARROW", "WIDE", seeds, engdef)
    display = [it for c, t, items in gmg.ADV_SECTIONS if t == "DISPLAY" for it in items]
    video = [(None, None, [
        (0, "DISPLAY", [("Res", "res_pd", "Resolution", "r_customwidth", res),
                        ("DMode", "classic_pd", "Display Mode", "ui_displaymode", dmode)] + list(display)),
        (1, "PICTURE", [("Preset", "classic_pd", "Quality Preset", "coop_gfxPreset", preset),
                        ("Rec", "action", "Best for this PC", "", rec),
                        ("Picmip", "classic_pd", "Texture Quality", "r_picmip", picmip),
                        ("TexMode", "classic_pd", "Texture Filter", "r_texturemode", texmode),
                        ("Gamma", "slider", "Brightness", "r_gamma", gamma),
                        ("Fov", "slider", "Field of View", "fov", fov)]),
        (1, "WORLD", [ctoggle(V, "cg_marks_add", "Decals", "Wall Decals"),
                      ctoggle(V, "cg_rain", "Weather", "Weather Effects")]),
    ])]

    # ---- GRAPHICS: Advanced Graphics minus DISPLAY (-> VIDEO) + the Advanced Options rows that are not duplicates
    terrain = classic_pd(find(O, "PulldownMenuContainer", name="terrainlist"), find(O, "Label", cvar="ter_error"), "ter_error")
    extra_tex = [ctoggle(O, "r_fastentlight", "FullEnt", "Full Entity Lighting"),
                 ctoggle(O, "r_dynamiclight", "DynLight", "Real Dynamic Lighting")]
    gsec = []
    for col, title, items in gmg.ADV_SECTIONS:
        if title == "DISPLAY":
            continue
        items = list(items)
        if title == "TEXTURES & LIGHTING":
            items += extra_tex
        if title == "GEOMETRY & EFFECTS":
            items += [("Terrain", "classic_pd", "Terrain Detail", "ter_error", terrain)]
        if title == "WATER & WEATHER":
            col = 1
        gsec.append((col, title, items))
    graphics = [(None, None, gsec)]

    # ---- EFFECTS: Post-FX 1-4 as sub-tabs; FXAA is GRAPHICS > Anti-Aliasing (same cvar, one control)
    fx_titles = ["IMAGE", "COLOR & AO", "WEATHER & LENS", "FEEDBACK"]    # the game's own spelling (COLOR GRADE)
    effects = []
    for i, page in enumerate(gmg.PFX_PAGES):
        secs = []
        for col, title, items in page[5]:
            # [2026-12-03] WATER & REFLECTIONS (added to Post-FX page 3 on 2026-11-11/13, after this radio's art was
            # rendered with every cell of that page in use) is the GRAPHICS radio's third page, REFLECTIONS, instead
            # (gen_menu_radioset.water_page)
            if title == "WATER & REFLECTIONS":
                continue
            items = [it for it in items if it[3] != "r_ppFXAA"]
            secs.append((col, title, items))
        effects.append((i, fx_titles[i], secs))

    # ---- AUDIO: the classic Audio Options rows + the two SOUND rows of Field Settings
    def vol(cv, label, key):
        return (key, "slider", label, cv, slider_spec(find(A, "Slider", cvar=cv), "QUIET", "LOUD", seeds, engdef))
    spk = classic_pd(find(A, "PulldownMenuContainer", popup_has="s_speaker_type"), find(A, "Label", cvar="s_speaker_type"),
                     "s_speaker_type")
    khz = classic_pd(find(A, "PulldownMenuContainer", popup_has="s_khz"), find(A, "Label", cvar="s_khz"), "s_khz")
    dev = classic_pd(find(A, "PulldownMenuContainer", name="outputdevicelist"), find(A, "Label", cvar="s_openaldevice"),
                     "s_openaldevice")
    sound_rows = [it[:5] for c, t, items in fs.SETTINGS_SECTIONS if t == "SOUND" for it in items]
    audio = [(None, None, [
        (0, "VOLUME", [vol("s_volume", "Master", "Master"), vol("s_musicvolume", "Music", "Music"),
                       vol("s_sfxvolume", "Effects", "Sfx"), vol("s_ambientvolume", "Ambience", "Amb"),
                       vol("s_dialogscale", "Dialogue", "Dlg")]),
        (1, "OUTPUT", [("Spk", "classic_pd", "Speakers", "s_speaker_type", spk),
                       ("Khz", "classic_pd", "Sound Quality", "s_khz", khz),
                       ("Dev", "classic_pd", "Output Device", "s_openaldevice", dev)]),
        (1, "COMBAT SOUND", sound_rows),
    ])]

    # ---- GAMEPLAY: Field Settings (minus SOUND -> AUDIO, Heat Haze -> EFFECTS) + the Advanced Options HUD rows
    viewm = classic_pd(find(O, "PulldownMenuContainer", popup_has="cg_drawviewmodel"), find(O, "Label", cvar="cg_drawviewmodel"),
                       "cg_drawviewmodel")
    xsize = slider_spec(find(O, "Slider", cvar="cg_crosshairSize"), "SMALL", "LARGE", seeds, engdef)
    fsec = {t: [it[:5] for it in items if it[3] not in ("r_ppHeatHaze", "cg_hzmObjPanel", "coop_ammoHud")] for c, t, items in fs.SETTINGS_SECTIONS}
    screen = [ctoggle(O, "ui_console", "Console", "Console"),
              ctoggle(O, "g_subtitle", "Subtitles", "Subtitles"),
              ctoggle(O, "ui_weaponsbar", "WeapBar", "Weapons Bar"),
              ctoggle(O, "ui_crosshair", "Xhair", "Crosshair"),
              ("XhairSz", "slider", "Crosshair Size", "cg_crosshairSize", xsize),
              ("ViewModel", "classic_pd", "View Model", "cg_drawviewmodel", viewm)]
    gameplay = [(0, "FIELD", [(0, "VISUAL EFFECTS", fsec["VISUAL EFFECTS"]), (1, "CAMERA & WEAPON", fsec["CAMERA & WEAPON"])]),
                (1, "HUD & SCREEN", [(0, "HUD & FEEDBACK", fsec["HUD & FEEDBACK"]), (1, "SCREEN", screen)])]

    return {"VIDEO": video, "GRAPHICS": graphics, "EFFECTS": effects, "AUDIO": audio, "GAMEPLAY": gameplay}


SUBTITLES = {
    "VIDEO": "Your screen. Resolution, display mode and texture rows apply when you press APPLY.",
    "GRAPHICS": "Textures, lighting, effects and water. APPLY briefly reloads the picture for some rows.",
    "EFFECTS": "* = applies after APPLY or the next map",
    "AUDIO": "Volumes apply live. Sound quality and speakers apply on APPLY.",
    "CONTROLS": "",
    "GAMEPLAY": "Your game, on any server. Changes show at once.",
}
FOOTNOTE = "BACK undoes this visit's changes. APPLY keeps them."

# ---------------------------------------------------------------- widget model + emitter
def W(name, kind, rect, **kw):
    d = dict(name=name, kind=kind, rect=tuple(int(round(v)) for v in rect))
    d.update(kw)
    return d


def c4(c):
    return "%.2f %.2f %.2f %.2f" % tuple(c)


def emit(w):
    L = ["resource", w["kind"], "{", '\tname "%s"' % w["name"]]
    if w.get("dontlocalize"):
        L.append("\tdontlocalize")
    if w.get("title") is not None and w["kind"] != "PulldownMenuContainer":
        L.append('\ttitle "%s"' % w["title"])
    if w["kind"] == "PulldownMenuContainer":
        L.append('\ttitle "list"')
    L.append("\trect %d %d %d %d" % w["rect"])
    L.append("\tfgcolor " + c4(w.get("fg", WHITE)))
    L.append("\tbgcolor " + c4(w.get("bg", CLEAR)))
    L.append('\tborderstyle "%s"' % w.get("border", "NONE"))
    if w.get("shader"):
        L.append('\tshader "%s"' % w["shader"])
    if w.get("hovershader"):
        L.append('\thovershader "%s"' % w["hovershader"])
    if w.get("font"):
        L.append('\tfont "%s"' % w["font"])
    if w.get("align"):
        L.append("\ttextalign " + w["align"])
    if w.get("gate"):
        L.append('\tenabledcvar "%s"' % w["gate"])
    if w.get("noparentclip"):
        L.append("\tnoparentclip")
    if w.get("linkcvar"):
        L.append('\tlinkcvar "%s"' % w["linkcvar"])
    L += ["\t" + x for x in w.get("raw", [])]
    L.append("}")
    return L


def gate(*parts):
    return " ".join(p for p in parts if p)


def label(name, rect, g, **kw):
    return W(name, "Label", rect, gate=g, **kw)


def text(name, rect, t, font, fg, align, g, **kw):
    return W(name, "Label", rect, title=t, font=font, fg=fg, align=align, gate=g, dontlocalize=True, **kw)


def art(name, rect, piece, g, **kw):
    return W(name, "Label", rect, shader=sh(piece), gate=g, fg=WHITE, **kw)


def key_button(name, rect, title, cmd, g, primary=False, sound="sound/menu/apply.wav", font="facfont-20", fg=CREAM):
    """the bakelite key: art Label (normal) + a transparent Button carrying the title and the lit hover art.
    The Button has NO shader, so its hover art draws untinted (UIWidget::Display sets white before the hover pass)
    and its own title is drawn after it (UIButton::Draw)."""
    base = "btn_pri" if primary else "btn"
    return [art(name + "Art", rect, base, g),
            W(name, "Button", rect, title=title, font=font, fg=fg, hovershader=sh(base + "_h"), gate=g,
              raw=['clicksound "%s"' % sound, 'stuffcommand "%s"' % cmd])]


def lit_key(name, rect, title, g, font="facfont-20", primary=False):
    base = "btn_pri" if primary else "btn"
    return [art(name + "Art", rect, base + "_h", g), text(name, rect, title, font, AMBER, "center", g)]


# ---------------------------------------------------------------- rows (the DOSSIER sheet recipe, art version)
def lay(sections, top):
    rows, heads, bottoms = [], [], {}
    for col, title, items in sections:
        y = bottoms.get(col, top - 8) + 8
        heads.append((col, title, y))
        ry = y + 24
        for it in items:
            rows.append((col, ry) + tuple(it[:5]))
            tall = it[1] == "slider"
            bottoms[col] = ry + (32 if tall else ROW_H)
            ry += S_PITCH if tall else T_PITCH
    return rows, heads, bottoms


def pd_value_body(key, spec):
    """value readout lines for a pulldown readout Label."""
    out = ['linkcvar "%s"' % spec["display_cvar"]]
    if spec["type"] == "pulldown":
        for o in spec["options"]:
            out.append('linkstring %s "%s"' % (fs.num(o[1]), o[0]))
        for val, lab in spec.get("aliases", []):
            out.append('linkstring %s "%s"' % (fs.num(val), lab))
    else:
        out += spec["linkstrings"]
    return out


def pd_popups(spec):
    if spec["type"] == "pulldown":
        out = []
        for o in spec["options"]:
            verb = "set" if gmg.is_test(spec) else "seta"
            cmds = ["%s %s %s" % (verb, cv, fs.num(o[1])) for cv in spec["set_cvars"]]
            if gmg.opt_extra(o):
                cmds.append(gmg.opt_extra(o))
            # a value the menus no longer offer keeps its knob position but runs the replacement (gen_menu_graphics ROOM)
            out.append((o[0], spec.get("radio_cmd", {}).get(o[1], " ; ".join(cmds))))
        return out
    return spec["popups"]


def page_rows(p, sections, top, g):
    """-> (decor widgets, interactive widgets, cvars linked, commands)."""
    rows, heads, bottoms = lay(sections, top)
    dec, inter = [], []
    for col, title, y in heads:
        tag = re.sub(r"[^A-Za-z]", "", title.title())
        x = COLX[col]
        dec.append(text(p + "hdr" + tag, (x, y - 2, COLW, 20), title, "facfont-20", RUST, "left", g))
        dec.append(label(p + "rule" + tag, (x, y + 19, COLW, 1), g, bg=RUST))
        dec.append(label(p + "rul2" + tag, (x, y + 21, COLW, 1), g, bg=RULE_FAINT))
    for col, y, key, kind, txt, cvar, spec in rows:
        x = COLX[col]
        k = p + key
        hh = 32 if kind == "slider" else ROW_H
        dec.append(label(k + "Ln", (x + 4, y + hh + 1, COLW - 4, 1), g, bg=RULE_FAINT))
        if kind == "toggle":
            px = x + COLW - PLATE_W
            dec.append(text(k + "Lbl", (x + 8, y, COLW - PLATE_W - 10, ROW_H), txt, "facfont-20", INK, "left", g))
            on_g, off_g = (("!" + cvar), cvar) if spec.get("invert") else (cvar, "!" + cvar)
            dec.append(art(k + "On", (px, y, PLATE_W, PLATE_H), "tog_on", gate(g, on_g)))
            dec.append(art(k + "Off", (px, y, PLATE_W, PLATE_H), "tog_off", gate(g, off_g)))
            dec.append(text(k + "OnT", (px + 14, y, PLATE_W - 16, 20), "ON", "facfont-20", AMBER, "center", gate(g, on_g)))
            dec.append(text(k + "OffT", (px + 14, y, PLATE_W - 16, 20), "OFF", "facfont-20", OFFTXT, "center",
                            gate(g, off_g)))
            raw = ['linkcvar "%s"' % cvar, 'checked_shader "%s"' % fs.ROW_SHADER, 'unchecked_shader "%s"' % fs.ROW_SHADER]
            raw += spec.get("cb_extra", [])
            inter.append(W(k + "Cb", "CheckBox", (x, y, COLW, ROW_H), fg=WHITE, bg=CLEAR, gate=g, raw=raw))
        elif kind == "action":
            # [menu-next2] a row that runs a command (RECOMMENDED): caption + a bakelite key on the right
            dec.append(text(k + "Lbl", (x + 8, y, COLW - 130, ROW_H), txt, "facfont-20", INK, "left", g))
            inter += key_button(k, (x + COLW - 118, y, 118, ROW_H), spec["title"], spec["cmd"], g, font="verdana-14wr",
                                sound=spec.get("sound", "sound/menu/apply.wav"))
        elif kind == "slider":
            dec.append(text(k + "Lbl", (x + 8, y, SLIDER_X - 12, ROW_H), txt, "facfont-20", INK, "left", g))
            pos = (spec["default"] - spec["lo"]) / float(spec["hi"] - spec["lo"])
            cx = x + SLIDER_X + ARROW_W + THUMB_W / 2.0 + (SLIDER_W - 2 * ARROW_W - THUMB_W) * pos
            # the shipped default: a rust tick just above the scale (clear of the LOW/HIGH captions under it)
            dec.append(label(k + "Notch", (round(cx - 1), y - 3, 2, 5), g, bg=RUST))   # touches the scale (review)
            dec.append(text(k + "CapL", (x + SLIDER_X, y + 20, 70, 12), spec["capL"], "verdana-12wr", MUTED, "left", g))
            dec.append(text(k + "CapR", (x + SLIDER_X + SLIDER_W - 70, y + 20, 70, 12), spec["capR"], "verdana-12wr", MUTED,
                            "right", g))
            raw = ['thumbshader "%s" "%s"' % (sh("sl_thumb"), sh("sl_thumb_p")),
                   'leftshader "%s" "%s"' % (sh("sl_left"), sh("sl_left_p")),
                   'rightshader "%s" "%s"' % (sh("sl_right"), sh("sl_right_p")),
                   'linkcvar "%s"' % cvar, "slidertype " + spec["type"],
                   "setrange %s %s" % (fs.num(spec["lo"]), fs.num(spec["hi"])), "stepsize " + fs.num(spec["step"])]
            inter.append(W(k + "Sl", "Slider", (x + SLIDER_X, y + 2, SLIDER_W, SLIDER_H), fg=WHITE, bg=CLEAR,
                           shader=sh("sl_track"), gate=g, raw=raw))
        else:   # pulldown / classic_pd / res_pd: printed entry box + chevron tab + readout + transparent pulldown
            dec.append(text(k + "Lbl", (x + 8, y, PD_X - 12, ROW_H), txt, "facfont-20", INK, "left", g))
            dx, dw = x + PD_X, COLW - PD_X
            dec.append(label(k + "Well", (dx, y + 1, dw, 18), g, bg=WELL, border="INDENT_BORDER"))
            dec.append(label(k + "Chev", (dx + dw - 16, y + 3, 14, 14), g, bg=CHEV))
            dec.append(text(k + "ChevT", (dx + dw - 16, y + 3, 14, 14), "6", "marlett", CREAM, "center", g))
            if kind == "res_pd":
                # "1920 x 1080": the two readouts double as Menu::CheckRestart watchers (latched)
                dec.append(W(k + "W", "Label", (dx + 2, y + 2, (dw - 18) // 2 - 8, 16), fg=INK, font="verdana-12wr",
                             align="right", gate=g, linkcvar="r_customwidth"))
                dec.append(text(k + "X", (dx + (dw - 18) // 2 - 6, y + 2, 12, 16), "x", "verdana-12wr", INK, "center", g))
                dec.append(W(k + "H", "Label", (dx + (dw - 18) // 2 + 6, y + 2, (dw - 18) // 2 - 8, 16), fg=INK,
                             font="verdana-12wr", align="left", gate=g, linkcvar="r_customheight"))
            else:
                body = pd_value_body(k, spec)
                dec.append(W(k + "Val", "Label", (dx + 2, y + 2, dw - 20, 16), fg=INK, font="verdana-12wr", align="center",
                             gate=g, raw=body))
            praw = ['menushader "MENU" "textures/mohmenu/trans_click"', 'selmenushader "MENU" "textures/mohmenu/trans_click"']
            for lab, cmd in pd_popups(spec):
                praw.append('addpopup "MENU" "%s" command "%s"' % (lab, cmd))
            inter.append(W(k + "Pd", "PulldownMenuContainer", (dx - 2, y - 1, dw + 4, T_PITCH - 1), fg=WHITE, bg=CLEAR, gate=g,
                           raw=praw, popups=pd_popups(spec)))
    return dec, inter, rows, bottoms


def sub_tabs(p, titles, cv, g):
    out = []
    for i, t in enumerate(titles):
        r = (COLX[0] + i * SUB_PITCH, SUB_Y, SUB_W, SUB_H)
        out += lit_key("%sSub%d" % (p, i), r, t, gate(g, "%s==%d" % (cv, i)))
        out += key_button("%sSubB%d" % (p, i), r, t, "set %s %d" % (cv, i), gate(g, "%s!=%d" % (cv, i)),
                          sound="sound/menu/scroll.wav")
    return out


# ---------------------------------------------------------------- the station
def station(seeds, engdef):
    pages = station_pages(seeds, engdef)
    W_ = []
    inter_all = []
    desk = gate(WR, "%s!=4" % TABCV)
    radio = gate(WR, "%s==4" % TABCV)
    # backdrops: a 64:27 render at uniform scale (centred layout), the stretched-frame render otherwise
    W_.append(art("wrBdDeskC", CENTRED_RECT, "bd_desk_c", gate(desk, "ui_menuCenter"), noparentclip=True))
    W_.append(art("wrBdDeskS", (0, 0, 640, 480), "bd_desk_s", gate(desk, "!ui_menuCenter")))
    W_.append(art("wrBdRadioC", CENTRED_RECT, "bd_radio_c", gate(radio, "ui_menuCenter"), noparentclip=True))
    W_.append(art("wrBdRadioS", (0, 0, 640, 480), "bd_radio_s", gate(radio, "!ui_menuCenter")))
    # the tab row
    for i, t in enumerate(TABS):
        r = (TAB_X0 + i * TAB_PITCH, TAB_Y, TAB_W, TAB_H)
        W_ += lit_key("wrTab%d" % i, r, t, gate(WR, "%s==%d" % (TABCV, i)))
        # [menu-next2] the ACTIVE tab keeps a (transparent, click = no-op) Button named tab*: the pad's LB / RB (UIWindowManager::
        # PadTab) finds the current tab by the cursor / last pick among the tab* buttons, so the active one must be among them
        W_.append(W("tabWrA%d" % i, "Button", r, fg=CLEAR, gate=gate(WR, "%s==%d" % (TABCV, i)),
                    raw=['clicksound "sound/menu/scroll.wav"', 'stuffcommand "set %s %d"' % (TABCV, i)]))
        W_ += key_button("tabWr%d" % i, r, t, "set %s %d" % (TABCV, i), gate(WR, "%s!=%d" % (TABCV, i)),
                         sound="sound/menu/scroll.wav")
    defaults_cfgs = {}
    for ti, tab in enumerate(TABS):
        p = "wr%s_" % tab[0] if tab != "GAMEPLAY" else "wrP_"
        if tab == "GRAPHICS":
            p = "wrG_"
        g = gate(WR, "%s==%d" % (TABCV, ti))
        if tab == "CONTROLS":
            dec, inter, cvars = controls_page(p, g)
            W_ += dec + inter
            inter_all += inter
            defaults_cfgs[tab] = ("controls", cvars)
            continue
        W_.append(text(p + "Title", (52, 46, 200, 22), tab, "facfont-20", INK, "left", g))
        subs = pages[tab]
        has_sub = subs[0][0] is not None
        if has_sub:
            W_.append(text(p + "Sub", (256, 52, 332, 12), SUBTITLES[tab], "verdana-12wr", MUTED, "right", g))
            W_.append(label(p + "TRule", (52, 70, 536, 1), g, bg=RUST))
            cv = FXCV if tab == "EFFECTS" else PLAYCV
            W_ += sub_tabs(p, [s[1] for s in subs], cv, g)
        else:
            W_.append(label(p + "TRule", (52, 70, 536, 1), g, bg=RUST))
            W_.append(text(p + "Sub", (52, 74, 536, 12), SUBTITLES[tab], "verdana-12wr", MUTED, "left", g))
        W_.append(text(p + "Foot", (52, 406, 536, 12), FOOTNOTE, "verdana-12wr", MUTED, "right", g))
        cvars = []
        inters = []
        for si, stitle, sections in subs:
            sg = g if si is None else gate(g, "%s==%d" % (FXCV if tab == "EFFECTS" else PLAYCV, si))
            sp = p if si is None else "%s%d" % (p, si)
            dec, inter, rows, bottoms = page_rows(sp, sections, TOP_SUB if has_sub else TOP, sg)
            W_ += dec
            inters += inter
            for b in bottoms.values():
                assert b <= BOTTOM - 10, ("page overflows the sheet", tab, stitle, b)
            cvars += [(r[5], r[6], r[3]) for r in rows]
        W_ += inters
        inter_all += inters
        defaults_cfgs[tab] = (tab.lower(), cvars)
    # hidden watchers: cvars a pulldown command sets besides the one its readout shows, so BACK (RestoreCVars) and
    # APPLY (CheckRestart) see them (the classic Video Options trick, dm_fs_watch / dm_dfs_watch / "Hidden" r_mode)
    for i, cv in enumerate(["r_mode", "r_fullscreen", "r_desktopfullscreen", "r_noborder", "m_pitch", "vss_maxcount",
                            "ter_maxlod", "ter_maxtris"]):
        W_.append(W("wrWatch%d" % i, "Label", (0, 0, 1, 1), fg=CLEAR, gate=WR, linkcvar=cv))
    # footer, same three places on every tab (retail Controls positions)
    for ti, tab in enumerate(TABS):
        g = gate(WR, "%s==%d" % (TABCV, ti))
        p = "wrF%d" % ti
        W_ += key_button(p + "Back", FOOT["back"], "BACK", "popmenu 1", g, sound="sound/menu/back.wav")
        W_ += key_button(p + "Def", FOOT["defaults"], "DEFAULTS", defaults_cmd(tab), g)
        W_ += key_button(p + "Apply", FOOT["apply"], "APPLY", "ui_checkrestart ; popmenu 0", g, primary=True)
    return W_, defaults_cfgs


def defaults_cmd(tab):
    c = "exec coop_mod/cfg/coop_wr_%sdefaults.cfg" % tab.lower()
    if tab == "AUDIO":
        c += " ; s_setdevice -1"           # the classic Audio DEFAULT's device reset
    return c


def controls_page(p, g):
    """The radio: the bind list in the bezel, mouse + gamepad on the right (plates baked into the render)."""
    dec, inter, cvars = [], [], []
    C = urc_blocks(COOPCTL_URC)
    # E4 look keywords go on the WIDGET, before `filename` (Filename() builds the cells). Never in the BIND file: the
    # bind loader THROWS on a keyword the exe does not know and kills the boot (menusys run 2026-10-04); an unknown .urc
    # keyword is ignored, so an exe without E4 draws this list with the retail header offset instead.
    dec.append(W(p + "bindlist", "FakkBindList", CTL["bindlist"], title="BindList", fg=(0, 0, 0, 1), gate=g,
                 raw=["bindheaderfix 1", "filename ui/hzm_bind.scr"]))
    # mouse speed: the retail Controls slider (sensitivity 1..20 step 1)
    sx, sy, sw, shh = CTL["sens"]
    inter.append(W(p + "SensSl", "Slider", CTL["sens"], fg=WHITE, bg=CLEAR, shader=sh("sl_track"), gate=g,
                   raw=['thumbshader "%s" "%s"' % (sh("sl_thumb"), sh("sl_thumb_p")),
                        'leftshader "%s" "%s"' % (sh("sl_left"), sh("sl_left_p")),
                        'rightshader "%s" "%s"' % (sh("sl_right"), sh("sl_right_p")),
                        'linkcvar "sensitivity"', "slidertype float", "setrange 1 20", "stepsize 1"]))
    cvars.append(("sensitivity", None, "slider"))
    extra = {"m_invert_pitch": ['checked_command "set m_pitch -0.022"', 'unchecked_command "set m_pitch 0.022"']}
    for cv, y in CTL["rows"]:
        px = CTL["row_x"] + CTL["row_w"] - PLATE_W
        dec.append(art(p + cv + "On", (px, y, PLATE_W, PLATE_H), "tog_on", gate(g, cv)))
        dec.append(art(p + cv + "Off", (px, y, PLATE_W, PLATE_H), "tog_off", gate(g, "!" + cv)))
        dec.append(text(p + cv + "OnT", (px + 14, y, PLATE_W - 16, 20), "ON", "facfont-20", AMBER, "center", gate(g, cv)))
        dec.append(text(p + cv + "OffT", (px + 14, y, PLATE_W - 16, 20), "OFF", "facfont-20", OFFTXT, "center",
                        gate(g, "!" + cv)))
        raw = ['linkcvar "%s"' % cv, 'checked_shader "%s"' % fs.ROW_SHADER, 'unchecked_shader "%s"' % fs.ROW_SHADER] + extra.get(cv, [])
        inter.append(W(p + cv + "Cb", "CheckBox", (CTL["row_x"], y, CTL["row_w"], ROW_H), fg=WHITE, bg=CLEAR, gate=g, raw=raw))
        cvars.append((cv, None, "toggle"))
    # gamepad keys: the coop_controls buttons, same commands
    def b(name):
        body = find(C, "Button", name=name)
        return bval(body, "title"), bval(body, "stuffcommand"), bval(body, "clicksound")
    # [menu-next2] the shipped pad block (v1.10.33): GAMEPAD IN GAME = AUTO / OFF / ON (in_padGame -1 / 0 / 1), AIM ASSIST,
    # LOOK SPEED, and AIM / SENSITIVITY. Lit state from in_padGame (<0 AUTO, ==0 OFF, >0 ON); OFF has two keys (one per side).
    PADK = [("btnEnable", 470, 42, "in_padGame<0", ["in_padGame>=0"]),
            ("btnDisable", 516, 54, "in_padGame>=0 in_padGame<1", ["in_padGame<0", "in_padGame>0"]),
            ("btnOn", 574, 42, "in_padGame>0", ["in_padGame<=0"])]
    for name, x, w, lit, inverses in PADK:
        t, cmd, snd = b(name)
        r = (x, 268, w, 20)
        dec += lit_key(p + name + "L", r, t, gate(g, lit), font="verdana-14wr")
        for i, inv in enumerate(inverses):
            inter += key_button(p + name + ("" if i == 0 else str(i)), r, t, cmd, gate(g, inv), sound=snd, font="verdana-14wr")
    rows = [(296, [("btnAAOn", "coop_aimAssist", 472, 70), ("btnAAOff", "!coop_aimAssist", 546, 70)]),
            (324, [("btnLookSlow", None, 470, 42), ("btnLookNorm", None, 516, 54), ("btnLookFast", None, 574, 42)]),
            (349, [("btnAim", None, 412, 200)])]   # the radio's pad card moved to y 374 (station_layouts.py) to make room
    for y, keys in rows:
        for name, state, x, w in keys:
            t, cmd, snd = b(name)
            r = (x, y, w, 20)
            font = "verdana-14wr"
            if state:
                dec_lit = lit_key(p + name + "L", r, t, gate(g, state), font=font)
                dec += dec_lit
                inv = state[1:] if state.startswith("!") else "!" + state
                inter += key_button(p + name, r, t, cmd, gate(g, inv), sound=snd, font=font)
            else:
                inter += key_button(p + name, r, t, cmd, g, sound=snd, font=font)
    return dec, inter, cvars


# ---------------------------------------------------------------- generated files
INC_HEADER = """\
// GENERATED by docs/tools/gen_menu_theme.py - DO NOT HAND-EDIT. Change the tables (gen_menu_graphics.py,
// gen_menu_fieldsettings.py, or the classic .urc a row is parsed from), run `build`; `check` must pass.
// The War Room OPTIONS station: its own menu, opened by the remastered room's OPTIONS hotspot (ui/main.urc twin
// hzm_options_door); Classic keeps ui/options_main.urc untouched. Six tabs as stacked pages, each widget gated by its
// tab (ui_hzmOptTab 0..5: VIDEO GRAPHICS EFFECTS AUDIO CONTROLS GAMEPLAY; sub-tabs ui_hzmFxTab / ui_hzmPlayTab). One menu
// on purpose: `popmenu 0 ; pushmenu X` cannot switch menus (PopMenu locks the manager), and one menu lets BACK
// (popmenu 1) and APPLY (ui_checkrestart) cover every tab. A gated-off widget draws nothing and is click-transparent.
// Art: textures/mohmenu/hzm_theme (scripts/hzm_theme.shader). Recipes: an art Label + a transparent Button carrying the
// title and the lit hover art; toggles = ON/OFF plate art gated by the cvar + a clear whole-row CheckBox; sliders = the
// rendered brass scale (thumb/arrow widths via ui/hd_texel_scale.cfg, E3); pulldowns = a printed entry box + readout +
// a transparent PulldownMenuContainer (popup colours: E2)."""


def emit_station_menu(widgets):
    out = INC_HEADER.splitlines() + ['menu "hzm_options" 640 480 NONE 0', "bgcolor 0 0 0 1", "borderstyle NONE",
                                     "bgfill 0 0 0 1", "fullscreen 1", "virtualres 1", ""]
    for w in widgets:
        out += emit(w)
    out.append("end.")
    return "\n".join(out) + "\n"


def classic_base_options_main(text):
    """options_main.urc minus every line this generator adds (the classic file as shipped)."""
    t = text.replace("\r\n", "\n")
    if INC_BEGIN in t:
        a = t.index(INC_BEGIN)
        b = t.index(INC_END, a) + len(INC_END) + 1
        t = t[:a] + t[b:]
    return "\n".join(ln for ln in t.split("\n") if CLASSIC_MARK not in ln)


def themed_options_main(base):
    """Gate every classic Button off in the War Room (one marked line each) and include the station before end."""
    lines = base.split("\n")
    out, i = [], 0
    nb = 0
    while i < len(lines):
        out.append(lines[i])
        if lines[i].strip() == "Button" and i > 0 and lines[i - 1].strip() == "resource":
            # copy through the opening brace, then add the gate as the first field
            j = i + 1
            while lines[j].strip() != "{":
                out.append(lines[j])
                j += 1
            out.append(lines[j])
            out.append('enabledcvar "%s" %s' % (CL, CLASSIC_MARK))
            nb += 1
            i = j
        i += 1
    t = "\n".join(out)
    k = t.rindex("end.")
    t = t[:k] + INC_BEGIN + "\ninclude \"%s\"\n" % INC_REL + INC_END + "\n" + t[k:]
    return t, nb


def emit_bind():
    """ui/BIND.SCR's items with the War Room look, in RETAIL keywords only (bindlistener::Load throws "invalid token"
    on anything else and the boot dies - TRAPS). The cells draw the retail strip art TINTED by the foreground colour
    and print their text in the BACKGROUND colour (uibindlist.cpp), so: fg = the strip, bg = the text."""
    src = fs.rd(BIND).replace("\r\n", "\n")
    items = [ln for ln in src.split("\n") if ln.strip().startswith("binditem")]
    head = [
        "// GENERATED by docs/tools/gen_menu_theme.py - DO NOT HAND-EDIT. The War Room CONTROLS tab's bind list",
        "// (ui/hzm_options.inc, widget wrC_bindlist). The bind items are ui/BIND.SCR's. RETAIL KEYWORDS ONLY: the",
        "// loader throws on any other and the game does not start. Cells: fg colour tints the strip, bg colour is the text.",
        'header 1 "Action"', 'header 2 "Primary"', 'header 3 "Alternate"', "",
        "bind_width %d" % CTL["bindlist"][2], "bind_height %d" % CTL["bindlist"][3],
        "bind_fillwidth 3", "bind_commandwidth 142", "bind_commandheight 18",
        # the Alternate column carries the gamepad names (PAD0_RIGHTSHOULDER): widest last (review - they clipped)
        "bind_primarykeywidth 64", "bind_primarykeyheight 18", "bind_alternatekeywidth 124", "bind_alternatekeyheight 18",
        "", "align centerx centery", "",
        "titleforegroundcolor 0.30 0.22 0.12 1", "titlebackgroundcolor 0.93 0.88 0.74 1",
        "activebordercolor 0.98 0.78 0.28 1", "activeforegroundcolor 0.98 0.78 0.28 1", "activebackgroundcolor 0.16 0.09 0.03 1",
        "inactiveforegroundcolor 0.90 0.84 0.66 1", "inactivebackgroundcolor 0.16 0.09 0.03 1",
        "highlightforegroundcolor 0.98 0.86 0.55 1", "highlightbackgroundcolor 0.16 0.09 0.03 1",
        "selectforegroundcolor 0.42 0.22 0.06 1", "selectbackgroundcolor 0.98 0.93 0.80 1", "",
        "changesound sound/null.wav", "activesound sound/menu/scroll.wav", "entersound  sound/menu/apply.wav", ""]
    return "\n".join(head + items) + "\n"


def emit_shader():
    L = ["// HZM War Room menu theme. GENERATED by docs/tools/gen_menu_theme.py - DO NOT HAND-EDIT.",
         "// Retail mohmenu.shader idiom (nomipmaps, nopicmip, clampMap, blend), as scripts/hzm_room.shader.", ""]
    # *_p: the slider's PRESSED art, the same image under its own name - with one shader for both states
    # UISlider::Draw takes the Draw3DBox branch and the arrow art comes out tinted black (menusys run 2026-10-04)
    pressed = {k + "_p": PIECES[k] for k in ("sl_thumb", "sl_left", "sl_right")}
    for stem, f in sorted(list(BACKDROPS.items()) + list(PIECES.items()) + list(pressed.items())):
        L += [sh(stem), "{", "   nomipmaps", "   nopicmip", "   cull none", "   force32bit", "   surfaceparm nolightmap",
              "   {", "      clampMap %s%s" % (TEXREL, f), "      rgbgen global",
              "      blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA", "   }", "}", ""]
    # the trimmed War Room text faces draw from the SAME atlases as verdana-12/14 (scripts/coop_fonts_hi3x.shader)
    for base in ("verdana-12", "verdana-14"):
        L += ["gfx/fonts/%swr@3x" % base, "{", "\tnopicmip", "\tnomipmaps", "\t{", "\t\tmap gfx/fonts/%s@3x.tga" % base,
              "\t\tblendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA", "\t\trgbGen identity", "\t}", "}", ""]
    return "\n".join(L)


class WrFont(fs.Font):
    """verdana-NNwr: the shipped @3x verdana metrics with each glyph cell trimmed to its ink + <= 0.75 unit bearing
    (theme/wr_font.py). RitualFont has no kerning; a location is both the atlas rect and the advance."""
    BEARING = 0.75

    def __init__(self, base):
        from PIL import Image
        fs.Font.__init__(self, base)
        self.base = base
        self.src = fs.rd(os.path.join(MOD, "fonts", base + "@3x.RitualFont"))
        atlas = Image.open(os.path.join(os.environ.get("HZM_BASE_MOD", MOD), "gfx", "fonts", base + "@3x.tga")).convert("RGBA")   # *.tga are gitignored: not in a worktree
        aspect = float(re.search(r"aspect\s+([\d.]+)", self.src).group(1))
        Wd, Hd = atlas.size
        k = Wd / 256.0
        alpha = atlas.split()[3]
        locs = []
        for (px, py, pw, ph) in self.locs:
            if pw <= 0 or ph <= 0:
                locs.append((px, py, pw, ph))
                continue
            x0, x1 = int(round(px * k)), int(round((px + pw) * k))
            y0, y1 = int(round(py * aspect * Hd / 256.0)), int(round((py + ph) * aspect * Hd / 256.0))
            bb = alpha.crop((x0, y0, max(x0 + 1, x1), max(y0 + 1, y1))).getbbox()
            if not bb:
                locs.append((px, py, pw, ph))
                continue
            bl, br = bb[0] / k, (x1 - x0 - bb[2]) / k
            nl, nr = min(bl, self.BEARING), min(br, self.BEARING)
            locs.append((px + (bl - nl), py, pw - (bl - nl) - (br - nr), ph))
        self.locs = locs

    def text(self):
        t = self.src.replace("\r\n", "\n")
        a = t.index("locations")
        head = t[:a]
        rows, line = [], []
        for i, (x, y, w, h) in enumerate(self.locs):
            line.append("{ %.8f %.8f %.8f %.8f }" % (x, y, w, h))
            if len(line) == 3:
                rows.append(" ".join(line) + " ")
                line = []
        if line:
            rows.append(" ".join(line) + " ")
        return head + "locations {\n" + "\n".join(rows) + "\n}\n"


def emit_texel(cur):
    t = cur.replace("\r\n", "\n")
    if TEXEL_BEGIN in t:
        a = t.index(TEXEL_BEGIN)
        b = t.index(TEXEL_END, a) + len(TEXEL_END) + 1
        t = t[:a] + t[b:]
    if not t.endswith("\n"):
        t += "\n"
    return t + TEXEL_BEGIN + "\n" + "".join("%s %s\n" % (n, s) for n, s, _w in HD) + TEXEL_END + "\n"


def emit_theme_cfg():
    vals = " ".join("%g %g %g %g" % c for _n, c in THEME_COLORS)
    return "\n".join([
        "// HZM War Room menu theme - the War Room column of the engine UI colour table (engine change E2, uilib/uitheme.h).",
        "// GENERATED by docs/tools/gen_menu_theme.py - DO NOT HAND-EDIT. Read only while ui_menuRoom > 0 (Menu Style",
        "// = Remastered); Classic draws the engine's own constants. Slot order: " + " ".join(n for n, _c in THEME_COLORS),
        'set ui_themeColors "%s"' % vals, ""])


def emit_autoexec(cur):
    t = cur.replace("\r\n", "\n") if "\r\n" not in cur else cur
    nl = "\r\n" if "\r\n" in cur else "\n"
    blk = AUTO_BEGIN + nl + "exec coop_mod/cfg/coop_theme.cfg" + nl + AUTO_END + nl
    if AUTO_BEGIN in t:
        a = t.index(AUTO_BEGIN)
        b = t.index(AUTO_END, a) + len(AUTO_END) + len(nl)
        t = t[:a] + t[b:]
    anchor = AUTO_ANCHOR.replace("\n", nl)
    assert t.count(anchor) == 1, "autoexec anchor not found exactly once"
    return t.replace(anchor, anchor + blk)


# retail Controls DEFAULT ran ui_resetcvars: m_filter's registration default is "0" on Windows ("1" only on macOS,
# client/cl_main.cpp ~4294) and m_invert_pitch is derived from m_pitch at startup (cl_main.cpp ~4343), not registered.
CONTROL_FALLBACK = {"m_filter": "0", "m_invert_pitch": "0"}


def emit_defaults(tab, cvars, seeds, engdef, problems):
    L = ["// HZM War Room OPTIONS > %s - the DEFAULTS button. GENERATED by docs/tools/gen_menu_theme.py - DO NOT HAND-EDIT." % tab,
         "// Restores THIS tab's rows only: each row's coop_defaults.cfg seed (the engine registration default where the",
         "// mod seeds nothing), never ui_resetcvars (bug-3115). Your screen (resolution, display mode, field of view)",
         "// and console access are left alone (gen_menu_graphics.py DEFAULT_EXCLUDE)."]
    pinned = set(cv for cv, _w, _p in gmg.PINNED)
    done = set()
    for cv, spec, kind in cvars:
        targets = [cv]
        if kind == "pulldown":
            if gmg.is_test(spec):
                continue
            targets = spec["set_cvars"]
        for t in targets:
            # ui_menuRoom: the player's choice of menu style - a DEFAULTS press never flips it (review)
            if not t or t in gmg.DEFAULT_EXCLUDE or t in pinned or t in done or t in ("r_customwidth", "ui_menuRoom", gmg.PRESET_CVAR):
                continue
            done.add(t)
            if t in seeds:
                v = seeds[t]
            elif t in CONTROL_FALLBACK:
                v = CONTROL_FALLBACK[t]
            else:
                dv = engdef.get(t, set())
                if len(dv) != 1:
                    problems.append("%s DEFAULTS: %s has no seed and %d engine defaults %s" % (tab, t, len(dv), sorted(dv)))
                    continue
                v = next(iter(dv))
            L.append('seta %s "%s"' % (t, v))
            if kind == "pulldown":
                ex = gmg.pulldown_extra_for(spec, v)
                if ex:
                    L.append(ex)
    if tab == "controls":
        L.append("// the retail Controls DEFAULT also reset the binds: exec default.cfg")
        L.append("exec default.cfg")
        L.append('seta m_pitch "%s"' % ("-0.022" if seeds.get("m_invert_pitch", "0") == "1" else "0.022"))
    # `echo`, not `print`: this engine's `print` prints a CVAR ("Cvar ... does not exist" in the in-engine run)
    L += ["", 'echo "%s restored to the shipped defaults."' % tab.title()]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- gates
def disjoint(ga, gb):
    """True if two enabledcvar strings can never both hold (an == / != / < / > / ! pair on one cvar)."""
    def conds(g):
        out = {}
        for t in (g or "").split():
            m = re.match(r"^(!?)([A-Za-z_0-9]+)(==|!=|>=|<=|>|<)?(-?\d+)?$", t)
            if m:
                if m.group(3):
                    out.setdefault(m.group(2), []).append((m.group(3), int(m.group(4))))
                else:
                    out.setdefault(m.group(2), []).append(("==", 0) if m.group(1) else ("!=", 0))
        return out
    ops = {"==": lambda x, y: x == y, "!=": lambda x, y: x != y, ">": lambda x, y: x > y, "<": lambda x, y: x < y,
           ">=": lambda x, y: x >= y, "<=": lambda x, y: x <= y}
    a, b = conds(ga), conds(gb)
    for k in set(a) & set(b):
        sa = set(v for v in range(-3, 12) if all(ops[o](v, n) for o, n in a[k]))
        sb = set(v for v in range(-3, 12) if all(ops[o](v, n) for o, n in b[k]))
        if not (sa & sb):
            return True
    return False


INTER = ("Button", "CheckBox", "Slider", "PulldownMenuContainer", "FakkBindList")


def gate_station(widgets, fonts, problems):
    names = [w["name"] for w in widgets]
    dup = sorted(set(n for n in names if names.count(n) > 1))
    if dup:
        problems.append("station: duplicate widget names %s" % dup[:10])
    for w in widgets:
        x0, y0, x1, y1 = fs.box(w["rect"])
        if not w.get("noparentclip") and (x0 < 0 or y0 < 0 or x1 > 640 or y1 > 480):
            problems.append("station: outside the 640x480 canvas: %s %s" % (w["name"], w["rect"]))
        if w.get("title") and w["kind"] in ("Label", "Button") and w.get("font"):
            f = fonts[w["font"]]
            tw = f.width(w["title"])
            if tw + 2 > w["rect"][2]:
                problems.append("station: text too wide: %s %r %.0f > %d" % (w["name"], w["title"], tw + 2, w["rect"][2]))
            if f.height > w["rect"][3] + 0.5:
                problems.append("station: text too tall: %s %.1f > %d" % (w["name"], f.height, w["rect"][3]))
        on_sheet = re.match(r"wr[VGEAP]_", w["name"]) and not w["name"].endswith(("Title", "TRule", "Sub", "Foot"))
        if on_sheet and not re.search(r"Sub\d|SubB\d", w["name"]):
            if x0 < SHEET[0] + 6 or y0 < SHEET[1] + 6 or x1 > SHEET[2] - 6 or y1 > SHEET[3] - 6:
                problems.append("station: within 6 of the sheet edge: %s %s" % (w["name"], w["rect"]))
    inter = [w for w in widgets if w["kind"] in INTER]
    for i, a in enumerate(inter):
        for b in inter[i + 1:]:
            if fs.ov(a["rect"], b["rect"]) and not disjoint(a.get("gate"), b.get("gate")):
                problems.append("station: interactive overlap %s / %s" % (a["name"], b["name"]))
    for i, a in enumerate(widgets):
        if a["kind"] in INTER:
            for b in widgets[i + 1:]:
                if b["kind"] == "Label" and fs.ov(a["rect"], b["rect"]) and not disjoint(a.get("gate"), b.get("gate")) \
                        and b["rect"] != (0, 0, 1, 1):
                    problems.append("station: Label declared after a control it covers: %s over %s" % (b["name"], a["name"]))
    return inter


def classic_controls():
    """Every interactive control of the merged classic screens: (screen, kind, key) with key = cvar or command set."""
    out = []
    screens = [("video_options", VIDEO_URC), ("audio_options", AUDIO_URC), ("advancedoptions", ADVOPT_URC),
               ("advanced_graphics", gmg.ADV_URC), ("coop_controls", COOPCTL_URC),
               ("coop_settings", fs.SETTINGS_URC)] + [("coop_postfx%d" % (i + 1), p) for i, p in enumerate(gmg.PFX_URC)]
    for scr, path in screens:
        for kind, body in urc_blocks(path):
            if kind in ("CheckBox", "Slider"):
                out.append((scr, kind, "cvar:" + bval(body, "linkcvar")))
            elif kind == "PulldownMenuContainer":
                out.append((scr, kind, "cmds:" + "|".join(sorted(c for _l, c in popups(body)))))
            elif kind == "Button":
                out.append((scr, kind, "cmd:" + (bval(body, "stuffcommand") or "")))
    # the retail Controls menu (pak) and the unreachable calibrate_monitor: their controls, by hand from the pak files
    out += [("controls", "Slider", "cvar:sensitivity"), ("controls", "CheckBox", "cvar:m_invert_pitch"),
            ("controls", "CheckBox", "cvar:m_filter"), ("controls", "CheckBox", "cvar:cl_run"),
            ("controls", "FakkBindList", "bindlist"), ("calibrate_monitor", "Slider", "cvar:r_gamma")]
    return out


# navigation that the station replaces with its own tabs / footer (BACK, APPLY, DEFAULTS, MORE >, sub-menu doors)
NAV = re.compile(r"^(popmenu|pushmenu|writeconfig|exec configs/coop_fxsession|exec coop_mod/cfg/coop_\w*defaults|ui_checkrestart|"
                 r"set ui_gfxConfirm|ui_resetcvars|Popmenu)", re.I)


# a classic pulldown that also set a side cvar the merged station control does not (documented merges, IA_PLAN):
# Advanced Options' Effect Detail list also set vss_maxcount; the mod's Advanced Graphics slider (the one control kept)
# already dropped it, and vss_maxcount stays at its cfg value.
MERGED_EXTRAS = {"vss_maxcount"}


def pd_written(pops):
    """the cvars a pulldown's popup commands write (set/seta X, or a bare cvar assignment like `s_speaker_type 3`)."""
    out = set()
    for _l, c in pops:
        for part in re.split(r"\s*;\s*", c.replace('\\"', "")):
            t = part.split()
            if len(t) >= 2 and t[0].lower() in ("set", "seta"):
                out.add(t[1])
            elif len(t) == 2 and re.match(r"^[a-z_][a-z_0-9]*$", t[0], re.I) and t[0].lower() not in ("alias", "exec", "s_setdevice"):
                out.add(t[0])
    return out


def gate_ia(widgets, problems, notes):
    have = set()
    for w in widgets:
        if w["kind"] not in INTER:
            continue            # a readout Label links a cvar but is not a control (the self-test caught this)
        raw = w.get("raw", [])
        for ln in raw:
            m = re.match(r'linkcvar "([^"]+)"', ln)
            if m:
                have.add("cvar:" + m.group(1))
        if w.get("linkcvar"):
            have.add("cvar:" + w["linkcvar"])
        if w["kind"] == "PulldownMenuContainer":
            have.add("cmds:" + "|".join(sorted(c for _l, c in w["popups"])))
        if w["kind"] == "Button":
            for ln in raw:
                m = re.match(r'stuffcommand "(.*)"$', ln)
                if m:
                    have.add("cmd:" + m.group(1))
        if w["kind"] == "FakkBindList":
            have.add("bindlist")
    written = set(k[5:] for k in have if k.startswith("cvar:"))
    for w in widgets:
        if w["kind"] == "PulldownMenuContainer":
            written |= pd_written(w["popups"])
    missing, nav = [], 0
    for scr, kind, key in classic_controls():
        if key in have:
            continue
        if key.startswith("cmds:"):
            cvs = pd_written([("", c) for c in key[5:].split("|")]) - MERGED_EXTRAS
            if cvs and cvs <= written:
                continue
        if key.startswith("cmd:") and (NAV.match(key[4:].strip()) or not key[4:].strip()):
            nav += 1
            continue
        if key == "cvar:r_ppFXAA":
            continue        # GRAPHICS > Anti-Aliasing writes the same cvar (pulldown) - one control
        if key == "cvar:r_ppHeatHaze" and "cvar:r_ppHeatHaze" in have:
            continue
        missing.append("%s %s %s" % (scr, kind, key[:110]))
    for m in missing:
        problems.append("IA: no station control for " + m)
    notes.append("IA: %d classic controls checked, %d navigation buttons replaced by the station's tabs/footer"
                 % (len(classic_controls()), nav))


def gate_art(shader_text, problems):
    root = ART_STAGE if os.path.isdir(os.path.join(ART_STAGE, "textures")) else MOD
    for stem, f in list(BACKDROPS.items()) + list(PIECES.items()):
        p = os.path.join(root, (TEXREL + f).replace("/", os.sep))
        if not os.path.exists(p) and not os.path.exists(mp(*(TEXREL + f).split("/"))):
            problems.append("art missing: %s (run phase3/tools/export_art.py)" % (TEXREL + f))
            continue
        if not os.path.exists(p):
            p = mp(*(TEXREL + f).split("/"))
        from PIL import Image
        w, h = Image.open(p).size
        if w & (w - 1) or h & (h - 1) or max(w, h) > 2048:
            problems.append("art not power-of-two <= 2048: %s %dx%d" % (f, w, h))
        stemp = os.path.splitext(p)[0]
        for ext in (".jpg", ".tga", ".dds", ".png"):
            if ext != os.path.splitext(p)[1] and os.path.exists(stemp + ext):
                problems.append("art stem in two formats: %s%s" % (stemp, ext))
        for n, s, vw in HD:
            if n == sh(stem) and int(w / float(s)) != vw:
                problems.append("hd scale %s: int(%d / %s) != %d" % (n, w, s, vw))


def gate_bind(text, problems):
    """every keyword of the War Room bind file must be one the CLASSIC bind file uses: bindlistener::Load throws on an
    unknown one, and that throw is not caught - the game does not start (menusys run 2026-10-04)."""
    known = set(ln.split()[0] for ln in fs.rd(BIND).replace("\r\n", "\n").split("\n")
                if ln.strip() and not ln.strip().startswith("//"))
    for ln in text.split("\n"):
        if ln.strip() and not ln.strip().startswith("//") and ln.split()[0] not in known:
            problems.append("hzm_bind.scr: keyword %r is not in ui/BIND.SCR - the bind loader throws on it" % ln.split()[0])


# the faces retail ships as fonts/<name>.RitualFont (pak0); the mod adds @3x variants of them
RETAIL_FONTS = ("facfont-20", "verdana-12", "verdana-14", "marlett", "courier-16", "courier-18", "courier-20",
                "handle-16", "handle-18", "handle-22", "handle-23")


def gate_fonts(widgets, files, problems):
    """every face a station widget names must load: a retail face, or a generated one shipped as BOTH
    fonts/<name>.RitualFont (R_LoadFont opens this one, NULL without it -> ERR_DROP at boot) and <name>@3x."""
    for f in sorted(set(w.get("font") for w in widgets if w.get("font"))):
        if f in RETAIL_FONTS:
            continue
        for rel in ("fonts/%s.RitualFont" % f, "fonts/%s@3x.RitualFont" % f):
            if mp(*rel.split("/")) not in files and not os.path.exists(mp(*rel.split("/"))):
                problems.append("font %s: %s is not shipped - the boot dies on `Couldn't load font`" % (f, rel))


def gate_shaders(widgets, shader_text, problems):
    defined = set(re.findall(r"(?m)^(hzm_th_\w+)\s*$", shader_text))
    for w in widgets:
        for v in [w.get("shader"), w.get("hovershader")] + re.findall(r'(hzm_th_\w+)', " ".join(w.get("raw", []))):
            if v and v.startswith("hzm_th_") and v not in defined:
                problems.append("shader not defined: %s (%s)" % (v, w["name"]))


# ---------------------------------------------------------------- main
def render_all(problems):
    seeds = gmg.defaults_seeds()
    engdef = gmg.registered_defaults()
    gmg.apply_defaults(seeds)
    widgets, dcfgs = station(seeds, engdef)
    # options_main is NOT touched any more (review, checkpoint 1): in Classic its ESC is `popmenu 1`, and
    # Menu::RestoreCVars walks EVERY widget of the menu, gated or not - with the station inside it, ESC on the classic
    # options room reverted changes made in Video / Audio / Advanced. The station is its own menu, hzm_options, opened
    # by the remastered room's OPTIONS hotspot (gen_main_urc.py twin); Classic keeps `pushmenu options_main`.
    base = fs.rd(OPTIONS_MAIN)
    nbuttons = 0
    files = {
        STATION_URC: emit_station_menu(widgets),
        WR_BIND: emit_bind(),
        SHADER: emit_shader(),
        TEXEL: emit_texel(fs.rd(TEXEL)),
        THEME_CFG: emit_theme_cfg(),
        AUTOEXEC: emit_autoexec(fs.rd(AUTOEXEC)),
    }
    for tab, (key, cvars) in dcfgs.items():
        files[mp("coop_mod", "cfg", "coop_wr_%sdefaults.cfg" % tab.lower())] = emit_defaults(key, cvars, seeds, engdef, problems)
    fonts = {}
    for base_ in ("verdana-12", "verdana-14"):
        f = WrFont(base_)
        # BOTH files: the renderer's R_LoadFont wrapper opens fonts/<name>.RitualFont (NOT the @3x one) and returns
        # NULL without it; UIFont then raises ERR_DROP "Couldn't load font" during the menu load at boot, which kills
        # the game ("Error during initialization", menusys runs 2026-10-04). The @3x file is what the sgl loader
        # then prefers. Same design-space metrics in both, so they are the same text.
        files[mp("fonts", base_ + "wr.RitualFont")] = f.text()
        files[mp("fonts", base_ + "wr@3x.RitualFont")] = f.text()
        fonts[base_ + "wr"] = f
    return files, widgets, base, nbuttons, fonts


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    if mode not in ("build", "check"):
        print(__doc__)
        return 2
    problems, notes = [], []
    files, widgets, base, nbuttons, wrfonts = render_all(problems)
    if mode == "build":
        for p, t in sorted(files.items()):
            data = t.encode("ascii")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            io.open(p, "wb").write(data)
            print("wrote %s (%d bytes)" % (os.path.relpath(p, ROOT), len(data)))
    drift = []
    for p, t in sorted(files.items()):
        if not os.path.exists(p):
            drift.append(os.path.relpath(p, ROOT) + " (missing)")
        elif fs.rd(p) != t:
            drift.append(os.path.relpath(p, ROOT))
    for d in drift:
        problems.append("DRIFT: %s differs from the tables - run build" % d)
    # classic identity: no classic menu file is written by this generator, and options_main carries nothing of ours
    if CLASSIC_MARK in base or INC_BEGIN in base or "hzm_options" in base:
        problems.append("classic identity: ui/options_main.urc carries War Room lines - the station must stay its own menu")
    for p in files:
        if os.path.basename(p) in ("options_main.urc", "controls.urc", "video options.urc", "audio options.urc",
                                   "advancedoptions.urc", "coop_controls.urc", "coop_settings.urc"):
            problems.append("classic identity: the theme generator must not write %s" % os.path.basename(p))
    notes.append("options_main untouched (sha256 %s)" % hashlib.sha256(base.encode("latin-1")).hexdigest()[:16])
    fonts = {"facfont-20": fs.Font("facfont-20"), "verdana-12": fs.Font("verdana-12"), "marlett": fs.Font("marlett")}
    fonts.update(wrfonts)
    inter = gate_station(widgets, fonts, problems)
    gate_ia(widgets, problems, notes)
    gate_art(files[SHADER], problems)
    gate_shaders(widgets, files[SHADER], problems)
    gate_bind(files[WR_BIND], problems)
    gate_fonts(widgets, files, problems)
    n_hd = sum(1 for ln in files[TEXEL].split("\n") if ln.strip() and not ln.strip().startswith(("//", "#")))
    if n_hd > 128:
        problems.append("hd_texel_scale.cfg has %d entries > HZM_HDUI_MAX 128" % n_hd)
    fs.gate_text(os.path.relpath(STATION_URC, ROOT), files[STATION_URC].replace("\r", ""), problems)
    print("hzm_options.urc: %d widgets, %d interactive; hd_texel_scale %d entries" % (len(widgets), len(inter), n_hd))
    print("byte-identical: %d of %d files" % (len(files) - len(drift), len(files)))
    for n in notes:
        print("  note: " + n)
    if problems:
        print("PROBLEMS (%d):" % len(problems))
        for p in problems:
            print("  " + p)
        return 1
    print("  -> OK: no drift; classic identity, IA coverage, fit, overlap, art and shader gates all pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
