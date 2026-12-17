#!/usr/bin/env python3
"""[nij31 2026-12-05] Frontline mission-logic translator: a level's compiled behaviour scripts (.sin + .cbs, the EA
BSSCRIPTFILETAG bytecode) -> one MOHAA script that runs them (maps/coop_fl_<level>_logic.scr). Our own code; it reads
the player's own disc (or a private extraction of it) and its output is LOCAL, like the converter's data script - it
carries the level's numbers (message ids, text ids, sound ids), never ship or commit it.

Where flfsm.py turns the SOLDIER classes' animation machines into clip pickers, this compiles the MISSION classes
(objective manager, conversations, spawners, trigger objects, destructibles, pickups, set-piece controllers)
instruction for instance, so the objective flow, triggers, timers and messages run as the disc runs them, on the
runtime in coop_mod/flvm.scr (instances, states, events, messages, timers, the trigger volumes, the natives).

Bytecode model (docs/tools/ea/FRONTLINE_REFERENCE.md, cbs_decode FORMAT.md): one 32-bit word per instruction (u16 op,
s16 arg; push / call take a second word); the operand stack and the frame are ONE array of cells, so frame cell k is
the k-th cell from the handler's base: a handler starts with its arguments in cells 0.. (state entry 0, event 2:
parameter + sender, watcher 4: parameter + sender + activator + 0, function: its declared count) and every push grows
the frame. We give every cell a MOHAA local (local.s<k>) and track the depth statically, so the translation is
mechanical and needs no expression rebuilding - nothing the listings' stack folding guessed (their '?stk' lines) is
needed here.

  op  translation                                        op  translation
  11  push imm      s[d] = imm                           0f/10 pushl/popl  s[d] = s[k] / s[k] = s[--d]
  18/19 pushm/popm  member array level.flm_m[obj][b*1000+n]  1b/1c getf/setf  flvm structs (handles, damage blocks)
  02..0e,1e arithmetic / compare / logic in place        13  conv  int() / *1.0
  00/01 jz/jmp      if(s == 0) goto / goto (labels inside the handler's thread)
  16  yield         0: end the handler; else waitframe + goto the resume address
  17  setstate      flvm::setstate (runs the new state's entry), then end
  14  call          waitthread <owner>_b<n>_<addr> (a function thread), result in s[d-n]
  15  ret           end [s0]
  1a  builtin       waitthread coop_mod/flvm.scr::b_<NAME>  (a native flvm implements) or ::nat <idx> (logged, 0)
  1d  pushattr      flvm::attr (the record's parameter block: only the fields decoded so far, else 0 + a log line)
  20  pushc         0 (debug-print strings)

usage: flmission.py <dir with .sin/.cbs + bsbifunc.dat> <level> <out.scr> [--report out.json] [--disc iso]
       [--classes A,B,..]  (default: every class that is not a soldier AI class or the player)
--disc reads the level's placement records (.bpd) for the instance tables; without it only the classes are emitted."""
import argparse
import collections
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FLVM = "coop_mod/flvm.scr"
# natives coop_mod/flvm.scr implements (b_<NAME>); everything else goes to flvm::nat (logged once per name, returns 0)
# - keep in step with flvm.scr. Names: flmission_builtins.json (CRC32-proven names) or bi_<hex> for the unnamed ones.
IMPL = {
    "GETPLAYERAMMO", "ADDPLAYERAMMO", "ADDOBJECTIVE", "SETOBJECTIVE", "ENDLEVEL", "bi_70", "bi_75", "DISPLAYPROMPTTEXT", "DISPLAYPROMPTINTEGER",
    "REGISTERTIMEREVENT", "SENDMESSAGE", "SENDEVENT", "SENDEVENTSELF", "SENDEVENTPARENT", "bi_5b",
    "CREATECHILD", "DESTROYOBJECT", "bi_61", "bi_6f", "GETOBJINFO", "PLAYSOUND", "ENDSOUND", "bi_ba", "SCRIPTERROR",
    "CREATEEXPLOSION", "CREATEPARTICLESYSTEMBYTYPE", "DESTROYPARTICLESYSTEM", "bi_be", "bi_bf", "PLAYVIBRATIONEVENT",
    "bi_88", "SETFOGPARAMS", "bi_e9", "bi_ea", "LOADONESHOTSOUNDBANK", "bi_53", "STATICOBJECTPLAYANIMATION",
    "GETRANDOMINTEGER", "bi_112", "bi_106", "bi_d7", "bi_d8", "bi_d9", "PATHFINDERSETLEVEL", "PATHFINDERFADEVOLUME",
    "bi_ac", "bi_ae", "bi_a3", "AEMSEVENT", "GETSOUNDINFO",
    # [nij31 pass 3] the movers: MECHFOLLOWPATH (path, a18, a20, speed m/s, a4, turn, accel, a19, a21), bi_f6 / bi_f7
    # (the E-boat's pre-path setup / stop, PROV), bi_55 (MovingMechOnPath pause 1 / resume 0, PROV)
    "MECHFOLLOWPATH", "bi_f6", "bi_f7", "bi_55",
    # [nij31 pass 3] PLAYANIMATION(clip id, completion event, x): a scripted character's own clip (3_1 Captain Tarver)
    "PLAYANIMATION",
    # [nij31 pass 4] bi_6d (native 109, 0x22810): turn the body by an angle triple at a rate triple, then the event (doors)
    "bi_6d",
}
# natives that only change what is seen / heard (the set pieces' look); implemented as a log line - counted apart
COSMETIC = {"CREATEPARTICLESYSTEMBYTYPE", "DESTROYPARTICLESYSTEM", "bi_be", "bi_bf", "PLAYVIBRATIONEVENT", "bi_88",
            "SETFOGPARAMS", "LOADONESHOTSOUNDBANK", "bi_53", "STATICOBJECTPLAYANIMATION", "bi_d7", "bi_d8", "bi_d9",
            "PATHFINDERSETLEVEL", "PATHFINDERFADEVOLUME", "bi_ac", "bi_ae", "bi_a3", "AEMSEVENT", "GETSOUNDINFO",
            "ENDSOUND", "bi_ba", "PLAYSOUND"}
