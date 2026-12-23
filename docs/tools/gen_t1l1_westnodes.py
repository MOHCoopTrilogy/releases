#!/usr/bin/env python3
"""gen_t1l1_westnodes.py - path nodes for the ground WEST of the windmill's fence on t1l1 (maps/t1l1.pth).

WHY (bug-13811, user 2026-12-22: "during the windmill hold not enough enemies come from the West, they should use the road and pop
out of the woods and over the fence too"): retail has no path node west of the rail fence at x -3976 and a player + monster clip runs
along the whole of it, so nobody could ever come from there. This adds nodes on the road, in the field, behind the farmhouse and in
the wood south of the field. They are a net of their own: the fence itself is crossed by gags/coop_t1l1_west.scr::cross (stock
climbing animation, noclip), never by the path search.

The first 908 nodes (retail + the .109 links between its two nets) stay as they are, byte for byte; a re-run replaces only its own.
A node or link is refused when a man-sized box (32 x 32, 18..86 u up) meets a brush, a clip or a tree on it, or the ground steps.

    python gen_t1l1_westnodes.py <t1l1.pth in> <t1l1.pth out> [--mod <mod dir>] [--plot out.png]
"""
import json
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
NOLD = 908

ROAD = [(-7250, -4000), (-6900, -4000), (-6600, -4000), (-6300, -3980), (-6020, -3880), (-5800, -3680), (-5640, -3440), (-5560, -3180), (-5560, -2900),
        (-5560, -2620), (-5560, -2340), (-5540, -2060), (-5170, -2020), (-5140, -1700), (-4980, -1400), (-4700, -1330), (-4420, -1340),
        (-4210, -1480), (-4004, -1700), (-4190, -1300), (-4065, -1286), (-4210, -1160), (-4004, -1040), (-4050, -920)]
YARD = [(-6940, -2720), (-6820, -3020), (-6500, -3080), (-6180, -3020), (-5880, -2900), (-7150, -2600), (-7180, -2800)]
WOODN = [(-5560, -800), (-5300, -900), (-5000, -1000), (-4700, -1050), (-4430, -1040), (-5450, -1050), (-5000, -760), (-4700, -780), (-4430, -800)]
FIELD = [(x, y) for x in (-5250, -4950, -4650, -4350, -4004) for y in range(-4450, -1850, 290)]
# the rail fences along y -4700..-4900 and x -4440 / -4250 (CONTENTS_FENCE) shut the deep wood off from here to the end of the map, so the
# men of the wood start at its edge, in the strip between the field's clip (y -4575) and the first fence
WOODS = [(x, y) for x in range(-5230, -4150, 150) for y in (-4640,)] + [(-5060, -4600), (-4640, -4600),
         (-4640, -4690), (-4110, -4800), (-4110, -4930), (-4004, -4690)]
MAXLINK = 440.0
# what is left of the C-47 at the farmhouse (bug-13945): the solid boxes of gags/coop_t1l1_solid.scr::c47 (x, y, yaw, half sizes). Its tail
# lies across the road, so the way goes round it on the east side. No node and no link within half a man + half a man's width to spare
C47 = [(-6125, -1845, 14, 74, 42), (-5948, -1780, 16, 104, 84), (-5800, -1745, 18, 78, 86), (-5940, -1945, 30, 92, 44), (-5796, -1922, 292, 66, 88),
       (-5774, -2034, 298, 56, 92), (-5740, -2132, 300, 64, 62), (-5706, -1578, 60, 130, 66), (-5690, -1695, 60, 34, 50), (-5366, -1692, 100, 130, 54),
       (-5332, -1842, 100, 56, 56), (-5290, -1680, 302, 60, 26), (-6040, -1452, 12, 72, 26), (-5960, -1478, 350, 38, 22), (-5760, -2235, 58, 84, 50)]
# the roadblock at the fence: three hedgehogs and two rolls of wire, drawn only (static/hedgehog.tik, barbwire.tik; world boxes of their
# meshes). It has no gap: the wire runs from y -1567 to -1148
BLOCK = [(-3951, -1544, 0, 64, 63), (-3961, -1370, 0, 63, 64), (-3965, -1146, 0, 63, 64), (-3966, -1461, 0, 39, 106), (-3962, -1254, 0, 35, 106)]


def in_wreck(x, y):
    for group, room in ((C47, 32.0), (BLOCK, 18.0)):
        for bx, by, yaw, hx, hy in group:
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            dx, dy = x - bx, y - by
            if abs(dx * c + dy * s) < hx + room and abs(dy * c - dx * s) < hy + room:
                return True
    return False


