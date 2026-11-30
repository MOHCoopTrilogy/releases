#!/usr/bin/env python3
"""drawnshot - DRAWN shot audit of a converted Frontline map: does a bullet pass a DRAWN object (rail, railing, fence,
wire, grating, low wall, foliage card, window) in ours exactly where it passes on the disc, and stop where it stops?

shotaudit.py only sees INVISIBLE blockers (a stop more than 4u off every drawn triangle). A drawn railing that stops
bullets in ours while the disc's bullets fly through it is invisible to that audit: the stop sits ON a drawn triangle.
This audit compares against the disc's own bullet rule instead.

THE DISC RULE (decoded 2026-11-30, Frontline XBE; H:\\hzm_work\\codedecode\\fl_footsteps_notes.md accessor table):
  a world hit is a collision (.cdb) triangle; its material record (<l>_C.cdb in level.viv, 12 bytes) flags bit 0
  (accessor 0xa9a30) marks a NON-SOLID class. The line test at 0x95a5a..0x95a7c reports a hit on a bit-0 material,
  or with no material, as CLEAR (that is the AI's sight line, 0x95600); the projectile world-hit handler 0x6f6e0
  (vtable 0x137448) takes the bit-0 branch (0x6fb00: shot->vtable+0x144, the shot carries on) after the hash link (+8)
  and the surface sound, while material -1 (0x6fb0f: default impact) and every bit-0-clear material return without
  it. So a bullet stops on every triangle EXCEPT bit-0 materials and volumes. Bit 1 = volume (never solid). Drawn geometry has
  no collision of its own on the disc: what is drawn but not in the .cdb is shot through.
  1_1: bit 0 on m3 (player-only wrap), m13 (window panes), m14 / m15 (volumes).
  1_3: bit 0 on m1 (wrap), m5, m12 (panes), m13, m16, m2 / m18 (volumes).

The disc side is the user's own disc read locally (never written anywhere but the local report). Ours is the pak's
BSP with the engine's MASK_SHOT point trace (mapgeo), world brushes and script_object brushes (window panes, set
pieces; reported apart: movers sit elsewhere at run time).

Shots: from every path point at crouched (48u) and standing (82u) eye height, at the nearest --per drawn
low triangles (top <= 128u over the shooter's floor, 48..512u away): THROUGH (at the triangle's centre) and OVER (8u
and 20u over its top), each only where the player sees the line open up to the aim point, carried 96u past it.
A shot is a MISMATCH when the first stop differs by more than --tol units along the line:
  ours_blocks  ours stops where the disc's bullet carries on (the railing / rail / card case)
  ours_passes  the disc's bullet stops and ours carries on
Mismatches are grouped by the object: our blocking brush (its shader names its source), or the disc material and a
64u cell for ours_passes.

  python drawnshot.py <pk3> <map> <outdir> [--iso ISO] [--per 12] [--tol 12]
Writes <outdir>/drawnshot.json {"rays", "mismatch_rays", "ours_blocks": [...], "ours_passes": [...]} and prints one
line. EA maps: compared against the EA rule (ea_disc_shot_tris: every .cdb contact stops a bullet; type 0 passes,
settled in the emulator 2026-11-30, xea3). The default since bullet collision round 5 (1_11 world mismatch 0), so the
absence gate covers EA; --no-ea = the old opt-out (an EA map writes rays 0).
"""
import argparse
import json
import os
import struct
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "frontline"))
import mapgeo  # noqa: E402
from shotaudit import tri_dist  # noqa: E402

FL_ISO = os.environ.get("HZM_FL_ISO", r"H:\hzm_work\frontline_study\Medal of Honor - Frontline (USA).iso")
EA_ISO = os.environ.get("HZM_EA_ISO", r"H:\hzm_work\ea_study\disc\Medal of Honor - European Assault (USA).iso")
CONTENTS_SOLID, CONTENTS_FENCE, CONTENTS_WEAPONCLIP = 1, 0x2000, 0x40000
SHOT = CONTENTS_SOLID | CONTENTS_FENCE | CONTENTS_WEAPONCLIP
Z0 = (0.0, 0.0, 0.0)
SCALE = 48.0


