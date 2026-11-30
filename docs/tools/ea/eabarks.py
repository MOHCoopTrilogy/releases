"""[sndround8 2026-11-30] the original's AI speech barks and their grunt / death banks, by the XBE's own names.

DEFAULT.XBE builds every AI dialogue alias as "<voice>_<code>" (AIDialogue 0x2d880 -> sound event 0x145360; name table
at 0x31d060..0x31d2a0 in the memory image): voices UK_OFC UK_SGT GE_OFC RU_OFC RU_PAR RU_PARF UK_ROD GE_NEM US_OFC US_SGT
(the soldier's VoiceType crc at +0x2750 -> index 0..9), codes in table order (the event index the AI passes is 35 - the
position below: 0x17963 passes 22 = EKLD on a kill, 0x342d0 27 = GRN, 0xfbc99 0 / 1 = HITS / DETH on damage / death,
0x124f3d 35 = SquadFormUp, 0x1284b8 32 = RALY). Each alias is CRC32(name) in SOUND/Audio.ubr; its records are the
takes (a random one per play), streamed (str.ast, speech) or banked (scr.abk / L*.abk, grunts and death cries).

No level record names these events (exact audit gap 1 / 3: 'engine / AI driven'), so every take of every voice x code
the level's Audio.ubr carries is decoded on this PC into a pool sound/ea/<level>/bk_<name>_NN.wav, alias
ea<lvl>_bk_<name> (+ '#n' takes: MOHAA picks one of the aliases that start with the stem), and the map gets
level.ea_bark[<name>] = alias, level.ea_bark_n[<name>] = takes. The map hands them to coop_mod/aivoice.scr situations
(FIDELITY C89). EA_BARKS=0 = off."""
import os
import shutil
import struct
import subprocess
import tempfile
import wave
import zlib

VOICES = ["UK_OFC", "UK_SGT", "GE_OFC", "RU_OFC", "RU_PAR", "RU_PARF", "UK_ROD", "GE_NEM", "US_OFC", "US_SGT"]
CODES = ["SquadFormUp", "SquadHoldCover", "SquadForward", "RALY", "RNEG", "RPOS", "PFLK", "RFLK", "GRN", "EXCL", "IHIT",
         "RFIR", "SFIR", "EKLD", "RLOD", "ESPT", "DRCT", "SQHT", "PDWN", "UNDF", "MFWD", "FITH", "HELP", "PSHT", "MCAR",
         "MCRS", "MCIN", "YCHG", "YANG", "YSUR", "MONS", "LBTH", "CHKL", "COFF", "DETH", "HITS"]
# the non-speech sounds of the same name table that no level record plays (item 3): the body fall of a dying NPC
# (NPC_) and of the player (Mvmt_), per surface; kept only when the level's Audio.ubr has them. The stance foley
# (Mvmt_Stand2Prone ...) is left out: the mod has no stance-change hook to play it from (FIDELITY C89)
FOLEY = ["NPC_BodyFall_Lrg", "NPC_BodyFall_Med", "NPC_BodyFall_Sml", "Mvmt_BodyFall_Lrg", "Mvmt_BodyFall_Med",
         "Mvmt_BodyFall_Sml"]
SURF = ["", "_Snow"]      # the snow village; the _WoodSolid takes need a floor-surface test the script has not got (D)
# [sndround8 item 4] the player's own sound events by alias crc (DEFAULT.XBE switch 0x117220, table 0x117784; FIDELITY
# C81): case 24 = 888c6f7a, sent by the HUD hit indicator 0x16823a on each RISING edge of its flash (alpha byte over
# the threshold +0x95; the xemu run ea14 saw it every 1.33-1.52 s while the player took fire). Its 4 records are
# LAYERS played together (two samples, each twice: 100 % falloff 90 and 65 % falloff 0) -> one pre-mixed take.
PLAYER_LAYERED = {"PLEV24_HitFlash": 0x888c6f7a}
BANKFILE = {0x40000000: "scr.abk", 1: "L1.abk", 2: "L2.abk", 4: "L3.abk", 8: "L4.abk", 16: "L5.abk", 32: "L6.abk"}


def crc(s):
    return zlib.crc32(s.encode()) & 0xffffffff


def names():
    out = [v + "_" + c for v in VOICES for c in CODES]
    out += [f + s for f in FOLEY for s in SURF]
    return out


def _run(vgm, args):
    return subprocess.run([vgm] + args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          creationflags=(0x08000000 | 0x00000040) if os.name == "nt" else 0).returncode == 0


