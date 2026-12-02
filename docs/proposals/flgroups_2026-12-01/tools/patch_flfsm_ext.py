#!/usr/bin/env python3
"""[flgroups 2026-12-01] one-shot patch: flfsm.py (copied from flbulk) -> event-driven families (the MG-nest crew).
Run once on the copy; idempotent guard by the EXT marker."""
import sys

P = sys.argv[1]
s = open(P, encoding="utf-8").read()
if "EXTFAM" in s:
    print("already patched")
    sys.exit(0)


def rep(a, b, n=1):
    global s
    if s.count(a) != n:
        raise SystemExit("anchor count %d != %d: %r" % (s.count(a), n, a[:80]))
    s = s.replace(a, b)


# 1. watchers keep their message id
rep('''            m = re.match(r";       watcher (L[0-9a-f]+)", ln)
            if m and st is not None:
                st["watch"].append(m.group(1))
                continue''',
    '''            m = re.match(r";       watcher (L[0-9a-f]+|none)\\s+p1=0x([0-9a-f]+) p2=0x([0-9a-f]+)", ln)
            if m and st is not None:
                st["watch"].append(m.group(1))
                st.setdefault("wmsg", []).append((m.group(1), int(m.group(2), 16), int(m.group(3), 16)))
                continue''')

# 2. globals: the event-driven families
rep('''NOOP_CALLS = ("SENDEVENTSELF", "SENDEVENT", "SENDEVENTPARENT", "AISENDFLAG", "SENDMESSAGE", "SETGRAVITY")''',
    '''NOOP_CALLS = ("SENDEVENTSELF", "SENDEVENT", "SENDEVENTPARENT", "AISENDFLAG", "SENDMESSAGE", "SETGRAVITY")
# [flgroups 2026-12-01] event-driven families: entered and moved by events the MOHAA side posts (b0's event 110 with its
# parameter, timers) and by messages from the men who share a link with him (watchers, p2 = flags << 24 | filter << 16
# | message), not only by clip ends. (class, root) -> the external events whose handlers are translated
EXTFAM = {("SoldierA_MachineGunNest", 999): (110, 79), ("SoldierA_MachineGunNest", 1102): (110, 79),
          ("SoldierA_MachineGunNest", 1196): (110, 79),
          # the 1_3 balcony man's hit machine (b1 906 -> 1048-1084): its falls wait for event 133, the landing (XBE
          # 0x565cb / 0x67138: posted when the airborne body comes to rest on a surface whose normal . up >= 0.8)
          ("SoldierA_Balcony", 906): (133,)}
CUR_EXT = [False]
FATAL = {}      # [flgroups] family key -> states whose clip ends into a state that sets m29.f0 = 0 (he dies there)
# the MG crew's builtins with no MOHAA meaning (the gun's waypoint, the gun carried in the hands, the turret's own
# fire): dropped, listed per family
EXT_DROP = ("ATTACHTOWAYPOINT", "DETACHFROMWAYPOINT", "bi_fd(", "bi_fe(", "RESETMMG", "bi_3d(", "bi_3e(", "bi_41(",
            "bi_3f(", "bi_ff(", "bi_100(", "bi_1a(", "SETOBJINFO", "DETACHFROMSOLDIER", "bi_19(", "bi_dc(", "bi_df(")''')

# 3. expressions: the crew's gun handles and his target
rep('''        elif re.match(r"m29\\.f(16|29)$", t):''',
    '''        elif CUR_EXT[0] and t == "m29.f16":
            out.append("self.fm_tgt")                  # [flgroups] his target: 1 when the MOHAA side gives him one
        elif CUR_EXT[0] and t in ("GUNPT", "GUNOBJ", "TGTANG"):
            out.append({"GUNPT": "self.fm_gunpt", "GUNOBJ": "self.fm_gun", "TGTANG": "self.fm_tgtang"}[t])
        elif re.match(r"m29\\.f(16|29)$", t):''')


def_ext = '''

def ext_sub(t):
    """[flgroups] the crew builtins that read as values: the nearest MMG waypoint within 20 m (bi_3b(0x5b607813, 0,
    20f, ...): a handle or -1), the gun the man shares link 42 with (bi_d6(42, m29.f1)), the waypoint's flag 6
    (GETWAYPOINTINFO(m39, 1, 6): 1 for this nest - the trace shows the m45 == 1 clips only, TRACE_mg_ambush_end) and
    GETOBJINFO(14, target) (XBE 0x28d4f: the signed angle from his facing, vt 0x3c, to the object, radians)"""
    t = re.sub(r"bi_3b\\(0x5b607813, [^)]*\\)\\)", "GUNPT", t)
    t = re.sub(r"bi_3b\\(0x5b607813, .*?\\)$", "GUNPT", t)
    t = t.replace("bi_d6(42, m29.f1)", "GUNOBJ")
    t = t.replace("GETWAYPOINTINFO(m39, 1, 6)", "1")
    t = t.replace("GETOBJINFO(14, m29.f16, 0)", "TGTANG")
    return t
'''
rep('''def walk(level, cls, label, why, notes):''', def_ext.lstrip("\n") + '''

def walk(level, cls, label, why, notes):''')

