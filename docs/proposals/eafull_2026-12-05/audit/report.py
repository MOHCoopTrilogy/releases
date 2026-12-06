"""Exact decode audit: measures + ranked gaps from units_*.tsv -> report_numbers.md + summary.tsv (LOCAL analysis).

  python -I -B report.py

Measures per mission (DEFAULT.XBE, type XBE, excluded everywhere):
  bytes      sum(bytes) per class / all bytes
  types      distinct (kind, type) groups, each counted once under the class holding most of its bytes
  instances  sum(instances) per class
  HEADLINE   player-visible bytes reaching the game: over rows with visible == 1,
             (bytes of C + bytes of P x frac) / visible bytes
  decoded    (C + D + NA + P x frac) bytes / all bytes - how much is understood, converted or not
Gaps: D / P / U rows grouped by (class, type); missing bytes = bytes x (1 - frac) for P, bytes otherwise; ranked by
impact (H, M, L) then missing bytes."""
import collections
import glob
import re
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

K = ["C", "D", "P", "U", "NA"]
EXCL = {"XBE", "mpc.film", "film.vp6"}     # engine code; the opt-in briefing / intro films (reported apart)
NAMES = {"fl_1_1": "Sealed Orders (Frontline 1_1)", "fl_1_3": "Anchor & Anvil (Frontline 1_3)",
         "ea_1_11": "Their Dying Breath (European Assault 1_11)"}


AUDIO = re.compile(r"^(abk|ast|mus|bank|music|ubr|mix|dsp|som|mpf)\.|^(abk|som|mpf)$")


def split_headline(V, cred):
    """visible headline split into audio / everything else (audio dominates the bytes)"""
    out = {}
    for nm, sel in (("audio", lambda r: AUDIO.match(r["type"])), ("non-audio", lambda r: not AUDIO.match(r["type"]))):
        rs = [r for r in V if sel(r)]
        vb = sum(int(r["bytes"]) for r in rs)
        out[nm] = (100.0 * sum(int(r["bytes"]) * cred(r) for r in rs) / vb if vb else 0.0, vb)
    return out


def measures(R):
    R = [r for r in R if r["type"] not in EXCL]
    b, i, grp = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
    for r in R:
        b[r["cls"]] += int(r["bytes"])
        i[r["cls"]] += int(r["instances"])
        grp[(r["kind"], r["type"])][r["cls"]] += int(r["bytes"]) or 1
    ty = collections.Counter(max(v, key=v.get) for v in grp.values())
    V = [r for r in R if r["visible"] == "1"]
    vb = sum(int(r["bytes"]) for r in V)
    cred = lambda r: 1.0 if r["cls"] == "C" else float(r["frac"]) if r["cls"] == "P" else 0.0  # noqa: E731
    hc = sum(int(r["bytes"]) * cred(r) for r in V)
    tb = sum(b.values())
    dec = sum(int(r["bytes"]) * (1.0 if r["cls"] in ("C", "D", "NA") else float(r["frac"]) if r["cls"] == "P" else 0)
              for r in R)
    # visible, by type (each visible type weighted equally, credited by its byte-weighted converted share)
    vg = collections.defaultdict(lambda: [0, 0.0])
    for r in V:
        g = vg[(r["kind"], r["type"])]
        g[0] += int(r["bytes"]) or 1
        g[1] += (int(r["bytes"]) or 1) * cred(r)
    vtypes = sum(c / n for n, c in vg.values()) / max(1, len(vg))
    sp = split_headline(V, cred)
    return {"split": sp, "bytes": b, "tb": tb, "inst": i, "ti": sum(i.values()), "types": ty, "tt": sum(ty.values()),
            "headline": 100.0 * hc / vb if vb else 0, "vb": vb, "decoded": 100.0 * dec / tb if tb else 0,
            "vtypes": 100.0 * vtypes, "nvtypes": len(vg)}


