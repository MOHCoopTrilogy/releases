"""fs_roofscan.py - what does firespread's roof test (fs_roofed: straight up from a point, the first CONTENTS_SOLID
world brush within 2048 u) hit over every info_pathnode of a retail map? Offline, from the BSP brushes (planes),
so invisible brushes (nodraw / clip) count exactly as the game's `traced ... 1` sees them.

    python fs_roofscan.py m5l2b m3l3 ...

Per map: pathnodes whose first solid hit is (a) none / sky = outdoors, (b) a drawn roof, (c) an INVISIBLE solid
brush (all sides SURF_NODRAW or the hit side nodraw) - the clip-ceiling case - and what lies above it.
"""
import glob, os, re, struct, sys, zipfile
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs_fuelscan as f

SURF_SKY, SURF_NODRAW = 0x4, 0x80


def load(mp):
    for pak in sorted(glob.glob(os.path.join(f.GOG, "main*", "*.pk3"))):
        z = zipfile.ZipFile(pak)
        n = "maps/%s.bsp" % mp
        if n in z.namelist():
            b = z.read(n)
    return b


def scan(mp):
    b = load(mp)
    ver, L = f.lumps(b)
    o, n = L[0]
    sh = [struct.unpack_from("<64sii", b, o + 140 * i) for i in range(n // 140)]
    sh = [(s[0].split(b"\0")[0].decode("latin-1"), s[1] & 0xFFFFFFFF, s[2] & 0xFFFFFFFF) for s in sh]
    po, pn = L[1]
    planes = [struct.unpack_from("<4f", b, po + 16 * i) for i in range(pn // 16)]
    so, sn = L[11]
    sides = [struct.unpack_from("<3i", b, so + 12 * i) for i in range(sn // 12)]
    bo, bn = L[12]
    brushes = [struct.unpack_from("<3i", b, bo + 12 * i) for i in range(bn // 12)]
    mo, _ = L[13]
    _, _, fb, nb = struct.unpack_from("<4i", b, mo + 24)   # world model's brushes only
    eo, en = L[14]
    ents = b[eo:eo + en].decode("latin-1")
    pts = [tuple(map(float, m.group(1).split())) for blk in re.findall(r"\{[^{}]*\}", ents) if "info_pathnode" in blk
           for m in [re.search(r'"origin" "([^"]+)"', blk)] if m]
    solid = []
    for bi in range(fb, fb + nb):
        fs_, ns, bsh = brushes[bi]
        if not (sh[bsh][2] & 1):          # CONTENTS_SOLID only (mask 1)
            continue
        S = [(planes[sides[k][0]], sh[sides[k][1]]) for k in range(fs_, fs_ + ns)]
        solid.append((bsh, S))

    def up_hit(p, z0, z1):
        """first solid brush the vertical segment (p.x, p.y, z0..z1) enters: (t_z, side shader, brush shader)"""
        best = None
        for bsh, S in solid:
            tin, tout, hitside = z0, z1, None
            ok = True
            for (nx, ny, nz, d), ssh in S:
                base = nx * p[0] + ny * p[1] - d    # plane value at z: base + nz * z
                if abs(nz) < 1e-6:
                    if base > 0:
                        ok = False
                        break
                    continue
                zc = -base / nz
                if nz < 0:      # outside below zc ... entering upward
                    if zc > tin:
                        tin, hitside = zc, ssh
                else:
                    tout = min(tout, zc)
            if ok and tin < tout and hitside is not None and tin > z0 and (best is None or tin < best[0]):
                best = (tin, hitside, sh[bsh])
        return best

    res = Counter()
    clip = []
    for p in pts:
        z0 = p[2] + 16
        h = up_hit(p, z0, z0 + 2048)
        if h is None:
            res["open (nothing within 2048)"] += 1
            continue
        if h[1][1] & SURF_SKY:
            res["sky"] += 1
            continue
        if h[1][1] & SURF_NODRAW:
            above = up_hit(p, h[0] + 1, z0 + 2048)
            kind = "sky/open" if above is None or above[1][1] & SURF_SKY else "roof"
            res["INVISIBLE first hit, then %s" % kind] += 1
            clip.append((p, round(h[0] - p[2]), h[1][0], kind))
            continue
        res["drawn roof"] += 1
    print("%-6s pathnodes %d: %s" % (mp, len(pts), dict(res)))
    for c in Counter((c[2], c[3]) for c in clip).most_common(6):
        ex = [x for x in clip if (x[2], x[3]) == c[0]][0]
        print("   %4d x %-40s then %-8s e.g. node %s, %d u up" % (c[1], c[0][0], c[0][1], tuple(int(v) for v in ex[0]), ex[1]))


for mp in sys.argv[1:]:
    scan(mp)
