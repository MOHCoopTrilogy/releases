#!/usr/bin/env python3
"""scope_table_check.py - every gun with a scope on its model has a scope row, and no gun without one has.

    python docs/tools/scope_table_check.py "<game folder>" [--engine DIR]       # exit 1: at least one gun is wrong

The game folder is read only. Its newest copy of every models/weapons/*.tik is taken, docs/tools/assets/wpnfix on top (that pak
wins over all others). A gun is SCOPED when its tik has a `zoom` value (binoculars and the camera items are not guns). For each
one the engine must know an optic (cg_hzmscope.c, by the weapon name without its suffix) and hold a scope row of its own mesh
(cg_adssights_scope.h, directly or through cg_adssights_alias.h). A gun WITHOUT `zoom` must have neither. Rows of one mesh must
sit at one place: two tiks with different meshes and the same row are reported (the G98 aimed with the Kar98 row until 1.10.114).
"""
import collections, glob, os, re, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
NOT_GUNS = ("binocular", "bombing run", "camera")


def tiks(game):
    out = {}
    for d in ("main", "mainta", "maintt"):
        for p in sorted(glob.glob(os.path.join(game, d, "*.pk3")), key=lambda p: os.path.basename(p).lower()):
            try:
                z = zipfile.ZipFile(p)
            except zipfile.BadZipFile:
                continue
            for i in z.namelist():
                l = i.lower()
                if l.startswith("models/weapons/") and l.endswith(".tik") and l.count("/") == 2:
                    out[l] = z.read(i).decode("latin-1")
    for p in glob.glob(os.path.join(HERE, "assets", "wpnfix", "models", "weapons", "*.tik")):
        out["models/weapons/" + os.path.basename(p).lower()] = open(p, encoding="latin-1").read()
    return out


def main():
    eng = sys.argv[sys.argv.index("--engine") + 1] if "--engine" in sys.argv else os.path.join(HERE, "..", "..", "openmohaa-hzm")
    rd = lambda f: open(os.path.join(eng, "code", "cgame", f), encoding="latin-1").read()
    hs = rd("cg_hzmscope.c")
    optics = set(re.findall(r'\{"([^"]+)",\s+HO_', hs))
    irons = set(re.findall(r'Q_stricmp\(wpn, "([^"]+)"\)', hs.split("CG_HzmScopeIronVariant(const char *wpn)")[1].split("}")[0]))
    rows = {a.lower(): b for a, b in re.findall(r'\{"(models[^"]+)", "[^"]*", (\{[^}]*\}, \{[^}]*\})', rd("cg_adssights_scope.h"))}
    iron = {a.lower() for a in re.findall(r'\{"(models[^"]+)"', rd("cg_adssights.h"))}
    alias = {a.lower(): b.lower() for a, b in re.findall(r'\{"(models[^"]+)",\s*"(models[^"]+)"', rd("cg_adssights_alias.h"))}
    bad, n, place = [], 0, collections.defaultdict(set)
    for k, t in sorted(tiks(sys.argv[1]).items()):
        t = re.sub(r"//[^\n]*", "", t)
        name = re.search(r'^\s*name\s+"?([^"\n]+)"?', t, re.M | re.I)
        if not name or any(w in name.group(1).lower() for w in NOT_GUNS):
            continue
        name = name.group(1).strip()
        zoom = bool(re.search(r"^\s*(?:\w+\s+)?zoom\s+\d", t, re.M | re.I))
        optic = name not in irons and re.sub(r"\s*\([^)]*\)\s*$", "", name) in optics
        a = alias.get(k, k)
        mesh = "/".join(m.group(1).lower() if m else "" for m in (re.search(r"^\s*%s\s+(\S+)" % w, t, re.M | re.I) for w in ("path", "skelmodel")))
        if zoom:
            n += 1
            if not optic: bad.append("%s: scope on the model, no optic for '%s'" % (k, name))
            if a not in rows: bad.append("%s: scope on the model, no scope row" % k)
            else: place[rows[a]].add(mesh)
        else:
            if optic: bad.append("%s: no scope, but '%s' gets an optic" % (k, name))
            if a in rows: bad.append("%s: no scope, but it has a scope row" % k)
            if name in irons and a not in iron: bad.append("%s: no iron sight row" % k)
    for r, m in place.items():
        if len(m) > 1: print("note: one row, several meshes:", r, sorted(m))
    print("\n".join(bad)); print("%d scoped guns, %d wrong" % (n, len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