OPN = {0x00: "jz", 0x01: "jmp", 0x02: "add", 0x03: "sub", 0x04: "div", 0x05: "mul", 0x06: "neg", 0x07: "eq",
       0x08: "lt", 0x09: "gt", 0x0a: "le", 0x0b: "ge", 0x0c: "and", 0x0d: "or", 0x0e: "not", 0x0f: "pushl",
       0x10: "popl", 0x11: "push", 0x12: "drop", 0x13: "conv", 0x14: "call", 0x15: "ret", 0x16: "yield",
       0x17: "setstate", 0x18: "pushm", 0x19: "popm", 0x1a: "bi", 0x1b: "getf", 0x1c: "setf", 0x1d: "pushattr",
       0x1e: "ne", 0x1f: "nop", 0x20: "pushc"}
BIN = {0x02: "+", 0x03: "-", 0x04: "/", 0x05: "*", 0x07: "==", 0x08: "<", 0x09: ">", 0x0a: "<=", 0x0b: ">=",
       0x1e: "!=", 0x0c: "&&", 0x0d: "||"}
NARGS = {"entry": 0, "event": 2, "watcher": 4}
FUNC_LINK = 2      # [nij31 pass 9] words between a called function's args and its stack (return link)


# ---------------------------------------------------------------------------------------------- class files
def _u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def _cs(b, o):
    return b[o:b.index(b"\0", o)].decode("latin-1")


class Cls:
    """one class: .sin state tables + .cbs code blocks (FORMAT.md section 1; same layout as cbs_decode/sinfmt.py)"""

    def __init__(self, name, d):
        self.name = name
        b = open(os.path.join(d, name + ".sin"), "rb").read()
        c = open(os.path.join(d, name + ".cbs"), "rb").read()
        assert b[:15] == b"BSSCRIPTFILETAG" and c[:15] == b"BSSCRIPTFILETAG", name
        self.parent = _cs(c, 0x24) or None
        S = 0x64
        self.nbeh = struct.unpack_from("<H", b, S + 0x58)[0]
        nstr, stroff = _u32(b, S + 0x5c), _u32(b, S + 0x60)
        p = stroff + nstr * 4 if nstr else 0xc8
        self.behs = []
        q = p + self.nbeh * 0x1c
        for i in range(self.nbeh):
            o = p + i * 0x1c
            B = {"nstate": struct.unpack_from("<H", b, o + 0xc)[0], "level": b[o + 0x18], "states": {}}
            q += B["level"] * 4 + 4
            B["sptr"] = [struct.unpack_from("<i", b, q + 4 * k)[0] for k in range(B["nstate"])]
            q += B["nstate"] * 4
            for k, v in enumerate(B["sptr"]):
                if v in (-1, -2):
                    continue
                e, _h8, _h12, par, dep, nthr, nhand = struct.unpack_from("<IIIHBBB", b, q)
                B["states"][k] = {"entry": e, "parent": None if par == 0xffff else par, "depth": dep,
                                  "nthr": nthr, "nhand": nhand, "hand": [], "thr": []}
                q += 0x14
            for st in B["states"].values():
                for _ in range(st["nhand"]):
                    st["hand"].append(struct.unpack_from("<IHBB", b, q))
                    q += 8
            for st in B["states"].values():
                for _ in range(st["nthr"]):
                    st["thr"].append(struct.unpack_from("<III", b, q))
                    q += 12
            self.behs.append(B)
        n = _u32(c, 0x64)
        o = 0x68
        self.code = []
        for i in range(n):
            w = _u32(c, o)
            o += 4
            self.code.append(c[o:o + w * 4])
            o += w * 4


def decode(code):
    """{word index: (op, arg, ext, raw4)}"""
    out, i, n = {}, 0, len(code) // 4
    while i < n:
        op, arg = struct.unpack_from("<Hh", code, i * 4)
        ext = struct.unpack_from("<I", code, i * 4 + 4)[0] if op in (0x11, 0x14) and i + 1 < n else None
        out[i] = (op, arg, ext, code[i * 4:i * 4 + 4], 2 if ext is not None else 1)
        i += 2 if ext is not None else 1
    return out


def load_builtins(d):
    p = os.path.join(d, "bsbifunc.dat")
    if not os.path.exists(p):
        # the builtin table is the same file in every level's archive: a level extracted without it borrows a sibling's
        sib = [os.path.join(os.path.dirname(os.path.abspath(d)), x, "bsbifunc.dat") for x in sorted(os.listdir(os.path.dirname(os.path.abspath(d))))]
        p = next((q for q in sib if os.path.exists(q)), p)
    b = open(p, "rb").read()
    n, off = struct.unpack_from("<II", b, 0xc)
    out = {}
    for i in range(n):
        _ptr, h, idx, a, c, _j = struct.unpack_from("<IIHhhH", b, off + i * 16)
        out[idx] = (a, c)
    return out


