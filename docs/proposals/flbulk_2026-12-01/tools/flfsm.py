#!/usr/bin/env python3
"""[flbulk 2026-12-01] Frontline behaviour-script animation machines -> MOHAA script (anim/fl_fsm.scr).

Reads the cbsdis listings of the disc's soldier classes (the user's own disc, local only) and translates each
animation family (a root state of behaviour 1 and every state its code can reach) into one MOHAA thread that returns
the NEXT clip a man of that class plays, exactly as the disc's state machine picks it:
  - a state's ENTRY block runs when the state is set; its 'on event E' block when the clip it played posts E
    (PLAYANIMATION(id, E, x): E is posted at the clip's end);
  - 'setstate N' takes effect at the block's 'wait' (the code after it still runs: a later PLAYANIMATION wins);
  - m<N> are the man's own variables (self.fm_m<N>), local<N> the block's locals, GETRANDOMINTEGER(a, b) is a..b
    inclusive (randomint), call L0104(m29.f22) = his weapon class (wclass: 5 pistol, 6 sniper, 8 magazine gun,
    9 Panzerschreck, else 0 - as fl_walk.scr reads it, FL FIDELITY AN21).
Only families whose every statement is in that subset are emitted; the rest are listed with the reason (the
FIDELITY 'not decoded' list). Messages to behaviour 0 (SENDEVENTSELF / SENDEVENT / SENDEVENTPARENT / AISENDFLAG) and
the pose-state writes m29.f38 have no MOHAA consumer: dropped, listed per family.

usage: flfsm.py <out fl_fsm.scr> <out report.tsv> <out ids.json>
The family list (class, root, the MOHAA situation it serves) is FAMILIES below."""
import json
import os
import re
import sys
import collections

L11 = r"H:/hzm_work/flpolish/cbs_decode/listings"
L13 = r"H:/hzm_work/flbulk/lst13"
PLAY = ("PLAYANIMATION", "bi_4c")
why_note = []          # 'taken as' notes from expr(), drained into the family's notes      # bi_4c (0x4c, XBE 0x1ff20) = PLAYANIMATION with actor byte +0x23d1 = 0
NOOP_CALLS = ("SENDEVENTSELF", "SENDEVENT", "SENDEVENTPARENT", "AISENDFLAG", "SENDMESSAGE", "SETGRAVITY")


class Listing:
    """one class listing: per behaviour the state table (entry label, parent state, event -> label) and the code"""

    def __init__(self, path):
        self.path = path
        self.cls = os.path.basename(path)[:-4]
        self.parent = None
        self.beh = {}
        cur = None
        st = None
        for ln in open(path, encoding="latin-1").read().splitlines():
            m = re.match(r"; class (\S+)\s+parent (\S+)", ln)
            if m:
                self.parent = None if m.group(2) == "(none)" else m.group(2)
                continue
            m = re.match(r"; ==== behaviour (\d+)", ln)
            if m:
                cur = {"states": {}, "code": [], "labels": {}}
                self.beh[int(m.group(1))] = cur
                continue
            if cur is None:
                continue
            m = re.match(r";   state (\d+): entry (L[0-9a-f]+)\s+parent-state (\d+)", ln)
            if m:
                st = {"entry": m.group(2), "parent": int(m.group(3)), "ev": {}, "watch": []}
                cur["states"][int(m.group(1))] = st
                continue
            m = re.match(r";       on event (\d+) \(.*\) -> (L[0-9a-f]+)", ln)
            if m and st is not None:
                st["ev"][int(m.group(1))] = m.group(2)
                continue
            m = re.match(r";       watcher (L[0-9a-f]+)", ln)
            if m and st is not None:
                st["watch"].append(m.group(1))
                continue
            if ln.startswith(";"):
                continue
            m = re.match(r"(L[0-9a-f]+):", ln)
            if m:
                cur["labels"][m.group(1)] = len(cur["code"])
                cur["code"].append(("label", m.group(1)))
                continue
            m = re.match(r"\s+[0-9a-f]+\s+\(left on stack\) (.+)$", ln)
            if m:
                cur["code"].append(("stack", m.group(1).strip()))
                continue
            m = re.match(r"\s+[0-9a-f]{4}\s+(.+)$", ln)
            if m:
                cur["code"].append(("op", m.group(1).strip()))


