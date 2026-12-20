#!/usr/bin/env python3
"""[flbulk 2026-12-01] Frontline behaviour-script animation machines -> MOHAA script (anim/fl_fsm.scr).

Reads the cbsdis listings of the disc's soldier classes (the user's own disc, local only) and translates each
animation family (a root state of behaviour 1 and every state its code can reach) into one MOHAA thread that returns
the NEXT clip a man of that class plays, exactly as the disc's state machine picks it:
  - a state's ENTRY block runs when the state is set; its 'on event E' block when the clip it played posts E
    (PLAYANIMATION(id, E, x): E is posted at the clip's end);
  - 'setstate N' leaves the block at once (XBE 0x2dd40 sets the PC to the new state's entry; nativeai101);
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

# [flwire .109 flwire-55] the 1_1 listings and cbsdis.py (flpolish/cbs_decode) are lost; flbulk/lst11 is their place
# (empty today): the families only 1_1 listings give are FROZEN in fl_fsm.scr (fsmcheck.py FROZEN)
L11 = r"H:/hzm_work/flbulk/lst11"
L13 = r"H:/hzm_work/flbulk/lst13"
L31 = r"H:/hzm_work/nij31/gaps9/lst31"     # [nij31 pass 9]
# [nij31-scenes 2026-12-13] + the other classes 3_1 places that carry a family of their own (FIDELITY NB62-NB64)
L31_CLASSES = ("SoldierA_ScriptedSniperA", "SoldierA_ScriptedSniperB", "LeaningWallGuard", "Idle_Sitter1_Ground",
               "Idle_Sitter2_Ground", "Idle_Sitter3_Ground", "Worker_Reactive_Hammer", "Worker_Reactive_Screwdriver",
               "Worker_Reactive_Supervisor", "SoldierA_SniperA", "SoldierA_SniperB", "SoldierA_SniperC",
               "AmmoMan_Gravity")
# their roots that the class inherits from its parent (own_roots lists only the states of the class's own listing)
L31_ROOTS = {"Worker_Reactive_Hammer": (1, 1001, 1017, 1020), "Worker_Reactive_Screwdriver": (1, 1001, 1017, 1020),
             "Worker_Reactive_Supervisor": (1, 1024, 1038), "AmmoMan_Gravity": (998, 1004),
             "SoldierA_SniperB": (16, 60, 906, 957), "SoldierA_SniperC": (16, 60, 906, 957)}
# the root the MOHAA side asks for (1 idle, 16 curious) -> the family behaviour 0 starts there: AmmoMan b0 80 -> b1 998;
# Worker_Worker b0 81 (he hears something, event 52) -> b1 1001; Worker_Reactive_Supervisor b0 80 -> b1 1024
L31_ASK = {("AmmoMan_Gravity", 1): 998, ("Worker_Reactive_Hammer", 16): 1001,
           ("Worker_Reactive_Screwdriver", 16): 1001, ("Worker_Reactive_Supervisor", 16): 1024}
# the sitters' cigarette itself (m75, Idle_Sitter3 m74: an object taken from the record's links, bi_d5 / bi_d6) is not made: 3_1
# places no such object. It starts 0 = 'has it already', so the code that fetches it never runs. Their smoke is made (op())
CIG = ("Idle_Sitter2_Ground", "Idle_Sitter3_Ground")
PLAY = ("PLAYANIMATION", "bi_4c")
why_note = []          # 'taken as' notes from expr(), drained into the family's notes      # bi_4c (0x4c, XBE 0x1ff20) = PLAYANIMATION with actor byte +0x23d1 = 0
NOOP_CALLS = ("SENDEVENTSELF", "SENDEVENT", "SENDEVENTPARENT", "AISENDFLAG", "SENDMESSAGE", "SETGRAVITY")
# [flgroups 2026-12-01] event-driven families: entered and moved by events the MOHAA side posts (b0's event 110 with its
# parameter, timers) and by messages from the men who share a link with him (watchers, p2 = flags << 24 | filter << 16
# | message), not only by clip ends. (class, root) -> the external events whose handlers are translated
EXTFAM = {("SoldierA_MachineGunNest", 999): (110, 79), ("SoldierA_MachineGunNest", 1102): (110, 79),
          ("SoldierA_MachineGunNest", 1196): (110, 79),
          # the 1_3 balcony man's hit machine (b1 906 -> 1048-1084): its falls wait for event 133, the landing (XBE
          # 0x565cb / 0x67138: posted when the airborne body comes to rest on a surface whose normal . up >= 0.8)
          ("SoldierA_Balcony", 906): (133,),
          # [nij31 pass 9] 3_1's bridge-top snipers: scene driven by the level's messages (watchers), falls end on 133
          ("SoldierA_ScriptedSniperA", 1): (133,), ("SoldierA_ScriptedSniperB", 1): (133,),
          # [fl-pass 2026-12-14] the platform snipers' hit (906) and death (957) machines; 508 falls until 133
          ("SoldierA_SniperA", 906): (), ("SoldierA_SniperB", 906): (), ("SoldierA_SniperC", 906): (),
          ("SoldierA_SniperA", 957): (133,), ("SoldierA_SniperB", 957): (133,), ("SoldierA_SniperC", 957): (133,)}
CUR_EXT = [False]
TOLD = {53, 54}   # the messages plain families exchange (Idle_Sitter2 / 3_Ground)
FATAL = {}      # [flgroups] family key -> states whose clip ends into a state that sets m29.f0 = 0 (he dies there)
# the MG crew's builtins with no MOHAA meaning (the gun's waypoint, the gun carried in the hands, the turret's own
# fire): dropped, listed per family
EXT_DROP = ("ATTACHTOWAYPOINT", "DETACHFROMWAYPOINT", "bi_fd(", "bi_fe(", "RESETMMG", "bi_3d(", "bi_3e(", "bi_41(",
            "bi_3f(", "bi_ff(", "bi_100(", "bi_1a(", "SETOBJINFO", "DETACHFROMSOLDIER", "bi_19(", "bi_dc(", "bi_df(",
            # [nij31 pass 9] the 3_1 snipers: aim straight ahead while falling, the rifle (m29.f23) to / off the hand
            "ACTORAIMFORWARD", "bi_24(", "bi_25(",
            # bi_50 (XBE 0x1edb0): posts event 133 at once when he already stands on something: the fall driver does
            "bi_50(", "bi_10f(")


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
                skip = False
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
            m = re.match(r";       watcher (L[0-9a-f]+|none)\s+p1=0x([0-9a-f]+) p2=0x([0-9a-f]+)", ln)
            if m and st is not None:
                st["watch"].append(m.group(1))
                st.setdefault("wmsg", []).append((m.group(1), int(m.group(2), 16), int(m.group(3), 16)))
                continue
            if ln.startswith(";"):
                continue
            m = re.match(r"(L[0-9a-f]+):", ln)
            if m:
                skip = False
                cur["labels"][m.group(1)] = len(cur["code"])
                cur["code"].append(("label", m.group(1)))
                continue
            m = re.match(r"\s+[0-9a-f]+\s+\(left on stack\) (.+)$", ln)
            if m:
                if self.cls in CIG and re.match(r"attr\(|bi_d6\(", m.group(1)):
                    continue
                # [fl-pass 2026-12-14] SoldierA_SniperA b1 1030 on event 26: the value the next lines read as local3
                if self.cls == "SoldierA_SniperA" and m.group(1).strip() == "GETRANDOMINTEGER(1, 100)":
                    at = max(i_ for i_, c_ in enumerate(cur["code"]) if c_[0] == "label") + 1
                    cur["code"].insert(at, ("op", "local3 = GETRANDOMINTEGER(1, 100)"))
                    continue
                cur["code"].append(("stack", m.group(1).strip()))
                continue
            m = re.match(r"\s+[0-9a-f]{4}\s+(.+)$", ln)
            if m:
                t = m.group(1).strip()
                if self.cls in CIG:
                    t = re.sub(r"^(m7[45]) = (-1|bi_d5\(.*\))$", r"\1 = 0", t)
                # b1 1033: the record's attribute 42 (a hiding place); records 206 / 207 / 569 have none -> 1026, he cowers here
                if self.cls == "Worker_Worker" and "lst31" in path and t == "m29.f23 = attr(0,42)":
                    cur["code"].append(("op", "setstate 1026"))
                    skip = True
                if skip:
                    continue
                # [fl-pass 2026-12-14] the bunker workers: their curious family (b1 1001) ends in state 1008, which sends
                # their behaviour 0 event 35 (82); b0 82 starts b1 1002 (the second, longer look: 2876, 2877 x 4-8, 2880 /
                # 2881, 2882 x 4-8) and that one ends in 1039 = event 35 (83) -> alert or back to work. Read as one family
                if self.cls == "Worker_Worker" and "lst31" in path and t == "SENDEVENTSELF(35, 82)":
                    t = "setstate 1002"
                cur["code"].append(("op", t))


LIST = {}


def listing(level, cls):
    k = (level, cls)
    if k not in LIST:
        p = os.path.join(L11 if level == "1_1" else L31 if level == "3_1" else L13, cls + ".lst")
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
        elif CUR_EXT[0] and t == "m29.f16":
            out.append("self.fm_tgt")                  # [flgroups] his target: 1 when the MOHAA side gives him one
        elif CUR_EXT[0] and t in ("GUNPT", "GUNOBJ", "TGTANG"):
            out.append({"GUNPT": "self.fm_gunpt", "GUNOBJ": "self.fm_gun", "TGTANG": "self.fm_tgtang"}[t])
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


def ext_sub(t):
    """[flgroups] the crew builtins that read as values: the nearest MMG waypoint within 20 m (bi_3b(0x5b607813, 0,
    20f, ...): a handle or -1), the gun the man shares link 42 with (bi_d6(42, m29.f1)), the waypoint's flag 6
    (GETWAYPOINTINFO(m39, 1, 6): 1 for this nest - the trace shows the m45 == 1 clips only, TRACE_mg_ambush_end) and
    GETOBJINFO(14, target) (XBE 0x28d4f: the signed angle from his facing, vt 0x3c, to the object, radians)"""
    t = re.sub(r"bi_3b\(0x5b607813, [^)]*\)\)", "GUNPT", t)
    t = re.sub(r"bi_3b\(0x5b607813, .*?\)$", "GUNPT", t)
    t = t.replace("bi_d6(42, m29.f1)", "GUNOBJ")
    t = t.replace("GETWAYPOINTINFO(m39, 1, 6)", "1")
    t = t.replace("GETOBJINFO(14, m29.f16, 0)", "TGTANG")
    return t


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


def watcher(level, cls, s, msg):
    """[flgroups] the watcher label for message msg in state s: the deepest state of the chain that has one (own
    states first, then the parent states)"""
    seen = 0
    while s is not None and seen < 8:
        seen += 1
        L, st = find_state(level, cls, s)
        if st is None:
            return None, None
        for lb, p1, p2 in st.get("wmsg", []):
            if (p2 & 0xffff) == msg:
                return (L, lb) if lb != "none" else (None, None)
        if s == 0:
            return None, None
        s = st["parent"]
    return None, None


def family(level, cls, root):
    """translate one family. Returns dict: ok, why, notes, ids, code (MOHAA lines), states"""
    why, notes = [], []
    ext = EXTFAM.get((cls, root))
    CUR_EXT[0] = ext is not None
    ext_fam, ext = ext is not None, ext or ()
    key = "%s_%d" % (cls, root)
    states, todo = [], [root]
    if not ext:
        _L, sr = find_state(level, cls, root)     # the states its message watchers jump to (TOLD)
        for lb, p1, p2 in (sr or {}).get("wmsg", []):
            if (p2 & 0xffff) in TOLD:
                WL, idx = walk(level, _L.cls, lb, why, notes)
                todo += [int(x[1][9:]) for x in (WL.beh[1]["code"][i] for i in idx) if re.match(r"setstate \d+$", x[1])]
    pend_ext = []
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
        if st["watch"] and not ext:
            notes.append("state %d watcher ignored (its exit condition is not decoded; the man leaves the family when "
                         "MOHAA's AI leaves the situation)" % s)
        if ext:
            # [flgroups] the external events and every message one of the chain's watchers takes
            for ev in ext:
                HL, hl = handler(level, cls, s, ev)
                if hl and (s, ev) not in blocks:
                    blocks[(s, ev)] = (HL.cls, hl)
                    pend_ext.append((HL.cls, hl))
            q, k = s, 0
            msgs = set()
            while q is not None and k < 8:
                k += 1
                _L, sq = find_state(level, cls, q)
                if sq is None:
                    break
                for lb, p1, p2 in sq.get("wmsg", []):
                    msgs.add(p2 & 0xffff)
                if q == root or q == 0:
                    break
                q = sq["parent"]
            for mg in sorted(msgs):
                WL, wl = watcher(level, cls, s, mg)
                if wl and (s, "w%d" % mg) not in blocks:
                    blocks[(s, "w%d" % mg)] = (WL.cls, wl)
                    pend_ext.append((WL.cls, wl))
        # every block of the state: entry + the handlers of the events its plays post
        pend = [(L.cls, lab)] + pend_ext
        del pend_ext[:]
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
    if not ext:
        # [nij31-scenes] a message watcher of the root whose block only sets members / a state (the sitters' 53 / 54: whose turn it
        # is): anim/fl_fsm.scr::tell leaves the message on him, taken here before his next clip
        _L, sr = find_state(level, cls, root)
        for lb, p1, p2 in (sr or {}).get("wmsg", []):
            WL, idx = walk(level, _L.cls, lb, why, notes)
            ops = [WL.beh[1]["code"][i][1] for i in idx if WL.beh[1]["code"][i][0] == "op"] if WL else []
            if ops and ops[-1] == "wait" and all(re.match(r"m\d+ = \d+$|setstate \d+$", o) for o in ops[:-1]):
                mg = p2 & 0xffff
                out += ["\tif (self.fm_tell != NIL && self.fm_tell[%d] == 1)" % mg, "\t{",
                        "\t\tself.fm_tell[%d] = 0" % mg]
                for o in ops[:-1]:
                    if o.startswith("setstate"):     # taken at his clip's end (the disc cuts the clip)
                        out += ["\t\tself.fm_s = %s" % o[9:], "\t\tself.fm_e = NIL"]
                    else:
                        out.append("\t\tself.fm_%s = %s" % tuple(o.split(" = ")))
                out.append("\t}")
                notes[:] = [n for n in notes if not n.startswith("state %d watcher ignored" % root)]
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
    if level != "3_1":
        out.append("\tlocal.l0 = 0")       # [flrest102, flgroups flfsm.py] a block's locals start at 0 (the lister drops the 0 it pushes);
        # [flwire .109 flwire-55] the 1_1 / 1_3 families of today's fl_fsm.scr carry it, the 3_1 ones (--into) do not
    out.append("\tlocal.ns = NIL")
    out.append("\tlocal.s = self.fm_s")
    out.append("\tlocal.ev = self.fm_e")
    out.append("\tself.fm_e = NIL")
    if ext:
        out.append("\tlocal.l0 = self.fm_p")
        out.append("\tlocal.l2 = self.fm_p")
        out.append("\tlocal.l4 = self.fm_p")
        out.append("\tself.fm_p = NIL")
        # one test per (event, label): the states that resolve to it (inherited handlers)
        grp = collections.OrderedDict()
        for (s, ev), lb in sorted(blocks.items(), key=lambda kv: (str(kv[0][1]), kv[0][0])):
            if ev is None or (isinstance(ev, int) and ev not in ext):
                continue
            grp.setdefault((ev, lb), []).append(s)
        for (ev, lb), ss in grp.items():
            evs = ('"%s"' % ev) if isinstance(ev, str) else str(ev)
            for i in range(0, len(ss), 12):
                part = ss[i:i + 12]
                out.append("\tif (local.ev == %s && (%s))" % (evs, " || ".join("local.s == %d" % x for x in part)))
                out.append("\t{")
                out.append("\t\tgoto %s%s_%s" % (P, ABBR(lb[1][0] if False else lb[0]), lb[1]))
                out.append("\t}")
    for (s, ev), lb in sorted(blocks.items(), key=lambda kv: (kv[0][0], -1 if kv[0][1] is None else (kv[0][1] if isinstance(kv[0][1], int) else 100000))):
        if ext and ev is not None and (isinstance(ev, str) or ev in ext):
            continue
        cond = "local.ev == NIL" if ev is None else "local.ev == %d" % ev
        out.append("\tif (local.s == %d && %s)" % (s, cond))
        out.append("\t{")
        out.append("\t\tgoto %s%s_%s" % (P, ABBR(lb[0]), lb[1]))
        out.append("\t}")
    # a clip end the state has no handler for: the disc man holds; ours keeps the state and returns NIL (stock)
    if ext:
        out.append("\tif (local.ev != NIL)")
        out.append("\t{")
        out.append("\t\tend")
        out.append("\t}")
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
        lastl1 = None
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
                if CUR_EXT[0]:
                    t = ext_sub(t)
                    if t.startswith("GETOBJINFO(2, 0, 0)") or re.match(r"local\d+$", t):
                        continue    # his own handle (bi_5b's target) / the handler's parameter cell (already local.lN)
                    if t == "TGTANG":
                        continue
                    mm_ = re.match(r"int\(\(\(local0 \* 2\.52234e-43f\) / 3\.14159f\)\)$", t)
                    if mm_ and lastl1 is not None:
                        # 2.52234e-43f = the float bits 0xb4: 180 (degrees per pi), the lister printed it as a float
                        out.insert(lastl1, "\tlocal.l1 = int ((self.fm_tgtang * 180) / 3.14159)")
                        lastl1 = None
                        continue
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
            if CUR_EXT[0]:
                t = ext_sub(t)
            line = op(t, P, ABBR(LLc), why, notes)
            if line is not None:
                if "local1" in t and not re.match(r"local1 = ", t):
                    lastl1 = len(out)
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
    #[fl110 2026-12-20] per-man line: only with coop_flLog 1 (level.fl_log, read once by the map)
    out.append("\t\tif (level.fl_log == 1) { println (\"^~^~^ FLFSM \" + self.entnum + \" %s state \" + self.fm_s + \" clip \" + local.play + \" t \" + level.time) }" % key)
    out.append("\t}")
    out.append("end local.play")
    if ext:
        fat = []
        for (s_, ev_), lb_ in blocks.items():
            if ev_ is None or isinstance(ev_, str) or ev_ in ext:
                continue
            LL_, idx_ = walk(level, lb_[0], lb_[1], [], [])
            if LL_ is None:
                continue
            for i_ in idx_:
                k_, t_ = LL_.beh[1]["code"][i_]
                mm_ = re.match(r"setstate (\d+)$", t_) if k_ == "op" else None
                if not mm_:
                    continue
                L2_, st2_ = find_state(level, cls, int(mm_.group(1)))
                if st2_ is None:
                    break
                L3_, idx2_ = walk(level, L2_.cls, st2_["entry"], [], [])
                for j_ in idx2_:
                    k2_, t2_ = L3_.beh[1]["code"][j_]
                    if k2_ != "op":
                        continue
                    if re.match(r"(PLAYANIMATION|bi_4c)\(", t2_):
                        break
                    if t2_ == "m29.f0 = 0":
                        fat.append(s_)
                        break
                break
        FATAL[key] = sorted(set(fat))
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
        v0 = {"m30": 1, "m45": 1}.get(v, 0) if ext else 0
        init += ["\tif (self.fm_%s == NIL)" % v, "\t{", "\t\tself.fm_%s = %d" % (v, v0), "\t}"]
    out[2:2] = init
    return {"ok": not why, "why": sorted(set(why)), "notes": sorted(set(notes)), "ids": sorted(ids),
            "code": out, "states": sorted(states), "key": key}


def ABBR(c):
    return re.sub(r"[^A-Z0-9]", "", c) or c[:3]


def op(t, P, A, why, notes):
    if t == "wait":
        return ["goto %syield" % P]
    if not CUR_EXT[0]:
        m = re.match(r"SENDMESSAGE\((\d+), 0\)$", t)
        if m and int(m.group(1)) in TOLD:
            return ["waitthread tell %s" % m.group(1)]
        # [fl-pass 2026-12-14] the sitters' breath of smoke (smoke_cigarette_blow, 0.5 m up his own axes, two at once)
        m = re.match(r"CREATEPARTICLESYSTEMBYTYPE\((0x[0-9a-f]+), (\S+?)f?, (\S+?)f?, (\S+?)f?\)$", t)
        if m and all(re.match(r"-?[0-9.]+$", x) for x in m.groups()[1:]) and "-" not in "".join(m.groups()[1:]):
            return ["waitthread anim/fl_walk.scr::ptsys \"h%d\" %s %s %s" % ((int(m.group(1), 16),) + m.groups()[1:])]
    if CUR_EXT[0]:
        m = re.match(r"SENDMESSAGE\((\d+), (.*)\)$", t)
        if m:
            e = expr(m.group(2), why) if m.group(2) != "m29.f33" else "0"
            if e is None:
                return None
            return ["waitthread send %s (%s)" % (m.group(1), e)]
        m = re.match(r"SENDEVENTSELF\((109|31|96), (.*)\)$", t)
        if m:
            e = expr(m.group(2), why)
            if e is None:
                return None
            return ["waitthread b0ev %s (%s)" % (m.group(1), e)]
        m = re.match(r"bi_5b\(local5, 109, (\d+)\)$", t)
        if m:
            # bi_5b(GETOBJINFO(2, 0, 0) = his own handle, 109, n): the event to his own behaviour 0
            return ["waitthread b0ev 109 %s" % m.group(1)]
        m = re.match(r"REGISTERTIMEREVENT\((.*), (\d+), 0\)$", t)
        if m:
            e = expr(m.group(1), why)
            if e is None:
                return None
            return ["self thread timer (%s) %s" % (e, m.group(2))]
        if t.startswith("GETOBJINFO(2, 0, 0)"):
            return []
        m = re.match(r"(m\d+) = GUNPT$", t)
        if m:
            return ["self.fm_%s = self.fm_gunpt" % m.group(1)]
        m = re.match(r"SENDEVENT\((m39|local1), 218, (.*)\)$", t)
        if m:
            notes.append("MMGPoint occupancy (SENDEVENT 218) dropped")
            return []
        for d_ in EXT_DROP:
            if t.startswith(d_):
                notes.append("%s dropped" % re.sub(r"\(.*", "", t))
                return []
        m = re.match(r"m29\.f16 = (.*)$", t)
        if m:
            return ["self.fm_tgt = 1"]
        # the balcony hit machine: gravity on / off (he drops: anim/fl_walk.scr::balchit), his health set to 0
        if t == "SETGRAVITY(1)":
            return ["self.fm_grav = 1"]
        if t == "SETGRAVITY(0)":
            return ["self.fm_grav = 0"]
        if t == "m29.f0 = 0":
            return ["self.fm_dead = 1"]
    m = re.match(r"if \((.*)\) goto (L[0-9a-f]+)$", t)
    if m:
        e = expr(m.group(1), why)
        if e is None:
            return None
        return ["if (%s)" % e, "{", "\tgoto %s%s_%s" % (P, A, m.group(2)), "}"]
    m = re.match(r"goto (L[0-9a-f]+)$", t)
    if m:
        return ["goto %s%s_%s" % (P, A, m.group(1))]
    # [nativeai101 2026-12-04] SETSTATE leaves the block at once: the VM's op 0x17 handler (XBE 0x2dd40) sets the PC
    # (0x17cedc) to the new state's entry - or, when an enclosing state has a flagged event-1 handler, to that exit
    # handler - and resets the operand stack; the code after it never runs. Before, the block ran on and the LAST
    # setstate on the path won ('setstate 283; setstate 284' always took 284). FL FIDELITY AN49
    m = re.match(r"setstate (\d+)$", t)
    if m:
        return ["local.ns = %s" % m.group(1), "goto %syield" % P]
    m = re.match(r"setstate (m\d+)$", t)
    if m:
        return ["local.ns = self.fm_%s" % m.group(1), "goto %syield" % P]
    m = re.match(r"(%s)\((\d+), (\d+), (.*)\)$" % "|".join(PLAY), t)
    if m:
        if m.group(4) not in ("0", "1"):
            notes.append("play arg3 %s" % m.group(4))
        return ["local.play = %s" % m.group(2), "local.pev = %s" % m.group(3),
                "self.fm_inpl = %d" % (1 if m.group(1) == "bi_4c" else 0)]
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
HOOKED = {("SoldierA_ScriptedSniperA", 1), ("SoldierA_ScriptedSniperB", 1),    # [nij31 pass 9]
          # [nij31-scenes 2026-12-13] 3_1's leaning / sitting men, the bunker crew, the ammo men, the platform snipers
          ("LeaningWallGuard", 1), ("Idle_Sitter1_Ground", 1), ("Idle_Sitter2_Ground", 1), ("Idle_Sitter3_Ground", 1),
          ("Worker_Reactive_Hammer", 1), ("Worker_Reactive_Hammer", 1001), ("Worker_Reactive_Hammer", 1017), ("Worker_Reactive_Hammer", 1020),
          ("Worker_Reactive_Screwdriver", 1017), ("Worker_Reactive_Screwdriver", 1020), ("Worker_Reactive_Screwdriver", 1),
          ("Worker_Reactive_Screwdriver", 1001), ("Worker_Reactive_Supervisor", 1),
          ("Worker_Reactive_Supervisor", 1024), ("Worker_Reactive_Supervisor", 1038), ("AmmoMan_Gravity", 998), ("AmmoMan_Gravity", 1004),
          ("SoldierA_SniperA", 1), ("SoldierA_SniperA", 16), ("SoldierA_SniperA", 60), ("SoldierA_SniperA", 906),
          ("SoldierA_SniperA", 957), ("SoldierA_SniperB", 906), ("SoldierA_SniperB", 957), ("SoldierA_SniperC", 906),
          ("SoldierA_SniperC", 957),
          ("SoldierA_SniperB", 1), ("SoldierA_SniperB", 16), ("SoldierA_SniperB", 60),
          ("SoldierA_SniperC", 1), ("SoldierA_SniperC", 16), ("SoldierA_SniperC", 60),
          ("SoldierB_Roamer", 1), ("SoldierB_Roamer", 16), ("SoldierC_Roamer", 1), ("SoldierC_Roamer", 16),
          ("SoldierA_Balcony", 1), ("SoldierA_Balcony", 16), ("SoldierA_Balcony", 60),
          ("Worker_Soldier_Hammer", 1), ("Worker_Soldier_Hammer", 60), ("Worker_Soldier_ScrewDriver", 1),
          ("Worker_Soldier_ScrewDriver", 60), ("Worker_Soldier_WallPanel", 1), ("Worker_Soldier_WallPanel", 60),
          ("Worker_Supervisor", 1), ("LeaningTableNazi", 1),
          ("Talk_Generic", 998), ("Talk_Generic", 1015),     # [flwire .109] the 1_3 talkers' idle machines
          ("EnemyCornerAmbush_Left", 1), ("EnemyCornerAmbush_Left", 1000), ("EnemyCornerAmbush_Right", 1),
          ("EnemyCornerAmbush_Right", 1000), ("EnemyLowObjAmbush", 1), ("EnemyLowObjAmbush", 1005),
          ("TransHangout_SoldierTalker1", 1), ("TransHangout_SoldierListener1", 1), ("SoldierA_Roamer", 909),
          # [flgroups 2026-12-01] the 1_1 MG-nest crew: lead 999 (rec 35, st 82), gunner 1102 (rec 33, st 83), feeder 1196 (rec 34, st 84) - maps/coop_fl_1_1.scr fl_crewb0
          ("SoldierA_MachineGunNest", 999), ("SoldierA_MachineGunNest", 1102), ("SoldierA_MachineGunNest", 1196),
          # the 1_3 balcony man's hit machine (anim/pain.scr -> anim/fl_walk.scr::balchit)
          ("SoldierA_Balcony", 906),
          # [flanim100 2026-12-04] b0 44 'stand up first' (b1 72: anim/fl_walk.scr::standfirst, from idle.scr's crouch /
          # prone branches) and b0 57 'leave the cover pose' (b1 75: anim/fl_walk.scr::leavelow); FL FIDELITY AN46
          ("SoldierA_Roamer", 72), ("SoldierA_Roamer", 75)}


HELP = r"""
// [flgroups 2026-12-01] the event-driven families (the 1_1 MG-nest crew; FL FIDELITY AN28). Driven by
// anim/fl_walk.scr::crewrun / crewstep: an event waits in self.fm_qe / fm_qp until the driver hands it to the
// family as self.fm_e / self.fm_p
// SENDMESSAGE(msg, p): offered to every man who shares his category-2 link (level.fm_crew[self.fm_nest][1..n], the
// same nest); each takes it in his own state chain (a watcher of that message), as a "w<msg>" event
send local.msg local.p:
	if (level.fl_log == 1) { println ("^~^~^ FLMSG " + self.entnum + " sends " + local.msg + " " + local.p + " state " + self.fm_s + " t " + level.time) }
	if (self.fm_nest == NIL)
	{
		end
	}
	if (level.fm_crewn[self.fm_nest] == NIL)
	{
		end
	}
	for (local.i = 1; local.i <= level.fm_crewn[self.fm_nest]; local.i++)
	{
		local.m = level.fm_crew[self.fm_nest][local.i]
		if (local.m == NIL || local.m == NULL)
		{
			continue
		}
		// [nij31 pass 9d] the sender too: SniperA's own SENDMESSAGE(111) starts his own watcher 111 (xemu trace
		// nij31_snip7 tick 7665)
		if (local.m.fm_drv != 1)
		{
			continue
		}
		local.m waitthread post ("w" + local.msg) local.p
	}
