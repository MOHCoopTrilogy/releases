"""lostcells.py <old pk3> <new pk3> <map> <outdir> [--old-cells X.npy] [--new-cells Y.npy]
[int116 2026-12-25, bug-14257] Where can a player no longer stand, compared with the last RELEASED pak of the same mission?

The geo audit compares totals only: Nijmegen's boxes closed a ledge on purpose and, unseen, stuck through the floor above it;
the total of invisible stops went DOWN (603 -> 600) and the gate passed. This lists every lost place by area:
  cells   the walk flood of geoaudit.py (16u grid) in both paks: every cell of the old one that has no cell within 8u of height
          in the new one, joined into areas, each with its box, its heights and the path nodes / data points in it
  fine    around every collision brush that is not the same in both paks: a 4u grid at every height a man could stand at there
          (on_foot = the old flood walked there; the rest takes a ladder or a jump), standing and crouched: blocked now, or lifted / lowered by more than 2u (a box that sticks out 8u falls between
          the cells of the 16u grid)
Every lost place must lie in a box of lost_cells.json (map -> [{"lo", "hi", "why"}], checked by eye before it is written
there); one that does not = FAIL. Gained places are listed for information (a new way out of the map shows here).
-> <outdir>/lostcells.json. The cells come from a player's own disc: they stay local, only the boxes and reasons are ours."""
import argparse
import collections
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geoaudit  # noqa: E402
import mapgeo    # noqa: E402

G = 16.0
FINE = 4
STAND, CROUCH = geoaudit.STAND_H, geoaudit.CROUCH_H


def load(pk3, mapname):
    """MapGeo with the brushes of inline models that carry an "origin" (EA gate leaves, props) moved to their place"""
    M = mapgeo.MapGeo.load(pk3, mapname)
    org = {}
    for e in M.entities:
        m = str(e.get("model", ""))
        if m.startswith("*") and e.get("origin"):
            org[int(m[1:])] = np.array([float(v) for v in e["origin"].split()])
    n = 0
    for i in np.nonzero(M.bmodel)[0]:
        o = org.get(int(M.bmodel[i]))
        if o is None or not o.any():
            continue
        k = int(M.bnsides[i])
        M.bplanes[i, :k, 3] += M.bplanes[i, :k, :3] @ o
        M.bmin[i] += o
        M.bmax[i] += o
        n += 1
    if n:
        M.lo, M.hi = np.minimum(M.lo, M.bmin.min(0)), np.maximum(M.hi, M.bmax.max(0))
        M.bg = mapgeo._grid(M.lo, M.hi, list(zip(M.bmin, M.bmax)))
    M.moved = n
    return M


def index(A):
    d = collections.defaultdict(list)
    for x, y, z in A:
        d[(int(round(x / G)), int(round(y / G)))].append(float(z))
    return d


def missing(A, B, tol=8.0):
    b = index(B)
    return [(float(x), float(y), float(z)) for x, y, z in A
            if not any(abs(z - w) <= tol for w in b.get((int(round(x / G)), int(round(y / G))), ()))]


def areas(P, step, dz=48):
    """joined neighbours (2 grid steps apart at most) -> lists, biggest first"""
    k = collections.defaultdict(list)
    for i, (x, y, z, *_r) in enumerate(P):
        k[(int(round(x / step)), int(round(y / step)))].append(i)
    seen, out = set(), []
    for i in range(len(P)):
        if i in seen:
            continue
        seen.add(i)
        s, c = [i], []
        while s:
            a = s.pop()
            c.append(P[a])
            kx, ky = int(round(P[a][0] / step)), int(round(P[a][1] / step))
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    for j in k.get((kx + dx, ky + dy), ()):
                        if j not in seen and abs(P[j][2] - P[a][2]) <= dz:
                            seen.add(j)
                            s.append(j)
        out.append(c)
    return sorted(out, key=len, reverse=True)


def brush_keys(M):
    out = collections.defaultdict(list)
    for i in range(len(M.bnsides)):
        k = int(M.bnsides[i])
        out[tuple(sorted(map(tuple, (np.round(M.bplanes[i, :k], 1) + 0.0).tolist())))].append(i)
    return out


def changed(a, b):
    ka, kb = brush_keys(a), brush_keys(b)
    old = [i for k, v in ka.items() for i in v[len(kb.get(k, ())):]]
    new = [i for k, v in kb.items() for i in v[len(ka.get(k, ())):]]
    return [(a.bmin[i], a.bmax[i]) for i in old], [(b.bmin[i], b.bmax[i]) for i in new]


def stand(M, x, y, z, h):
    """feet height of a man of height h at (x, y) near height z, None = he does not fit / no floor / too steep"""
    mins, maxs = M.hull(h)
    for up in (24.0, 12.0, 2.0):
        f, e, _b, n, ss = M.trace((x, y, z + up), (x, y, z - 40.0), mins, maxs)
        if ss:
            continue
        return float(e[2]) if f < 1.0 and n[2] >= 0.7 else None
    return None