LIST = {}


def listing(level, cls):
    k = (level, cls)
    if k not in LIST:
        p = os.path.join(L11 if level == "1_1" else L13, cls + ".lst")
        LIST[k] = Listing(p) if os.path.exists(p) else None
    return LIST[k]


def find_state(level, cls, s):
    """(listing, state record) for state s of behaviour 1, following the class's parents"""
    c = cls
    while c:
        L = listing(level, c)
        if L is None:
            return None, None
        b = L.beh.get(1)
        if b and s in b["states"]:
            return L, b["states"][s]
        c = L.parent
    return None, None


def handler(level, cls, s, ev):
    """the label that handles event ev in state s (own, then the parent states, then the class's parents)"""
    seen = 0
    while s is not None and seen < 8:
        seen += 1
        L, st = find_state(level, cls, s)
        if st is None:
            return None, None
        if ev in st["ev"]:
            return L, st["ev"][ev]
        if s == 0:
            return None, None
        s = st["parent"]
    return None, None


TOK = re.compile(r"\s*(GETRANDOMINTEGER|call [A-Za-z_0-9]+:b\d:L[0-9a-f]+\([^)]*\)|call L[0-9a-f]+\([^)]*\)|"
                 r"m\d+\.f\d+|m\d+|local\d+|\d+\.\d+f?|\d+|&&|\|\||==|!=|<=|>=|[<>!()+\-*/,]|[A-Za-z_][A-Za-z_0-9]*)")


def expr(s, why):
    """listing expression -> MOHAA expression (None + a reason if outside the subset)"""
    out, i, toks = [], 0, []
    s = s.strip()
    while i < len(s):
        m = TOK.match(s, i)
        if not m:
            why.append("expr '%s'" % s)
            return None
        toks.append(m.group(1))
        i = m.end()
    j = 0
    prev = None
    while j < len(toks):
        t = toks[j]
        if t == "GETRANDOMINTEGER":
            # GETRANDOMINTEGER ( a , b )
            depth, k, args, cur = 0, j + 1, [], []
            while k < len(toks):
                if toks[k] == "(":
                    depth += 1
                    if depth == 1:
                        k += 1
                        continue
                if toks[k] == ")":
                    depth -= 1
                    if depth == 0:
                        args.append(cur)
                        break
                if toks[k] == "," and depth == 1:
                    args.append(cur)
                    cur = []
                else:
                    cur.append(toks[k])
                k += 1
            if len(args) != 2:
                why.append("GETRANDOMINTEGER args")
                return None
            a = expr(" ".join(args[0]), why)
            b = expr(" ".join(args[1]), why)
            if a is None or b is None:
                return None
            out.append("(%s + (randomint (%s - %s + 1)))" % (a, b, a))
            j = k + 1
            prev = ")"
            continue
        if t.startswith("call "):
            if re.match(r"call (SoldierA_Roamer:b1:)?L0104\(m29\.f22\)", t):
                out.append("local.wc")
            else:
                why.append("call %s" % t[5:])
                return None
        elif re.match(r"m29\.f(13|14)$", t):
            out.append("self.fl_f%s" % t[5:])          # f13 / f14 aggressiveness bytes (fl_walk.scr reads them)
        elif re.match(r"m29\.f(38|39|40)$", t):
            out.append("self.fm_f%s" % t[5:])          # his pose state / hit after-effect / hit-before: kept per man
        elif re.match(r"m29\.f(16|29)$", t):
            out.append("0")                            # [flbulk] his target object / its state: taken as none (listed)
            why_note.append("m29.f%s (target) taken as 0" % t[5:])
        elif re.match(r"m\d+\.f\d+$", t):
            why.append("record field %s" % t)
            return None
        elif re.match(r"m\d+$", t):
            out.append("self.fm_%s" % t)
        elif re.match(r"local\d+$", t):
            out.append("local.l%s" % t[5:])
        elif re.match(r"\d+\.\d+f?$", t):
            out.append(t.rstrip("f"))
        elif re.match(r"\d+$", t):
            out.append(t)
        elif t == "-" and (prev is None or prev in ("(", ",", "&&", "||", "==", "!=", "<", ">", "<=", ">=", "!",
                                                    "+", "-", "*", "/")):
            out.append("0 -")                         # no bare negatives (a parse killer in MOHAA script)
        elif t in ("&&", "||", "==", "!=", "<=", ">=", "<", ">", "!", "(", ")", "+", "-", "*", "/"):
            out.append(t)
        else:
            why.append("name %s" % t)
            return None
        prev = t
        j += 1
    r = " ".join(out)
    r = r.replace("( ", "(").replace(" )", ")").replace("! ", "!")
    r = r.replace("!!", "")          # double negation = the value's truth
    return "(%s)" % r if "0 -" in r and not r.startswith("(") else r


