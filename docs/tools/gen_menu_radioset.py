"""gen_menu_radioset.py - the five generic option radios (VIDEO, GRAPHICS, EFFECTS, CONTROLS, GAMEPLAY) and the radio-only
shader. Imported by gen_menu_radio.py (spec / build / check). Every control is a stock widget fed by the OPTIONS station
tables (gen_menu_theme.station_pages), so cvars, DEFAULTS and presets cannot drift; the art is laid over it.

Layout + art come from the proposal (theme/radio_faces.py -> blender/out/rset_<radio>.json, blender/radio_set.py renders);
a station table change that adds/removes a row fails `check` as DRIFT until the faces are re-laid-out and re-rendered.
"""
import json
import os
import re

import gen_menu_radio as R

T = R.T
CLEAR, WHITE = R.CLEAR, R.WHITE
art, rsh, key_button, bc_rect, bc_box, gate_range = R.art, R.rsh, R.key_button, R.bc_rect, R.bc_box, R.gate_range

SETS = ["video", "graphics", "effects", "controls", "gameplay"]
DEFAULTS_TAB = {"video": "VIDEO", "graphics": "GRAPHICS", "effects": "EFFECTS", "controls": "CONTROLS", "gameplay": "GAMEPLAY"}
PAGE_CV = "ui_hzmRadPage"
AMBER_TXT = (0.98, 0.78, 0.40, 1.0)


def set_urc(radio):
    return os.path.join(R.MOD, "ui", "hzm_radio_%s.urc" % radio)


def norm_item(it):
    """a station row -> a radio part: knob / toggle / action / select (2..5 numeric positions) / window (long or text lists)"""
    key, kind, label, cvar, spec = it[:5]
    d = {"key": key, "label": label, "cvar": cvar}
    if kind == "slider":
        d.update(kind="knob", lo=float(spec["lo"]), hi=float(spec["hi"]), step=float(spec["step"]), stype=spec["type"],
                 capL=spec["capL"], capR=spec["capR"])
    elif kind == "toggle":
        d.update(kind="toggle", invert=bool(spec.get("invert")), extra=list(spec.get("cb_extra", [])))
    elif kind == "action":
        d.update(kind="action", cmd=spec["cmd"], title=spec["title"])
    else:
        pops = T.pd_popups(spec)
        cv = spec.get("display_cvar", cvar)
        vals = []
        for i, (lab, cmd) in enumerate(pops):
            if spec["type"] == "pulldown":
                vals.append(T.fs.num(spec["options"][i][1]))
            else:
                m = re.search(r"\b%s\s+(-?\d+(?:\.\d+)?)(?:\s|;|$)" % re.escape(cv), cmd)
                vals.append(m.group(1) if m else None)
        if kind == "res_pd" or None in vals or len(pops) > 5 or len(set(vals)) != len(vals) or len(pops) < 2:
            d.update(kind="window", res=(kind == "res_pd"))
        else:
            d.update(kind="select", gcv=cv, positions=[[lab, cmd, v] for (lab, cmd), v in zip(pops, vals)])
    d["_spec"] = spec
    return d


