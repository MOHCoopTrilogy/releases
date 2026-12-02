"""raw headline to 2 decimals from units_fl_<level>.tsv (report.py's formula: visible rows, C = 1, P = frac,
DEFAULT.XBE / films excluded)"""
import csv
import sys
EXCL = {"XBE", "mpc.film", "film.vp6"}
for p in sys.argv[1:]:
    v = c = 0.0
    for r in csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"):
        if r["type"] in EXCL or r["visible"] != "1":
            continue
        b = int(r["bytes"])
        v += b
        c += b if r["cls"] == "C" else (b * float(r["frac"] or 0) if r["cls"] == "P" else 0)
    print(p, "%.2f%%" % (100 * c / v))
