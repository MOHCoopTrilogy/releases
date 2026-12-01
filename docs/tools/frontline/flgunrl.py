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