def disc_shot_tris(iso, level):
    """the disc's bullet-stopping collision in MAP units (the converter's Xform: scale 48, no mirror, offset = the
    centre of the collision bounds in x / y) -> (tris (n,3,3), material per tri, solid-material set)"""
    import flcore
    L = flcore.Level(flcore.Disc(iso), level)
    cdb = L.files.get(f"{level}_C.cdb")
    n, off = struct.unpack_from("<I", cdb, 32)[0], struct.unpack_from("<I", cdb, 52)[0]
    flags = [cdb[off + 12 * i] for i in range(n)]
    solid = {i for i in range(n) if not (flags[i] & 1)}
    coll = list(L.collision())
    allc = [v for _, vs, _ in coll for v in vs]
    lo = [min(v[k] for v in allc) for k in range(3)]
    hi = [max(v[k] for v in allc) for k in range(3)]
    o = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0.0)
    T, M = [], []
    for _n, vs, ts in coll:
        V = (np.asarray(vs, np.float64) - o) * SCALE
        for a, b, c, f in ts:
            m = f & 0x7FF
            # material -1 (index 0x7ff: 4451 tris on 1_3, 2507 on 1_1) = the default class: the hit handler's
            # mat < 0 branch (0x6fb0f) plays the default impact and never takes the shot-through call - it stops
            if (f & (1 << 22)) or (m != 0x7FF and m not in solid):
                continue
            T.append((V[a], V[b], V[c]))
            M.append(m)
    return np.asarray(T, np.float64).reshape(-1, 3, 3), np.asarray(M, np.int64), solid, flags


def ea_disc_shot_tris(iso, level, type0="pass"):
    """European Assault: the level's .cdb (v17, eacdb) in MAP units (the EA converter's Xform: scale 48, no mirror,
    offset = the centre of the collision bounds in x / y). THE EA RULE (decoded 2026-11-30, EA XBE): the projectile's
    collision callback 0x1835b0 sets its stop byte (+0x1b1), calls the other side's OnHit (vtable +0x18) and stops
    the shot unless OnHit cleared that byte; the world's OnHit 0x72e90 (contact +0x24 = the type record) never
    clears it - it only picks the impact by the record's surface (+6) - so every .cdb contact stops a bullet (only a
    character's OnHit 0xfb7c0 can let one through). Type 0 (the blocker volume, flags 0x80000005) is never
    reported to a bullet: SETTLED 2026-11-30 by a controlled xemu shot (decodeaudit shotdrawn3ê3, FIDELITY C83) - the
    player's own rounds from ea_roofs crossed the type-0 box at 1.5-2.1 m and hit the type-7 / type-6 walls at 8.9 and
    17 m, the distances the offline cast predicts with type 0 left out. type0="pass" is the disc (default); "stop"
    stays for comparison only."""
    import eacore
    import flcore
    L = eacore.Level(flcore.Disc(iso), level)
    coll = list(L.collision())
    allc = [v for _, vs, _ in coll for v in vs]
    lo = [min(v[k] for v in allc) for k in range(3)]
    hi = [max(v[k] for v in allc) for k in range(3)]
    o = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0.0)
    T, M = [], []
    types = set()
    for _n, vs, ts in coll:
        V = (np.asarray(vs, np.float64) - o) * SCALE
        for a, b, c, f in ts:
            types.add(int(f))
            if f == 0 and type0 == "pass":
                continue
            T.append((V[a], V[b], V[c]))
            M.append(int(f))
    solid = sorted(t for t in types if t != 0 or type0 == "stop")
    return np.asarray(T, np.float64).reshape(-1, 3, 3), np.asarray(M, np.int64), set(solid), {}


