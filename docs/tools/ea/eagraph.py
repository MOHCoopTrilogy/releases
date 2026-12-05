#!/usr/bin/env python3
"""European Assault animation state graphs (FileTypeAnimationGraph, the .aso files), read from a level stream. Our own
code, stdlib only; runs on the PLAYER's PC inside the converter (read only: it decides which clips are written).

Decoded 2026-11-30 (animgaps agent) on the user's own Xbox USA disc, 1_11 level_a.str, 50 graphs / 248 KB. The record
type ids are eaanim.eahash("EALA::Character::<Class>"), the class names read from DEFAULT.XBE.

graph chunk  type 0x4f888d9c ('ASOb' at +0x28). Pointers are offsets from the chunk start + 0x20 (as the clip bank).
  +0x40 ptr to the transition list, +0x48 u32 nS, +0x4c u32 nT, +0x50 nS x ptr STATE; then u32 nT, nT x ptr
             TRANSITION (16 bytes each).
STATE        +0 u32 0, +4 ptr TREE (a CompoundOperation), +8 ptr name (zero-terminated, e.g. "AGONY_IDLE"; a
             one-shot state is often named after its clip, e.g. "agony_b_FROM_crouch_aim_a"), +12 u32 the name's length
             ([eaanim 2026-12-02] the 0.7.x reader took +12 for a state id; nothing used it).
TRANSITION   [eaanim 2026-12-02, decoded] +0 u32 FROM core pose, +4 u32 TO core pose, +8 u32 CRC32 of the name of the
             state that plays the move ("<from>_TO_<to>", e.g. "crouch_hide_TO_stand_hide"), +12 u32 0. So the graph
             names its own core poses: CoverPoint.aso 101 crouch_hide, 113 crouch_peek_over, 133 crouch_aim_over,
             1 stand_hide, 31 stand_aim_left, 801 cover_stand_enter_center ... (core_poses()). The core pose is the
             number the Lua selectors read back with NPCGetCorePose().
nodes (tree):
  CompoundOperation     dfce76c7  +4 u32 n, +8 ptr OPERATOR, +12 n x ptr OPERAND
  SequenceOperator      45f1ea9b  (no fields): play the operands in order
  RandomOperator        5e8353c6  pick one operand by its WeightedOperand weight
  SelectionOperator     42746439  +4 ptr self, +8 u32 name length, +12 ptr, +16 u32 Lua size, +24 name ("Choose...()")
                                  then the compiled Lua 5.0 selector ("\\x1bLuaP"); its return value v picks operand v
                                  (1-based) - eacast/tools/lua50.py disassembles it
  MatrixBlendOperator   blend grid over MatrixBlendOperands (the MG traverse grid); LinearBlendExOperator: linear blend
  SimpleOperand         5902f3d5  +4 ptr OPERATION
  WeightedOperand       46103038  +4 ptr OPERATION, +8 f32 weight
  MatrixBlendOperand    3e44872d  +4 ptr OPERATION, +8 f32 x, +12 f32 y
  AnimationOperation    978a0042  +0x04 u32 1, +0x08 u32 1 (5 / 6 / 7 on three ops), +0x0c u32 0, +0x10 u32 clip name
                                  hash (the bank key), +0x14 u16 n, then n 12-byte entries from +0x16: u16 frame (30 fps,
                                  the clip's own), u16 tag, u32 value, u32 extra. [eaanim 2026-12-02] tags decoded:
                                  c811 SET CORE POSE value at frame (every op has one: 722 on the run cycle, 101 on the
                                  crouch hide, 700-799 = running), ca00 FOOTSTEP (value 6) at frame (the run's right
                                  foot down at 0, left at 10: the ankle lows), caf0 SOUND EVENT value at frame
                                  (clip_sounds). cb27 / cb32 / cb29-31 / c80x / ca0a / ca13 / ca81 / c820: not decoded
                                  (cb27 / cb32 carry value 0 on frame 0 of nearly every op: flags [PROV])
  MessageOperation      d372cdff  +4 the message name inline, zero-padded ("AimFire", "Death"); the rest not decoded
  MatrixBlendOperator / LinearBlendExOperator  +4 ptr name, +8 u32 name length, +12 ptr Lua, +16 u32 Lua size, +20 0,
                                  twice (the two blend inputs, each a compiled Lua expression like a SelectionOperator's)
  an OPERATION may itself be a CompoundOperation (a nested tree).
"""
import struct

