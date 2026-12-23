"""[flgerguns 2026-12-22, user "b is fine"] first-person skins of the four Frontline gun variants (option B): the mod's own
stock HD texture of each gun, re-toned to how the converted (disc-mesh) variant reads. The tone TARGETS are numbers (per
material mean RGB measured on the converted variant's atlas on this PC); no disc pixel is read into, or written to, any
output here. Alpha (the alpha-tested holes of the MG42 jacket, Sten, Enfield cull surface) is kept bit-exact.

    python -I fpv_tone.py            -> mod worktree textures/coop_fpv/fl/*.dds (+ 1024 .tga fallback) and
                                        scripts/coop_fpv_fl.shader; previews in H:/hzm_work/flgerguns/fpv
"""
import sys, os, io, re, json, struct, zipfile
sys.path.insert(0, r"C:\Users\curry\AppData\Roaming\Python\Python314\site-packages")
from PIL import Image, ImageFilter
import numpy as np

MOD = r"H:\hzm_work\wt_gerguns_mod"
PREV = r"H:\hzm_work\flgerguns\fpv"
HOME = r"H:\hzm_work\int110\run110\home\maintt"     # the .110 release paks (the mod's own HD weapon textures)
# shader -> (source image in the release paks, target means). Targets: the converted variant's atlas per material
# (warm = wood/bakelite, rest = steel), pulled 25 % toward the stock gun so it stays readable; steel stays NEUTRAL.
GUNS = {
    "KAR98": dict(src="textures/models/weapons/kar98/kar98.dds", wood=(54.1, 41.8, 32.5), steel=(28.0, 26.1, 25.0)),
    "enfield": dict(src="models/weapons/enfield/enfield.dds", wood=(69.3, 58.4, 38.0), steel=(35.9, 32.8, 33.8)),
    "sten_smg": dict(src="textures/models/weapons/sten/sten.dds", wood=None, steel=(49.0, 49.1, 49.1)),
    "mg42": dict(src="textures/models/weapons/mg42/mg42.dds", wood=(55.4, 44.7, 36.6), steel=(35.8, 35.8, 34.0)),
}
SHARED = {"enfieldcull": "enfield"}
PULL = 0.25           # toward the stock gun's own mean
K_WOOD, K_STEEL = 0.5, 0.85   # local contrast kept (grain pulled down; steel detail kept for the bolt, bands, sights)


def find_src(path):
    best = None
    for fn in sorted(os.listdir(HOME), key=str.lower):
        if not fn.lower().endswith(".pk3"):
            continue
        z = zipfile.ZipFile(os.path.join(HOME, fn))
        for e in z.namelist():
            if e.lower() == path.lower():
                best = (fn, e)
    return best


