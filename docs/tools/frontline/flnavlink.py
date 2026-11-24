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


def edge_links(nav_pos, edges, nodes, bru, grid, lift, spacing=128.0, log=None):
    """new node positions [(x, y, floor z)] along the disc links (`edges` [(i, j)] into `nav_pos` [(x, y, z)] map units)
    whose ends land on different predicted islands of `nodes` [(x, y, floor z)] (the kept navpoints + cover nodes)"""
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