class Rd:
    def __init__(s, d):
        s.d, s.p = d, 0

    def v(s, f):
        s.p += 4
        r = struct.unpack_from("<" + f, s.d, s.p)
        s.p += struct.calcsize("<" + f)
        return r if len(r) > 1 else r[0]

    def s_(s):
        n = struct.unpack_from("<I", s.d, s.p + 4)[0]
        s.p += 8 + n


def split(d):
    """-> (bytes before the node count, [node count, total nodes, total children], [(head bytes, children count, children bytes)])"""
    r = Rd(d)
    r.v("I"); r.v("I"); r.s_(); r.v("i"); r.v("i"); r.s_(); r.v("i")
    p0 = r.p
    cnt = [r.v("i"), r.v("i"), r.v("i")]
    nodes = []
    for _k in range(cnt[0]):
        a = r.p
        r.p += 8
        o = r.v("3f")
        c = r.v("3f")
        fl = r.v("i")
        cp = r.p
        m = r.v("i")
        q = r.p
        ch = []
        for _j in range(m):
            e = r.p
            n = r.v("h")
            r.v("h"); r.v("f"); r.v("2f"); r.v("3f"); r.v("3f")
            ch.append((n, d[e:r.p]))
        nodes.append([d[a:cp], ch, o, c, fl, d[a:a + 8]])
    assert r.p == len(d), (r.p, len(d))
    return d[:p0], cnt, nodes