end

// [nij31-scenes 2026-12-13] a plain family's SENDMESSAGE: left on every living man who shares his category-2 link
// (self.fl_lk2, set by his map script; level.fl_lk2n / fl_lk2m), taken before that man's next clip
tell local.msg:
	if (self.fl_lk2 == NIL)
	{
		end
	}
	if (level.fl_lk2n[self.fl_lk2] == NIL)
	{
		end
	}
	println ("^~^~^ FLTELL " + self.entnum + " sends " + local.msg + " over link " + self.fl_lk2 + " t " + level.time)
	for (local.i = 1; local.i <= level.fl_lk2n[self.fl_lk2]; local.i++)
	{
		local.m = level.fl_lk2m[self.fl_lk2][local.i]
		if (local.m == NIL || local.m == NULL)
		{
			continue
		}
		if (local.m == self || !(isalive local.m))
		{
			continue
		}
		local.m.fm_tell[local.msg] = 1
	}
end

// queue an event for this man's family
post local.ev local.p:
	if (self.fm_qn == NIL)
	{
		self.fm_qn = 0
		self.fm_qh = 0
	}
	self.fm_qn++
	self.fm_qe[self.fm_qn] = local.ev
	self.fm_qp[self.fm_qn] = local.p
end

// SENDEVENTSELF(109 / 31 / 96, p): to his behaviour 0 (the MOHAA side, maps/coop_fl_1_1.scr fl_crewb0)
b0ev local.ev local.p:
	if (self.fm_bn == NIL)
	{
		self.fm_bn = 0
		self.fm_bh = 0
	}
	self.fm_bn++
	self.fm_be[self.fm_bn] = local.ev
	self.fm_bp[self.fm_bn] = local.p
	if (level.fl_log == 1) { println ("^~^~^ FLB0 " + self.entnum + " b1 -> b0 event " + local.ev + " " + local.p + " state " + self.fm_s + " t " + level.time) }
