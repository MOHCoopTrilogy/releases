"""[flfull 2026-12-06] Frontline disc soldiers' hit shapes -> MOHAA hit locations (FL FIDELITY AN212, user 2026-12-06).

A level's soldier*.cls (collision class, decoded in audit 1b) holds 21 oriented boxes, 128 bytes each, count u32 at
0xc00: +0x04 half extents (x, y, z, metres), +0x10 3x3 rotation (rows padded with 1.0), +0x40 translation, +0x50 the
box name (co_<part>Shape), +0x70 u8 the bone. The disc has no per-region damage in its single player (FL FIDELITY
WP2: fl_dmg_flat is that mapping), so the boxes carry only geometry.

MOHAA tests a body on 19 bone-anchored spheres (a primary and a secondary per location, qcommon/cm_trace_lbd.cpp).
The mapping keeps MOHAA's sphere centres (they are placed for the stock skeleton the converted soldiers wear) and
scales each location's radii by k = cbrt(disc volume / MOHAA volume) - each side's union within the location group
(Monte Carlo, fixed seed: the primary / secondary spheres and the front / back boxes overlap) - at the
converted soldiers' 52 u/m. Head + helmet share the two head boxes and lower torso + pelvis the two hip boxes.
Clamped to 0.5 .. 2.0. One scale set per collision file: soldier.cls (hard), soldier_medium.cls, soldier_easy.cls.
[PROV] which file each difficulty loads is not proven (no loader found by name or hash); the map script takes
skill 0 -> _easy, 1 -> _medium, 2 / 3 -> soldier.cls. The *large variants are not used (which men load them: unknown).
"""

import struct

U = 52.0  # converted soldiers, units per metre (flprops.SCALE)

# MOHAA's spheres (qcommon/cm_trace_lbd.cpp fLocRadius / fLocRadius_Secondary)
R1 = (5.0, 5.5, 4.0, 9.0, 8.0, 9.0, 9.0, 7.0, 7.0, 8.0, 8.0, 5.5, 5.5, 7.5, 7.5, 6.0, 6.0, 6.0, 6.0)
R2 = (0.0, 5.5, 4.0, 9.0, 8.0, 9.0, 9.0, 6.0, 6.0, 8.0, 8.0, 5.0, 5.0, 6.5, 6.5, 0.0, 0.0, 5.0, 5.0)

# location group -> the disc boxes it stands for
GROUPS = (((0, 1), ("co_HeadFShape", "co_HeadBShape")),
          ((2,), ("co_NeckShape",)),
          ((3,), ("co_ChestShape", "co_Back1Shape")),
          ((4,), ("co_AbdFShape", "co_Back2Shape")),
          ((5, 6), ("co_HipFShape", "co_HipBShape")),
          ((7,), ("co_uparm_RShape",)), ((8,), ("co_uparm_LShape",)),
          ((9,), ("co_thigh_RShape",)), ((10,), ("co_thigh_LShape",)),
          ((11,), ("co_loarm_RShape",)), ((12,), ("co_loarm_LShape",)),
          ((13,), ("co_calf_RShape",)), ((14,), ("co_calf_LShape",)),
          ((15,), ("co_handRShape",)), ((16,), ("co_handLShape",)),
          ((17,), ("co_ankle_RShape",)), ((18,), ("co_ankle_LShape",)))

FILES = (("h", "soldier.cls"), ("m", "soldier_medium.cls"), ("e", "soldier_easy.cls"))


# MOHAA sphere centres in the bone frame (vLocOffset / vLocOffset_Secondary)
O1 = ((2.5, 3.5, 0), (8.5, 1, 0), (3.5, -1, 0), (5, 1, 3), (2, 1, 3), (1, 1, 3), (-3, 1, 4), (4, 0, 0), (4, 0, 0),
      (12, 0, 0), (12, 0, 0), (5, 1, 0), (5, 1, 0), (8, 0, 0), (8, 0, 0), (5, 1, 0), (5, 1, 0), (3, 2, 0), (3, 2, 0))
