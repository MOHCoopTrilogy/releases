"""Shared helpers for the exact decode-completeness audit (LOCAL analysis, read only; disc data never leaves H:\\hzm_work).

Unit rows (one TSV per mission, units_<game>_<level>.tsv) partition the mission's disc bytes:
  game level file member kind type uid bytes instances cls frac visible impact evidence note
    file      disc path the level loads (DATA/...)
    member    archive member / chunk / section inside the file ('' = the file itself)
    kind      file | member | section | chunk | record | sample | stream | clip | texture | mesh | string | rest
    type      the unit's type (extension, chunk type name, record class, ...); unit-count measure counts types
    uid       instance id (record number, stream index, chunk offset, texture name, ...)
    bytes     bytes of disc data in this unit (rows of one file sum to the file size)
    instances record/sample/... instances the row stands for (normally 1)
    cls       C converted (reaches the game) | D decoded, not converted / dropped | P partly decoded | U unknown
              | NA decoded and fidelity-neutral to drop (invisible editor/debug/platform data)
    frac      decoded fraction 0..1 (C/D/NA = 1, U = 0, P = the decoded share, e.g. fields understood / fields)
    visible   1 = affects what a player sees / hears / experiences, 0 = not
    impact    H / M / L / - (player impact of what is missing; '-' for C / NA)
    evidence  code anchor(s) proving the class: 'file.py:line' of NON-comment converter code (anchor()), and/or the
              output evidence in the converted pak
    note      one line
    reason    [neverclean 2026-12-03] why a unit is counted as never shown (cls NA, visible 0), as '<category>: <proof>';
              categories: never_played (no script / event / record / XBE path reaches it), duplicate_take (byte-identical
              copy of a converted take), lod (lower-detail copy of a converted mesh; MOHAA has no LOD switch),
              unplaced_def (precedent: UHM02 / BM37_20L). Empty on every other row. Set by reclass(), never by hand.

anchor(): regex over the converter code with comments and docstrings stripped, so a hash or name that appears only
in a comment never counts as 'converted' (the over-crediting guard the audit was asked for)."""
import csv
import io
import os
import re
import tokenize

COLS = ["game", "level", "file", "member", "kind", "type", "uid", "bytes", "instances", "cls", "frac", "visible",
        "impact", "evidence", "note", "reason"]
FL_TOOLS = os.environ.get("HZM_DEV_ROOT", r"C:\mohaa-coop-dev") + r"\docs\tools\frontline"
EA_TOOLS = os.environ.get("HZM_DEV_ROOT", r"C:\mohaa-coop-dev") + r"\docs\tools\ea"
FL_ISO = r"H:\hzm_work\frontline_study\Medal of Honor - Frontline (USA).iso"
EA_ISO = r"H:\hzm_work\ea_study\disc\Medal of Honor - European Assault (USA).iso"
HERE = os.path.dirname(os.path.abspath(__file__))

_code_cache = {}


def code_lines(tools_dir, also_json=True):
    """{file: [(lineno, code text without comments / docstrings)]} for every .py (and .json config) in tools_dir"""
    key = (tools_dir, also_json)
    if key in _code_cache:
        return _code_cache[key]
    out = {}
    for f in sorted(os.listdir(tools_dir)):
        p = os.path.join(tools_dir, f)
        if f.endswith(".py"):
            src = open(p, encoding="utf-8", errors="replace").read()
            lines = src.splitlines()
            blank = [list(l) for l in lines]          # the source with comment / docstring characters blanked
            try:
                toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
            except (tokenize.TokenError, IndentationError, SyntaxError):
                toks = []
            prev = None
            for t in toks:
                drop = t.type == tokenize.COMMENT or (
                    t.type == tokenize.STRING and (prev is None or prev.type in (
                        tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.NL)))
                if drop:     # a comment, or a docstring (a STRING that is a statement of its own)
                    (r0, c0), (r1, c1) = t.start, t.end
                    for r in range(r0, r1 + 1):
                        if r - 1 >= len(blank):
                            break
                        a = c0 if r == r0 else 0
                        b = c1 if r == r1 else len(blank[r - 1])
                        for k in range(a, min(b, len(blank[r - 1]))):
                            blank[r - 1][k] = " "
                if t.type not in (tokenize.NL, tokenize.COMMENT):
                    prev = t
            out[f] = [(i + 1, "".join(b)) for i, b in enumerate(blank) if "".join(b).strip()]
        elif also_json and f.endswith(".json"):
            out[f] = [(i + 1, l) for i, l in enumerate(open(p, encoding="utf-8", errors="replace").read().splitlines())]
    _code_cache[key] = out
    return out


def anchor(pattern, tools_dir, files=None, flags=re.I, limit=3):
    """'file:line[, ...]' where `pattern` matches converter CODE (comments/docstrings stripped), '' if nowhere"""
    rx = re.compile(pattern, flags)
    hits = []
    for f, lines in code_lines(tools_dir).items():
        if files and not any(re.fullmatch(g, f) for g in files):
            continue
        for ln, txt in lines:
            if rx.search(txt):
                hits.append("%s:%d" % (f, ln))
                break
        if len(hits) >= limit:
            break
    return ", ".join(hits)


def row(**kv):
    r = {c: "" for c in COLS}
    r.update({k: v for k, v in kv.items() if k in r})
    r["instances"] = r["instances"] or 1
    if r["frac"] == "":
        r["frac"] = {"C": 1, "D": 1, "NA": 1, "U": 0}.get(r["cls"], 0.5)
    if r["impact"] == "" and r["cls"] in ("C", "NA"):
        r["impact"] = "-"
    return r


def reclass(rows, rules):
    """[neverclean 2026-12-03, user-approved 2026-12-03] the never-shown pass: rules = [(category, pred(row) -> proof
    string or None)]; the first rule whose pred returns a proof sets cls NA, visible 0, impact '-', reason
    '<category>: <proof>'. Returns {category: [rows, bytes]}. Unsure items get no proof and stay as gaps."""
    out = {}
    for r in rows:
        for cat, pred in rules:
            why = pred(r)
            if why:
                r["cls"], r["visible"], r["impact"], r["frac"] = "NA", 0, "-", 1
                r["reason"] = "%s: %s" % (cat, why)
                o = out.setdefault(cat, [0, 0])
                o[0] += 1
                o[1] += int(r["bytes"])
                break
    return out


def write_tsv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def read_tsv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))
