"""bug-14036: the receiver, sight and clip guide of the SMLE Scoped and the M1903 (same surface, Tube1) carry another gun's
beige picture. Paints a blued steel one into the mesh's own patches with the MP18 painter (docs/proposals/mp18_skin_2026-10-12).
The stock's picture (body-grenade.jpg, the same rifle with the grenade cup) has two light bindings painted on; they are
replaced by the wood beside them.
usage: python smle_steel.py <installed zzzzzz_co-op_hzm_mod_assets_tex.pk3>   -> docs/tools/assets/smallfix/textures/hzm/east/smle_{steel,body}.jpg"""
import io, os, sys, tempfile, zipfile
import numpy as np
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.abspath(os.path.join(H, "..", ".."))
P = os.path.join(D, "proposals", "mp18_skin_2026-10-12", "tools")
sys.path[:0] = [P, H]
import islands, mp18skin as M
N = 1024
z = zipfile.ZipFile(sys.argv[1]); n = {i.lower(): i for i in z.namelist()}["models/weapons/coop_smlescope/smlescope.skd"]
with tempfile.TemporaryDirectory() as t:
    islands.SKD = os.path.join(t, "a.skd"); open(islands.SKD, "wb").write(z.read(n)); s = islands.load()["Tube1"]
pos, nrm, isl = M.bake(s, N); cv, cc = M.edge_masks(s, N); det = np.clip(1 + .07 * M.noise((N, N), 1.2, 3) + .07 * M.noise((N, N), (.8, 14), 4) + .05 * M.noise((N, N), 9, 5), .65, 1.5)
col = M.pad(M.steel(N, pos, nrm, cv, cc, 1907, det, .6) * 1.15, isl >= 0, 24)
o = os.path.join(D, "tools", "assets", "smallfix", "textures", "hzm", "east"); os.makedirs(o, exist_ok=True)
Image.fromarray(np.clip(col, 0, 255).astype("uint8")).save(os.path.join(o, "smle_steel.jpg"), quality=93)
print("islands", s["n"], "mean", col[isl >= 0].mean(0).round(1))
b = np.asarray(Image.open(io.BytesIO(z.read({i.lower(): i for i in z.namelist()}["textures/coop_smlescope/body-grenade.jpg"]))).convert("RGB"), np.float32).copy()
for x0, x1, y0, y1 in ((844, 987, 50, 146), (469, 610, 138, 224)):
    w = x1 - x0; src = b[y0:y1, x0 - w // 2:x0]                          # the wood left of it, drawn out along the grain
    k = np.linspace(src.shape[1] - 1, 0, w); i = k.astype(int).clip(0, src.shape[1] - 2); f = (k - i)[None, :, None]
    p = src[:, i] * (1 - f) + src[:, i + 1] * f
    l = b[y0:y1, x0 - 6:x0].mean(1); r = b[y0:y1, x1:x1 + 6].mean(1); e0 = p[:, :6].mean(1); e1 = p[:, -6:].mean(1); t = np.linspace(0, 1, w)[None, :, None]
    b[y0:y1, x0:x1] = p + (l - e0)[:, None] * (1 - t) + (r - e1)[:, None] * t
Image.fromarray(np.clip(b, 0, 255).astype("uint8")).save(os.path.join(o, "smle_body.jpg"), quality=94)
