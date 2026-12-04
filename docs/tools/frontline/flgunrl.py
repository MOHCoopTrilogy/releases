"""[rlsync 2026-12-01] the disc reload sounds on the BASE reload animation's own frames (runs on the PLAYER's PC inside
the guns converters, Frontline flguns.py and European Assault eaguns.py; nothing disc-derived is shipped).

The user: "the reload sound for the frontline tommy isn't syncing with the animation". A converted gun keeps the base
gun's reload animations (the shared body, models/weapons/byo/body/<base>.txt) and plays its reload alias once, at the
anim's `entry`. The disc reload clip was baked with its stages at the DISC animation's times (Frontline's Thompson:
mag out 0.60 s, mag in 1.67 s, bolt 2.93 s of a 4.0 s clip), so on MOHAA's 2.8 s Thompson reload (mag out 0.30 s, mag
in 1.57 s, bolt 2.07 s) the mag-in came 0.1 s late and the bolt 0.87 s after the hand had pulled it.

Here each disc stage (a labelled group of parts: "out", "in", "bolt") is moved onto the base animation's own frame
for that event, measured from the body the player's install has:
  * out / in   the magazine surface the base anims toggle (`<frame> surface <clip> +nodraw` = the hand takes the
               magazine, `-nodraw` = the new one seated), from the calm `reload` row (the hands of every calm reload
               row - hip, aimed, empty, loaded - put the magazine at the same frames to within one frame: DTW of the
               left hand on the Thompson's 12 rows, rlsync 2026-12-01); "out" moves earlier to the first frame a
               magazine bone moves, where the gun has one (the pistols' clip drops 5 frames before it hides)
  * bolt       the first frame the gun's bolt / slide bone moves (BOLT_BONES) in the calm rows that play the alias
               (median over hip and aimed); a row with no bolt motion (a loaded reload) gets no bolt stage
A stage keeps its parts' offsets from its own first part. A stage whose event the base anim does not have is left
out (the disc racks the bolt on every reload; MOHAA's loaded reload shows no rack - FIDELITY). The stress / mishap
rows (`_s` / `_m`) share the calm row's alias and so its timing (they run 0.3-0.4 s shorter / longer: PROV, the
body plays one alias for all of them)."""
import re
import statistics

BOLT_BONES = ("coop_bolt", "coop_slide", "bolt", "box02", "chamber", "m1garandchamber", "sten_bolt", "object02")
CALM = ("reload", "reload_empty", "reload_ads_empty", "reload_ads_loaded")


def anim_blocks(body):
    """body text -> {anim name: (skc, block text)} for the top-level animation rows"""
    out = {}
    for m in re.finditer(r"(?m)^\s*(\w+)\s+(\S+\.skc)[^\n]*\n\s*\{", body):
        i, depth = m.end() - 1, 0
        for j in range(i, len(body)):
            if body[j] == "{":
                depth += 1
            elif body[j] == "}":
                depth -= 1
                if depth == 0:
                    break
        out.setdefault(m.group(1), (m.group(2), body[m.end():j]))
    return out


def _skc(vfs, path):
    import mohskel
    b = vfs.read(path)
    if not b:
        return None
    try:
        return mohskel.read_skc(b)
    except Exception:           # a compressed SKAN: no frame data here
        return None


def _bolt_onset(s):
    return _onset(s, lambda b: b in BOLT_BONES)


def _onset(s, want):
    """first frame any wanted bone (by lower-case name) is 0.3 u off its frame-0 position"""
    best = None
    for c in s["channels"]:
        if not c.endswith(" pos") or not want(c[:-4].lower()):
            continue
        v = [f[c][:3] for f in s["frames"]]
        for k, p in enumerate(v):
            if sum((p[i] - v[0][i]) ** 2 for i in range(3)) ** 0.5 > 0.3:
                best = k if best is None else min(best, k)
                break
    return best


