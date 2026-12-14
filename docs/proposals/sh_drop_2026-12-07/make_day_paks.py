"""TEST ONLY daylight override paks for the t1l1 drop captures (never shipped).
day_stock.pk3 : retail gPortal_1..17 drawn 4x brighter (identity stage + 3 additive copies of the same map)
day_after.pk3 : HD gPortal tiles + 3D ring at rgbGen constant 1.0 (they are stored at gain 4 -> the same 4x)
  python make_day_paks.py"""
import os, re, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SD = os.path.dirname(HERE)
OUT = os.path.join(SD, "day")
os.makedirs(OUT, exist_ok=True)

stock = open(os.path.join(SD, "ref", "scripts", "static_groundPortal_1_1.shader"), encoding="latin-1").read()
blocks = []
for m in re.finditer(r"^(gPortal_\d+)\s*\{.*?map\s+(\S+)", stock, re.S | re.M):
    name, tex = m.group(1), m.group(2)
    st = "\t{\n\t\tmap %s\n\t\trgbGen identity\n\t}\n" % tex
    add = "\t{\n\t\tmap %s\n\t\trgbGen identity\n\t\tblendfunc add\n\t}\n" % tex
    blocks.append("%s\n{\n%s%s%s%s}\n" % (name, st, add, add, add))
with zipfile.ZipFile(os.path.join(OUT, "day_stock.pk3"), "w") as z:
    z.writestr("scripts/zzz_sdday_stock.shader", "// TEST ONLY daylight\n" + "\n".join(blocks))
print("stock day shaders:", len(blocks))

src = []
with zipfile.ZipFile(os.path.join(SD, "zzzzzzzzzz_coop_groundportal.pk3")) as z:
    src.append(z.read("scripts/zz_coop_groundportal.shader").decode("latin-1"))
with zipfile.ZipFile(os.path.join(SD, "ring", "ringB_test.pk3")) as z:
    src.append(z.read("scripts/zz_coop_t1l1_ring.shader").decode("latin-1"))
txt = "\n".join(s.replace("rgbGen constant 0.25 0.25 0.25", "rgbGen constant 1.0 1.0 1.0") for s in src)
with zipfile.ZipFile(os.path.join(OUT, "day_after.pk3"), "w") as z:
    z.writestr("scripts/zzz_sdday_after.shader", "// TEST ONLY daylight\n" + txt)
print("after day shaders: ok", txt.count("rgbGen constant 1.0"))