import eachar
import eaanim

CHUNK_GRAPH = 0x4f888d9c
T = {eaanim.eahash("EALA::Character::" + n): n for n in (
    "CompoundOperation SequenceOperator RandomOperator SelectionOperator MatrixBlendOperator LinearBlendExOperator "
    "PhaseMatchedLinearBlendOperator LinearBlendOperator SimpleOperand WeightedOperand MatrixBlendOperand "
    "AnimationOperation MessageOperation").split()}


class Graph:
    def __init__(self, d, p, size, gid):
        self.d, self.p, self.size, self.id = d, p, size, gid
        # [eaanim 2026-12-02] a graph shared from another file (MMG.aso, NemesisOrders.aso) is stored behind a path
        # prefix: +0x10 u32 2, +0x14 u32 c57d8b33, +0x18 u32 2, +0x1c u32 path length, +0x20 the path ("z:\moh4\...
        # \MMG.aso"), then the same graph layout with its 'ASOb' further on. The 0.7.x reader took the path for the
        # header and read no state at all from those two (MMG 6.9 KB, NemesisOrders)
        o = d.find(b"ASOb", p, p + min(size, 0x400))
        h = o - 0x28 if o >= p + 0x28 else p
        self.h = h
        self.B = h + 0x20
        u = self.u32
        p = h
        ns = u(p + 0x48)
        if ns > 4096:
            ns = 0
        self.states = []
        for i in range(ns):
            a = self.B + u(p + 0x50 + 4 * i)
            if not (p <= a < p + size - 16):
                continue
            tree, name, nlen = u(a + 4), u(a + 8), u(a + 12)
            self.states.append({"id": i, "nlen": nlen, "name": self._str(self.B + name) if name else "",
                                "tree": self.B + tree if tree else None})
        tp = p + 0x50 + 4 * ns
        nt = u(tp)
        p = self.p
        self.transitions = []
        for i in range(nt if nt < 4096 else 0):
            a = self.B + u(tp + 4 + 4 * i)
            if p <= a < p + size - 16:
                self.transitions.append(struct.unpack_from("<4I", d, a))

    def u32(self, a):
        return struct.unpack_from("<I", self.d, a)[0]

    def f32(self, a):
        return struct.unpack_from("<f", self.d, a)[0]

    def _str(self, a):
        e = self.d.find(b"\0", a, a + 128)
        return self.d[a:e].decode("latin-1") if e > a else ""

    def kind(self, a):
        return T.get(self.u32(a), "?%08x" % self.u32(a))

    def node(self, a, depth=0):
        """the tree under node a as nested dicts: {kind, ...}; clips as {kind: AnimationOperation, clip}"""
        if a is None or depth > 40 or not (self.p <= a < self.p + self.size - 4):
            return None
        k = self.kind(a)
        u = self.u32
        if k == "CompoundOperation":
            n = u(a + 4)
            if n > 256:
                return {"kind": k, "bad": True}
            op = self.node(self.B + u(a + 8), depth + 1)
            kids = [self.node(self.B + u(a + 12 + 4 * i), depth + 1) for i in range(n)]
            return {"kind": k, "op": op, "kids": kids}
        if k == "SelectionOperator":
            n = u(a + 8)
            name = self.d[a + 24:a + 24 + n].split(b"\0")[0].decode("latin-1") if n < 128 else "?"
            return {"kind": k, "name": name}
        if k in ("SimpleOperand", "WeightedOperand", "MatrixBlendOperand"):
            r = {"kind": k, "op": self.node(self.B + u(a + 4), depth + 1)}
            if k == "WeightedOperand":
                # [eaanim101 2026-12-04] the weight is a u32 (5 / 10 / 20 / 30 / 40 / 45 / 50 / 60 / 75 / 80 / 90 in 1_11's
                # graphs, 0 = an equal pick): read as a float it came out 7e-45 .. 1.3e-43 and every RandomOperator was
                # taken as equal ([PROV] in C127 / C133). random_weights() below gives them per operand
                r["w"] = u(a + 8)
            elif k == "MatrixBlendOperand":
                r["xy"] = (self.f32(a + 8), self.f32(a + 12))
            return r
        if k == "AnimationOperation":
            return {"kind": k, "clip": u(a + 0x10), "flags": u(a + 0x14)}
        if k == "MessageOperation":
            return {"kind": k, "msg": self.d[a + 4:a + 16].split(b"\0")[0].decode("latin-1")}
        return {"kind": k}

    def entries(self, a):
        """an AnimationOperation's tagged entry list: [(frame, tag, value, extra)]"""
        n = struct.unpack_from("<H", self.d, a + 0x14)[0]
        if n > 64 or a + 0x16 + 12 * n > self.p + self.size:
            return []
        return [struct.unpack_from("<HHII", self.d, a + 0x16 + 12 * k) for k in range(n)]

    def core_poses(self):
        """{core pose number: name} read off the transition table: each transition's state is named
        '<from>_TO_<to>' and carries the two numbers (TRANSITION above)"""
        import zlib
        byh = {zlib.crc32(s["name"].encode("latin-1")) & 0xffffffff: s["name"] for s in self.states if s["name"]}
        out = {}
        for fr, to, h, _z in self.transitions:
            nm = byh.get(h, "")
            if "_TO_" in nm:
                a, b = nm.split("_TO_", 1)
                out.setdefault(fr, a)
                out.setdefault(to, b)
        return out

    def coverage(self):
        """(decoded bytes, chunk bytes): every byte a decoded structure accounts for - the chunk header, the state and
        transition tables and records, the state names, and every node reachable from a state tree with its decoded
        fields (an AnimationOperation entry counts only when its tag is decoded; a Lua selector / blend input counts
        its name and its compiled chunk, which tools/lua50.py disassembles). The rest (undecoded entry tags, padding,
        nodes no state reaches) is not decoded."""
        cov = bytearray(self.size)
        p, B, u, h = self.p, self.B, self.u32, self.h

        def mark(a, n):
            lo, hi = max(a - p, 0), min(a - p + n, self.size)
            for i in range(lo, hi):
                cov[i] = 1
        mark(p, h - p + 0x50)        # the chunk header (and a shared graph's path prefix)
        mark(h + 0x50, 4 * len(self.states) + 4 + 4 * len(self.transitions))
        for i in range(len(self.states)):
            a = B + u(h + 0x50 + 4 * i)
            mark(a, 16)
            st = self.states[i]
            if st["name"]:
                mark(B + u(a + 8), len(st["name"]) + 1)
        tp = h + 0x50 + 4 * len(self.states)
        for i in range(len(self.transitions)):
            mark(B + u(tp + 4 + 4 * i), 16)
        seen = set()
        DEC = (0xc811, 0xca00, 0xcaf0)

        def lua(f):
            """one Lua input: f = its 5 words (ptr name, name length, ptr Lua, Lua size, 0)"""
            mark(f, 20)
            na, nl, la, ls = u(f), u(f + 4), u(f + 8), u(f + 12)
            if nl < 128:
                mark(B + na, nl + 1)
            if ls < 0x4000:
                mark(B + la, ls)

        def visit(a, depth=0):
            if a is None or a in seen or depth > 40 or not (p <= a < p + self.size - 4):
                return
            seen.add(a)
            k = self.kind(a)
            if k == "CompoundOperation":
                n = u(a + 4)
                if n > 256:
                    return
                mark(a, 12 + 4 * n)
                visit(B + u(a + 8), depth + 1)
                for i in range(n):
                    visit(B + u(a + 12 + 4 * i), depth + 1)
            elif k in ("SimpleOperand", "WeightedOperand", "MatrixBlendOperand"):
                mark(a, {"SimpleOperand": 8, "WeightedOperand": 12, "MatrixBlendOperand": 16}[k])
                visit(B + u(a + 4), depth + 1)
            elif k in ("SequenceOperator", "RandomOperator"):
                mark(a, 4)
            elif k == "SelectionOperator":
                mark(a, 4)
                lua(a + 4)
            elif k in ("MatrixBlendOperator", "LinearBlendExOperator"):
                mark(a, 4)
                lua(a + 4)              # the two blend inputs, each a SelectionOperator-style Lua expression
                lua(a + 24)
            elif k == "AnimationOperation":
                mark(a, 0x16)
                for j, (fr, tag, val, ex) in enumerate(self.entries(a)):
                    if tag in DEC:
                        mark(a + 0x16 + 12 * j, 12)
            elif k == "MessageOperation":
                mark(a, 16)
        for st in self.states:
            visit(st["tree"])
        return sum(cov), self.size


