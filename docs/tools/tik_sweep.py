"""tik_sweep.py - every .tik in the mod's own paks: do its skelmodel and .skc lines resolve with the path in force?

    python docs/tools/tik_sweep.py            # the full report (about a minute)
    python docs/tools/tik_sweep.py check      # exit 1 on anything that is not in tik_sweep_baseline.json (build.ps1 gate)
    python docs/tools/tik_sweep.py baseline   # accept what is there now; say in the commit why each new line is all right

DEAD   = the engine refuses the model: no mesh, or no animation at all resolves. A projectile like that is never spawned (bug-13924),
         a prop cannot be placed (bug-13925). A headless server refused every one that was on this list.
PARTLY = it loads, but one animation or an include is missing.
`path` lines (plain and $path) act in order and stay inside their own file, like tiki_script.cpp.

Reads what would be deployed: the game's paks, with the copies in the mod tree winning over the installed ones of the same name.
Files under models/ of the mod tree itself stand in for the assets_tex pak they are packed into, where that pak has no copy yet.
Set HZM_TIK_EXTRA to a folder to add paks from there (tests)."""
import collections, glob, json, os, re, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
G = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tik_sweep_baseline.json")
idx, zs = {}, {}


def load():
    own = {}
    for f in (os.path.join(ROOT, "hzm-mohaa-coop-mod"), os.environ.get("HZM_TIK_EXTRA", "")):
        if f:
            own.update({os.path.basename(p).lower(): p for p in glob.glob(os.path.join(f, "*.pk3"))})
    for d in ("main", "mainta", "maintt"):
        ps = {os.path.basename(p).lower(): p for p in glob.glob(os.path.join(G, d, "*.pk3"))}
        if d == "maintt":
            ps.update(own)
        for b in sorted(ps):
            z = zs[ps[b]] = zipfile.ZipFile(ps[b])
            for n in z.namelist():
                if not n.endswith("/"):
                    idx[n.lower()] = (ps[b], n, b.startswith("zz"))
    mod = os.path.join(ROOT, "hzm-mohaa-coop-mod")
    for dp, _d, fn in os.walk(os.path.join(mod, "models")):
        for f in fn:
            r = os.path.relpath(os.path.join(dp, f), mod).replace(os.sep, "/")
            if r.lower() not in idx:
                idx[r.lower()] = (None, os.path.join(dp, f), True)


def text(n):
    p, m, _o = idx[n]
    return (open(m, "rb").read() if p is None else zs[p].read(m)).decode("latin1")


def clean(t):
    t = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def norm(s):
    return re.sub(r"/+", "/", s.replace("\\", "/")).lower().lstrip("/")


_L = {}


def expand(n, dep=0):
    """(lines with @PUSH/@POP around an include, missing includes)"""
    if n in _L:
        return _L[n]
    out, miss = [], []
    for l in clean(text(n)).splitlines():
        m = re.match(r"\s*\$include\s+(\S+)", l)
        if not m:
            out.append(l)
            continue
        q = norm(m.group(1).strip('"'))
        if q in idx and dep < 10:
            a, b = expand(q, dep + 1)
            out += ["@PUSH"] + a + ["@POP"]
            miss += b
        else:
            miss.append("INCLUDE " + q)
    _L[n] = (out, miss)
    return _L[n]


def look(n):
    path, st, defs = "", [], {}
    sk, an = [0, 0], [0, 0]
    lines, miss = expand(n)
    bad = list(miss)
    for l in lines:
        if l == "@PUSH":
            st.append(path)
            continue
        if l == "@POP":
            path = st.pop()
            continue
        m = re.match(r"\s*\$define\s+(\S+)\s+(.+)", l)
        if m:
            defs[m.group(1).lower()] = m.group(2).strip()
            continue
        if "$" in l:
            l = re.sub(r"\$(\w+)\$", lambda m: defs.get(m.group(1).lower(), m.group(0)), l)
        low = l.lower()
        if "path" in low:
            for m in re.finditer(r'(?:^|[\s{$])path\s+"?([^\s"{}]+)', l, re.I):
                path = m.group(1).rstrip("/\\") + "/"
        if "skelmodel" in low:
            for m in re.finditer(r'skelmodel\s+"?([^\s"{}]+)', l, re.I):
                f = norm(path + m.group(1))
                ok = f in idx or any(f[:-4] + e in idx for e in (".skd", ".skb"))
                sk[ok] += 1
                if not ok:
                    bad.append("MESH " + f)
        if ".sk" in low:
            m = re.match(r'\s*([^\s{}"]+)\s+"?([^\s"{}]+\.(?:skc|ska))\b', l, re.I)
            if m:
                f = norm(path + m.group(2))
                ok = any(q in idx for q in (f, f[:-4] + ".skc", "newanim/" + f))
                an[ok] += 1
                if not ok:
                    bad.append("CLIP " + f)
    dead = bool((sk[0] and not sk[1]) or (an[0] and not an[1]))
    return dead, sorted(set(bad))


def sweep():
    load()
    incl = set()
    for n in idx:
        if n.endswith((".tik", ".txt")) and n.startswith("models/"):
            for q in re.findall(r"^\s*\$include\s+(\S+)", text(n), re.M):
                incl.add(norm(q.strip('"')))
    dead, part, cnt = {}, collections.defaultdict(list), 0
    for n in sorted(idx):
        if not n.endswith(".tik") or not idx[n][2]:
            continue
        if n in incl and not re.search(r"^\s*setup\b", clean(text(n)), re.M | re.I):
            continue        # a piece that other tiks include
        cnt += 1
        d, bad = look(n)
        if d:
            dead[n] = bad
        else:
            for b in bad:
                part[b].append(n)
    return cnt, dead, part


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "report"
    cnt, dead, part = sweep()
    if mode == "baseline":
        json.dump({"dead": sorted(dead), "partly_missing": sorted(part)}, open(BASE, "w", encoding="utf-8", newline="\n"), indent=1)
        print("tik_sweep: baseline written, %d dead, %d missing files" % (len(dead), len(part)))
        return 0
    if mode == "check":
        b = json.load(open(BASE, encoding="utf-8"))
        nd = sorted(set(dead) - set(b["dead"]))
        np = sorted(set(part) - set(b["partly_missing"]))
        for n in nd:
            print("tik_sweep FAIL: the engine will refuse", n, "from", os.path.basename(idx[n][0] or "the mod tree"), "missing", dead[n][:3])
        for m in np:
            print("tik_sweep FAIL: missing", m, "used by", part[m][:3], "+%d more" % max(0, len(part[m]) - 3))
        gone = len(set(b["dead"]) - set(dead)) + len(set(b["partly_missing"]) - set(part))
        print("tik_sweep: %d tiks, %d known dead, %d known missing files, %d new, %d of the baseline are gone" % (cnt, len(dead) - len(nd), len(part) - len(np), len(nd) + len(np), gone))
        return 1 if nd or np else 0
    print("%d tiks" % cnt)
    print("DEAD: %d" % len(dead))
    for n in dead:
        print("  ", n, "|", os.path.basename(idx[n][0] or "mod tree"), "|", dead[n][:2])
    print("PARTLY, by missing file: %d" % len(part))
    for m in sorted(part, key=lambda m: -len(part[m])):
        print("  ", len(part[m]), m, part[m][:2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
