"""bug-14036: Gewehr 98, G98 Scoped, C96 (trench) and Webley Mk VI of the WW1 pack carry pictures of other guns (one shared texture folder),
so they are flat beige. Paints new pictures into each mesh's own patches with the MP18 painter (docs/proposals/mp18_skin_2026-10-12):
walnut from the game's Kar98 stock, blued steel with the MP 40 sheet's scratches, black chequered rubber on the Webley's grip.
Both G98s have the same patches and share their four pictures; the scope tube carried the picture of a lens and gets steel.
usage: python east_paint.py "<game>/maintt" [only]   -> docs/tools/assets/smallfix/textures/hzm/east/{g98_*,c96t_*,webley6_*}.jpg"""
import glob, io, os, re, sys, tempfile, zipfile
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.abspath(os.path.join(H, "..", ".."))
sys.path[:0] = [os.path.join(D, "proposals", "mp18_skin_2026-10-12", "tools"), H]
import islands, mp18skin as M
G = sys.argv[1]; OUT = os.path.join(D, "tools", "assets", "smallfix", "textures", "hzm", "east"); os.makedirs(OUT, exist_ok=True)
Z = zipfile.ZipFile(os.path.join(G, "zzzzzz_co-op_hzm_mod_assets_tex.pk3")); N_ = {i.lower(): i for i in Z.namelist()}
def newest(stem):                                             # the picture the game itself draws: the last pak that has it, dds before jpg/tga
    r = None
    for p in sorted(glob.glob(os.path.join(G, "*.pk3")), key=lambda q: os.path.basename(q).lower()):
        z = zipfile.ZipFile(p)
        for n in z.namelist():
            if n.lower().rsplit(".", 1)[0] == stem and n.lower().endswith((".dds", ".jpg", ".tga")): r = (p, n)
    if not r:
        p = os.path.join(G, "..", "main", "pak0.pk3"); z = zipfile.ZipFile(p); r = (p, [n for n in z.namelist() if n.lower().rsplit(".", 1)[0] == stem][0])
    print(stem, "from", os.path.basename(r[0])); return Image.open(io.BytesIO(zipfile.ZipFile(r[0]).read(r[1]))).convert("RGB")