class DiscRay:
    def __init__(self, tri, lo, hi):
        self.tri = tri
        self.gstart, self.glist, self.gx0, self.gy0, self.gw, self.gh = mapgeo._grid(
            lo, hi, list(zip(tri.min(1), tri.max(1))))
        self.mark = np.zeros(len(tri), np.int64)
        self.stamp = 0
        self.tmin, self.tmax = tri.min(1), tri.max(1)

    def near(self, p, r):
        lo, hi = self.tmin, self.tmax
        k = np.nonzero(np.all((lo <= p + r) & (hi >= p - r), 1))[0]
        return bool(len(k)) and tri_dist(p, self.tri[k]) <= r

    def mat_at(self, p, mats):
        k = np.nonzero(np.all((self.tmin <= p + 2) & (self.tmax >= p - 2), 1))[0]
        if not len(k):
            return None
        best = min(k, key=lambda j: tri_dist(p, self.tri[j:j + 1]))
        return int(mats[best])

    def frac(self, a, b):
        self.stamp += 1
        return mapgeo._ray_tris(self.tri, self.gstart, self.glist, self.gx0, self.gy0, self.gw, self.gh,
                                np.asarray(a, np.float64), np.asarray(b, np.float64), self.mark, self.stamp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pk3")
    ap.add_argument("map")
    ap.add_argument("outdir")
    ap.add_argument("--iso", default=FL_ISO)
    ap.add_argument("--per", type=int, default=12)
    ap.add_argument("--tol", type=float, default=12.0)
    ap.add_argument("--ea-iso", default=EA_ISO)
    ap.add_argument("--ea-type0", choices=("pass", "stop"), default="pass")
    ap.add_argument("--ea", action="store_true", default=True, help="cover European Assault maps (the default)")
    ap.add_argument("--no-ea", dest="ea", action="store_false", help="skip European Assault maps (rays 0)")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    t0 = time.time()
    out = {"map": a.map, "pk3": os.path.basename(a.pk3), "rays": 0, "mismatch_rays": 0,
           "ours_blocks": [], "ours_passes": [], "ours_blocks_script_objects": []}
    ea = a.map.startswith("coop_ea_")
    iso = (a.ea_iso if ea else a.iso)
    if (ea and not a.ea) or not (ea or a.map.startswith("coop_fl_")) or not os.path.exists(iso):
        # EA: --no-ea opts out (type 0 = pass is settled, xea3; 1_11 world mismatch 0 since round 5, bug-11869)
        out["note"] = "not covered (EA: --no-ea)" if ea else "not covered (no disc image)"
        json.dump(out, open(os.path.join(a.outdir, "drawnshot.json"), "w"), indent=1)
        print("drawnshot %s: not covered" % a.map)
        return
    level = a.map.split("_", 2)[2]
    S = mapgeo.MapGeo.load(a.pk3, a.map, mask=SHOT)
    P = mapgeo.MapGeo.load(a.pk3, a.map)
    if ea:
        sys.path.insert(0, os.path.join(HERE, "..", "ea"))
        DT, DM, solid, flags = ea_disc_shot_tris(iso, level, a.ea_type0)
        out["note"] = "EA rule: every .cdb contact stops a bullet (0x72e90 never clears the stop byte); type 0 = %s " \
                      "(undecoded)" % a.ea_type0
    else:
        DT, DM, solid, flags = disc_shot_tris(iso, level)
    D = DiscRay(DT, S.lo, S.hi)
    out["disc_solid_materials"] = sorted(solid)
    out["disc_flags"] = {str(i): hex(f) for i, f in enumerate(flags)}
    # path points, grounded
    pts = []
    for e in P.entities:
        if e.get("classname") == "info_pathnode":
            p = [float(v) for v in e["origin"].split()]
            z, _n, _b = P.ground(p[0], p[1], p[2] + 32, p[2] - 128)
            if z is not None:
                pts.append((p[0], p[1], z))
    pts = np.array(pts)
    # drawn targets: every drawn triangle that is not a floor / ceiling (|nz| < 0.7), with its centre and top
    R = S.rtri
    nrm = np.cross(R[:, 1] - R[:, 0], R[:, 2] - R[:, 0])
    ln = np.linalg.norm(nrm, axis=1)
    ok = ln > 1.0
    nz = np.abs(nrm[:, 2]) / np.where(ln > 0, ln, 1)
    tgt = np.nonzero(ok & (nz < 0.7))[0]
    cen = R[tgt].mean(1)
    top = R[tgt][:, :, 2].max(1)
    bscont = np.array([S.shaders[int(s)][2] for s in S.bshader])
    groups_b, groups_p = {}, {}

    def near_ours(p, r):
        # one of our bullet-solid brushes within r of p (a box trace that starts solid)
        h = (r, r, r)
        _f, _e, _b, _n, ss = S.trace(p, p + [0, 0, 0.01], tuple(-x for x in h), h)
        return bool(ss)

    def first_stop(seg_a, seg_b):
        f, end, br, _n, ss = S.trace(seg_a, seg_b, Z0, Z0)
        if ss and f == 0.0:
            return None, None
        return f, int(br)

    for i in range(len(pts)):
        d = np.hypot(cen[:, 0] - pts[i, 0], cen[:, 1] - pts[i, 1])
        near = np.nonzero((d > 48) & (d < 512) & (top < pts[i, 2] + 128) & (top > pts[i, 2] + 4))[0]
        if not len(near):
            continue
        near = near[np.argsort(d[near])]
        # one target per 24u cell, so a fine mesh does not take every slot
        seen_c, pick = set(), []
        for k in near:
            c = (int(cen[k, 0] // 24), int(cen[k, 1] // 24), int(top[k] // 24))
            if c in seen_c:
                continue
            seen_c.add(c)
            pick.append(k)
            if len(pick) >= a.per:
                break
        for k in pick:
            for eh in (48.0, 82.0):
                eye = pts[i] + [0, 0, eh]
                for kind, aim in (("through", cen[k].copy()), ("over8", np.array([cen[k, 0], cen[k, 1], top[k] + 8])),
                                  ("over20", np.array([cen[k, 0], cen[k, 1], top[k] + 20]))):
                    u = aim - eye
                    L = float(np.linalg.norm(u))
                    if L < 16:
                        continue
                    end = aim + u / L * 96.0
                    # the player sees the line open up to (just short of) the aim point
                    if S.render_ray(eye, aim - u / L * 2.0) < 1.0:
                        continue
                    fo, br = first_stop(eye, end)
                    if fo is None:
                        continue
                    fd = D.frac(eye, end)
                    out["rays"] += 1
                    seg = L + 96.0
                    if abs(fo - fd) * seg <= a.tol:
                        continue
                    # a grazing line: the two stops can sit far apart ALONG the line while both surfaces are the same
                    # wall (prism thickness / a fitted box) - judged by the distance of one stop to the other's surface
                    if fo < fd and D.near(eye + (end - eye) * fo, a.tol):
                        continue
                    if fd < fo and near_ours(eye + (end - eye) * fd, a.tol):
                        continue
                    out["mismatch_rays"] += 1
                    if fo < fd:
                        hit = eye + (end - eye) * fo
                        rec = groups_b.get(br)
                        if rec is None:
                            rec = groups_b[br] = {
                                "brush": int(S.borig[br]), "model": int(S.bmodel[br]),
                                "shader": S.shaders[int(S.bshader[br])][0], "contents": hex(int(bscont[br])),
                                "bmin": [round(v) for v in S.bmin[br]], "bmax": [round(v) for v in S.bmax[br]],
                                "rays": 0, "kinds": {}, "example": None}
                    else:
                        hit = eye + (end - eye) * fd
                        key = "%d %d %d" % tuple(int(v // 64) for v in hit)
                        rec = groups_p.get(key)
                        if rec is None:
                            rec = groups_p[key] = {"cell64": key, "rays": 0, "kinds": {}, "example": None,
                                                   "disc_mat": D.mat_at(hit, DM)}
                    rec["rays"] += 1
                    rec["kinds"][kind] = rec["kinds"].get(kind, 0) + 1
                    if rec["example"] is None:
                        rec["example"] = {"from": [round(v) for v in eye], "aim": [round(v) for v in aim],
                                          "stop_ours": [round(v) for v in eye + (end - eye) * fo],
                                          "stop_disc": [round(v) for v in eye + (end - eye) * fd]}
    gb = sorted(groups_b.values(), key=lambda r: -r["rays"])
    out["ours_blocks"] = [r for r in gb if r["model"] == 0]
    out["ours_blocks_script_objects"] = [r for r in gb if r["model"] != 0]
    out["ours_passes"] = sorted(groups_p.values(), key=lambda r: -r["rays"])
    out["mismatch_rays_world"] = sum(r["rays"] for r in out["ours_blocks"]) + sum(r["rays"] for r in out["ours_passes"])
    by_src = {}
    for r in out["ours_blocks"]:
        s = r["shader"].rsplit("/", 1)[-1]
        by_src[s] = by_src.get(s, 0) + r["rays"]
    out["ours_blocks_by_shader"] = dict(sorted(by_src.items(), key=lambda kv: -kv[1]))
    out["pathnodes"] = len(pts)
    out["secs"] = round(time.time() - t0)
    json.dump(out, open(os.path.join(a.outdir, "drawnshot.json"), "w"), indent=1)
    print("drawnshot %s: rays %d, MISMATCH %d (ours blocks %d rays / %d brushes, ours passes %d rays / %d cells) + %d on "
          "script_objects, %ds" % (a.map, out["rays"], out["mismatch_rays_world"],
                                   sum(r["rays"] for r in out["ours_blocks"]), len(out["ours_blocks"]),
                                   sum(r["rays"] for r in out["ours_passes"]), len(out["ours_passes"]),
                                   sum(r["rays"] for r in out["ours_blocks_script_objects"]), out["secs"]))


if __name__ == "__main__":
    main()