def events(vfs, body, alias):
    """-> {"out": s, "in": s, "bolt": s} (each only when the base anims show it) for the calm rows of `body` that
    play `alias` at their entry, plus "rows": the row names; {} when no calm row plays it"""
    path = re.search(r"(?m)^\$path\s+(\S+)", body)
    path = path.group(1) if path else ""
    blocks = anim_blocks(body)
    rows = [n for n in CALM if n in blocks and re.search(r"(?mi)^\s*entry\s+sound\s+%s\b" % re.escape(alias), blocks[n][1])]
    if not rows:
        return {}
    ev = {"rows": rows}
    tog = blocks.get("reload")
    if tog:
        s = _skc(vfs, "%s/%s" % (path, tog[0]))
        ft = s["frametime"] if s else 1.0 / 30
        hide = re.search(r"(?m)^\s*(\d+)\s+surface\s+\S+\s+\+nodraw", tog[1])
        show = re.search(r"(?m)^\s*(\d+)\s+surface\s+\S+\s+-nodraw", tog[1])
        if hide and show and int(hide.group(1)) < int(show.group(1)):
            ev["out"], ev["in"] = int(hide.group(1)) * ft, int(show.group(1)) * ft
            k = _onset(s, lambda b: "clip" in b) if s else None
            if k is not None and k < int(hide.group(1)):
                ev["out"] = k * ft      # a magazine bone (the pistols' clip, p38clip) drops before the surface hides
    bolts = []
    for n in rows:
        s = _skc(vfs, "%s/%s" % (path, blocks[n][0]))
        k = _bolt_onset(s) if s else None
        if k is not None:
            bolts.append(k * s["frametime"])
    if bolts:
        ev["bolt"] = statistics.median(bolts)
    return ev


def retime(parts, labels, ev):
    """parts [(sample, ms)] in the disc's order, labels [label per part] -> [(sample, ms)] with each label group moved
    so its first part sits on the base event; None when the base has no magazine event (nothing to anchor on)"""
    if "out" not in ev or "in" not in ev:
        return None
    first = {}
    for (_s, ms), lb in zip(parts, labels):
        first.setdefault(lb, ms)
    out = []
    for (s, ms), lb in zip(parts, labels):
        if lb not in ev:
            continue            # the base anim has no such event (no rack on a loaded reload)
        out.append((s, max(0, int(round(ev[lb] * 1000.0 + ms - first[lb])))))
    # a part that would land after the next stage's start (its stage outlasts the gap the base anim leaves) means the
    # labels do not fit this base anim: keep the disc timing rather than play the stages out of order
    for (_a, t0), (_b, t1), l0, l1 in zip(out, out[1:], [lb for lb in labels if lb in ev], [lb for lb in labels if lb in ev][1:]):
        if l0 != l1 and t1 < t0:
            return None
    return out or None


# ---------------------------------------------------------------------------------------------------------------- gunsync
# [gunsync 2026-12-03] user: "thompson from frontline still is not in sync". The rlsync pass above times ONE clip per alias
# on the calm rows, but one alias is played at the entry of up to nine rows: hip / aimed, loaded / empty, and the stress
# (`_s`, the calm clip time-scaled x0.8) and mishap (`_m`, stress plus a second try at the magazine) rows Player::
# CoopReloadPick plays in a fight (stress >= 0.3: most reloads under fire). On the Frontline Thompson's stress row the
# magazine seats 300 ms and the bolt 367-467 ms before its sound; the calm hip / aimed bolts sit 2 frames either side of
# their median; a loaded hip reload sharing the empty clip (BAR, P38, Hi-Standard) heard a rack the anim never shows.
#
# The shipped body (gen_disc_stubs.py, ROW_ALIAS) now names a sound per row: `<alias>_g<row code>[_s|_m]`, with the stock
# wav behind each name, so every row can carry its own clip. Here each row's clip is the disc's stages laid onto THAT
# row's frames: magazine out / in from the surface toggles of the server row the variant plays (`reload` / `reload_s` /
# `reload_m`: the server hides and shows the magazine on those frames whichever client row is shown), the bolt from the
# row's own skc. A row whose clip has no labelled stages (one-stage reloads: the M1 clip, the rockets, the split bolt
# rifles' start) gets the calm row's clip moved along the row's own anchors (piecewise linear: out, in, bolt, the end).
ROW_RX = re.compile(r"^reload(_ads)?(_empty|_loaded)?(_s|_m)?$")


def row_code(row):
    """reload -> r, reload_empty -> e, reload_ads_empty -> ae, reload_ads_loaded -> al; `_s` / `_m` stay a separate `_x`
    (the engine's random pick takes every alias that goes on from the name with anything but `_`: `_ge` must never be a
    prefix of a sibling name without one)"""
    m = ROW_RX.match(row)
    if not m:
        return None
    toks = [t for t in (m.group(1), m.group(2)) if t]
    code = "".join(t[1] for t in toks) or "r"
    return code + (m.group(3) or "")


def row_alias(alias, row):
    """the per-row sound name of `alias` on `row` (gen_disc_stubs.ROW_ALIAS writes the same)"""
    return "%s_g%s" % (alias, row_code(row))


def body_rows(body):
    """-> {row: (the alias it plays, the base alias)} for the reload rows of a per-row body; {} for an older body"""
    out = {}
    for n, (_skc, txt) in anim_blocks(body).items():
        if not ROW_RX.match(n):
            continue
        m = re.search(r"(?mi)^\s*entry\s+sound\s+(\S+)", txt)
        if not m:
            continue
        suf = "_g" + row_code(n)
        if m.group(1).endswith(suf):
            out[n] = (m.group(1), m.group(1)[:-len(suf)])
    return out