def save_dds_mipped(img, path, fmt="DXT5"):
    """docs/tools/build_terrain_pack.py save_dds_mipped: Pillow writes one level; the renderer drops mipmapping on a
    compressed image with a short chain, so every level is encoded and concatenated under a patched header"""
    levels, cur = [], img
    while True:
        buf = io.BytesIO()
        cur.save(buf, format="DDS", pixel_format=fmt)
        raw = buf.getvalue()
        if not levels:
            header = bytearray(raw[:128])
        levels.append(raw[128:])
        if cur.size[0] <= 1 and cur.size[1] <= 1:
            break
        cur = cur.resize((max(1, cur.size[0] // 2), max(1, cur.size[1] // 2)), Image.LANCZOS)
    flags = struct.unpack_from("<I", header, 8)[0] | 0x20000
    struct.pack_into("<I", header, 8, flags)
    struct.pack_into("<I", header, 28, len(levels))
    caps = struct.unpack_from("<I", header, 108)[0] | 0x8 | 0x400000
    struct.pack_into("<I", header, 108, caps)
    with open(path, "wb") as f:
        f.write(bytes(header))
        for lv in levels:
            f.write(lv)


def blur(x, s):
    """gaussian blur of a float plane (Pillow cannot blur mode F: 16-bit fixed point through an I;16 image)"""
    lo, hi = float(x.min()), float(x.max())
    sc = 65535.0 / (hi - lo) if hi > lo else 1.0
    q = np.round((x - lo) * sc).astype(np.uint16)
    im = Image.fromarray(q).convert("I").convert("F")
    # mode F blur fails too: separable box approximation (3 passes) of the gaussian in numpy
    r = np.asarray(im, float)
    k = max(1, int(round(s * 1.2)))
    for ax in (0, 1):
        for _ in range(3):
            c = np.cumsum(np.pad(r, [(k + 1, k) if a == ax else (0, 0) for a in (0, 1)], mode="edge"), axis=ax)
            r = (np.take(c, range(2 * k + 1, c.shape[ax]), axis=ax) - np.take(c, range(0, c.shape[ax] - 2 * k - 1), axis=ax)) / (2 * k + 1)
    return r / sc + lo


def tone(rgba, g):
    a = rgba[..., :3].astype(float)
    al = rgba[..., 3]
    W = a.shape[1]
    L = a.mean(2)
    vis = al >= 128
    # material mask on the smoothed colour (grain lines stay wood), soft edge
    sm = np.stack([blur(a[..., i], W / 512) for i in range(3)], 2)
    warm = ((sm[..., 0] - sm[..., 2] > 18) & (sm[..., 0] >= sm[..., 1])).astype(float) if g["wood"] else np.zeros(L.shape)
    m = np.clip((blur(warm, W / 512) - 0.25) / 0.5, 0, 1)
    Lb = blur(L, W / 256)
    out = np.zeros_like(a)
    rep = {}
    for mat, k, msk in (("wood", K_WOOD, m), ("steel", K_STEEL, 1 - m)):
        tgt = g[mat]
        if tgt is None:
            continue
        sel = (msk > 0.5) & vis
        if sel.sum() < 100:
            continue
        stock = a[sel].mean(0)
        t = np.array(tgt) * (1 - PULL) + stock * PULL
        if mat == "steel":
            t = np.full(3, t.mean())                   # neutral steel (no blue-grey cast)
        Lk = Lb + k * (L - Lb)
        sc = Lk / max(Lk[sel].mean(), 1e-3)
        col = sc[..., None] * t[None, None, :]
        out += msk[..., None] * col
        rep[mat] = dict(stock=stock.round(1).tolist(), target=t.round(1).tolist(), frac=round(float(sel.mean()), 3))
    res = np.dstack([np.clip(out, 0, 255).astype(np.uint8), al])
    for mat, msk in (("wood", m), ("steel", 1 - m)):
        if mat in rep:
            sel = (msk > 0.5) & vis
            rep[mat]["out"] = res[..., :3][sel].mean(0).round(1).tolist()
    return res, rep


def main():
    os.makedirs(PREV, exist_ok=True)
    tdir = os.path.join(MOD, "textures", "coop_fpv", "fl")
    os.makedirs(tdir, exist_ok=True)
    report = {}
    res_body = json.load(open(os.path.join(PREV, "resolve.json")))
    shader_txt = ["// HZM coop [flgerguns 2026-12-22, user: option B \"b is fine\"] first-person skins of the Frontline gun",
                  "// variants: the stock gun's own shader with the mod's HD texture re-toned to the converted variant's",
                  "// colours (docs/tools/frontline: fpv_tone targets are numbers, no disc pixels). Drawn only in the",
                  "// player's own first-person view (cgame fpmodel rows); third person and the dropped gun keep the disc model.", ""]
    for sh, g in GUNS.items():
        pk = find_src(g["src"])
        assert pk, g["src"]
        img = Image.open(io.BytesIO(zipfile.ZipFile(os.path.join(HOME, pk[0])).read(pk[1]))).convert("RGBA")
        rgba = np.asarray(img)
        out, rep = tone(rgba, g)
        assert (out[..., 3] == rgba[..., 3]).all()
        o = Image.fromarray(out, "RGBA")
        base = "coop_fpv_fl_" + sh.lower()
        holes = bool((rgba[..., 3] < 128).any())
        if max(o.size) > 2048:          # 2048 cap: a first-person skin, and the pak size (DXT1 when there are no holes)
            f = 2048.0 / max(o.size)
            o = o.resize((int(o.size[0] * f), int(o.size[1] * f)), Image.LANCZOS)
        save_dds_mipped(o if holes else o.convert("RGB"), os.path.join(tdir, base + ".dds"), "DXT5" if holes else "DXT1")
        fb = o.resize((512, 512 * o.size[1] // o.size[0]), Image.LANCZOS)   # fallback only (compressed textures off)
        (fb if holes else fb.convert("RGB")).save(os.path.join(tdir, base + ".tga"))   # r_ext_compressed_textures 0
        side = Image.new("RGB", (1024, 512))
        side.paste(img.convert("RGB").resize((512, 512)), (0, 0))
        side.paste(o.convert("RGB").resize((512, 512)), (512, 0))
        side.save(os.path.join(PREV, base + "_prev.jpg"), quality=85)
        body = res_body[sh.lower()]["body"]
        mp = re.findall(r"(?i)\bmap\s+(\S+)", body)
        assert len(mp) == 1, mp
        newbody = body.replace(mp[0], "textures/coop_fpv/fl/%s.tga" % base)
        newbody = re.sub(r"(?im)^\s*qer_editorimage\s+\S+\s*\n", "", newbody)
        newbody = re.sub(r"^\S+", base, newbody, count=1)
        shader_txt.append(newbody.replace("\r", ""))
        shader_txt.append("")
        rep.update(src=pk, size=img.size, holes=int((rgba[..., 3] < 128).sum()))
        report[sh] = rep
        print(sh, json.dumps(rep))
    # shaders that share a toned image with another (the Enfield's two-sided cull surface uses enfield.tga)
    for sh, img in SHARED.items():
        body = res_body[sh.lower()]["body"]
        mp = re.findall(r"(?i)\bmap\s+(\S+)", body)
        assert len(mp) == 1, mp
        newbody = body.replace(mp[0], "textures/coop_fpv/fl/coop_fpv_fl_%s.tga" % img.lower())
        newbody = re.sub(r"(?im)^\s*qer_editorimage\s+\S+\s*\n", "", newbody)
        shader_txt.append(re.sub(r"^\S+", "coop_fpv_fl_" + sh.lower(), newbody, count=1).replace("\r", ""))
        shader_txt.append("")
    open(os.path.join(MOD, "scripts", "coop_fpv_fl.shader"), "w", newline="\n").write("\n".join(shader_txt))
    json.dump(report, open(os.path.join(PREV, "tone_report.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
