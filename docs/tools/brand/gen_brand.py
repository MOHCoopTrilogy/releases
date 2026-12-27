"""gen_brand.py - the mod's icon and page badge (Medal of Honor Ultimate Assault). Everything is drawn here: no photo, no
outside art, no official logo. Font: Bahnschrift (Windows), the one the title pictures already use.

  python docs/tools/brand/gen_brand.py sheet <out.png>     the three designs at 256/48/32/16 on a dark and a light desktop
  python docs/tools/brand/gen_brand.py build <A|B|C>       writes installer/mohcoop.ico, installer/servergui/mohcoop_server.ico, docs/badge.png
                                                           (the file names stay: the updater, the shortcuts and the README read them)
  python docs/tools/brand/gen_brand.py ico <A|B|C> <out.ico>

Each size is drawn for itself: at 48 and under the fine parts go and the strokes get heavier."""
import io, os, struct, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
FONT = "C:/Windows/Fonts/bahnschrift.ttf"
GOLD, WHITE, GREY = (214, 170, 84), (240, 238, 230), (150, 150, 140)
DARK, DARK2 = (30, 34, 26), (14, 16, 12)
OLIVE, OLIVE2 = (92, 98, 56), (62, 67, 38)
TEAL, TEAL2 = (14, 104, 92), (6, 66, 58)
WOOD = (104, 66, 38)
NAMES = {"A": "A  Monogram", "B": "B  Helmet on the briefing board", "C": "C  Three campaigns, one push"}


def font(size, var):
    f = ImageFont.truetype(FONT, max(1, int(size)))
    f.set_variation_by_name(var)
    return f


def plate(S, r, top, bottom, edge=None, ew=0.0):
    """rounded square, vertical shade, optional edge; S pixels wide"""
    m = Image.new("L", (S, S), 0)
    p = 0 if S <= 192 else S * 0.02
    ImageDraw.Draw(m).rounded_rectangle([p, p, S - 1 - p, S - 1 - p], S * r, fill=255)
    g = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(g)
    for y in range(S):
        k = y / S
        d.line([(0, y), (S, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(top, bottom)) + (255,))
    if edge:
        d.rounded_rectangle([p, p, S - 1 - p, S - 1 - p], S * r, outline=edge + (255,), width=max(1, int(S * ew)))
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(g, (0, 0), m)
    return out


def fit_text(im, text, box, fill, var="Bold Condensed"):
    """the text's ink fills the box exactly in height, centred; narrower than the box stays narrower"""
    x0, y0, x1, y1 = box
    f = font(400, var)
    b = f.getbbox(text)
    t = Image.new("L", (b[2] - b[0], b[3] - b[1]), 0)
    ImageDraw.Draw(t).text((-b[0], -b[1]), text, font=f, fill=255)
    k = min((x1 - x0) / t.width, (y1 - y0) / t.height)
    t = t.resize((max(1, int(t.width * k)), max(1, int(t.height * k))), Image.LANCZOS)
    im.paste(Image.new("RGBA", t.size, fill + (255,)), (int((x0 + x1 - t.width) / 2), int((y0 + y1 - t.height) / 2)), t)


def bez(p, n=40):
    out = []
    for i in range(0, len(p) - 1, 3):
        a, b, c, d = p[i:i + 4]
        for j in range(n):
            t = j / n
            u = 1 - t
            out.append(tuple(u**3 * a[k] + 3 * u*u*t * b[k] + 3 * u*t*t * c[k] + t**3 * d[k] for k in (0, 1)))
    return out


SHELL = [(0.10, 0.655), (0.13, 0.62), (0.145, 0.56), (0.15, 0.50), (0.17, 0.28), (0.33, 0.185), (0.51, 0.185),
         (0.69, 0.185), (0.82, 0.29), (0.845, 0.50), (0.85, 0.555), (0.885, 0.60), (0.935, 0.625),
         (0.95, 0.635), (0.94, 0.665), (0.92, 0.665), (0.84, 0.655), (0.78, 0.665), (0.70, 0.695),
         (0.58, 0.735), (0.42, 0.74), (0.30, 0.715), (0.22, 0.70), (0.16, 0.68), (0.10, 0.655)]


def helmet(im, box, fill, shade, small):
    x0, y0, w = box
    d = ImageDraw.Draw(im)
    P = lambda q: [(x0 + a * w, y0 + b * w) for a, b in q]
    lw = int(w * 0.032)
    if not small:   # chin strap
        d.line(P(bez([(0.34, 0.71), (0.37, 0.82), (0.45, 0.875), (0.53, 0.875), (0.61, 0.875), (0.68, 0.80), (0.70, 0.68)])), fill=shade + (255,), width=lw, joint="curve")
    d.polygon(P(bez(SHELL)), fill=fill + (255,))
    if not small:   # the rolled rim
        rim = bez([(0.145, 0.60), (0.30, 0.655), (0.44, 0.67), (0.56, 0.655), (0.68, 0.64), (0.78, 0.605), (0.86, 0.595)])
        d.line(P(rim), fill=shade + (255,), width=max(1, int(w * 0.018)), joint="curve")


def chevron(d, cx, y, w, h, t, fill):
    d.polygon([(cx - w / 2, y + h), (cx, y), (cx + w / 2, y + h), (cx + w / 2, y + h + t), (cx, y + t), (cx - w / 2, y + h + t)], fill=fill + (255,))


U16A = ("XX.XX..XXX..", "XX.XX..XXX..", "XX.XX..X.X..", "XX.XX.XX.XX.", "XX.XX.XXXXX.", "XX.XX.XXXXX.", "XXXXX.XX.XX.", ".XXX..XX.XX.")


def draw(which, px):
    """one icon at px pixels, drawn 8 times as large and reduced"""
    if which == "A" and px == 16:   # letters set pixel by pixel: reduced ones turn to mud
        im = Image.new("RGBA", (16, 16), DARK2 + (255,))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 15, 15], outline=GOLD + (255,))
        for q in ((0, 0), (15, 0), (0, 15), (15, 15)):
            im.putpixel(q, (0, 0, 0, 0))
        for y, row in enumerate(U16A):
            for x, c in enumerate(row):
                if c == "X":
                    im.putpixel((2 + x, 4 + y), WHITE + (255,))
        return im
    k = 8 if px <= 128 else 4
    S = px * k
    small = px <= 48
    tiny = px <= 24
    if which == "A":
        im = plate(S, 0.14, DARK, DARK2, GOLD, 0.075 if tiny else 0.055 if small else 0.028)
        if small:
            fit_text(im, "UA", (S * 0.15, S * 0.17, S * 0.85, S * 0.83), WHITE, "Bold" if tiny else "Bold SemiCondensed")
        else:
            d = ImageDraw.Draw(im)
            fit_text(im, "UA", (S * 0.13, S * 0.20, S * 0.87, S * 0.70), WHITE, "Bold SemiCondensed")
            for i in (-1, 0, 1):    # three bars: the three campaigns
                d.rectangle([S * (0.5 + i * 0.21) - S * 0.09, S * 0.79, S * (0.5 + i * 0.21) + S * 0.09, S * 0.825], fill=GOLD + (255,))
    elif which == "B":
        im = plate(S, 0.12, TEAL, TEAL2, None if tiny else WOOD, 0.08 if small else 0.06)
        if small:
            helmet(im, (S * -0.02, S * 0.02, S * 1.03) if tiny else (S * 0.06, S * 0.055, S * 0.88), WHITE, TEAL2, True)
        else:
            helmet(im, (S * 0.13, S * 0.02, S * 0.74), WHITE, (150, 176, 166), False)
            fit_text(im, "ULTIMATE ASSAULT", (S * 0.14, S * 0.735, S * 0.86, S * 0.83), WHITE, "SemiBold Condensed")
    else:
        im = plate(S, 0.14, OLIVE, OLIVE2, None if small else (42, 46, 26), 0.0 if small else 0.022)
        d = ImageDraw.Draw(im)
        if small:
            w, h, t, y, st = 0.70, 0.24, 0.13, 0.11, 0.215
        else:
            w, h, t, y, st = 0.62, 0.22, 0.105, 0.16, 0.185
        for i, c in enumerate((GOLD, WHITE, WHITE)):
            chevron(d, S * 0.5, S * (y + i * st), S * w, S * h, S * t, c)
    return im.resize((px, px), Image.LANCZOS)