def calm_twin(row):
    return row[:-2] if row.endswith(("_s", "_m")) else row


def row_events(vfs, body, row):
    """-> {"out", "in", "bolt", "len"} (each when the base shows it) of ONE row: magazine out / in from the surface
    toggles of the server row its variant plays (a magazine bone's first move when earlier), the bolt from the row's own
    skc, "len" the row's length"""
    path = re.search(r"(?m)^\$path\s+(\S+)", body)
    path = path.group(1) if path else ""
    blocks = anim_blocks(body)
    var = row[-2:] if row.endswith(("_s", "_m")) else ""
    tog = blocks.get("reload" + var) or blocks.get("reload")
    ev = {}
    if tog:
        s = _skc(vfs, "%s/%s" % (path, tog[0]))
        ft = s["frametime"] if s else 1.0 / 30
        hide = re.search(r"(?m)^\s*(\d+)\s+surface\s+\S+\s+\+nodraw", tog[1])
        show = re.search(r"(?m)^\s*(\d+)\s+surface\s+\S+\s+-nodraw", tog[1])
        if hide and show and int(hide.group(1)) < int(show.group(1)):
            ev["out"], ev["in"] = int(hide.group(1)) * ft, int(show.group(1)) * ft
            k = _onset(s, lambda b: "clip" in b) if s else None
            if k is not None and k < int(hide.group(1)):
                ev["out"] = k * ft
    if row in blocks:
        s = _skc(vfs, "%s/%s" % (path, blocks[row][0]))
        if s:
            k = _bolt_onset(s)
            if k is not None:
                ev["bolt"] = k * s["frametime"]
            ev["len"] = len(s["frames"]) * s["frametime"]
    return ev


def warp(parts, ev_from, ev_to):
    """parts [(sample, ms)] timed on one row -> the same parts on another row, time mapped piecewise linearly through
    the anchors both rows have (0, out, in, bolt, the end); None when there is nothing to map through"""
    a = [(0.0, 0.0)] + sorted((ev_from[k] * 1000.0, ev_to[k] * 1000.0) for k in ("out", "in", "bolt", "len")
                              if k in ev_from and k in ev_to)
    if len(a) < 2:
        return None
    a2 = [a[0]]
    for p in a[1:]:                     # monotone in both: an anchor that runs backwards on either row is dropped
        if p[0] > a2[-1][0] and p[1] > a2[-1][1]:
            a2.append(p)
    if len(a2) < 2:
        return None

    def f(t):
        for (x0, y0), (x1, y1) in zip(a2, a2[1:]):
            if t <= x1:
                return y0 + (t - x0) * (y1 - y0) / (x1 - x0)
        (x0, y0), (x1, y1) = a2[-2], a2[-1]
        return y1 + (t - x1) * (y1 - y0) / (x1 - x0)
    return [(s, max(0, int(round(f(ms))))) for s, ms in parts]


def per_row(vfs, body, alias, variants, labels=None, calm=None, report=None):
    """the clip of every row of a per-row body that plays `alias`'s row name.
    variants  [[(sample, ms)], ...] the disc's parts (one list per random take), in the disc clip's time
    labels    a stage label per part ("out" / "in" / "bolt"): each row gets retime() onto its own events
    calm      {row: [[(sample, ms)], ...]} for rows not retimed: the clip the CALM twin row plays (default: the variants
              as given), warped onto the row
    -> {row alias: (row, [[(sample, ms)], ...], how)} how = "staged" / "warped" / "calm"; {} for an older body"""
    out = {}
    for row, (ra, base) in sorted(body_rows(body).items()):
        if base != alias:
            continue
        ev = row_events(vfs, body, row)
        new, how = None, None
        if labels:
            new = [retime(v, labels, ev) if len(v) == len(labels) else None for v in variants]
            how = "staged" if all(new) else None
        if not how:
            twin = calm_twin(row)
            src = (calm or {}).get(twin) or variants
            if twin == row:
                new, how = src, "calm"
            else:
                ev0 = row_events(vfs, body, twin)
                new = [warp(v, ev0, ev) for v in src]
                how = "warped" if all(new) else None
        if not how:
            new, how = variants, "calm"
        out[ra] = (row, new, how)
        if report is not None:
            report[ra] = {"row": row, "how": how, "parts": ["+".join("%d@%d" % p for p in v) for v in new],
                          "events_s": {k: round(v, 3) for k, v in ev.items()}}
    return out