# ---------------------------------------------------------------------------------------------- the program
class Prog:
    def __init__(self, d):
        self.d = d
        self.files = {f[:-4].lower(): f[:-4] for f in os.listdir(d) if f.lower().endswith(".cbs")}
        self.cls = {}
        self.bif = load_builtins(d)
        self.names = {int(k): v for k, v in json.load(open(os.path.join(HERE, "flmission_builtins.json"))).items()}

    def get(self, name):
        if not name:
            return None
        real = self.files.get(name.lower())
        if real is None:
            return None
        if real not in self.cls:
            self.cls[real] = Cls(real, self.d)
        return self.cls[real]

    def chain(self, name):
        out, c = [], self.get(name)
        while c is not None:
            out.append(c)
            c = self.get(c.parent)
        return out

    def owner(self, cname, bi, seg):
        for c in self.chain(cname):
            if bi < len(c.behs) and c.behs[bi]["level"] == seg:
                return c
        return None

    def bname(self, idx):
        return self.names.get(idx) or "bi_%02x" % idx

    def state_table(self, cname, bi):
        """the class's resolved states of behaviour bi: {state: record}, inherited (-2) ones from the parents"""
        out = {}
        ch = self.chain(cname)
        nst = ch[0].behs[bi]["nstate"] if bi < len(ch[0].behs) else 0
        for k in range(nst):
            for c in ch:
                if bi >= len(c.behs):
                    break
                v = c.behs[bi]["sptr"][k] if k < len(c.behs[bi]["sptr"]) else -1
                if v == -1:
                    break
                if v == -2:
                    continue
                out[k] = c.behs[bi]["states"][k]
                break
        return out

    def is_soldier(self, cname):
        return any(c.name in ("SoldierA_Roamer", "Player") for c in self.chain(cname))


def lab(owner, bi, addr):
    return "%s_b%d_%04x" % (owner, bi, addr & 0xffffff)


def lit(v):
    """an immediate as a MOHAA literal: small ints decimal, short round floats as floats, hashes as signed ints"""
    s = struct.unpack("<i", struct.pack("<I", v))[0]
    if -0x10000 < s <= 0xffff:
        return str(s) if s >= 0 else "( 0 - %d )" % -s
    f = struct.unpack("<f", struct.pack("<I", v))[0]
    e = (v >> 23) & 0xff
    if 0x60 < e < 0x9c:
        t = "%.6g" % f
        if struct.pack("<f", float(t)) == struct.pack("<I", v) and "e" not in t:
            if "." not in t:
                t += ".0"
            return t if f >= 0 else "( 0 - %s )" % t[1:]
    return str(s) if s >= 0 else "( 0 - %d )" % -s


