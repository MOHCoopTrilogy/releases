#!/usr/bin/env python3
"""Frontline (Xbox) audio extraction for the BYO converter. Our own code.

Decoding is done by vgmstream-cli built locally from source (ISC licence,
https://github.com/vgmstream/vgmstream, pilot built at commit
6802153425adde134e49394fc653455166d7d2f2). This module only cuts the
containers apart so vgmstream can read them, and reads the subtitle text.

.abk (Frontline Xbox, magic "AB\\x09\\0"): an EA AudioBank whose sample data is
  a standard little-endian "BNKl" bank (version 4/5) somewhere inside. vgmstream
  reads the BNKl directly. Each BNK entry's PT header carries an "SMUL" block:
    "SMUL" u32 size, u32 nlang(5), u32 a, u32 b, u32 off[nlang]  (EN offset = 0)
    then NUL-terminated strings: EN, ES, IT, FR, DE at those offsets.
  An empty EN string means the line is not subtitled in English (e.g. German
  speech in the English release).
main.mus: concatenated EA SCHl streams (SCHl..SCEl); each is cut into its own
  .asf so vgmstream decodes it (same recipe as the PS3 musx work, FEATURES.md).
"""
import os
import struct
import subprocess
import wave

LANGS = ("en", "es", "it", "fr", "de")


def bnk_entries(abk):
    """-> (bnk_bytes, [ {stream: 1-based vgmstream index, subs: {lang: text}} ])"""
    o = abk.find(b"BNKl")
    if o < 0:
        return None, []
    bnk = abk[o:]
    ver = bnk[4]
    n = struct.unpack_from("<H", bnk, 6)[0]
    table = 0x0C if ver == 2 else 0x14
    heads = []
    for i in range(n):
        eo = table + 4 * i
        rel = struct.unpack_from("<I", bnk, eo)[0]
        if rel:
            heads.append(eo + rel)
    out = []
    for k, h in enumerate(heads):
        nxt = heads[k + 1] if k + 1 < len(heads) else min(len(bnk), h + 0x800)
        lim = min(nxt, h + 0x800) if nxt > h else h + 0x800
        s = bnk.find(b"SMUL", h, lim)
        subs = {}
        if s >= 0:
            size, nl = struct.unpack_from("<II", bnk, s + 4)
            if 1 <= nl <= 8:
                offs = struct.unpack_from(f"<{nl}I", bnk, s + 12 + 8)
                base = s + 12 + 8 + 4 * nl
                for li, lo in enumerate(offs):
                    e = bnk.find(b"\0", base + lo, s + size)
                    if e < 0:
                        e = s + size
                    txt = bnk[base + lo:e].decode("latin-1").strip()
                    if li < len(LANGS) and txt:
                        subs[LANGS[li]] = txt
        out.append({"stream": k + 1, "subs": subs})
    return bnk, out


def split_schl(data):
    """Cut a concatenation of EA SCHl streams into separate stream byte strings."""
    out, p, start = [], 0, None
    while p + 8 <= len(data):
        tag = data[p:p + 4]
        size = struct.unpack_from("<I", data, p + 4)[0]
        if tag == b"SCHl":
            start = p
        if size < 8 or p + size > len(data):
            break
        p += size
        if tag == b"SCEl" and start is not None:
            out.append(data[start:p])
            start = None
            nxt = data.find(b"SCHl", p)      # streams are padded/aligned between each other
            if nxt < 0:
                break
            p = nxt
    return out


def music_map(mpf):
    """Frontline's per-level music map (<level>M.mpf, EA PathFinder 'xDFP' version 3) -> the order the level's
    music segments play in: {"order": [seg, ...], "loop": i, "alt": [[seg, ...], ...]} with 0-based segment
    numbers into the level's .mus (in stream order) and `loop` the index in `order` the walk returns to
    (None = it ends).  `alt` are the other sections (started by a game event, e.g. the mission's end).

    Layout (little endian): 'xDFP', u8 version (3) ... u16 node count at 0x12, u16 node offsets (in 4-byte units)
    from 0x24.  A node is 12 bytes - u16 sample (0 = a section's entry, 0xffff = end, else 1-based segment),
    u8 branch count at +5 - then 4 bytes per branch (u8 lo, u8 hi, u16 next node).  The walk takes a node's
    first branch that leads to a node."""
    if mpf[:4] != b"xDFP" or mpf[4] != 3:
        return None
    n = struct.unpack_from("<H", mpf, 0x12)[0]
    offs = [4 * o for o in struct.unpack_from(f"<{n}H", mpf, 0x24)]
    nodes = []
    for o in offs:
        if o + 12 > len(mpf):
            return None
        sample = struct.unpack_from("<H", mpf, o)[0]
        nb = mpf[o + 5]
        nxt = [struct.unpack_from("<H", mpf, o + 12 + 4 * k + 2)[0] for k in range(nb) if o + 16 + 4 * k <= len(mpf)]
        nodes.append((sample, [t for t in nxt if t < n]))
    walks = []
    for i, (sample, _) in enumerate(nodes):
        if sample != 0:
            continue
        order, seen, loop, cur = [], {}, None, i
        while True:
            sample, nxt = nodes[cur]
            if sample == 0xFFFF:
                break
            if cur in seen:
                loop = seen[cur]
                break
            if sample:
                seen[cur] = len(order)
                order.append(sample - 1)
            elif cur != i:
                break
            if not nxt:
                break
            cur = nxt[0]
        if order:
            walks.append((order, loop))
    if not walks:
        return None
    return {"order": walks[0][0], "loop": walks[0][1], "alt": [w[0] for w in walks[1:]]}


