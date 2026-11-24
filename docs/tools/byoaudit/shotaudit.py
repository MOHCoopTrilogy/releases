#!/usr/bin/env python3
"""shotaudit - BULLET-PASS audit of a converted own-disc map (offline, our code; reads the local pak only).

A bullet that stops where nothing is drawn is an absence bug the player sees at once ("can't shoot over railings or
low walls", bug-11569). Bullets use the engine's MASK_SHOT (fgame/bg_public.h): against world brushes that is
CONTENTS_SOLID | CONTENTS_FENCE | CONTENTS_WEAPONCLIP; player / monster clip do NOT stop them. Two sweeps, both on the
pak's BSP with the engine's own point trace (mapgeo, numba):

Every shot starts at a place a player really stands: an AI path point (the original's navpoints) at crouched (48u)
and standing (82u) eye height, and is fired only along a line the player SEES open (no drawn triangle on it, nor 4u
above or below it).
  A. OVER THE TOP - at the 24 nearest clip sheets (the original's invisible wrap over railings, low walls, crates,
     sandbags) and low bullet-solid obstacles (<= 96u tall) within 512u, aimed 8u and 20u over the top, carried 96u
     past it.
  B. FIELD OF FIRE - to up to --pairs other path points within --range, at both eye heights.

A shot FAILS when the bullet trace stops anywhere on that seen-open line: the bullet hit collision the player cannot
see (more than 4u off the drawn surface). Fails are grouped by the brush that stopped them.

  python shotaudit.py <pk3> <map> <outdir> [--range 768] [--pairs 10]
Writes <outdir>/shotaudit.json: {"fails": [...per blocking brush...], "rays": n, "failed_rays": n} and prints a
one-line verdict. The zero-target metric is failed_rays (a brush owned by a script_object is listed separately:
movers sit somewhere else at run time).
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapgeo  # noqa: E402

CONTENTS_SOLID, CONTENTS_FENCE, CONTENTS_PLAYERCLIP, CONTENTS_MONSTERCLIP, CONTENTS_WEAPONCLIP = 1, 0x2000, 0x10000, 0x20000, 0x40000
SHOT = CONTENTS_SOLID | CONTENTS_FENCE | CONTENTS_WEAPONCLIP
CLIP = CONTENTS_PLAYERCLIP | CONTENTS_MONSTERCLIP
Z0 = (0.0, 0.0, 0.0)


NEAR_DRAWN = 4.0     # the documented rule: a stop within this many units (3D) of a drawn triangle is not a fail


def tri_dist(p, T):
    """distance from point p to the nearest of triangles T (n, 3, 3), vectorised (Ericson's closest point)"""
    if not len(T):
        return 1e9
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp, cp = p - b, p - c
    d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    den = va + vb + vc
    den = np.where(den == 0, 1e-12, den)
    q = a + ab * (vb / den)[:, None] + ac * (vc / den)[:, None]

    def sd(x):
        return np.where(x == 0, 1e-12, x)
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    q[m] = (a + ab * (d1 / sd(d1 - d3))[:, None])[m]
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    q[m] = (a + ac * (d2 / sd(d2 - d6))[:, None])[m]
    m = (va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0)
    q[m] = (b + (c - b) * ((d4 - d3) / sd((d4 - d3) + (d5 - d6)))[:, None])[m]
    m = (d1 <= 0) & (d2 <= 0)
    q[m] = a[m]
    m = (d3 >= 0) & (d4 <= d3)
    q[m] = b[m]
    m = (d6 >= 0) & (d5 <= d6)
    q[m] = c[m]
    return float(np.linalg.norm(q - p, axis=1).min())


def shot(M, a, b):
    """(stopped, hit point, brush) for a bullet a -> b; None when a starts inside a bullet-solid brush"""
    f, end, br, _n, ss = M.trace(a, b, Z0, Z0)
    if ss and f == 0.0:
        return None
    return f < 1.0, end, int(br)


class Audit:
    def __init__(self, pk3, mapname):
        self.S = mapgeo.MapGeo.load(pk3, mapname, mask=SHOT)        # bullet collision
        try:
            self.C = mapgeo.MapGeo.load(pk3, mapname, mask=CLIP & ~SHOT)   # clip that bullets pass (sweep A candidates)
        except ValueError:          # no such brush at all (a pak whose every wrap sheet is bullet-solid)
            self.C = None
        self.P = mapgeo.MapGeo.load(pk3, mapname)                   # the player's collision (floors)
        self.scont = np.array([self.S.shaders[int(s)][2] for s in self.S.bshader])
        self.rays = 0
        self.fails = {}
        self.near_static = 0
        self.statics = np.array([o for _m, o, _s in self.S.statics]) if self.S.statics else None
        self.near_drawn = 0
        self._tmin, self._tmax = self.S.rtri.min(1), self.S.rtri.max(1)

    def drawn_dist(self, p):
        p = np.asarray(p, np.float64)
        r = NEAR_DRAWN + 1.0
        k = np.nonzero(np.all((self._tmin <= p + r) & (self._tmax >= p - r), 1))[0]
        return tri_dist(p, self.S.rtri[k]) if len(k) else 1e9

    def test(self, a, b, kind, extra):
        self.rays += 1
        r = shot(self.S, a, b)
        if r is None or not r[0]:
            return
        _stopped, hit, br = r
        # a static model (a stock tree, drawn by the world from its TIKI, not in the BSP triangles) within 64u of the
        # stop: what stopped the bullet may well be drawn - counted apart, not a fail
        if self.statics is not None and len(self.statics) and \
                np.min(np.hypot(self.statics[:, 0] - hit[0], self.statics[:, 1] - hit[1])) < 64:
            self.near_static += 1
            return
        # [gate rule 2026-11-24, coordinator] the stop is a fail only when it is more than NEAR_DRAWN off the drawn surface
        # in 3D (nearest drawn triangle) - seen() alone tested +-4u vertically, so a ray grazing a post or a sill within
        # 1-2u sideways counted as hitting thin air
        if self.drawn_dist(hit) <= NEAR_DRAWN:
            self.near_drawn += 1
            return
        rec = self.fails.get(br)
        if rec is None:
            S = self.S
            rec = self.fails[br] = {
                "brush": int(S.borig[br]), "model": int(S.bmodel[br]),
                "shader": S.shaders[int(S.bshader[br])][0], "contents": hex(int(self.scont[br])),
                "bmin": [round(v) for v in S.bmin[br]], "bmax": [round(v) for v in S.bmax[br]],
                "rays": 0, "kinds": {}, "example": None}
        rec["rays"] += 1
        rec["kinds"][kind] = rec["kinds"].get(kind, 0) + 1
        # how far over what is drawn the bullet stopped: first drawn triangle straight down from the stop (128 = none)
        f = self.S.render_ray(hit, np.asarray(hit) - [0, 0, 128])
        gap = round(128 * f)
        rec["max_gap"] = max(rec.get("max_gap", 0), gap)
        if rec["example"] is None:
            rec["example"] = {"from": [round(v) for v in a], "to": [round(v) for v in b],
                              "stop": [round(v) for v in hit], **extra}

    def nodes(self):
        P = self.P
        pts = []
        for e in P.entities:
            if e.get("classname") == "info_pathnode":
                p = [float(v) for v in e["origin"].split()]
                z, _n, _b = P.ground(p[0], p[1], p[2] + 32, p[2] - 128)
                if z is not None:
                    pts.append((p[0], p[1], z))
        return np.array(pts)

    def seen(self, a, b):
        """the player SEES along a -> b: no drawn triangle on the line, nor 4u above or below it"""
        S = self.S
        for dz in (0.0, -4.0, 4.0):
            o = np.array([0, 0, dz])
            if S.render_ray(a + o, b + o) < 1.0:
                return False
        return True

    def sweep_tops(self, pts, per_node=24):
        """from every path point's crouched and standing eye, shots just over the top of the nearest clip sheets
        (railings, low walls, crates, sandbags wrapped by the original) and low bullet-solid obstacles, carried 96u
        past them; only where the drawn world shows open air over the top"""
        cand = []
        for G in (self.C, self.S):
            if G is None:
                continue
            ext = G.bmax - G.bmin
            cont = np.array([G.shaders[int(q)][2] for q in G.bshader])
            isclip = (cont & CLIP) != 0
            ok = (ext[:, 2] <= 128) & (ext[:, 2] >= 4) & (ext[:, :2].max(1) <= 1024)
            ok &= isclip | (ext[:, 2] <= 96)
            for j in np.nonzero(ok)[0]:
                c = (G.bmin[j] + G.bmax[j]) / 2
                cand.append((c[0], c[1], G.bmax[j][2], "clip_top" if isclip[j] else "low_obstacle", int(G.borig[j])))
        if not cand:
            return
        C = np.array([c[:3] for c in cand])
        for i in range(len(pts)):
            d = np.hypot(C[:, 0] - pts[i, 0], C[:, 1] - pts[i, 1])
            near = np.nonzero((d > 48) & (d < 512) & (C[:, 2] > pts[i, 2] - 8) & (C[:, 2] < pts[i, 2] + 96))[0]
            near = near[np.argsort(d[near])][:per_node]
            for k in near:
                for eh in (48.0, 82.0):
                    a = pts[i] + [0, 0, eh]
                    for lift in (8.0, 20.0):
                        t = C[k].copy()
                        t[2] += lift
                        u = t - a
                        L = np.linalg.norm(u)
                        if L < 1:
                            continue
                        b = t + u / L * 96.0
                        if not self.seen(a, b):
                            continue
                        self.test(a, b, cand[k][3], {"node": i, "aim": [round(v) for v in t], "box": cand[k][4]})

    def sweep_field(self, pts, rng_u, pairs):
        rng = np.random.default_rng(7)
        for i in range(len(pts)):
            d = np.hypot(pts[:, 0] - pts[i, 0], pts[:, 1] - pts[i, 1])
            cand = np.nonzero((d > 64) & (d < rng_u) & (np.abs(pts[:, 2] - pts[i, 2]) < 256))[0]
            if len(cand) > pairs:
                cand = rng.choice(cand, pairs, replace=False)
            for j in cand:
                for eh in (48.0, 82.0):
                    a = pts[i] + [0, 0, eh]
                    b = pts[j] + [0, 0, eh]
                    # the shooter and the target must see each other through the DRAWN world, else it is a wall
                    if not self.seen(a, b):
                        continue
                    self.test(a, b, "field_%d" % eh, {"nodes": [i, int(j)]})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pk3")
    ap.add_argument("map")
    ap.add_argument("outdir")
    ap.add_argument("--range", type=float, default=768.0)
    ap.add_argument("--pairs", type=int, default=10)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    t0 = time.time()
    A = Audit(a.pk3, a.map)
    pts = A.nodes()
    A.sweep_tops(pts)
    ra = A.rays
    A.sweep_field(pts, a.range, a.pairs)
    rl = A.rays - ra
    npts = len(pts)
    fails = sorted(A.fails.values(), key=lambda r: -r["rays"])
    world = [f for f in fails if f["model"] == 0]
    mover = [f for f in fails if f["model"] != 0]
    out = {"map": a.map, "pk3": os.path.basename(a.pk3), "rays": A.rays, "rays_tops": ra, "rays_field": rl,
           "pathnodes": npts, "failed_rays": sum(f["rays"] for f in world),
           "failed_rays_script_objects": sum(f["rays"] for f in mover),
           "blocking_brushes": len(world), "stops_near_static_models": A.near_static, "stops_near_drawn": A.near_drawn, "fails": world, "fails_script_objects": mover,
           "secs": round(time.time() - t0)}
    json.dump(out, open(os.path.join(a.outdir, "shotaudit.json"), "w"), indent=1)
    print("shotaudit %s: rays %d, FAILED %d (%d invisible bullet-blocking brushes) + %d on script_objects, %ds" % (
        a.map, A.rays, out["failed_rays"], len(world), out["failed_rays_script_objects"], out["secs"]))


if __name__ == "__main__":
    main()