def walk(level, cls, label, why, notes):
    """the code reachable from label in listing cls (the listing that owns the label): indices in listing order,
    labels kept. Returns (listing, [indices])"""
    L = listing(level, cls)
    if L is None or label not in L.beh[1]["labels"]:
        why.append("label %s not found" % label)
        return None, []
    code, labels = L.beh[1]["code"], L.beh[1]["labels"]
    seen, todo = set(), [labels[label]]
    while todo:
        i = todo.pop()
        while i < len(code) and i not in seen:
            seen.add(i)
            k, t = code[i]
            if k == "op":
                m = re.match(r"(?:if \(.*\) )?goto (L[0-9a-f]+)$", t)
                if m:
                    if m.group(1) not in labels:
                        why.append("goto %s" % m.group(1))
                    else:
                        todo.append(labels[m.group(1)])
                    if t.startswith("goto"):
                        break
                if t == "wait" or t.startswith("return"):
                    break
            i += 1
    return L, sorted(seen)


def family(level, cls, root):
    """translate one family. Returns dict: ok, why, notes, ids, code (MOHAA lines), states"""
    why, notes = [], []
    key = "%s_%d" % (cls, root)
    states, todo = [], [root]
    blocks = {}          # (state, ev or None) -> label
    owner = {}           # label -> listing
    ids = set()
    while todo:
        s = todo.pop()
        if s in states:
            continue
        L, st = find_state(level, cls, s)
        if st is None:
            why.append("state %d not in the listing" % s)
            continue
        states.append(s)
        lab = st["entry"]
        blocks[(s, None)] = (L.cls, lab)
        if st["watch"]:
            notes.append("state %d watcher ignored (its exit condition is not decoded; the man leaves the family when "
                         "MOHAA's AI leaves the situation)" % s)
        # every block of the state: entry + the handlers of the events its plays post
        pend = [(L.cls, lab)]
        done = set()
        while pend:
            lc, lb = pend.pop()
            if (lc, lb) in done:
                continue
            done.add((lc, lb))
            LL, idx = walk(level, lc, lb, why, notes)
            if LL is None:
                continue
            owner[(lc, lb)] = LL
            for i in idx:
                k, t = LL.beh[1]["code"][i]
                if k != "op":
                    continue
                m = re.match(r"(%s)\((\d+), (\d+), (.*)\)$" % "|".join(PLAY), t)
                if m:
                    ids.add(int(m.group(2)))
                    ev = int(m.group(3))
                    HL, hl = handler(level, cls, s, ev)
                    if hl and (s, ev) not in blocks:
                        blocks[(s, ev)] = (HL.cls, hl)
                        pend.append((HL.cls, hl))
                    elif not hl:
                        notes.append("state %d: no handler for event %d (clip end)" % (s, ev))
                    continue
                m = re.match(r"setstate (\S+)$", t)
                if m:
                    if m.group(1).isdigit():
                        todo.append(int(m.group(1)))
                    elif re.match(r"m\d+$", m.group(1)):
                        # a state number held in a member: every state constant the listing assigns to it (>= 100,
                        # so its uses as a counter are not taken for states)
                        for _k, tt in LL.beh[1]["code"]:
                            mm = re.match(r"%s = (\d+)$" % m.group(1), tt) if _k == "op" else None
                            if mm and int(mm.group(1)) >= 100:
                                todo.append(int(mm.group(1)))
                    else:
                        why.append("setstate %s" % m.group(1))
        # handlers of other events in the state (not posted by its clips): listed
        for ev, lb in sorted(st["ev"].items()):
            if (s, ev) not in blocks:
                notes.append("state %d on event %d ignored" % (s, ev))
    # emit
    out = []
    P = "fm_%s_" % re.sub(r"[^A-Za-z0-9]", "", key)
    out.append("%s:" % ("fsm_" + key))
    out.append("\tlocal.wc = waitthread wclass")
    out.append("\tif (self.fm_k != \"%s\")" % key)
    out.append("\t{")
    out.append("\t\tself.fm_k = \"%s\"" % key)
    out.append("\t\tself.fm_s = %d" % root)
    out.append("\t\tself.fm_e = NIL")
    out.append("\t}")
    out.append("\tlocal.play = NIL")
    out.append("\tlocal.pev = NIL")
    out.append("\tlocal.guard = 0")
    out.append("%stop:" % P)
    out.append("\tlocal.guard++")
    out.append("\tif (local.guard > 40)")
    out.append("\t{")
    out.append("\t\tprintln (\"^~^~^ FLFSM \" + self.entnum + \" %s loops at \" + self.fm_s)" % key)
    out.append("\t\tself.fm_k = NIL")
    out.append("\t\tend")
    out.append("\t}")
    out.append("\tlocal.ns = NIL")
    out.append("\tlocal.s = self.fm_s")
    out.append("\tlocal.ev = self.fm_e")
    out.append("\tself.fm_e = NIL")
    for (s, ev), lb in sorted(blocks.items(), key=lambda kv: (kv[0][0], -1 if kv[0][1] is None else kv[0][1])):
        cond = "local.ev == NIL" if ev is None else "local.ev == %d" % ev
        out.append("\tif (local.s == %d && %s)" % (s, cond))
        out.append("\t{")
        out.append("\t\tgoto %s%s_%s" % (P, ABBR(lb[0]), lb[1]))
        out.append("\t}")
    # a clip end the state has no handler for: the disc man holds; ours keeps the state and returns NIL (stock)
    out.append("\tif (local.ev != NIL)")
    out.append("\t{")
    out.append("\t\tself.fm_e = local.ev")
    out.append("\t\tend")
    out.append("\t}")
    out.append("\tgoto %syield" % P)
    emitted = set()
    for (lc, lb), LL in sorted(owner.items(), key=lambda kv: kv[0]):
        _l, idx = walk(level, lc, lb, [], [])
        code = LL.beh[1]["code"]
        # the block as a contiguous run in listing order (gaps skipped by its own gotos)
        for i in idx:
            if (LL.cls, i) in emitted:
                continue
            emitted.add((LL.cls, i))
        # emitted later in one pass per listing
    for LLc in sorted({L.cls for L in owner.values()}):
        LL = [L for L in owner.values() if L.cls == LLc][0]
        code = LL.beh[1]["code"]
        idxs = sorted(i for (c, i) in emitted if c == LLc)
        stackv = []
        last = None
        lastl0 = None
        for i in idxs:
            if last is not None and i != last + 1:
                # a gap: the previous run ended in goto / wait / return (walk stops there) - nothing falls through
                pass
            last = i
            k, t = code[i]
            if k == "label":
                out.append("%s%s_%s:" % (P, ABBR(LLc), t))
                continue
            if k == "stack":
                if re.match(r"^-?\d+(\.\d+)?f?$", t):
                    continue
                # the lister's 'local0' placeholder for a value it left on the stack: local0 = that value, set just
                # before the statement that reads it (cbsdis quirk; the original evaluates it there)
                if t.startswith("GETOBJINFO(27,"):
                    why_note.append("GETOBJINFO(27) (a test on his target, not decoded) taken as 0")
                    t = "0"
                e = expr(t, why)
                if e is not None and lastl0 is not None:
                    out.insert(lastl0, "\tlocal.l0 = %s" % e)
                    lastl0 = None
                elif e is not None:
                    why.append("stack value %s with no reader" % t)
                continue
            line = op(t, P, ABBR(LLc), why, notes)
            if line is not None:
                if "local0" in t and not re.match(r"local0 = ", t):
                    lastl0 = len(out)
                out.extend("\t" + x for x in line)
    out.append("%syield:" % P)
    out.append("\tif (local.ns != NIL)")
    out.append("\t{")
    out.append("\t\tself.fm_s = local.ns")
    out.append("\t\tgoto %stop" % P)
    out.append("\t}")
    out.append("\tself.fm_e = local.pev")
    out.append("\tif (local.play != NIL && self.fm_lastid != local.play)")
    out.append("\t{")
    out.append("\t\tself.fm_lastid = local.play")
    out.append("\t\tprintln (\"^~^~^ FLFSM \" + self.entnum + \" %s state \" + self.fm_s + \" clip \" + local.play + \" t \" + level.time)" % key)
    out.append("\t}")
    out.append("end local.play")
    notes.extend(why_note)
    del why_note[:]
    # m-variables: the object's members (shared with behaviour 0 on the disc); one never written in the family was
    # set by behaviour 0 / another family: it starts at 0 here (listed)
    blob = "\n".join(out)
    used = sorted(set(re.findall(r"self\.fm_(m\d+)\b", blob)), key=lambda v: int(v[1:]))
    wrote = set(re.findall(r"self\.fm_(m\d+) = ", blob))
    for v in used:
        if v not in wrote:
            notes.append("%s is set outside the family: taken as 0" % v)
    init = []
    for v in used:
        init += ["\tif (self.fm_%s == NIL)" % v, "\t{", "\t\tself.fm_%s = 0" % v, "\t}"]
    out[2:2] = init
    return {"ok": not why, "why": sorted(set(why)), "notes": sorted(set(notes)), "ids": sorted(ids),
            "code": out, "states": sorted(states), "key": key}


