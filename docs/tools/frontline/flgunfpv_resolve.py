"""where the stock shaders of the four guns come from (search order of a com_target_game 2 client: main < mainta < maintt,
basepath < homepath, pak name order) and every definition of each shader name"""
import sys, os, zipfile, re, glob, json
GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
HOME = r"H:\hzm_work\int110\run110\home"
order = []
for gd in ("main", "mainta", "maintt"):
    for root in (GOG, HOME):
        order += sorted(glob.glob(os.path.join(root, gd, "*.pk3")), key=lambda p: os.path.basename(p).lower())
NAMES = [n.lower() for n in sys.argv[1:]]
found = {n: [] for n in NAMES}
imgs = {}
for prio, pk in enumerate(order):
    try:
        z = zipfile.ZipFile(pk)
    except Exception:
        continue
    for e in z.namelist():
        el = e.lower()
        if el.startswith("scripts/") and el.endswith(".shader"):
            t = z.read(e).decode("latin-1")
            t2 = re.sub(r"//[^\n]*", "", t)
            for m in re.finditer(r"(?m)^\s*([^\s{}]+)\s*\{", t2):
                nm = m.group(1).lower()
                if nm in found:
                    # grab the balanced block
                    i = m.end() - 1; d = 0
                    for j in range(i, len(t2)):
                        d += t2[j] == "{"; d -= t2[j] == "}"
                        if d == 0:
                            break
                    found[nm].append((prio, os.path.basename(pk), e, t2[m.start():j + 1].strip()))
        if el.startswith("textures/models/weapons/") or el.startswith("textures/coop") is False and False:
            pass
        if (el.startswith("textures/models/weapons/") or el.startswith("models/weapons/")) and el.rsplit(".", 1)[-1] in ("tga", "jpg", "dds"):
            imgs.setdefault(el.rsplit(".", 1)[0], []).append((prio, os.path.basename(pk), e, z.getinfo(e).file_size))
out = {}
for n, L in found.items():
    print("=====", n, len(L), "definitions")
    for prio, pk, e, body in L[-3:]:
        print("  ", prio, pk, e)
    if L:
        print(L[-1][3])
        maps = re.findall(r"(?i)\b(?:map|clampmap|animmap\s+\S+)\s+(\S+)", L[-1][3])
        for mp in maps:
            b = mp.lower().rsplit(".", 1)[0]
            print("   image", mp, "->", imgs.get(b, [])[-4:])
        out[n] = dict(defs=[(p, k, e) for p, k, e, _ in L], body=L[-1][3], images={m: imgs.get(m.lower().rsplit(".", 1)[0], []) for m in maps})
json.dump(out, open(r"H:\hzm_work\flgerguns\fpv\resolve.json", "w"), indent=1)
