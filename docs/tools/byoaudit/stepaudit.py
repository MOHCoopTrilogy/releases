#!/usr/bin/env python3
"""stepaudit - WALKABILITY audit of a converted own-disc map: every stair, door and opening the original's characters
walk, walked by the engine-faithful player (stepsim: HZM PM_StepSlideMove with the map's own hzm_stepsize and
hzm_capsulestep, PM_GroundTrace, the don't-fall-down-stairs snap). Offline, our code; reads the local pak only.

Links: each AI path point (the original's navpoints, info_pathnode) to its --k nearest neighbours 24..256u away
(within 160u in height) whose DRAWN line is open at 40u and 60u over both feet (the original's men walk it). A link
whose drawn line is also open at 84u is a STANDING link (a standing MOHAA player fits under what is drawn there);
otherwise the original makes you duck and it is a CROUCH link. Each link is walked both ways:
  standing link  - must pass standing (94u box)                          -> FAIL "stand"   (+ crouch/jump results)
  crouch link    - must pass crouched (54u box)                          -> FAIL "crouch"
Only links that rise or fall >= --dz (default 8u: stairs, kerbs, ramps, door sills) or pass a drawn opening narrower
than 96u (a door) are walked; flat open ground is geoaudit's job.

WALK FRONTIER (the player's own routes, which the AI graph does not cover - the 1_3 fire escape has no navpoint):
from the player starts, two floods on a 16u grid with the engine's step rule (EngineWalker), standing and crouched.
Every edge where the standing flood stops but the crouched one goes on, at a place where nothing DRAWN is lower than
a standing man, is walked standing over 4 cells by the engine sim; a stall there is a FAIL "had to crouch".

  python stepaudit.py <pk3> <map> <outdir> [--k 4] [--dz 8]
Writes <outdir>/stepaudit.json; zero-target metric: fails.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapgeo  # noqa: E402
from stepsim import Sim, straight  # noqa: E402


def drawn_open(M, a, b, h):
    return M.render_ray(a + [0, 0, h], b + [0, 0, h]) >= 1.0


def narrow(M, a, b):
    """True when the drawn world closes in to < 96u across the link at its middle (a door / gap)"""
    d = (b - a)[:2]
    L = np.linalg.norm(d)
    if L < 1:
        return False
    n = np.array([-d[1], d[0]]) / L
    m = (a + b) / 2 + [0, 0, 48]
    w = 0.0
    for s in (1, -1):
        e = m.copy()
        e[:2] += n * s * 96
        f = M.render_ray(m, e)
        w += 96 * f
    return w < 96


DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class EngineWalker:
    """one 16u cell move with the engine's step rule (bg_slidemove.cpp PM_StepSlideMove): blocked -> the box is
    point-tested at +step, then +step-9, then (hzm_capsulestep) 4u lower each try; the FIRST free height is the one
    the engine steps from - not the one that would get across; then across, then down; a landing on a face steeper
    than 0.7 is undone unless capsule stepping is on"""
    def __init__(self, M, step, capsule, g=16.0):
        self.M, self.step, self.capsule, self.g = M, step, capsule, g

    def move(self, x0, y0, z, d, h):
        M = self.M
        mins, maxs = M.hull(h)
        x1, y1 = x0 + d[0] * self.g, y0 + d[1] * self.g
        f, _e, _b, _n, _ss = M.trace((x0, y0, z + 1), (x1, y1, z + 1), mins, maxs)
        if f < 1.0:
            ups = [self.step, self.step - 9]
            if self.capsule:
                u = self.step - 13
                while u > 2:
                    ups.append(u)
                    u -= 4
            lift = None
            for u in ups:
                if not M.trace((x0, y0, z + 1 + u), (x0, y0, z + 1 + u + 0.01), mins, maxs)[4]:
                    lift = u
                    break
            if lift is None:
                return None
            f2, _e2, _b2, _n2, _ = M.trace((x0, y0, z + 1 + lift), (x1, y1, z + 1 + lift), mins, maxs)
            if f2 < 1.0:
                return None
            start = (x1, y1, z + 1 + lift)
        else:
            start = (x1, y1, z + 1)
        fd, ed, _bd, nd, _ = M.trace(start, (x1, y1, start[2] - 2048), mins, maxs)
        if fd >= 1.0 or (nd[2] < 0.7 and not self.capsule):
            return None
        nz = ed[2]
        if nz < z - 64:
            return None          # a drop is not a walk (and floods into places you cannot come back from)
        return nz


def flood(W, seeds, h, limit=900000):
    import collections
    seen = {}
    q = collections.deque()
    for s in seeds:
        k = (int(round(s[0] / W.g)), int(round(s[1] / W.g)), int(s[2] // 16))
        if k not in seen:
            seen[k] = s[2]
            q.append(k)
    while q and len(seen) < limit:
        k = q.popleft()
        z = seen[k]
        x, y = k[0] * W.g, k[1] * W.g
        for d in DIRS:
            nz = W.move(x, y, z, d, h)
            if nz is None:
                continue
            k2 = (k[0] + d[0], k[1] + d[1], int(nz // 16))
            if k2 not in seen:
                seen[k2] = nz
                q.append(k2)
    return seen


def drawn_headroom(M, x, y, z, h=94.0):
    """a standing player fits under what is DRAWN here: no drawn triangle in the box column (centre + 4 corners)"""
    for dx, dy in ((0, 0), (-13, -13), (13, 13), (-13, 13), (13, -13)):
        if M.render_ray((x + dx, y + dy, z + 2), (x + dx, y + dy, z + h)) < 1.0:
            return False
    return True


def frontier(M, S, seeds):
    """where the standing walk from the player starts ends but the crouched one goes on, and what is drawn there lets
    a man stand: the engine sim walks it standing over 3 cells to confirm. Returns (findings, stats)"""
    W = EngineWalker(M, S.step, S.capsule)
    stand = flood(W, seeds, 94.0)
    crouch = flood(W, seeds, 54.0)
    sk = {(k[0], k[1], k[2]) for k in stand}
    out = []
    tested = 0
    for k, z in stand.items():
        x, y = k[0] * W.g, k[1] * W.g
        for d in DIRS:
            nk = None
            for dzk in (-1, 0, 1, 2, 3):
                c = (k[0] + d[0], k[1] + d[1], k[2] + dzk)
                if c in crouch and c not in sk:
                    nk = c
                    break
            if nk is None:
                continue
            bx, by, bz = nk[0] * W.g, nk[1] * W.g, crouch[nk]
            if not drawn_headroom(M, bx, by, bz):
                continue                     # the original makes you duck here
            tested += 1
            a = np.array([x, y, z])
            b = np.array([x + d[0] * W.g * 4, y + d[1] * W.g * 4, bz])
            st = straight(S, a, b, 94.0, frames=120)
            if st[0] in ("pass", "jump"):
                continue
            last = st[2]
            # [flwire 2026-12-16] a stall where a DRAWN face stands in the way at standing head height is what the
            # player sees (3_1's battered quay walls lean out over the floor: the collision lies on the drawn face, the
            # standing head meets it before the feet reach its foot, a crouched one gets further). drawn_headroom looks
            # straight up and missed it. Drawn geometry along the walk at 44..92u (over the 38u step: a drawn kerb is stepped over), every 4u across the box within
            # the box's half-width + 8u of where it stalled = a visible obstacle, not an invisible wall
            if last:
                sd_ = float(np.hypot(last[2][0] - a[0], last[2][1] - a[1]))
                L_ = W.g * 4
                vis_ = False
                for h_ in (44.0, 60.0, 72.0, 84.0, 92.0):
                    for o_ in (-16.0, -12.0, -8.0, -4.0, 0.0, 4.0, 8.0, 12.0, 16.0):
                        p0 = (x - d[1] * o_, y + d[0] * o_, z + h_)
                        p1 = (p0[0] + d[0] * L_, p0[1] + d[1] * L_, bz + h_)
                        if M.render_ray(p0, p1) * L_ <= sd_ + 16.0 + 8.0:
                            vis_ = True
                # [flwire 2026-12-17] a drawn plate lying flat over the way (3_1 town: the street surface 57u over a
                # sunken yard) is parallel to those rays and missed: look straight up from 8..40u past the stall, across
                # the box, for a drawn face below standing height
                if not vis_:
                    for s_ in (8.0, 16.0, 24.0, 32.0, 40.0):
                        for o_ in (-12.0, 0.0, 12.0):
                            px_ = last[2][0] + d[0] * s_ - d[1] * o_
                            py_ = last[2][1] + d[1] * s_ + d[0] * o_
                            if M.render_ray((px_, py_, last[2][2] + 2.0), (px_, py_, last[2][2] + 94.0)) < 1.0:
                                vis_ = True
                if vis_:
                    continue
            hits = []
            if last:
                for q in dict.fromkeys(last[1]):
                    hits.append({"shader": M.shaders[int(M.bshader[q])][0].rsplit("/", 1)[-1],
                                 "bmin": [round(v) for v in M.bmin[q]], "bmax": [round(v) for v in M.bmax[q]]})
            out.append({"need": "stand", "from": [round(v) for v in a], "to": [round(v) for v in b],
                        "dz": round(float(bz - z)), "door": False, "stand": st[0], "crouch": "pass",
                        "jump": None, "why": last[0] if last else None,
                        "stall_at": [round(v) for v in last[2]] if last else [round(v) for v in a],
                        "hits": hits[:4], "src": "walk_frontier"})
    return out, {"stand_cells": len(stand), "crouch_cells": len(crouch), "frontier_tested": tested}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pk3")
    ap.add_argument("map")
    ap.add_argument("outdir")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--dz", type=float, default=8.0)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    t0 = time.time()
    M = mapgeo.MapGeo.load(a.pk3, a.map)
    S = Sim(M)
    pts = []
    for e in M.entities:
        if e.get("classname") == "info_pathnode":
            p = [float(v) for v in e["origin"].split()]
            z, _n, _b = M.ground(p[0], p[1], p[2] + 32, p[2] - 128)
            if z is not None:
                pts.append((p[0], p[1], z))
    P = np.array(pts)
    links = set()
    for i in range(len(P)):
        d = np.hypot(P[:, 0] - P[i, 0], P[:, 1] - P[i, 1])
        ok = np.nonzero((d >= 24) & (d <= 256) & (np.abs(P[:, 2] - P[i, 2]) <= 160))[0]
        for j in ok[np.argsort(d[ok])][:a.k * 3]:
            if sum(1 for l in links if i in l) >= a.k:
                break
            key = (min(i, int(j)), max(i, int(j)))
            if key in links:
                continue
            if drawn_open(M, P[i], P[j], 40) and drawn_open(M, P[i], P[j], 60):
                links.add(key)
    res, walked, kinds = [], 0, {"stand": 0, "crouch": 0}
    for i, j in sorted(links):
        pa, pb = P[i], P[j]
        dz = abs(pb[2] - pa[2])
        door = narrow(M, pa, pb)
        if dz < a.dz and not door:
            continue
        stand_link = drawn_open(M, pa, pb, 84)
        kinds["stand" if stand_link else "crouch"] += 1
        for u, v in ((pa, pb), (pb, pa)):
            walked += 1
            st = straight(S, u, v, 94.0)
            if st[0] in ("pass", "startsolid"):
                continue
            cr = straight(S, u, v, 54.0)
            if not stand_link and cr[0] == "pass":
                continue
            jp = straight(S, u, v, 94.0, jump_at_stall=True)
            last = st[2]
            hits = []
            if last:
                for x in dict.fromkeys(last[1]):
                    hits.append({"shader": M.shaders[int(M.bshader[x])][0].rsplit("/", 1)[-1],
                                 "bmin": [round(q) for q in M.bmin[x]], "bmax": [round(q) for q in M.bmax[x]]})
            res.append({"need": "stand" if stand_link else "crouch", "from": [round(q) for q in u],
                        "to": [round(q) for q in v], "dz": round(float(v[2] - u[2])), "door": bool(door),
                        "stand": st[0], "crouch": cr[0], "jump": jp[0], "why": last[0] if last else None,
                        "stall_at": [round(q) for q in last[2]] if last else None, "hits": hits[:4]})
    seeds = []
    for e in M.entities:
        if e.get("classname") in ("info_player_start", "info_player_allied", "info_player_deathmatch"):
            q = [float(v) for v in e["origin"].split()]
            z, _n, _b = M.ground(q[0], q[1], q[2] + 8, q[2] - 512)
            if z is not None:
                seeds.append((q[0], q[1], z))
    for r in res:
        r["src"] = "nav_link"
    fr, fst = frontier(M, S, seeds)
    res += fr
    # one finding per place: links that stall within 48u of each other are one stair / door
    groups = []
    for r in res:
        p = np.array(r["stall_at"] or r["from"], float)
        for g in groups:
            if np.linalg.norm(np.array(g["at"]) - p) < 48:
                g["links"] += 1
                break
        else:
            groups.append({"at": [round(q) for q in p], "links": 1, "first": r})
    out = {"map": a.map, "pathnodes": len(P), **fst, "links": len(links), "walked": walked, "kinds": kinds,
           "stepsize": S.step, "capsule": S.capsule, "fails": len(res), "places": len(groups),
           "groups": groups, "all": res, "secs": round(time.time() - t0)}
    json.dump(out, open(os.path.join(a.outdir, "stepaudit.json"), "w"), indent=1)
    print("stepaudit %s: %d links walked (step %g capsule %d), FAILED %d at %d places, %ds" % (
        a.map, walked, S.step, S.capsule, len(res), len(groups), out["secs"]))


if __name__ == "__main__":
    main()
