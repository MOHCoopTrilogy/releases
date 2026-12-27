r"""Release gate: does the player really load what this release changed?  (v1.10.111: anims_shared.txt was changed in git and
packed, but a later pak carried the old copy and won; v1.10.113 ran this as shadow113.py + art113.py)

    pak_shadow.py check <pak or folder>...   [--mod DIR] [--since COMMIT]
    pak_shadow.py stamp <version>            [--mod DIR]      record the mod commit that shipped (publish_release.ps1)

For every file the mod changed since the last release (docs/tools/shipped_mod.json): the pak the engine takes it from (the
last one by name that holds it) must hold the bytes of the mod's HEAD. A pak named later in the list replaces one of the same
name before it, so give the player's present folder first and the new paks after it. Files the mod deleted that a pak still
ships are printed, not failed (another pak may rightly own the name). Exit 1 = a changed file is in no pak, or another version wins."""
import glob
import json
import os
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
STAMP = os.path.join(HERE, "shipped_mod.json")
NOT_PACKED = ("docs/", "_research/", ".", "README.md")          # never part of a pak (README.md: the page of the repository)


def git(mod, *a):
    r = subprocess.run(["git", "-C", mod] + list(a), capture_output=True)
    if r.returncode:
        raise SystemExit("pak_shadow: git %s: %s" % (" ".join(a[:2]), r.stderr.decode("latin-1").strip()))
    return r.stdout


class Blobs:
    """the files of HEAD through one git process (one 'git show' per file took ten minutes for the 12,000 files of v1.10.114)"""
    def __init__(self, mod): self.p = subprocess.Popen(["git", "-C", mod, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    def __call__(self, f):
        self.p.stdin.write(("HEAD:%s\n" % f).encode("utf-8")); self.p.stdin.flush()
        h = self.p.stdout.readline().split()
        if len(h) != 3 or h[1] != b"blob": raise SystemExit("pak_shadow: git has no HEAD:" + f)
        d = self.p.stdout.read(int(h[2])); self.p.stdout.read(1); return d


def norm(b):
    return b.replace(b"\r\n", b"\n")


def main():
    a, mod, since, pos = sys.argv[1:], os.path.join(HERE, "..", "..", "hzm-mohaa-coop-mod"), None, []
    while a:
        x = a.pop(0)
        if x == "--mod":
            mod = a.pop(0)
        elif x == "--since":
            since = a.pop(0)
        else:
            pos.append(x)
    if len(pos) < 2 or pos[0] not in ("check", "stamp"):
        raise SystemExit(__doc__)
    if pos[0] == "stamp":
        c = git(mod, "rev-parse", "HEAD").decode().strip()
        with open(STAMP, "w", newline="\n") as f:
            f.write(json.dumps({"version": pos[1], "mod_commit": c}, indent=1) + "\n")
        print("pak_shadow: %s shipped from mod %s" % (pos[1], c[:9]))
        return 0
    since = since or json.load(open(STAMP))["mod_commit"]
    paks = {}
    for p in pos[1:]:
        found = glob.glob(os.path.join(glob.escape(p), "*.pk3")) if os.path.isdir(p) else [p]
        if not found or not os.path.exists(found[0]):
            raise SystemExit("pak_shadow: no pak at %s" % p)
        for f in found:
            paks[os.path.basename(f).lower()] = f
    win, zips = {}, {}
    for n in sorted(paks):
        zips[n] = zipfile.ZipFile(paks[n])          # an unreadable pak must stop the gate, not be skipped
        for x in zips[n].namelist():
            win[x.lower()] = (n, x)
    bad, cnt, total = [], {}, 0
    blob = Blobs(mod)
    for line in git(mod, "-c", "core.quotepath=off", "diff", "--name-status", "--no-renames", since, "HEAD").decode("utf-8").splitlines():
        st, f = line.split("\t", 1)
        if f.startswith(NOT_PACKED):
            continue
        w = win.get(f.lower())
        if st == "D":
            if w:
                print("  note: deleted in the mod, still in %s: %s" % (w[0], f))
            continue
        total += 1
        if not w:
            bad.append("%s: in no pak" % f)
        elif norm(zips[w[0]].read(w[1])) != norm(blob(f)):
            bad.append("%s: the player gets another version, from %s" % (f, w[0]))
        else:
            cnt[w[0]] = cnt.get(w[0], 0) + 1
    print("pak_shadow: %d changed files since %s, %d paks, %s" % (total, since[:9], len(paks), cnt))
    for b in bad:
        print("  FAIL " + b)
    print("pak_shadow: " + ("FAIL %d" % len(bad) if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