def controls_items():
    C = T.urc_blocks(T.COOPCTL_URC)

    def b(name):
        body = T.find(C, "Button", name=name)
        return T.bval(body, "title"), T.bval(body, "stuffcommand"), T.bval(body, "clicksound")
    mouse = [{"key": "Sens", "kind": "knob", "label": "Mouse Speed", "cvar": "sensitivity", "lo": 1.0, "hi": 20.0, "step": 1.0,
              "stype": "float", "capL": "SLOW", "capR": "FAST"},
             {"key": "Invert", "kind": "toggle", "label": "Invert Mouse", "cvar": "m_invert_pitch", "invert": False,
              "extra": ['checked_command "set m_pitch -0.022"', 'unchecked_command "set m_pitch 0.022"']},
             {"key": "Filter", "kind": "toggle", "label": "Mouse Smoothing", "cvar": "m_filter", "invert": False, "extra": []},
             {"key": "Run", "kind": "toggle", "label": "Always Run", "cvar": "cl_run", "invert": False, "extra": []}]

    def key(k, name, lit, inverses, label=None):
        t, cmd, snd = b(name)
        return {"key": k, "kind": "key", "label": label or t, "cvar": "", "lit": lit, "inverses": inverses, "cmd": cmd, "sound": snd}

    def act(k, name, label=None):
        t, cmd, snd = b(name)
        return {"key": k, "kind": "action", "label": label or t, "cvar": "", "cmd": cmd, "title": t, "sound": snd}
    pad = [key("PadAuto", "btnEnable", "in_padGame<0", ["in_padGame>=0"]),
           key("PadOff", "btnDisable", "in_padGame>=0 in_padGame<1", ["in_padGame<0", "in_padGame>0"]),
           key("PadOn", "btnOn", "in_padGame>0", ["in_padGame<=0"])]
    aa = [key("AAOn", "btnAAOn", "coop_aimAssist", ["!coop_aimAssist"]), key("AAOff", "btnAAOff", "!coop_aimAssist", ["coop_aimAssist"])]
    look = [act("LookSlow", "btnLookSlow"), act("LookNorm", "btnLookNorm"), act("LookFast", "btnLookFast")]
    aim = [act("Aim", "btnAim")]
    return [{"title": "CONTROLS", "sections": [{"title": "MOUSE", "items": mouse}, {"title": "GAMEPAD IN GAME", "items": pad},
                                                {"title": "AIM ASSIST", "items": aa}, {"title": "LOOK SPEED", "items": look},
                                                {"title": "GAMEPAD AIM", "items": aim}]}]


def water_page():
    """[2026-12-03, user: "I'm not a fan of a separate button for reflections build it into the radio like the other
    settings"] GRAPHICS page 3, REFLECTIONS: real reflections + the water extras (gen_menu_graphics.WATER_REFLECT_ITEMS,
    the same table Post-FX page 3 lists). Their rows are pulldowns whose AUTO value (-1, the shipped seed, TRAPS T7) is
    not one of the picks, so on this page:
      - an Off/On pulldown is a TOGGLE with a lamp, built from buttons that write the pick commands; AUTO lights the lamp
        iff its readout alias says On (shore foam, ripples: on; caustics: off), so the lamp always tells the truth;
      - a longer pulldown is a SELECT whose AUTO value rests on the detent its alias names (r_hzmReflect -1 =
        "Real + You (default)" -> the Real + You detent), and a click on the knob steps on from there."""
    W = T.gmg.WATER_REFLECT_ITEMS
    page = {"title": "REFLECTIONS", "sections": [{"title": "GLASS & METAL", "items": [norm_item(it) for it in W[:1]]},
                                                 {"title": "WATER", "items": [norm_item(it) for it in W[1:]]}]}
    for sec in page["sections"]:
        for d in sec["items"]:
            assert d["kind"] == "select", d["key"]
            spec = d["_spec"]
            (av, alab), = spec["aliases"]
            av, base = T.fs.num(av), alab.replace(" (default)", "")
            pos = d["positions"]
            if [p_[0] for p_ in pos] == ["Off", "On"] and [p_[2] for p_ in pos] == ["0", "1"]:
                cv = d.pop("gcv")
                d.pop("positions")
                assert base in ("On", "Off"), (d["key"], alab)
                on, off = ("%s!=0" % cv, "%s==0" % cv) if base == "On" else ("%s==1" % cv, "%s!=1" % cv)
                d.update(kind="toggle", pd=True, on=on, off=off, on_cmd=pos[1][1], off_cmd=pos[0][1])
            else:
                j = [p_[0] for p_ in pos].index(base)
                d["auto"] = [[av, j]]
    return page