end

// REGISTERTIMEREVENT(ticks, ev, 0): ev after ticks / 60 s, if he is still in the same family
timer local.t local.ev:
	local.k = self.fm_k
	wait (local.t / 60.0)
	if (self == NULL)
	{
		end
	}
	if (isalive self && self.fm_k == local.k)
	{
		waitthread post local.ev 0
	}
end
"""


def classes(level):
    if level == "3_1":
        return list(L31_CLASSES)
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


def asks(f):
    """the roots the MOHAA side may ask for that start this family: its own, and L31_ASK's"""
    return [f["root"]] + [r for (c, r), to in sorted(L31_ASK.items()) if c == f["cls"] and to == f["root"]]


def splice(old, new):
    """[nij31-scenes] the 3_1 classes' rows and families put into an existing fl_fsm.scr (the 1_1 / 1_3 listings are not
    needed): the dispatcher rows, the families, the helper 'tell'. Everything else of the old file stays byte for byte"""
    def parts(t):
        a = t.index("next local.cls local.root:\n")
        b = t.index("has local.cls local.root:\n")
        c = t.index("end 0\n", b)
        return a, b, c
    a, b, c = parts(new)
    rn = new[a + len("next local.cls local.root:\n"):new.rindex("end\n", a, b)]
    rh = new[b + len("has local.cls local.root:\n"):c]
    fam = new[new.index("\nfsm_"):] if "\nfsm_" in new else ""
    a, b, c = parts(old)
    e = old.rindex("end\n", a, b)
    keep = lambda rows, into: "".join(x for x in re.findall(r"\tif \(.*\)\n\t\{\n(?:\t\t.*\n)+\t\}\n", rows)
                                      if x.split("\n")[0] not in into)
    out = old[:e] + keep(rn, old[a:b]) + old[e:c] + keep(rh, old[b:c]) + old[c:]
    i = new.index("// [nij31-scenes 2026-12-13] a plain family's SENDMESSAGE")
    j = new.index("// queue an event for this man's family")
    if "\ntell local.msg:" not in out:
        k = out.index("// queue an event for this man's family")
        out = out[:k] + new[i:j] + out[k:]
    for blk in re.split(r"(?m)^(?=fsm_\w+:$)", fam.lstrip("\n")):
        if blk and "\n" + blk.split("\n")[0] + "\n" not in out:
            out = out.rstrip("\n") + "\n\n" + blk.rstrip("\n") + "\n"
        elif blk:            # [fl-pass 2026-12-14] a family that is there already takes its new text
            k = out.index("\n" + blk.split("\n")[0] + "\n") + 1
            m = re.search(r"(?m)^fsm_\w+:$", out[k + 1:])
            out = out[:k] + blk.rstrip("\n") + "\n" + (("\n" + out[k + 1 + m.start():]) if m else "")
    return out


