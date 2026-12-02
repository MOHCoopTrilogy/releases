#!/usr/bin/env python3
"""[flgroups 2026-12-01] flanimconv.py: the FSM table from flfsm.py's ids (adds the 1_1 MG-nest crew) and the clip
lengths of every FSM clip (level.fl_fsm_t[id], seconds) - the crew driver (anim/fl_walk.scr::crew*) and the gunner's
turret burst read them. usage: patch_flanimconv.py <flanimconv.py> <ids.py.txt>"""
import re
import sys

P, IDS = sys.argv[1], sys.argv[2]
s = open(P, encoding="utf-8").read()
new = open(IDS, encoding="utf-8").read().rstrip("\n")
m = re.search(r"^FSM = \{\n.*?^\}", s, re.S | re.M)
if not m:
    raise SystemExit("no FSM table")
s = s[:m.start()] + new + s[m.end():]

a = '''        ex.setdefault("fsm%d" % aid, '\\tlevel.fl_fsm_a[%d] = "%s"' % (aid, alias))
        if move:'''
b = '''        ex.setdefault("fsm%d" % aid, '\\tlevel.fl_fsm_a[%d] = "%s"' % (aid, alias))
        # [flgroups 2026-12-01] every FSM clip's length (the MG crew driver waits on it; the gunner's burst range)
        ex.setdefault("fsmt%d" % aid, '\\tlevel.fl_fsm_t[%d] = %.3f' % (aid, info["secs"]))
        if move:'''
if "fsmt%d" not in s:
    if s.count(a) != 1:
        raise SystemExit("anchor fsm_a")
    s = s.replace(a, b)
open(P, "w", encoding="utf-8", newline="\n").write(s)
print("ok")