def random_weights(n, out=None):
    """[eaanim101] every RandomOperator under a decoded node: [[(clips under the operand, u32 weight), ...], ...]
    in tree order (a weight 0 on every operand = an equal pick)"""
    out = [] if out is None else out
    if not n:
        return out
    if n.get("kind") == "CompoundOperation" and (n.get("op") or {}).get("kind") == "RandomOperator":
        out.append([(clips_of(k), (k or {}).get("w", 0)) for k in n.get("kids") or []])
    random_weights(n.get("op"), out)
    for c in n.get("kids", ()):
        random_weights(c, out)
    return out


def clips_of(n, out=None):
    """every clip hash under a decoded node, in tree order (repeats kept once)"""
    out = [] if out is None else out
    if not n:
        return out
    if n.get("kind") == "AnimationOperation":
        if n["clip"] not in out:
            out.append(n["clip"])
        return out
    for k in ("op",):
        clips_of(n.get(k), out)
    for c in n.get("kids", ()):
        clips_of(c, out)
    return out


def selectors_of(n, out=None):
    out = [] if out is None else out
    if not n:
        return out
    if n.get("kind") == "SelectionOperator":
        out.append(n["name"])
    clips_of  # noqa
    selectors_of(n.get("op"), out)
    for c in n.get("kids", ()):
        selectors_of(c, out)
    return out


