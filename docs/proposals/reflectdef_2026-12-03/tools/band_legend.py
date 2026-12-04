"""band_legend.py <rset dir> - the GRAPHICS radio's BAND switch legends as one left-aligned column.

sel_cell (radio_faces.py) puts each legend at the tip of its tick, so with three detents (-30/0/+30) LIGHTING and
REFLECTIONS start 3 units nearer the knob than GEOMETRY, and REFLECTIONS (below-right) tucked its R under the knob
piece's rim and shadow (coordinator QA 2026-12-03). Every legend box starts at cx + COL instead; the ticks stay. Run after
theme/radio_faces.py: patches out/rset_graphics.json and re-prints tex/rs_graphics_p<k>_print.png from it.
"""
import json
import os
import sys

COL = 26.0
d = sys.argv[1]
sys.path.insert(0, os.path.join(d, "theme"))
import radio_faces as F  # noqa: E402

p = os.path.join(d, "blender", "out", "rset_graphics.json")
L = json.load(open(p))
ps = L["pageswitch"]
for pos in ps["positions"]:
    pos["box"][0] = ps["c"][0] + COL
json.dump(L, open(p, "w"), indent=1)
for k, page in enumerate(L["pages"]):
    F.page_print(L, page, F.STYLES["graphics"]).save(os.path.join(d, "blender", "tex", "rs_graphics_p%d_print.png" % k))
print("band legends at cx+%g:" % COL, [(q["label"], round(q["box"][0], 1)) for q in ps["positions"]])