def fine(a, b, old_cells, boxes):
    """every place beside a changed brush where a man could stand: [(x, y, z old, z new or None, 'stand' / 'crouch', on foot)]"""
    ix = index(old_cells)
    todo, more = {}, {}
    for lo, hi in boxes:
        for x in range(int(math.floor((lo[0] - 20) / FINE)) * FINE, int(hi[0]) + 24, FINE):
            for y in range(int(math.floor((lo[1] - 20) / FINE)) * FINE, int(hi[1]) + 24, FINE):
                kx, ky = int(round(x / G)), int(round(y / G))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        for z in ix.get((kx + dx, ky + dy), ()):
                            if lo[2] - 100 <= z <= hi[2] + 8:
                                todo.setdefault((x, y), set()).add(round(z / 8))
                for zk in range(int(lo[2] - 100) // 8, int(hi[2] + 8) // 8 + 1, 3):     # places only a ladder or a jump reaches
                    more.setdefault((x, y), set()).add(zk)
    out, tested = [], 0
    for q, zs in more.items():
        todo.setdefault(q, set()).update(zs)
    for (x, y), zs in todo.items():
        done = set()
        for zk in sorted(zs):
            for h, nm in ((STAND, "stand"), (CROUCH, "crouch")):
                o = stand(a, x, y, zk * 8.0, h)
                if o is None:
                    continue
                if (round(o), nm) in done:
                    continue
                done.add((round(o), nm))
                tested += 1
                n = stand(b, x, y, o, h)
                if n is None or abs(n - o) > 2.0:
                    walk = any(abs(w - o) <= 40 for i in (-1, 0, 1) for j in (-1, 0, 1) for w in ix.get((int(round(x / G)) + i, int(round(y / G)) + j), ()))
                    out.append((float(x), float(y), o, n, nm, walk))
    return out, tested


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("mapname")
    ap.add_argument("outdir")
    ap.add_argument("--old-cells", required=True)
    ap.add_argument("--new-cells", required=True)
    ap.add_argument("--reasons", default=os.path.join(HERE, "lost_cells.json"))
    q = ap.parse_args()
    O, N = np.load(q.old_cells), np.load(q.new_cells)
    a, b = load(q.old, q.mapname), load(q.new, q.mapname)
    why = json.load(open(q.reasons, encoding="utf-8")).get(q.mapname, []) if os.path.exists(q.reasons) else []

    def reason(p):
        return next((i for i, w in enumerate(why) if all(w["lo"][k] <= p[k] <= w["hi"][k] for k in range(3))), None)
    nodes = [tuple(map(float, e["origin"].split())) for e in b.entities if e.get("classname") == "info_pathnode"]
    dtext = (b.read(f"maps/{q.mapname}_data.scr") or b"").decode("latin-1")
    pts = geoaudit.data_points(dtext) if dtext else []

    def row(c, step):
        A = np.array([p[:3] for p in c])
        lo, hi = A.min(0), A.max(0)
        S = {(int(round(p[0] / step)), int(round(p[1] / step))) for p in c}

        def on(p):
            n = 1 + int(16 // step)
            kx, ky = int(round(p[0] / step)), int(round(p[1] / step))
            return lo[2] - 40 <= p[2] <= hi[2] + 90 and any((kx + i, ky + j) in S for i in range(-n, n + 1) for j in range(-n, n + 1))
        rs = collections.Counter(reason(p) for p in c)
        return {"cells": len(c), "lo": lo.round().tolist(), "hi": hi.round().tolist(), "z_median": round(float(np.median(A[:, 2]))),
                "pathnodes": [tuple(round(v) for v in p) for p in nodes if on(p)][:20],
                "data": sorted({re.sub(r"\[.*", "", nm) for nm, p in pts if on(p)})[:20],
                "unexplained": rs.pop(None, 0), "why": [why[i]["why"] for i in rs]}
    lost, gained = missing(O, N), missing(N, O)
    bo, bn = changed(a, b)
    f, tested = fine(a, b, O, bo + bn)
    rep = {"map": q.mapname, "old": q.old, "new": q.new, "cells_old": len(O), "cells_new": len(N),
           "brushes_only_old": len(bo), "brushes_only_new": len(bn), "model_brushes_moved": [a.moved, b.moved],
           "lost": [row(c, G) for c in areas(lost, G)], "gained": [row(c, G) for c in areas(gained, G)], "fine_tested": tested, "fine": []}
    for c in areas(f, FINE):
        r = row(c, FINE)
        r["blocked"] = sum(1 for p in c if p[3] is None)
        r["moved"] = sorted({round(p[3] - p[2]) for p in c if p[3] is not None})[:12]
        r["stand"] = sum(1 for p in c if p[4] == "stand")
        r["on_foot"] = sum(1 for p in c if p[5])
        rep["fine"].append(r)
    rep["unexplained_cells"] = sum(r["unexplained"] for r in rep["lost"])
    rep["unexplained_fine"] = sum(r["unexplained"] for r in rep["fine"])
    os.makedirs(q.outdir, exist_ok=True)
    json.dump(rep, open(os.path.join(q.outdir, "lostcells.json"), "w"), indent=1)
    print("%s: cells %d -> %d, brushes only old %d / only new %d, lost areas %d (%d cells unexplained), gained %d, fine %d places tested, "
          "%d areas (%d places unexplained)" % (q.mapname, len(O), len(N), len(bo), len(bn), len(rep["lost"]), rep["unexplained_cells"],
                                                len(rep["gained"]), tested, len(rep["fine"]), rep["unexplained_fine"]))
    for k in ("lost", "fine", "gained"):
        for r in rep[k][:40]:
            print("  %-6s %5d  %s..%s  z~%d  %s nodes %s data %s | unexplained %d %s" % (
                k, r["cells"], r["lo"], r["hi"], r["z_median"], ("blocked %d moved %s standing %d on foot %d" % (r["blocked"], r["moved"], r["stand"], r["on_foot"]))
                if k == "fine" else "", r["pathnodes"][:3], r["data"][:4], r["unexplained"], [w[:60] for w in r["why"]]))


if __name__ == "__main__":
    main()