O2 = ((0, 0, 0), (7, -2.5, 0), (2, 2, 0), (5, 1, -3), (2, 1, -3), (1, 1, -3), (-3, 1, -4), (11.5, 0, 0), (11.5, 0, 0),
      (22, 0, 0), (22, 0, 0), (11.5, 0, 0), (11.5, 0, 0), (19, 0, 0), (19, 0, 0), (0, 0, 0), (0, 0, 0), (4, 9, 0),
      (4, 9, 0))


def boxes(b):
    """name -> (half extents, rows, translation), metres"""
    n = struct.unpack_from("<I", b, 0xc00)[0]
    out = {}
    for i in range(n):
        o = i * 128
        h = struct.unpack_from("<3f", b, o + 4)
        rows = [struct.unpack_from("<3f", b, o + 0x10 + 16 * r) for r in range(3)]
        t = struct.unpack_from("<3f", b, o + 0x40)
        nm = b[o + 0x50:o + 0x70].split(b"\0")[0].decode("latin-1")
        out[nm] = (h, rows, t)
    return out


def _union(inside, lo, hi, n=60000, seed=7):
    """Monte Carlo volume of a union (inside(p) -> bool) in the box lo..hi; the fixed seed keeps the output stable"""
    import random
    rnd = random.Random(seed)
    v = 1.0
    for a, b_ in zip(lo, hi):
        v *= b_ - a
    hit = 0
    for _ in range(n):
        p = [rnd.uniform(a, b_) for a, b_ in zip(lo, hi)]
        if inside(p):
            hit += 1
    return v * hit / n


def _vol_spheres(locs):
    sph = []
    for i in locs:
        sph.append((O1[i], R1[i]))
        if R2[i] > 0:
            sph.append((O2[i], R2[i]))
    lo = [min(c[k] - r for c, r in sph) for k in range(3)]
    hi = [max(c[k] + r for c, r in sph) for k in range(3)]
    return _union(lambda p: any(sum((p[k] - c[k]) ** 2 for k in range(3)) <= r * r for c, r in sph), lo, hi)


def _vol_boxes(bx):
    """union volume (units^3) of boxes: a point p is inside one when |(p - t) . row_j| <= h_j for every axis j"""
    bb = [([x * U for x in h], rows, [x * U for x in t]) for h, rows, t in bx]
    ext = [[], [], []]
    for h, rows, t in bb:
        for k in range(3):
            e = sum(abs(rows[j][k]) * h[j] for j in range(3))
            ext[k] += [t[k] - e, t[k] + e]
    lo = [min(e) for e in ext]
    hi = [max(e) for e in ext]

    def inside(p):
        for h, rows, t in bb:
            d = [p[k] - t[k] for k in range(3)]
            if all(abs(sum(d[k] * rows[j][k] for k in range(3))) <= h[j] for j in range(3)):
                return True
        return False
    return _union(inside, lo, hi)


def scales(b):
    """19 radius scales for one .cls, or None when a box is missing"""
    B = boxes(b)
    k = [1.0] * 19
    for locs, names in GROUPS:
        if any(n not in B for n in names):
            return None
        vd = _vol_boxes([B[n] for n in names])
        vm = _vol_spheres(locs)
        s = (vd / vm) ** (1.0 / 3.0)
        s = min(2.0, max(0.5, s))
        for i in locs:
            k[i] = s
    return k


def build(files_of_level, log=print):
    """data-script lines: level.fl_hitk_h / _m / _e = "19 floats" for each collision file the level has"""
    lines = []
    for tag, name in FILES:
        b = files_of_level.get(name)
        if not b or len(b) < 0xc04:
            continue
        k = scales(b)
        if k is None:
            log("flhit: %s lacks a box; skipped" % name)
            continue
        lines.append('\tlevel.fl_hitk_%s = "%s"' % (tag, " ".join("%.3f" % x for x in k)))
    return lines


if __name__ == "__main__":
    import sys
    sys.path.insert(0, __import__("os").path.dirname(__file__))
    import viv
    for lv in sys.argv[1:] or ("1_1", "1_3"):
        data = open(r"H:/hzm_work/frontline_study/x/DATA/1/%s/level.viv" % lv, "rb").read()
        mem = {n.lower(): data[o:o + s] for n, o, s in viv.parse_toc(data)}
        print(lv)
        for l in build(mem):
            print(l)
