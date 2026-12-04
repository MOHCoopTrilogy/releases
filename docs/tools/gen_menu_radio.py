#!/usr/bin/env python
"""gen_menu_radio.py - the diegetic OPTIONS radios (prototype: AUDIO).  See the proposal in docs/proposals/menu_system_remaster_2026-09-29/RADIOS.md.

    python docs/tools/gen_menu_radio.py spec    write blender/out/radio_audio_spec.json (the face's text, from the generator tables)
    python docs/tools/gen_menu_radio.py build   write ui/hzm_radio_audio.urc and ui/hzm_radios.urc
    python docs/tools/gen_menu_radio.py check
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import gen_menu_theme as T  # noqa: E402

MOD = T.MOD
BO = os.environ.get("HZM_RAD_OUT", "C:/mohaa-coop-dev/docs/proposals/menu_system_remaster_2026-09-29/blender/out")
AUDIO_URC = os.path.join(MOD, "ui", "hzm_radio_audio.urc")
ROOM_URC = os.path.join(MOD, "ui", "hzm_radios.urc")
CREAM, AMBER, CLEAR, WHITE = T.CREAM, T.AMBER, T.CLEAR, T.WHITE
SHADER = os.path.join(MOD, "scripts", "hzm_radio.shader")
TEXREL = "textures/mohmenu/hzm_theme/"
FIXES = os.environ.get("HZM_RAD_FIXES", os.path.join(os.path.dirname(MOD), "docs", "tools", "assets", "fixes"))
USED = set()          # every art stem the radio menus draw -> scripts/hzm_radio.shader (the radios need nothing from the station's shader)


def rsh(stem):
    USED.add(stem)
    return "hzm_rd_" + stem


def art(name, rect, piece, g, **kw):
    return T.W(name, "Label", rect, shader=rsh(piece), gate=g, fg=WHITE, **kw)


def key_button(name, rect, title, cmd, g, primary=False, sound="sound/menu/apply.wav", font="facfont-20", fg=CREAM):
    base = "btn_pri" if primary else "btn"
    return [art(name + "Art", rect, base, g),
            T.W(name, "Button", rect, title=title, font=font, fg=fg, hovershader=rsh(base + "_h"), gate=g,
                raw=['clicksound "%s"' % sound, 'stuffcommand "%s"' % cmd])]


def audio_table():
    gmg = T.gmg
    seeds = gmg.defaults_seeds()
    engdef = gmg.registered_defaults()
    pages = T.station_pages(seeds, engdef)
    return pages["AUDIO"][0][2]       # [(col, title, items)]


def pd_values(spec, cvar):
    """[(label, command, value)] of a classic pulldown: the value is the number the command sets cvar to"""
    out = []
    for lab, cmd in spec["popups"]:
        m = re.search(r"\b%s\s+(-?\d+)" % re.escape(cvar), cmd)
        out.append((lab, cmd, m.group(1) if m else None))
    return out


def make_spec():
    sections = audio_table()
    faders = [(it[2], it[4]["capL"].lower().capitalize(), it[4]["capR"].lower().capitalize())
              for col, t, items in sections if t == "VOLUME" for it in items]
    selectors, levers, dev = [], [], None
    for col, t, items in sections:
        for it in items:
            if t == "OUTPUT" and it[3] in ("s_speaker_type", "s_khz"):
                vals = [v for v in pd_values(it[4], it[3]) if v[2] is not None]
                selectors.append({"label": it[2].upper(), "cvar": it[3], "positions": [(lab, cmd) for lab, cmd, v in vals],
                                  "values": [v for lab, cmd, v in vals]})
            elif t == "OUTPUT":
                dev = it
            elif t == "COMBAT SOUND":
                levers.append(it[2])
    return {"title": "AUDIO", "faders": faders, "selectors": selectors, "levers": levers, "device_label": dev[2] if dev else ""}


def bc_layout():
    return json.load(open(os.path.join(BO, "radio_bc_layout.json")))


TILE_C_H = 2048.0 / 1536.0 * 480.0         # the padded 2048x2048 tile: the picture is the top 1536 (c) / 1152 (s) rows
TILE_S_H = 2048.0 / 1152.0 * 480.0
S_X0 = 106.6667                             # world x of the stretched tile's left edge is -S_X0 (the 16:9 frame spans 853.3 units)


def bc_rect(lay, cx, cy, w, h):
    """a rect given in WORLD (tile-c) units about a centre -> menu units of the layout (stretched: x is 0.75 of the world x)"""
    if lay == "c":
        return (int(round(cx - w / 2)), int(round(cy - h / 2)), max(int(round(w)), 2), max(int(round(h)), 2))
    return (int(round(0.75 * (cx - w / 2 + S_X0))), int(round(cy - h / 2)), max(int(round(0.75 * w)), 2), max(int(round(h)), 2))


def bc_box(lay, x, y, w, h):
    if lay == "c":
        return (int(round(x)), int(round(y)), max(int(round(w)), 2), max(int(round(h)), 2))
    return (int(round(0.75 * (x + S_X0))), int(round(y)), max(int(round(0.75 * w)), 2), max(int(round(h)), 2))


def gate_range(cv, lo, hi, k, n=11):
    """picture k of n equal steps over [lo, hi]: the cvar between the half-step edges (strict < and > in the engine)"""
    step = (hi - lo) / (n - 1)
    a = lo + step * (k - 0.5) - 1e-4
    b = lo + step * (k + 0.5)
    parts = []
    if k > 0:
        parts.append("%s>%.4f" % (cv, a))
    if k < n - 1:
        parts.append("%s<%.4f" % (cv, b))
    return " ".join(parts)


def build_audio():
    sections = audio_table()
    L = bc_layout()
    W_ = []
    for lay_, g in (("c", "ui_menuCenter"), ("s", "!ui_menuCenter")):
        if lay_ == "c":
            W_.append(art("raBdW", (-249, 0, 1138, 480), "bd_rbc_w", T.gate(g), noparentclip=True))
            W_.append(art("raBd" + lay_, (0, 0, 640, int(round(TILE_C_H))), "bd_rbc_c", T.gate(g), noparentclip=True))
        else:
            W_.append(art("raBd" + lay_, (0, 0, 640, int(round(TILE_S_H))), "bd_rbc_s", T.gate(g), noparentclip=True))
    sliders = [it for col, t, items in sections if t == "VOLUME" for it in items]
    selectors = [it for col, t, items in sections if t == "OUTPUT" for it in items if it[3] in ("s_speaker_type", "s_khz")]
    levers = [it for col, t, items in sections if t == "COMBAT SOUND" for it in items]
    dev = [it for col, t, items in sections if t == "OUTPUT" for it in items if it[3] not in ("s_speaker_type", "s_khz")][0]
    for lay_, g in (("c", "ui_menuCenter"), ("s", "!ui_menuCenter")):
        # --- the five attenuator knobs: 11 knob pictures each (gated on the cvar), an invisible horizontal slider over each to turn it
        for i, it in enumerate(sliders):
            sl = it[4]
            v = L["vol"][i]
            lo, hi = float(sl["lo"]), float(sl["hi"])
            for k in range(11):
                W_.append(art("raKn%d_%02d%s" % (i, k, lay_), bc_rect(lay_, v["c"][0], v["c"][1], 80, 80), "rbc_knob_%02d" % k, T.gate(g, gate_range(it[3], lo, hi, k))))
        for i, it in enumerate(sliders):
            sl = it[4]
            v = L["vol"][i]
            raw = ['thumbshader "%s" "%s"' % (rsh("rbc_none"), rsh("rbc_none")), 'leftshader "%s" "%s"' % (rsh("rbc_none"), rsh("rbc_none")),
                   'rightshader "%s" "%s"' % (rsh("rbc_none"), rsh("rbc_none")), 'linkcvar "%s"' % it[3], "slidertype " + sl["type"],
                   "setrange %s %s" % (T.fs.num(sl["lo"]), T.fs.num(sl["hi"])), "stepsize " + T.fs.num(sl["step"])]
            W_.append(T.W("raFd%d%s" % (i, lay_), "Slider", bc_rect(lay_, v["c"][0], v["c"][1], 56, 30), fg=WHITE, bg=CLEAR, shader=rsh("rbc_none"), gate=g, raw=raw))
        # --- the output meter follows the master level: 11 needle pictures, the glass over them
        m = L["meter"]
        lo, hi = float(sliders[0][4]["lo"]), float(sliders[0][4]["hi"])
        for k in range(11):
            W_.append(art("raNd%d%s" % (k, lay_), bc_rect(lay_, m["c"][0], m["c"][1], 80, 80), "rbc_needle_%02d" % k, T.gate(g, gate_range(sliders[0][3], lo, hi, k))))
        W_.append(art("raGlass" + lay_, bc_rect(lay_, m["c"][0], m["c"][1], 80, 80), "rbc_glass", T.gate(g)))
        # --- the two band switches: a pointer picture per position, a button on every printed legend, a click on the knob steps it
        for j, (key, it) in enumerate((("spk", selectors[0]), ("khz", selectors[1]))):
            S = L[key]
            cx, cy = S["c"]
            vals = [v for v in pd_values(it[4], it[3]) if v[2] is not None]
            for k, (lab, cmd, v) in enumerate(vals):
                W_.append(art("raBn%d_%d%s" % (j, k, lay_), bc_rect(lay_, cx, cy, 80, 80), "rbc_band%s_%d" % ("A" if key == "spk" else "B", k), T.gate(g, "%s==%s" % (it[3], v))))
            for k, (lab, cmd, v) in enumerate(vals):
                a = math.radians(S["angles"][k])
                sx, sy = math.sin(a), -math.cos(a)
                if key == "spk":
                    r_ = 33.0
                    bw = 40.0
                    x0 = cx + sx * r_ - (bw if sx < -0.1 else (0 if sx > 0.1 else bw / 2))
                    y0 = cy + sy * r_ - (7 if sy < -0.5 else 3)
                else:
                    bw = 28.0
                    x0 = (cx - bw / 2) if k == 1 else ((cx - 30 - bw) if k == 0 else (cx + 30))
                    y0 = (cy - 30) if k == 1 else (cy - 10)
                W_.append(T.W("raPos%d_%d%s" % (j, k, lay_), "Button", bc_box(lay_, x0, y0, bw, 10.0), fg=CLEAR, bg=CLEAR, gate=g,
                              raw=['clicksound "sound/menu/scroll.wav"', 'stuffcommand "%s"' % cmd]))
            for k, (lab, cmd, v) in enumerate(vals):
                nxt = vals[(k + 1) % len(vals)][1]
                W_.append(T.W("raStep%d_%d%s" % (j, k, lay_), "Button", bc_rect(lay_, cx, cy, 30, 30), fg=CLEAR, bg=CLEAR, gate=T.gate(g, "%s==%s" % (it[3], v)),
                              raw=['clicksound "sound/menu/scroll.wav"', 'stuffcommand "%s"' % nxt]))
        # --- the two guarded toggle switches with their pilot jewels; the whole guard + name plate is the check box
        for i, it in enumerate(levers):
            t = L["toggle"][i]
            cv = it[3]
            W_.append(art("raTgOn%d%s" % (i, lay_), bc_rect(lay_, t["c"][0], t["c"][1], 80, 80), "rbc_tog_on", T.gate(g, cv)))
            W_.append(art("raTgOff%d%s" % (i, lay_), bc_rect(lay_, t["c"][0], t["c"][1], 80, 80), "rbc_tog_off", T.gate(g, "!" + cv)))
            W_.append(art("raLpOn%d%s" % (i, lay_), bc_rect(lay_, t["lamp"][0], t["lamp"][1], 40, 40), "rbc_lamp_on", T.gate(g, cv)))
            W_.append(art("raLpOff%d%s" % (i, lay_), bc_rect(lay_, t["lamp"][0], t["lamp"][1], 40, 40), "rbc_lamp_off", T.gate(g, "!" + cv)))
            gx, gy, gw, gh = t["guard"]
            px_, py_, pw_, ph_ = t["plate"]
            W_.append(T.W("raCb%d%s" % (i, lay_), "CheckBox", bc_box(lay_, gx, gy, px_ + pw_ - gx, gh), fg=WHITE, bg=CLEAR, gate=g,
                          raw=['linkcvar "%s"' % cv, 'checked_shader "%s"' % T.fs.ROW_SHADER, 'unchecked_shader "%s"' % T.fs.ROW_SHADER]))
        # --- the output device: the stock pull-down laid over the recessed window
        wx, wy, ww, wh = L["device"]["window"]
        spec = dev[4]
        W_.append(T.W("raDevVal" + lay_, "Label", bc_box(lay_, wx + 4, wy, ww - 24, wh), fg=(0.98, 0.78, 0.40, 1.0), bg=CLEAR, font="verdana-12", gate=g,
                      raw=T.pd_value_body("Dev", spec) + ["textalign left"]))
        praw = ['menushader "MENU" "textures/mohmenu/trans_click"', 'selmenushader "MENU" "textures/mohmenu/trans_click"']
        for lab, cmd in T.pd_popups(spec):
            praw.append('addpopup "MENU" "%s" command "%s"' % (lab, cmd))
        W_.append(T.W("raDevPd" + lay_, "PulldownMenuContainer", bc_box(lay_, wx, wy, ww, wh), fg=WHITE, bg=CLEAR, gate=g, raw=praw, popups=T.pd_popups(spec)))
    W_ += key_button("raBack", (8, 448, 96, 24), "BACK", exit_zoom("audio") + "popmenu 1", "", sound="sound/menu/back.wav")
    W_ += key_button("raDefaults", (272, 448, 96, 24), "DEFAULTS", "exec coop_mod/cfg/coop_wr_audiodefaults.cfg", "", sound="sound/menu/apply.wav")
    W_ += key_button("raApply", (536, 448, 96, 24), "APPLY", "ui_checkrestart; " + exit_zoom("audio") + "popmenu 0", "", primary=True, sound="sound/menu/apply.wav")
    return W_


ROOM_CAPTION = {"video": "VIDEO", "graphics": "GRAPHICS", "effects": "EFFECTS", "audio": "AUDIO", "controls": "CONTROLS", "gameplay": "GAMEPLAY"}


# ---- E5: the room <-> radio camera push (engine: widget event `zoomcam` + console `uiafter`; see docs/proposals/kickoff_2026-10-18/e5)
ZOOM_SECONDS = 0.45
ZOOM_CV = "ui_hzmRadZoom"          # 1 while a push runs: the room's overlays (captions, lit crops, hot buttons, BACK) are gated off
ZOOM_GATE = ZOOM_CV + "!=1"        # != so a never-set cvar leaves the room alive
ZOOM_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "e5_room_zoom.json")   # docs/tools/e5_match.py: room -> close-up fit


def cam_for(radio, lay):
    """the camera that lands the room's radio exactly where its close-up draws it: (cx, cy, k) in the layout's menu units.
    A menu point p lands at (320,240) + (p - c) * k (engine, UIWidget zoomcam). e5_match.py fits the close-up render onto the room
    render (close = s * room + t, in c-layout units); the stretched layout (x' = 0.75 x + 80) keeps the same s."""
    f = json.load(open(ZOOM_JSON))[radio]
    s, tx, ty = f["scale"], f["t_u"][0], f["t_u"][1]
    if lay == "s":
        tx = 0.75 * tx + 0.75 * S_X0 * (1.0 - s)
    return (320.0 - tx) / s, (240.0 - ty) / s, s


def zoom_cmds(radio, forward):
    """globalwidgetcommand lines that start the camera push on every room backdrop (both layouts; the gated-off layout ignores it)"""
    out = []
    for lay, names in (("c", ("rrBdW", "rrBdc")), ("s", ("rrBds",))):
        cx, cy, z = cam_for(radio, lay)
        if lay == "c":
            # the wide tile sits in world units, as the c tile does: the same camera
            pass
        a, b = (320.0, 240.0, 1.0), (cx, cy, z)
        if not forward:
            a, b = b, a
        for n in names:
            out.append("globalwidgetcommand %s zoomcam %.2f %.2f %.4f %.2f %.2f %.4f %.2f" % ((n,) + a + b + (ZOOM_SECONDS,)))
    return out


def exit_zoom(radio):
    """prefix for a radio's BACK / APPLY: the room pulls back from this radio while it is shown again (popmenu follows)"""
    return "; ".join(["set %s 1" % ZOOM_CV] + zoom_cmds(radio, False) + ["uiafter %.2f set %s 0" % (ZOOM_SECONDS, ZOOM_CV)]) + "; "


def enter_zoom(radio, menu):
    return "; ".join(["set ui_hzmRadHot 0", "set ui_hzmRadPage 0", "set %s 1" % ZOOM_CV] + zoom_cmds(radio, True)
                     + ["uiafter %.2f pushmenu %s" % (ZOOM_SECONDS, menu), "uiafter %.2f set %s 0" % (ZOOM_SECONDS, ZOOM_CV)])


def hi_to_u(x, y):
    """a pixel of the 3640x1536 room render -> c-tile units (the c tile is its centre 2048 px; 3.2 px per unit)"""
    return (x - (3640 - 2048) / 2.0) / 3.2, y / 3.2


def build_room():
    """the radio room: six real sets on a bench and a shelf (blender/radio_set.py station rroom). Hover/pad focus lights a set
    (its lit crop over the backdrop, ui_hzmRadHot 1..6); a click opens that set's own menu."""
    R = json.load(open(os.path.join(BO, "rroom_pieces.json")))
    W_ = []
    W_.append(art("rrBdW", (-249, 0, 1138, 480), "bd_rr_w", "ui_menuCenter", noparentclip=True))
    W_.append(art("rrBdc", (0, 0, 640, int(round(TILE_C_H))), "bd_rr_c", "ui_menuCenter", noparentclip=True))
    W_.append(art("rrBds", (0, 0, 640, int(round(TILE_S_H))), "bd_rr_s", "!ui_menuCenter", noparentclip=True))
    for lay_, g in (("c", "ui_menuCenter"), ("s", "!ui_menuCenter")):
        for k, radio in enumerate(R["order"], 1):
            x0, y0, x1, y1 = R["hot_boxes_hi"][str(k)]
            ux0, uy0 = hi_to_u(x0, y0)
            ux1, uy1 = hi_to_u(x1, y1)
            W_.append(art("rrLit%d%s" % (k, lay_), bc_box(lay_, ux0, uy0, ux1 - ux0, uy1 - uy0), "rr_hot%d" % k, T.gate(g, "ui_hzmRadHot==%d" % k, ZOOM_GATE)))
            rx0, ry0, rx1, ry1 = R["rects_hi"][str(k)]
            hx0, hy0 = hi_to_u(rx0, ry0)
            hx1, hy1 = hi_to_u(rx1, ry1)
            menu = "hzm_radio_" + radio
            cmd = enter_zoom(radio, menu)
            cap = ROOM_CAPTION[radio]
            cy = hy1 + 2
            W_.append(T.text("rrCap%d%s" % (k, lay_), bc_box(lay_, hx0, cy, hx1 - hx0, 16), cap, "facfont-20", CREAM, "center", T.gate(g, "ui_hzmRadHot!=%d" % k, ZOOM_GATE)))
            W_.append(T.text("rrCapH%d%s" % (k, lay_), bc_box(lay_, hx0, cy, hx1 - hx0, 16), cap, "facfont-20", AMBER, "center", T.gate(g, "ui_hzmRadHot==%d" % k, ZOOM_GATE)))
            W_.append(T.W("rrHot%d%s" % (k, lay_), "Button", bc_box(lay_, hx0, hy0, hx1 - hx0, hy1 - hy0 + 18), fg=CLEAR, bg=CLEAR, gate=T.gate(g, ZOOM_GATE),
                          raw=['clicksound "sound/menu/apply.wav"', 'stuffcommand "%s"' % cmd, 'hovercommand "set ui_hzmRadHot %d"' % k,
                               'mouseawaycommand "set ui_hzmRadHot 0"']))
    W_ += key_button("rrBack", (8, 448, 96, 24), "BACK", "set ui_hzmRadHot 0; popmenu 0", ZOOM_GATE, sound="sound/menu/back.wav")
    return W_


HEADER = """\
// GENERATED by docs/tools/gen_menu_radio.py - DO NOT HAND-EDIT. The option RADIOS (prototype: AUDIO): every control is fed by the
// station tables (gen_menu_theme.station_pages), so DEFAULTS and presets stay correct. See RADIOS.md in the proposal."""


def render(menu, ws):
    # E5: a radio close-up's ESC / pad B runs its BACK (the camera pull-back to the room); the room keeps the plain pop
    esc = ['escapecommand "%s"' % (exit_zoom(menu[len("hzm_radio_"):]) + "popmenu 1")] if menu.startswith("hzm_radio_") else []
    out = HEADER.splitlines() + ['menu "%s" 640 480 NONE 0' % menu, "bgcolor 0 0 0 1", "borderstyle NONE", "bgfill 0 0 0 1",
                                 "fullscreen 1", "virtualres 1"] + esc + [""]
    for w in ws:
        out += T.emit(w)
    out.append("end.")
    return "\n".join(out) + "\n"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    sys.modules["gen_menu_radio"] = sys.modules[__name__]       # gen_menu_radioset imports this module: one instance, one USED set
    import gen_menu_radioset as RS
    if mode == "spec":
        json.dump(make_spec(), open(os.path.join(BO, "radio_audio_spec.json"), "w"), indent=1)
        json.dump(RS.sets_spec(), open(os.path.join(BO, "radio_sets_spec.json"), "w"), indent=1)
        print("spec ->", BO)
        return 0
    probs = []
    outs = [(AUDIO_URC, "hzm_radio_audio", build_audio)] + [(RS.set_urc(r), "hzm_radio_" + r, (lambda r=r: RS.build_set(r))) for r in RS.SETS]
    outs.append((ROOM_URC, "hzm_radios", build_room))
    for path, menu, fn in outs:
        ws = fn()
        names = [w["name"] for w in ws]
        for n in set(names):
            if names.count(n) > 1:
                probs.append("duplicate " + n)
        text = render(menu, ws)
        cur = open(path, encoding="latin-1", newline="").read().replace("\r\n", "\n") if os.path.exists(path) else None
        if mode == "build":
            open(path, "w", encoding="latin-1", newline="\n").write(text)
            print("wrote", os.path.relpath(path, MOD), len(ws), "widgets")
        elif cur != text:
            probs.append("DRIFT " + path)
    # the radios' DEFAULTS cfgs and the CONTROLS bind list: the station generator's own emitters (same tables), written
    # here so the radios ship without the station (gen_menu_theme.py is only a library to this generator)
    gmg = T.gmg
    seeds = gmg.defaults_seeds()
    engdef = gmg.registered_defaults()
    gmg.apply_defaults(seeds)
    _w, dcfgs = T.station(seeds, engdef)
    extra = {T.WR_BIND: T.emit_bind()}
    dprobs = []
    for tab, (key, cvars) in dcfgs.items():
        extra[T.mp("coop_mod", "cfg", "coop_wr_%sdefaults.cfg" % tab.lower())] = T.emit_defaults(key, cvars, seeds, engdef, dprobs)
    probs += dprobs
    for path, text in sorted(extra.items()):
        cur = open(path, encoding="latin-1", newline="").read().replace("\r\n", "\n") if os.path.exists(path) else None
        if mode == "build":
            if cur != text:
                open(path, "w", encoding="latin-1", newline="\n").write(text)
                print("wrote", os.path.relpath(path, MOD))
        elif cur != text:
            probs.append("DRIFT " + path)
    text = RS.emit_shader()
    cur = open(SHADER, encoding="latin-1", newline="").read().replace("\r\n", "\n") if os.path.exists(SHADER) else None
    if mode == "build":
        open(SHADER, "w", encoding="latin-1", newline="\n").write(text)
        print("wrote", os.path.relpath(SHADER, MOD), len(USED), "stems")
    elif cur != text:
        probs.append("DRIFT " + SHADER)
    if probs:
        print("PROBLEMS", probs)
        return 1
    print("  -> OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