def ABBR(c):
    return re.sub(r"[^A-Z0-9]", "", c) or c[:3]


def op(t, P, A, why, notes):
    if t == "wait":
        return ["goto %syield" % P]
    m = re.match(r"if \((.*)\) goto (L[0-9a-f]+)$", t)
    if m:
        e = expr(m.group(1), why)
        if e is None:
            return None
        return ["if (%s)" % e, "{", "\tgoto %s%s_%s" % (P, A, m.group(2)), "}"]
    m = re.match(r"goto (L[0-9a-f]+)$", t)
    if m:
        return ["goto %s%s_%s" % (P, A, m.group(1))]
    m = re.match(r"setstate (\d+)$", t)
    if m:
        return ["local.ns = %s" % m.group(1)]
    m = re.match(r"setstate (m\d+)$", t)
    if m:
        return ["local.ns = self.fm_%s" % m.group(1)]
    m = re.match(r"(%s)\((\d+), (\d+), (.*)\)$" % "|".join(PLAY), t)
    if m:
        if m.group(4) not in ("0", "1"):
            notes.append("play arg3 %s" % m.group(4))
        return ["local.play = %s" % m.group(2), "local.pev = %s" % m.group(3)]
    if "bi_6f()" in t:
        # bi_6f (0x6f, unnamed): the default after-effect state; every pose state the family can reach overrides it
        notes.append("bi_6f() taken as 0")
        t = t.replace("bi_6f()", "0")
    m = re.match(r"m29\.f(38|39|40) = (.*)$", t)
    if m:
        e = expr(m.group(2), why)
        if e is None:
            return None
        return ["self.fm_f%s = %s" % (m.group(1), e)]
    m = re.match(r"(m\d+|local\d+) = (.*)$", t)
    if m:
        e = expr(m.group(2), why)
        if e is None:
            return None
        lhs = "self.fm_%s" % m.group(1) if m.group(1).startswith("m") else "local.l%s" % m.group(1)[5:]
        return ["%s = %s" % (lhs, e)]
    m = re.match(r"m29\.f(\d+) = (.*)$", t)
    if m:
        notes.append("record write m29.f%s dropped" % m.group(1))
        return []
    if t == "SETWEAPONDRAW(0)":
        return ["self holster", "self.fm_hol = 1"]
    if t == "SETWEAPONDRAW(1)":
        return ["self unholster", "self.fm_hol = NIL"]
    if t == "?stk":
        return []
    m = re.match(r"(%s)\(" % "|".join(NOOP_CALLS), t)
    if m:
        notes.append("%s dropped" % t)
        return []
    if t.startswith("return"):
        why.append("return")
        return None
    why.append("op '%s'" % t)
    return None


