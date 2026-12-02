#!/usr/bin/env python3
r"""[squadatk 2026-12-01] the user's own squad-order shouts -> the mod's voice format (the alias file
ubersound/coop_squadvox.scr coop_sqv_my_<order>_<take>; the file names say the order). Binary assets are not in git (hzm-mohaa-coop-mod/.gitignore): run this
into the mod tree before build.ps1.
    python docs/tools/gen_squad_atk_voice.py <dir with the user's mp3s> <mod root>
Out: sound/coop/squad/<name>.wav (MAP below), 22.05 kHz 16-bit mono (the stock MP voice takes' format), peak -0.5 dBFS (the
stock takes peak at full scale; -0.5 dB keeps any resampler overshoot from clipping). Needs ffmpeg on PATH."""
import audioop
import os
import subprocess
import sys
import tempfile
import wave

src, mod = sys.argv[1], sys.argv[2]
out = os.path.join(mod, "sound", "coop", "squad")
os.makedirs(out, exist_ok=True)
# the user's file -> ours (moveitgo_2 = moveitgo_1 and holdhere = hold_here byte for byte: used once)
MAP = {"attack_order_1": "attack_order_1", "attack_order_2": "attack_order_2", "attack_order_3": "attack_order_3", "attack_order_4": "attack_order_4",
       "moveitgo_1": "move_moveitgo", "moveout": "move_moveout", "cover": "cover_takecover", "digin": "cover_digin",
       "fallin": "follow_fallin", "onme": "follow_onme", "holdpos": "hold_holdpos", "hold_here": "hold_holdhere"}
for name, outname in MAP.items():
    tmp = os.path.join(tempfile.gettempdir(), "sqvox_%s.wav" % name)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(src, name + ".mp3"), "-ac", "1", "-ar", "22050",
                    "-sample_fmt", "s16", tmp], check=True)
    w = wave.open(tmp)
    fr = w.readframes(w.getnframes())
    w.close()
    os.remove(tmp)
    pk = audioop.max(fr, 2)
    fr = audioop.mul(fr, 2, 30900.0 / pk if pk else 1.0)
    o = wave.open(os.path.join(out, outname + ".wav"), "wb")
    o.setnchannels(1)
    o.setsampwidth(2)
    o.setframerate(22050)
    o.writeframes(fr)
    o.close()
    print("%s.wav peak %d -> %d, %.2f s" % (outname, pk, audioop.max(fr, 2), len(fr) / 2 / 22050.0))
