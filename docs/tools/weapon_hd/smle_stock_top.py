"""bug-14139: hard bands in brown, green and purple across the top of the stock of the M1903 (and the SMLE Scoped, the same mesh).
Two causes, both corrected here:
 1. the top and bottom faces of the stock (surface Tube3) take one single line of the picture across their whole width, so every
    pixel of it became a band. Their inner vertices now go on into the wood of the side. Only the UVs of vertices no other face
    uses are written; triangles, outline, weights and file size stay the same.
 2. the picture smle_body.jpg is so dark (wood about 30 of 255) that JPEG and the graphics card's compression (steps of 8 in red and
    blue, 4 in green) turned the wood into patches of brown, green and purple. smle_stock.jpg is the same picture GAIN times as bright;
    the shaders coop_m1903_SMLEbody and coop_smlescope_SMLEbody take that off again, so the gun is as bright as before. The wood gets
    one hue (half way between its own mean and the fore-end's picture), a faint grain, and even light along the top edge of the butt.
usage: python smle_stock_top.py <installed zzzzzz_co-op_hzm_mod_assets_tex.pk3> [--check]    reads smle_body.jpg (smle_steel.py)"""
import io, os, struct, sys, zipfile
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.abspath(os.path.join(H, "..", "..")); sys.path.insert(0, H)
SF = os.path.join(D, "tools", "assets", "smallfix"); W, HT = 1100, 736
import skd
WOOD = ((40, 60, 1080, 232), (10, 425, 742, 640))           # the two stock halves with the hand guard, and the butt, in the picture
TOP = np.array(((21, 503), (48, 493), (267, 487), (483, 479), (563, 475), (642, 455), (721, 433))).T       # the line the top of the butt and wrist takes
GAIN = 3.6                                                    # the shader: 1.8 = GAIN * 0.5


def uv_offsets(b, name):
    """offset of every vertex' uv pair in the file"""
    off = struct.unpack_from("<i", b, 84)[0]
    for _ in range(struct.unpack_from("<i", b, 72)[0]):
        nv, ofsv, end = (struct.unpack_from("<i", b, off + 68 + 4 * k)[0] for k in (1, 4, 6)); p = off + ofsv; o = []
        if b[off + 4:off + 68].split(b"\0")[0].decode("latin1") == name:
            for _v in range(nv):
                nw, nm = struct.unpack_from("<2i", b, p + 20); o.append(p + 12); p += 28 + 16 * nm + 20 * nw
            return o
        off += end


def mesh(b, L):
    s = [s for s in skd.read(b)["surfaces"] if s["name"] == "Tube3"][0]; o = uv_offsets(b, "Tube3")
    P = np.array([v["pos"] for v in s["verts"]]); U = np.array([v["uv"] for v in s["verts"]]) * (W, HT); T = np.array(s["tris"]); B = np.array([v["bone"] for v in s["verts"]])
    a = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) / 2; d, e = U[T[:, 1]] - U[T[:, 0]], U[T[:, 2]] - U[T[:, 0]]
    q = np.abs(d[:, 0] * e[:, 1] - d[:, 1] * e[:, 0]) / 2 / (a + 1e-9); bad = (q < 3) & (a > .01); k = .8 * np.sqrt(np.median(q[(q > 100) & (a > .1)]))           # .8: stays in the evenly lit upper part of the side
    good = set(T[~bad & (a > .01)].ravel()); free = set(T[bad].ravel()) - good; st = {}
    for i in set(T[bad].ravel()): st.setdefault((B[i], *P[i][[0, 2]].round(2), *U[i].round(1)), []).append(i)
    side = {}                                                 # which way the wood lies: the side faces' picture seen from the edge
    for t in T[~bad & (q > 100)]:
        c = U[t].mean(0)
        for i in t: side.setdefault(i, []).append(c[1] - U[i][1])
    out = bytearray(b); n = 0
    for key, g in st.items():
        g = sorted(g, key=lambda i: P[i][1]); fix = [i for i in g if i not in free]
        if not fix or len(fix) == len(g) or not any(x0 < U[g[0]][0] < x1 and y0 < U[g[0]][1] < y1 for x0, y0, x1, y1 in WOOD): continue       # not the trigger and its guard
        s = np.sign(np.mean([x for i in fix for x in side.get(i, [0])])); y0 = P[fix[0]][1]
        u, v = (int(x) for x in U[fix[0]]); lo, hi = L[v + 2:v + 12, max(u - 4, 0):u + 5].mean(), L[max(v - 12, 0):max(v - 2, 1), max(u - 4, 0):u + 5].mean()
        if max(lo, hi) > 1.15 * min(lo, hi) and max(lo, hi) > 14: s = 1. if lo > hi else -1.           # the wood is the lighter side of the line
        if abs(v - np.interp(u, *TOP)) < 3 and u < 730: s = 1.
        if s == 0: continue
        for i in g:
            if i in free: v = U[i][1] + s * k * abs(P[i][1] - y0); struct.pack_into("<f", out, o[i] + 4, v / HT); n += 1
    s2 = [s for s in skd.read(bytes(out))["surfaces"] if s["name"] == "Tube3"][0]; U2 = np.array([v["uv"] for v in s2["verts"]]) * (W, HT); d, e = U2[T[:, 1]] - U2[T[:, 0]], U2[T[:, 2]] - U2[T[:, 0]]
    q2 = np.abs(d[:, 0] * e[:, 1] - d[:, 1] * e[:, 0]) / 2 / (a + 1e-9)
    print("  %.1f px a unit, vertices moved %d, stretched area %.0f -> %.0f of %.0f" % (k, n, a[bad].sum(), a[(q2 < 3) & (a > .01)].sum(), a.sum()))
    return bytes(out), U2[T], bad


