#!/usr/bin/env python3
r"""[squadatk 2026-12-01, user: "Preferably your character's lips move to these commands too"] face clips for the player's
own squad-order shouts. Stock talking is face MORPH channels in the dialogue .skc (JAW_open-open, VISEME_*, MOUTH_*,
weight 0..100 in the first float), played in an animation slot over the body; the third-person player models carry the
same human heads (models/human/heads/head*.skd), so a clip of those channels moves a player's mouth (game.dll
coop_playertalk plays it in the player's free slot 12, coop_mod/sqlip.scr).
For each sound/coop/squad/<name>.wav: the RMS envelope at 20 Hz, read 40 ms ahead of the clip time (the mouth leads the
audio), a fast-attack / slower-release smoother, a silence gate; JAW_open-open = envelope (max 85), VISEME_Oat on the
loud vowels (rounding, max 45), MOUTH_smile_open a touch on the attacks; the last two frames closed.
    python docs/tools/gen_squad_talk.py <mod root>
Out: models/human/animation/coop_talk/<name>.skc (SKAN v13 uncompressed, morph channels only) and prints the anims_shared
lines (coop_talk_<name>). Our own data, made from the user's own lines."""
import array
import audioop
import glob
import os
import struct
import sys
import wave

FT = 0.05          # 20 Hz
LEAD = 0.04        # the mouth leads the sound
CH = ["JAW_open-open", "VISEME_Oat", "MOUTH_smile_open"]


def envelope(path):
    w = wave.open(path)
    sr, n = w.getframerate(), w.getnframes()
    fr = w.readframes(n)
    w.close()
    a = array.array("h", fr)
    win = int(sr * 0.03)
    out = []
    t = 0.0
    dur = n / sr
    while t < dur + 2 * FT:
        c = int((t + LEAD) * sr)
        seg = a[max(0, c - win // 2):max(0, c + win // 2)]
        out.append(audioop.rms(seg.tobytes(), 2) if len(seg) > 8 else 0)
        t += FT
    pk = max(out) or 1
    env = [v / pk for v in out]
    # smoother: fast attack (0.7), slower release (0.35); a gate under 0.12
    sm, s = [], 0.0
    for v in env:
        v = 0.0 if v < 0.12 else (v - 0.12) / 0.88
        k = 0.7 if v > s else 0.35
        s = s + (v - s) * k
        sm.append(s)
    sm[-2:] = [0.0, 0.0]  # closed at the end
    return sm


def skc(frames):
    nc, nf = len(CH), len(frames)
    ofs_data = 48 + 48 * nf
    ofs_names = ofs_data + 16 * nc * nf
    total = ofs_names + 32 * nc
    head, data = [], bytearray()
    for f, vals in enumerate(frames):
        head.append(struct.pack("<3f3ff3ffi", -16.0, -16.0, 0.0, 16.0, 16.0, 96.0, 64.0, 0.0, 0.0, 0.0, 0.0,
                                ofs_data + 16 * nc * f))
        for v in vals:
            data += struct.pack("<4f", v, 0.0, 0.0, 0.0)
    names = b"".join(c.encode().ljust(32, b"\0") for c in CH)
    hdr = struct.pack("<4s3if3ff3i", b"SKAN", 13, 0, total, FT, 0.0, 0.0, 0.0, 0.0, nc, ofs_names, nf)
    return hdr + b"".join(head) + bytes(data) + names


def main():
    mod = sys.argv[1] if len(sys.argv) > 1 else "hzm-mohaa-coop-mod"
    out = os.path.join(mod, "models", "human", "animation", "coop_talk")
    os.makedirs(out, exist_ok=True)
    lines = []
    for p in sorted(glob.glob(os.path.join(mod, "sound", "coop", "squad", "*.wav"))):
        name = os.path.splitext(os.path.basename(p))[0]
        env = envelope(p)
        frames = []
        prev = 0.0
        for e in env:
            jaw = 85.0 * e
            oat = 45.0 * max(0.0, (e - 0.55) / 0.45)
            smile = 20.0 * max(0.0, e - prev - 0.15) / 0.85
            frames.append((round(jaw, 1), round(oat, 1), round(min(20.0, smile * 3), 1)))
            prev = e
        open(os.path.join(out, name + ".skc"), "wb").write(skc(frames))
        lines.append("\tcoop_talk_%s\t\tcoop_talk/%s.skc" % (name, name))
        print(name, len(frames), "frames, open %.0f%%" % (100.0 * sum(1 for f in frames if f[0] > 10) / len(frames)))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
