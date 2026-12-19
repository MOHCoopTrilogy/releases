#!/usr/bin/env python3
"""European Assault level data -> maps/coop_ea_<level>_data.scr, generated LOCALLY by the BYO converter from the
player's own disc (Frontline's flpack.py pattern). Our own code. Nothing it writes is shipped.

Reads: the level's strings.viv (objective text, by the keys ea_levels.json lists) and the level_a.str object
database (eadb.DB: placements by NAME, which ea_levels.json references). Positions are converted to BSP
units with the converter's transform X and moved to the nearest free standing spot on the collision (flgeom).

level vars written (single frame, no waits):
  level.ea_text[key]              disc string for a key (MO_PrimaryAdd ...)
  level.ea_pos[key]               named placement (start, railgun, tower, ...)
  level.ea_axis[i] / ea_axis_n    German spawn points      level.ea_ally[i] / ea_ally_n   Russian spawn points
  level.ea_start / ea_start_yaw   player start
"""
import math
import re

import eadb
import eavm
import eastrings

SPAWN_RX = re.compile(r"NPCSpawnPoint_", re.I)
ALLY_RX = re.compile(r"Allie|Ally|Partisan|Russ|Officer_Jumpinto", re.I)   # Russian side (EA names)


def scr_str(s):
    s = s.replace("\\", "/").replace('"', "'")
    s = "".join(c if 32 <= ord(c) < 127 else " " for c in s)
    return '"' + s + '"'


def level_strings(disc, level):
    """the level's own strings.viv over the game's shared one (DATA/SHARED/STRINGS.VIV: the nemesis and OSS dossier
    lines, 'Defeat %1!', 'Document Added to Inventory!' - dbfix 0.7.27); the level's own wins on a shared key"""
    import viv
    out = {}
    for d in ("DATA/SHARED/STRINGS.VIV", f"DATA/{level.split('_')[0]}/{level}/strings.viv"):
        try:
            data = disc.read(d)
        except Exception:
            continue
        out.update(_viv_strings(viv, data))
    return out


def _viv_strings(viv, data):
    out = {}
    for name, off, size in viv.parse_toc(data):
        blob = data[off:off + size]
        text = blob.decode("utf-16") if blob[:2] in (b"\xff\xfe", b"\xfe\xff") else blob.decode("latin-1")
        for m in eastrings.STR_RE.finditer(text):
            en = eastrings.EN_RE.search(m.group(2))
            out[m.group(1)] = re.sub(r"\s+", " ", en.group(1)).strip() if en else ""
    return out


def music(L, level, mspec, vgm, files, lines, log=print, events=()):
    """EA interactive music: SOUND/mus_ctrl.mpf (xDFP v5 path map) + mus_str.mus (EALayer3 segments). vgmstream
    (built with mpg123, LGPL) opens the pair when both share a base name; ea_levels.json picks the generic segments.
    [eapolish] events: the level's music-trigger events. Each one plays what the original's own event -> section
    table (eamusic.py, read from the .mpf) says: its intro samples in order (evN), the looping tail if the section
    loops (evN_loop), and whether the score then stops or goes back to the cue before (a stinger)."""
    import os
    import shutil
    import subprocess
    import tempfile
    import wave
    import eamusic
    d = f"DATA/{level.split('_')[0]}/{level}/SOUND/"
    tmp = tempfile.mkdtemp(prefix="eamus_")
    n = 0
    try:
        mpf = L.disc.read(d + mspec.get("mpf", "mus_ctrl.mpf"))
        with open(os.path.join(tmp, "m.mpf"), "wb") as f:
            f.write(mpf)
        with open(os.path.join(tmp, "m.mus"), "wb") as f:
            f.write(L.disc.read(d + mspec.get("mus", "mus_str.mus")))
        cache = {}

        def sample(idx):
            if idx not in cache:
                out = os.path.join(tmp, f"s{idx}.wav")
                r = subprocess.run([vgm, "-s", str(idx), "-o", out, os.path.join(tmp, "m.mpf")],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   creationflags=(0x08000000 | 0x00000040) if os.name == "nt" else 0)
                cache[idx] = out if r.returncode == 0 and os.path.exists(out) else None
            return cache[idx]

        def write(name, idxs):
            """the samples back to back as one wav (they are cut from one score: same rate and channels)"""
            parts = [sample(i) for i in idxs]
            if not parts or None in parts:
                log("eapack: music segment failed", name, idxs)
                return None
            out = os.path.join(tmp, f"{name}.wav")
            frames, prm = [], None
            for pth in parts:
                with wave.open(pth, "rb") as w:
                    prm = prm or w.getparams()
                    frames.append(w.readframes(w.getnframes()))
            with wave.open(out, "wb") as w:
                w.setparams(prm)
                for fr in frames:
                    w.writeframes(fr)
            rel = f"sound/music/ea_{level}_{name}.wav"
            with open(out, "rb") as f:
                files[rel] = f.read()
            lines.append(f'\tlevel.ea_music["{name}"] = "{rel}"')
            secs = sum(len(fr) for fr in frames) / float(prm.framerate * prm.nchannels * prm.sampwidth)
            lines.append(f'\tlevel.ea_music_len["{name}"] = {secs:.1f}')
            return rel

        for name, idx in sorted(mspec["segments"].items()):
            if write(name, [idx]):
                n += 1
        try:
            tab = eamusic.table(mpf)
        except Exception as e:      # an unknown map layout: the generic segments still play
            log("eapack: music table not read", e)
            tab = {}
        # [sndround6] events the game code sends itself (no level trigger): each one's PLAY actions (0x04, 0x03, node) are
        # the variants its random pick chooses from (1_11 ev 5 = shell shock, DEFAULT.XBE 0x129000 from the blast
        # callback 0x182e86 / 0x182e92: nodes 0 / 3 / 6 -> samples 1 / 2 / 3, ~10 s each) -> evN_1..k, level.ea_music_nv
        nats = [int(x) for x in mspec.get("native_events", [])]
        if nats:
            try:
                _nodes, _evs = eamusic.parse(mpf)
            except Exception as e:
                log("eapack: native music events not read", e)
                _nodes, _evs = [], []
            for e in nats:
                if e >= len(_evs):
                    continue
                cand = []
                for a in _evs[e]["acts"]:
                    if a[0] == 0x04 and a[1] == 0x03 and a[2] < len(_nodes) and _nodes[a[2]]["sample"] == 0 and a[2] not in cand:
                        cand.append(a[2])
                k = 0
                for nd in cand:
                    intro, loop, _f = eamusic.section(_nodes, nd)
                    if (intro or loop) and write("ev%d_%d" % (e, k + 1), intro or loop):
                        k += 1
                        n += 1
                lines.append(f'\tlevel.ea_music_nv[{e}] = {k}')
                log("eapack: native music event", e, "variants", k, "nodes", cand)
        for e in sorted(set(events)):
            t = tab.get(e)
            if not t:
                log("eapack: music event without a section", e)
                continue
            name = "ev%d" % e
            head = t["intro"] or t["loop"]
            if write(name, head):
                n += 1
            if t["intro"] and t["loop"] and write(name + "_loop", t["loop"]):
                n += 1
            lines.append(f'\tlevel.ea_music_cue["{name}"] = 1')
            if t["loop"]:
                lines.append(f'\tlevel.ea_music_loops["{name}"] = 1')
            if t["after"] == "return":
                lines.append(f'\tlevel.ea_music_stinger["{name}"] = 1')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return n


def voices(L, level, text, vgm, files, lines, log=print, extra=()):
    """[eapolish] the original's scripted voice lines (eavoice.py: UBER event -> str.ast stream), decoded on this PC
    to sound/ea/<level>/<n>.wav with a dialog alias each; level.ea_voice[cue] / ea_voice_len[cue]"""
    import os
    import shutil
    import subprocess
    import tempfile
    import wave
    import eavoice
    d = f"DATA/{level.split('_')[0]}/{level}/SOUND/"
    try:
        ubr = L.disc.read(d + "Audio.ubr")
        ast = L.disc.read(d + "str.ast")
    except Exception as e:      # a disc without them: subtitles only
        log("eapack: no voice data", e)
        return 0
    got = eavoice.lines(ubr, ast, [k for k in text if re.match(r"^\d", k)] + list(extra))
    # [sndround6] each line's own UBER mix: Volume Min / Max (0..100; 1_11 speech: 85 or 100, a few 90 / 95) and Pitch
    # Min / Max (0x1000 = 1.0) of the event's str.ast record -> the alias soundparms (was a flat 1.0 / 1.0)
    import zlib
    try:
        import eadiscsfx
        _uev = eadiscsfx.ubr_events(ubr)
    except Exception as e:
        log("eapack: voice mix not read", e)
        _uev = {}

    def _mix(key):
        ev = int(key[1:], 16) if key.startswith("#") else zlib.crc32(key.encode()) & 0xffffffff
        rs = [r for r in _uev.get(ev, []) if r.get("bank") == 0x80000000]
        if not rs:
            return "1.0 0.0 1.0 0.0"
        r = rs[0]
        v0, v1 = r["vmin"] / 100.0, r["vmax"] / 100.0
        p0, p1 = (r["pmin"] or 4096) / 4096.0, (r["pmax"] or 4096) / 4096.0
        return "%.2f %.2f %.3f %.3f" % (v0, max(0.0, v1 - v0), p0, max(0.0, p1 - p0))
    # [sndround8c] an event with two str.ast records in one layer is the engine's random pick between two TAKES of the
    # line (1_11: the woman's three scene lines str 174/175, 154/155, 186/187 and SoundDialogueTrigger04's 59/60 - each a
    # second recording of the same words): every take is converted, the alias's 2nd take is '<alias>#2' (the engine's
    # prefix pool picks one per play, as the original's 0x1b1840 does). EA_VOICE_TAKES=0 = the one take as before
    _mem = eavoice.ast_members(ast)
    _takes = os.environ.get("EA_VOICE_TAKES", "1") != "0"

    def _other_takes(key, schl):
        if not _takes:
            return []
        ev = int(key[1:], 16) if key.startswith("#") else zlib.crc32(key.encode()) & 0xffffffff
        rs = [r for r in _uev.get(ev, []) if r.get("bank") == 0x80000000]
        if len({r.get("layer") for r in rs}) > 1:
            return []
        out = []
        for ix in sorted({r["idx"] for r in rs}):
            if ix < len(_mem):
                off_, sz_, _n = _mem[ix]
                b_ = ast[off_:off_ + sz_]
                if sz_ > 0 and b_[:4] == b"SCHl" and b_ != schl and b_ not in out:
                    out.append(b_)
        return out
    tmp = tempfile.mkdtemp(prefix="eavoice_")
    ali, n = [], 0
    try:
        for i, (key, schl) in enumerate(sorted(got.items()), 1):
            secs = 0.0
            alias = f"ea{level.replace('_', '')}_v{i:03d}"
            for t, sb in enumerate([schl] + _other_takes(key, schl), 1):
                src = os.path.join(tmp, "v.hab")
                dst = os.path.join(tmp, "v.wav")
                with open(src, "wb") as f:
                    f.write(sb)
                r = subprocess.run([vgm, "-o", dst, src], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   creationflags=(0x08000000 | 0x00000040) if os.name == "nt" else 0)
                if r.returncode != 0 or not os.path.exists(dst):
                    if t == 1:
                        break
                    continue
                rel = f"sound/ea/{level}/v{i:03d}.wav" if t == 1 else f"sound/ea/{level}/v{i:03d}_{t}.wav"
                with open(dst, "rb") as f:
                    files[rel] = f.read()
                with wave.open(dst) as w:
                    secs = max(secs, w.getnframes() / float(w.getframerate()))
                os.remove(dst)
                an = alias if t == 1 else f"{alias}#{t}"
                ali.append(f'aliascache {an} {rel} soundparms {_mix(key)} 800 6000 dialog streamed maps "coop_ea"')
                if t > 1:
                    log("eapack: voice", key, "take", t, "->", rel)
            if not secs:
                continue
            lines.append(f"\tlevel.ea_voice[{scr_str(key)}] = \"{alias}\"")
            # the longest take: a scene's wait and the subtitle never cut either take short
            lines.append(f"\tlevel.ea_voice_len[{scr_str(key)}] = {secs:.2f}")
            n += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    files[f"ubersound/ea_{level}_voice.scr"] = ("// GENERATED on this PC by the European Assault converter\n" +
                                                 "\n".join(ali) + "\n").encode()
    return n