def server(which, px):
    """the server window's icon: the same design with a rack in the corner"""
    im = draw(which, px)
    k = 8 if px <= 128 else 4
    S = px * k
    o = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(o)
    a, b = S * 0.46, S * 0.99
    d.rounded_rectangle([a, a, b, b], S * 0.05, fill=(24, 24, 20, 255), outline=GOLD + (255,), width=int(S * 0.035))
    n = 2 if px <= 32 else 3
    h = (b - a - S * 0.12) / n
    for i in range(n):
        y = a + S * 0.07 + i * h
        d.rectangle([a + S * 0.075, y, b - S * 0.075, y + h * 0.68], fill=GOLD + (255,))
        if px > 32:
            r = h * 0.17
            cx, cy = b - S * 0.125, y + h * 0.34
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(40, 130, 60, 255))
    im.alpha_composite(o.resize((px, px), Image.LANCZOS))
    return im


def ico(fn, path):
    """every size as its own drawing: BMP up to 64 (old Windows dialogs and the resource compiler), PNG above"""
    blobs = []
    for s in SIZES:
        im = fn(s)
        bio = io.BytesIO()
        if s > 64:
            im.save(bio, "PNG", optimize=True)
            blobs.append(bio.getvalue())
        else:
            px = im.tobytes("raw", "BGRA")
            rows = b"".join(px[(s - 1 - y) * s * 4:(s - y) * s * 4] for y in range(s))
            mask = b"\0" * (((s + 31) // 32) * 4 * s)
            blobs.append(struct.pack("<IiiHHIIiiII", 40, s, s * 2, 1, 32, 0, len(rows) + len(mask), 0, 0, 0, 0) + rows + mask)
    off = 6 + 16 * len(SIZES)
    head = struct.pack("<HHH", 0, 1, len(SIZES))
    for s, b in zip(SIZES, blobs):
        head += struct.pack("<BBBBHHII", s & 255, s & 255, 0, 0, 1, 32, len(b), off)
        off += len(b)
    open(path, "wb").write(head + b"".join(blobs))


def spaced(d, x, y, t, f, fill, sp):
    for c in t:
        d.text((x, y), c, font=f, fill=fill)
        x += d.textlength(c, font=f) + sp
    return x - sp


def badge(which):
    """docs/badge.png: icon left, the name right, on the mod's dark plate; readable on a light and a dark page"""
    W, H = 1500, 460
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, W - 1, H - 1], 28, fill=255)
    g = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(g)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(DARK, DARK2)) + (255,))
    im.paste(g, (0, 0), m)
    ic = draw(which, 340)
    im.alpha_composite(ic, (60, 60))
    d = ImageDraw.Draw(im)
    x = 456
    f = font(176, "Bold Condensed")
    wide = d.textlength("ULTIMATE ASSAULT", font=f)
    f = font(176 * (W - x - 60) / wide, "Bold Condensed")
    d.text((x - 6, 142), "ULTIMATE ASSAULT", font=f, fill=WHITE)
    s = font(62, "SemiLight SemiCondensed")
    spaced(d, x, 62, "MEDAL OF HONOR", s, GOLD, 17)
    t = font(36, "SemiBold SemiCondensed")
    d.text((x, 350), "ALLIED ASSAULT  \u00b7  SPEARHEAD  \u00b7  BREAKTHROUGH  \u00b7  CO-OP", font=t, fill=GREY)
    return im