def picture(src):
    a = np.asarray(Image.open(io.BytesIO(src)).convert("RGB"), np.float32); l = a @ np.float32((.35, .45, .2)); m = np.zeros(l.shape, bool)
    for x0, y0, x1, y1 in WOOD: m[y0:y1, x0:x1] = True      # magazine, plate and case lie outside
    x = np.arange(20, 736); e = np.interp(x, *TOP).round().astype(int)
    edge = ndi.gaussian_filter1d(np.array([l[y + 3:y + 9, c].mean() for c, y in zip(x, e)]), 25, mode="nearest")
    for c, y, v in zip(x, e, edge): f = np.clip((36 - np.arange(36)) / 20, 0, 1); l[y - 2:y + 34, c] = l[y - 2:y + 34, c] * (1 - f) + v * f       # the top faces' strip
    m &= a[..., 0] > a[..., 2] + 1; m[270:432, 545:712] = False; w = ndi.gaussian_filter(m * 1.0, 2.5)[..., None]
    core = m & (l > np.percentile(l[m], 50)); h = (a[core].mean(0) / l[core].mean() + np.float32((1.26, .90, .77))) / 2      # half way to the fore-end's own picture (front.jpg)
    r = np.random.default_rng(14139); g = ndi.gaussian_filter1d(ndi.gaussian_filter1d(r.normal(size=l.shape), 14, axis=1), .7, axis=0); g += .6 * ndi.gaussian_filter1d(ndi.gaussian_filter1d(r.normal(size=l.shape), 45, axis=1), 1.6, axis=0) * 2; g /= g.std()
    for c, y in zip(x, e): g[425:640, c] = np.roll(g[:, c], y - 480)[425:640]          # in the butt and wrist the grain runs along the top edge, not across it
    n = (l * (1 + .09 * g.clip(-2, 2)))[..., None] * h; out = a * (1 - w) + n * w
    f = io.BytesIO(); Image.fromarray(np.clip(out * GAIN + .5, 0, 255).astype("uint8")).save(f, "JPEG", quality=95, subsampling=0); print("  hue", h.round(2)); return f.getvalue()


def main():
    z = zipfile.ZipFile(sys.argv[1]); N = {i.lower(): i for i in z.namelist()}; bad = 0; out = {}
    L = np.asarray(Image.open(os.path.join(SF, "textures", "hzm", "east", "smle_body.jpg")).convert("L"), np.float32)
    for n in ("models/weapons/coop_m1903/springfield.skd", "models/weapons/coop_smlescope/SMLEscope.skd"): print(n); out[n] = mesh(z.read(N[n.lower()]), L)[0]
    n = "textures/hzm/east/smle_stock.jpg"; print(n); out[n] = picture(open(os.path.join(SF, "textures", "hzm", "east", "smle_body.jpg"), "rb").read())
    for n, b in out.items():
        p = os.path.join(SF, *n.split("/"))
        if "--check" in sys.argv: ok = os.path.exists(p) and open(p, "rb").read() == b; bad += not ok; print("ok " if ok else "OLD", n)
        else: os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(b)
    return bad


if __name__ == "__main__":
    sys.exit(main())