def main(a):
    src, dst = a[0], a[1]
    import bsptrace
    bsptrace.CONTENTS_SOLID = 0x1 | 0x20000 | 0x10000 | 0x2000    # 0x2000 = rail fences, which stop a man too
    import gen_t1l1_trees as GT
    import re
    b = GT.pak_read("maps/%s.bsp" % GT.MAP)
    B = bsptrace.BSP.load("t1l1")
    import t1l1_terr
    TR = t1l1_terr.Terr(B.b)

    def HZ(x, y):
        """terrain height, None in a hole (the road and the farmhouse yard are brushes in terrain holes)"""
        if TR.mode.get((int(x // 64) * 64, int(y // 64) * 64), 0) not in (1, 2):
            return None
        return TR.z(x, y)
    L = GT.lumps_of(b)
    trees = []
    for i in range(L[25][1] // 164):
        e = struct.unpack_from("<128s3f3ffii", b, L[25][0] + i * 164)
        m = e[0].split(b"\0")[0].decode()
        if any(k in m for k in ("tree", "trunk", "hedgehog", "wire", "rock", "cart", "crate")):
            trees.append((e[1], e[2]))
    for q in re.findall(r"\{[^{}]*\}", b[L[14][0]:L[14][0] + L[14][1]].decode("latin-1")):
        m = re.search(r'"origin"\s+"([-\d. ]+)"', q)
        if m and "tree" in q.lower():
            trees.append(tuple(float(v) for v in m.group(1).split()[:2]))

    def ground(x, y):
        t = HZ(float(x), float(y))
        r = B.trace((float(x), float(y), -6480.0), (float(x), float(y), -6950.0))
        z = -6480.0 - 470.0 * r[0] if r else None
        if t is None or (z is not None and t < z < t + 90):
            return z
        return t

    def tree_near(x0, y0, x1, y1, d):
        for tx, ty in trees:
            dx, dy = x1 - x0, y1 - y0
            q = dx * dx + dy * dy
            u = max(0.0, min(1.0, ((tx - x0) * dx + (ty - y0) * dy) / q)) if q else 0.0
            if math.hypot(tx - x0 - u * dx, ty - y0 - u * dy) < d:
                return True
        return False

    def clear(x0, y0, x1, y1):
        m = int(math.hypot(x1 - x0, y1 - y0) // 8) + 1
        if any(in_wreck(x0 + (x1 - x0) * i / m, y0 + (y1 - y0) * i / m) for i in range(m + 1)):
            return "wreck"
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) // 24))
        pz = None
        for i in range(n + 1):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            z = ground(x, y)
            if z is None or (pz is not None and abs(z - pz) > 17):
                return "step"
            for ox, oy in ((-16, -16), (16, 16), (-16, 16), (16, -16)):
                r = B.trace((x + ox, y + oy, z + 86.0), (x + ox, y + oy, z + 22.0))
                if r:
                    return "brush"
            if pz is not None:
                for h in (24.0, 50.0, 80.0):
                    if B.trace((px, py, pz + h), (x, y, z + h)):
                        return "brush"
            px, py, pz = x, y, z
        return "tree" if tree_near(x0, y0, x1, y1, 26.0) else ""
    head, cnt, nodes = split(open(src, "rb").read())
    old_extra = nodes[NOLD:]
    nodes = nodes[:NOLD]
    for q in nodes:
        q[1] = [c for c in q[1] if c[0] < NOLD]
    P = []
    for grp in (ROAD, YARD, WOODN, FIELD, WOODS):
        for x, y in grp:
            if any(math.hypot(x - p[0], y - p[1]) < 120 for p in P):
                continue
            ok = None
            for dx, dy in ((0, 0), (40, 0), (-40, 0), (0, 40), (0, -40), (60, 60), (-60, -60), (60, -60), (-60, 60)):
                if x + dx > -4010:
                    continue
                if clear(x + dx, y + dy, x + dx, y + dy) == "":
                    ok = (x + dx, y + dy)
                    break
            if ok is None:
                print("no place for", (x, y), clear(x, y, x, y))
                continue
            P.append((float(ok[0]), float(ok[1]), ground(*ok)))
    # the ground as the game's own trace finds it (the road is a patch bsptrace does not know, up to 47 u over the terrain) and the links
    # a hull walked there could not follow; measured once on a headless server, tools/mk_linktest.py of the .111 work
    GJ = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t1l1_west_ground.json")))
    P = [(p[0], p[1], GJ["ground"].get("%d %d" % (p[0], p[1]), p[2]) + 1.0) for p in P]
    links = {i: [] for i in range(len(P))}
    for i in range(len(P)):
        for j in range(i + 1, len(P)):
            if math.dist(P[i][:2], P[j][:2]) <= MAXLINK and clear(P[i][0], P[i][1], P[j][0], P[j][1]) == "" \
                    and "%d %d %d %d" % (*P[i][:2], *P[j][:2]) not in GJ["nolink"]:
                links[i].append(j)
                links[j].append(i)
    if "--why" in a:
        for i in range(len(ROAD) + len(YARD)):
            for j in range(i + 1, min(len(P), len(ROAD) + len(YARD))):
                w = clear(P[i][0], P[i][1], P[j][0], P[j][1])
                if math.dist(P[i][:2], P[j][:2]) <= MAXLINK and w:
                    print("  no link", [round(v) for v in P[i]], [round(v) for v in P[j]], w)
    comp, seen = [], set()
    for i in links:
        if i in seen:
            continue
        st, c = [i], []
        seen.add(i)
        while st:
            k = st.pop()
            c.append(k)
            for j in links[k]:
                if j not in seen:
                    seen.add(j)
                    st.append(j)
        comp.append(c)
    print(len(P), "nodes,", sum(map(len, links.values())), "links, nets", sorted(map(len, comp))[::-1])
    for c in comp:
        if len(c) < 6:
            print("   small net:", [tuple(round(v) for v in P[k][:2]) for k in c])
    for k, p in enumerate(P):
        ch = []
        for j in links[k]:
            Q = P[j]
            dx, dy = Q[0] - p[0], Q[1] - p[1]
            ln = math.hypot(dx, dy)
            ch.append((NOLD + j, struct.pack("<IhIhIfI2fI3fI3f", 9, NOLD + j, 9, 0, 11, ln, 2, dx / ln, dy / ln, 3, *p, 3, *Q)))
        # object number, origin, centroid (the same point), flags 0: as the archive writes them
        hd = struct.pack("<II", 23, NOLD + k + 1) + struct.pack("<I3fI3fIi", 1, *p, 1, *p, 5, 0)
        nodes.append([hd, ch])
    tc = sum(len(q[1]) for q in nodes)
    I = lambda v: struct.pack("<Ii", 5, v)
    base_tn = cnt[1] - (len(old_extra) * 4)
    out = head + I(len(nodes)) + I(base_tn + len(P) * 4) + I(tc)
    out += b"".join(q[0] + I(len(q[1])) + b"".join(c[1] for c in q[1]) for q in nodes)
    open(dst, "wb").write(out)
    h2, c2, n2 = split(out)
    print("was", cnt, "now", c2, "bytes", len(out), "most children", max(len(q[1]) for q in n2))
    if "--plot" in a:
        import pickle
        pickle.dump((P, links), open(a[a.index("--plot") + 1], "wb"))


if __name__ == "__main__":
    main(sys.argv[1:])