def clip_sounds(stream):
    """[eagaps 2026-12-01] {clip hash: [(frame, Audio.ubr event crc), ...]} - the sound events the original plays from
    its animations. An AnimationOperation's tagged words are a list: +0x14 u16 n, then n entries of 12 bytes from +0x16
    (u16 arg, u16 tag, u32 value, u32): tag 0xcaf0 = play the sound event 'value' at frame 'arg' (30 fps, the clip's own
    frames). Entries with event 0 are empty slots. Proven on the M1's clip ping (M1.aso Fire, ref_xemu vprobe3) and on
    the guns' reload records (eaguns RELOADS); 1_11: the scene rigs (PolishingWeapon, TyingBootLaces, KickOpenGate,
    ExplainsPlan), the AI reloads (FixedFire / CoverPoint RELOAD), DeathFromAbove, HitReactions, Melee."""
    ao = next(k for k, v in T.items() if v == "AnimationOperation")
    out = {}
    for gid, g in graphs(stream).items():
        d, p = g.d, g.p
        for o in range(p, p + g.size - 0x18, 4):
            if struct.unpack_from("<I", d, o)[0] != ao:
                continue
            n = struct.unpack_from("<H", d, o + 0x14)[0]
            if n > 64 or o + 0x16 + 12 * n > p + g.size:
                continue
            clip = struct.unpack_from("<I", d, o + 0x10)[0]
            ev = []
            for k in range(n):
                fr, tag, val = struct.unpack_from("<HHI", d, o + 0x16 + 12 * k)
                if tag == 0xcaf0 and val and (fr, val) not in ev:
                    ev.append((fr, val))
            # a clip used by several operations (FixedFire 6d177064: f13 in one state, f11 in another) keeps the
            # first one's list: one MOHAA alias plays one event list
            if ev and clip not in out:
                out[clip] = sorted(ev)
    return out