# (level, class, root, situation) - situation is what the MOHAA side calls it for (anim/fl_walk.scr / map scripts)
FAMILIES = [
    # idle (unalerted) / alert / curious overrides of the soldier classes (states 1 / 16 / 60; Roamer's own are AN2 /
    # AN12 in fl_walk.scr)
]


# the families the MOHAA side plays (anim/fl_walk.scr::idle roots 1 / 16 / 60, maps/coop_fl_1_3.scr fl_ambush13 roots
# 1 / 1000 / 1005, maps/coop_fl_1_1.scr fl_talker root 1); only their clips go into the converter's FSM table
HOOKED = {("SoldierB_Roamer", 1), ("SoldierB_Roamer", 16), ("SoldierC_Roamer", 1), ("SoldierC_Roamer", 16),
          ("SoldierA_Balcony", 1), ("SoldierA_Balcony", 16), ("SoldierA_Balcony", 60),
          ("Worker_Soldier_Hammer", 1), ("Worker_Soldier_Hammer", 60), ("Worker_Soldier_ScrewDriver", 1),
          ("Worker_Soldier_ScrewDriver", 60), ("Worker_Soldier_WallPanel", 1), ("Worker_Soldier_WallPanel", 60),
          ("Worker_Supervisor", 1), ("LeaningTableNazi", 1),
          ("EnemyCornerAmbush_Left", 1), ("EnemyCornerAmbush_Left", 1000), ("EnemyCornerAmbush_Right", 1),
          ("EnemyCornerAmbush_Right", 1000), ("EnemyLowObjAmbush", 1), ("EnemyLowObjAmbush", 1005),
          ("TransHangout_SoldierTalker1", 1), ("TransHangout_SoldierListener1", 1), ("SoldierA_Roamer", 909)}


