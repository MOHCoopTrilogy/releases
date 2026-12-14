"""eafull r9 (C334): the r9 test pak = the r8 pak with the Panzer files of the r9 converter (run/pz9) replaced / added.
The props shader file carries the other prop builders' shaders too: the r8 file + the new tread shader only."""
import zipfile, os
SRC = r"H:\hzm_work\eafull\run\paks\zzzz_coop_ea_1_11_eafull_r8.pk3"
DST = r"H:\hzm_work\eafull\run\paks\zzzz_coop_ea_1_11_eafull_r9.pk3"
PZ = r"H:\hzm_work\eafull\run\pz9"
NL = chr(10)
new = {}
for root, _, fs in os.walk(PZ):
    for f in fs:
        p = os.path.join(root, f)
        new[os.path.relpath(p, PZ).replace("\\", "/")] = open(p, "rb").read()
zi = zipfile.ZipFile(SRC)
old = set(zi.namelist())
SH = "scripts/ea_1_11_props.shader"
t = new[SH].decode("latin-1")
i = t.index("ea_1_11_pz_005_tread")
blk = t[i:t.index(NL + "}" + NL, i) + 3]
new[SH] = (zi.read(SH).decode("latin-1").rstrip(NL) + NL + NL + blk).encode("latin-1")
ch = [n for n in new if n not in old or zi.read(n) != new[n]]
print("changed / new", len(ch), sorted(ch))
with zipfile.ZipFile(DST, "w", zipfile.ZIP_DEFLATED) as zo:
    for i_ in zi.infolist():
        if i_.filename in new:
            continue
        zo.writestr(i_, zi.read(i_.filename))
    for n, b in new.items():
        zo.writestr(n, b)
print("wrote", DST, os.path.getsize(DST))
