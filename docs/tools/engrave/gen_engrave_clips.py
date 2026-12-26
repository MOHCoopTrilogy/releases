"""gen_engrave_clips.py - bug-14081: the `clip` lines of scripts/hzm_engrave_anchors.txt.

A reload hides the magazine (`surface <name> +nodraw` in the gun's tik) while the hand holds another one. Words or an emblem
on it stayed in the air. One line per gun and hidden surface: the box (gun's entity space, a hair wider) of the part of it
that can be seen from the sides, above or below - a pistol's magazine inside the grip gets none, so cg_engrave.c leaves out a piece that sits in the box while that surface is hidden.
    python gen_engrave_clips.py [--check]          HZM_MOD = the mod tree; write_table() of gen_engrave_anchors.py calls it"""
import json, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import gunmesh, vfs  # noqa: E402
WF = os.path.join(HERE, "..", "assets", "wpnfix")


def seen(m, k):
    """corners of the triangles of surface k that nothing else covers when looked at along y or z, from either end"""
    P = np.vstack([s["pos"] for s in m["surfaces"]]); o = np.cumsum([0] + [len(s["pos"]) for s in m["surfaces"]])
    T = np.vstack([s["tris"] + o[i] for i, s in enumerate(m["surfaces"]) if len(s["tris"])]); own = np.concatenate([np.full(len(s["tris"]), i == k) for i, s in enumerate(m["surfaces"])])
    out = []
    for ax, a, b in ((1, 0, 2), (2, 0, 1)):
        A, B, C = (P[T[:, i]] for i in range(3)); d = (B[:, b] - C[:, b]) * (A[:, a] - C[:, a]) + (C[:, a] - B[:, a]) * (A[:, b] - C[:, b]); ok = np.abs(d) > 1e-6
        for t in np.nonzero(own & ok)[0]:
            c = P[T[t]].mean(0); l1 = ((B[:, b] - C[:, b]) * (c[a] - C[:, a]) + (C[:, a] - B[:, a]) * (c[b] - C[:, b])) / np.where(ok, d, 1)
            l2 = ((C[:, b] - A[:, b]) * (c[a] - C[:, a]) + (A[:, a] - C[:, a]) * (c[b] - C[:, b])) / np.where(ok, d, 1)
            h = ok & ~own & (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1); y = (l1 * A[:, ax] + l2 * B[:, ax] + (1 - l1 - l2) * C[:, ax])[h]
            if not ((y > c[ax]).any() and (y < c[ax]).any()):
                out.append(P[T[t]])
    return np.vstack(out) if out else None


def lines(cams):
    out = []
    for tik, c in sorted(cams.items()):
        own = os.path.join(WF, *tik.split("/"))
        try:
            t = open(own, "rb").read() if os.path.isfile(own) else vfs.read(tik)
        except Exception:
            continue
        if not t:
            continue
        names = sorted({n.lower() for n in re.findall(r"(?im)^[ \t]*(?:\d+|entry|enter|first)[ \t]+surface[ \t]+(\S+)[ \t]+\+nodraw", t.decode("latin-1"))})
        m = gunmesh.load(tik, engine_bones=c.get("bones")) if names else None
        for k, s in enumerate(m["surfaces"] if m else []):
            if s["name"].lower() in names:
                v = seen(m, k)
                if v is None:
                    continue
                a, b = v.min(0) - .03, v.max(0) + .03
                out.append("clip %s %s %s" % (os.path.splitext(os.path.basename(tik))[0], s["name"], " ".join("%.2f" % x for x in [*a, *b])))
    return out


def write(mod, check=False):
    p = os.path.join(mod, "scripts", "hzm_engrave_anchors.txt")
    raw = open(p, "rb").read().decode("latin-1"); nl = "\r\n" if "\r\n" in raw else "\n"; L = raw.replace("\r\n", "\n").split("\n")
    cams = json.load(open(os.path.join(HERE, "..", "..", "proposals", "engrave_2026-11-09", "data", "cams.json")))
    C = lines(cams); keep = [x for x in L if not x.startswith("clip ")]
    i = next(k for k, x in enumerate(keep) if x.startswith("use ")); new = nl.join(keep[:i] + C + keep[i:])
    if check:
        print("clip lines", len(C), "up to date" if new == raw else "STALE"); return new == raw
    open(p, "wb").write(new.encode("latin-1")); print("wrote", len(C), "clip lines"); return True


if __name__ == "__main__":
    sys.exit(0 if write(os.environ["HZM_MOD"], "--check" in sys.argv) else 1)
