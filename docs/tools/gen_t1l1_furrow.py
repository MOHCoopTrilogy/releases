"""The three "grass runs out into ploughed earth" ground textures of t1l1 (textures/tanatural/furroughed_c, _lr, _tb), rebuilt
from the two textures they were painted from. [user 2026-12-22, bug-13796 "obvious ground patch changes", bug-13808 "more weird
texture switches"]

Cause: the retail art is a blend of wilderness/m3l3grass_1 and furroughed_base, so its rim is the grass of the next terrain
patch to within 4 %. zzzzzzzzz_coop_terrain.pk3 has a new photo grass for m3l3grass_1, but the three blends came from another
HD pack that kept the old grass, darker: 35 to 41 % of step along 56 straight borders of t1l1 (tools: pairscan.py).
Fix: read the blend mask off the retail art (least squares over 8 x 8 windows, C = m * grass + (1 - m) * earth), and lay the
grass and the earth the game draws TODAY through it, same pixel positions, 2048 x 2048, DXT1 with a full box mip chain.
Nothing else changes: the grass and furroughed_base are not touched.

Ships in zzzzzzzzzz_coop_t1l1trees.pk3 (gen_t1l1_trees.py, TREES_FURROW 0 = without).

  python gen_t1l1_furrow.py <game folder> <out folder>     writes textures/tanatural/furroughed_{c,lr,tb}.dds + a sheet
"""
import glob, io, os, sys, zipfile
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_terrain_pak_v2 as V2  # noqa: E402
import gen_terrain_pak_v3 as V3  # noqa: E402

GRASS, EARTH, N = "textures/wilderness/m3l3grass_1", "textures/tanatural/furroughed_base", 2048
NAMES = ["furroughed_c", "furroughed_lr", "furroughed_tb"]


def read(game, base, stock, skip=()):
    """the file the game would use (dds first, last pak in name order); stock = the retail jpg"""
    best = None
    for d in ("main", "mainta", "maintt"):
        for p in sorted(glob.glob(os.path.join(game, d, "*.pk3")), key=lambda q: os.path.basename(q).lower()):
            f = os.path.basename(p).lower()
            if stock != f.startswith("pak") and stock or f in skip:
                continue
            z = zipfile.ZipFile(p)
            for n in z.namelist():
                k, e = os.path.splitext(n.lower())
                if k == base and (e == ".jpg" if stock else e in (".dds", ".jpg", ".tga")):
                    if best is None or e == ".dds" or not best[1].lower().endswith(".dds"):
                        best = (p, n)
    b = zipfile.ZipFile(best[0]).read(best[1])
    print("%-34s %s %s" % (base, os.path.basename(best[0]), best[1]))
    return b, np.asarray(Image.open(io.BytesIO(b)).convert("RGB")).astype(np.float64)


def up(a, n):
    c = [np.asarray(Image.fromarray(a[..., i].astype(np.float32)).resize((n, n), Image.BICUBIC)) for i in range(a.shape[2])]
    return np.stack(c, 2).astype(np.float64)


def box(a, r):
    """mean over (2r+1)^2, edges clamped"""
    p = np.pad(a, ((r + 1, r), (r + 1, r)), mode="edge").cumsum(0).cumsum(1)
    k = 2 * r + 1
    return (p[k:, k:] - p[:-k, k:] - p[k:, :-k] + p[:-k, :-k]) / (k * k)


def members(game, sheet_to=None):
    """[(pak name, dds bytes)]"""
    skip = ("zzzzzzzzzz_coop_t1l1trees.pk3",)        # where the result ships: never read our own
    g0, e0 = read(game, GRASS, True)[1], read(game, EARTH, True)[1]
    hdr, g1 = read(game, GRASS, False, skip)
    e1 = up(read(game, EARTH, False, skip)[1], N)
    assert g1.shape[0] == N
    d = g0 - e0
    out = []
    sheet = Image.new("RGB", (3 * 400, 3 * 400))
    for i, nm in enumerate(NAMES):
        c0 = read(game, "textures/tanatural/" + nm, True)[1]
        m = box(((c0 - e0) * d).sum(2), 4) / np.maximum(box((d * d).sum(2), 4), 1e-6)
        res = np.abs(c0 - (m[..., None] * g0 + (1 - m[..., None]) * e0)).mean()
        m = np.clip((np.clip(m, 0, 1) - 0.06) / 0.88, 0, 1)
        M = np.clip(up(m[..., None], N), 0, 1)
        new = np.clip(M * g1 + (1 - M) * e1, 0, 255)
        b = V3.encode_dds(new, hdr)
        out.append(("textures/tanatural/%s.dds" % nm, b))
        print("  %-14s mask mean %.2f, retail art explained to %.1f of 255, rim L %.2f R %.2f T %.2f B %.2f" % (
            nm, m.mean(), res, m[:, :8].mean(), m[:, -8:].mean(), m[:8].mean(), m[-8:].mean()))
        for r, im in enumerate((c0, up(m[..., None], 512).repeat(3, 2) * 255, V3.decode_any(b)[0] if isinstance(V3.decode_any(b), tuple) else V3.decode_any(b))):
            sheet.paste(Image.fromarray(np.clip(im[..., :3], 0, 255).astype(np.uint8)).resize((396, 396), Image.LANCZOS), (i * 400, r * 400))
    if sheet_to:
        sheet.save(sheet_to, quality=92)
    return out


def main(game, out):
    os.makedirs(os.path.join(out, "textures", "tanatural"), exist_ok=True)
    for n, b in members(game, os.path.join(out, "furrow_sheet.jpg")):
        open(os.path.join(out, n), "wb").write(b)


if __name__ == "__main__":
    main(*sys.argv[1:3])
