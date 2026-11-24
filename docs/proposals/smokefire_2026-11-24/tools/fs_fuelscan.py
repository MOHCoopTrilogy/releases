"""fs_fuelscan.py - where can fire spread? Reads every retail AA/SH/BT BSP (read-only, from the GOG paks) and reports
the area of upward-facing flammable surface (SURF_WOOD / GRASS / FOLIAGE / PAPER / CARPET, the bits the `traced`
script command returns) per map, plus the densest 512 u cells - the candidate fuel zones and test spots for
coop_mod/firespread.scr (PLAN.md 6b).

    python fs_fuelscan.py [mapfilter] [--json out.json]
"""
import glob, json, math, os, re, struct, sys, zipfile
from collections import defaultdict

GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
FLAM = {0x2000: "paper", 0x4000: "wood", 0x80000: "grass", 0x2000000: "foliage", 0x8000000: "carpet"}
FLAMMASK = sum(FLAM)
CELL = 512


def lumps(b):
    ident, ver, _ = struct.unpack_from("<4sii", b, 0)
    L = [struct.unpack_from("<ii", b, 12 + 8 * i) for i in range(28)]
    if ver <= 18:  # older layout: lumps past BRUSHES shifted by one
        L = L[:13] + L[14:] + [(0, 0)]
    return ver, L


def scan(b):
    ver, L = lumps(b)
    o, n = L[0]
    shaders = []
    for i in range(n // 140):
        name, sf, cf = struct.unpack_from("<64sii", b, o + 140 * i)
        shaders.append((name.split(b"\0")[0].decode("latin-1"), sf & 0xFFFFFFFF, cf))
    vo, vn = L[4]
    io_, in_ = L[5]
    so, sn = L[3]
    # dsurface_t: shaderNum fogNum surfaceType firstVert numVerts firstIndex numIndexes lm(5i) lmOrigin(3f) lmVecs(9f) pw ph subdiv(f)
    ssz = 4 * 27
    mo, _ = L[13]  # world model (model 0) only: inline brush models (doors, crates) sit at their own origin
    f0, nsurf = struct.unpack_from("<2i", b, mo + 24)
    cells = defaultdict(float)
    area = defaultdict(float)
    for i in range(f0, f0 + nsurf):
        sh, _, st, fv, nv, fi, ni = struct.unpack_from("<7i", b, so + ssz * i)
        if sh < 0 or sh >= len(shaders) or st not in (1, 3):
            continue
        sf = shaders[sh][1]
        if not sf & FLAMMASK:
            continue
        cls = [v for k, v in FLAM.items() if sf & k][0]
        V = [struct.unpack_from("<3f", b, vo + 44 * (fv + k)) for k in range(nv)]
        for t in range(0, ni, 3):
            a, bb, c = (V[struct.unpack_from("<i", b, io_ + 4 * (fi + t + j))[0]] for j in range(3))
            u = [bb[k] - a[k] for k in range(3)]
            w = [c[k] - a[k] for k in range(3)]
            nx, ny, nz = u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]
            ar = 0.5 * math.sqrt(nx * nx + ny * ny + nz * nz)
            if ar <= 0 or nz / (2 * ar) < 0.7:  # walkable, upward-facing only
                continue
            cx, cy, cz = ((a[k] + bb[k] + c[k]) / 3 for k in range(3))
            cells[(int(cx // CELL), int(cy // CELL), cls, int(cz // 256))] += ar
            area[cls] += ar
    # LOD terrain: each patch is 512 x 512, origin x*64, y*64
    to, tn = L[22]
    for i in range(tn // 388):
        x, y = struct.unpack_from("<bb", b, to + 388 * i + 36)
        bh, ish = struct.unpack_from("<hH", b, to + 388 * i + 38)
        if ish >= len(shaders) or not shaders[ish][1] & FLAMMASK:
            continue
        cls = [v for k, v in FLAM.items() if shaders[ish][1] & k][0]
        cells[(int(x * 64 // CELL), int(y * 64 // CELL), cls, int(bh // 256))] += 512 * 512 / 4
        area[cls] += 512 * 512
    return shaders, area, cells


def main():
    flt = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else ""
    out = {}
    for pak in sorted(glob.glob(os.path.join(GOG, "main*", "*.pk3"))):
        z = zipfile.ZipFile(pak)
        for nm in z.namelist():
            m = re.match(r"maps/([^/]+)\.bsp$", nm, re.I)
            if not m or flt not in m.group(1).lower() or m.group(1).lower().startswith(("dm/", "obj/")):
                continue
            mp = m.group(1).lower()
            shaders, area, cells = scan(z.read(nm))
            top = sorted(cells.items(), key=lambda kv: -kv[1])[:5]
            out[mp] = {"area_m2": {k: round(v / 1600) for k, v in area.items()},  # 40 u ~ 1 m
                       "cells": [{"x": (k[0] + .5) * CELL, "y": (k[1] + .5) * CELL, "zband": k[3] * 256,
                                  "cls": k[2], "m2": round(v / 1600)} for k, v in top]}
            print("%-10s %-48s %s" % (mp, " ".join("%s=%d" % kv for kv in sorted(out[mp]["area_m2"].items())),
                                     " | ".join("%s@%d,%d,%d:%d" % (c["cls"], c["x"], c["y"], c["zband"], c["m2"])
                                                for c in out[mp]["cells"][:3])))
    if "--json" in sys.argv:
        json.dump(out, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)


if __name__ == "__main__":
    main()