def gaps(R):
    g = collections.defaultdict(lambda: {"miss": 0.0, "bytes": 0, "n": 0, "vis": set(), "imp": set(), "note": "",
                                         "files": set()})
    for r in R:
        if r["cls"] not in ("D", "P", "U") or r["type"] in EXCL:
            continue
        k = (r["cls"], r["type"], r["impact"] or "L")
        x = g[k]
        fr = float(r["frac"]) if r["cls"] == "P" else 0.0
        x["miss"] += int(r["bytes"]) * (1 - fr)
        x["bytes"] += int(r["bytes"])
        x["n"] += int(r["instances"])
        x["vis"].add(r["visible"])
        x["imp"].add(r["impact"] or "L")
        x["files"].add(os.path.basename(r["file"]))
        if len(r["note"]) > len(x["note"]):
            x["note"] = r["note"]
    rank = {"H": 0, "M-H": 1, "M": 2, "L-M": 3, "M-L": 3, "L": 4, "-": 5}
    out = []
    for (c, t, _i), x in g.items():
        imp = min(x["imp"], key=lambda s: rank.get(s, 4))
        out.append((rank.get(imp, 4) if "1" in x["vis"] else 6, -x["miss"], c, t, imp, x))
    out.sort()
    return out


def load_approvals():
    p = os.path.join(HERE, "approvals.json")
    return common_json(p) if os.path.exists(p) else {"approved": [], "doubtful": []}


def common_json(p):
    import json
    return json.load(open(p, encoding="utf-8"))


def _hit(e, key, r):
    return (key in e["missions"] and r["type"] in e["types"] and r["cls"] in e.get("cls", ("D", "P", "U"))
            and ("uids" not in e or r["uid"] in e["uids"]) and ("note" not in e or re.search(e["note"], r["note"])))


def realgaps(R, key, A):
    """REAL-GAPS view (reclassification only): D / P / U rows covered by a recorded user approval (approvals.json) are
    class APPROVED and their missing bytes count as reaching the game; the raw headline is untouched."""
    R = [r for r in R if r["type"] not in EXCL and r["cls"] in ("D", "P", "U")]
    miss = lambda r: int(r["bytes"]) * (1 - (float(r["frac"]) if r["cls"] == "P" else 0.0))  # noqa: E731
    appr, doub, taken = [], [], set()
    for e in A["approved"]:
        rs = [r for r in R if _hit(e, key, r)]
        taken.update(id(r) for r in rs)
        if rs:
            appr.append((e, sum(miss(r) for r in rs if r["visible"] == "1"), sum(miss(r) for r in rs), len(rs)))
    for e in A["doubtful"]:
        rs = [r for r in R if id(r) not in taken and _hit(e, key, r)]
        if rs:
            doub.append((e, sum(miss(r) for r in rs if r["visible"] == "1"), len(rs)))
    return appr, doub


def fmt_pct(c, t):
    return " | ".join("%.2f%%" % (100.0 * c[k] / t) if t else "-" for k in K)


