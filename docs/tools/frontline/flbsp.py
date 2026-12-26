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
Terrain / static models / sphere lights are left empty; the light grid is written only when `light_grid` is set.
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
        self.late_entities = []    # [hotfix 1.10.91] written after every other entity (the glass panes), see late_entity
        self.light_gain = 1.0      # every drawvert colour is multiplied by this when written (see flconvert)
        # [r100 glass_r100] model light grid: None = none written (the renderer lights models at a flat 150), else
        # dict(default=(r, g, b), boxes=[((lo xyz), (hi xyz), (r, g, b)), ...]) in map units / grid bytes (_light_grid)
        self.light_grid = None
        self.vis_cell = 0          # >0: leafs no wider than this, clustered on a 2D grid of this size
        self.vis_radius = 0        # cluster sees cluster when their cell centres are within this distance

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

    def add_face(self, shader_ix, verts, indexes, normal):
        """[flfix2 bug-11058] one planar surface (MST_PLANAR, plane normal in the third lightmap vector): the engine's
        portal sky test only takes planar faces."""
        ix = self.add_soup(shader_ix, verts, indexes)
        self.surfaces[ix]["planar"] = tuple(float(c) for c in normal)
        return ix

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

    def add_prism(self, shader_ix, a, b, c, thickness, centered=False):
        """Thin convex brush on triangle abc. centered=False: the slab lies behind the face (front face = abc's
        normal). centered=True: the slab straddles the face (+-thickness/2) - independent of the source winding,
        which Frontline's collision does not keep consistent (a reversed floor would otherwise grow a slab
        UPWARD and every such triangle becomes a step the navmesh cannot climb)."""
        n = _norm(_cross(_sub(b, a), _sub(c, a)))
        if n is None:
            return None
        d = _dot(n, a)
        front = thickness / 2.0 if centered else 0.0
        back_d = thickness - front
        top = [(p[0] + n[0] * front, p[1] + n[1] * front, p[2] + n[2] * front) for p in (a, b, c)]
        back = [(p[0] - n[0] * back_d, p[1] - n[1] * back_d, p[2] - n[2] * back_d) for p in (a, b, c)]
        planes = [(n, d + front), ((-n[0], -n[1], -n[2]), -(d - back_d))]
        for p, q in ((a, b), (b, c), (c, a)):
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

    def late_entity(self, kv):
        """[hotfix 1.10.91, sohotfix] an entity spawned after every other one. The 191 glass panes (flglass.emit) were added
        ahead of the set-piece meshes, so every later entity spawned ~191 numbers higher, and on the live engine the jeep
        body / wheels / .30 cal (script_object entnum 204-228) stopped drawing (only their shadow showed); written last,
        the pre-glass entity numbers come back and the jeep draws. Inline model numbers are not the cause (measured)."""
        self.late_entities.append(kv)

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
    def _light_grid(self, wlo, whi):
        """[r100 glass_r100] MOHAA light grid lumps (palette 16, offsets 17, data 18) from self.light_grid: every 32u
        cell takes the colour of the first box holding its centre, else the default. The MOHAA grid stores ONE colour per
        cell (renderergl1 tr_light.c R_GetLightingGridValue; renderergl2 R_GetLightingGridValueSingle feeds the model's
        sphere lighting), so a disc light set (ambient + directional) is folded into one colour by the caller.
        Layout = the engine's reader: offsets[x] (high byte << 8) + offsets[bx + y + by * x]; per column a run list,
        byte c >= 0 = c + 2 cells of the next byte's palette index, c < 0 = -c literal indexes (ported from
        ea/flbsp.py _light_grid, which writes one colour per whole column)."""
        def f32(x):
            return struct.unpack("<f", struct.pack("<f", x))[0]
        G = 32.0
        org, bnd = [], []
        for k in range(3):
            o = G * math.ceil(f32(wlo[k]) / G)
            m = G * math.floor(f32(whi[k]) / G)
            org.append(o)
            bnd.append(int((m - o) / G + 1))
        bx, by, bz = bnd
        if bx < 2 or by < 2 or bz < 2 or bx * by > 6000000:
            return None
        cols = [tuple(int(max(1, min(255, round(c)))) for c in self.light_grid["default"])]
        boxes = []
        for lo, hi, rgb in self.light_grid.get("boxes", []):
            rgb = tuple(int(max(1, min(255, round(c)))) for c in rgb)
            if rgb not in cols:
                cols.append(rgb)
            boxes.append((lo, hi, cols.index(rgb) + 1))
        if len(cols) > 255:
            return None
        pal = bytearray(768)                     # index 0 = "no light here" to the renderer, never used
        for i, c in enumerate(cols, 1):
            pal[i * 3:i * 3 + 3] = bytes(c)
        def enc(cells):
            out = bytearray()
            cells = list(cells) + [cells[-1]] * 2       # the reader looks one cell past the top
            i = 0
            while i < len(cells):
                j = i
                while j < len(cells) and cells[j] == cells[i] and j - i < 129:
                    j += 1
                if j - i >= 2:
                    out += bytes([j - i - 2, cells[i]])
                else:
                    out += bytes([255, cells[i]])        # -1: one literal cell
                i = j
            return bytes(out + bytes([127, cells[-1]]))
        data, block = bytearray(), {}
        offs = [0] * (bx + bx * by)
        zc = [org[2] + G * z for z in range(bz)]
        for x in range(bx):
            cx = org[0] + G * x
            inx = [b for b in boxes if b[0][0] <= cx <= b[1][0]]
            row = []
            for y in range(by):
                cy = org[1] + G * y
                bb = [b for b in inx if b[0][1] <= cy <= b[1][1]]
                cells = []
                for z in zc:
                    ix = 1
                    for lo, hi, k in bb:
                        if lo[2] <= z <= hi[2]:
                            ix = k
                            break
                    cells.append(ix)
                e = enc(cells)
                if e not in block:
                    block[e] = len(data)
                    data += e
                row.append(block[e])
            base = min(row) >> 8
            if max(row) - (base << 8) > 65535:
                return None
            for y, o in enumerate(row):
                offs[bx + y + by * x] = o - (base << 8)
            offs[x] = base
        if max(offs[:bx]) > 65535:
            return None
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
            lg = self.light_gain
            # [nij31 9v] QA aid: FL_DEBUGVC=<byte> sets every vertex colour to that disc byte (before the gain) -> with
            # FL_DEBUGLIGHT a screenshot reads the engine's own vertex-light gain against a known input
            dvc = int(os.environ["FL_DEBUGVC"]) if os.environ.get("FL_DEBUGVC", "").isdigit() else None
            for xyz, st, nrm, rgba in s["verts"]:
                if dvc is not None:
                    rgba = (dvc, dvc, dvc, rgba[3])
                if lg != 1.0:
                    rgba = tuple(min(255, int(c * lg + 0.5)) for c in rgba[:3]) + (rgba[3],)
                sv += struct.pack("<3f2f2f3f4B", *xyz, *st, 0.0, 0.0, *nrm, *rgba)
            si += struct.pack(f"<{len(s['indexes'])}i", *s["indexes"])
            pn = s.get("planar")
            ss_ += struct.pack("<12i3f9f2if", s["shader"], -1, 1 if pn else 3, nverts, len(s["verts"]), nidx, len(s["indexes"]),
                               -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, *(pn or (0, 0, 0)), 0, 0, 0.0)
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
        if self.light_grid:
            _g = self._light_grid(wlo, whi)
            if _g:
                lumps[16], lumps[17], lumps[18] = _g

        ent = ""
        for kv in self.entities + self.late_entities:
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
