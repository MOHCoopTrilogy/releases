#!/usr/bin/env python3
"""Minimal MOHAA BSP (version 19) writer. Our own code; stdlib only.

The spec is the engine itself: openmohaa-hzm/code/qcommon/qfiles.h (lumps,
structs) and cm_load.c / renderergl*/tr_bsp.c (what the loaders require).

What it emits:
  * render geometry as MST_TRIANGLE_SOUP surfaces, lightmap -1, vertex colour
    = the source's baked light (the renderer uses LIGHTMAP_BY_VERTEX for soups)
  * collision as convex brushes. CM_BoundBrush reads the brush bounds from
    sides 0..5, so every brush starts with its 6 axial planes (-x,+x,-y,+y,
    -z,+z) exactly like q3map's bevels.
  * an axis-aligned kd-tree of nodes/leafs, one cluster (0), one area (0), no
    visibility lump (CM and the renderer treat that as "everything visible")
  * model 0 = the world, plus optional inline brush models (*1, *2 ...)
  * the entity string
Light grid / terrain / static models / sphere lights are left empty.
Everything is written in a fixed order so the output is byte-deterministic.
"""
import os
import math
import struct
import zlib

import flvis

HEADER_LUMPS = 28
L_SHADERS, L_PLANES, L_LIGHTMAPS, L_SURFACES, L_DRAWVERTS, L_DRAWINDEXES = 0, 1, 2, 3, 4, 5
L_LEAFBRUSHES, L_LEAFSURFACES, L_LEAFS, L_NODES, L_SIDEEQ, L_BRUSHSIDES, L_BRUSHES = 6, 7, 8, 9, 10, 11, 12
L_MODELS, L_ENTITIES = 13, 14

CONTENTS_SOLID = 1
SURF_NODRAW = 0x80
SURF_NOLIGHTMAP = 0x100


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a):
    l = math.sqrt(_dot(a, a))
    return (a[0] / l, a[1] / l, a[2] / l) if l > 1e-12 else None


def edge_bevels(pts, edges, planes):
    """[sofix 2026-12-23, bug-13990] q3map's AddBrushBevels for a thin sheet: the (normal, dist) planes a swept BOX needs along
    the sheet's slanted edges. The engine moves each side out by the box and clips against the sides alone
    (CM_TraceThroughBrush), so where two sloped faces meet at a sharp angle and no side stands across the edge, the grown
    brush runs far past the sheet: a man was stopped, or lifted 5.9u (the 1_1 nest gunner), by a triangle that lay 16u away.
    One plane per slanted edge and axis, on the edge, with the whole sheet behind it; put SLACK further out so it never
    touches the sheet itself: the navmesh's windings and every point trace (bullets) are the same as without it."""
    SLACK = 0.02
    out = []
    ns = [n for n, _d in planes]
    for i, j in edges:
        e = _sub(pts[j], pts[i])
        for ax in range(3):
            w = [0.0, 0.0, 0.0]
            w[(ax + 1) % 3], w[(ax + 2) % 3] = e[(ax + 2) % 3], -e[(ax + 1) % 3]
            if math.sqrt(sum(x * x for x in w)) < 0.05:
                continue                        # the edge runs along this axis
            w = _norm(tuple(w))
            if w is None or max(abs(x) for x in w) > 0.99999:
                continue                        # the box side is already there
            for s in (1.0, -1.0):
                q = (w[0] * s, w[1] * s, w[2] * s)
                d = max(_dot(q, p) for p in pts)
                if d - max(_dot(q, pts[i]), _dot(q, pts[j])) > 0.01:
                    continue                    # part of the sheet stands in front: no outer edge that way
                if any(_dot(q, n) > 0.9999 for n in ns):
                    continue
                ns.append(q)
                out.append((q, d + SLACK))
    return out