def main():
    lines, summ = [], ["mission\tmeasure\ttotal\t" + "\t".join(K) + "\theadline\tdecoded\tvisible_types"]
    A, reals = load_approvals(), []
    for p in sorted(glob.glob(os.path.join(HERE, "units_*.tsv"))):
        key = os.path.basename(p)[6:-4]
        R = common.read_tsv(p)
        m = measures(R)
        films = [r for r in R if r["type"] in ("mpc.film", "film.vp6")]
        fl_txt = ("Excluded: DEFAULT.XBE (engine code, NA) and the opt-in film %s (%s bytes, %s)." % (
            ", ".join(os.path.basename(r["file"]) for r in films), "{:,}".format(sum(int(r["bytes"]) for r in films)),
            "/".join(sorted(set(r["cls"] for r in films))))) if films else "Excluded: DEFAULT.XBE (engine code, NA); "             "the mission-1 briefing film is counted under Sealed Orders."
        lines += ["", "### %s" % NAMES.get(key, key), "", fl_txt, "",
                  "**Headline: %.1f%%** of the player-visible disc data reaches the game (visible bytes, P credited by "
                  "its decoded fraction; %s visible bytes). Decoded at all (converted or not): %.1f%% of all bytes. "
                  "Visible unit types, each weighted equally: %.1f%% (%d types). Split of the headline: audio %.1f%% of "
                  "%s visible audio bytes, everything else %.1f%% of %s." % (
                      m["headline"], "{:,}".format(m["vb"]), m["decoded"], m["vtypes"], m["nvtypes"],
                      m["split"]["audio"][0], "{:,}".format(m["split"]["audio"][1]), m["split"]["non-audio"][0],
                      "{:,}".format(m["split"]["non-audio"][1])), "",
                  ]
        appr, doub = realgaps(R, key, A)
        real = m["headline"] + 100.0 * sum(a[1] for a in appr) / m["vb"] if m["vb"] else 0.0
        reals.append("%s\traw %.2f\treal-gaps %.2f\tapproved visible bytes %d" % (key, m["headline"], real,
                                                                              sum(a[1] for a in appr)))
        lines += ["Two headlines (raw = the audit as traced; real gaps = D / P / U rows covered by a RECORDED user "
                  "approval, approvals.json, credited as reaching the game):", "",
                  "| headline | value | visible bytes reaching the game |", "|---|---:|---:|",
                  "| raw | %.1f%% | %s |" % (m["headline"], "{:,}".format(int(m["headline"] * m["vb"] / 100.0))),
                  "| real gaps | %.1f%% | %s |" % (real, "{:,}".format(int(real * m["vb"] / 100.0))), "",
                  "APPROVED (credited in the real-gaps headline):", "",
                  "| item | rows | missing bytes (visible) | proof |", "|---|---:|---:|---|"]
        lines += ["| %s | %d | %s | %s |" % (e["item"], n, "{:,}".format(int(v)), e["proof"].replace("|", "/"))
                  for e, v, _t, n in appr] or ["| (none) | | | |"]
        lines += ["", "DOUBTFUL (probably approved or user-named, but no written approval found - NOT credited):", "",
                  "| item | rows | missing bytes (visible) | why doubtful |", "|---|---:|---:|---|"]
        lines += ["| %s | %d | %s | %s |" % (e["item"], n, "{:,}".format(int(v)), e["why"].replace("|", "/"))
                  for e, v, n in doub] or ["| (none) | | | |"]
        lines += ["", "| measure | total | C | D | P | U | NA |", "|---|---:|---:|---:|---:|---:|---:|",
                  "| bytes | %s | %s |" % ("{:,}".format(m["tb"]), fmt_pct(m["bytes"], m["tb"])),
                  "| unit types | %d | %s |" % (m["tt"], fmt_pct(m["types"], m["tt"])),
                  "| record / unit instances | %s | %s |" % ("{:,}".format(m["ti"]), fmt_pct(m["inst"], m["ti"])),
                  "", "Remaining gaps (D / P / U), ranked by player impact then missing bytes:", "",
                  "| # | class | type | impact | missing bytes | instances | files | note |",
                  "|---:|---|---|---|---:|---:|---|---|"]
        for n, (_r, _m, c, t, imp, x) in enumerate(gaps(R), 1):
            vis = "" if "1" in x["vis"] else " (not visible)"
            lines.append("| %d | %s | %s | %s%s | %s | %d | %s | %s |" % (
                n, c, t, imp, vis, "{:,}".format(int(x["miss"])), x["n"], ", ".join(sorted(x["files"]))[:60],
                x["note"].replace("|", "/")[:160]))
        for nm, c, t in (("bytes", m["bytes"], m["tb"]), ("types", m["types"], m["tt"]), ("instances", m["inst"],
                                                                                         m["ti"])):
            summ.append("%s\t%s\t%d\t%s\t%.2f\t%.2f\t%.2f" % (key, nm, t, "\t".join("%.2f" % (100.0 * c[k] / t)
                                                                                  for k in K), m["headline"],
                                                              m["decoded"], m["vtypes"]))
    open(os.path.join(HERE, "report_numbers.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    open(os.path.join(HERE, "summary.tsv"), "w", encoding="utf-8").write("\n".join(summ) + "\n")
    print("\n".join(summ))
    print("\n".join(reals))


if __name__ == "__main__":
    main()