# 4. family(): external event handlers and watchers become blocks
rep('''def family(level, cls, root):
    """translate one family. Returns dict: ok, why, notes, ids, code (MOHAA lines), states"""
    why, notes = [], []''',
    '''def watcher(level, cls, s, msg):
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
    CUR_EXT[0] = bool(ext)''')

rep('''        if st["watch"]:
            notes.append("state %d watcher ignored (its exit condition is not decoded; the man leaves the family when "
                         "MOHAA's AI leaves the situation)" % s)''',
    '''        if st["watch"] and not ext:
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
                    pend_ext.append((WL.cls, wl))''')

rep('''        # every block of the state: entry + the handlers of the events its plays post
        pend = [(L.cls, lab)]''',
    '''        # every block of the state: entry + the handlers of the events its plays post
        pend = [(L.cls, lab)] + pend_ext
        del pend_ext[:]''')

rep('''    states, todo = [], [root]
    blocks = {}          # (state, ev or None) -> label''',
    '''    states, todo = [], [root]
    pend_ext = []
    blocks = {}          # (state, ev or None) -> label''')

# the dispatch: external events / watchers read the parameter self.fm_p
rep('''    for (s, ev), lb in sorted(blocks.items(), key=lambda kv: (kv[0][0], -1 if kv[0][1] is None else kv[0][1])):
        cond = "local.ev == NIL" if ev is None else "local.ev == %d" % ev
        out.append("\\tif (local.s == %d && %s)" % (s, cond))
        out.append("\\t{")
        out.append("\\t\\tgoto %s%s_%s" % (P, ABBR(lb[0]), lb[1]))
        out.append("\\t}")''',
    '''    if ext:
        out.append("\\tlocal.l0 = self.fm_p")
        out.append("\\tlocal.l2 = self.fm_p")
        out.append("\\tlocal.l4 = self.fm_p")
        out.append("\\tself.fm_p = NIL")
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
                out.append("\\tif (local.ev == %s && (%s))" % (evs, " || ".join("local.s == %d" % x for x in part)))
                out.append("\\t{")
                out.append("\\t\\tgoto %s%s_%s" % (P, ABBR(lb[1][0] if False else lb[0]), lb[1]))
                out.append("\\t}")
    for (s, ev), lb in sorted(blocks.items(), key=lambda kv: (kv[0][0], -1 if kv[0][1] is None else (kv[0][1] if isinstance(kv[0][1], int) else 100000))):
        if ext and ev is not None and (isinstance(ev, str) or ev in ext):
            continue
        cond = "local.ev == NIL" if ev is None else "local.ev == %d" % ev
        out.append("\\tif (local.s == %d && %s)" % (s, cond))
        out.append("\\t{")
        out.append("\\t\\tgoto %s%s_%s" % (P, ABBR(lb[0]), lb[1]))
        out.append("\\t}")''')

# an external event with no handler: nothing happens (the clip goes on); a clip end with none: hold (as before)
rep('''    out.append("\\tif (local.ev != NIL)")
    out.append("\\t{")
    out.append("\\t\\tself.fm_e = local.ev")
    out.append("\\t\\tend")
    out.append("\\t}")
    out.append("\\tgoto %syield" % P)''',
    '''    if ext:
        out.append("\\tif (local.ev != NIL)")
        out.append("\\t{")
        out.append("\\t\\tend")
        out.append("\\t}")
    out.append("\\tif (local.ev != NIL)")
    out.append("\\t{")
    out.append("\\t\\tself.fm_e = local.ev")
    out.append("\\t\\tend")
    out.append("\\t}")
    out.append("\\tgoto %syield" % P)''')

