"""Put the mod branch's disc-gun bodies (models/weapons/byo/body/*.txt) into zzzzzzzzzzzzz_coop_stress.pk3.

WHY. Release builds run with HZM_SPLIT_TEX=1 and copy the SHIPPED assets_tey pak back, so a changed file under models/
never reaches players by itself (TRAPS: gunsync bodies in v1.10.99, the melee / switch sounds of v1.10.102, bug-13207).
coop_stress sorts after tey and wins, so the bodies ship here. Every other member is copied with its bytes unchanged.

    python docs/tools/apply_stress_bodies.py --mod <mod tree> --src <shipped stress pak> --out <new pak>
"""
import argparse
import os
import zipfile

REL = "models/weapons/byo/body"
EXTRA = ["models/player/base/anims_shared.txt", "models/static/coop_para_canopy.tik",
         "models/static/coop_para_canopy/coop_para_canopy.skd", "models/static/coop_para_canopy/coop_para_canopy.skc"]  # the player clip list: t1l1 canopy poses (2026-12-13)
STAMP = (2026, 12, 12, 0, 0, 0)

ap = argparse.ArgumentParser()
ap.add_argument("--mod", required=True)
ap.add_argument("--src", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
if os.path.abspath(a.src).lower() == os.path.abspath(a.out).lower():
    raise SystemExit("--out must differ from --src")

norm = lambda b: b.replace(b"\r\n", b"\n")  # noqa: E731
d = os.path.join(a.mod, *REL.split("/"))
new = {}
for f in sorted(os.listdir(d)):
    if f.lower().endswith(".txt"):
        data = open(os.path.join(d, f), "rb").read()
        if not data.strip(b"\0 \r\n\t"):
            raise SystemExit("empty or NUL-filled body: " + f)
        new[(REL + "/" + f).lower()] = (REL + "/" + f, data)
for rel in EXTRA:
    data = open(os.path.join(a.mod, *rel.split("/")), "rb").read()
    if not data.strip(b"\0 \r\n\t"):
        raise SystemExit("empty or NUL-filled file: " + rel)
    new[rel.lower()] = (rel, data)

zin = zipfile.ZipFile(a.src)
same = changed = added = 0
with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as zout:
    for i in zin.infolist():
        data = zin.read(i)
        hit = new.pop(i.filename.lower(), None)
        zi = zipfile.ZipInfo(i.filename, i.date_time)
        zi.compress_type, zi.external_attr = i.compress_type, i.external_attr
        if hit and norm(hit[1]) != norm(data):
            data, zi.date_time = hit[1], STAMP
            changed += 1
            print("changed", i.filename)
        else:
            same += 1
        zout.writestr(zi, data)
    for rel, data in new.values():
        zi = zipfile.ZipInfo(rel, STAMP)
        zi.compress_type = zipfile.ZIP_DEFLATED
        zout.writestr(zi, data)
        added += 1
        print("added", rel)
print("same", same, "changed", changed, "added", added)