def music_graph(mpf):
    """[snd 2026-11-30] the whole music map as a graph, for a level whose branches are RANGED (1_3M.mpf: up to 52 walks
    the calm segments, above it any node jumps to the 5-segment combat loop and back through segment 12).
    Returns {"nodes": [(sample, [(lo, hi, next), ...]), ...], "entries": [node, ...]} or None: sample 0 = a section's
    entry, 0xFFFF = end, else the 1-based segment; branches (lo..hi inclusive, first match; next = node index, a value
    >= the node count = none) chosen by the PathFinder level 0..127 (PATHFINDERSETLEVEL, PathFinderTrigger.lst
    L0008). Entries in file order: the first is the level's music, the next ones the other sections (the end).
    [PROV: inclusive ranges and first-match are read from the table shape - node 1 has 0..0 / 1..127 - not traced]"""
    if mpf[:4] != b"xDFP" or mpf[4] != 3:
        return None
    n = struct.unpack_from("<H", mpf, 0x12)[0]
    offs = [4 * o for o in struct.unpack_from(f"<{n}H", mpf, 0x24)]
    nodes = []
    for o in offs:
        if o + 12 > len(mpf):
            return None
        sample = struct.unpack_from("<H", mpf, o)[0]
        nb = mpf[o + 5]
        br = [(mpf[o + 12 + 4 * k], mpf[o + 13 + 4 * k], struct.unpack_from("<H", mpf, o + 14 + 4 * k)[0])
              for k in range(nb) if o + 16 + 4 * k <= len(mpf)]
        nodes.append((sample, br))
    entries = [i for i, (sm, _) in enumerate(nodes) if sm == 0]
    return {"nodes": nodes, "entries": entries}


def vgm_decode(vgm, src, dst, stream=None, loop_body=True):
    """[decodeaudit r100, aems] loop_body: a loop-flagged sample comes out as exactly its loop (vgmstream -l 1 -f 0:
    played to the loop end once, no fade). vgmstream's default is 2 loops + a 10 s fade-out, which baked a dip to
    silence into every looped bank sample the converter takes (the tank's 2.03 s / 3.07 s engine loops came out
    14.05 / 16.13 s, the turret's 1.42 s loop, the fire loop): looped in MOHAA they faded out every cycle. A stream with
    no loop flag decodes as before. The music segments keep the old call (loop_body=False)"""
    args = [vgm, "-o", dst]
    if loop_body:
        args += ["-l", "1", "-f", "0"]
    if stream:
        args += ["-s", str(stream)]
    args.append(src)
    r = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return r.returncode == 0 and os.path.exists(dst)


