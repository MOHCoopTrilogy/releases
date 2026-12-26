"""bug-14036: a few triangles of the WW1 pack's guns are wound the wrong way round (their own normals say so). The shaders draw both
sides, so they show, and where one lies folded over a neighbour in the same plane that place is lit twice: on the SMLE Scoped and the M1903
a long thin one on the fore-end shone as a bright line. Three cases: folded into the neighbour it shares an edge with -> the two are cut
anew so that nothing overlaps; covered by others -> taken out; the only cover of its place -> turned round. Nothing else changes.
The SMLE Scoped and the M1903 come with the wood on the top of their stock first (smle_stock_top.py, bug-14139).
usage: python east_flip.py "<game>/maintt" [--check]   -> docs/tools/assets/smallfix/models/weapons/coop_<gun>/<mesh>.skd"""
import os, struct, sys, zipfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import skd, smle_stock_top as top
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "smallfix")
GUNS = ("coop_smlescope", "coop_m1903", "coop_g98", "coop_g98scope", "coop_p14", "coop_c96trench", "coop_colt1911w")
z = zipfile.ZipFile(os.path.join(sys.argv[1], "zzzzzz_co-op_hzm_mod_assets_tex.pk3")); bad = 0; L = top.light()
for n in sorted(z.namelist()):
    if not (n.lower().endswith(".skd") and n.lower().startswith("models/weapons/") and n.split("/")[2].lower() in GUNS): continue
    b = bytearray(top.mesh(z.read(n), L)[0] if n.split("/")[2].lower() in ("coop_smlescope", "coop_m1903") else z.read(n)); off = struct.unpack_from("<i", b, 84)[0]; cut = out = turned = 0
    for s in skd.read(bytes(b))["surfaces"]:
        nt, nv, _, ot, ov, oc, oe, oi = struct.unpack_from("<8i", b, off + 68); assert (ov - ot) // nt == 12
        P, N, T = np.array([v["pos"] for v in s["verts"]], float), np.array([v["n"] for v in s["verts"]], float), np.array(s["tris"], int)
        f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); a = np.linalg.norm(f, axis=1)
        d = (N[T] * (f / (a[:, None] + 1e-9))[:, None]).sum(2); d *= np.sign(np.median(d))
        W = (d.max(1) < -.3) & (a > 1e-3); T = T.copy(); side = np.sign(np.median((N[T] * (f / (a[:, None] + 1e-9))[:, None]).sum(2)))
        same = lambda p, q: np.abs(P[p] - P[q]).max() < 2e-3
        def tri(i): return P[T[i]]
        def plane(i): e = np.cross(tri(i)[1] - tri(i)[0], tri(i)[2] - tri(i)[0]); return e / (np.linalg.norm(e) + 1e-9), np.linalg.norm(e)
        def inside(x, j):                                    # barycentric, smallest weight
            A, B, C = tri(j); g, m = plane(j); return min(np.cross(B - A, x - A) @ g, np.cross(C - B, x - B) @ g, np.cross(A - C, x - C) @ g) / max(m, 1e-9)
        for i in np.nonzero(W)[0]:
            i = int(i); g, _ = plane(i); near = [int(j) for j in np.nonzero(~W & (a > 1e-3))[0] if abs(plane(j)[0] @ g) > .98 and np.abs((tri(j) - tri(i)[0]) @ g).max() < .03]; done = False
            x = [np.array((u, v, 14 - u - v)) / 14 @ tri(i) for u in range(1, 13) for v in range(1, 14 - u)]
            for j in near:
                for k in range(3):                           # the edge p-q of the neighbour is an edge of this one, and its third corner lies in the neighbour
                    p, q, r = (int(T[j][(k + n) % 3]) for n in range(3)); m = [int(v) for v in T[i] if not same(v, p) and not same(v, q)]
                    if len(m) == 1 and sum(same(v, p) or same(v, q) for v in T[i]) == 2 and inside(P[m[0]], j) > -1e-3 \
                            and all(any(inside(y, o) > -1e-4 for o in near if o != j) for y in x):       # a third one covers the fold: no hole when it goes
                        T[j], T[i] = (p, m[0], r), (m[0], q, r); W[i] = False; cut += 1; done = True; break
                if done: break
            if done: continue
            hid = all(any(inside(y, j) > -1e-4 for j in near) for y in x)
            T[i] = T[i][[0, 1, 0]] if hid else T[i][[0, 2, 1]]; W[i] = hid; out += hid; turned += not hid       # never the same first two: the engine stops drawing there
        for i in range(nt): struct.pack_into("<3i", b, off + ot + 12 * i, *(int(v) for v in T[i]))
        off += oe
    p = os.path.join(OUT, *n.split("/"))
    if "--check" in sys.argv: ok = os.path.isfile(p) and open(p, "rb").read() == bytes(b); bad += not ok; print("ok " if ok else "BAD", n)
    else: os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(b); print("%-46s cut anew %d, taken out %d, turned %d, %d bytes" % (n, cut, out, turned, len(b)))
sys.exit(bad > 0)