def defaults_extra(radio):
    """the GRAPHICS radio's DEFAULTS also resets its REFLECTIONS page (rows outside the GRAPHICS station table, so not in
    coop_wr_graphicsdefaults.cfg): each row back to its coop_defaults.cfg seed"""
    if radio != "graphics":
        return ""
    seeds = T.gmg.defaults_seeds()
    return "".join(" ; seta %s %s" % (it[3], seeds[it[3]]) for it in T.gmg.WATER_REFLECT_ITEMS)


_PAGES = {}


def set_pages():
    if _PAGES:
        return _PAGES
    gmg = T.gmg
    P = T.station_pages(gmg.defaults_seeds(), gmg.registered_defaults())
    V, G = P["VIDEO"][0][2], P["GRAPHICS"][0][2]

    def pg(title, secs):
        return {"title": title, "sections": [{"title": t, "items": [norm_item(it) for it in items]} for _c, t, items in secs]}
    _PAGES.update({"video": [pg("DISPLAY", [s for s in V if s[1] == "DISPLAY"]), pg("PICTURE", [s for s in V if s[1] != "DISPLAY"])],
                   "graphics": [pg("LIGHTING", G[:1]), pg("GEOMETRY", G[1:]), water_page()],
                   "effects": [pg(t, secs) for _i, t, secs in P["EFFECTS"]],
                   "controls": controls_items(),
                   "gameplay": [pg(t, secs) for _i, t, secs in P["GAMEPLAY"]]})
    return _PAGES


def sets_spec():
    out = {}
    for radio in SETS:
        pages = set_pages()[radio]
        out[radio] = {"pages": [{"title": p["title"], "sections": [{"title": s["title"], "items": [{k: v for k, v in it.items() if k != "_spec"}
                                                                                                   for it in s["items"]]} for s in p["sections"]]}
                                for p in pages]}
    return out


def set_layout(radio):
    return json.load(open(os.path.join(R.BO, "rset_%s.json" % radio)))


def _rect80(lay, c, w=80):
    return bc_rect(lay, c[0], c[1], w, w)


