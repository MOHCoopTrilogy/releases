"""ea_add_decoded.py - add more European Assault 1_11 fire systems to ../eafire/ea_1_11_fire_decoded.json, as NUMBERS ONLY
(the converted emitter blocks of the player's own BYO pak, read locally; no texture, no disc file is copied).

    python ea_add_decoded.py <converted ea_1_11 pk3> rooffire_01 [strawrooffirec_01 ...]

Each block keeps the keys gen_eafire_tiks.block() reads (the tik lines verbatim) plus tex / shape / blend / fps taken
from the sprite name and its shader (animMap rate). Entry name = the package name minus its `_01` suffix.
"""
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEC = os.path.join(HERE, "..", "eafire", "ea_1_11_fire_decoded.json")


def main():
    pk, names = sys.argv[1], sys.argv[2:]
    z = zipfile.ZipFile(pk)
    sh = z.read("scripts/ea_1_11_fx.shader").decode("latin-1")
    dec = json.load(open(DEC))
    for nm in names:
        s = z.read("models/emitters/ea_1_11_rus1_%s_1.tik" % nm).decode("latin-1")
        ent = {}
        for i, m in enumerate(re.finditer(r"originemitter (\w+)\s*\((.*?)\n\s*\)", s, re.S)):
            b = {}
            for ln in m.group(2).splitlines():
                ln = ln.strip()
                if not ln:
                    continue
                if ln.startswith("convfx "):
                    p = ln.split(None, 2)
                    b["convfx " + p[1]] = p[2] if len(p) > 2 else ""
                    continue
                p = ln.split(None, 1)
                if p[0] == "model":
                    mm = re.match(r"ea_1_11_fx_([0-9a-f]+)_(\d+x\d+)_([ab])\d*\.spr", p[1])
                    b["tex"], b["shape"], b["blend"] = mm.group(1), mm.group(2), mm.group(3)
                    shm = re.search(r"\n%s\s*\{.*?animMap ([0-9.]+)" % re.escape(p[1][:-4]), sh, re.S)
                    if shm:
                        b["fps"] = float(shm.group(1))
                    continue
                b[p[0]] = p[1] if len(p) > 1 else ""
            # gen_eafire_tiks.block() writes the model line right after spawnrate: keep spawnrate first
            ent["e%d" % i] = dict([("spawnrate", b.pop("spawnrate"))] + list(b.items()))
        key = re.sub(r"_01$", "", nm)
        dec[key] = ent
        print(key, len(ent), "emitters")
    json.dump(dec, open(DEC, "w"), indent=1)


if __name__ == "__main__":
    main()
