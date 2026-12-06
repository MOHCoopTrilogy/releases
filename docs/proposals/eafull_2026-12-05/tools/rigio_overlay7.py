"""eafull r7: a test pak = the eafull converted pak with the r7 converter's changed character files (tikis, new / changed
.skc) and the data script with the rig entry / exit lines added after the level.ea_icsPose lines."""
import zipfile, pickle, shutil, os, re
SRC = r"H:/hzm_work/eafull/audit/trace/zzzz_coop_ea_1_11.pk3"
DST = r"H:\hzm_work\eafull\run\paks\zzzz_coop_ea_1_11_eafull_r7.pk3"
files = pickle.load(open(r"H:\hzm_work\eafull\tools\rigio_out\files.pkl", "rb"))
lines = open(r"H:\hzm_work\eafull\tools\rigio_out\lines.txt").read().split("\n")
rig = [l for l in lines if "ea_rigIo" in l]
zi = zipfile.ZipFile(SRC)
names = {i.filename: i for i in zi.infolist()}
changed = {}
for fn, b in files.items():
    if fn not in names or zi.read(fn) != b:
        changed[fn] = b
print("changed / new character files:", len(changed), sorted(changed)[:12])
ds = [n for n in names if n.endswith("_data.scr")]
print("data scripts", ds)
dname = ds[0]
d = zi.read(dname).decode("latin-1")
nl = "\r\n" if "\r\n" in d else "\n"
assert "ea_rigIo" not in d
m = list(re.finditer(r"\tlevel\.ea_icsPose\[[^\n]*\n", d))
at = m[-1].end()
d = d[:at] + nl.join(rig).replace("\n", nl) + nl + d[at:]
with zipfile.ZipFile(DST, "w", zipfile.ZIP_DEFLATED) as zo:
    for i in zi.infolist():
        if i.filename in changed or i.filename == dname:
            continue
        zo.writestr(i, zi.read(i.filename))
    for fn, b in changed.items():
        zo.writestr(fn, b)
    zo.writestr(dname, d.encode("latin-1"))
print("wrote", DST, os.path.getsize(DST))