def _mono(path):
    """(mono int16 bytes, rate) of a decoded wav (channels averaged)"""
    import array
    with wave.open(path, "rb") as w:
        ch, rate, sw = w.getnchannels(), w.getframerate(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if sw != 2:
        return None, rate
    pcm = array.array("h", raw)
    if ch > 1:
        pcm = array.array("h", (sum(pcm[k:k + ch]) // ch for k in range(0, len(pcm) - ch + 1, ch)))
    return pcm.tobytes(), rate


def build(L, level, vgm, files, lines, log=print):
    if os.environ.get("EA_BARKS", "1") == "0" or not vgm:
        return 0
    import eadiscsfx
    import eavoice
    d = f"DATA/{level.split('_')[0]}/{level}/SOUND/"
    try:
        ubr = L.disc.read(d + "Audio.ubr")
        ast = L.disc.read(d + "str.ast")
    except Exception as e:
        log("eabarks: no sound data", e)
        return 0
    ev = eadiscsfx.ubr_events(ubr)
    mem = eavoice.ast_members(ast)
    tmp = tempfile.mkdtemp(prefix="eabark_")
    banks, cache = {}, {}
    lv = level.replace("_", "")

    def bankpath(bit):
        nm = BANKFILE.get(bit)
        if not nm:
            return None
        if nm not in banks:
            banks[nm] = None
            try:
                p = os.path.join(tmp, nm)
                with open(p, "wb") as f:
                    f.write(L.disc.read(d + nm))
                banks[nm] = p
            except Exception:
                pass
        return banks[nm]

    def take(r):
        k = (r["bank"], r["idx"])
        if k in cache:
            return cache[k]
        cache[k] = None
        dst = os.path.join(tmp, "t.wav")
        if os.path.exists(dst):
            os.remove(dst)
        ok = False
        if r["bank"] == 0x80000000:
            if r["idx"] < len(mem):
                off, sz, _nm = mem[r["idx"]]
                if sz > 0 and ast[off:off + 4] == b"SCHl":
                    src = os.path.join(tmp, "t.hab")
                    with open(src, "wb") as f:
                        f.write(ast[off:off + sz])
                    ok = _run(vgm, ["-o", dst, src])
        else:
            # a level-section bank mask (e.g. 0xa = L2 | L4): the take sits in whichever of those banks the level has
            for bit in sorted(b for b in BANKFILE if r["bank"] & b):
                p = bankpath(bit)
                if p and _run(vgm, ["-s", str(r["idx"] + 1), "-i", "-o", dst, p]) and os.path.exists(dst):
                    ok = True
                    break
        if ok and os.path.exists(dst):
            cache[k] = _mono(dst)
        return cache[k]

    ali, n_pool, n_take = [], 0, 0
    try:
        for name in names():
            recs = ev.get(crc(name))
            if not recs:
                continue
            seen, outs = set(), []
            for r in recs:
                if (r["bank"], r["idx"]) in seen:
                    continue
                seen.add((r["bank"], r["idx"]))
                t = take(r)
                if not t or not t[0]:
                    continue
                outs.append((t, r))
            if not outs:
                log("eabarks: nothing decoded for", name)
                continue
            stem = f"ea{lv}_bk_{name.lower()}"
            speech = name.split("_")[0] in ("UK", "GE", "RU", "US") and not name.endswith(("_DETH", "_HITS"))
            for i, ((pcm, rate), r) in enumerate(outs, 1):
                rel = f"sound/ea/{level}/bk_{name.lower()}_{i:02d}.wav"
                p = os.path.join(tmp, "o.wav")
                with wave.open(p, "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(rate)
                    w.writeframes(pcm)
                with open(p, "rb") as f:
                    files[rel] = f.read()
                v0, v1 = r["vmin"] / 100.0, r["vmax"] / 100.0
                p0, p1 = (r["pmin"] or 4096) / 4096.0, (r["pmax"] or 4096) / 4096.0
                mind = max(64, int(r["fstart"] * 48))
                maxd = max(mind + 256, int(r["fend"] * 48))
                an = stem if i == 1 else f"{stem}#{i}"
                # death cries and body falls on CHAN_AUTO: deathvox.scr::muteNativeVO stops channels 4 / 7 / 8 for 1 s
                chan = "dialog" if speech else ("voice" if name.endswith("_HITS") else "auto")
                ali.append(f'aliascache {an} {rel} soundparms {v0:.2f} {max(0.0, v1 - v0):.2f} {p0:.3f} '
                           f'{max(0.0, p1 - p0):.3f} {mind} {maxd} {chan} loaded maps "coop_ea"')
                n_take += 1
            lines.append(f'\tlevel.ea_bark["{name}"] = "{stem}"')
            lines.append(f'\tlevel.ea_bark_n["{name}"] = {len(outs)}')
            n_pool += 1
    finally:
        pass      # the temp folder (banks, takes) is removed after the player pools below
    try:
        for name, al in PLAYER_LAYERED.items():
            recs = ev.get(al)
            if not recs:
                continue
            import array
            mix, rate, done_ = None, None, set()
            for r in sorted(recs, key=lambda r: -r["vmax"]):
                if (r["bank"], r["idx"]) in done_:
                    continue
                done_.add((r["bank"], r["idx"]))
                t = take(r)
                if not t or not t[0]:
                    continue
                pcm = array.array("h", t[0])
                if rate is None:
                    rate, mix = t[1], [0] * len(pcm)
                if t[1] != rate:
                    continue
                if len(pcm) > len(mix):
                    mix += [0] * (len(pcm) - len(mix))
                v = r["vmax"] / 100.0
                for k_, x in enumerate(pcm):
                    mix[k_] += x * v
            if not mix:
                continue
            pk = max(1.0, max(abs(x) for x in mix) / 29000.0)
            out = array.array("h", (int(x / pk) for x in mix))
            rel = f"sound/ea/{level}/bk_{name.lower()}_01.wav"
            p = os.path.join(tmp, "o.wav")
            with wave.open(p, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(out.tobytes())
            with open(p, "rb") as f:
                files[rel] = f.read()
            stem = f"ea{lv}_bk_{name.lower()}"
            ali.append(f'aliascache {stem} {rel} soundparms 1.0 0.0 1.0 0.0 64 320 voice loaded maps "coop_ea"')
            lines.append(f'	level.ea_bark["{name}"] = "{stem}"')
            n_pool += 1
            n_take += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if ali:
        files[f"ubersound/ea_{level}_barks.scr"] = ("// GENERATED on this PC by the European Assault converter from the "
                                                    "player's own disc (eabarks.py)\n" + "\n".join(ali) + "\n").encode()
    log(f"eabarks: {n_pool} pools, {n_take} takes")
    return n_pool
