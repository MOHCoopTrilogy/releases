"""t1l1 'island' = the real BSP geometry drawn during the fall. Rasterise its draw surfaces top-down on a CELL grid:
footprint (any drawn non-tool face), ground z (highest upward face of a ground-ish shader), canopy z (trees/hedges).
Writes island.npz (world grid) and a diagnostic overlay on the centre painting mosaic.
  python island.py"""
import io, os, struct, sys, zipfile
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import bsptrace  # noqa: E402

CELL = 64
X0, Y0, X1, Y1 = -21280, -21280, 21280, 21280          # the centre painting cell (512 sky u / 0.01203 = 42560)
OUT = os.path.dirname(os.path.abspath(__file__))
TOOL = ("common/", "sky/", "mohcommon/caulk")
CANOPY = ("tree", "hedge", "bush", "foliage", "leaf", "roof", "shingle", "thatch", "ivy")


def tris(B):
    def L(i):
        if B.ver <= 18 and i > 12:
            i += 1
        off, ln = struct.unpack_from("<ii", B.b, 12 + i * 8)
        return B.b[off:off + ln]
    sf, dv, ix = L(3), L(4), L(5)
    idx = np.frombuffer(ix, "<i4")
    V = np.frombuffer(dv, np.uint8).reshape(-1, 44)[:, :12].copy().view("<f4").reshape(-1, 3)
    for i in range(len(sf) // 108):
        shn, fog, typ, fv, nv, fi, ni = struct.unpack_from("<7i", sf, i * 108)
        if not (0 <= shn < len(B.shaders)) or nv <= 0:
            continue
        name = B.shaders[shn][0].lower()
        if name.startswith("textures/"):
            name = name[9:]
        if typ in (1, 3) and ni > 0:
            t = idx[fi:fi + ni].reshape(-1, 3) + fv
            yield name, V[t]
        elif typ == 2:
            pw, ph = struct.unpack_from("<2i", sf, i * 108 + 100)
            if pw * ph != nv:
                continue
            g = V[fv:fv + nv].reshape(ph, pw, 3)
            a, b, c, d = g[:-1, :-1].reshape(-1, 3), g[:-1, 1:].reshape(-1, 3), g[1:, :-1].reshape(-1, 3), g[1:, 1:].reshape(-1, 3)
            yield name, np.concatenate([np.stack([a, b, d], 1), np.stack([a, d, c], 1)])


def main():
    B = bsptrace.BSP.load("t1l1")
    nx, ny = (X1 - X0) // CELL, (Y1 - Y0) // CELL
    foot = np.zeros((ny, nx), bool)
    ground = np.full((ny, nx), -1e9, np.float32)
    canopy = np.full((ny, nx), -1e9, np.float32)
    shaders_ground = {}
    for name, T in tris(B):
        if name.startswith(TOOL) or "nodraw" in name or "clip" in name or "skyportal" in name:
            continue
        if T[:, :, 2].max() > -4000:          # sky rooms / plane path props live high up; the island sits at z -7200..-5600
            continue
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        ln = np.linalg.norm(n, axis=1) + 1e-9
        up = n[:, 2] / ln
        is_can = any(k in name for k in CANOPY)
        for k in range(len(T)):
            t = T[k]
            mn, mx = t.min(0), t.max(0)
            i0, i1 = int((mn[0] - X0) // CELL), int((mx[0] - X0) // CELL)
            j0, j1 = int((Y1 - mx[1]) // CELL), int((Y1 - mn[1]) // CELL)
            i0, j0 = max(i0, 0), max(j0, 0)
            i1, j1 = min(i1, nx - 1), min(j1, ny - 1)
            if i1 < i0 or j1 < j0:
                continue
            # sample cell centres inside the triangle (barycentric, xy)
            xs = X0 + (np.arange(i0, i1 + 1) + 0.5) * CELL
            ys = Y1 - (np.arange(j0, j1 + 1) + 0.5) * CELL
            gx, gy = np.meshgrid(xs, ys)
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-6:
                inside = np.zeros_like(gx, bool)
                if mx[0] - mn[0] < CELL or mx[1] - mn[1] < CELL:   # sliver / vertical face: mark its box
                    inside = np.ones_like(gx, bool)
                z = np.full_like(gx, mx[2])
            else:
                l1 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
                l2 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
                l3 = 1 - l1 - l2
                inside = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
                z = l1 * az + l2 * bz + l3 * cz
                if not inside.any() and (mx[0] - mn[0] < CELL or mx[1] - mn[1] < CELL):
                    inside = np.ones_like(gx, bool)
                    z = np.full_like(gx, mx[2])
            if not inside.any():
                continue
            sl = (slice(j0, j1 + 1), slice(i0, i1 + 1))
            foot[sl] |= inside
            zz = np.where(inside, z, -1e9).astype(np.float32)
            if is_can:
                canopy[sl] = np.maximum(canopy[sl], zz)
            elif up[k] > 0.7:
                old = ground[sl].copy()
                ground[sl] = np.maximum(ground[sl], zz)
                if (ground[sl] > old).any():
                    shaders_ground[name] = shaders_ground.get(name, 0) + int((ground[sl] > old).sum())
    np.savez_compressed(os.path.join(OUT, "island.npz"), foot=foot, ground=ground, canopy=canopy,
                        meta=np.array([X0, Y0, X1, Y1, CELL]))
    print("footprint cells", int(foot.sum()), "ground cells", int((ground > -1e8).sum()), "canopy", int((canopy > -1e8).sum()))
    g = ground[ground > -1e8]
    print("ground z %.0f..%.0f median %.0f" % (g.min(), g.max(), np.median(g)))
    for k, v in sorted(shaders_ground.items(), key=lambda kv: -kv[1])[:15]:
        print("  ground shader %-50s %d" % (k, v))
    # diagnostic: centre mosaic with the footprint
    z = zipfile.ZipFile(r"G:\GOG\Medal of Honor - Allied Assault War Chest\mainta\pak1.pk3")
    m = Image.new("RGB", (1536, 1536))
    for k, c in enumerate("abcdefghi"):
        im = Image.open(io.BytesIO(z.read("textures/GroundPortal/t1l1_center_%s.jpg" % c))).convert("RGB")
        m.paste(im, ((k % 3) * 512, (k // 3) * 512))
    a = np.asarray(m).astype(np.float32) * 4
    fm = np.asarray(Image.fromarray(foot.astype(np.uint8) * 255).resize((1536, 1536), Image.NEAREST)) > 0
    a[fm] = a[fm] * 0.5 + np.array([255, 0, 0]) * 0.5
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(OUT, "..", "shots", "island_on_painting.png"))


if __name__ == "__main__":
    main()