def ambience(L, level, db, X, vgm, files, lines, log=print):
    """[dbfix 0.7.6] the level's own ambience loops. An AmbienceTrigger record names a sound event (string field 33:
    Amb_Start, Amb_Battle_Village, Amb_Cemetery ...) and carries a trigger volume; SOUND/Audio.ubr maps the event
    (id = CRC32 of its name, record type 0xf645799c - speech is 0xfd0fb324) to its stream in SOUND/str.ast. Each
    distinct stream is decoded once on this PC (mono, half rate: a loaded loop) to sound/ea/<level>/amb<n>.wav;
    level.ea_am_* lists the zones. The map script plays the loop of the zone a player entered last."""
    import array
    import os
    import shutil
    import struct
    import subprocess
    import tempfile
    import wave
    import zlib
    import eavm
    import eavoice
    recs = [r for r in db.of("AmbienceTrigger") if r.pos != (0.0, 0.0, 0.0) and r.s(33)]
    if not recs:
        return 0
    d = f"DATA/{level.split('_')[0]}/{level}/SOUND/"
    try:
        ubr = L.disc.read(d + "Audio.ubr")
        ast = L.disc.read(d + "str.ast")
    except Exception as e:
        log("eapack: no ambience data", e)
        return 0
    idx = {}
    mark = struct.pack("<I", 0xF645799C)
    o = ubr.find(mark)
    while o >= 0:
        if o >= 12:
            i, flag, ev = struct.unpack_from("<III", ubr, o - 12)
            if flag == 0x80000000 and ev == struct.unpack_from("<I", ubr, o + 4)[0] and i < 100000:
                idx[ev] = i
        o = ubr.find(mark, o + 4)
    ents = eavoice.ast_members(ast)
    tmp = tempfile.mkdtemp(prefix="eaamb_")
    alias_of, ali, n = {}, [], 0
    try:
        for ev_name in sorted(set(r.s(33) for r in recs)):
            i = idx.get(zlib.crc32(ev_name.encode()) & 0xffffffff)
            if i is None or i >= len(ents):
                log("eapack: ambience event without a stream", ev_name)
                continue
            off, sz, _nm = ents[i]
            if ast[off:off + 4] != b"SCHl":
                continue
            # [easpeech 2026-12-02, decode gap 1] every ambience bed is packed as two members <hash>_0 / <hash>_1 (the
            # event's record names _0 only). Three of the level's four beds carry _1 as a byte-identical copy of _0;
            # Amb_Cemetery's _1 is a second take (57.6 s vs 44.9 s). The loop is _0 then that second take, so both
            # reach the game (FIDELITY C111: the original's take order is not traced). EA_AMB_TAKE2=0 = _0 only
            takes_ = [(off, sz)]
            if (os.environ.get("EA_AMB_TAKE2", "1") != "0" and i + 1 < len(ents) and _nm.endswith("_0.hab")
                    and ents[i + 1][2] == _nm[:-6] + "_1.hab"):
                o2, s2, _n2 = ents[i + 1]
                if s2 > 0 and ast[o2:o2 + 4] == b"SCHl" and ast[o2:o2 + s2] != ast[off:off + sz]:
                    takes_.append((o2, s2))
                    log("eapack: ambience", ev_name, "second take", _n2, s2, "bytes")
            pcm, ch, rate = None, None, None
            for (o_t, s_t) in takes_:
                src, dst = os.path.join(tmp, "a.hab"), os.path.join(tmp, "a.wav")
                with open(src, "wb") as f:
                    f.write(ast[o_t:o_t + s_t])
                r_ = subprocess.run([vgm, "-o", dst, src], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    creationflags=(0x08000000 | 0x00000040) if os.name == "nt" else 0)
                if r_.returncode != 0 or not os.path.exists(dst):
                    log("eapack: ambience stream not decoded", ev_name)
                    break
                with wave.open(dst, "rb") as w:
                    ch_t, rate_t, sw = w.getnchannels(), w.getframerate(), w.getsampwidth()
                    pcm_t = array.array("h", w.readframes(w.getnframes())) if sw == 2 else None
                os.remove(dst)
                if pcm_t is None or (pcm is not None and (ch_t, rate_t) != (ch, rate)):
                    log("eapack: ambience take skipped (format)", ev_name, ch_t, rate_t)
                    break
                if pcm is None:
                    pcm, ch, rate = pcm_t, ch_t, rate_t
                else:
                    pcm.extend(pcm_t)
            if pcm is None:
                continue
            dst = os.path.join(tmp, "a.wav")
            # mono, half rate (mean of the 2 * channels samples of each frame pair): a small loaded loop
            step = 2 * ch
            out = array.array("h", (sum(pcm[k:k + step]) // step for k in range(0, len(pcm) - step + 1, step)))
            n += 1
            rel = f"sound/ea/{level}/amb{n}.wav"
            with wave.open(dst, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate // 2)
                w.writeframes(out.tobytes())
            with open(dst, "rb") as f:
                files[rel] = f.read()
            os.remove(dst)
            alias = f"ea{level.replace('_', '')}_amb{n}"
            alias_of[ev_name] = alias
            ali.append(f'aliascache {alias} {rel} soundparms 1.0 0.0 1.0 0.0 160 1600 auto loaded maps "coop_ea"')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    k = 0
    for r in recs:
        a = alias_of.get(r.s(33))
        if not a:
            continue
        k += 1
        q = X(r.pos)
        kind, rad, hx, hy, hz = eavm.shape(r, X)
        lines.append(f'\tlevel.ea_am_name[{k}] = "{r.name}"')
        lines.append(f'\tlevel.ea_am_alias[{k}] = "{a}"')
        lines.append(f"\tlevel.ea_am_pos[{k}] = ( {q[0]:.0f} {q[1]:.0f} {q[2]:.0f} )")
        lines.append(f"\tlevel.ea_am_yaw[{k}] = {r.yaw:.0f}")
        lines.append(f"\tlevel.ea_am_shape[{k}] = {kind}")
        lines.append(f"\tlevel.ea_am_r[{k}] = {rad:.0f}")
        lines.append(f"\tlevel.ea_am_hx[{k}] = {hx:.0f}")
        lines.append(f"\tlevel.ea_am_hy[{k}] = {hy:.0f}")
    lines.append(f"\tlevel.ea_am_n = {k}")
    files[f"ubersound/ea_{level}_amb.scr"] = ("// GENERATED on this PC by the European Assault converter\n" +
                                               "\n".join(ali) + "\n").encode()
    return n


def _wav_mono(path):
    """the wav at path as bytes, its channels averaged to one when it has more (16-bit PCM; other widths as they are)"""
    import array
    import io
    import wave
    with wave.open(path, "rb") as w:
        ch, sw, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if ch == 1 or sw != 2:
        with open(path, "rb") as f:
            return f.read()
    a = array.array("h", raw)
    m = array.array("h", (sum(a[i:i + ch]) // ch for i in range(0, len(a) - ch + 1, ch)))
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(m.tobytes())
    return out.getvalue()


def _sd_delay_ms(dmin, dmax):
    """[standins r8 sound] an Audio.ubr layer's Delay (mid of Min / Max) in ms, by the fit eaguns uses for the probed guns'
    layer Delay field (vprobe3, bug-11367): 0 -> 0 ms, d -> 85 + 11 d ms. NOT measured on a blast: an xemu capture of the
    1_11 railgun blast (9356e118) caught the blast onset but its layers could not be told apart (EA FIDELITY C94)"""
    d = (dmin + dmax) / 2.0
    return 0.0 if d <= 0 else 85.0 + 11.0 * d


def _sd_premix(layers, decode, log=print):
    """[standins r8 sound] a LAYERED sound event (Audio.ubr records with more than one layer number; every layer plays)
    pre-mixed into mono 16-bit wavs, as eaguns bakes layered gun shots (MOHAA has no delayed multi-sample alias).
    layers: {layer: [record dicts: bank, idx, vmin, pmin, pmax, dmin, dmax, prob]} (several records in one layer = the
    engine's random pick: variant k takes the layer's record k mod n, so every sample is heard in some variant).
    Each layer: its sample at its Volume Min / 100, resampled for its mid pitch (Pitch Min..Max / 4096), placed at its
    delay (_sd_delay_ms, earliest layer at 0). A layer below 50 % play chance is left out. Loudness [standins r8b]: the mix
    is never quieter in its first second than the single sample this event played before the pre-mix (its lowest layer's
    record at that layer's volume) and never louder than the unscaled layer sum; a mix raised so goes through _sd_limit
    (soft-knee look-ahead gain reduction to 0.977 FS, no clipping); one loud enough scaled to 0.977 FS stays scaled. decode(bank, idx) -> (float array (n, ch), rate) or None.
    Returns [(wav bytes, make-up gain before the limiter)] or [] when a sample is missing."""
    import io
    import wave
    import numpy as np
    import eaguns
    keep = {k: v for k, v in layers.items() if v and v[0].get("prob", 100) >= 50}
    nvar = max(len(v) for v in keep.values()) if keep else 0
    out = []
    for k in range(nvar):
        parts = []
        for ln in sorted(keep):
            r = keep[ln][k % len(keep[ln])]
            got = decode(r["bank"], r["idx"])
            if got is None:
                return []
            parts.append((got[0], got[1], _sd_delay_ms(r["dmin"], r["dmax"]), r["vmin"] / 100.0,
                          (r["pmin"] + r["pmax"]) / 8192.0 if 1024 <= min(r["pmin"], r["pmax"]) else 1.0))
        m0 = min(p[2] for p in parts)
        parts = [(a, sr, ms - m0, v, p) for a, sr, ms, v, p in parts]
        ref = parts[0][0].mean(1)[:parts[0][1]] * parts[0][3]     # the old single sample (lowest layer), first second
        ref = float(np.sqrt((ref * ref).mean())) if len(ref) else 0.0
        parts.sort(key=lambda p: -p[1])        # the mix runs at the highest sample rate of its layers (bake: parts[0])
        a, sr = eaguns.bake(parts)
        a = a.mean(1)
        pk = float(np.abs(a).max()) or 1.0
        g = min(1.0, 32000.0 / pk)
        rms = lambda x: float(np.sqrt((x[:sr] * x[:sr]).mean())) or 1e-9
        head = a[:sr + sr // 10]               # the first second (+ the limiter's reach) is all the search measures
        if g < 1.0 and rms(a * g) < ref:
            lo, hi = g, 1.0                    # the make-up gain whose limited first second meets the old sample's RMS
            if rms(_sd_limit(head * hi, sr)) <= ref:
                lo = hi
            for _i in range(24):
                if hi - lo < 1e-4:
                    break
                mid = (lo + hi) / 2.0
                lo, hi = (mid, hi) if rms(_sd_limit(head * mid, sr)) < ref else (lo, mid)
            g = lo
            a = _sd_limit(a * g, sr)
        else:
            a = a * g                          # loud enough scaled: as before (no limiter)
        b = io.BytesIO()
        with wave.open(b, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(np.clip(np.round(a), -32768, 32767).astype("<i2").tobytes())
        out.append((b.getvalue(), g))
    return out


def _sd_limit(a, sr, ceil=32000.0, knee_db=3.0, look_ms=8.0, hold_ms=40.0):
    """[standins r8b] a peak limiter for a pre-mixed blast (offline, so the look-ahead costs no latency): the gain each
    sample needs to stay under `ceil` (soft knee `knee_db`, infinite ratio above it) is held at its minimum from `look_ms`
    before a peak to `hold_ms` after it, then smoothed by a `look_ms` moving average - the gain is already down when the
    peak arrives and ramps back over look_ms after the hold. Leaves `a` untouched when no sample enters the knee."""
    import numpy as np
    x = np.abs(a)
    if not len(x) or float(x.max()) <= ceil * 10 ** (-knee_db / 40.0):
        return a
    over = 20.0 * np.log10(np.maximum(x, 1e-9) / ceil)
    h = knee_db / 2.0
    gr = np.where(over <= -h, 0.0, np.where(over >= h, -over, -((over + h) ** 2) / (2.0 * knee_db)))
    need = 10.0 ** (gr / 20.0)
    la, ho = max(1, int(sr * look_ms / 1000.0)), max(1, int(sr * hold_ms / 1000.0))
    n = len(need)
    pad = np.concatenate([np.ones(ho), need, np.ones(la)])
    span, cur = 1, pad.copy()                   # min over [i - ho, i + la] (sliding minimum by doubling spans)
    total = ho + la + 1
    while span * 2 <= total:
        cur = np.minimum(cur[:-span], cur[span:])
        span *= 2
    g = np.minimum(cur[:n], cur[total - span:total - span + n])
    c = np.concatenate([[0.0], np.cumsum(np.concatenate([np.full(la - 1, g[0]), g]))])    # g[0] holds the first la samples
    g = (c[la:] - c[:-la])[:n] / la             # causal moving average over la samples (each one's window holds the peak)
    y = a * g
    m = float(np.abs(y).max())
    return y * (ceil / m) if m > ceil else y    # the knee lets a peak sit up to knee/2 over: the last bit is a static trim


def sounddefs(L, level, db, vgm, files, lines, log=print, extra=()):
    """[0.7.32] the disc's own samples of the level's SoundDefTriggers (fire loops, barbed wire, the plunger; the PA
    points are voices()). SOUND/Audio.ubr holds per sound definition 12-word records
        u32 INDEX, u32 BANK, u32 hash, u32 class, u32 hash, u32 0xff..0200, u32 packed, u32, u32, u32 c, u32, u32
    BANK says where INDEX points: 0x80000000 = str.ast (the speech / stream archive), 0x40000000 = scr.abk, 1 / 2 /
    4 / 8 = L1 / L2 / L3 / L4.abk (decoded 2026-11-15 from the index ranges: the largest index of each bank kind fits
    that bank's stream count; scr.abk sample 152 is the one looping sample there, the fires). Volume, pitch (with their
    random ranges), loop and falloff from the record's own named fields (0.7.33, see below). Each distinct sample is decoded once (vgmstream
    subsong INDEX + 1) to sound/ea/<level>/sd_<hash>.wav; level.ea_sd_alias["<hash>"] names its alias."""
    import os
    import shutil
    import struct
    import subprocess
    import tempfile
    import eavm
    hashes = sorted(set("%08x" % r.u(30) for r in db.of("SoundDefTrigger")
                        if ("GERMANPA" not in r.name.upper() or (len(r.w) > 30 and r.u(30) in eavm.PA_SD))
                        and len(r.w) > 30 and r.u(30))
                    # [0.7.52, gap 3] the effects packages' own PlaySound steps (word 16 = the owning package's name,
                    # word 20 = the sound definition)
                    | set("%08x" % r.u(20) for r in db.of("Action_PlaySound")
                          if (r.s(16) or "").lower().replace("ru1s_", "rus1_") in
                          {(a.s(16) or "").replace("\\", "/").split("/")[-1].rsplit(".", 1)[0].lower().replace("ru1s_", "rus1_")
                           for a in db.of("Action_CreateParticle")} and len(r.w) > 20 and r.u(20))
                    # [standins round 6] the demolition charges' own plant / tick / blast sounds (eavm level.ea_lo_snd)
                    | set("%08x" % r.u(k) for r in db.of("DemoCharge") for k in (40, 41, 42)
                          if len(r.w) > 42 and r.u(k))
                    # [sndround8c] the gags' PlaySound steps that name a sound event, not a speech cue (eavm ga_snd)
                    | set(extra))
    if not hashes:
        return 0
    d = f"DATA/{level.split('_')[0]}/{level}/SOUND/"
    try:
        ubr = L.disc.read(d + "Audio.ubr")
    except Exception as e:
        log("eapack: no Audio.ubr for the sound definitions", e)
        return 0
    banks = {0x40000000: "scr.abk", 1: "L1.abk", 2: "L2.abk", 4: "L3.abk", 8: "L4.abk", 16: "L5.abk", 32: "L6.abk"}
    # [sndround8c] bank type 0x80000000 = a str.ast stream (SCHl member INDEX), e.g. the Nebelwerfer launch's 2nd layer
    # (14409778: scr.abk #80 + str.ast #31, MD_RUS1_nebel_01_2) and the gag Explosion's blast (9adc450a: str.ast #228)
    _ast_mem = None
    if os.environ.get("EA_SD_STREAMS", "1") != "0":
        banks[0x80000000] = "str.ast"

    def _src_of(bn, sidx, path):
        """a decodable file for vgmstream: (path, args). str.ast -> its SCHl member alone (no subsong)"""
        nonlocal _ast_mem
        if bn != "str.ast":
            return path, ["-s", str(sidx + 1), "-i"]
        import eavoice
        raw_ = L.disc.read(d + "str.ast")
        if _ast_mem is None:
            _ast_mem = eavoice.ast_members(raw_)
        if sidx >= len(_ast_mem):
            return None, None
        off_, sz_, _n = _ast_mem[sidx]
        p_ = os.path.join(tmp, "ast_%d.hab" % sidx)
        with open(p_, "wb") as f_:
            f_.write(raw_[off_:off_ + sz_])
        return p_, []
    tmp = tempfile.mkdtemp(prefix="easd_")
    ali, n = [], 0
    try:
        # [0.7.33, bug-11257] Audio.ubr is self-describing (the code-decode agent, CODE_FINDINGS_ea_1_11.md F8): header
        # 'UBER', 0, 2, 0, nfields, nrecords, stride, ?, then nfields x {CRC32(field name), type, byte offset}; records of
        # `stride` bytes follow. Every field is read by NAME through that table (the fixed 12-word window read volume and
        # pitch from the next record). The sample index field has no recovered name: CRC 0xbc1069ff.
        import zlib
        _nf, _nr, _st = struct.unpack_from("<III", ubr, 16)
        _off = {}
        for _i in range(_nf):
            _c, _t, _o = struct.unpack_from("<III", ubr, 32 + 12 * _i)
            _off[_c] = (_t, _o)
        _base = 32 + 12 * _nf

        def _fo(name):
            return _off.get(zlib.crc32(name.encode()) & 0xffffffff, (None, None))[1]
        F = {k: _fo(k) for k in ("Volume Min", "Volume Max", "Loop", "FalloffEnd", "Pitch Min", "Pitch Max", "FalloffStart",
                                 "Bank Type", "Alias")}
        F["Sample"] = _off.get(0xBC1069FF, (None, None))[1]
        if None in F.values():
            log("eapack: Audio.ubr field table lacks", [k for k, v in F.items() if v is None])
            return 0
        byalias, allrec = {}, {}
        for _r in range(_nr):
            rs = _base + _r * _st
            if rs + _st > len(ubr):
                break
            byalias.setdefault(struct.unpack_from("<I", ubr, rs + F["Alias"])[0], rs)
            allrec.setdefault(struct.unpack_from("<I", ubr, rs + F["Alias"])[0], []).append(rs)
        # [standins r8 sound] layered events (EA FIDELITY C88 / C94): the layer number 0xc016bada, the play chance
        # 0x32b69800 (eadiscsfx.FIELDS) and Delay Min / Max; without them every event stays single-sample
        _lo, _po = _off.get(0xC016BADA, (None, None))[1], _off.get(0x32B69800, (None, None))[1]
        _d0, _d1 = _fo("Delay Min"), _fo("Delay Max")
        _bk_raw, _dec = {}, {}

        def _decode(bank_type, sidx):
            k = (bank_type, sidx)
            if k not in _dec:
                _dec[k] = None
                bn = banks.get(bank_type)
                if bn and bn not in _bk_raw:
                    try:
                        _bk_raw[bn] = os.path.join(tmp, "mix_" + bn)
                        if bn != "str.ast":
                            with open(_bk_raw[bn], "wb") as f_:
                                f_.write(L.disc.read(d + bn))
                    except Exception as e_:
                        log("eapack: no bank", bn, e_)
                        _bk_raw[bn] = None
                if bn and _bk_raw.get(bn):
                    dst_ = os.path.join(tmp, "mix_%d_%d.wav" % (bank_type, sidx))
                    sp_, sa_ = _src_of(bn, sidx, _bk_raw[bn])
                    if sp_ is None:
                        return None
                    r2 = subprocess.run([vgm] + sa_ + ["-o", dst_, sp_], stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL,
                                        creationflags=(0x08000000 | 0x00000040) if os.name == "nt" else 0)
                    if r2.returncode == 0 and os.path.exists(dst_):
                        import eaguns
                        _dec[k] = eaguns._wav_f(dst_)
            return _dec[k]

        def _layers_of(hv):
            if None in (_lo, _po, _d0, _d1):
                return {}
            out = {}
            for rs_ in allrec.get(hv, []):
                bt = struct.unpack_from("<I", ubr, rs_ + F["Bank Type"])[0]
                if bt not in banks:
                    continue
                out.setdefault(ubr[rs_ + _lo], []).append({
                    "bank": bt, "idx": struct.unpack_from("<H", ubr, rs_ + F["Sample"])[0], "vmin": ubr[rs_ + F["Volume Min"]],
                    "pmin": struct.unpack_from("<H", ubr, rs_ + F["Pitch Min"])[0],
                    "pmax": struct.unpack_from("<H", ubr, rs_ + F["Pitch Max"])[0],
                    "dmin": struct.unpack_from("<H", ubr, rs_ + _d0)[0], "dmax": struct.unpack_from("<H", ubr, rs_ + _d1)[0],
                    "prob": ubr[rs_ + _po],
                    "fstart": struct.unpack_from("<H", ubr, rs_ + F["FalloffStart"])[0],
                    "fend": struct.unpack_from("<H", ubr, rs_ + F["FalloffEnd"])[0]})
            return out
        for h in hashes:
            hv = int(h, 16)
            rs = byalias.get(hv)
            bk = struct.unpack_from("<I", ubr, rs + F["Bank Type"])[0] if rs is not None else None
            if rs is None or bk not in banks:
                log("eapack: sound definition not found or not in a bank", h, bk and hex(bk))
                continue
            idx, bank = struct.unpack_from("<I", ubr, rs + F["Sample"])[0], banks[bk]
            vmin, vmax, loop = ubr[rs + F["Volume Min"]], ubr[rs + F["Volume Max"]], ubr[rs + F["Loop"]]
            fend = struct.unpack_from("<H", ubr, rs + F["FalloffEnd"])[0]
            fstart = struct.unpack_from("<H", ubr, rs + F["FalloffStart"])[0]
            pmin = struct.unpack_from("<H", ubr, rs + F["Pitch Min"])[0]
            pmax = struct.unpack_from("<H", ubr, rs + F["Pitch Max"])[0]
            vol = max(0.05, min(1.5, vmin / 100.0))
            vrnd = max(0.0, (vmax - vmin) / 100.0)
            pit = pmin / 4096.0 if 1024 <= pmin <= 16384 else 1.0
            prnd = max(0.0, (pmax - pmin) / 4096.0) if 1024 <= pmax <= 16384 else 0.0
            mind = max(16, int(fstart * 48))
            maxd = max(mind + 64, int(fend * 48))
            lay = _layers_of(hv)
            if len(lay) > 1:
                # [standins r8 sound] a layered event: every layer pre-mixed into one mono wav per variant (EA FIDELITY
                # C94). Volume and pitch are baked in (alias 1.0, no random: each layer's per-play randomisation is
                # frozen at its mid value); falloff from the layers' extremes
                mix = _sd_premix(lay, _decode, log)
                if mix:
                    # the mix reaches as far as its widest layer (largest FalloffEnd) and starts fading where its
                    # earliest-fading layer does (smallest FalloffStart): one layer's 180 m full-volume radius must not
                    # carry the whole mix at full volume that far
                    allr = [r for v in lay.values() for r in v]
                    mind = max(16, int(min(r["fstart"] for r in allr) * 48))
                    maxd = max(mind + 64, int(max(r["fend"] for r in allr) * 48))
                    alias = f"ea{level.replace('_', '')}_sd_{h}"
                    lines.append(f'\tlevel.ea_sd_lp["{h}"] = {1 if loop else 0}')
                    for k, (wb, g) in enumerate(mix):
                        rel = f"sound/ea/{level}/sd_{h}.wav" if k == 0 else f"sound/ea/{level}/sd_{h}_{k + 1}.wav"
                        files[rel] = wb
                        an = alias if k == 0 else f"{alias}#{k + 1}"
                        ali.append(f'aliascache {an} {rel} soundparms 1.00 0.00 1.000 0.000 {mind} {maxd} auto loaded maps "coop_ea"')
                    lines.append(f'\tlevel.ea_sd_alias["{h}"] = "{alias}"')
                    lines.append(f'\tlevel.ea_sd_src["{h}"] = "{bank} #{idx}"')
                    n += 1
                    log("eapack: sound definition", h, "= PRE-MIX of", len(lay), "layers",
                        " ".join("L%d:%s" % (ln, "/".join("#%d" % r["idx"] for r in lay[ln])) for ln in sorted(lay)),
                        "variants", len(mix), "gain", " ".join("%.3f" % g for _, g in mix), "dist", mind, maxd)
                    continue
                log("eapack: sound definition", h, "layered but a layer sample is missing: layer 1 only")
            lines.append(f'\tlevel.ea_sd_lp["{h}"] = {1 if loop else 0}')
            src, dst = os.path.join(tmp, "b.abk"), os.path.join(tmp, "s.wav")
            try:
                if bank == "str.ast":
                    src, sargs = _src_of(bank, idx, None)
                    if src is None:
                        raise ValueError("str.ast member %d missing" % idx)
                else:
                    sargs = ["-s", str(idx + 1), "-i"]
                    raw = L.disc.read(d + bank)
                    with open(src, "wb") as f:
                        f.write(raw)
            except Exception as e:
                log("eapack: no bank", bank, e)
                continue
            r_ = subprocess.run([vgm] + sargs + ["-o", dst, src], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL,
                                creationflags=(0x08000000 | 0x00000040) if os.name == "nt" else 0)
            if r_.returncode != 0 or not os.path.exists(dst):
                log("eapack: sound definition sample not decoded", h, bank, idx)
                continue
            rel = f"sound/ea/{level}/sd_{h}.wav"
            # [standins r7 2026-11-29] mono: the alias is `loaded` (3D) and the client refuses a stereo wav for that
            # ("is a stereo wav file" / "Couldn't load sound" at map load - RUS_bird01 67e94f0d, RailGun_Exp 9356e118 are
            # stereo in their banks, snd_mem_new.cpp S_LoadSound); the channels are averaged, as flaudio.wav_mono
            files[rel] = _wav_mono(dst)
            os.remove(dst)
            alias = f"ea{level.replace('_', '')}_sd_{h}"
            ali.append(f'aliascache {alias} {rel} soundparms {vol:.2f} {vrnd:.2f} {pit:.3f} {prnd:.3f} {mind} {maxd} auto loaded maps "coop_ea"')
            lines.append(f'\tlevel.ea_sd_alias["{h}"] = "{alias}"')
            lines.append(f'\tlevel.ea_sd_src["{h}"] = "{bank} #{idx}"')
            n += 1
            log("eapack: sound definition", h, "=", bank, "sample", idx, "vol", vol, "+", vrnd, "pitch", round(pit, 3), "+",
                round(prnd, 3), "loop", loop, "dist", mind, maxd)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if ali:
        files[f"ubersound/ea_{level}_sd.scr"] = ("// GENERATED on this PC by the European Assault converter\n" +
                                                 "\n".join(ali) + "\n").encode()
    return n


def clear_line(grid, a, b, step=16.0):
    """the player box can stand all along a->b (BSP units): every 16u has ground within a step and free space"""
    import math
    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
    z = a[2]
    for k in range(n + 1):
        x = a[0] + (b[0] - a[0]) * k / n
        y = a[1] + (b[1] - a[1]) * k / n
        g = grid.ground(x, y, z + 40, z - 64)
        if g is None or not grid.box_free(x, y, g, lift=18.0, margin=2.0):
            return False
        z = g
    return True


def use_points(grid, target, toward, n_ring=16, radii=(0, 96, 160, 220), app_r=(150, 200, 120)):
    """a use point on free ground at/near `target` (biased toward `toward`), plus an approach spot 120-200u out with
    a clear straight walk to it and the yaw that faces it. Deterministic (fixed ring order). BSP units."""
    import math
    tx, ty, tz = target
    base = math.atan2(toward[1] - ty, toward[0] - tx)
    use = None
    for r in radii:
        for k in range(1 if r == 0 else n_ring):
            a = base + (k * 2 * math.pi / n_ring if r else 0)
            x, y = tx + r * math.cos(a), ty + r * math.sin(a)
            g = grid.ground(x, y, tz + 64, tz - 128)
            if g is not None and grid.box_free(x, y, g, lift=2.0, margin=8.0):
                use = (x, y, g)
                break
        if use:
            break
    if not use:
        return None
    for r in app_r:
        for k in range(n_ring):
            a = base + k * 2 * math.pi / n_ring
            x, y = use[0] + r * math.cos(a), use[1] + r * math.sin(a)
            g = grid.ground(x, y, use[2] + 64, use[2] - 128)
            if g is None or not grid.box_free(x, y, g, lift=2.0, margin=8.0):
                continue
            if clear_line(grid, (x, y, g), use):
                yaw = math.degrees(math.atan2(use[1] - y, use[0] - x)) % 360
                return use, (x, y, g), yaw
    return use, None, None


def _places(L, db=None):
    """world-space records of the level's object DB (eadb: names by string-pool index), in file order, as the dicts
    the placement code below expects; spawn points carry their team from the character definition"""
    db = db or eadb.DB(L.stream)
    out = []
    for r in db.recs:
        if r.pos == (0.0, 0.0, 0.0):
            continue
        o = {"name": r.name, "class": r.cls, "pos": r.pos, "yaw": r.yaw, "off": r.off, "size": len(r.w) * 4}
        if r.cls == "NPCSpawnPoint":
            o["team"] = eadb.team_of(r.npc()["character"])
            o["name"] = r.name if "NPCSpawnPoint_" in r.name else "NPCSpawnPoint_" + r.name
        out.append(o)
    return out


def find_object(L, wants, X, grid, zrange):
    """first world-space placement (metres) for a name or a fallback list; same rules as build()"""
    places = _places(L)
    for want in ([wants] if isinstance(wants, str) else wants):
        for o in places:
            if (o["name"] == want or o["name"].endswith(want)) and zrange[0] - 1 <= o["pos"][2] <= zrange[1] + 1:
                q = X(o["pos"])
                if grid.ground(q[0], q[1], q[2] + 48, q[2] - 120) is not None:
                    return o
    return None


def build(L, level, X, files, spec, grid, zrange, log=print, mohaa_base=None, vgm=None):
    text = level_strings(L.disc, level)
    db = eadb.DB(L.stream)
    places = _places(L, db)
    lo_z, hi_z = zrange

    def plausible(o):
        # world-space records only (children carry local z = 0): collision ground within 2.5 m under the point
        if not (lo_z - 1 <= o["pos"][2] <= hi_z + 1):
            return False
        q = X(o["pos"])
        return grid.ground(q[0], q[1], q[2] + 48, q[2] - 120) is not None

    def strict_spot(q0, max_r=192, step=8):
        """nearest standing spot the ENGINE accepts: flgeom's box test with lift 2 / margin 8 (the lenient lift 8 /
        margin 4 passed spots the engine reports stuck - patrol 2026-11-09: 4/28 spawn points). None if nothing."""
        import math
        x0, y0, z0 = q0
        for r in range(0, max_r + 1, step):
            n = 1 if r == 0 else max(8, int(2 * math.pi * r / step))
            for k in range(n):
                a = 2 * math.pi * k / n
                x, y = x0 + r * math.cos(a), y0 + r * math.sin(a)
                g = grid.ground(x, y, z0 + 48, z0 - 96)
                if g is not None and grid.box_free(x, y, g, lift=2.0, margin=8.0):
                    return (round(x), round(y), g)
        # 0.7.10 a point on a hillside: the lift-2 box cuts the slope itself everywhere, and the spawn point was
        # dropped (TAKE_IT_MMG_01). Same search with the feet lifted 14u (the walls' margin unchanged); the actor is
        # dropped to the floor when it spawns.
        for r in range(0, 96 + 1, step):
            n = 1 if r == 0 else max(8, int(2 * math.pi * r / step))
            for k in range(n):
                a = 2 * math.pi * k / n
                x, y = x0 + r * math.cos(a), y0 + r * math.sin(a)
                g = grid.ground(x, y, z0 + 48, z0 - 96)
                if g is not None and grid.box_free(x, y, g, lift=14.0, margin=8.0):
                    return (round(x), round(y), g)
        return None

    def free(p):
        q = strict_spot(X(p))
        if q is not None:
            return q
        q, moved = grid.free_spot(X(p))
        return q

    lines = ["// GENERATED on this PC by docs/tools/ea/eapack.py from the player's own disc.",
             "// Not part of the mod source; regenerated by the converter.", "init:{"]
    for k in sorted(spec.get("text", [])):
        if k in text:
            lines.append(f'\tlevel.ea_text["{k}"] = {scr_str(text[k])}')
    found = {}
    for key, wants in sorted(spec.get("objects", {}).items()):
        cands = []
        for want in ([wants] if isinstance(wants, str) else wants):     # a list = fallbacks in order
            cands = [o for o in places if (o["name"] == want or o["name"].endswith(want)) and plausible(o)]
            if cands:
                break
        if not cands:
            log("eapack: no placement for", key, wants)
            continue
        o = cands[0]
        p = free(o["pos"])
        found[key] = (p, o["yaw"])
        lines.append(f'\tlevel.ea_pos["{key}"] = ( {p[0]:.0f} {p[1]:.0f} {p[2] + 24:.0f} )')
        lines.append(f'\tlevel.ea_yaw["{key}"] = {o["yaw"] % 360:.0f}')
    if "start" in found:
        p, yaw = found["start"]
        lines.append(f'\tlevel.ea_start = ( {p[0]:.0f} {p[1]:.0f} {p[2] + 24:.0f} )')
        lines.append(f'\tlevel.ea_start_yaw = {(yaw + 90) % 360:.0f}')      # facing = row 1
    na = nl = 0
    seen = []
    for o in places:
        if not plausible(o):
            continue
        if not SPAWN_RX.search(o["name"]):
            continue
        is_al = o.get("team") == "allies" if o.get("team") else ALLY_RX.search(o["name"])
        p = strict_spot(X(o["pos"]))
        if p is None:            # no spot the engine accepts near it: drop the spawn point rather than spawn stuck
            log("eapack: spawn point dropped (no free spot)", o["name"])
            continue
        if any((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < 64 * 64 for q in seen):
            continue
        seen.append(p)
        if is_al:
            nl += 1
            lines.append(f'\tlevel.ea_ally[{nl}] = ( {p[0]:.0f} {p[1]:.0f} {p[2] + 24:.0f} )')
        else:
            na += 1
            lines.append(f'\tlevel.ea_axis[{na}] = ( {p[0]:.0f} {p[1]:.0f} {p[2] + 24:.0f} )')
            lines.append(f'\tlevel.ea_axis_cls[{na}] = {scr_str(o["name"])}')
    # ---- use points: on free ground, clear of the stand-in props (a solid prop on a trigger eats the use-trace),
    # each with an approach spot + yaw for the real-input assist (coop_eatest 3) ----
    import math
    if "start" in found:
        st0 = found["start"][0]
        uses = []
        for key in ("ammo", "tower"):
            if key in found:
                uses.append((key, found[key][0], st0, (0, 96, 160)))
        tanks = []
        if "panzer1" in found:
            tanks.append(found["panzer1"][0])
        if "panzer3" in found:
            p3 = found["panzer3"][0]
            q, _m = grid.free_spot((p3[0], p3[1] + 360, p3[2]))
            tanks.append(q)
        if "panzers_obj" in found:
            tanks.append(found["panzers_obj"][0])
        for i, tp in enumerate(tanks, 1):
            lines.append(f'\tlevel.ea_tankpos[{i}] = ( {tp[0]:.0f} {tp[1]:.0f} {tp[2] + 24:.0f} )')
            uses.append((f"tank{i}", tp, st0, (220, 260, 300)))
        lines.append(f"\tlevel.ea_tank_n = {len(tanks)}")
        if "railgun" in found:
            rg = found["railgun"][0]
            for k in range(3):
                a = math.radians(120 * k)
                uses.append((f"charge{k + 1}", rg, (rg[0] + 1000 * math.cos(a), rg[1] + 1000 * math.sin(a), rg[2]),
                             (240, 280, 320)))
        for key, tgt, toward, radii in uses:
            r = use_points(grid, tgt, toward, radii=radii)
            if not r:
                log("eapack: no use point for", key)
                continue
            use, app, yaw = r
            lines.append(f'\tlevel.ea_use["{key}"] = ( {use[0]:.0f} {use[1]:.0f} {use[2] + 24:.0f} )')
            if app:
                lines.append(f'\tlevel.ea_app["{key}"] = ( {app[0]:.0f} {app[1]:.0f} {app[2] + 24:.0f} )')
                lines.append(f'\tlevel.ea_appyaw["{key}"] = {yaw:.0f}')
                if key in ("ammo", "tower"):
                    dx, dy = use[0] - app[0], use[1] - app[1]
                    l = math.hypot(dx, dy) or 1.0
                    lines.append(f'\tlevel.ea_prop["{key}"] = ( {use[0] + dx / l * 110:.0f} {use[1] + dy / l * 110:.0f} {use[2] + 24:.0f} )')
            else:
                log("eapack: no clear approach for", key)

    def ground_pt(q):
        g = grid.ground(q[0], q[1], q[2] + 48, q[2] - 160)
        return (q[0], q[1], g + 2) if g is not None else None
    # [easpeech 2026-12-02, decode gap 2] the loudspeaker points whose own sound is a bank sample (not a speech stream):
    # eavm lists them with the other SoundDefTriggers, sounddefs() decodes them (JA_GERMANPA_DIALOG01 = Radio_LP)
    import os
    eavm.PA_SD = set()
    if os.environ.get("EA_PA_BANKSND", "1") != "0":
        try:
            import eadiscsfx
            _pev = eadiscsfx.ubr_events(L.disc.read(f"DATA/{level.split('_')[0]}/{level}/SOUND/Audio.ubr"))
            for _r in db.of("SoundDefTrigger"):
                if "GERMANPA" in _r.name.upper() and len(_r.w) > 30 and _r.u(30):
                    _recs = _pev.get(_r.u(30)) or []
                    if _recs and all(_x["bank"] != 0x80000000 for _x in _recs):
                        eavm.PA_SD.add(_r.u(30))
                        log("eapack: loudspeaker point %s plays its own bank sound %08x" % (_r.name, _r.u(30)))
        except Exception as _e:
            log("eapack: loudspeaker bank sounds not read", _e)
    vm = eavm.build(db, X, strict_spot, ground_pt, text, lines, log)
    # [0.7.53, decode audit gap 4] the archetypes' hit points, skill tier, reaction and fighting distance, and the
    # weapons' per-hit damage, from the level's own definition blocks (eadefs.py; field meanings [PROV]). Health is
    # carried by the Frontline agent's shots-to-kill parity: K so that the co-op kit's G43 / PPSh need the same body
    # hits on a 50-hp German as the disc's PlayerGewehr / PlayerPPSH (level.ea_hpScale)
    import eadefs
    _dd = eadefs.read(L.stream)
    _arch = sorted({eavm.base(r.s(18)) for r in db.of("NPCSpawnPoint") if (r.s(18) or "").lower().endswith(".xdd")})
    # [eaanim 2026-12-02, decode audit gap 5] the level's tactic lists (eadefs.tactics): level.ea_tl[<list>] = the tactic
    # names in priority order, space separated with a space at each end (a containsText test finds " CoverPointTactic ");
    # level.ea_ar_tl[<archetype>] = its list; level.ea_so_tl[n] (eavm) = a squad objective's override. Read by
    # coop_mod/eatactic.scr (eaanim-mod): a man whose list has no CoverPointTactic never takes cover, no AgonyTactic never
    # falls into agony, no GrenadeReactionsTactic never kicks / throws back a grenade (FIDELITY C115). EA_TACTICS=0: none
    _tacs = eadefs.tactics(L.stream) if os.environ.get("EA_TACTICS", "1") == "1" else {}
    for _tid, (_tn, _tl) in sorted(_tacs.items(), key=lambda t: t[1][0]):
        lines.append(f'\tlevel.ea_tl["{_tn}"] = " {" ".join(_tl)} "')
    log("eadefs: %d tactic lists: %s" % (len(_tacs), ", ".join(v[0] for v in _tacs.values())))
    for a in _arch:
        x = _dd["ArchetypeType"].get(eadefs.crc(a))
        if not x:
            log("eadefs: archetype not found", a)
            continue
        lines.append(f'\tlevel.ea_ar_hp["{a}"] = {int(x.get(eadefs.F_HP, 0))}')
        lines.append(f'\tlevel.ea_ar_tier["{a}"] = {int(x.get(eadefs.F_TIER, 0))}')
        lines.append(f'\tlevel.ea_ar_react["{a}"] = {float(x.get(eadefs.F_REACT, 0.0)):.2f}')
        lines.append(f'\tlevel.ea_ar_range["{a}"] = {float(x.get(eadefs.F_RANGE, 0.0)) * 48:.0f}')
        # [eaanim] the archetype's TacticList (field 6af953f6 -> a TacticsListType block)
        _tl = x.get(eadefs.F_TACTICLIST)
        if isinstance(_tl, int) and _tl in _tacs:
            lines.append(f'\tlevel.ea_ar_tl["{a}"] = "{_tacs[_tl][0]}"')
    _disc = [eadefs.bullet_damage(_dd, w, "PlayerWeaponType") for w in eadefs.OUR_KIT]
    if all(_disc):
        _k, _rng = eadefs.hp_scale(50, [d_[0] for d_ in _disc], list(eadefs.OUR_KIT.values()))
        if _k:
            lines.append(f"\tlevel.ea_hpScale = {_k}")
        log("eadefs: kit damage disc %s ours %s -> hp scale %s (feasible %s)" % ([d_[0] for d_ in _disc],
                                                                              list(eadefs.OUR_KIT.values()), _k, _rng))
        # [0.7.54] an enemy archetype whose hit points differ (the Nemesis, 800) gets its own K, the closest one number
        # allows (eadefs.best_scale); the allies keep level.ea_hpScale: the player never shoots them, and their hits come
        # from German AI on the mod's AI-vs-AI damage, so the disc gives no parity for them (FIDELITY C56)
        _axis = {eavm.base(r.s(18)) for r in db.of("NPCSpawnPoint")
                 if (r.s(18) or "").lower().endswith(".xdd") and eadb.team_of(r.npc()["character"]) == "axis"}
        for a in sorted(_axis):
            x = _dd["ArchetypeType"].get(eadefs.crc(a))
            hp = int(x.get(eadefs.F_HP, 0)) if x else 0
            if hp > 0 and hp != 50:
                kk, hits = eadefs.best_scale(hp, [d_[0] for d_ in _disc], list(eadefs.OUR_KIT.values()))
                lines.append(f'	level.ea_ar_hpk["{a}"] = {kk}')
                log("eadefs: %s hp %d -> own scale %s, hits disc/ours %s" % (a, hp, kk, hits))
        # [0.7.57, C56] the allies' own K from the AI side of the disc: the hits a German's NPC Gewehr (30) / MP40 (16)
        # need on them there against the hits our German G43 / MP40 (NPC_AXIS) need here; the named partisans' 1500 hp
        # get 50 / 94 hits on the disc. An archetype the global K already fits keeps it (Allied_Squad 40 hp)
        _npc = [eadefs.bullet_damage(_dd, w) for w in eadefs.NPC_AXIS]
        if all(_npc):
            _allies = {eavm.base(r.s(18)) for r in db.of("NPCSpawnPoint")
                       if (r.s(18) or "").lower().endswith(".xdd") and eadb.team_of(r.npc()["character"]) == "allies"}
            for a in sorted(_allies):
                x = _dd["ArchetypeType"].get(eadefs.crc(a))
                hp = int(x.get(eadefs.F_HP, 0)) if x else 0
                if hp <= 0:
                    continue
                _ok = all(math.ceil(hp * _k / o_ - 1e-9) == math.ceil(hp / d_[0] - 1e-9)
                          for d_, o_ in zip(_npc, eadefs.NPC_AXIS.values()))
                if _ok:
                    continue
                kk, hits = eadefs.best_scale(hp, [d_[0] for d_ in _npc], list(eadefs.NPC_AXIS.values()))
                lines.append(f'	level.ea_ar_hpk["{a}"] = {kk}')
                log("eadefs: ally %s hp %d -> own scale %s, German NPC hits disc/ours %s" % (a, hp, kk, hits))
    # [0.7.58, decode audit #20] what a dead soldier drops (eadefs.drop_tables: DropItemTableType Axis / Allied; outcome
    # weights nothing / health / ammo for the player's weapon / own-weapon check / slot-1 item, and slot 1's weapon)
    for _team, _t in eadefs.drop_tables(_dd).items():
        for _k, _w in enumerate(_t["w"]):
            lines.append(f'	level.ea_drop_w["{_team}_{_k}"] = {_w:g}')
        lines.append(f'	level.ea_drop_item["{_team}"] = "{(_t["slots"][0][0] or "").lower()}"')
        log("eadefs: drops %s weights %s slots %s" % (_team, _t["w"], _t["slots"]))
    for w in sorted({eavm.base(r.s(20)) for r in db.of("NPCSpawnPoint") if (r.s(20) or "").lower().endswith(".xdd")}):
        bd = eadefs.bullet_damage(_dd, w)
        if bd:
            lines.append(f'\tlevel.ea_wd_dmg["{w}"] = {bd[0]:g}')
            log("eadefs: %s per-hit damage %g (head x%g)" % (w, bd[0], bd[1] or 1))
    # [wirewpn 2026-12-03, exact-audit string.en; FIDELITY C126] a scripted line a scene rig's OWN animation speaks: an
    # AnimationOperation sound record (eagraph.clip_sounds, tag caf0) whose event is the CRC32 of a subtitle key. The
    # anim sound pass (eaanimconv._anim_sounds) takes bank samples only, so a speech event there was never played and its
    # subtitle never shown. 1_11: the Nemesis' NemesisOrders ACTION (clip 2e44b951, frame 1) = 10283a_GENEM_NowYouDie.
    # level.ea_icsSay["ea_ics_<rig>_<n>"] = key, ea_icsSayT = s into the clip; the map's ea_ics_loop says it (ea_say:
    # the voice from the speaker + the subtitle). EA_ICS_SAY=0: off
    import os
    import zlib
    if os.environ.get("EA_ICS_SAY", "1") != "0":
        try:
            import eagraph
            import eaanimconv
            _cs = eagraph.clip_sounds(L.stream)
            _kc = {zlib.crc32(k.encode()) & 0xffffffff: k for k in text}
            for _rig, _sts in sorted(eaanimconv.SCENES_STATES.items()):
                for _n, _tok in enumerate(_sts.split(), 1):
                    for _fr, _ev in _cs.get(int(_tok.split(":")[0], 16), ()):
                        if _ev in _kc:
                            _al = "ea_ics_%s_%d" % (_rig, _n)
                            lines.append(f'\tlevel.ea_icsSay["{_al}"] = "{_kc[_ev]}"')
                            lines.append(f'\tlevel.ea_icsSayT["{_al}"] = {_fr / 30.0:.2f}')
                            _q = text[_kc[_ev]].replace(chr(34), "'")
                            lines.append(f'\tlevel.ea_say["{_kc[_ev]}"] = "{_q}"')
                            log("eapack: scene %s speaks %s at frame %d" % (_al, _kc[_ev], _fr))
        except Exception as e:      # never fails the conversion: the scene stays silent as before
            log("eapack: scene speech skipped (%s)" % e)
    # [wirewpn 2026-12-03, exact-audit ThrownBulletType; FIDELITY C124] the blasts' own damage and radius: a weapon's
    # ThrownBulletType (its typed ref aeb8f060; Damage 1664515a, BlastRadius d28ac85f in m, names by CRC32). Keyed as the
    # map's projectile classes (ea_proj_cls) x who fired it: "grenade_player" = RUS1_PlayerStick, "grenade_ai" =
    # NpcWpn_StickGrenade (the partisans' RUS1 stick is the same 100 / 6 m), "bazooka_hit_player" = PlayerM1bazooka,
    # "tank_hit_ai" = the tank gun's shell (EnemyWeaponType 60f9f857, name not recovered; its VFXScript is the tank
    # shell's package, C56). The map (ea_proj_boom) hands them to the engine per blast (coop_blastDamage / Radius)
    _tb = {"grenade_player": eadefs.crc("RUS1_PlayerStick"), "grenade_ai": eadefs.crc("NpcWpn_StickGrenade"),
           "bazooka_hit_player": eadefs.crc("PlayerM1bazooka"), "tank_hit_ai": 0x60f9f857}
    for _k, _wid in sorted(_tb.items()):
        _w = _dd["PlayerWeaponType"].get(_wid) or _dd["EnemyWeaponType"].get(_wid) or {}
        _t = _dd["ThrownBulletType"].get(_w.get(eadefs.F_THROWN))
        if not _t or not isinstance(_t.get(eadefs.F_DMG), float):
            log("eadefs: thrown %s not decoded" % _k)
            continue
        lines.append(f'\tlevel.ea_tb_dmg["{_k}"] = {_t[eadefs.F_DMG]:g}')
        lines.append(f'\tlevel.ea_tb_rad["{_k}"] = {float(_t.get(eadefs.F_BLAST, 0.0) or 0.0) * 48:.0f}')
        log("eadefs: thrown %s damage %g radius %g m" % (_k, _t[eadefs.F_DMG], _t.get(eadefs.F_BLAST, 0.0) or 0.0))
    nvoice = 0
    if vgm:
        # [sndround6] + the lines DEFAULT.XBE plays itself, by alias name (ea_levels "engine_voices", FIDELITY C81: the
        # player sound event 18 "Revive", str.ast 393 -> level.ea_voice["Revive"], played by the map on a DBNO revive)
        nvoice = voices(L, level, text, vgm, files, lines, log, list(vm.get("pa_events", ())) + list(spec.get("engine_voices", [])))
    vm["voices"] = nvoice
    vm["ambience"] = ambience(L, level, db, X, vgm, files, lines, log) if vgm else 0
    vm["sounddefs"] = sounddefs(L, level, db, vgm, files, lines, log, extra=vm.get("ga_snd", ())) if vgm else 0
    # [sndround8] the AI's own speech barks and grunt / death banks, by the XBE's "<voice>_<code>" names (eabarks.py,
    # exact-audit gaps 1 / 3; the map hands them to coop_mod/aivoice.scr situations, FIDELITY C89)
    import eabarks
    vm["barks"] = eabarks.build(L, level, vgm, files, lines, log, db=db) if vgm else 0
    # [bloommix 2026-11-15] the original's bloom door strips, mixer-snapshot boxes and interior volumes (eazones.py,
    # read by coop_mod/zonefx.scr): level.coop_zn_*
    import eazones
    vm["zones"] = eazones.emit(L, level, db, X, lines, log)
    nmus = 0
    if vgm and spec.get("music"):
        # [eapolish] the original's music EVENTS (its music triggers, eavm) play the sections the .mpf's own
        # event table gives them (eamusic.py; converter 0.6.1)
        nmus = music(L, level, spec["music"], vgm, files, lines, log, events=vm.get("music_events", []))
    # [eapolish] the level's own particle systems (fires, smoke, fog, blasts) as emitters (eafx.py; converter 0.7.0)
    import collections
    import eafx
    fxused = collections.Counter(eavm.base(t) for r in db.of("EffectsPackage") for _k, t in r.strings()
                                 if t.lower().endswith(".xpd"))
    # [dbfix] the break packages of breakable smart objects (word 18 of the tombstones): played once, not always on
    for r in db.recs:
        if r.cls.startswith(("SX_", "S_X")) and (r.s(18) or "").lower().endswith(".xpd"):
            fxused.setdefault(eavm.base(r.s(18)), 0)
    # [0.7.52, gap 9] the weather triggers' particle system (WeatherExteriorTrigger word 22): one package of its own name
    wxextra = {}
    for r in db.of("WeatherExteriorTrigger"):
        if (r.s(22) or "").lower().endswith(".xdd"):
            wxextra[eavm.base(r.s(22))] = [eavm.base(r.s(22))]
            fxused[eavm.base(r.s(22))] = 1
    # [eawire 108] the "off" boxes carry the switch-off TransitionTime (word 24, s): the particles fade over it (C53)
    _wxt = [r.f(24) or 0.0 for r in db.of("WeatherExteriorTrigger") if not (r.s(22) or "").lower().endswith(".xdd")]
    for _nm in wxextra:
        eafx.OWNERFADE[_nm.lower()] = int(round(1000 * max(_wxt or [1.0])))
    # [0.7.52, gap 3] the packages no placement names (the tank's muzzle / smoke / exhaust / death, the weapon impacts,
    # the grenade blast): built too, played by the map script at its own events (level.ea_fx_ev)
    _pkname = {}
    for r in db.of("Action_CreateParticle"):
        if r.s(16):
            _pkname.setdefault(eafx._base(r.s(16)).replace("ru1s_", "rus1_"), eavm.base(r.s(16)))
    _have = {k.lower() for k in fxused}
    for low, nm in sorted(_pkname.items()):
        if low not in _have:
            fxused[nm] = 0
    for ev, low in (("tank_explode", "tankexplode"), ("tank_exhaust", "tank_exhaust_01"), ("tank_smoke", "glb_tanksmoke_01"),
                    ("tank_muzzle", "glb_nighttank_muzzle"), ("tank_hit", "glb_tankbullet_01"),
                    ("bazooka_hit", "glb_bazookabullet_01"), ("grenade", "rus_grenade_02")):
        if low in _pkname:
            lines.append(f'\tlevel.ea_fx_ev["{ev}"] = "{_pkname[low]}"')
    vm["fx"] = eafx.build(L.stream, db, X, level, files, lines, used=dict(fxused), log=log,
                          far_gain=float(spec.get("far_fx_gain", 1.0)), extra=wxextra)
    # [0.7.52, gap 3] the packages' non-particle steps in their order: Wait (s), Explosion (word 18 radius m, word 19
    # damage), CameraShake (word 18 = its time, as the gags read it; words 17 / 19 not decoded), PlaySound (word 20 =
    # the sound definition, level.ea_sd_alias). The particle parts keep their own on-times (eafx)
    # (an Action record's word 16 names its owner: a gag or an effects package, by name without extension)
    _sname = {k.lower(): k for k in fxused}
    _steps = {}
    for r in db.recs:
        if r.cls in ("Action_Wait", "Action_Explosion", "Action_CameraShake", "Action_PlaySound"):
            _low = eafx._base(r.s(16) or "").replace("ru1s_", "rus1_")
            if _low in _pkname and _low in _sname:
                _steps.setdefault(_sname[_low], []).append(r)
    _ns = 0
    for pkg, rs in sorted(_steps.items()):
        rs = sorted(rs, key=lambda a: a.u(15) or 0)
        if not any(a.cls != "Action_Wait" for a in rs):
            continue
        _ns += 1
        lines.append(f'\tlevel.ea_fxs_n["{pkg}"] = {len(rs)}')
        for k, a in enumerate(rs, 1):
            key = f'"{pkg}_{k}"'
            act = a.cls[7:]
            lines.append(f"\tlevel.ea_fxs_k[{key}] = \"{act}\"")
            if act == "Wait":
                lines.append(f"\tlevel.ea_fxs_a[{key}] = {a.u(17) if (a.u(17) or 0) < 600 else round(a.f(17), 3)}")
            elif act == "Explosion":
                lines.append(f"\tlevel.ea_fxs_a[{key}] = {abs(a.f(18) or 0.0) * 48:.0f}")
                lines.append(f"\tlevel.ea_fxs_b[{key}] = {abs(a.f(19) or 0.0):.1f}")
            elif act == "CameraShake":
                lines.append(f"\tlevel.ea_fxs_a[{key}] = {round(a.f(18) or 0.5, 2)}")
            elif act == "PlaySound":
                lines.append(f'\tlevel.ea_fxs_a[{key}] = "%08x"' % (a.u(20) or 0))
    log("eapack: %d effects packages carry explosion / shake / sound steps" % _ns)
    # [0.7.23] the level's own character models (eachar.py: the partisan woman so far), into this pak only
    import eachar
    # [eagaps 2026-12-01] the clips carry the original's animation sound events (eaanimconv._anim_sounds) when the
    # disc's own sounds are converted (eadiscsfx bakes them below, into the same ubersound file)
    import os
    import eaanimconv
    import eadiscsfx
    eadiscsfx.ANIM_NEEDED.clear()
    eaanimconv.SND_EVENTS = None
    if vgm and mohaa_base and os.environ.get("EA_DISC_SFX", "1") != "0":
        try:
            eaanimconv.SND_EVENTS = eadiscsfx.ubr_events(L.disc.read(f"DATA/{level.split('_')[0]}/{level}/SOUND/Audio.ubr"))
        except Exception as e:
            log("eapack: anim sounds off (%s)" % e)
    eachar.build(L.stream, level, mohaa_base, files, lines, log=log)
    # [0.7.33] the level's own prop models (eaprops.py: the Panzer IV, intact and destroyed, on the stock tank entity),
    # into this pak only; the map script uses one once the user approved it (level.ea_prop_tik / ea_prop_own)
    import eaprops
    eaprops.build(L.stream, level, mohaa_base, files, lines, log=log)
    _ai_guns(level, mohaa_base, files, lines, log, L)
    # [eawire99 2026-12-03] the fixed-fire idle steps / reactions / stand reloads this pak carries (eaanimconv FI_IDLE /
    # FRX / SRL; anim/attack.scr, pain.scr, reload.scr play a family only when its flag is set)
    _an99 = [k.split("/")[-1].lower() for k in files if "/anim/" in k and k.lower().endswith(".skc")]
    for fk_, pre_ in (("fi", "fi_"), ("frx", "frx_"), ("srl", "srl_"), ("fs", "fs_"), ("cvt", "cvt_"), ("mmgt", "mmg_death_tower"), ("mmgth", "mmg_death_tower_h"), ("gre", "gr_enter"), ("grr", "gr_kick_run"), ("cvs", "cv3_enter_s")):   # [trace101] mmgth: the floor-cut tower deaths
        lines.append(f'\tlevel.ea_anim["{fk_}"] = {1 if any(n.startswith(pre_) for n in _an99) else 0}')
    # [standins r8 2026-11-29] the disc's own muzzle flashes (the AI copies above, the mounted MG42s, the player guns),
    # muzzle lights and impact decals: eabyofx.py, fx/byo/coop_ea_<level>.fxmap for the client (1_11 only)
    import eabyofx
    eabyofx.build(L, level, mohaa_base, files, lines, log=log, db=db)
    # [dbfix] which disc clip families this pak carries ([animgaps-2] gr_: grenade kick / throw-back, aimrun_: run aiming aside) (eaanimconv: models/human/<level>/anim/<family>_*.skc), so the map
    # script only plays a family the player's own conversion has (an older BYO pak: retail anims, no unknown-animation stall)
    _fams = {"cvr": "cvr_", "mmg": "mmg_", "mmgp": "mmgp_", "mmgc": "mmgc_", "death": "death_", "cv": "cv_", "turn": "turn_", "ag": "ag_", "gr": "gr_", "aimrun": "aimrun_", "aimwalk": "aimwalk_", "cv2": "cv2_", "cv3": "cv3_", "turni": "turni_", "crl": "crl_", "thri": "thri_", "mel": "mel_", "cvx": "cvx_", "lo": "lo_", "cvd": "cvd_"}   # mmgp_: the pole MG42's crew set (eaprops, 47216ebc); mmgc_: the crouched gunner behind a low pole gun (b2b4f179); [eatactic] cv_ / turn_: cover-point and turn clips (eaanimconv COVER / TURNS)
    _anims = [k.split("/")[-1].lower() for k in files if "/anim/" in k and k.lower().endswith(".skc")]
    for fk_, pre_ in _fams.items():
        lines.append(f'\tlevel.ea_anim["{fk_}"] = {1 if any(n.startswith(pre_) for n in _anims) else 0}')
    lines.append(f'\tlevel.ea_anim["ics"] = {1 if any(not n.startswith(("cvr_", "mmg_", "mmgp_", "mmgc_", "death_", "cv_", "turn_", "ag_", "gr_", "aimrun_", "aimwalk_", "cv2_", "cv3_", "turni_", "crl_", "thri_", "mel_", "cvx_", "lo_", "cvd_")) for n in _anims) else 0}')
    lines += [f"\tlevel.ea_axis_n = {na}", f"\tlevel.ea_ally_n = {nl}", "\tlevel.ea_data_ok = 1", "}end", ""]
    files[f"maps/coop_ea_{level}_data.scr"] = "\n".join(lines).encode("latin-1")
    if mohaa_base:
        import flpack      # stock aliases are map-filtered: re-declare the AA-campaign ones for coop_ea (Frontline recipe)
        _br = flpack.alias_bridge(mohaa_base, "coop_ea_" + level)
        # [0.7.57, decode audit gap 11] the disc's own footsteps, landings, bullet impacts, whizzes and Panzer engine
        # loops replace those stock pools (eadiscsfx.py); the bridge then leaves the replaced pools out
        import eadiscsfx
        _sfx = eadiscsfx.build(L, level, vgm, files, _br, log=log)
        eadiscsfx.npc_fire_retarget(files, level, _sfx, log=log)      # [sndround8b] the AI guns fire the disc's sound
        if _sfx:
            _br = eadiscsfx.drop_pools(_br, _sfx)
            vm["disc_sfx"] = sorted(_sfx)
        # The allied riflemen use the stock Soviet models, which carry no generic combat head lines, so the AI's
        # sighted / attack / spread shouts fall through to sound aliases no pak defines and the server log fills
        # with missing-alias errors. The install has no Russian generic lines and American ones would be wrong on
        # partisans, so the names are declared silent for coop_ea maps only (the wav is the install's own).
        _sil = []
        for _n in ("sighted", "attack", "spread"):
            for _c in "abcdefghijklmnop":
                _sil.append(f'alias dfr_head_{_n}_{_c} sound/null.wav soundparms 1.0 0 1 0 160 1600 dialog loaded maps "coop_ea"')
        for _c in "abcdefghijklmnop":   # the panic bark has no head animation either
            _sil.append(f'alias dfr_morphonly_panic_{_c} sound/null.wav soundparms 1.0 0 1 0 160 1600 dialog loaded maps "coop_ea"')
        _sil.append('alias pain_generic sound/null.wav soundparms 1.0 0 1 0 160 1600 dialog loaded maps "coop_ea"')
        files["ubersound/ea_aliasbridge.scr"] = (_br + "\n".join(_sil) + "\n").encode("latin-1")
    return {"vm": vm, "objects": sorted(found), "axis": na, "allies": nl, "text": len(spec.get("text", [])), "music": nmus}


# [standins 2026-11-24, user "I don't want stand ins"] the guns the soldiers hold: an AI-only copy of each stock gun tik
# (its stats, name and anims; eaprops.ai_gun_copy) on the player's converted European Assault gun of the same base -
# the mesh and its tiki-local fire clips come from `models/weapons/byo/setup/<stub>.txt` (the mod ships the base look,
# the converted gun pak overrides it). The NPC fire events are not decoded: the AI fires the disc gun's own clips.
# The map script hands every give through them (global/weapon.scr level.coop_discAiGun) and a dead man's gun becomes
# the player's disc gun on the ground (itemhandler.scr level.coop_discGunDrop). No EA Kar98 sniper exists: stock
AI_GUNS = {"mp40": ("models/weapons/mp40.tik", "mp40_ea"), "ppsh": ("models/weapons/ppsh_smg.tik", "ppsh_smg_ea"),
           "g43": ("models/weapons/g43.tik", "g43_ea"), "g43irons": ("models/weapons/coop_g43_irons.tik", "coop_g43_irons_ea"),
           "kar98": ("models/weapons/kar98.tik", "kar98_ea"), "mp44": ("models/weapons/mp44.tik", "mp44_ea"),
           "shotgun": ("models/weapons/shotgun.tik", "shotgun_ea"), "thompson": ("models/weapons/thompsonsmg.tik", "thompsonsmg_ea"),
           "m1": ("models/weapons/m1_garand.tik", "m1_garand_ea"), "bar": ("models/weapons/bar.tik", "bar_ea"),
           "mosin": ("models/weapons/mosin_nagant_rifle.tik", "mosin_nagant_rifle_ea"),
           "colt45": ("models/weapons/colt45.tik", "colt45_ea"), "bazooka": ("models/weapons/bazooka.tik", "bazooka_ea"),
           "nagant_sniper": ("models/weapons/nagant_sniper.tik", "nagant_sniper_ea"),
           "garand_scoped": ("models/weapons/garand_scoped.tik", "garand_scoped_ea"),
           "enfieldsniper": ("models/weapons/enfieldsniper.tik", "enfieldsniper_ea")}


AI_GUN_LEVELS = ("1_11",)     # the converted missions that use them (the others' paks stay byte-identical)


# [standins 2026-11-24, user "Original": the Germans' iron-sight Gewehr with the original's stats] the AI copy of a gun
# takes the disc NPC weapon's decoded numbers (eadefs EnemyWeaponType; [PROV] field readings, EA_PROGRESS gap 4):
# 50eb9816 = shot interval (s) -> firedelay, 32a20f02 = magazine -> clipsize (the AI reload count is the map script's
# level.coop_discAiClip, anim/reload.scr). Damage stays the tik's: the shots-to-kill parity (ea_hpScale, C56) is built
# on our 50 / 24 (eadefs NPC_AXIS), the disc's 30 would break it
AI_GUN_DISC = {"g43irons": "NpcWpn_Gewehr"}
# [wirewpn 2026-12-03, exact-audit EnemyWeaponType; FIDELITY C132] the German MP40 too (NpcWpn_mp40: 50eb9816 0.1 s in a
# burst, magazine 32), and both German guns now carry the disc bullet's per-hit damage against the PLAYER: Damage
# (ProjectileBulletType 1664515a, field name by CRC) x 750 / 100 (eaprops.PLAYER_HP_*; the disc player has 100, C47).
# Against another actor the copy keeps its old per-hit damage (level.coop_aiGunVsAi = old / new, aihandler.scr), so the
# C56 shots-to-kill parity of the partisans and squad is untouched. Only Germans fire these two at a player; the
# allies' PPSh copy carries no disc damage (it never hits a player). The Nemesis' NpcWpn_NEM_mp40 (40) shares the MP40
# copy and fires the Germans' 16 (DEVIATION, C132). EA_WEAPDMG=0: the tik's damage as before
AI_GUN_DISC["mp40"] = "NpcWpn_mp40"
AI_GUN_DMG = ("g43irons", "mp40")


def _ai_disc_stats(L, key):
    """-> {"firedelay": s, "clipsize": n} of the disc NPC weapon behind AI copy `key`, {} when not decodable"""
    if L is None or key not in AI_GUN_DISC:
        return {}
    import eadefs
    try:
        w = eadefs.read(L.stream)["EnemyWeaponType"].get(eadefs.crc(AI_GUN_DISC[key])) or {}
    except Exception:
        return {}
    out = {}
    # [trigrec6 2026-11-30] FireRate (dd5c06d9, name by CRC32) is the gun's cadence: a single-shot gun carries rounds per
    # MINUTE (NpcWpn_Gewehr 60 = one shot a second, the disc's 0.97 s SINGLESHOT clip), an automatic the rounds per
    # burst (NpcWpn_mp40 3, C71h) with 50eb9816 the in-burst spacing (mp40 0.1). 0.7.x read 50eb9816 (Gewehr 0.3) as
    # the rifle's shot interval: the Germans fired 3.3 shots / s and reloaded every 4-5 s (sndround8c). FIDELITY C80a
    fr_ = w.get(0xdd5c06d9)
    if isinstance(fr_, int) and 10 <= fr_ <= 1200:
        out["firedelay"] = round(60.0 / fr_, 3)
    elif isinstance(w.get(0x50eb9816), float) and 0.05 <= w[0x50eb9816] <= 2.0:
        out["firedelay"] = round(w[0x50eb9816], 3)
    if isinstance(w.get(0x32a20f02), int) and 1 <= w[0x32a20f02] <= 100:
        out["clipsize"] = w[0x32a20f02]
    import os
    if key in AI_GUN_DMG and os.environ.get("EA_WEAPDMG", "1") != "0":
        try:
            import eaprops
            bd = eadefs.bullet_damage(eadefs.read(L.stream), AI_GUN_DISC[key])
        except Exception:
            bd = None
        if bd and isinstance(bd[0], float) and bd[0] > 0:
            out["bulletdamage"] = round(bd[0] * eaprops.PLAYER_HP_COOP / eaprops.PLAYER_HP_DISC, 2)
    return out


def _ai_guns(level, mohaa_base, files, lines, log=print, L=None):
    if not mohaa_base or level not in AI_GUN_LEVELS:
        return 0
    import eaprops
    pre = "ea%s" % level.replace("_", "")
    n = 0
    for key, (tik, stub) in sorted(AI_GUNS.items()):
        raw = eaprops.effective_file(mohaa_base, tik)
        if not raw:
            log("eapack ai guns:", tik, "not in this install; stock")
            continue
        out = eaprops.ai_gun_copy(raw.decode("latin-1"), stub, "GENERATED on this PC by the European Assault converter: "
                                  "an AI-only copy of " + tik + " (this install's own) on the disc gun " + stub)
        if out is None:
            log("eapack ai guns:", tik, "has no plain setup block; stock")
            continue
        st = _ai_disc_stats(L, key)
        old_dmg = eaprops.tik_stat(out, "bulletdamage")
        # every mode's line ("sp / dm / realism firedelay", plain "clipsize"; [wirewpn] eaprops.disc_gun_stats, which
        # also leaves "<mode> secondary <key>" - the melee - alone)
        out, _n = eaprops.disc_gun_stats(out, st)
        nm = re.search(r'(?mi)^\s*name\s+"([^"]+)"', out)
        for n_ in sorted({nm.group(1), nm.group(1).lower()} if nm else ()):     # string keys are case-sensitive
            if st.get("clipsize"):
                lines.append('\tlevel.coop_discAiClip["%s"] = %d' % (n_, st["clipsize"]))
            if st.get("bulletdamage") and old_dmg:
                lines.append('\tlevel.coop_aiGunVsAi["%s"] = %s' % (n_, round(old_dmg / st["bulletdamage"], 4)))
        if st:
            log("eapack ai guns:", key, "the disc's", AI_GUN_DISC[key], st)
        rel = "models/weapons/coop_%s_%s.tik" % (pre, key)
        files[rel] = out.encode("latin-1")
        lines.append('\tlevel.ea_gun_tik["%s"] = "%s"' % (tik, rel))
        lines.append('\tlevel.ea_gun_pick["%s"] = "models/weapons/byo/%s.tik"' % (rel, stub))
        n += 1
    log("eapack ai guns: %d AI-only copies on the disc guns" % n)
    return n