W = tempfile.mkdtemp(); M.SRC = W
for s in ("kar98", "mp40"): i = newest("textures/models/weapons/%s/%s" % (s, s)); i.resize((2048, 2048 * i.size[1] // i.size[0]), 3).save(os.path.join(W, s + ".png"))
AT = M.wood_atlas(); r_ = AT[..., 0] / (AT[..., 1] + 1); AT[..., 0] *= np.minimum(1, np.median(r_) * 1.04 / np.maximum(r_, .1))   # the sheet's red blotches taken out
print("wood", AT.mean((0, 1)).round(1))
def mesh(p):
    islands.SKD = os.path.join(W, "m.skd"); open(islands.SKD, "wb").write(Z.read(N_[p])); return islands.load()
def paint(s, N, seed, name, wood=(), grip=(), gain=1.35, wood_rot=False, strap=None, bore=(), soft=.6):
    """wood / grip: island ids; strap(pos) = the part of a wooden island that is steel; bore: islands that are a muzzle's end"""
    pos, nrm, isl = M.bake(s, N); cv, cc = M.edge_masks(s, N); det = M.steel_detail(N)[0] ** soft
    col = M.steel(N, pos, nrm, cv * .45, cc, seed, det) * gain; k = N / 2048 * 1.5; yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    warp = 5 * M.noise((N, N), N / 14, 21) + 9 * M.noise((N, N), N / 5, 22); sheen = 1 + .07 * M.noise((N, N), N / 12, 23) + .03 * M.noise((N, N), N / 80, 24); up = np.clip(-nrm[..., 2], 0, 1)
    rub = np.clip(ndi.gaussian_filter(cv, N / 300) * 4, 0, 1) * np.clip(.5 + .6 * M.noise((N, N), N / 70, 26), 0, 1); dark = np.clip(ndi.gaussian_filter(cc, N / 350) * 4, 0, 1)
    for j, i in enumerate(wood):
        m = isl == i; m = m & ~strap(pos) if strap else m; ys, xs = np.nonzero(m); a, b = ((yy - ys.min()), (xx - xs.min())) if wood_rot else ((xx - xs.min()), (yy - ys.min()))
        w = M.sample(AT, b / k + 6 + 70 * j + warp * .5, a / k + 6 + 40 * j); l = w.mean(2, keepdims=True); w = (l + (w - l) * .74) * .80
        w *= (sheen * (.9 + .2 * up) * (1 + .18 * rub) * (1 - .4 * dark))[..., None]; col[m] = w[m]
    for i in grip:                                            # chequered hard rubber, a smooth border round it
        m = isl == i; e = ndi.distance_transform_edt(m); q = N / 1024 * 5.2; c = np.abs(((xx + yy) / q) % 2 - 1) * np.abs(((xx - yy) / q) % 2 - 1)
        v = np.where(e > N / 1024 * 11, 17 + 34 * c, 27) * (.9 + .5 * up) * (1 + .5 * rub) * sheen; col[m] = (v[..., None] * np.float32((1.03, 1, .98)))[m]
    for i in bore:
        m = isl == i; ys, xs = np.nonzero(m); r = np.hypot(xx - xs.mean(), yy - ys.mean()) / ((xs.max() - xs.min()) / 2); b = np.clip((.45 - r) / .06, 0, 1)[..., None]; col[m] = (col * (1 - b) + 6 * b)[m]
    col = M.pad(col, isl >= 0, 24); Image.fromarray(np.clip(col, 0, 255).astype("uint8")).save(os.path.join(OUT, name + ".jpg"), quality=93); print(name, N, "mean", col[isl >= 0].mean(0).round(1))
only = sys.argv[2] if len(sys.argv) > 2 else ""
if only in "g98":
    s = mesh("models/weapons/coop_g98/kar98.skd"); paint(s["Cube2"], 2048, 11, "g98_body", wood=(0, 2, 1), bore=(11,)); paint(s["Cube1"], 1024, 31, "g98_steel")
    paint(s["Cube3"], 512, 33, "g98_sleeve"); paint(s["Cylinder1"], 512, 35, "g98_bolt", gain=2.1)          # the bolt: polished, not blued
    paint(mesh("models/weapons/coop_g98scope/kar98sniper.skd")["Cylinder4"], 1024, 41, "g98_scope")
if only in "c96":
    s = mesh("models/weapons/coop_c96trench/c96.skd"); paint(s["Cube1"], 1024, 51, "c96t_body")
    paint(s["Cube3"], 1024, 61, "c96t_grip", wood=(1, 0), wood_rot=True, strap=lambda p: (np.abs(p[..., 1] + .9) < .45), bore=(10,)); paint(s["Cube2"], 512, 71, "c96t_back")
if only in "webley":
    p = [k for k in N_ if k.startswith("models/weapons/coop_colt1911w/") and k.endswith(".skd")][0]
    s = mesh(p); paint(s["Cube4"], 1024, 81, "webley6_body", grip=(5, 4)); paint(s["Tube1"], 1024, 91, "webley6_parts"); paint(s["Cylinder1"], 512, 101, "webley6_guard")
    for a, b in (("loop", "webley6_barrel"), ("cylinder", "webley6_cylinder")):          # these two fit their patches but are pale and brownish: same steel as the frame
        n = [k for k in N_ if k.startswith("textures/coop_colt1911w/%s." % a)][0]; q = np.asarray(Image.open(io.BytesIO(Z.read(N_[n]))).convert("RGB"), np.float32); l = q @ np.float32((.35, .45, .2))
        l = np.clip((l / np.median(l)) ** 1.2 * 40, 0, 150)[..., None] * np.float32((.985, 1, 1.03))
        if a == "cylinder":                                                  # the six cartridges stay brass
            y, x = np.mgrid[0:q.shape[0], 0:q.shape[1]] / np.float32(q.shape[:2])[:, None, None]; m = np.zeros(q.shape[:2], bool)
            for cx, cy in ((.803, .097), (.878, .082), (.922, .163), (.898, .265), (.825, .285), (.778, .203)): m |= ((x - cx - .006) / .031) ** 2 + ((y - cy) / .047) ** 2 < 1
            l = np.where(ndi.gaussian_filter(m * 1.0, 1.5)[..., None] > .5, l * np.float32((1.5, 1.2, .72)), l)
        Image.fromarray(np.clip(l, 0, 255).astype("uint8")).save(os.path.join(OUT, b + ".jpg"), quality=93); print(b, q.shape, "median 40")
