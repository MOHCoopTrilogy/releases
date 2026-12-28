#!/usr/bin/env python3
r"""check_asset_refs.py - every image a shipped shader / .tik / .urc names must exist in some pak.

Why (bug-13477, v1.10.107): coop_limbcap.tga and coop_limbwet.tga, the dismember stump-cap images, were never committed -
the mod's .gitignore has *.TGA, the branch force-added its .tga files one by one and missed those two, and nothing in the
build looks inside a shader. The gore smoke caught it only because R_FindImageFile printed a warning. This checker reads
the paks the way the engine will see them and lists every reference that resolves to nothing.

What it checks (subjects = the effective copy, last pak wins, of every .shader / .tik / .urc inside the SUBJECT paks):
  shader stages   map / clampmap / animmap frames (not $lightmap / $whiteimage / *-prefixed engine images)
  .tik            surface <s> shader <x>: x is a shader name defined anywhere, or an image (relative to the tik's path)
  .urc            any *shader <x> keyword (shader, hovershader, pressedshader, ...): a shader name or an image
An image resolves if any pak (subjects + resolver dirs) holds the same stem as .tga / .jpg / .jpeg / .dds / .png
(case-insensitive; the engine swaps the extension). qer_editorimage is editor-only and is not checked.

usage:
  check_asset_refs.py --subject <pak or dir> [...] --resolve <pak or dir> [...] [--known known.json] [--write-known known.json]
    exit 1 if a reference resolves nowhere and is not in --known (pre-existing misses, e.g. stock shaders' own holes).
  The release preflight (publish_release.ps1) runs it on the mod tree + the GOG main / mainta / maintt dirs with
  docs/tools/asset_refs_known.json.
"""
import argparse, hashlib, json, os, re, sys, zipfile

IMG_EXT = (".tga", ".jpg", ".jpeg", ".dds", ".png")
TEXT_EXT = (".shader", ".tik", ".urc")


def paks_of(p):
    if os.path.isdir(p):
        return sorted(os.path.join(p, n) for n in os.listdir(p) if n.lower().endswith(".pk3"))
    return [p]


def stem(path):
    p = path.replace("\\", "/").strip().strip('"').lower()
    while p.startswith("/"):
        p = p[1:]
    b, e = os.path.splitext(p)
    return b if e in IMG_EXT else p


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", " ", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--subject", action="append", default=[])
    ap.add_argument("--staged", help="the staged mod tree: every pak in it is a subject, hashes printed. The release check uses "
                                     "only this, never a hand-written pak list (v1.10.109: a list named the old fx pak)")
    ap.add_argument("--resolve", action="append", default=[])
    ap.add_argument("--exclude-resolve-name", action="append", default=[],
                    help="pak file names to skip in resolver dirs (an older copy of a subject pak)")
    ap.add_argument("--known")
    ap.add_argument("--write-known")
    a = ap.parse_args()
    subj = [p for s in a.subject + ([a.staged] if a.staged else []) for p in paks_of(s)]
    if a.staged:
        for p in paks_of(a.staged):
            print("staged %s %s" % (hashlib.sha256(open(p, "rb").read()).hexdigest()[:12], os.path.basename(p)))
    snames = {os.path.basename(p).lower() for p in subj} | {n.lower() for n in a.exclude_resolve_name}
    res = [p for r in a.resolve for p in paks_of(r) if os.path.basename(p).lower() not in snames]
    images, shaders_all = set(), set()
    effective = {}   # text file path -> (pak, name) of the last-sorting subject pak
    for p in res + subj:
        try:
            z = zipfile.ZipFile(p)
        except Exception as e:
            print("WARN cannot open %s: %s" % (p, e)); continue
        with z:
            for n in z.namelist():
                l = n.lower()
                if l.endswith(IMG_EXT):
                    images.add(stem(l))
                if l.endswith(".shader"):
                    t = strip_comments(z.read(n).decode("latin-1"))
                    depth = 0
                    for m in re.finditer(r"[{}]|[^\s{}]+", t):
                        tok = m.group(0)
                        if tok == "{": depth += 1
                        elif tok == "}": depth = max(0, depth - 1)
                        elif depth == 0: shaders_all.add(stem(tok))
                if p in subj and l.endswith(TEXT_EXT):
                    effective[l] = (p, n)
    # within one dir the later-sorting pak wins: subj is sorted per dir, so the dict keeps the last
    def ok_img(x):
        s = stem(x)
        return s.startswith(("$", "*")) or s in images
    def ok_any(x, base=""):
        s = stem(x)
        if s.startswith(("$", "*")) or s in shaders_all or s in images:
            return True
        return bool(base) and "/" not in s and (stem(base + "/" + s) in images or stem(base + "/" + s) in shaders_all)
    miss = {}
    def add(key, where):
        miss.setdefault(key, set()).add(where)
    for l, (p, n) in sorted(effective.items()):
        with zipfile.ZipFile(p) as z:
            t = strip_comments(z.read(n).decode("latin-1"))
        src = "%s:%s" % (os.path.basename(p), n)
        if l.endswith(".shader"):
            for m in re.finditer(r"(?im)^\s*(map|clampmap|animmap)\s+(.+)$", t):
                toks = m.group(2).split()
                frames = toks[1:] if m.group(1).lower() == "animmap" else toks[:1]
                for f in frames:
                    if not ok_img(f):
                        add("image " + stem(f), src)
        elif l.endswith(".tik"):
            base = ""
            for line in t.splitlines():
                w = line.split()
                if len(w) >= 2 and w[0].lower() == "path":
                    base = w[1].strip('"').replace("\\", "/").rstrip("/").lower()
                if len(w) >= 4 and w[0].lower() == "surface" and w[2].lower() == "shader":
                    if not ok_any(w[3], base):
                        add("tik-shader " + stem(w[3]), src)
        else:
            # linkcvartoshader takes no value (2026-12-28: the word on the next line, "linkstring", was read as its picture); the pictures it
            # can show stand in the linkstring lines, so those are checked instead
            for m in re.finditer(r"(?i)\b(?!linkcvartoshader\b)\w*shader\s+(\"[^\"]+\"|\S+)|^[ \t]*linkstring[ \t]+\"[^\"]*\"[ \t]+(?=\"?textures/)(\"[^\"]+\"|\S+)", t, re.M):
                v = (m.group(1) or m.group(2)).strip('"')
                if v and not v.startswith(("$", "-")) and not re.fullmatch(r"[\d.\-]+", v) and not ok_any(v):
                    add("urc-shader " + stem(v), src)
    known = set()
    if a.known and os.path.exists(a.known):
        known = set(json.load(open(a.known))["known"])
    new = sorted(k for k in miss if k not in known)
    print("subjects %d paks, resolvers %d paks, %d text files, %d images, %d shader names" % (
        len(subj), len(res), len(effective), len(images), len(shaders_all)))
    print("unresolved %d (known %d, NEW %d)" % (len(miss), len([k for k in miss if k in known]), len(new)))
    for k in new:
        print("  MISSING %s   <- %s" % (k, ", ".join(sorted(miss[k])[:3])))
    if a.write_known:
        json.dump({"why": "pre-existing unresolved references, accepted at the release they first appeared; "
                          "check_asset_refs.py fails only on a reference not listed here",
                   "known": sorted(miss)}, open(a.write_known, "w"), indent=1)
        print("wrote", a.write_known)
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