def sheet(path):
    W, H, pad = 1800, 1640, 40
    im = Image.new("RGB", (W, H), (58, 60, 56))
    d = ImageDraw.Draw(im)
    d.text((pad, 24), "MEDAL OF HONOR ULTIMATE ASSAULT  -  three icon designs", font=font(40, "Bold SemiCondensed"), fill=WHITE)
    d.text((pad, 78), "Real pixel sizes 256, 48, 32, 16. Far right: 32 and 16 enlarged, only to judge them.", font=font(24, "Regular"), fill=(200, 200, 190))
    y = 130
    for which in "ABC":
        d.text((pad, y), NAMES[which], font=font(32, "SemiBold SemiCondensed"), fill=GOLD)
        y += 46
        for i, (bgc, fg, name) in enumerate((((24, 32, 44), WHITE, "dark desktop"), ((226, 232, 238), (30, 30, 30), "light desktop"))):
            x = pad + i * 870
            d.rectangle([x, y, x + 850, y + 410], fill=bgc)
            im.paste(draw(which, 256), (x + 24, y + 30), draw(which, 256))
            d.text((x + 24 + 128, y + 296), "Medal of Honor\nUltimate Assault", font=font(20, "Regular"), fill=fg, anchor="ma", align="center")
            yy = y + 50
            for s in (48, 32, 16):
                ic = draw(which, s)
                im.paste(ic, (x + 330 - s // 2, yy), ic)
                d.text((x + 370, yy + s // 2), "%d" % s, font=font(20, "Regular"), fill=fg, anchor="lm")
                yy += s + 40
            sv = server(which, 96)
            im.paste(sv, (x + 300, y + 250), sv)
            d.text((x + 348, y + 356), "server app", font=font(18, "Regular"), fill=fg, anchor="ma")
            for s, xx, yy in ((32, x + 470, y + 30), (16, x + 650, y + 30)):
                b = draw(which, s).resize((160, 160), Image.NEAREST) if s == 32 else draw(which, s).resize((160, 160), Image.NEAREST)
                im.paste(b, (xx, yy), b)
                d.text((xx + 80, yy + 168), "%d enlarged" % s, font=font(18, "Regular"), fill=fg, anchor="ma")
            d.text((x + 838, y + 400), name, font=font(18, "Regular"), fill=fg, anchor="rs")
            # the page badge, small
            bd = badge(which).resize((359, 110), Image.LANCZOS)
            im.paste(bd, (x + 470, y + 252), bd)
        y += 410 + 28
    d.text((pad, H - 40), "Drawn for this mod: no official logo, no star-and-laurel medal, no outside art, no AI pictures.", font=font(22, "Regular"), fill=(200, 200, 190))
    im.save(path)


def main(a):
    if len(a) == 2 and a[0] == "sheet":
        sheet(a[1])
    elif len(a) == 3 and a[0] == "ico" and a[1] in NAMES:
        ico(lambda s: draw(a[1], s), a[2])
    elif len(a) == 2 and a[0] == "build" and a[1] in NAMES:
        ico(lambda s: draw(a[1], s), os.path.join(ROOT, "installer", "mohcoop.ico"))
        ico(lambda s: server(a[1], s), os.path.join(ROOT, "installer", "servergui", "mohcoop_server.ico"))
        badge(a[1]).save(os.path.join(ROOT, "docs", "badge.png"), optimize=True)
        print("built", NAMES[a[1]])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
