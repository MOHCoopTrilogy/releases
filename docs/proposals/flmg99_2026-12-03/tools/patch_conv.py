"""[flmg99] converter patch (flanimconv FSM_MG + shot marks, flpack MMGPoint gun type) on wt_flmg99"""
R = r"H:/hzm_work/wt_flmg99/docs/tools/frontline/"


def sub(fn, old, new):
    t = open(R + fn, newline="").read()
    old = old.replace("\n", "\r\n")
    new = new.replace("\n", "\r\n")
    if t.count(old) != 1:
        raise SystemExit("%s: found %d: %r" % (fn, t.count(old), old[:80]))
    open(R + fn, "w", newline="").write(t.replace(old, new))


sub("flanimconv.py", """def _fsm_ids(level, classes):
    out = set()
    for c in list(classes or ()) + ["SoldierA_Roamer"]:     # Roamer's own families (909): every soldier
        lv, ids = FSM.get(c, ("", ()))
        if level in lv.split():
            out.update(ids)
    return sorted(out)
""", """# [flmg99 2026-12-03] SoldierA_Roamer's own mounted-gun machine (b1 970-997; anim/fl_mg.scr, FIDELITY AN44): a soldier
# the MMGPoint claim rule runs to a gun mounts (853 / 2971), idles on it (776 / 777 or 2963-2965), fires (784 / 2967) and
# pauses (826 / 2966), is hit (823 / 2969 / 2970), dies (810 / 2968 / 2972) and leaves it (865). Anchor & Anvil only:
# on Sealed Orders no runner mans a gun in the original (TRACE_mg_ambush_end) and the nest crew has its own clips.
# FL_MGGUN=0: none
FSM_MG = ("1_3", (776, 777, 784, 810, 823, 826, 853, 865, 2963, 2964, 2965, 2966, 2967, 2968, 2969, 2970, 2971, 2972))
# the fire clips whose 0xc804 marks fire the gun (level.fl_fsm_sh[id][k], seconds; coop_flmgshot)
FSM_SHOTS = (784, 2967)


def _fsm_ids(level, classes):
    out = set()
    for c in list(classes or ()) + ["SoldierA_Roamer"]:     # Roamer's own families (909): every soldier
        lv, ids = FSM.get(c, ("", ()))
        if level in lv.split():
            out.update(ids)
    if os.environ.get("FL_MGGUN", "1") == "1" and level in FSM_MG[0].split():
        out.update(FSM_MG[1])
    return sorted(out)
""")

OLD2 = """        ex.setdefault("fsmt%d" % aid, '\\tlevel.fl_fsm_t[%d] = %.3f' % (aid, info["secs"]))
"""
sub("flanimconv.py", OLD2, OLD2 + """        if aid in FSM_SHOTS:     # [flmg99] the shot marks (anim/fl_mg.scr::marks)
            for k_, s_ in enumerate(_shots(emt, ci), 1):
                ex.setdefault("fsmsh%d_%d" % (aid, k_), '\\tlevel.fl_fsm_sh[%d][%d] = %.3f' % (aid, k_, s_))
""")

sub("flpack.py", """            lines.append(f'	level.fl_mmg[{nmp}] = {o}')
""", """            lines.append(f'	level.fl_mmg[{nmp}] = {o}')
            # [flmg99] the gun type m45 = GETWAYPOINTINFO(point, 1, 6) (XBE 0x22a50 case 6): 2 when word 28 has bit 4,
            # else 1 - which clip set the Roamer gun machine plays (anim/fl_mg.scr, FIDELITY AN44)
            w28_ = flscene.words(e)[28] if len(flscene.words(e)) > 28 else 8
            lines.append(f'\\tlevel.fl_mmg_t[{nmp}] = {2 if w28_ & 4 else 1}')
""")
print("ok")