class Translator:
    def __init__(self, prog, stats):
        self.P = prog
        self.S = stats
        self.funcs = {}          # label -> nargs   (function threads still to emit)
        self.done = set()
        self.out = []

    def returns(self, owner, bi, addr):
        ins = decode(owner.code[bi])
        a = addr & 0xffffff
        for i in sorted(ins):
            if i >= a and ins[i][0] == 0x15:
                return bool(ins[i][3][2])
        return False

    def emit_handler(self, cname, bi, addr, kind, nargs):
        """one thread for the code at addr (segment-qualified) of class cname's behaviour bi"""
        own = self.P.owner(cname, bi, addr >> 24)
        if own is None:
            self.S["missing_code"] += 1
            return None
        L = lab(own.name, bi, addr)
        if L in self.done:
            return L
        self.done.add(L)
        ins = decode(own.code[bi])
        start = addr & 0xffffff
        # reachable instructions and the stack depth at each (static: the bytecode keeps it consistent)
        # [nij31 pass 9] a called function's evaluation stack starts above its args AND the two-word return link the
        # call writes (ShotgunAmmo 0x0006 reads its three GETs as pushl 4 / 5 / 6): handlers are not called frames
        depth = {start: nargs + (FUNC_LINK if kind == "function" else 0)}
        work = [start]
        order = []
        while work:
            i = work.pop()
            if i not in ins:
                continue
            if i in order:
                continue
            order.append(i)
            op, arg, ext, raw, n = ins[i]
            d = depth[i]
            nd, succ = d, [i + n]
            if op == 0x11 or op in (0x0f, 0x18, 0x1d, 0x20):
                nd = d + 1
            elif op in (0x10, 0x19, 0x00, 0x17):
                nd = d - 1
            elif op in BIN:
                nd = d - 1
            elif op == 0x12:
                nd = d - arg
            elif op == 0x1c:
                nd = d - 2
            elif op == 0x1a:
                na, ns = self.P.bif.get(arg, (0, 0))
                nd = d - max(ns, 0) + (1 if (na < ns or na == -1) else 0)
            elif op == 0x14:
                tgt = self.P.owner(cname, bi, ext >> 24)
                r = self.returns(tgt, bi, ext) if tgt else False
                nd = d - raw[2] + (1 if r else 0)
            if op == 0x00:
                succ = [i + n, i + arg]
            elif op == 0x01:
                succ = [i + arg]
            elif op == 0x16:
                succ = [i + arg] if arg else []
            elif op in (0x15, 0x17):
                succ = []
            for s_ in succ:
                if s_ not in depth:
                    depth[s_] = nd
                    work.append(s_)
                elif depth[s_] != nd:
                    self.S["depth_conflict"] += 1
        order.sort()
        targets = set()
        for k, i in enumerate(order):
            op, arg, n = ins[i][0], ins[i][1], ins[i][4]
            if op in (0x00, 0x01) or (op == 0x16 and arg):
                targets.add(i + arg)
            # fall-through into code that is not next in address order (a gap of unreachable words): jump there
            if op not in (0x01, 0x15, 0x16, 0x17) and (i + n) in depth and (k + 1 >= len(order) or order[k + 1] != i + n):
                targets.add(i + n)
                self.S["late_label"] += 1
        params = " ".join(["local.i"] + ["local.s%d" % k for k in range(nargs)])
        o = self.out
        o.append("")
        o.append("// %s behaviour %d at %04x (%s, %d args)" % (own.name, bi, start, kind, nargs))
        o.append("%s %s:{" % (L, params))
        for k, i in enumerate(order):
            if i in targets:
                o.append("%s_%04x:" % (L, i))
            self.S["ops"] += 1
            line = self.op(cname, own, bi, L, i, ins[i], depth[i])
            if line is None:
                self.S["ops_untranslated"] += 1
                self.S["op_untr"][OPN.get(ins[i][0], "op%02x" % ins[i][0])] += 1
                o.append("	println \"^~^~^ FLM untranslated op %s at %04x in %s\"" % (OPN.get(ins[i][0], "?"), i, L))
                continue
            for ln in line:
                o.append("	" + ln)
            op, n = ins[i][0], ins[i][4]
            if op not in (0x01, 0x15, 0x16, 0x17) and (i + n) in depth and (k + 1 >= len(order) or order[k + 1] != i + n):
                o.append("	goto %s_%04x" % (L, i + n))
        o.append("}end")
        return L

    def op(self, cname, own, bi, L, i, t, d):
        op, arg, ext, raw, n = t
        s = lambda k: "local.s%d" % k  # noqa: E731
        if op == 0x11:
            return ["%s = %s" % (s(d), lit(ext))]
        if op == 0x0f:
            return ["%s = %s" % (s(d), s(arg))]
        if op == 0x10:
            return ["%s = %s" % (s(arg), s(d - 1))]
        if op == 0x18:
            # an unset member reads NIL (the VM's memory starts zeroed): 0, or the arithmetic below throws (TRAPS T17)
            return ["%s = level.flm_m[local.i][%d]" % (s(d), bi * 1000 + arg),
                    "if( %s == NIL ){ %s = 0 }" % (s(d), s(d))]
        if op == 0x19:
            return ["level.flm_m[local.i][%d] = %s" % (bi * 1000 + arg, s(d - 1))]
        if op in BIN:
            return ["%s = ( %s %s %s )" % (s(d - 2), s(d - 2), BIN[op], s(d - 1))]
        if op == 0x06:
            return ["%s = ( 0 - %s )" % (s(d - 1), s(d - 1))]
        if op == 0x0e:
            return ["%s = !%s" % (s(d - 1), s(d - 1))]
        if op == 0x13:
            return ["%s = int( %s )" % (s(d - 1), s(d - 1))] if arg == 2 else ["%s = ( %s * 1.0 )" % (s(d - 1), s(d - 1))]
        if op == 0x12:
            return []
        if op == 0x1f:
            return []
        if op == 0x20:
            return ["%s = 0" % s(d)]
        if op == 0x1d:
            self.S["attr_reads"][(cname, raw[3], raw[2])] += 1
            return ["%s = waitthread %s::attr local.i %d %d" % (s(d), FLVM, raw[3], raw[2])]
        if op == 0x1b:
            return ["%s = waitthread %s::getf %s %d" % (s(d - 1), FLVM, s(d - 1), arg)]
        if op == 0x1c:
            return ["waitthread %s::setf %s %d %s" % (FLVM, s(d - 1), arg, s(d - 2))]
        if op == 0x00:
            return ["if( %s == 0 ){ goto %s_%04x }" % (s(d - 1), L, i + arg)]
        if op == 0x01:
            return ["goto %s_%04x" % (L, i + arg)]
        if op == 0x16:
            if not arg:
                return ["end"]
            self.S["yield_resume"] += 1
            return ["waitframe", "goto %s_%04x" % (L, i + arg)]
        if op == 0x17:
            return ["waitthread %s::setstate local.i %d %s" % (FLVM, bi, s(d - 1)), "end"]
        if op == 0x15:
            return ["end %s" % s(0)] if raw[2] else ["end"]
        if op == 0x14:
            na = raw[2]
            tgt = self.P.owner(cname, bi, ext >> 24)
            if tgt is None:
                return None
            r = self.returns(tgt, bi, ext)
            self.funcs[(cname, bi, ext)] = na
            fl = lab(tgt.name, bi, ext)
            args = " ".join(s(k) for k in range(d - na, d))
            call = "waitthread %s local.i %s" % (fl, args)
            return ["%s = %s" % (s(d - na), call)] if r else [call]
        if op == 0x1a:
            na, ns = self.P.bif.get(arg, (0, 0))
            ns = max(ns, 0)
            nm = self.P.bname(arg)
            ret = na < ns or na == -1
            args = " ".join(s(k) for k in range(d - ns, d))
            self.S["natives"][nm] += 1
            if nm in IMPL:
                call = "waitthread %s::b_%s local.i %s" % (FLVM, nm, args)
                self.S["natives_impl"] += 1
                if nm in COSMETIC:
                    self.S["natives_cosmetic"] += 1
            else:
                call = "waitthread %s::nat local.i %d %d %s" % (FLVM, arg, ns, args)
                self.S["natives_unimpl"][nm] += 1
            return ["%s = %s" % (s(d - ns), call)] if ret else [call]
        return None


