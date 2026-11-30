"""pak_diff.py <a.pk3> <b.pk3> [--show N] - member-by-member byte check of two converter outputs (the FIDELITY rule:
a converter change must alter only what it claims). Prints counts, the members only on one side, every changed
member, and for text members the changed lines (first N per member)."""
import difflib
import hashlib
import sys
import zipfile

a, b = sys.argv[1], sys.argv[2]
show = int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 6
za, zb = zipfile.ZipFile(a), zipfile.ZipFile(b)
na, nb = set(za.namelist()), set(zb.namelist())
print("members %d / %d, only in A %d, only in B %d" % (len(na), len(nb), len(na - nb), len(nb - na)))
for n in sorted(na ^ nb):
    print("  only in %s: %s" % ("A" if n in na else "B", n))
same = changed = 0
for n in sorted(na & nb):
    x, y = za.read(n), zb.read(n)
    if x == y:
        same += 1
        continue
    changed += 1
    print("CHANGED %s (%d -> %d bytes)" % (n, len(x), len(y)))
    if n.lower().endswith((".tik", ".shader", ".scr", ".cfg", ".txt", ".json")):
        d = [l for l in difflib.unified_diff(x.decode("latin-1").splitlines(), y.decode("latin-1").splitlines(), lineterm="", n=0)
             if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        for l in d[:show]:
            print("    " + l)
        if len(d) > show:
            print("    ... %d more changed lines" % (len(d) - show))
print("identical %d, changed %d" % (same, changed))
