"""rdov_pages.py - the 3D attic radio's fade-in face overlays (textures/menu/hzm_rdov_<radio>_p<k>.jpg) for chosen pages,
cut exactly as docs/proposals/kickoff_2026-10-18/menus3d/radio_overlay.py cuts them (its graphics/controls face rect is the
fixed OVERRIDE, so no bake / calibration input is needed), plus the matching hzm_rdov.shader with any new page added
after its radio's last page. The cut is first PROVED on the shipped render: the shipped page's hi render must give back
the shipped jpg byte for byte.

    python -I rdov_pages.py <radio> <shipped hi png> <shipped rdov jpg> <shipped hzm_rdov.shader> <out dir> <k>=<hi png> [...]
"""
import os
import re
import sys

from PIL import Image

OVERRIDE = {"graphics": (90, 135, 1360, 890), "controls": (30, 90, 1395, 985)}     # radio_overlay.py
W, HH = 1440.0, 1080.0
SH = ("hzm_rdov_%s_p%d\n{\n\tnomipmaps\n\tnopicmip\n\tcull none\n\tforce32bit\n\tsurfaceparm nolightmap\n\t{\n\t\tclampMap "
      "textures/menu/hzm_rdov_%s_p%d.jpg\n\t\trgbgen global\n\t\tblendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA\n\t}\n}\n")


def cut(r, src, dst):
    x0, y0, x1, y1 = OVERRIDE[r]
    x0, y0, x1, y1 = max(x0, 6.0), max(y0, 6.0), min(x1, W - 6.0), min(y1, HH - 6.0)
    im = Image.open(src).convert("RGB")
    if im.width > 2100:
        im = im.crop((796, 0, 796 + 2048, 1536))
    f = 2048.0 / W
    im.crop((int(round(x0 * f)), int(round(y0 * f)), int(round(x1 * f)), int(round(y1 * f)))).save(dst, quality=92, subsampling=0)


def main():
    r, hi0, jpg0, shader, out = sys.argv[1:6]
    os.makedirs(out, exist_ok=True)
    proof = os.path.join(out, "_proof.jpg")
    cut(r, hi0, proof)
    same = open(proof, "rb").read() == open(jpg0, "rb").read()
    os.remove(proof)
    if not same:
        raise SystemExit("the cut does not reproduce the shipped overlay - stop")
    print("proof: shipped render -> shipped overlay, byte-identical")
    sh = open(shader, encoding="latin-1", newline="").read()
    for a in sys.argv[6:]:
        k, src = a.split("=", 1)
        k = int(k)
        cut(r, src, os.path.join(out, "hzm_rdov_%s_p%d.jpg" % (r, k)))
        print("wrote hzm_rdov_%s_p%d.jpg" % (r, k))
        if "\nhzm_rdov_%s_p%d\n" % (r, k) not in "\n" + sh:
            last = max(int(m) for m in re.findall(r"(?m)^hzm_rdov_%s_p(\d+)$" % r, sh))
            blk = SH % (r, last, r, last)
            assert blk in sh, "shader block layout changed"
            sh = sh.replace(blk, blk + "\n" + SH % (r, k, r, k), 1)
            print("shader: + hzm_rdov_%s_p%d" % (r, k))
    open(os.path.join(out, "hzm_rdov.shader"), "w", encoding="latin-1", newline="").write(sh)


if __name__ == "__main__":
    main()