def emit_class(T, P, cname, lines):
    """the class's dispatch threads + its handler threads"""
    S = T.S
    nb = len(P.get(cname).behs)
    ent, evs, wts = [], [], []
    for bi in range(nb):
        st = P.state_table(cname, bi)
        for k, rec in sorted(st.items()):
            L = T.emit_handler(cname, bi, rec["entry"], "entry", 0)
            if L:
                ent.append((bi, k, L))
        # resolved per state: the nearest state up the parent chain that answers an event / a message
        for k in sorted(st):
            seen_e, seen_m = set(), set()
            s_ = k
            while s_ is not None and s_ in st:
                rec = st[s_]
                for a, ev, _b, _fl in rec["hand"]:
                    if ev in seen_e:
                        continue
                    seen_e.add(ev)
                    L = None if a == 0xffffffff else T.emit_handler(cname, bi, a, "event", NARGS["event"])
                    evs.append((bi, k, ev, L))
                for a, p1, p2 in rec["thr"]:
                    msg, filt, fl = p2 & 0xffff, (p2 >> 16) & 0xff, p2 >> 24
                    if a == 0xffffffff:
                        continue
                    # [nij31 pass 4] a nearer state's watcher hides a farther one only when message, p1 AND filter all
                    # match (registration 0x2e540: an entry of the same object with the same msg / p1 / filter is
                    # flagged 2 and skipped by the dispatch 0x2e610; any other entry stays live). Keyed by message alone,
                    # 3_1's AA_Gun_3_1 lost its state-0 '42 over cat 1' clean-up under its own '42 over cat 6' (FIDELITY NB35)
                    if (msg, p1, filt) in seen_m:
                        continue
                    seen_m.add((msg, p1, filt))
                    L = T.emit_handler(cname, bi, a, "watcher", NARGS["watcher"])
                    wts.append((bi, k, msg, filt, p1, L))
                    S["watchers"] += 1
                s_ = rec["parent"]
    # functions called from those handlers (transitively)
    while True:
        todo = [(k, v) for k, v in T.funcs.items() if lab(P.owner(k[0], k[1], k[2] >> 24).name, k[1], k[2]) not in T.done]
        if not todo:
            break
        for (c, bi, a), na in todo:
            T.emit_handler(c, bi, a, "function", na)
    lines.append("")
    lines.append("// ===== class %s (%s)" % (cname, " < ".join(c.name for c in P.chain(cname))))
    lines.append("%s__entry local.i local.bi local.st:{" % cname)
    lines.append("\tlocal.k = local.bi * 1000 + local.st")
    lines.append("\tswitch( local.k ){")
    for bi, k, L in ent:
        lines.append("\t\tcase %d:" % (bi * 1000 + k))
        lines.append("\t\t\twaitthread %s local.i" % L)
        lines.append("\t\t\tbreak")
    lines.append("\t}")
    lines.append("}end")
    lines.append("%s__event local.i local.bi local.st local.ev local.p local.snd:{" % cname)
    lines.append("\tlocal.k = local.bi * 1000 + local.st")
    lines.append("\tlocal.h = 0")
    by = collections.defaultdict(list)
    for bi, k, ev, L in evs:
        by[bi * 1000 + k].append((ev, L))
    lines.append("\tswitch( local.k ){")
    for key in sorted(by):
        lines.append("\t\tcase %d:" % key)
        for ev, L in by[key]:
            if L:
                lines.append("\t\t\tif( local.ev == %d ){" % ev)
                lines.append("\t\t\t\tlocal.h = 1")
                lines.append("\t\t\t\tthread %s local.i local.p local.snd" % L)
                lines.append("\t\t\t}")
            else:
                lines.append("\t\t\tif( local.ev == %d ){ local.h = 2 }" % ev)
        lines.append("\t\t\tbreak")
    lines.append("\t}")
    lines.append("}end local.h")
    lines.append("%s__msg local.i local.bi local.st local.msg local.p local.snd local.act:{" % cname)
    lines.append("\tlocal.k = local.bi * 1000 + local.st")
    lines.append("\tlocal.h = 0")
    bym = collections.defaultdict(list)
    for bi, k, msg, filt, p1, L in wts:
        bym[bi * 1000 + k].append((msg, filt, p1, L))
    lines.append("\tswitch( local.k ){")
    for key in sorted(bym):
        lines.append("\t\tcase %d:" % key)
        nth = collections.Counter()
        for msg, filt, p1, L in bym[key]:
            nth[msg] += 1
            # [nij31 pass 4] two live watchers of one message (different p1 / filter) are queued one after the other,
            # the nearer state's first; the delivery 0x2e720 drops a queued one when the object's state changed meanwhile
            if nth[msg] > 1:
                lines.append("\t\t\tif( local.msg == %d && level.flm_ost[local.i][local.bi] == local.st ){" % msg)
                lines.append("\t\t\t\tif( ( waitthread %s::accept local.i local.snd local.act %d %d %d ) == 1 ){"
                             % (FLVM, filt, p1 >> 16, p1 & 0xffff))
                lines.append("\t\t\t\t\tlocal.h = 1")
                lines.append("\t\t\t\t\tthread %s local.i local.p local.snd local.act 0" % L)
                lines.append("\t\t\t\t}")
                lines.append("\t\t\t}")
                continue
            lines.append("\t\t\tif( local.msg == %d ){" % msg)
            lines.append("\t\t\t\tif( ( waitthread %s::accept local.i local.snd local.act %d %d %d ) == 1 ){"
                         % (FLVM, filt, p1 >> 16, p1 & 0xffff))
            lines.append("\t\t\t\t\tlocal.h = 1")
            lines.append("\t\t\t\t\tthread %s local.i local.p local.snd local.act 0" % L)
            lines.append("\t\t\t\t}")
            lines.append("\t\t\t}")
        lines.append("\t\t\tbreak")
    lines.append("\t}")
    lines.append("}end local.h")
    msgs = sorted({m for _b, _k, m, _f, _p, _L in wts})
    return msgs, nb