def main():
    """usage: flfsm31.py <out.scr> <report.tsv> <ids.json> [--into <existing fl_fsm.scr>]: with --into only the 3_1
    classes are translated and spliced into that file"""
    out_scr, out_rep, out_ids = sys.argv[1], sys.argv[2], sys.argv[3]
    into = sys.argv[5] if len(sys.argv) > 5 and sys.argv[4] == "--into" else None
    fams = {}
    rep = []
    for level in (("3_1",) if into else ("1_1", "1_3", "3_1")):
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
            for r in sorted(set(own_roots(level, cls)) | set(L31_ROOTS.get(cls, ()) if level == "3_1" else ())):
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
    for r in (() if into else (909, 72, 75)):     # [flanim100] + 72 / 75 (FL FIDELITY AN46)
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
        for r_ in asks(f):
            lines += ["\tif (local.cls == \"%s\" && local.root == %d)" % (f["cls"], r_), "\t{",
                      "\t\tlocal.r = waitthread fsm_%s" % k, "\t\tend local.r", "\t}"]
    lines += ["end", "", "has local.cls local.root:"]
    for k, f in sorted(fams.items()):
        if f["ok"] and (f["cls"], f["root"]) in HOOKED:
            for r_ in asks(f):
                lines += ["\tif (local.cls == \"%s\" && local.root == %d)" % (f["cls"], r_), "\t{", "\t\tend 1", "\t}"]
    lines += ["end 0", "",
              "// his weapon class as the disc's L0104 reads his gun (anim/fl_walk.scr::alertcover, FIDELITY AN21)",
              "wclass:", "\tif (self.weapongroup == \"pistol\")", "\t{", "\t\tend 5", "\t}",
              "\tif (self.weapongroup == \"mp40\" || self.weapongroup == \"mp44\" || self.weapongroup == \"thompson\" || self.weapongroup == \"bar\")",
              "\t{", "\t\tend 8", "\t}", "\tif (self.weapongroup == \"bazooka\")", "\t{", "\t\tend 9", "\t}",
              "\tlocal.w = self.weapon",
              "\tif (local.w == \"mauser kar 98d sniper\" || local.w == \"springfield '03 sniper\" || local.w == \"KAR98 - Sniper\" || local.w == \"Springfield '03 Sniper\")",
              "\t{", "\t\tend 6", "\t}",
              # [flwire .109 flwire-56] L0104's other classes: 7 = G 43 (0x751c43a8) / M1 Garand (0x5623e8f2), 8 = the
              # Shotgun (0x21136a7d); the plain Kar98 (record 0) stays 0 (FIDELITY AN21)
              "\tif (local.w == \"G 43\" || local.w == \"g 43\" || local.w == \"M1 Garand\" || local.w == \"m1 garand\")",
              "\t{", "\t\tend 7", "\t}",
              "\tif (local.w == \"Shotgun\" || local.w == \"shotgun\" || self.weapongroup == \"shotgun\")",
              "\t{", "\t\tend 8", "\t}", "end 0", ""]
    lines += HELP.strip("\n").split("\n") + [""]
    # [flgroups] fatal local.key local.s: 1 when the clip state local.s of family local.key plays ends into his death
    lines += ["// [flgroups] 1 when the clip of state local.s (family local.key) ends into a state that sets his health",
              "// to 0 (m29.f0 = 0): the MOHAA side kills him as that clip starts and plays it as his death",
              "fatal local.key local.s:"]
    for k_, ss_ in sorted(FATAL.items()):
        for s_ in ss_:
            lines += ["\tif (local.key == \"%s\" && local.s == %d)" % (k_, s_), "\t{", "\t\tend 1", "\t}"]
    lines += ["end 0", ""]
    for k, f in sorted(fams.items()):
        if f["ok"] and (f["cls"], f["root"]) in HOOKED:
            lines += f["code"] + [""]
        rep.append("\t".join([k, ",".join(f["levels"]), "OK" if f["ok"] else "NO", str(len(f["ids"])),
                              " ".join(map(str, f["ids"])), "; ".join(f["why"]), "; ".join(f["notes"])]))
    txt = "\n".join(lines) + "\n"
    if into:
        txt = splice(open(into, "rb").read().decode("latin-1").replace("\r\n", "\n"), txt)
    open(out_scr, "w", newline="\r\n", encoding="latin-1").write(txt)
    open(out_rep, "w", newline="\n").write("key\tlevels\tok\tnids\tids\twhy\tnotes\n" + "\n".join(rep) + "\n")
    json.dump({k: {"cls": f["cls"], "root": f["root"], "levels": f["levels"], "ok": f["ok"], "ids": f["ids"]}
               for k, f in fams.items()}, open(out_ids, "w"), indent=1)
    tab = collections.defaultdict(lambda: [set(), set()])
    for k, f in fams.items():
        if f["ok"] and (f["cls"], f["root"]) in HOOKED:
            tab[f["cls"]][0].update(f["levels"])
            tab[f["cls"]][1].update(i_ for i_ in f["ids"] if i_ not in (8300, 8301))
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