def build_set(radio):
    pages = set_pages()[radio]
    L = set_layout(radio)
    assert len(L["pages"]) == len(pages), "DRIFT %s: page count (re-run spec + radio_faces.py + the renders)" % radio
    W_ = []
    multi = len(pages) > 1
    pre = "r" + radio[:2].upper()
    for lay_, g in (("c", "ui_menuCenter"), ("s", "!ui_menuCenter")):
        if lay_ == "c":
            W_.append(art(pre + "BdW", (-249, 0, 1138, 480), "bd_rs_%s_w" % radio, g, noparentclip=True))
        for pi in range(len(pages)):
            gp = T.gate(g, "%s==%d" % (PAGE_CV, pi) if multi else "")
            W_.append(art("%sBd%d%s" % (pre, pi, lay_), (0, 0, 640, int(round(R.TILE_C_H if lay_ == "c" else R.TILE_S_H))),
                          "bd_rs_%s_p%d_%s" % (radio, pi, lay_), gp, noparentclip=True))
    for lay_, g in (("c", "ui_menuCenter"), ("s", "!ui_menuCenter")):
        if multi:
            ps = L["pageswitch"]
            for k, pos in enumerate(ps["positions"]):
                gk = T.gate(g, "%s==%d" % (PAGE_CV, k))
                W_.append(art("%sPsw%d%s" % (pre, k, lay_), _rect80(lay_, ps["c"]), "rs_%s_sel_%d" % (radio, (pos["angle"] + 60) // 15), gk))
                bx, by, bw, bh = pos["box"]
                W_.append(T.W("%sPswB%d%s" % (pre, k, lay_), "Button", bc_box(lay_, bx - 4, by - 1, bw + 4, bh + 2), fg=CLEAR, bg=CLEAR, gate=g,
                              raw=['clicksound "sound/menu/scroll.wav"', 'stuffcommand "set %s %d"' % (PAGE_CV, k)]))
                W_.append(T.W("%sPswS%d%s" % (pre, k, lay_), "Button", bc_rect(lay_, ps["c"][0], ps["c"][1], 30, 30), fg=CLEAR, bg=CLEAR, gate=gk,
                              raw=['clicksound "sound/menu/scroll.wav"', 'stuffcommand "set %s %d"' % (PAGE_CV, (k + 1) % len(pages))]))
        for pi, (page, lp) in enumerate(zip(pages, L["pages"])):
            gp = T.gate(g, "%s==%d" % (PAGE_CV, pi) if multi else "")
            items = [it for s in page["sections"] for it in s["items"]]
            assert [it["key"] for it in items] == [c["key"] for c in lp["cells"]], "DRIFT %s page %d: items changed" % (radio, pi)
            for it, c in zip(items, lp["cells"]):
                n = "%s%d%s%s" % (pre, pi, it["key"], lay_)
                k = it["kind"]
                cv = it["cvar"]
                if k == "knob":
                    lo, hi = it["lo"], it["hi"]
                    for st in range(11):
                        W_.append(art("%sK%02d" % (n, st), _rect80(lay_, c["c"]), "rs_%s_knob_%02d" % (radio, st), T.gate(gp, gate_range(cv, lo, hi, st))))
                    none = rsh("rbc_none")
                    raw = ['thumbshader "%s" "%s"' % (none, none), 'leftshader "%s" "%s"' % (none, none), 'rightshader "%s" "%s"' % (none, none),
                           'linkcvar "%s"' % cv, "slidertype " + it["stype"], "setrange %s %s" % (T.fs.num(lo), T.fs.num(hi)),
                           "stepsize " + T.fs.num(it["step"])]
                    W_.append(T.W(n + "Sl", "Slider", bc_rect(lay_, c["c"][0], c["c"][1], 56, 30), fg=WHITE, bg=CLEAR, shader=none, gate=gp, raw=raw))
                elif k == "toggle":
                    if it.get("pd"):
                        on_g, off_g = it["on"], it["off"]
                    else:
                        on_g, off_g = ("!" + cv, cv) if it.get("invert") else (cv, "!" + cv)
                    W_.append(art(n + "TOn", _rect80(lay_, c["c"]), "rs_%s_tog_on" % radio, T.gate(gp, on_g)))
                    W_.append(art(n + "TOff", _rect80(lay_, c["c"]), "rs_%s_tog_off" % radio, T.gate(gp, off_g)))
                    W_.append(art(n + "LOn", _rect80(lay_, c["lamp"], 40), "rs_%s_lamp_on" % radio, T.gate(gp, on_g)))
                    W_.append(art(n + "LOff", _rect80(lay_, c["lamp"], 40), "rs_%s_lamp_off" % radio, T.gate(gp, off_g)))
                    if it.get("pd"):
                        # a pulldown row (water_page): one button per state, each writing the other pick
                        for bn, bg_, bcmd in (("BOn", off_g, it["on_cmd"]), ("BOff", on_g, it["off_cmd"])):
                            W_.append(T.W(n + bn, "Button", bc_box(lay_, *c["cell"]), fg=CLEAR, bg=CLEAR, gate=T.gate(gp, bg_),
                                          raw=['clicksound "sound/menu/scroll.wav"', 'stuffcommand "%s"' % bcmd]))
                    else:
                        raw = ['linkcvar "%s"' % cv, 'checked_shader "%s"' % T.fs.ROW_SHADER, 'unchecked_shader "%s"' % T.fs.ROW_SHADER] + list(it.get("extra", []))
                        W_.append(T.W(n + "Cb", "CheckBox", bc_box(lay_, *c["cell"]), fg=WHITE, bg=CLEAR, gate=gp, raw=raw))
                elif k == "key":
                    lit = it["lit"]
                    W_.append(art(n + "TOn", _rect80(lay_, c["c"]), "rs_%s_tog_on" % radio, T.gate(gp, lit)))
                    W_.append(art(n + "LOn", _rect80(lay_, c["lamp"], 40), "rs_%s_lamp_on" % radio, T.gate(gp, lit)))
                    for j, inv in enumerate(it["inverses"]):
                        W_.append(art(n + "TOff%d" % j, _rect80(lay_, c["c"]), "rs_%s_tog_off" % radio, T.gate(gp, inv)))
                        W_.append(art(n + "LOff%d" % j, _rect80(lay_, c["lamp"], 40), "rs_%s_lamp_off" % radio, T.gate(gp, inv)))
                        W_.append(T.W(n + "B%d" % j, "Button", bc_box(lay_, *c["cell"]), fg=CLEAR, bg=CLEAR, gate=T.gate(gp, inv),
                                      raw=['clicksound "%s"' % (it.get("sound") or "sound/menu/apply.wav"), 'stuffcommand "%s"' % it["cmd"]]))
                elif k == "action":
                    W_.append(T.W(n + "B", "Button", bc_box(lay_, *c["cell"]), fg=CLEAR, bg=CLEAR, gate=gp,
                                  raw=['clicksound "%s"' % (it.get("sound") or "sound/menu/apply.wav"), 'stuffcommand "%s"' % it["cmd"]]))
                elif k == "select":
                    gcv = it["gcv"]
                    npos = len(it["positions"])
                    for j, (lab, cmd, v) in enumerate(it["positions"]):
                        a = c["positions"][j]["angle"]
                        gv = T.gate(gp, "%s==%s" % (gcv, v))
                        W_.append(art("%sP%d" % (n, j), _rect80(lay_, c["c"]), "rs_%s_sel_%d" % (radio, (a + 60) // 15), gv))
                        bx, by, bw, bh = c["positions"][j]["box"]
                        W_.append(T.W("%sPB%d" % (n, j), "Button", bc_box(lay_, bx - 4, by - 1, bw + 4, bh + 2), fg=CLEAR, bg=CLEAR, gate=gp,
                                      raw=['clicksound "sound/menu/scroll.wav"', 'stuffcommand "%s"' % cmd]))
                        nxt = it["positions"][(j + 1) % npos][1]
                        W_.append(T.W("%sPS%d" % (n, j), "Button", bc_rect(lay_, c["c"][0], c["c"][1], 30, 30), fg=CLEAR, bg=CLEAR, gate=gv,
                                      raw=['clicksound "sound/menu/scroll.wav"', 'stuffcommand "%s"' % nxt]))
                    # water_page: an AUTO value whose readout alias names a position rests on that position's detent
                    for av, j in it.get("auto", []):
                        ga = T.gate(gp, "%s==%s" % (gcv, av))
                        W_.append(art("%sPA%d" % (n, j), _rect80(lay_, c["c"]), "rs_%s_sel_%d" % (radio, (c["positions"][j]["angle"] + 60) // 15), ga))
                        W_.append(T.W("%sPSA%d" % (n, j), "Button", bc_rect(lay_, c["c"][0], c["c"][1], 30, 30), fg=CLEAR, bg=CLEAR, gate=ga,
                                      raw=['clicksound "sound/menu/scroll.wav"', 'stuffcommand "%s"' % it["positions"][(j + 1) % npos][1]]))
                    # a value no position stamps (a preset's custom value, an engine 'auto'): the knob rests on the unmarked
                    # detent above the first legend, and a click on it steps to the first position
                    used = {p_["angle"] for p_ in c["positions"]}
                    gnone = T.gate(gp, " ".join(["%s!=%s" % (gcv, v) for _l, _c, v in it["positions"]] +
                                                ["%s!=%s" % (gcv, av) for av, _j in it.get("auto", [])]))
                    if -60 not in used:
                        W_.append(art(n + "PX", _rect80(lay_, c["c"]), "rs_%s_sel_0" % radio, gnone))
                    W_.append(T.W(n + "PSX", "Button", bc_rect(lay_, c["c"][0], c["c"][1], 30, 30), fg=CLEAR, bg=CLEAR, gate=gnone,
                                  raw=['clicksound "sound/menu/scroll.wav"', 'stuffcommand "%s"' % it["positions"][0][1]]))
                elif k == "window":
                    wx, wy, ww, wh = c["window"]
                    spec = it["_spec"]
                    if it.get("res"):
                        W_.append(T.W(n + "VW", "Label", bc_box(lay_, wx + 4, wy, ww / 2 - 12, wh), fg=AMBER_TXT, bg=CLEAR, font="verdana-12", gate=gp,
                                      align="right", linkcvar="r_customwidth"))
                        W_.append(T.text(n + "VX", bc_box(lay_, wx + ww / 2 - 8, wy, 16, wh), "x", "verdana-12", AMBER_TXT, "center", gp))
                        W_.append(T.W(n + "VH", "Label", bc_box(lay_, wx + ww / 2 + 8, wy, ww / 2 - 28, wh), fg=AMBER_TXT, bg=CLEAR, font="verdana-12",
                                      gate=gp, align="left", linkcvar="r_customheight"))
                    else:
                        W_.append(T.W(n + "V", "Label", bc_box(lay_, wx + 4, wy, ww - 24, wh), fg=AMBER_TXT, bg=CLEAR, font="verdana-12", gate=gp,
                                      raw=T.pd_value_body(it["key"], spec) + ["textalign left"]))
                    praw = ['menushader "MENU" "textures/mohmenu/trans_click"', 'selmenushader "MENU" "textures/mohmenu/trans_click"']
                    for lab, cmd in T.pd_popups(spec):
                        praw.append('addpopup "MENU" "%s" command "%s"' % (lab, cmd))
                    W_.append(T.W(n + "Pd", "PulldownMenuContainer", bc_box(lay_, wx, wy, ww, wh), fg=WHITE, bg=CLEAR, gate=gp, raw=praw,
                                  popups=T.pd_popups(spec)))
        if radio == "controls":
            bx, by, bw, bh = L["bindcard"]
            W_.append(T.W(pre + "bindlist" + lay_, "FakkBindList", bc_box(lay_, bx + 8, by + 22, bw - 16, bh - 30), title="BindList", fg=(0, 0, 0, 1),
                          gate=g, raw=["bindheaderfix 1", "filename ui/hzm_bind.scr"]))
    W_ += key_button(pre + "Back", (8, 448, 96, 24), "BACK", R.exit_zoom(radio) + "popmenu 1", "", sound="sound/menu/back.wav")
    W_ += key_button(pre + "Defaults", (272, 448, 96, 24), "DEFAULTS", T.defaults_cmd(DEFAULTS_TAB[radio]) + defaults_extra(radio), "",
                     sound="sound/menu/apply.wav")
    if radio == "gameplay":      # [firstrun v1.10.114] opens the first-launch setup again (docs/tools/gen_firstrun.py)
        W_ += key_button(pre + "Setup", (404, 448, 96, 24), "SETUP", "exec ui/setup/open.cfg", "", sound="sound/menu/apply.wav")
    W_ += key_button(pre + "Apply", (536, 448, 96, 24), "APPLY", "ui_checkrestart; " + R.exit_zoom(radio) + "popmenu 0", "", primary=True, sound="sound/menu/apply.wav")
    return W_


def emit_shader():
    L = ["// HZM option radios. GENERATED by docs/tools/gen_menu_radio.py - DO NOT HAND-EDIT. Retail mohmenu.shader idiom (as hzm_room.shader).", ""]
    for stem in sorted(R.USED):
        base = os.path.join(R.FIXES, "textures", "mohmenu", "hzm_theme", stem)
        ext = ".jpg" if os.path.exists(base + ".jpg") else ".tga"
        L += ["hzm_rd_" + stem, "{", "   nomipmaps", "   nopicmip", "   cull none", "   force32bit", "   surfaceparm nolightmap",
              "   {", "      clampMap %s%s%s" % (R.TEXREL, stem, ext), "      rgbgen global",
              "      blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA", "   }", "}", ""]
    return "\n".join(L)