# ---------------------------------------------------------------------------------------------- records
def records(iso, level):
    sys.path.insert(0, HERE)
    import flcore
    import flscene
    L = flcore.Level(flcore.Disc(iso), level)
    coll = list(L.collision())
    allc = [v for _, vs, _ in coll for v in vs]
    lo = [min(v[k] for v in allc) for k in range(3)]
    hi = [max(v[k] for v in allc) for k in range(3)]
    off = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0.0)
    X = lambda p: ((p[0] - off[0]) * 48.0, (p[1] - off[1]) * 48.0, (p[2] - off[2]) * 48.0)  # noqa: E731
    out = []
    for e in L.entities():
        r = e["raw"]
        w = flscene.words(e)

        def cstr(o):
            if not (0 < o < len(r)) or o % 4:
                return ""
            z = r.find(b"\0", o)
            s_ = r[o:z]
            try:
                s_ = s_.decode("ascii")
            except UnicodeDecodeError:
                return ""
            return s_ if s_ and all(32 <= ord(c) < 127 for c in s_) else ""
        n = len(w)
        d = {"i": e["i"], "kind": w[3] if n > 3 else 0, "pos": X(e["pos"]),
             "radius": 0.0, "vol": None, "quat": None,
             "team": (w[13] >> 8) & 255 if n > 13 else 0,
             "start": cstr(w[16]) if n > 16 else "", "child": cstr(w[19]) if n > 19 else "",
             "sstate": cstr(w[21]) if n > 21 else "", "links": [], "slots": {}, "words": list(w)}
        if n > 12:
            # [nij31 9g] the volume as the XBE tests it (0x32d90): shape s16 +0x2c, dims s16 +0x2e / +0x32 / +0x30 at 1/16 m
            sh, a16 = struct.unpack("<hh", struct.pack("<I", w[11]))
            c16, b16 = struct.unpack("<hh", struct.pack("<I", w[12]))
            q = struct.unpack("<4f", struct.pack("<4I", *w[7:11]))
            a_, b_, c_ = a16 / 16.0, b16 / 16.0, c16 / 16.0
            if a16 > 0 and sh in (0, 1, 2):
                d["vol"] = (sh, a_, b_, c_)
                d["quat"] = q
                if sh == 0 or sh == 1:
                    bound = max(a_, abs(b_), abs(c_)) if sh == 1 else a_
                else:
                    bound = (a_ * a_ / 4 + max(b_ * b_, c_ * c_) / 4 * 2) ** 0.5
                d["radius"] = bound * 48.0
        if n > 17 and 0 < w[17] < len(r) - 3 and w[17] % 4 == 0:
            p = w[17] // 4
            c = w[p]
            if 0 < c < 64 and p + c < n:
                d["links"] = [(v >> 16, v & 0xffff) for v in w[p + 1:p + 1 + c]]
        for k in range(22, 28):
            if k < n and 0 < w[k] < len(r) - 3 and w[k] % 4 == 0:
                p = w[k] // 4
                c = w[p]
                if 0 < c < 32 and p + c < n and all(v < 1000 for v in w[p + 1:p + 1 + c]):
                    d["slots"][k - 22] = list(w[p + 1:p + 1 + c])
        out.append(d)
    return out


_KINDS = None


def _f32(v):
    return struct.unpack("<f", struct.pack("<I", v & 0xffffffff))[0]


def _floatish(v):
    """[nij31 PROV] a dword attr is returned raw by its getter (mov); the class code decides int or float. A value whose
    bits are a plain float (exponent 2^-15..2^25, low 12 mantissa bits clear or a value with <= 4 decimals) is taken
    as a float - start / end distances, delays; hashes and small ints stay ints (FIDELITY NB3)"""
    v &= 0xffffffff
    if v < 0x01000000 or v == 0xffffffff:
        return None
    e = (v >> 23) & 0xff
    if not 0x70 <= e <= 0x98:
        return None
    f = _f32(v)
    if (v & 0xfff) == 0 or abs(f * 10000 - round(f * 10000)) < 1e-3 * max(1.0, abs(f)):
        return f
    return None


