"""Which committed mod assets do NOT reach players? For every tracked file under the asset dirs of the mod branch, compare its
content with the copy the engine would load from the release pak set (last-sorted pak wins). Read only.

    python -I docs/tools/effective_pak_audit.py <mod worktree> <new paks dir> <out.tsv>

Rows whose commit is NEWER than the last release are changes that would not reach players; older rows are mostly
deliberate override paks (stress / fixes / wpnfix / scopeglass / burn)."""
import collections, glob, os, subprocess, sys, zipfile, zlib

MOD = sys.argv[1]   # mod branch worktree
GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest\maintt"
NEW = sys.argv[2]   # the release's new paks
DIRS = ("models/", "textures/", "gfx/", "env/", "sound/", "scripts/", "ubersound/", "maps/", "global/", "coop_mod/", "ui/", "anim/", "gags/")
TEXT = (".txt", ".tik", ".scr", ".shader", ".urc", ".cfg", ".st", ".inc")


def key(s):
    return [ord("/") if c in "\\:" else ord(c.lower()) for c in s]


paks = {os.path.basename(p): p for p in glob.glob(os.path.join(GOG, "*.pk3"))}
paks.update({os.path.basename(p): p for p in glob.glob(os.path.join(NEW, "*.pk3"))})
win = {}
for name in sorted(paks, key=key):
    z = zipfile.ZipFile(paks[name])
    for i in z.infolist():
        if not i.filename.endswith("/"):
            win[i.filename.replace("\\", "/").lower()] = (name, i.CRC, i.filename)

files = subprocess.run(["git", "ls-files", "-z"], cwd=MOD, capture_output=True).stdout.decode("utf-8", "replace").split("\0")
zs = {}
stale, missing, ok = collections.defaultdict(list), [], 0
for f in files:
    if not f.lower().startswith(DIRS):
        continue
    p = os.path.join(MOD, f)
    if not os.path.isfile(p):
        continue
    w = win.get(f.lower())
    if w is None:
        missing.append(f)
        continue
    a = open(p, "rb").read()
    if zlib.crc32(a) & 0xFFFFFFFF == w[1]:
        ok += 1
        continue
    if f.lower().endswith(TEXT):
        z = zs.setdefault(w[0], zipfile.ZipFile(paks[w[0]]))
        if z.read(w[2]).replace(b"\r\n", b"\n") == a.replace(b"\r\n", b"\n"):
            ok += 1
            continue
    stale[w[0]].append(f)
print("paks", len(paks), "ok", ok, "missing", len(missing), "differ", sum(map(len, stale.values())))
out = open(sys.argv[3], "w", encoding="utf-8")
for n, fs in stale.items():
    d = collections.Counter(os.path.dirname(x) for x in fs)
    print("DIFFER", n, len(fs), d.most_common(8))
    for f in fs:
        last = subprocess.run(["git", "log", "-1", "--format=%h %ad %s", "--date=short", "--", f], cwd=MOD, capture_output=True).stdout.decode("utf-8", "replace").strip()
        out.write("%s\t%s\t%s\n" % (n, f, last))
for f in missing:
    out.write("MISSING\t%s\t\n" % f)
print("MISSING dirs", collections.Counter("/".join(x.split("/")[:3]) for x in missing).most_common(20))