# stack values in the crew families: GETOBJINFO(2) (his own handle, bi_5b's target) and the angle to his target
rep('''                if t.startswith("GETOBJINFO(27,"):''',
    '''                if CUR_EXT[0]:
                    t = ext_sub(t)
                    if t.startswith("GETOBJINFO(2, 0, 0)") or re.match(r"local\\d+$", t):
                        continue    # his own handle (bi_5b's target) / the handler's parameter cell (already local.lN)
                    if t == "TGTANG":
                        continue
                    mm_ = re.match(r"int\\(\\(\\(local0 \\* 2\\.52234e-43f\\) / 3\\.14159f\\)\\)$", t)
                    if mm_ and lastl1 is not None:
                        # 2.52234e-43f = the float bits 0xb4: 180 (degrees per pi), the lister printed it as a float
                        out.insert(lastl1, "\\tlocal.l1 = int ((self.fm_tgtang * 180) / 3.14159)")
                        lastl1 = None
                        continue
                if t.startswith("GETOBJINFO(27,"):''')

rep('''        stackv = []
        last = None
        lastl0 = None''',
    '''        stackv = []
        last = None
        lastl0 = None
        lastl1 = None''')

rep('''            line = op(t, P, ABBR(LLc), why, notes)
            if line is not None:
                if "local0" in t and not re.match(r"local0 = ", t):
                    lastl0 = len(out)''',
    '''            if CUR_EXT[0]:
                t = ext_sub(t)
            line = op(t, P, ABBR(LLc), why, notes)
            if line is not None:
                if "local1" in t and not re.match(r"local1 = ", t):
                    lastl1 = len(out)
                if "local0" in t and not re.match(r"local0 = ", t):
                    lastl0 = len(out)''')

# 5. op(): the crew's messages, b0 events, timers
rep('''def op(t, P, A, why, notes):
    if t == "wait":
        return ["goto %syield" % P]''',
    '''def op(t, P, A, why, notes):
    if t == "wait":
        return ["goto %syield" % P]
    if CUR_EXT[0]:
        m = re.match(r"SENDMESSAGE\\((\\d+), (.*)\\)$", t)
        if m:
            e = expr(m.group(2), why) if m.group(2) != "m29.f33" else "0"
            if e is None:
                return None
            return ["waitthread send %s (%s)" % (m.group(1), e)]
        m = re.match(r"SENDEVENTSELF\\((109|31|96), (.*)\\)$", t)
        if m:
            e = expr(m.group(2), why)
            if e is None:
                return None
            return ["waitthread b0ev %s (%s)" % (m.group(1), e)]
        m = re.match(r"bi_5b\\(local5, 109, (\\d+)\\)$", t)
        if m:
            # bi_5b(GETOBJINFO(2, 0, 0) = his own handle, 109, n): the event to his own behaviour 0
            return ["waitthread b0ev 109 %s" % m.group(1)]
        m = re.match(r"REGISTERTIMEREVENT\\((.*), (\\d+), 0\\)$", t)
        if m:
            e = expr(m.group(1), why)
            if e is None:
                return None
            return ["self thread timer (%s) %s" % (e, m.group(2))]
        if t.startswith("GETOBJINFO(2, 0, 0)"):
            return []
        m = re.match(r"(m\\d+) = GUNPT$", t)
        if m:
            return ["self.fm_%s = self.fm_gunpt" % m.group(1)]
        m = re.match(r"SENDEVENT\\((m39|local1), 218, (.*)\\)$", t)
        if m:
            notes.append("MMGPoint occupancy (SENDEVENT 218) dropped")
            return []
        for d_ in EXT_DROP:
            if t.startswith(d_):
                notes.append("%s dropped" % re.sub(r"\\(.*", "", t))
                return []
        m = re.match(r"m29\\.f16 = (.*)$", t)
        if m:
            return ["self.fm_tgt = 1"]
        # the balcony hit machine: gravity on / off (he drops: anim/fl_walk.scr::balchit), his health set to 0
        if t == "SETGRAVITY(1)":
            return ["self.fm_grav = 1"]
        if t == "SETGRAVITY(0)":
            return ["self.fm_grav = 0"]
        if t == "m29.f0 = 0":
            return ["self.fm_dead = 1"]''')

# 4b. the fatal clips of an event-driven family: a state whose clip-end handler sets a state whose entry writes
# m29.f0 = 0 before it plays anything (the MOHAA side kills him at that clip's start and plays it as his death)
rep('''    notes.extend(why_note)
    del why_note[:]''',
    '''    if ext:
        fat = []
        for (s_, ev_), lb_ in blocks.items():
            if ev_ is None or isinstance(ev_, str) or ev_ in ext:
                continue
            LL_, idx_ = walk(level, lb_[0], lb_[1], [], [])
            if LL_ is None:
                continue
            for i_ in idx_:
                k_, t_ = LL_.beh[1]["code"][i_]
                mm_ = re.match(r"setstate (\\d+)$", t_) if k_ == "op" else None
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
                    if re.match(r"(PLAYANIMATION|bi_4c)\\(", t2_):
                        break
                    if t2_ == "m29.f0 = 0":
                        fat.append(s_)
                        break
                break
        FATAL[key] = sorted(set(fat))
    notes.extend(why_note)
    del why_note[:]''')