def attrs_for(cls_chain, d):
    """[nij31 2026-12-06] attr(table 0, idx) of a placement record, read as the original does: op 0x1d -> 0x2cd80
    dispatches on record word 3 (kind) to a per-kind getter; fl_attr_kinds.json is that getter table decoded from
    DEFAULT.XBE (nij31 tools/attrkinds.py, after codedecode fl_attr.py): attr -> byte offset, type
    (b byte / h s16 / H u16 / i dword / f float), shift, mask, scale. Replaces the first pass's inferred Conversation
    rule (its attr 19 / 21 are kind 1's s16 at 0x3a / 0x3c)."""
    global _KINDS
    if _KINDS is None:
        _KINDS = json.load(open(os.path.join(HERE, "fl_attr_kinds.json")))
    w = d["words"]
    raw = b"".join(struct.pack("<I", x & 0xffffffff) for x in w)
    a = {}
    for k, (off, t, sh, mask, scale) in _KINDS.get(str(d["kind"]), {}).items():
        if off + (4 if t in "if" else 2 if t in "hH" else 1) > len(raw):
            continue
        if t == "b":
            v = raw[off]
        elif t == "h":
            v = struct.unpack_from("<h", raw, off)[0]
        elif t == "H":
            v = struct.unpack_from("<H", raw, off)[0]
        elif t == "f":
            v = struct.unpack_from("<f", raw, off)[0]
        else:
            v = struct.unpack_from("<i", raw, off)[0]
            f = _floatish(v)
            if f is not None:
                v = f
        if sh:
            v >>= sh
        if mask:
            v &= mask
        if scale != 1.0:
            v = v * scale
        a[int(k)] = v
    return a