def graphs(stream):
    """{graph id: Graph} for every state graph in a level stream"""
    return {cid: Graph(stream, p, s, cid) for p, cid, typ, s in eachar._chunks(stream) if typ == CHUNK_GRAPH}


def state_clips(stream):
    """{graph id: [(state id, state name, [clip hashes], [selector names])]}"""
    out = {}
    for gid, g in graphs(stream).items():
        rows = []
        for st in g.states:
            t = g.node(st["tree"])
            rows.append((st["id"], st["name"], clips_of(t), selectors_of(t)))
        out[gid] = rows
    return out


if __name__ == "__main__":
    import sys
    d = open(sys.argv[1], "rb").read()
    bank = eaanim.Bank(d)
    for gid, rows in sorted(state_clips(d).items()):
        print("graph %08x  states %d" % (gid, len(rows)))
        for sid, name, cl, sel in rows:
            print("  %5d %-48s %3d clips %s%s" % (sid, name or "-", len(cl), " ".join("%08x" % c for c in cl[:8]),
                                                 ("  sel " + ",".join(sel)) if sel else ""))


# [eaanim 2026-12-02] the cover point's hit and death reactions. CoverPoint.aso HIT_REACT / DEATH_REACT pick their
# operand with useCorrectCoverReaction(): its Lua (tools/lua50.py) compares NPCGetCorePose() with these twelve numbers
# in this order and returns operand 1..12 (any other pose: no return, the state plays nothing). The pose NAMES are the
# graph's own (Graph.core_poses: 101 crouch_hide, 111 / 112 / 113 crouch_peek_left / right / over, 131 / 132 / 133
# crouch_aim_left / right / over, 1 stand_hide, 11 / 12 stand_peek_left / right, 31 / 32 stand_aim_left / right).
# Inside each operand a second selector: playCorrectCoverBodyReact() = GetHitLocation() 1-3 -> operand 1, 4-13 -> 2,
# 14-21 -> 3, else 2; playCorrectCoverDeath() (stand_aim_left / right deaths) = GetRigHasFullVisibility('left') == 0 ->
# operand 1, else 2. DEATH_REACT_EXPLOSION: a RandomOperator over two clips (weights read 0.0: an equal pick [PROV]).
COVER_REACT_POSES = (101, 111, 112, 113, 131, 132, 133, 1, 11, 12, 31, 32)


def cover_reactions(stream):
    """{"hit": {pose name: (selector, [[clips of operand 1], [operand 2], ...])}, "death": {...}, "explosion": [clips]}
    from the level's cover graph (the one whose core poses include 101 and 1), or None"""
    for gid, g in graphs(stream).items():
        cp = g.core_poses()
        if 101 not in cp or 1 not in cp:
            continue
        out = {"hit": {}, "death": {}, "explosion": [], "graph": gid}
        for st in g.states:
            nm = st["name"]
            if nm == "DEATH_REACT_EXPLOSION":
                out["explosion"] = clips_of(g.node(st["tree"]))
                continue
            if nm not in ("HIT_REACT", "DEATH_REACT"):
                continue
            t = g.node(st["tree"])
            if not t or (t.get("op") or {}).get("name") != "useCorrectCoverReaction()":
                continue
            for i, kid in enumerate(t.get("kids") or []):
                if i >= len(COVER_REACT_POSES) or COVER_REACT_POSES[i] not in cp:
                    continue
                inner = (kid or {}).get("op") or {}
                sel = (inner.get("op") or {}).get("name", "")
                ops = [clips_of(k) for k in inner.get("kids") or []] if sel else [clips_of(kid)]
                out["hit" if nm == "HIT_REACT" else "death"][cp[COVER_REACT_POSES[i]]] = (sel, ops)
        return out
    return None