def classes(level):
    d = L11 if level == "1_1" else L13
    return sorted(f[:-4] for f in os.listdir(d) if f.endswith(".lst"))


def own_roots(level, cls):
    L = listing(level, cls)
    if L is None or 1 not in L.beh:
        return []
    out = []
    for s, st in sorted(L.beh[1]["states"].items()):
        if st["parent"] == 0 and s != 0:
            out.append(s)
    return out


def main():
    out_scr, out_rep, out_ids = sys.argv[1], sys.argv[2], sys.argv[3]
    fams = {}
    rep = []
    for level in ("1_1", "1_3"):
        for cls in classes(level):
            L = listing(level, cls)
            if L is None or not L.parent and cls != "SoldierA_Roamer":
                continue
            # soldier classes only: the ones whose chain reaches SoldierA_Roamer
            c, ok = cls, False
            while c:
                if c == "SoldierA_Roamer":
                    ok = True
                    break
                LL = listing(level, c)
                c = LL.parent if LL else None
            if not ok or cls == "SoldierA_Roamer":
                continue
            for r in own_roots(level, cls):
                f = family(level, cls, r)
                if not f["ids"]:
                    continue
                k = f["key"]
                if k in fams:
                    if fams[k]["code"] != f["code"]:
                        raise SystemExit("family %s differs between the levels: give it a level key" % k)
                    fams[k]["levels"].append(level)
                    continue
                f["levels"] = [level]
                f["cls"] = cls
                f["root"] = r
                fams[k] = f
    # SoldierA_Roamer's own families played by the MOHAA side (the same code on both levels): 909 = the hit after-effect
    # (anim/fl_walk.scr::aftereffect after a disc hit reaction whose variant carries one)
    for r in (909,):
        f = family("1_1", "SoldierA_Roamer", r)
        f.update(levels=["1_1", "1_3"], cls="SoldierA_Roamer", root=r)
        fams[f["key"]] = f
    lines = ["// anim/fl_fsm.scr - GENERATED by docs/proposals/flbulk_2026-12-01/tools/flfsm.py from the user's own",
             "// disc behaviour scripts (FL FIDELITY AN24). Do not edit by hand: regenerate.",
             "// next local.cls local.root: the next clip id a man of disc class local.cls plays in the family that",
             "// starts at behaviour-1 state local.root (NIL = this family is not ported / nothing to play).", "",
             "next local.cls local.root:"]
    for k, f in sorted(fams.items()):
        if not f["ok"] or (f["cls"], f["root"]) not in HOOKED:
            continue
        lines += ["\tif (local.cls == \"%s\" && local.root == %d)" % (f["cls"], f["root"]), "\t{",
                  "\t\tlocal.r = waitthread fsm_%s" % k, "\t\tend local.r", "\t}"]
    lines += ["end", "", "has local.cls local.root:"]
    for k, f in sorted(fams.items()):
        if f["ok"] and (f["cls"], f["root"]) in HOOKED:
            lines += ["\tif (local.cls == \"%s\" && local.root == %d)" % (f["cls"], f["root"]), "\t{", "\t\tend 1",
                      "\t}"]
    lines += ["end 0", "",
              "// his weapon class as the disc's L0104 reads his gun (anim/fl_walk.scr::alertcover, FIDELITY AN21)",
              "wclass:", "\tif (self.weapongroup == \"pistol\")", "\t{", "\t\tend 5", "\t}",
              "\tif (self.weapongroup == \"mp40\" || self.weapongroup == \"mp44\" || self.weapongroup == \"thompson\" || self.weapongroup == \"bar\")",
              "\t{", "\t\tend 8", "\t}", "\tif (self.weapongroup == \"bazooka\")", "\t{", "\t\tend 9", "\t}",
              "\tlocal.w = self.weapon",
              "\tif (local.w == \"mauser kar 98d sniper\" || local.w == \"springfield '03 sniper\" || local.w == \"KAR98 - Sniper\" || local.w == \"Springfield '03 Sniper\")",
              "\t{", "\t\tend 6", "\t}", "end 0", ""]
    for k, f in sorted(fams.items()):
        if f["ok"] and (f["cls"], f["root"]) in HOOKED:
            lines += f["code"] + [""]
        rep.append("\t".join([k, ",".join(f["levels"]), "OK" if f["ok"] else "NO", str(len(f["ids"])),
                              " ".join(map(str, f["ids"])), "; ".join(f["why"]), "; ".join(f["notes"])]))
    open(out_scr, "w", newline="\r\n").write("\n".join(lines) + "\n")
    open(out_rep, "w", newline="\n").write("key\tlevels\tok\tnids\tids\twhy\tnotes\n" + "\n".join(rep) + "\n")
    json.dump({k: {"cls": f["cls"], "root": f["root"], "levels": f["levels"], "ok": f["ok"], "ids": f["ids"]}
               for k, f in fams.items()}, open(out_ids, "w"), indent=1)
    tab = collections.defaultdict(lambda: [set(), set()])
    for k, f in fams.items():
        if f["ok"] and (f["cls"], f["root"]) in HOOKED:
            tab[f["cls"]][0].update(f["levels"])
            tab[f["cls"]][1].update(f["ids"])
    py = ["FSM = {"]
    for c, (lv, ids) in sorted(tab.items()):
        ids = sorted(ids)
        rows = [", ".join(map(str, ids[i:i + 14])) for i in range(0, len(ids), 14)]
        py.append('    "%s": (%r, (%s,)),' % (c, " ".join(sorted(lv)), (",\n" + " " * 12).join(rows)))
    py.append("}")
    open(out_ids.replace(".json", ".py.txt"), "w", newline="\n").write("\n".join(py) + "\n")
    nok = sum(1 for f in fams.values() if f["ok"])
    print("families %d, ported %d; ids ported %d" % (len(fams), nok,
                                                      len({i for f in fams.values() if f["ok"] for i in f["ids"]})))


if __name__ == "__main__":
    main()
