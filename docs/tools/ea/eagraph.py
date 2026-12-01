#!/usr/bin/env python3
"""European Assault animation state graphs (FileTypeAnimationGraph, the .aso files), read from a level stream. Our own
code, stdlib only; runs on the PLAYER's PC inside the converter (read only: it decides which clips are written).

Decoded 2026-11-30 (animgaps agent) on the user's own Xbox USA disc, 1_11 level_a.str, 50 graphs / 248 KB. The record
type ids are eaanim.eahash("EALA::Character::<Class>"), the class names read from DEFAULT.XBE.

graph chunk  type 0x4f888d9c ('ASOb' at +0x28). Pointers are offsets from the chunk start + 0x20 (as the clip bank).
  +0x40 ptr to the transition list, +0x48 u32 nS, +0x4c u32 nT, +0x50 nS x ptr STATE; then u32 nT, nT x ptr
             TRANSITION (16 bytes each).
STATE        +0 u32 0, +4 ptr TREE (a CompoundOperation), +8 ptr name (zero-terminated, e.g. "AGONY_IDLE"; a
             one-shot state is often named after its clip, e.g. "agony_b_FROM_crouch_aim_a"), +12 u32 the name's length.
TRANSITION   +0 u32, +4 u32 from state id, +8 u32 to state id, +12 u32 (a hash) [PROV: field meanings by layout only]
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
  AnimationOperation    978a0042  +0x10 u32 clip name hash (the bank key), +0x14 u32 flags, +0x18.. tagged words
                                  (low u16 c811 / cb27 / cb32 / ca00, high u16 a value) [PROV: not decoded]
  MessageOperation      d372cdff  posts a message (hash) to the character [PROV]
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
        self.B = p + 0x20
        u = self.u32
        ns = u(p + 0x48)
        if ns > 4096:
            ns = 0
        self.states = []
        for i in range(ns):
            a = self.B + u(p + 0x50 + 4 * i)
            if not (p <= a < p + size - 16):
                continue
            tree, name, sid = u(a + 4), u(a + 8), u(a + 12)
            self.states.append({"id": sid, "name": self._str(self.B + name) if name else "",
                                "tree": self.B + tree if tree else None})
        tp = p + 0x50 + 4 * ns
        nt = u(tp)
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
                r["w"] = self.f32(a + 8)
            elif k == "MatrixBlendOperand":
                r["xy"] = (self.f32(a + 8), self.f32(a + 12))
            return r
        if k == "AnimationOperation":
            return {"kind": k, "clip": u(a + 0x10), "flags": u(a + 0x14)}
        if k == "MessageOperation":
            return {"kind": k, "msg": u(a + 4)}
        return {"kind": k}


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