# 5b. members: behaviour 1's state-0 entry (SoldierA_Roamer b1 L0000) starts m30 = 1 and m45 = 1, the rest 0 - the
# crew families read m45 before writing it
rep('''    for v in used:
        init += ["\\tif (self.fm_%s == NIL)" % v, "\\t{", "\\t\\tself.fm_%s = 0" % v, "\\t}"]''',
    '''    for v in used:
        v0 = {"m30": 1, "m45": 1}.get(v, 0) if ext else 0
        init += ["\\tif (self.fm_%s == NIL)" % v, "\\t{", "\\t\\tself.fm_%s = %d" % (v, v0), "\\t}"]''')

# 5c. the crew families' helpers in the generated file
HELP = r'''
// [flgroups 2026-12-01] the event-driven families (the 1_1 MG-nest crew; FL FIDELITY AN28). Driven by
// anim/fl_walk.scr::crewrun / crewstep: an event waits in self.fm_qe / fm_qp until the driver hands it to the
// family as self.fm_e / self.fm_p
// SENDMESSAGE(msg, p): offered to every man who shares his category-2 link (level.fm_crew[self.fm_nest][1..n], the
// same nest); each takes it in his own state chain (a watcher of that message), as a "w<msg>" event
send local.msg local.p:
	println ("^~^~^ FLMSG " + self.entnum + " sends " + local.msg + " " + local.p + " state " + self.fm_s + " t " + level.time)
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
		if (local.m == self)
		{
			continue
		}
		if (local.m.fm_drv != 1)
		{
			continue
		}
		local.m waitthread post ("w" + local.msg) local.p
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
	println ("^~^~^ FLB0 " + self.entnum + " b1 -> b0 event " + local.ev + " " + local.p + " state " + self.fm_s + " t " + level.time)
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
'''
rep('''def classes(level):''', 'HELP = r"""' + HELP + '"""\n\n\ndef classes(level):')
rep('''    for k, f in sorted(fams.items()):
        if f["ok"] and (f["cls"], f["root"]) in HOOKED:
            lines += f["code"] + [""]''',
    '''    lines += HELP.strip("\\n").split("\\n") + [""]
    # [flgroups] fatal local.key local.s: 1 when the clip state local.s of family local.key plays ends into his death
    lines += ["// [flgroups] 1 when the clip of state local.s (family local.key) ends into a state that sets his health",
              "// to 0 (m29.f0 = 0): the MOHAA side kills him as that clip starts and plays it as his death",
              "fatal local.key local.s:"]
    for k_, ss_ in sorted(FATAL.items()):
        for s_ in ss_:
            lines += ["\\tif (local.key == \\"%s\\" && local.s == %d)" % (k_, s_), "\\t{", "\\t\\tend 1", "\\t}"]
    lines += ["end 0", ""]
    for k, f in sorted(fams.items()):
        if f["ok"] and (f["cls"], f["root"]) in HOOKED:
            lines += f["code"] + [""]''')

# 6. the families the MOHAA side plays: the crew's three
rep('''          ("TransHangout_SoldierTalker1", 1), ("TransHangout_SoldierListener1", 1), ("SoldierA_Roamer", 909)}''',
    '''          ("TransHangout_SoldierTalker1", 1), ("TransHangout_SoldierListener1", 1), ("SoldierA_Roamer", 909),
          # [flgroups 2026-12-01] the 1_1 MG-nest crew: lead 999 (rec 35, st 82), gunner 1102 (rec 33, st 83), feeder 1196 (rec 34, st 84) - maps/coop_fl_1_1.scr fl_crewb0
          ("SoldierA_MachineGunNest", 999), ("SoldierA_MachineGunNest", 1102), ("SoldierA_MachineGunNest", 1196),
          # the 1_3 balcony man's hit machine (anim/pain.scr -> anim/fl_walk.scr::balchit)
          ("SoldierA_Balcony", 906)}''')

# 7. the hit / death draws (8300 / 8301) are played through anim/fl_death.scr's selector: not FSM clips
rep('''            tab[f["cls"]][1].update(f["ids"])''',
    '''            tab[f["cls"]][1].update(i_ for i_ in f["ids"] if i_ not in (8300, 8301))''')

open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched")
