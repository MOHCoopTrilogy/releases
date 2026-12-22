#!/usr/bin/env python3
"""[soreach 2026-11-24] the disc's own navigation links, kept where MOHAA's path graph drops them. Our code; runs on the
player's PC inside the converter and writes only node positions.

Frontline's navpoints (.bpd section 1) carry their links (flcore.Level.nav_edges). The converter writes each kept
navpoint as an info_pathnode and the engine links nodes by itself (navigate.cpp CheckPathToDefault: under 384u apart,
a straight CheckMove walk). A disc link the engine does not make - longer than 384u (1_1: the 409u link from the start
village's lane into the yard at (3588 -2248) -> (3997 -2257)), or one whose ends the 64u merge moved off its line -
splits one of the disc's nets in two, and a man asked to cross ("runto", a patrol beat, the squad's trail) gets
"Path not found ... unreachable path" and stands. edge_links() predicts the engine's islands (straight walks between
nodes within 256u, the converter's own floor and brushes, as flcover.walk_ok) and puts nodes along every disc link
whose two ends fall on different islands, one every <= 128u on the floor under the link. Only the disc's own links:
the disc's separate nets (an area's soldiers never leave theirs) stay separate."""
import math
import os


class Floor:
    """floor height under (x, y): the collision triangles (flgeom.TriGrid) or a solid brush's top (flcover.Brushes - the
    cliff / sheet / seam brushes are brushes only), the highest between zbot and ztop"""

    def __init__(self, grid, bru):
        self.grid, self.bru = grid, bru

    def ground(self, x, y, ztop, zbot):
        best = self.grid.ground(x, y, ztop, zbot) if self.grid is not None else None
        b = self.bru
        if b is None:
            return best
        for k in b.g.get((int(x // b.cell), int(y // b.cell)), ()):
            lo, hi, planes = b.items[k]
            if not (lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1]) or hi[2] < zbot or lo[2] > ztop:
                continue
            zl, zh = -1e9, 1e9
            for n0, n1, n2, d in planes:
                r = d - n0 * x - n1 * y
                if abs(n2) < 1e-6:
                    if r <= 0:
                        zh = -1e9
                        break
                elif n2 > 0:
                    zh = min(zh, r / n2)
                else:
                    zl = max(zl, r / n2)
            if zh <= zl or zh > ztop or zh < zbot:
                continue
            if best is None or zh > best:
                best = zh
        return best


def walk(bru, fl, a, b, lift, step=12.0):
    """navigate.cpp CheckMove, approximately (flcover.walk_ok with a 64u drop): True when a body walks a -> b"""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    n = max(1, int(L // step))
    z = a[2]
    for i in range(1, n + 1):
        x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
        g = fl.ground(x, y, z + lift, z - 64.0)
        if g is None:
            return False
        if bru is not None and bru.box_hits((x - 15.5, y - 15.5, max(g, z) + lift), (x + 15.5, y + 15.5, max(g, z) + 94.0)):
            return False
        z = g
    return abs(z - b[2]) <= lift + 2


def islands(nodes, bru, fl, lift, link=256.0):
    """union-find root per node of `nodes` [(x, y, floor z)]"""
    par = list(range(len(nodes)))

    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    cell = {}
    for i, p in enumerate(nodes):
        cell.setdefault((int(p[0] // link), int(p[1] // link)), []).append(i)
    for i, p in enumerate(nodes):
        cx, cy = int(p[0] // link), int(p[1] // link)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in cell.get((cx + dx, cy + dy), ()):
                    if j <= i or f(i) == f(j):
                        continue
                    q = nodes[j]
                    if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > link * link or abs(p[2] - q[2]) > 94:
                        continue
                    if walk(bru, fl, p, q, lift) or walk(bru, fl, q, p, lift):
                        par[f(i)] = f(j)
    return [f(i) for i in range(len(nodes))]


def edge_links(nav_pos, edges, nodes, bru, grid, lift, spacing=128.0, log=None, detour=False):
    """new node positions [(x, y, floor z)] along the disc links (`edges` [(i, j)] into `nav_pos` [(x, y, z)] map units)
    whose ends land on different predicted islands of `nodes` [(x, y, floor z)] (the kept navpoints + cover nodes).
    detour: [sogate2] a spot on the link where a body does not fit (a post, a sheet edge, a column beside the line) is
    tried 8..48u to either side of the line before it is given up"""
    fl = Floor(grid, bru)
    comp = islands(nodes, bru, fl, lift)
    cell = {}
    for k, p in enumerate(nodes):
        cell.setdefault((int(p[0] // 128), int(p[1] // 128)), []).append(k)

    def node_of(p):
        best, bd = None, 1e18
        cx, cy = int(p[0] // 128), int(p[1] // 128)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for k in cell.get((cx + dx, cy + dy), ()):
                    q = nodes[k]
                    d = (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2
                    if d < bd and abs(p[2] - q[2]) < 96:
                        best, bd = k, d
        return best
    out = []
    taken = list(nodes)
    split = 0
    for i, j in edges:
        a, b = node_of(nav_pos[i]), node_of(nav_pos[j])
        if a is None or b is None or comp[a] == comp[b]:
            continue
        split += 1
        pa, pb = nodes[a], nodes[b]
        L = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        n = int(L // spacing) + 1
        for s in range(1, n):
            t = s / n
            x, y = pa[0] + (pb[0] - pa[0]) * t, pa[1] + (pb[1] - pa[1]) * t
            z0 = pa[2] + (pb[2] - pa[2]) * t
            z = fl.ground(x, y, z0 + lift, z0 - 64.0)
            if detour and (z is None or (bru is not None and bru.box_hits((x - 15.5, y - 15.5, z + lift),
                                                                          (x + 15.5, y + 15.5, z + 94.0)))):
                nx_, ny_ = -(pb[1] - pa[1]) / max(L, 1e-6), (pb[0] - pa[0]) / max(L, 1e-6)
                for off_ in (8, -8, 16, -16, 24, -24, 32, -32, 40, -40, 48, -48):
                    x2, y2 = x + nx_ * off_, y + ny_ * off_
                    z2 = fl.ground(x2, y2, z0 + lift, z0 - 64.0)
                    if z2 is not None and not (bru is not None and bru.box_hits((x2 - 15.5, y2 - 15.5, z2 + lift),
                                                                                (x2 + 15.5, y2 + 15.5, z2 + 94.0))):
                        x, y, z = x2, y2, z2
                        break
            if z is None:
                continue
            if bru is not None and bru.box_hits((x - 15.5, y - 15.5, z + lift), (x + 15.5, y + 15.5, z + 94.0)):
                continue
            if any((x - q[0]) ** 2 + (y - q[1]) ** 2 < 40.0 ** 2 and abs(z - q[2]) < 48 for q in taken):
                continue
            p = (round(x), round(y), round(z, 1))
            out.append(p)
            taken.append(p)
    if log:
        after = islands(list(nodes) + out, bru, fl, lift)
        log("navlink: %d nodes, %d islands -> %d with %d nodes on %d split disc links"
            % (len(nodes), len(set(comp)), len(set(after)), len(out), split))
    return out


def settle(nodes, bru, fl, lift, max_r=64, step=8, keep=()):
    """[sogate2 2026-11-29] each node [(x, y, floor z)] where the engine can stand an AI box on it (navigate.cpp: the node
    is dropped to the floor with MASK_PATHSOLID, then CheckMove walks a 31u x 94u box from there). A node with no floor
    under it (the engine drops it 2000u into the void: a one-node island) or whose box from a step (18u) over the floor
    up to 94u starts in a brush (it links to nothing) moves to the nearest spot within max_r that has both, ring by ring
    (deterministic). None there: a node with no floor is dropped, one in a brush stays where it was.
    Checked against the engine's own .pth of 1_1 (sogate2): 17 of the 18 nodes the engine left with no link or in the
    void are caught; 72 linked ones are moved too (by the first ring that fits, mostly 8-16u).
    keep: [(x, y), ...] reviewed spots (fl_levels "nav_settle_keep"): a node within 16u of one that HAS a floor stays
    where it is (sogate3 gate: each such move put a path point onto rubble / under a ledge, where the shot and step audits
    found collision the player sees no reason for; node 995 by -5463 5664, kept, joins its 6 links).
    Returns (nodes, moved, dropped), nodes aligned with the input (None = dropped); a node already good is returned
    unchanged (the same tuple)"""
    out, moved, dropped = [], 0, 0

    def ok(x, y, z, up=None):
        g = fl.ground(x, y, z + (lift if up is None else up), z - 64.0)
        if g is None:
            return None
        if bru is not None and bru.box_hits((x - 15.5, y - 15.5, g + 18.0), (x + 15.5, y + 15.5, g + 94.0)):
            return None
        return g
    for p in nodes:
        if ok(p[0], p[1], p[2]) is not None:
            out.append(p)
            continue
        if any(math.hypot(p[0] - k[0], p[1] - k[1]) <= 16.0 for k in keep) \
                and fl.ground(p[0], p[1], p[2] + lift, p[2] - 64.0) is not None:
            out.append(p)
            continue
        hit = None
        for r in range(step, max_r + 1, step):
            n = max(8, int(2 * math.pi * r / step))
            for k in range(n):
                a = 2 * math.pi * k / n
                x, y = p[0] + r * math.cos(a), p[1] + r * math.sin(a)
                # [sogate3 gate] a moved node keeps to its floor: at most a step (18u) above it - up to `lift` (38u) put
                # one on a ledge 37u up at 865 821 (shot audit: a path point the player cannot stand on)
                g = ok(x, y, p[2], 18.0)
                if g is not None:
                    hit = (round(x), round(y), round(g, 1))
                    break
            if hit:
                break
        if hit:
            out.append(hit)
            moved += 1
        elif fl.ground(p[0], p[1], p[2] + lift, p[2] - 64.0) is not None:
            out.append(p)
        else:
            out.append(None)
            dropped += 1
    return out, moved, dropped


# [fl110 2026-12-22 bug-13771] the perch rule. navigate.cpp droptofloor puts every path node down with a 31u x 31u box
# (PLAYER_BASE_MIN / MAX, no height) from 36u over its origin (the converter writes floor + 16, so from floor + 52) through
# MASK_PATHSOLID - world brushes AND the solid inline props (fl_om_* script_objects). A node whose footprint reaches a
# prop or ledge top under that start (or a solid the start is inside) is put ON it: 1_3 node 581 (disc 1961, on the
# floor 6u from barrel fl_om_brl8) sat 51u up on the barrel top, the drop links out of it were one-way, and the pocket
# by (1028 -3073) where axis 43 spawns had no way out (no path to MG point 560). The converter's own brush index
# (flcover.Brushes) leaves the inline models out and counts player clip, which the path trace does not.
PATHSOLID = 1 | 0x100 | 0x800 | 0x2000 | 0x20000 | 0x40000000   # SOLID BBOX UNKNOWN2 FENCE MONSTERCLIP TRIGGER


class PathSolid:
    """MASK_PATHSOLID as the engine's path build sees it: the world brushes and the solid inline props placed by `ents`
    [kv lists with "model" "*N", "origin", "angles"], each prop brush's own planes turned into the world by its angles
    (plane-exact, like flcover.Brushes; a turned prop's world box only bounds the search)"""

    def __init__(self, B, ents=(), cell=128.0):
        in_model = {i for m in B.models for i in m["brushes"]}
        self.cell, self.items, self.g = cell, [], {}
        for i, b in enumerate(B.brushes):
            if i in in_model or not (B.shaders[b["shader"]][2] & PATHSOLID):
                continue
            self._add(b["bounds"][0], b["bounds"][1], [B.planes[p] for p, _s in b["sides"]])
        self.props = 0
        nworld = len(self.items)
        for kv in ents:
            d = dict(kv)
            m = d.get("model", "")
            if not m.startswith("*") or "origin" not in d:
                continue
            mi = int(m[1:]) - 1
            if not 0 <= mi < len(B.models):
                continue
            o = [float(v) for v in d["origin"].split()]
            a = [math.radians(float(v)) for v in d.get("angles", "0 0 0").split()]
            ax = _axis(a)
            for bi in B.models[mi]["brushes"]:
                b = B.brushes[bi]
                # box brushes only (a crate, a barrel, a door: add_brush_planes with no extra plane); a prop of thin
                # triangle slabs (the 1_3 falling walkway, the trucks) is a floor the engine stands nodes on - checked
                # on 1_3's .pth: every slab-prop hit was a node the engine stood on its floor
                if not (B.shaders[b["shader"]][2] & PATHSOLID) or len(b["sides"]) != 6:
                    continue
                lo, hi = b["bounds"]
                cs = [tuple(o[q] + x * ax[0][q] + y * ax[1][q] + z * ax[2][q] for q in range(3))
                      for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
                pw = []
                for p, _s in b["sides"]:
                    n0, n1, n2, d = B.planes[p]
                    nw = tuple(n0 * ax[0][q] + n1 * ax[1][q] + n2 * ax[2][q] for q in range(3))
                    pw.append((nw[0], nw[1], nw[2], d + nw[0] * o[0] + nw[1] * o[1] + nw[2] * o[2]))
                self._add([min(c[q] for c in cs) for q in range(3)], [max(c[q] for c in cs) for q in range(3)], pw)
                self.props += 1
        self.prop_k = set(range(nworld, len(self.items)))

    def _add(self, lo, hi, planes):
        k = len(self.items)
        self.items.append((lo, hi, planes))
        for gx in range(int(lo[0] // self.cell), int(hi[0] // self.cell) + 1):
            for gy in range(int(lo[1] // self.cell), int(hi[1] // self.cell) + 1):
                self.g.setdefault((gx, gy), []).append(k)

    def box_hits_props(self, lo, hi):
        """box_hits against the props only"""
        if not hasattr(self, "prop_k"):
            self.prop_k = set(range(len(self.items) - self.props, len(self.items)))
        return self.box_hits(lo, hi, only=self.prop_k)

    def box_hits(self, lo, hi, only=None):
        c = [(lo[i] + hi[i]) / 2 for i in range(3)]
        h = [(hi[i] - lo[i]) / 2 for i in range(3)]
        seen = set()
        for gx in range(int(lo[0] // self.cell), int(hi[0] // self.cell) + 1):
            for gy in range(int(lo[1] // self.cell), int(hi[1] // self.cell) + 1):
                for k in self.g.get((gx, gy), ()):
                    if k in seen or (only is not None and k not in only):
                        continue
                    seen.add(k)
                    blo, bhi, planes = self.items[k]
                    if any(lo[i] >= bhi[i] or hi[i] <= blo[i] for i in range(3)):
                        continue
                    if planes is None or all(
                            n0 * c[0] + n1 * c[1] + n2 * c[2] - (abs(n0) * h[0] + abs(n1) * h[1] + abs(n2) * h[2]) < d - 0.01
                            for n0, n1, n2, d in planes):
                        return True
        return False


def _axis(a):
    """q_math AngleVectors (pitch, yaw, roll in radians) -> forward, left, up (the engine's bmodel axis)"""
    sp, sy, sr = math.sin(a[0]), math.sin(a[1]), math.sin(a[2])
    cp, cy, cr = math.cos(a[0]), math.cos(a[1]), math.cos(a[2])
    fw = (cp * cy, cp * sy, -sp)
    rt = (-sr * sp * cy + cr * sy, -sr * sp * sy - cr * cy, -sr * cp)
    up = (cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp)
    return fw, tuple(-v for v in rt), up


HALF = 15.5   # navigate.cpp PLAYER_BASE_MIN / MAX
EDGE = 1.0    # the written origin is rounded to the unit: a box that only grazes a wall (< 1u) is not counted


def perched(ps, x, y, zb, g, step=18.0):
    """True when the engine's drop of a node written at zb + 16 over floor g lands on a solid prop instead of that
    floor: a box prop in its 31u footprint between a step over the floor and the drop's start (zb + 52). Props only:
    the entity clip is the prop's own brush planes, which this reproduces (1_3 .pth: the 8 nodes the engine put on a
    prop - barrels 315 / 509 / 581, crates 525 / 1038 / 1198 / 1199 / 1216 - all found, none extra); the world's own
    ledges are not predicted (a plane test against the world brushes claimed 31 nodes the engine stood on their floor)"""
    top = zb + 52.0
    h = HALF - EDGE
    return top > g + step and ps.box_hits_props((x - h, y - h, g + step + 0.5), (x + h, y + h, top))


LINK_R = 160.0   # [bug-13816] the nodes a moved perch must still walk to


def walk_clear(ps, x1, y1, x2, y2, gz, every=8.0):
    """a straight walk from (x1, y1) to (x2, y2) on floor gz: the engine's CheckMove box (HALF) plus EDGE of margin, from
    a step over the floor to 52u, every `every` units, meets no solid prop (the world is not modelled: see perched()).
    HALF - EDGE missed brl8's corner by 0.9u (581 -> 563, the one link the pen needs)"""
    h = HALF + EDGE
    d = math.hypot(x2 - x1, y2 - y1)
    n = max(1, int(d / every))
    for i in range(n + 1):
        t = i / n
        px, py = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        if ps.box_hits_props((px - h, py - h, gz + 18.5), (px + h, py + h, gz + 52.0)):
            return False
    return True


def perch(nodes, ps, fl, max_r=48, step=8, others=(), keep=()):
    """each node (x, y, zb, g) - written at zb + 16, floor g - the engine would put on a prop or ledge (perched()) moves
    to the nearest spot within max_r (rings of `step`u, deterministic) whose floor is within a step of g, whose drop lands
    on it and whose body box (step to 94u) is clear; the moved node is written at its floor. None there: left as it was.
    keep: [(x, y)] reviewed spots (fl_levels nav_settle_keep): a node within 16u of one stays where it is.
    Returns (out [(x, y, zb, g)] aligned with nodes, moved, stuck)"""
    out, moved, stuck = [], 0, 0
    near = [(o[0], o[1], o[2]) for o in others]
    for x, y, zb, g in nodes:
        if not perched(ps, x, y, zb, g) or any(math.hypot(x - k[0], y - k[1]) <= 16.0 for k in keep):
            out.append((x, y, zb, g))
            continue
        hit = None
        # [fl110 2026-12-22 bug-13816] the spot must also keep the node's way out: of the free spots, the one with the most
        # clear walks (a body-wide box, every 8u, against the props) to the unperched nodes within LINK_R wins, the nearer
        # on a tie. Nearest-free alone put 1_3's 581 west of barrel brl8, where the barrel cuts it off from 563 - the only
        # way out of axis 43's pen (d13n: the pen {562 580 581 1818} became a closed 4-node island). FL_PERCH_LINK=0 = nearest
        nb = [(q[0], q[1], q[3]) for q in nodes if (q[0] - x) ** 2 + (q[1] - y) ** 2 < LINK_R ** 2 and (q[0], q[1]) != (x, y)
              and abs(q[3] - g) < 24 and not perched(ps, q[0], q[1], q[2], q[3])] if os.environ.get("FL_PERCH_LINK", "1") != "0" else []
        best = None
        for r in range(step, max_r + 1, step):
            n = max(8, int(2 * math.pi * r / step))
            for k in range(n):
                a = 2 * math.pi * k / n
                x2, y2 = x + r * math.cos(a), y + r * math.sin(a)
                g2 = fl.ground(x2, y2, g + 18.0, g - 18.0)
                if g2 is None or perched(ps, x2, y2, g2, g2):
                    continue
                if ps.box_hits((x2 - HALF, y2 - HALF, g2 + 18.5), (x2 + HALF, y2 + HALF, g2 + 94.0)):
                    continue
                if any((x2 - q[0]) ** 2 + (y2 - q[1]) ** 2 < 16.0 ** 2 and abs(g2 - q[2]) < 48 for q in near):
                    continue
                sc = sum(1 for q in nb if walk_clear(ps, x2, y2, q[0], q[1], min(g2, q[2])))
                if best is None or sc > best[0]:
                    best = (sc, (round(x2), round(y2), round(g2, 1), round(g2, 1)))
                if not nb:
                    break
            if best is not None and (not nb or best[0] == len(nb)):
                break
        if best is not None:
            hit = best[1]
        if hit:
            out.append(hit)
            near.append(hit[:3])
            moved += 1
        else:
            out.append((x, y, zb, g))
            stuck += 1
    return out, moved, stuck


NET_CELL = 256.0


def nets(n, edges):
    """net id per navpoint: the components of the disc's links, numbered 1.. by size (largest first, ties by lowest
    navpoint index) - the disc's separate nets (1_1: 9)"""
    par = list(range(n))

    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for i, j in edges:
        par[f(i)] = f(j)
    root = [f(i) for i in range(n)]
    size = {}
    for i, r in enumerate(root):
        size.setdefault(r, [0, i])[0] += 1
    order = sorted(size, key=lambda r: (-size[r][0], size[r][1]))
    rank = {r: k for k, r in enumerate(order, 1)}
    return [rank[r] for r in root]


def net_lines(nav_pos, edges, grid=None, cover=None):
    """[sogate2 2026-11-29] level.fl_navc / fl_navcn / fl_navcc for the map script (fl_net): every navpoint with its net
    id, bucketed by 256u cell (key "<cx>_<cy>", cx = int(x / 256) truncated toward zero, as the script's int() does), its
    z on the floor under it when the collision has one. The original's soldiers walk only their own net (nav_edges); the
    script keeps a man's goals on his net with it. cover: flcover points (dicts with k / pos) -> level.fl_cov_net[k], the
    net of the navpoint nearest each (0 = none within 384u)."""
    ids = nets(len(nav_pos), edges)
    cells = {}
    pts = []
    for i, p in enumerate(nav_pos):
        z = p[2]
        if grid is not None:
            g = grid.ground(p[0], p[1], p[2] + 64, p[2] - 128)
            if g is not None:
                z = g
        pts.append((p[0], p[1], z, ids[i]))
        cells.setdefault("%d_%d" % (int(p[0] / NET_CELL), int(p[1] / NET_CELL)), []).append(i)
    out = []
    for key in sorted(cells, key=lambda s: tuple(int(v) for v in s.split("_"))):
        ks = cells[key]
        for j, i in enumerate(ks, 1):
            x, y, z, nid = pts[i]
            out.append('\tlevel.fl_navc["%s"][%d] = ( %.0f %.0f %.0f )' % (key, j, x, y, z))
            out.append('\tlevel.fl_navcn["%s"][%d] = %d' % (key, j, nid))
        out.append('\tlevel.fl_navcc["%s"] = %d' % (key, len(ks)))
    for c in cover or ():
        cp = c["pos"]
        best = None
        for x, y, z, nid in pts:
            if abs(z - cp[2]) > 96:
                continue
            d = (x - cp[0]) ** 2 + (y - cp[1]) ** 2
            if d <= 384.0 ** 2 and (best is None or d < best[0]):
                best = (d, nid)
        out.append("\tlevel.fl_cov_net[%d] = %d" % (c["k"], 0 if best is None else best[1]))
    out.append("\tlevel.fl_nav_nets = %d" % (max(ids) if ids else 0))
    return out


def ai_pass(nav_pos, edges, tris, boxes, step=8.0, half=17.5, lift=18.0, top=94.0, reach=384.0, slide=16.0):
    """[sogate3 2026-11-29] the collision that stops an AI on one of the disc's own links (fl_levels "nav_ai_pass").
    The original's soldiers walk every link (its body ~20u, its wrap player-only); MOHAA's 31u AI box hit a fitted wrap
    column, a headroom cap or a wall triangle beside the link, and the engine's CheckMove (MASK_PATHSOLID) split the net
    (1_1: 22 links across .pth islands - the rubble by -6150 2300, the column at x 98..332 y 1601..1771). The AI box is
    swept along each link every `step` u, from `lift` (the engine's 18u step) to `top` over the floor; where it is stuck
    (no clear spot within `slide` u to either side: a choke, not a wall it slides along) a WALL triangle
    (|nz| < 0.7, never a floor) or a box it touches is returned, and the converter makes it player clip (+ weapon clip
    for the triangles, which stop bullets today) - the player and his bullets are blocked as before, the AI and the
    path graph pass, as on the disc. tris: [(a, b, c)]; boxes: [(lo, hi)]. -> (tri indices, box indices, links swept)"""
    import flgeom
    G = flgeom.TriGrid(tris)
    walls = set()
    for i, (a, b, c) in enumerate(tris):
        u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        ln = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
        if ln > 1e-9 and abs(n[2]) / ln < 0.7:
            walls.add(i)
    hz = (top - lift) / 2.0
    got_t, got_b, n_links = set(), set(), 0
    for i, j in edges:
        p, q = nav_pos[i], nav_pos[j]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L > reach:
            continue
        zp = G.ground(p[0], p[1], p[2] + 32, p[2] - 96)
        zq = G.ground(q[0], q[1], q[2] + 32, q[2] - 96)
        if zp is None or zq is None:
            continue
        n_links += 1
        ns = max(1, int(L // step))
        sx, sy = -(q[1] - p[1]) / (L or 1.0), (q[0] - p[0]) / (L or 1.0)     # the link's side direction
        for k in range(ns + 1):
            f = k / ns
            x, y = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
            zl = zp + (zq - zp) * f
            z = G.ground(x, y, zl + 24, zl - 48)
            z = zl if z is None else z
            # only a CHOKE: the engine's walk slides along a wall, so a box that clears within `slide` u to either side
            # of the link passes there already and nothing is changed
            hit = None
            for off in [0.0] + [sg * o for o in range(4, int(slide) + 1, 4) for sg in (1.0, -1.0)]:
                ht, hb = _ai_box(G, walls, boxes, x + sx * off, y + sy * off, z, half, lift, hz, top)
                if not ht and not hb:
                    hit = None
                    break
                if off == 0.0:
                    hit = (ht, hb)
            if hit:
                got_t.update(hit[0])
                got_b.update(hit[1])
    return got_t, got_b, n_links


def _ai_box(G, walls, boxes, x, y, z, half, lift, hz, top):
    """the wall triangles and boxes an AI box at (x, y) over floor z touches (from `lift` to `top`)"""
    import flgeom
    c = (x, y, z + lift + hz)
    ht = [t for t in G.near(x, y, half + 4) if t in walls and flgeom.tri_box(c, (half, half, hz), *G.tris[t])]
    hb = [bi for bi, (lo, hi) in enumerate(boxes) if lo[0] <= x + half and hi[0] >= x - half and lo[1] <= y + half
          and hi[1] >= y - half and lo[2] <= z + top and hi[2] >= z + lift]
    return ht, hb