def wav_mono(path):
    """[discbot 2026-11-16] the client refuses stereo WAVs for sound effects ("is a stereo wav file", "Couldn't load
    sound"), and the ambience beds are played as loopsounds: average the channels to one, 16-bit PCM kept"""
    import wave, array, io
    with wave.open(path, "rb") as w:
        ch, sw, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if ch == 1 or sw != 2:
        return open(path, "rb").read()
    a = array.array("h", raw)
    m = array.array("h", ((a[i] + a[i + 1]) // 2 for i in range(0, len(a) - 1, 2)))
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(m.tobytes())
    return out.getvalue()


def wav_seconds(path):
    with wave.open(path) as w:
        return w.getnframes() / float(w.getframerate())


# ---- [flfix2 round 17] ambience beds and positional loops ----------------------------------------------------
# Decoded 2026-11-13 on the user's disc (TRACE_ambience.md). <l>STRBNK.ABK is a header-only AudioBank whose sounds
# are streamed from <l>STRBNK.AST: a count-prefixed run of refs 0xC000|k, then one 12-byte entry per ref
# {u32 type, u32 intro offset, u32 loop offset} into the .AST (EA "streamed looped": an intro segment, then the
# loop body). AmbienceTrigger's argument n is ref 0xC000|n. Positional sounds go through the level's
# <l>propSnd.som ("SOMI"): table A {u16 sound set, u16 sub, u16 sound id, u16 index into table B}, table B
# 14 bytes {u8 first, u8 last, u16 bank code, u16 pitch lo, u16 pitch hi, u16 volume (32767 = 1), u16 flags, u16}.
# A record's link of category 11 names its sound set; PLAYSOUND(id) picks the set's row. Bank code low nibble =
# which run of 0x4000|slot refs in the bank's .ABK header (0-based); first..last index into that run. Evidence:
# the three code-0x72 rows (entries 7, 27, 30) land exactly on 11SCRBNK's three loop-flagged samples.

def _ref_runs(hdr, tag):
    """count-prefixed runs of u32 refs whose high nibble of 16 bits is `tag` (4 = BNK slot, 0xC = streamed)"""
    runs, i = [], 0
    while i + 8 <= len(hdr):
        c = struct.unpack_from("<I", hdr, i)[0]
        if 0 < c < 512 and i + 4 + 4 * c <= len(hdr):
            v = struct.unpack_from(f"<{c}I", hdr, i + 4)
            if all(x >> 12 == tag for x in v) and len(set(v)) == c:
                runs.append((i, [x & 0xFFF for x in v]))
                i += 4 + 4 * c
                continue
        i += 4
    return runs


def ast_loops(abk):
    """<l>STRBNK.ABK -> [(intro_offset, loop_offset)] per streamed sound, in ref order (bed n = entry n)"""
    runs = _ref_runs(abk, 0xC)
    if not runs:
        return []
    at, refs = runs[0]
    base = at + 4 + 4 * len(refs)
    out = []
    for k in range(len(refs)):
        _t, intro, loop = struct.unpack_from("<III", abk, base + 12 * k)
        out.append((intro, loop))
    return out


def schl_at(data, off):
    """the one SCHl..SCEl stream starting at `off`"""
    s = split_schl(data[off:])
    return s[0] if s else None


def som_sound(som, sound_set, sound_id, sub=None):
    """-> {first, last, code, volume (0..1), flags} of a sound set's PLAYSOUND id, or None.
    [anvil 2026-11-23] A set can hold several rows for one id, told apart by the second key word = the record's
    category-12 link (1_3 Alarm_ParentScript set 449 id 57: sub 786 -> an empty bank slot, sub 991 -> the alarm bell
    the emulator plays). sub=None keeps the first row (the converter's behaviour so far)."""
    if som[:4] != b"SOMI":
        return None
    na, nb, oa, ob = struct.unpack_from("<4I", som, 0x10)
    for i in range(na):
        key, _sub, sid, bi = struct.unpack_from("<4H", som, oa + 8 * i)
        if key == sound_set and sid == sound_id and bi < nb and (sub is None or _sub == sub):
            lo, hi, code, _p0, _p1, vol, fl, _z = struct.unpack_from("<BBHHHHHH", som, ob + 14 * bi)
            return {"first": lo, "last": hi, "code": code, "volume": vol / 32767.0, "flags": fl, "pitch": (_p0, _p1)}
    return None


def bank_stream(abk, code, entry):
    """bank code + entry (som_sound) -> 1-based vgmstream stream index into the .ABK's BNKl, or None"""
    o = abk.find(b"BNKl")
    if o < 0:
        return None
    runs = _ref_runs(abk[:o], 0x4)
    g = code & 0x0F
    if g >= len(runs) or entry >= len(runs[g][1]):
        return None
    slot = runs[g][1][entry]
    bnk = abk[o:]
    n = struct.unpack_from("<H", bnk, 6)[0]
    table = 0x0C if bnk[4] == 2 else 0x14
    live = [i for i in range(n) if struct.unpack_from("<I", bnk, table + 4 * i)[0]]
    return live.index(slot) + 1 if slot in live else None


# ---- [decodeaudit 2026-11-23] AEMS module graphs of an .ABK header (gap 5 barks, gap 11 vehicle bank) ----
# Header word [0x10] -> module descriptors, 0x1c bytes {u16 sub, u16 ?, u32 objects (root included), u32 EventSystem
# module index, u32 object offset, ...}, running up to the first object list. Object {u32 id, u8 type, u8 sub,
# u16 nout, u32 link}; link block = nout x (u32 ptr, u32 count) then the targets (port << 16 | node); objects follow
# the root (node 0) in link-chain order (each link block starts where the previous one ended). Same reading as
# codedecode tools/fl_aemsobj.py, which documents the node types.

def aems_modules(abk):
    H = abk[:abk.find(b"BNKl")]
    t = struct.unpack_from("<I", H, 0x10)[0]
    out, end = [], len(H)
    while t + 0x1C <= end:
        sub, _u, nobj, mi, oo = struct.unpack_from("<HHIII", H, t)
        if not (0 < nobj < 4096 and 0x40 <= oo < len(H)):
            break
        out.append({"sub": sub, "objects": nobj, "module": mi, "off": oo})
        end = min(end, oo)
        t += 0x1C
    return out


def _link_end(H, link, n):
    if n == 0:
        return link + 4
    pairs = struct.unpack_from("<%dI" % (2 * n), H, link)
    return link + 8 * n + 4 * sum(pairs[1::2])


def aems_graph(abk, module):
    """-> {node: {id, type, inl, out: [[(port, node)..] per output]}} of the module with EventSystem index `module`"""
    H = abk[:abk.find(b"BNKl")]
    md = [m for m in aems_modules(abk) if m["module"] == module]
    if not md:
        return {}
    root = md[0]["off"]
    _i, _t, _s, rn, rl = struct.unpack_from("<IBBHI", H, root)
    objs, nxt, o = [], _link_end(H, rl, rn), root + 12
    while o < len(H) - 12 and len(objs) < md[0]["objects"] - 1:
        oid, t, s, n, link = struct.unpack_from("<IBBHI", H, o)
        if (0x40 < oid < 0x10000 or oid == 0) and 0 < t < 0x40 and n < 64 and nxt <= link <= nxt + 8 \
                and link < len(H) and link % 4 == 0:
            objs.append((o, oid, t, s, n, link))
            nxt = _link_end(H, link, n)
            o += 12
        else:
            o += 4
    g = {}
    for k, (o, oid, t, s, n, link) in enumerate(objs):
        end = objs[k + 1][0] if k + 1 < len(objs) else o + 12
        inl = struct.unpack_from("<%di" % max(0, (end - o - 12) // 4), H, o + 12)
        pairs = struct.unpack_from("<%dI" % (2 * n), H, link) if n else ()
        outs, p = [], link + 8 * n
        for c in pairs[1::2]:
            outs.append([(x >> 16, x & 0xFFFF) for x in struct.unpack_from("<%dI" % c, H, p)])
            p += 4 * c
        g[k + 1] = {"id": oid, "type": (t, s), "inl": inl, "out": outs}
    return g


def aems_set_slots(abk, node):
    """BNK slots of a 04.0b sample-set node"""
    H = abk[:abk.find(b"BNKl")]
    p, c = struct.unpack_from("<II", H, node["inl"][0])
    return [x & 0xFFF for x in struct.unpack_from("<%dI" % c, H, p)]


def aems_table(abk, node):
    """a 1e.01 lookup node -> {index: value} over its whole input range lo..hi (n entries spread evenly over it:
    the 11VehBnk gates hold 128 entries for 0..255)"""
    H = abk[:abk.find(b"BNKl")]
    to, n, lo, hi, es = node["inl"][:5]
    vals = list(H[to:to + n]) if es == 1 else list(struct.unpack_from("<%dh" % n, H, to))
    span = hi - lo + 1
    if span == n or span > 4096:
        return {lo + i: v for i, v in enumerate(vals)}
    return {lo + x: vals[min(n - 1, x * n // span)] for x in range(span)}


def aems_set_params(abk, module):
    """[flanvil 2026-12-02, exact audit gap abk.aems] the pitch / volume a sample set node of an AEMS module plays at,
    read from its own graph instead of a hand value: port 0 = pitch (0x1000 = 1.0), port 2 = volume (32767 = 1.0).
    Node kinds read (as vehicle_params reads them): 08.01 a uniform random range (lo, hi), 14.00 a constant, 0d.0N a
    product of its inputs / 32767, 0b.0N a sum of its inputs, 09.0N the pause switch (input 1 while the game runs).
    01.00 = a sender's argument: 1.0 for volume (the sender's level), unknown for pitch -> the set keeps None; 1e.01 =
    a table over an argument (the distance -> volume tables: MOHAA's own min / max distance falloff stands for them,
    as the bark / impact aliases already do) -> neutral 1.0.
    -> {set node: {"slots": [BNK slots], "pitch": (lo, hi) or None, "vol": (lo, hi) or None,
                   "vol_arg": bool (a sender's argument scales it)}}"""
    g = aems_graph(abk, module)
    if not g:
        return {}
    feeds = {}
    for k, nd in g.items():
        for outs in nd["out"]:
            for port, dst in outs:
                feeds.setdefault((dst, port), []).append(k)

    def val(n, scale, depth=0, use_arg=False):
        """-> ((lo, hi), arg) or (None, arg); scale = the unit (4096 pitch, 32767 volume)"""
        if depth > 6:
            return None, False
        nd = g[n]
        t, inl = nd["type"], nd["inl"]
        ins = [feeds.get((n, p), []) for p in range(16)]
        if t == (8, 1):
            return ((inl[0], inl[1]) if len(inl) >= 2 else None), False
        if t[0] == 0x14:
            return ((inl[0], inl[0]) if inl else None), False
        if t == (1, 0):
            return ((scale, scale) if use_arg else None), True
        if t == (0x1E, 1):
            return (scale, scale), False
        if t[0] == 0x09:
            src = ins[1]
            return val(src[0], scale, depth + 1, use_arg) if src else (None, False)
        if t[0] in (0x0D, 0x0B):
            lo, hi, arg = (1.0, 1.0, False) if t[0] == 0x0D else (0.0, 0.0, False)
            for srcs in ins:
                for s in srcs:
                    r, a = val(s, scale, depth + 1, use_arg)
                    if r is None:
                        return None, arg or a
                    arg = arg or a
                    if t[0] == 0x0D:
                        lo, hi = lo * r[0] / scale, hi * r[1] / scale
                    else:
                        lo, hi = lo + r[0], hi + r[1]
            if t[0] == 0x0D:
                return (lo * scale, hi * scale), arg
            return (lo, hi), arg
        return None, False

    out = {}
    for k, nd in g.items():
        if nd["type"] != (4, 0x0B):
            continue
        p0, v2 = feeds.get((k, 0), []), feeds.get((k, 2), [])
        pr, _a = val(p0[0], 4096) if p0 else (None, False)
        vr, va = val(v2[0], 32767, use_arg=True) if v2 else (None, False)
        out[k] = {"slots": aems_set_slots(abk, nd),
                  "pitch": (pr[0] / 4096.0, pr[1] / 4096.0) if pr else None,
                  "vol": (max(0.0, vr[0] / 32767.0), max(0.0, vr[1] / 32767.0)) if vr else None,
                  "vol_arg": va}
    return out


def stream_params(abk, modules):
    """[flanvil] 1-based vgmstream stream -> the aems_set_params entry of the first set (modules in order) holding its
    BNK slot. A slot in two sets of one module with different parameters keeps the first (none on 1_1 / 1_3: the sets
    that share slots share their pitch / volume nodes)."""
    live = bnk_live_streams(abk)
    out = {}
    for m in modules:
        for _k, p in sorted(aems_set_params(abk, m).items()):
            for sl in p["slots"]:
                st = live.get(sl)
                if st and st not in out:
                    out[st] = p
    return out


def set_soundparms(p, vol_default=1.0, pitch_default=(1.0, 1.0)):
    """aems_set_params entry -> MOHAA 'volume volumeRandom pitch pitchRandom' (snd_dma_new.cpp: base + random() * mod,
    the AEMS 08.01 range is uniform lo..hi)"""
    vl, vh = (p or {}).get("vol") or (vol_default, vol_default)
    pl, ph = (p or {}).get("pitch") or pitch_default
    vl, vh = min(vl, vh), max(vl, vh)
    pl, ph = min(pl, ph), max(pl, ph)
    return "%.3f %.3f %.3f %.3f" % (vl, vh - vl, pl, ph - pl)


def foley_sets(abk, module=6, main_set=0x86A, gate=0x897, base=0x891, extra_set=0x1CBF, extra_table=0x1CCA,
               extra_select=0x1CCB, dist_table=0x881):
    """[flwire99 2026-12-03, exact audit gap abk.sample GunBnk] AEMS module 6 of <l>GunBnk = the soldiers' in-clip
    weapon-handling foley (sender: clip op c806 n -> {6, n + 0x65, az, dist * 3}; r100 senders FINDINGS module 6).
    Read from the bank's own graph, both levels share the node ids:
      main   set 0x86a, open for the events table 0x897 passes (1 = 101..150), index = event - const 0x891 (102) = n - 1
      extra  set 0x1cbf, index = the input of the 5-way select 0x1ccb that table 0x1cca[event] names (an 08.01 random
             range lo..hi or a 14.00 constant); both sets feed the 17.02 mixer, so a c806 n plays both picks
      falloff table 0x881 (128 entries over 0..32767, the input = metres x 256 x 3): its first entry is the level at the
             gun, its first 0 the distance the foley dies at
    -> {"sets": {n: [1-based vgmstream streams, live only]}, "vol0": gain at the gun 0..1, "max_m": metres to silence,
        "params": aems_set_params entry of the main set (pitch range)}"""
    g = aems_graph(abk, module)
    if not g:
        return {"sets": {}}
    byid = {nd["id"]: k for k, nd in g.items()}
    if any(x not in byid for x in (main_set, gate, base, extra_set, extra_table, extra_select)):
        return {"sets": {}}
    live = bnk_live_streams(abk)
    feeds = {}
    for k, nd in g.items():
        for outs in nd["out"]:
            for port, dst in outs:
                feeds.setdefault((dst, port), []).append(k)
    main = aems_set_slots(abk, g[byid[main_set]])
    extra = aems_set_slots(abk, g[byid[extra_set]])
    gt = aems_table(abk, g[byid[gate]])
    et = aems_table(abk, g[byid[extra_table]])
    off = g[byid[base]]["inl"][0]
    sel = byid[extra_select]

    def pick(port):
        """indices into the extra set that select input `port` gives"""
        for s in feeds.get((sel, port), []):
            nd = g[s]
            if nd["type"] == (8, 1) and len(nd["inl"]) >= 2:
                return list(range(nd["inl"][0], nd["inl"][1] + 1))
            if nd["type"][0] == 0x14 and nd["inl"]:
                return [nd["inl"][0]]
        return []

    sets = {}
    for ev in sorted(set(gt) | set(et)):
        n = ev - 0x65
        if n < 1:
            continue
        st = []
        if gt.get(ev) and 0 <= ev - off < len(main):
            st.append(live.get(main[ev - off]))
        st += [live.get(extra[i]) for i in pick(et.get(ev, -1)) if 0 <= i < len(extra)]
        st = [x for x in st if x]
        if st:
            sets[n] = st
    vol0, max_m = 1.0, None
    if dist_table in byid:
        to, cnt, lo, hi, es = g[byid[dist_table]]["inl"][:5]
        H = abk[:abk.find(b"BNKl")]
        vals = list(H[to:to + cnt]) if es == 1 else list(struct.unpack_from("<%dh" % cnt, H, to))
        vol0 = max(0.0, vals[0] / 32767.0) if vals else 1.0
        z = next((i for i, v in enumerate(vals) if v <= 0), None)
        if z is not None:
            max_m = z * (hi - lo + 1) / float(cnt) / (256.0 * 3)
    prm = aems_set_params(abk, module).get(byid[main_set])
    return {"sets": sets, "vol0": vol0, "max_m": max_m, "params": prm}


def bark_slots(abk, module=15, event_param=0x968, events=range(1, 11)):
    """[decodeaudit 2026-11-23, gap 5] the AI bark module of an 11LOAD bank (EventSystem module 15; sent by the soldier
    classes' voice behaviour 2, L0040: AEMSEVENT block {15, event, speaker type, GETSOUNDINFO(0,2), (1,2), 0}).
    Param 0x968 = the event (1..10) picks, per voice family, a sample index range inside the family's sample set:
    a 09.xx selector node whose input 0 is the event (directly or through a 1e.01 table) and whose inputs 1..n are
    08.01 random-range nodes (lo, hi); the selector feeds port 6 (sample index) of the set. The family order is the
    5-way switch on the speaker-type class (0x969 -> table [1,1,1,1,2,2,2,3,4,3,5,5,5]): family 0 = German speakers,
    family 1 = American. -> {family: {event: [BNK slots]}} (slots that are empty in the BNK are kept; the caller
    drops them)."""
    g = aems_graph(abk, module)
    if not g:
        return {}
    feeds = {}                                              # (node, port) -> [source node]
    for k, nd in g.items():
        for outs in nd["out"]:
            for port, dst in outs:
                feeds.setdefault((dst, port), []).append(k)
    sets = [k for k, nd in g.items() if nd["type"] == (4, 0x0B)]
    pnode = [k for k, nd in g.items() if nd["id"] == event_param and nd["type"] == (1, 0)]
    if not pnode:
        return {}
    pnode = pnode[0]
    # family order: the switch (type 0a.xx) whose outputs reach the sets' port 7
    sw = [k for k, nd in g.items() if nd["type"][0] == 0x0A]
    order = []
    if sw:
        for outs in g[sw[0]]["out"]:
            for port, dst in outs:
                if port == 7 and dst in sets:
                    order.append(dst)
    res = {}
    for fam, sk in enumerate(order):
        base = aems_set_slots(abk, g[sk])
        sel = [s for s in feeds.get((sk, 6), []) if g[s]["type"][0] == 0x09]
        if not sel:
            continue
        sel = sel[0]
        src0 = feeds.get((sel, 0), [])
        if pnode in src0:
            pick = {e: e for e in events}
        else:
            tabs = [s for s in src0 if g[s]["type"] == (0x1E, 1) and pnode in feeds.get((s, 0), [])]
            if not tabs:
                continue
            tb = aems_table(abk, g[tabs[0]])
            pick = {e: tb.get(e, 0) for e in events}
        ranges = {}
        for port in range(1, 16):
            rn = [s for s in feeds.get((sel, port), []) if g[s]["type"] == (8, 1)]
            if rn:
                lo, hi = g[rn[0]]["inl"][:2]
                ranges[port] = (lo, hi)
        fam_res = {}
        for e in events:
            r = ranges.get(pick[e])
            if r:
                fam_res[e] = [base[i] for i in range(r[0], r[1] + 1) if i < len(base)]
        res[fam] = fam_res
    return res


def step_sets(abk, module=4, surface_param=0x718, action_param=0x715, kit_set=0x1407, pitch_table=0x741,
              pitch_jitter=0x7D0):
    """[flsteps 2026-11-24] the player / AI movement module of a <l>MovBnk bank (EventSystem module 4; the step / land
    code 0x5dc90 and the AI's 0x80226 send {4, action 0x715, surface 0x718, source 0x71a}; codedecode
    fl_footsteps_notes.md). Surface (the material record's +4 word, 0 / none = 1) -> a 1e.01 table (0x13d6) -> a
    5-way 0a.xx switch whose output i gates port 7 of one surface sample set: class i+1. Every live slot of a surface
    set is a step variant (the action's 7-way selector 0x773 picks a random index 0..4 for the steps, actions 4..8, and
    the landing, action 9; the higher indices it picks for jump / hard land are empty in these sets). Port 0 (pitch,
    0x1000 = 1.0) of a set is either a fixed 08.01 random range (the metal set: 4000..4200) or the action table
    0x741 + the 08.01 jitter 0x7d0 (-500..500). The kit rattle set 0x1407 is gated on for actions 4..9, player only.
    -> {"surface": {surface: class}, "classes": {class: [BNK slots]}, "kit": [BNK slots],
        "pitch": {class: (fixed (lo, hi)) or None}, "action_pitch": {action: value} , "jitter": (lo, hi)} or {}"""
    g = aems_graph(abk, module)
    if not g:
        return {}
    feeds = {}
    for k, nd in g.items():
        for outs in nd["out"]:
            for port, dst in outs:
                feeds.setdefault((dst, port), []).append(k)
    pid = {nd["id"]: k for k, nd in g.items() if nd["type"] == (1, 0)}
    if surface_param not in pid:
        return {}
    tab = [k for k, nd in g.items() if nd["type"] == (0x1E, 1) and pid[surface_param] in feeds.get((k, 0), [])]
    if not tab:
        return {}
    sw = [k for k, nd in g.items() if nd["type"][0] == 0x0A and tab[0] in feeds.get((k, 0), [])]
    if not sw:
        return {}
    classes, pitch = {}, {}
    for i, outs in enumerate(g[sw[0]]["out"]):
        sets = [dst for port, dst in outs if port == 7 and g.get(dst, {}).get("type") == (4, 0x0B)]
        if not sets:
            continue
        classes[i + 1] = aems_set_slots(abk, g[sets[0]])
        src = [s for s in feeds.get((sets[0], 0), []) if g[s]["type"] == (8, 1)]
        pitch[i + 1] = tuple(g[src[0]]["inl"][:2]) if src else None
    by_id = {nd["id"]: nd for nd in g.values()}
    kit = aems_set_slots(abk, by_id[kit_set]) if by_id.get(kit_set, {}).get("type") == (4, 0x0B) else []
    ap = aems_table(abk, by_id[pitch_table]) if by_id.get(pitch_table, {}).get("type") == (0x1E, 1) else {}
    jit = tuple(by_id[pitch_jitter]["inl"][:2]) if by_id.get(pitch_jitter, {}).get("type") == (8, 1) else (0, 0)
    return {"surface": aems_table(abk, g[tab[0]]), "classes": classes, "kit": kit, "pitch": pitch,
            "action_pitch": ap, "jitter": jit}


def cdb_step_surfaces(cdb):
    """[flsteps] the per-level material table (<l>_C.cdb inside level.viv; header word 8 = count, word 13 = offset):
    12-byte records {u8 flags, u8 pad, s16 impact class, s16 footstep surface, u16 pad, u32 hash}
    -> {material index: footstep surface} (0 becomes 1, as 0x5dc9f does)"""
    if not cdb or len(cdb) < 0x38:
        return {}
    n, off = struct.unpack_from("<I", cdb, 32)[0], struct.unpack_from("<I", cdb, 52)[0]
    out = {}
    for i in range(n):
        if off + 12 * i + 12 > len(cdb):
            break
        b = struct.unpack_from("<h", cdb, off + 12 * i + 4)[0]
        out[i] = b if b > 0 else 1
    return out


# [sndwire100 2026-12-04, bug-12107] the AI clip's movement-sound op: the anim-op sender 0x80190 sends EventSystem
# module 4 the action op + arg - 0xca01 (0x801ff..0x80206; a sum >= 100 maps 100 -> 0x17, 101 -> 0x1b, others nothing)
def mov_action(op, arg):
    a = op + (arg if isinstance(arg, int) else 0) - 0xca01
    if a >= 100:
        return {100: 0x17, 101: 0x1b}.get(a)
    return a if a >= 0 else None


def mov_actions(abk, module=4, body=0x6ff, base=0x765, sel=0x772, gate=0x8b2, big=0x1c74, big_t=0x1c7f):
    """[sndwire100 2026-12-04, bug-12107; fltrace99/movbnk/actions.py] the samples a movement action plays OUTSIDE the
    surface step sets: the body set 0x6ff at index base[a] (+ the 08.01 random offset the selector 0x772 picks: output
    3 -> 0x78c, 4 -> 0x79c, 6 -> 0x7b3, 7 -> 0x7b5), gated by 0x8b2; the big action set 0x1c74 at index big_t[a].
    Only the live slots (an empty slot plays nothing on the disc). Actions with the same live slots share one key (the
    lowest action). -> {action: {"key": int, "set": "body" | "big" | "hand", "slots": [BNK slots]}}"""
    g = aems_graph(abk, module)
    by = {nd["id"]: nd for nd in g.values()}
    if any(by.get(i) is None for i in (body, base, sel, gate, big, big_t)):
        return {}
    live = bnk_live_streams(abk)
    bs, gs = aems_set_slots(abk, by[body]), aems_set_slots(abk, by[big])
    tb, ts, tg, tbig = (aems_table(abk, by[i]) for i in (base, sel, gate, big_t))
    hand = by.get(0x1c82) is not None and by.get(0x1c96) is not None
    hs = aems_set_slots(abk, by[0x1c82]) if hand else []
    th = aems_table(abk, by[0x1c96]) if hand else {}
    randn = {3: 0x78c, 4: 0x79c, 6: 0x7b3, 7: 0x7b5}
    out, keys = {}, {}
    for a in range(100):
        slots, kind = [], None
        if tg.get(a) and a in tb:
            lo = hi = 0
            if ts.get(a) in randn and by.get(randn[ts[a]]):
                lo, hi = by[randn[ts[a]]]["inl"][:2]
            slots = [bs[i] for i in range(tb[a] + lo, tb[a] + hi + 1) if 0 <= i < len(bs)]
            kind = "body"
        elif tbig.get(a):
            slots = [gs[tbig[a]]] if tbig[a] < len(gs) else []
            kind = "big"
        elif th.get(a):
            # [fl-pass 2026-12-14] the handling set 0x1c82: table 0x1c96[action] = an arm of 0x1c8d, each a random range of
            # the set's indices (3_1: the ammo men's clips 4190-4193, op 0xca29 arg 6 = action 46, arm 3, samples 37 / 38)
            arm = by.get(0x1c8d + th[a])
            if arm is not None and arm["type"] == (8, 1):
                slots = [hs[i] for i in range(arm["inl"][0], arm["inl"][1] + 1) if 0 <= i < len(hs)]
                kind = "hand"
        slots = [s for s in slots if s in live]
        if slots:
            k = keys.setdefault((kind, tuple(slots)), a)
            out[a] = {"key": k, "set": kind, "slots": slots}
    return out


def bnk_live_streams(abk):
    """BNK slot -> 1-based vgmstream stream index (live slots only)"""
    bnk = abk[abk.find(b"BNKl"):]
    n = struct.unpack_from("<H", bnk, 6)[0]
    table = 0x0C if bnk[4] == 2 else 0x14
    live = [i for i in range(n) if struct.unpack_from("<I", bnk, table + 4 * i)[0]]
    return {s: k + 1 for k, s in enumerate(live)}


def vehicle_loops(abk, vtype, module=16, speed_param=0x12E2, type_param=0x1CB9):
    """[decodeaudit 2026-11-23, gap 11] the engine loops of a vehicle bank (11VehBnk, EventSystem module 16). The
    vehicle classes send AEMSEVENT {16, GETSOUNDINFO(3,5), (1,5), (0,5), 32000, 0, type} while the engine runs
    (HierobjVehicle behaviour 1: start on event 209 state 1 = the path is taken, stop at state 2 = death);
    type = behaviour-1 m4: HierobjVehicle 2, GunVehicle 3, TankVehicle 1. Param 0x1cb9 (type) -> a 1e.01 table ->
    port 6 (sample index) of each set; param 0x12e2 (0..255, the running level the engine feeds) -> 1e.01 gate tables
    -> port 7 (on / off): the set on at level 0 and off at 255 is the idle loop (1_1: on 0..11), the one off at 0 and
    on at 255 the drive loop (on from 4). The two remaining sets are one-shots fired when the level crosses a band (gear changes); not taken.
    -> {"idle": slot, "drive": slot} (BNK slots; None where the type's slot is empty)"""
    g = aems_graph(abk, module)
    if not g:
        return {}
    feeds = {}
    for k, nd in g.items():
        for outs in nd["out"]:
            for port, dst in outs:
                feeds.setdefault((dst, port), []).append(k)
    pid = {nd["id"]: k for k, nd in g.items() if nd["type"] == (1, 0)}
    live = bnk_live_streams(abk)
    out = {}
    for sk, nd in g.items():
        if nd["type"] != (4, 0x0B):
            continue
        gate = [s for s in feeds.get((sk, 7), []) if g[s]["type"] == (0x1E, 1) and pid.get(speed_param) in feeds.get((s, 0), [])]
        tsel = [s for s in feeds.get((sk, 6), []) if g[s]["type"] == (0x1E, 1) and pid.get(type_param) in feeds.get((s, 0), [])]
        if not gate or not tsel:
            continue
        gt = aems_table(abk, g[gate[0]])
        idx = aems_table(abk, g[tsel[0]]).get(vtype)
        base = aems_set_slots(abk, nd)
        slot = base[idx] if idx is not None and idx < len(base) else None
        kind = "idle" if gt.get(0) and not gt.get(255) else ("drive" if gt.get(255) and not gt.get(0) else None)
        if kind:
            out[kind] = slot if slot in live else None
    return out


# ---- [decodeaudit r100, aems / senders] the AEMS lookup, the engine's running parameters, the in-clip sound map ----

def aems_lookup(abk, node, x):
    """a 1e.01 table node's output for input x, as the runtime computes it (handler 0xbba80):
    tbl[(clamp(x) - min) * n / (max - min + 1)]"""
    H = abk[:abk.find(b"BNKl")]
    to, n, lo, hi, es = node["inl"][:5]
    vals = list(H[to:to + n]) if es == 1 else list(struct.unpack_from("<%dh" % n, H, to))
    x = min(max(int(x), lo), hi)
    return vals[min(n - 1, (x - lo) * n // (hi - lo + 1))]


def vehicle_params(abk, vtype, level, dist_m, module=16, speed_param=0x12E2, dist_param=0x12E3, vol_param=0x12E5,
                   vol_arg=32000):
    """[decodeaudit r100, aems] what the engine loops of vehicle_loops play at, with the module's arguments frozen at
    begin (HierobjVehicle sends AEMSEVENT(1) once and never updates it: measured, bp_tank.log, level 8 at 49.1 m).
    -> {"idle"/"drive": {"on": bool, "pitch": rate (0x1000 = 1.0), "volume": linear}}
    pitch: port 0 of the set, through the pause switch (09.03, input 1) = a 1e.01 table on the running level or a
    14.00 constant (0 / unwired = paused).
    on: the set's port-7 gate table at that level. volume: vol_arg / 32767 x the distance table on 0x12e3 (distance
    x 256) / 32767; the 0x12f3 global gain is taken as 1.0 (GUESS, aems)"""
    g = aems_graph(abk, module)
    if not g:
        return {}
    feeds = {}
    for k, nd in g.items():
        for outs in nd["out"]:
            for port, dst in outs:
                feeds.setdefault((dst, port), []).append(k)
    pid = {nd["id"]: k for k, nd in g.items() if nd["type"] == (1, 0)}
    vol = vol_arg / 32767.0
    dtab = [k for k, nd in g.items() if nd["type"] == (0x1E, 1) and (pid.get(dist_param), 0) in
            [(s, 0) for s in feeds.get((k, 0), [])]]
    if dtab:
        vol *= aems_lookup(abk, g[dtab[0]], dist_m * 256) / 32767.0
    out = {}
    for sk, nd in g.items():
        if nd["type"] != (4, 0x0B):
            continue
        gate = [s for s in feeds.get((sk, 7), []) if g[s]["type"] == (0x1E, 1) and pid.get(speed_param) in feeds.get((s, 0), [])]
        if not gate:
            continue
        gt = aems_table(abk, g[gate[0]])
        kind = "idle" if gt.get(0) and not gt.get(255) else ("drive" if gt.get(255) and not gt.get(0) else None)
        if not kind:
            continue
        def pitch_of(n, depth=0):
            # 09.0N switch: the 1-based selector is 1 while the game runs (pause pokes it to 2 = pitch 0): input 1
            if depth > 4:
                return 0
            nt = g[n]["type"]
            if nt == (0x1E, 1) and pid.get(speed_param) in feeds.get((n, 0), []):
                return aems_lookup(abk, g[n], level)
            if nt[0] == 0x14:
                return g[n]["inl"][0] if g[n]["inl"] else 0
            if nt[0] == 0x09:
                src = feeds.get((n, 1), [])
                return pitch_of(src[0], depth + 1) if src else 0
            return 0
        src0 = feeds.get((sk, 0), [])
        p = pitch_of(src0[0]) if src0 else 0
        out[kind] = {"on": bool(aems_lookup(abk, g[gate[0]], level)), "pitch": p / 4096.0, "volume": vol}
    return out


def soma_rows(som):
    """[decodeaudit r100, senders] <l>animSnd.som ('SOMA'): the sounds the clips' c80f n opcode plays.
    Header u32 count at 0x10, u32 row offset at 0x14; rows 16 bytes {u16 id, u8 first, u8 last, u16 bank code, u16 pitch lo, u16 pitch hi, u16 volume,
    u16 distance scale (0x100 = 1.0; 0x80 = carries twice as far), u16 0}. Code: module 14 if & 0x80 else 7 (the script
    bank), low nibble = the bank's ref run, & 0x10 = positional. -> {id: row like som_sound}"""
    if som[:4] != b"SOMA":
        return {}
    n, o = struct.unpack_from("<II", som, 0x10)
    out = {}
    for k in range(n):
        if o + 16 * k + 16 > len(som):
            break
        sid, lo, hi, code, p0, p1, vol, fl, _z = struct.unpack_from("<HBBHHHHHH", som, o + 16 * k)
        out[sid] = {"first": lo, "last": hi, "code": code, "volume": vol / 32767.0, "flags": fl, "pitch": (p0, p1)}
    return out


def som_set_sound(som, sound_set, sound_id):
    """som_sound for a sound set no placed record links (a class's own set, e.g. 1_1 set 454 = the jeep gunner's
    PLAYSOUND 82 grunt)"""
    return som_sound(som, sound_set, sound_id)


def set_pitch_range(abk, module, set_id):
    """[flsnd 2026-12-05] the pitch input (port 0) of a 04.0b sample set: (lo, hi) of a 08.01 random range, (v, v) of a
    14.00 constant, None otherwise (a table / switch on a live parameter). 0x1000 = the sample's own rate"""
    g = aems_graph(abk, module)
    if not g:
        return None
    by_id = {nd["id"]: k for k, nd in g.items()}
    if set_id not in by_id:
        return None
    dst = by_id[set_id]
    for k, nd in g.items():
        for outs in nd["out"]:
            for port, d in outs:
                if d == dst and port == 0:
                    if nd["type"] == (8, 1) and len(nd["inl"]) >= 2:
                        return (nd["inl"][0], nd["inl"][1])
                    if nd["type"][0] == 0x14 and nd["inl"]:
                        return (nd["inl"][0], nd["inl"][0])
                    return None
    return None