class BSP:
    def __init__(self):
        self.shaders = []          # (name, surfaceFlags, contentFlags)
        self._shader_ix = {}
        self.planes = []           # (nx,ny,nz,d) stored in +/- pairs
        self._plane_ix = {}
        self.surfaces = []         # dict(shader, verts[(xyz, st, normal, rgba)], indexes, bounds)
        self.brushes = []          # dict(shader, sides[(plane, shader)], bounds)
        self.models = []           # extra inline models: dict(surfaces[ids], brushes[ids])
        self.entities = []         # list of ordered (key, value) lists
        self.vis_cell = 0          # >0: leafs no wider than this, clustered on a 2D grid of this size
        self.vis_radius = 0        # cluster sees cluster when their cell centres are within this distance
        self.grid_light = 0.0      # >0: write an entity light grid from the world vertex colours, times this gain
        self.light_volumes = []    # [bloommix] opt-in interior volumes [(centre, yaw, hx, hy, hz)] for the light grid
        self.probe_volumes = []    # 0.7.48 (EA) [(box, eairrad volume in map xy, name)]: columns inside take the probe blend
        self.probe_gain = 60.0     # probe mean irradiance (texture multiplier) -> grid colour
        # MOHAA static models (LUMP_STATICMODELDEF 25 / DATA 24): (model path, origin, angles, scale, rgb per vertex)
        # render-only, client-side, no entity; the renderer walks them all (frustum + radius cull, no leaf lists)
        self.static_models = []

    # ---------- tables ----------
    def shader(self, name, surface_flags=0, content_flags=0):
        if name not in self._shader_ix:
            self._shader_ix[name] = len(self.shaders)
            self.shaders.append((name, surface_flags, content_flags))
        return self._shader_ix[name]

    def plane(self, n, d):
        key = (round(n[0], 5), round(n[1], 5), round(n[2], 5), round(d, 3))
        if key in self._plane_ix:
            return self._plane_ix[key]
        neg = (-key[0], -key[1], -key[2], -key[3])
        if neg in self._plane_ix:
            return self._plane_ix[neg] ^ 1
        ix = len(self.planes)
        self.planes.append(key)
        self.planes.append(neg)
        self._plane_ix[key] = ix
        self._plane_ix[neg] = ix + 1
        return ix

    # ---------- content ----------
    def add_soup(self, shader_ix, verts, indexes):
        """verts: list of (xyz, st, normal, rgba); indexes: flat triangle list."""
        lo = [min(v[0][k] for v in verts) for k in range(3)]
        hi = [max(v[0][k] for v in verts) for k in range(3)]
        self.surfaces.append({"shader": shader_ix, "verts": verts, "indexes": list(indexes), "bounds": (lo, hi)})
        return len(self.surfaces) - 1

    def add_brush_planes(self, shader_ix, planes_nd, lo, hi):
        """planes_nd: extra (normal, dist) planes; 6 axial bevels are prepended."""
        sides = []
        for axis in range(3):
            for sign in (-1, 1):
                n = [0.0, 0.0, 0.0]
                n[axis] = float(sign)
                d = -lo[axis] if sign < 0 else hi[axis]
                sides.append((self.plane(tuple(n), d), shader_ix))
        for n, d in planes_nd:
            pn = self.plane(n, d)
            # [bug-10605] never two sides on the SAME plane: an axis-aligned face (a flat floor's top = its +z bevel)
            # would be listed twice, and the winding builders (q3 ChopWindingInPlace, epsilon 0: a winding with no
            # point in front is freed) delete BOTH copies - flat floors lost their walk face and the navmesh had holes
            if any(pn == s[0] for s in sides):
                continue
            sides.append((pn, shader_ix))
        self.brushes.append({"shader": shader_ix, "sides": sides, "bounds": (list(lo), list(hi))})
        return len(self.brushes) - 1

    def add_prism(self, shader_ix, a, b, c, thickness, centered=False, vertical_sides=False):
        """Thin convex brush on triangle abc. centered=False: the slab lies behind the face (front face = abc's
        normal). centered=True: the slab straddles the face (+-thickness/2) - independent of the source winding,
        which Frontline's collision does not keep consistent (a reversed floor would otherwise grow a slab
        UPWARD and every such triangle becomes a step the navmesh cannot climb).
        vertical_sides=True (a floor-like triangle, |normal z| >= 0.5): the edge faces stand vertical over the
        triangle's edges instead of square to its tilt. A tilted slab's square edge face leans over its uphill
        neighbour - a steep (55-60 degree) sliver standing up to 2u proud where a flat floor meets a downslope, and
        the engine's step-up lands on it, finds it too steep and takes the step back (PM_StepSlideMove): the player
        stood still at the bridge's west end, eastbound only, at walking speed. A vertical face is a plain 0-2u
        riser the step-up always clears."""
        n = _norm(_cross(_sub(b, a), _sub(c, a)))
        if n is None:
            return None
        d = _dot(n, a)
        front = thickness / 2.0 if centered else 0.0
        back_d = thickness - front
        vert = vertical_sides and abs(n[2]) >= 0.5
        if vert:
            top = [(p[0], p[1], p[2] + front / n[2]) for p in (a, b, c)]
            back = [(p[0], p[1], p[2] - back_d / n[2]) for p in (a, b, c)]
        else:
            top = [(p[0] + n[0] * front, p[1] + n[1] * front, p[2] + n[2] * front) for p in (a, b, c)]
            back = [(p[0] - n[0] * back_d, p[1] - n[1] * back_d, p[2] - n[2] * back_d) for p in (a, b, c)]
        planes = [(n, d + front), ((-n[0], -n[1], -n[2]), -(d - back_d))]
        for p, q in ((a, b), (b, c), (c, a)):
            if vert:
                e = _norm((q[1] - p[1], -(q[0] - p[0]), 0.0))
                if e is not None:
                    opp = c if (p, q) == (a, b) else (a if (p, q) == (b, c) else b)
                    if _dot(e, opp) - _dot(e, p) > 0:
                        e = (-e[0], -e[1], -e[2])
            else:
                e = _norm(_cross(_sub(q, p), n))       # outward for a CCW-from-front triangle
            if e is None:
                return None
            planes.append((e, _dot(e, p)))
        pts = top + back
        lo = [min(p[k] for p in pts) for k in range(3)]
        hi = [max(p[k] for p in pts) for k in range(3)]
        # the edge normals must point away from the opposite vertex
        for (e, dd), opp in zip(planes[2:], (c, a, b)):
            if _dot(e, opp) - dd > 0.01:
                return None
        if os.environ.get("FL_BEVELS"):      # [bug-13990] off since 1.10.116.2: a player could hang on a ledge in Nijmegen with them; FL_BEVELS=1 = on for tests
            planes = planes + edge_bevels(pts, ((0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (0, 3), (1, 4), (2, 5)), planes)
        return self.add_brush_planes(shader_ix, planes, lo, hi)

    def entity(self, kv):
        self.entities.append(kv)

    # ---------- tree ----------
    def _build_tree(self, surf_ids, brush_ids, max_items=24, max_depth=28):
        nodes, leafs, leafsurfs, leafbrushes = [], [], [], []
        sb = {i: self.surfaces[i]["bounds"] for i in surf_ids}
        bb = {i: self.brushes[i]["bounds"] for i in brush_ids}

        def bounds_of(ss, bs):
            lo, hi = [1e30] * 3, [-1e30] * 3
            for b in [sb[i] for i in ss] + [bb[i] for i in bs]:
                for k in range(3):
                    lo[k] = min(lo[k], b[0][k])
                    hi[k] = max(hi[k], b[1][k])
            if lo[0] > hi[0]:
                lo, hi = [0.0] * 3, [0.0] * 3
            return lo, hi

        def make_leaf(ss, bs, lo, hi):
            leafs.append((lo, hi, len(leafsurfs), len(ss), len(leafbrushes), len(bs)))
            leafsurfs.extend(sorted(ss))
            leafbrushes.extend(sorted(bs))
            return -(len(leafs))  # -(leaf+1)

        def rec(ss, bs, lo, hi, depth):
            big = False   # leaf size is not forced: big leaves get a see-all cluster instead (see the PVS below)
            if len(ss) + len(bs) <= max_items or depth >= max_depth:
                return make_leaf(ss, bs, lo, hi)
            if big:
                axis = 0 if hi[0] - lo[0] >= hi[1] - lo[1] else 1     # size split: x/y only, never z
            else:
                axis = max(range(3), key=lambda k: hi[k] - lo[k])
            cents = sorted([(sb[i][0][axis] + sb[i][1][axis]) / 2 for i in ss] +
                           [(bb[i][0][axis] + bb[i][1][axis]) / 2 for i in bs])
            split = float(round(cents[len(cents) // 2])) if cents else float(round((lo[axis] + hi[axis]) / 2))
            if not (lo[axis] + 1 < split < hi[axis] - 1) or (big and axis < 2 and len(ss) + len(bs) <= max_items):
                split = float(round((lo[axis] + hi[axis]) / 2))
            if not (lo[axis] < split < hi[axis]):
                return make_leaf(ss, bs, lo, hi)
            fs = [i for i in ss if sb[i][1][axis] > split]
            bs_ = [i for i in ss if sb[i][0][axis] < split]
            fb = [i for i in bs if bb[i][1][axis] > split]
            bb_ = [i for i in bs if bb[i][0][axis] < split]
            # items exactly on the plane on both sides: put them on both
            fs += [i for i in ss if sb[i][1][axis] == split == sb[i][0][axis]]
            tot = len(ss) + len(bs)
            if max(len(fs) + len(fb), len(bs_) + len(bb_)) > 0.9 * tot:
                return make_leaf(ss, bs, lo, hi)      # no real progress (big overlapping items): stop here
            n = [0.0, 0.0, 0.0]
            n[axis] = 1.0
            pnum = self.plane(tuple(n), split)
            me = len(nodes)
            nodes.append(None)
            flo, fhi = list(lo), list(hi)
            flo[axis] = split
            blo, bhi = list(lo), list(hi)
            bhi[axis] = split
            c0 = rec(fs, fb, flo, fhi, depth + 1)
            c1 = rec(bs_, bb_, blo, bhi, depth + 1)
            nodes[me] = (pnum, c0, c1, lo, hi)
            return me

        lo, hi = bounds_of(surf_ids, brush_ids)
        lo = [x - 64 for x in lo]
        hi = [x + 64 for x in hi]
        root = rec(list(surf_ids), list(brush_ids), lo, hi, 0)
        if root < 0:  # degenerate: a single leaf - still need one node
            n = (1.0, 0.0, 0.0)
            nodes.append((self.plane(n, hi[0] + 1), root, root, lo, hi))
        return nodes, leafs, leafsurfs, leafbrushes, (lo, hi)

    # ---------- write ----------
    def _light_grid(self, wlo, whi, gain):
        """MOHAA light grid (palette, offsets, data lumps) for a map whose only light is baked vertex colour.

        Without a grid the renderer lights every model at a fixed 150, which is daylight: on a night level the
        tanks and soldiers glowed against the ground they stood on. One grid column per 32u cell, the same light
        at every height, coloured from the world vertices around it (256u cells, smoothed), so a model takes the
        light of the ground it is on, a fire's baked glow included."""
        def f32(x):
            return struct.unpack("<f", struct.pack("<f", x))[0]
        org, bnd = [], []
        for k in range(3):
            o = 32.0 * math.ceil(f32(wlo[k]) / 32.0)
            m = 32.0 * math.floor(f32(whi[k]) / 32.0)
            org.append(o)
            bnd.append(int((m - o) / 32.0 + 1))
        bx, by = bnd[0], bnd[1]
        if bx < 2 or by < 2 or bx * by > 6000000:
            return None
        C = 8                                    # coarse cell = 8 columns = 256u
        cx, cy = bx // C + 2, by // C + 2
        acc = [[0.0, 0.0, 0.0, 0] for _ in range(cx * cy)]
        tot = [0.0, 0.0, 0.0, 0]
        for srf in self.surfaces:
            if "sky" in self.shaders[srf["shader"]][0].lower():
                continue
            for v in srf["verts"]:
                x = int((v[0][0] - org[0]) / (32.0 * C))
                y = int((v[0][1] - org[1]) / (32.0 * C))
                if 0 <= x < cx and 0 <= y < cy:
                    c = acc[x + y * cx]
                    r, g, b = v[3][0], v[3][1], v[3][2]
                    c[0] += r; c[1] += g; c[2] += b; c[3] += 1
                    tot[0] += r; tot[1] += g; tot[2] += b; tot[3] += 1
        if not tot[3]:
            return None
        mean = [tot[k] / tot[3] for k in range(3)]
        cell = [([c[0] / c[3], c[1] / c[3], c[2] / c[3]] if c[3] else None) for c in acc]
        for _pass in range(2):                   # empty cells take their neighbours' light, then one smoothing pass
            out = []
            for y in range(cy):
                for x in range(cx):
                    me = cell[x + y * cx]
                    if _pass == 0 and me is not None:
                        out.append(me)
                        continue
                    sm, n = [0.0, 0.0, 0.0], 0
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            xx, yy = x + dx, y + dy
                            if 0 <= xx < cx and 0 <= yy < cy and cell[xx + yy * cx] is not None:
                                q = cell[xx + yy * cx]
                                sm[0] += q[0]; sm[1] += q[1]; sm[2] += q[2]; n += 1
                    out.append([sm[k] / n for k in range(3)] if n else (None if _pass == 0 else list(mean)))
            cell = out
        cell = [c if c is not None else list(mean) for c in cell]
        # [bloommix 2026-11-15] interior volumes (the original's IrradianceVolumeTriggers, eazones.light_volumes): a column
        # whose centre lies in one takes the mean light of the world vertices INSIDE that volume, not the 256u outdoor
        # average that bled through the walls (a soldier in a dark hut was lit like the street). Empty = unchanged.
        vol_light = []
        for (vc, vyaw, vhx, vhy, vhz) in self.light_volumes:
            ca, sa = math.cos(math.radians(vyaw)), math.sin(math.radians(vyaw))
            sm, n = [0.0, 0.0, 0.0], 0
            for srf in self.surfaces:
                if "sky" in self.shaders[srf["shader"]][0].lower():
                    continue
                for v in srf["verts"]:
                    dx, dy, dz = v[0][0] - vc[0], v[0][1] - vc[1], v[0][2] - vc[2]
                    if abs(dz) <= vhz and abs(dx * ca + dy * sa) <= vhx and abs(dy * ca - dx * sa) <= vhy:
                        sm[0] += v[3][0]; sm[1] += v[3][1]; sm[2] += v[3][2]; n += 1
            if n:
                vol_light.append((vc, ca, sa, vhx, vhy, [sm[k] / n for k in range(3)]))
        self.light_volume_report = [(round(vl[0][0]), round(vl[0][1]), [round(x, 1) for x in vl[5]]) for vl in vol_light]
        probe_vol = []
        for pvt in self.probe_volumes:
            (pbox, pvol, pname), pfac = pvt[:3], (pvt[3] if len(pvt) > 3 else 1.0)
            (pc, pyaw, phx, phy, _phz) = pbox
            probe_vol.append((pc, math.cos(math.radians(pyaw)), math.sin(math.radians(pyaw)), phx, phy, pvol, pname,
                              pfac))
        self.probe_report = {}
        cols = []                                # per column, bilinear between the coarse cells
        for x in range(bx):
            fx = (x + 0.5) / C - 0.5
            x0 = max(0, min(cx - 2, int(math.floor(fx))))
            tx = max(0.0, min(1.0, fx - x0))
            for y in range(by):
                fy = (y + 0.5) / C - 0.5
                y0 = max(0, min(cy - 2, int(math.floor(fy))))
                ty = max(0.0, min(1.0, fy - y0))
                a_, b_ = cell[x0 + y0 * cx], cell[x0 + 1 + y0 * cx]
                c_, d_ = cell[x0 + (y0 + 1) * cx], cell[x0 + 1 + (y0 + 1) * cx]
                cols.append(tuple((a_[k] * (1 - tx) + b_[k] * tx) * (1 - ty) + (c_[k] * (1 - tx) + d_[k] * tx) * ty
                                  for k in range(3)))
                if vol_light:
                    px, py = org[0] + 32.0 * x, org[1] + 32.0 * y
                    hit = [vl[5] for vl in vol_light if abs((px - vl[0][0]) * vl[1] + (py - vl[0][1]) * vl[2]) <= vl[3]
                           and abs((py - vl[0][1]) * vl[1] - (px - vl[0][0]) * vl[2]) <= vl[4]]
                    if hit:
                        cols[-1] = tuple(sum(h[k] for h in hit) / len(hit) for k in range(3))
                if probe_vol:
                    import eairrad
                    px, py = org[0] + 32.0 * x, org[1] + 32.0 * y
                    ph = [pv for pv in probe_vol if abs((px - pv[0][0]) * pv[1] + (py - pv[0][1]) * pv[2]) <= pv[3]
                          and abs((py - pv[0][1]) * pv[1] - (px - pv[0][0]) * pv[2]) <= pv[4]]
                    if ph:
                        ph = [min(ph, key=lambda pv: pv[3] * pv[4])]     # the most specific volume holds the column
                        pe = [eairrad.probe_at(pv[5], px, py) for pv in ph]
                        prev = cols[-1]
                        cols[-1] = tuple(min(255.0, self.probe_gain * ph[0][7] * sum(e[k] for e in pe) / len(pe))
                                         for k in range(3))
                        for pv in ph:
                            rep = self.probe_report.setdefault(pv[6], [0, [0.0] * 3, [0.0] * 3])
                            rep[0] += 1
                            for k in range(3):
                                rep[1][k] += prev[k]
                                rep[2][k] += cols[-1][k]
        step = 1.0                               # coarsen until the map's colours fit the 255 palette slots
        while True:
            q = [(int(c[0] / step + 0.5), int(c[1] / step + 0.5), int(c[2] / step + 0.5)) for c in cols]
            uniq = sorted(set(q))
            if len(uniq) <= 255:
                break
            step *= 1.5
        pal = bytearray(768)                     # index 0 = "no light here" to the renderer, never used
        slot = {}
        for i, u in enumerate(uniq, 1):
            slot[u] = i
            for k in range(3):
                pal[i * 3 + k] = max(2, min(255, int(u[k] * step * gain + 0.5)))
        data = bytearray()
        for i in range(256):                     # a column: 64 runs of 129 cells of one colour (far taller than any map)
            data += bytes([127, i]) * 64
        offs = [0] * (bx + bx * by)
        n = 0
        for x in range(bx):
            for y in range(by):
                offs[bx + y + by * x] = slot[q[n]] * 128
                n += 1
        return bytes(pal), struct.pack("<%dH" % len(offs), *offs), bytes(data)

    def write(self, path):
        world_s = [i for i in range(len(self.surfaces)) if not any(i in m["surfaces"] for m in self.models)]
        world_b = [i for i in range(len(self.brushes)) if not any(i in m["brushes"] for m in self.models)]
        # order: world surfaces/brushes first, then each inline model's (contiguous ranges)
        s_order = world_s + [i for m in self.models for i in m["surfaces"]]
        b_order = world_b + [i for m in self.models for i in m["brushes"]]
        s_remap = {old: new for new, old in enumerate(s_order)}
        b_remap = {old: new for new, old in enumerate(b_order)}

        nodes, leafs, leafsurfs, leafbrushes, (wlo, whi) = self._build_tree(world_s, world_b)

        lumps = [b""] * HEADER_LUMPS
        lumps[L_SHADERS] = b"".join(
            struct.pack("<64sIII64s", n.encode()[:63], sf, cf, 0, b"") for n, sf, cf in self.shaders)
        lumps[L_PLANES] = b"".join(struct.pack("<4f", *p) for p in self.planes)

        sv, si, ss_ = bytearray(), bytearray(), bytearray()
        nverts = nidx = 0
        for old in s_order:
            s = self.surfaces[old]
            for v in s["verts"]:
                xyz, st, nrm, rgba = v[:4]
                # optional 5th vertex field = a second UV set, written into the lightmap texcoords
                # (EA two-layer terrain: stage 2 uses tcGen lightmap; surfaces stay lightmap -1)
                lm = v[4] if len(v) > 4 else (0.0, 0.0)
                sv += struct.pack("<3f2f2f3f4B", *xyz, *st, *lm, *nrm, *rgba)
            si += struct.pack(f"<{len(s['indexes'])}i", *s["indexes"])
            ss_ += struct.pack("<12i3f9f2if", s["shader"], -1, 3, nverts, len(s["verts"]), nidx, len(s["indexes"]),
                               -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0)
            nverts += len(s["verts"])
            nidx += len(s["indexes"])
        lumps[L_SURFACES], lumps[L_DRAWVERTS], lumps[L_DRAWINDEXES] = bytes(ss_), bytes(sv), bytes(si)

        lumps[L_LEAFSURFACES] = struct.pack(f"<{len(leafsurfs)}i", *[s_remap[i] for i in leafsurfs])
        lumps[L_LEAFBRUSHES] = struct.pack(f"<{len(leafbrushes)}i", *[b_remap[i] for i in leafbrushes])
        # Distance PVS (no portals): leaf cluster = its 2D grid cell; a cluster sees every cluster whose cell centre is
        # within vis_radius (+ a cell diagonal). The fog/farplane hides the cut. Lets the renderer skip most of an
        # open converted level per frame (GL2 at 3440x1440 dropped to ~31 fps drawing ~450k world tris).
        clus = [0] * len(leafs)
        vis = b""
        if self.vis_cell and leafs:
            cells = {}
            for k, (lo, hi, *_r) in enumerate(leafs):
                if max(hi[0] - lo[0], hi[1] - lo[1]) > 2 * self.vis_cell:
                    key = ("all", k)            # a big leaf: its own cluster that sees and is seen by everything
                else:
                    key = (int(((lo[0] + hi[0]) / 2) // self.vis_cell), int(((lo[1] + hi[1]) / 2) // self.vis_cell))
                clus[k] = cells.setdefault(key, len(cells))
            n = len(cells)
            nbytes = (n + 7) // 8
            keys = sorted(cells, key=lambda c: cells[c])
            r = self.vis_radius + 1.5 * self.vis_cell
            rows = []
            # per grid cell: floor and top height of the render geometry in it (for the 2.5D occluder test)
            zr = {}
            if getattr(self, "vis_occluders", None) is not None:
                sky = {i for i, (nm, _sf, _cf) in enumerate(self.shaders) if "/sky/" in nm}
                for srf in self.surfaces:
                    if srf["shader"] in sky:
                        continue
                    for v in srf["verts"]:
                        k = (int(v[0][0] // self.vis_cell), int(v[0][1] // self.vis_cell))
                        lohi = zr.get(k)
                        zr[k] = (min(lohi[0], v[0][2]), max(lohi[1], v[0][2])) if lohi else (v[0][2], v[0][2])
            seen_pair = {}
            self.vis_stats = {"pairs": 0, "occluded": 0}

            def sees(a, b):
                if a[0] == "all" or b[0] == "all":
                    return True
                d2 = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
                if d2 > (r / self.vis_cell) ** 2:
                    return False
                if not zr or d2 * self.vis_cell ** 2 <= flvis.NEAR ** 2 or a not in zr or b not in zr:
                    return True
                key = (min(a, b), max(a, b))
                if key not in seen_pair:
                    vc = self.vis_cell
                    A = (a[0] * vc, a[1] * vc, (a[0] + 1) * vc, (a[1] + 1) * vc, zr[a][0], zr[a][1])
                    Bc = (b[0] * vc, b[1] * vc, (b[0] + 1) * vc, (b[1] + 1) * vc, zr[b][0], zr[b][1])
                    v = flvis.visible(self.vis_occluders, A, Bc) or flvis.visible(self.vis_occluders, Bc, A)
                    seen_pair[key] = v
                    self.vis_stats["pairs"] += 1
                    self.vis_stats["occluded"] += (not v)
                return seen_pair[key]

            for a in keys:
                row = bytearray(nbytes)
                for b in keys:
                    if sees(a, b):
                        j = cells[b]
                        row[j >> 3] |= 1 << (j & 7)
                rows.append(bytes(row))
            vis = struct.pack("<ii", n, nbytes) + b"".join(rows)
        lumps[15] = vis
        lumps[L_LEAFS] = b"".join(
            struct.pack("<2i3i3i8i", clus[k], 0, *[int(math.floor(x)) for x in lo], *[int(math.ceil(x)) for x in hi],
                        fs, ns, fb, nb, 0, 0, 0, 0)
            for k, (lo, hi, fs, ns, fb, nb) in enumerate(leafs))
        lumps[L_NODES] = b"".join(
            struct.pack("<3i3i3i", p, c0, c1, *[int(math.floor(x)) for x in lo], *[int(math.ceil(x)) for x in hi])
            for p, c0, c1, lo, hi in nodes)

        bs, bsd = bytearray(), bytearray()
        nsides = 0
        for old in b_order:
            b = self.brushes[old]
            bs += struct.pack("<3i", nsides, len(b["sides"]), b["shader"])
            for pnum, sh in b["sides"]:
                bsd += struct.pack("<3i", pnum, sh, 0)
            nsides += len(b["sides"])
        lumps[L_BRUSHES], lumps[L_BRUSHSIDES] = bytes(bs), bytes(bsd)

        mods = [struct.pack("<3f3f4i", *wlo, *whi, 0, len(world_s), 0, len(world_b))]
        so, bo = len(world_s), len(world_b)
        for m in self.models:
            lo, hi = [1e30] * 3, [-1e30] * 3
            for i in m["surfaces"]:
                for k in range(3):
                    lo[k] = min(lo[k], self.surfaces[i]["bounds"][0][k]); hi[k] = max(hi[k], self.surfaces[i]["bounds"][1][k])
            for i in m["brushes"]:
                for k in range(3):
                    lo[k] = min(lo[k], self.brushes[i]["bounds"][0][k]); hi[k] = max(hi[k], self.brushes[i]["bounds"][1][k])
            mods.append(struct.pack("<3f3f4i", *lo, *hi, so, len(m["surfaces"]), bo, len(m["brushes"])))
            so += len(m["surfaces"]); bo += len(m["brushes"])
        lumps[L_MODELS] = b"".join(mods)
        if self.grid_light > 0:
            _g = self._light_grid(wlo, whi, self.grid_light)
            if _g:
                lumps[16], lumps[17], lumps[18] = _g

        if self.static_models:
            defs, data = bytearray(), bytearray()
            for model, org, ang, sc, rgbs in self.static_models:
                # firstVertexData counts BYTES of the 3-byte colour lump (the loader turns it into a color4ub offset)
                defs += struct.pack("<128s3f3ffii", model.encode()[:127], *org, *ang, sc, len(data), len(rgbs))
                for r, g, b_ in rgbs:
                    data += bytes((r, g, b_))
            lumps[24], lumps[25] = bytes(data), bytes(defs)
        ent = ""
        for kv in self.entities:
            ent += "{\n" + "".join(f'"{k}" "{v}"\n' for k, v in kv) + "}\n"
        lumps[L_ENTITIES] = ent.encode("latin-1") + b"\0"

        hdr_len = 12 + 8 * HEADER_LUMPS
        body, table = bytearray(), []
        for data in lumps:
            off = hdr_len + len(body)
            table.append((off if data else 0, len(data)))
            body += data
            while len(body) % 4:
                body += b"\0"
        checksum = zlib.crc32(bytes(body)) & 0x7FFFFFFF
        hdr = struct.pack("<4sii", b"2015", 19, checksum) + b"".join(struct.pack("<ii", o, l) for o, l in table)
        with open(path, "wb") as f:
            f.write(hdr + bytes(body))
        return {"surfaces": len(self.surfaces), "brushes": len(self.brushes), "planes": len(self.planes),
                "nodes": len(nodes), "leafs": len(leafs), "bytes": len(hdr) + len(body),
                "bounds": (wlo, whi)}