# ---------------------------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("clsdir")
    ap.add_argument("level")
    ap.add_argument("out")
    ap.add_argument("--report")
    ap.add_argument("--disc")
    ap.add_argument("--classes")
    ap.add_argument("--text", help="the disc's chars.bum (text ids -> strings, LOCAL output only)")
    a = ap.parse_args(argv)
    P = Prog(a.clsdir)
    allc = sorted(P.files.values())
    if a.classes:
        want = [c for c in a.classes.split(",") if c]
    else:
        want = [c for c in allc if not P.is_soldier(c)]
    S = collections.Counter()
    S["natives"] = collections.Counter()
    S["natives_unimpl"] = collections.Counter()
    S["op_untr"] = collections.Counter()
    S["attr_reads"] = collections.Counter()
    T = Translator(P, S)
    disp = []
    lis = collections.defaultdict(set)
    nbeh = {}
    for c in want:
        T.funcs = {}
        msgs, nb = emit_class(T, P, c, disp)
        nbeh[c] = nb
        for m in msgs:
            lis[m].add(c)
    hdr = ["// GENERATED on this PC by docs/tools/frontline/flmission.py from the player's own disc (level %s)." % a.level,
           "// Not part of the mod source: the level's mission classes compiled to MOHAA script, run by coop_mod/flvm.scr.",
           "// Local only - never commit or ship (it carries the disc's numbers).", "", "init:{"]
    hdr.append('\tlevel.flm_level = "%s"' % a.level)
    hdr.append('\tlevel.flm_logic = "maps/coop_fl_%s_logic.scr"' % a.level)
    for c in want:
        hdr.append('\tlevel.flm_known["%s"] = 1' % c)
        hdr.append('\tlevel.flm_nbeh["%s"] = %d' % (c, nbeh[c]))
    for c in allc:
        if P.is_soldier(c):
            hdr.append('\tlevel.flm_soldier["%s"] = 1' % c)
    # destructibles: a non-soldier class with a live handler for the damage event (43) in any state gets a damage
    # trigger from flvm (dmgproxy)
    for c in want:
        if P.is_soldier(c) or not P.chain(c):
            continue
        if any(ev == 43 and a != 0xffffffff for bi in range(len(P.chain(c)[0].behs))
               for st in P.state_table(c, bi).values() for a, ev, _b, _fl in st["hand"]):
            hdr.append('\tlevel.flm_dmg["%s"] = 1' % c)
    for m in sorted(lis):
        for c in sorted(lis[m]):
            hdr.append('\tlevel.flm_hl["%s"][%d] = 1' % (c, m))
    recs = []
    if a.disc:
        recs = records(a.disc, a.level)
        hdr.append("\tlevel.flm_rn = %d" % len(recs))
        for d in recs:
            r = d["i"] + 1
            p = d["pos"]
            hdr.append("\tlevel.flm_rpos[%d] = ( %.0f %.0f %.0f )" % (r, p[0], p[1], p[2]))
            hdr.append('\tlevel.flm_rkind[%d] = %d' % (r, d["kind"]))
            hdr.append('\tlevel.flm_rrad[%d] = %.0f' % (r, d["radius"]))
            if d.get("vol"):
                sh, va, vb, vc = d["vol"]
                hdr.append('\tlevel.flm_rvs[%d] = %d' % (r, sh))
                hdr.append('\tlevel.flm_rva[%d] = %.2f' % (r, va * 48.0))
                hdr.append('\tlevel.flm_rvb[%d] = %.2f' % (r, vb * 48.0))
                hdr.append('\tlevel.flm_rvc[%d] = %.2f' % (r, vc * 48.0))
                if sh == 2:
                    qw, qx, qy, qz = d["quat"]
                    R = ((1 - 2 * qy * qy - 2 * qz * qz, 2 * qx * qy - 2 * qw * qz, 2 * qx * qz + 2 * qw * qy),
                         (2 * qx * qy + 2 * qw * qz, 1 - 2 * qx * qx - 2 * qz * qz, 2 * qy * qz - 2 * qw * qx),
                         (2 * qx * qz - 2 * qw * qy, 2 * qy * qz + 2 * qw * qx, 1 - 2 * qx * qx - 2 * qy * qy))
                    for k in range(3):
                        hdr.append('\tlevel.flm_rm%d[%d] = ( %.5f %.5f %.5f )' % (k, r, R[k][0], R[k][1], R[k][2]))
            hdr.append('\tlevel.flm_rteam[%d] = %d' % (r, d["team"]))
            # the record's own object runs its start class (word 16); a class name the level has not got = no object
            st = d["start"] if P.get(d["start"]) else ""
            hdr.append('\tlevel.flm_rcls[%d] = "%s"' % (r, P.get(st).name if st else ""))
            ch = P.get(d["child"])
            hdr.append('\tlevel.flm_rchild[%d] = "%s"' % (r, ch.name if ch else ""))
            hdr.append('\tlevel.flm_rss[%d] = "%s"' % (r, d["sstate"]))
            hdr.append('\tlevel.flm_rlkn[%d] = %d' % (r, len(d["links"])))
            for k, (cat, i_) in enumerate(d["links"]):
                hdr.append('\tlevel.flm_rlk[%d][%d] = %d' % (r, k + 1, cat * 65536 + i_))
            for sl, ms in sorted(d["slots"].items()):
                hdr.append('\tlevel.flm_rsln[%d][%d] = %d' % (r, sl, len(ms)))
                for k, m in enumerate(ms):
                    hdr.append('\tlevel.flm_rsl[%d][%d][%d] = %d' % (r, sl, k + 1, m))
            cc = [c.name for c in P.chain(ch.name if ch else (st or ""))]
            for k, v in sorted(attrs_for(cc, d).items()):
                if isinstance(v, float):
                    vs = ("%.6f" % abs(v)).rstrip("0")
                    vs = vs + "0" if vs.endswith(".") else vs
                else:
                    vs = "%d" % abs(v)
                hdr.append('\tlevel.flm_ra[%d][%d] = %s' % (r, k, ("( 0 - %s )" % vs) if v < 0 else vs))
    if a.text:
        tx = [p for p in open(a.text, "rb").read().split(b"\0") if p]
        ids = set()
        for ln in T.out:
            pass
        for i_ in range(min(len(tx), 800)):
            s_ = tx[i_].decode("latin-1").replace('"', "'").replace("\\", "/")
            hdr.append('\tlevel.flm_txt[%d] = "%s"' % (i_, s_))
    hdr.append("}end")
    hdr.append("")
    # message dispatch over the classes that answer it
    body = []
    body.append("flm_entry local.i local.bi local.st:{")
    body.append("\tlocal.c = level.flm_ocls[local.i]")
    body.append("\tswitch( local.c ){")
    for c in want:
        body.append('\t\tcase "%s":' % c)
        body.append("\t\t\twaitthread %s__entry local.i local.bi local.st" % c)
        body.append("\t\t\tbreak")
    body.append("\t}")
    body.append("}end")
    for kind, sig, args in (("event", "local.i local.bi local.st local.ev local.p local.snd",
                             "local.i local.bi local.st local.ev local.p local.snd"),
                            ("msg", "local.i local.bi local.st local.msg local.p local.snd local.act",
                             "local.i local.bi local.st local.msg local.p local.snd local.act")):
        body.append("flm_%s %s:{" % (kind, sig))
        body.append("\tlocal.h = 0")
        body.append("\tlocal.c = level.flm_ocls[local.i]")
        body.append("\tswitch( local.c ){")
        for c in want:
            body.append('\t\tcase "%s":' % c)
            body.append("\t\t\tlocal.h = waitthread %s__%s %s" % (c, kind, args))
            body.append("\t\t\tbreak")
        body.append("\t}")
        body.append("}end local.h")
    text = "\n".join(hdr + body + disp + T.out) + "\n"
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "wb").write(text.replace("\n", "\r\n").encode("latin-1"))
    tot = S["natives_impl"] + sum(S["natives_unimpl"].values())
    rep = {"level": a.level, "classes": want, "threads": len(T.done), "ops": S["ops"],
           "ops_untranslated": S["ops_untranslated"], "op_untranslated_by_kind": dict(S["op_untr"]),
           "watchers": S["watchers"], "yield_resume": S["yield_resume"], "depth_conflicts": S["depth_conflict"],
           "missing_code": S["missing_code"], "late_labels": S["late_label"], "label_missing": S["label_missing"],
           "native_calls": tot, "native_calls_implemented": S["natives_impl"],
           "native_calls_cosmetic": S["natives_cosmetic"],
           "natives_by_name": dict(S["natives"].most_common()),
           "natives_unimplemented": dict(S["natives_unimpl"].most_common()),
           "attr_reads": {"%s t%d i%d" % k: v for k, v in sorted(S["attr_reads"].items())},
           "records": len(recs), "lines": text.count("\n")}
    if a.report:
        json.dump(rep, open(a.report, "w"), indent=1)
    print(json.dumps({k: rep[k] for k in ("threads", "ops", "ops_untranslated", "native_calls",
                                          "native_calls_implemented", "native_calls_cosmetic", "lines",
                                          "depth_conflicts", "label_missing")}))


if __name__ == "__main__":
    main()
