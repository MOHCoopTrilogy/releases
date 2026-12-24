#!/usr/bin/env python3
"""spawnaudit - SPAWN audit of a converted own-disc mission: does every record the original spawns appear in a walk?
Offline, our code; reads the pak's data script and the SERVER log of a mission walk (aiaudit.py mission --test 9, or a
discbot run). Generalises the 1_3 hotfix table (anvil spawnaudit13.py) to all three missions.

  python spawnaudit.py <pk3> <map> <server qconsole.log> <outdir>

Frontline (coop_fl_*): every actor record level.fl_axis[i] / fl_ally[i] (record fl_*_rec, group fl_*_grp). Its group's
STARTERS are the triggers that send it a start (fl_trig_send, any code) and the objects that name it (fl_obj_grp).
European Assault (coop_ea_*): every spawn point level.ea_sp_*[i] (group ea_sp_grp, ea_sp_cnt men); a starter is any
other data line that names the group.
Verdicts (the walk's own lines: FLSPAWN ..., FLTRIG n fired, FLGRP ... refused, FLMISSION complete, EASPOFF):
  OK            spawned (LATE when it waited > 15 s for an unseen spot, IN_VIEW when it spawned visible=1)
  MISSED        a starter of its group FIRED in the walk (or it starts at load) and it never spawned  -> FAIL
  REFUSED       the map script refused its group's start (FLGRP ... refused)                         -> FAIL
  NOT_REACHED   it has starters but none fired in this walk (the walk never went there)              -> FAIL if the
                walk completed the mission, else WARN
  LATE          it spawned, but waited > 30 s for a spot no player saw (the walk had moved on)        -> FAIL
                [bug-13967] not when his FLSPAWN line says a player had a CLEAR line to the spot in all but 30 s of the
                wait (clear=) and he came unseen (visible=0): flag HELD, the user's rule "never made in view" at work.
                Seconds held by the under-128u rule (close=, counts through walls) do not excuse a wait
  NO_STARTER    nothing in the data starts it and the map script logged it as never spawned, or no starter at all:
                the original never spawns it either (info)
  PARTIAL (EA)  fewer men than the record's count (info when an EASPOFF line turned the point off)
Writes <outdir>/spawnaudit.json + spawnaudit.tsv.
"""
import json
import os
import re
import sys
import zipfile

LATE_S = 15.0          # flagged
LATE_FAIL_S = 30.0     # a FAIL: the user saw "enemies spawned late"


def read_data(pk3, mapname):
    z = zipfile.ZipFile(pk3)
    names = {n.lower(): n for n in z.namelist()}
    return z.read(names["maps/%s_data.scr" % mapname]).decode("latin-1")


def walk_lines(log):
    fired, refused, spawned, never, skipped, off = set(), {}, {}, set(), set(), {}
    hold31, orec, died = {}, {}, set()
    for ln in log.splitlines():
        m = re.search(r"\^~\^~\^ FLTRIG (\w+) fired", ln)
        if m:
            fired.add(m.group(1))
        m = re.search(r"\^~\^~\^ FLGRP start (\d+) by (?:trigger )?(\S+) refused", ln)
        if m:
            refused.setdefault(int(m.group(1)), []).append(m.group(2))
        m = re.search(r"\^~\^~\^ FLSPAWN never (axis|ally) (\d+)", ln)
        if m:
            never.add((m.group(1), int(m.group(2))))
        m = re.search(r"\^~\^~\^ FLSPAWN (axis|ally|allies) (\d+) skipped", ln)
        if m:
            skipped.add((m.group(1)[:4] if m.group(1) != "allies" else "ally", int(m.group(2))))
        m = re.search(r"\^~\^~\^ FLSPAWN (?:load )?(axis|ally|allies) (\d+) (?:rec \S+ )?at .*?(?:visible=(\d) waited=([\d.]+)(?: clear=([\d.]+))?|atload=1|$)", ln)
        if m and "skipped" not in ln and "never" not in ln:
            side = "ally" if m.group(1) in ("ally", "allies") else "axis"
            spawned.setdefault((side, int(m.group(2))), []).append(
                (int(m.group(3) or 0), float(m.group(4) or 0.0), float(m.group(5) or 0.0)))
        # [flwire 2026-12-17] 3_1 runs the disc's own logic (flvm.scr): a soldier record is made by its record's
        # CREATECHILD, at its own place, and logged by record ("rec" = record index - 1, the same index fl_*_rec holds)
        m = re.search(r"\^~\^~\^ FLM soldier o\d+ \S+ rec (\d+) own at", ln) or \
            re.search(r"\^~\^~\^ FL31 (?:ally|axis) \d+ rec (\d+) ", ln)       # an ally (Tarver) is made by the map script
        if m:
            h31 = hold31.pop(int(m.group(1)), (0, 0.0))
            spawned.setdefault(("rec", int(m.group(1))), []).append(h31)
        # [flwire 2026-12-17] 3_1's spawn gate (coop_fl_3_1.scr fl31_soldier) prints how long a man waited for a spot no
        # player saw, before his FLM soldier line: that is his 'waited'; "still in view after 90 s" = made in view
        m = re.search(r"\^~\^~\^ FL31 spawn rec (\d+) held ([\d.]+) s out of view", ln)
        if m:
            v = hold31.get(int(m.group(1)), (0, 0.0))
            hold31[int(m.group(1))] = (v[0], float(m.group(2)))
        m = re.search(r"\^~\^~\^ FL31 spawn rec (\d+) still in view after", ln)
        if m:
            v = hold31.get(int(m.group(1)), (0, 0.0))
            hold31[int(m.group(1))] = (1, max(v[1], 90.0))
        m = re.search(r"\^~\^~\^ FLM soldier o(\d+) \S+ rec (\d+) own at", ln)
        if m:
            orec[int(m.group(1))] = int(m.group(2))
        m = re.search(r"\^~\^~\^ FLM soldier o(\d+) died", ln)
        if m and int(m.group(1)) in orec:
            died.add(orec[int(m.group(1))])
        m = re.search(r"\^~\^~\^ FLM trig rec (\d+) slot (\d+) msg (\d+)", ln)
        if m:
            fired.add("rec%s/%s/%s" % m.groups())
        m = re.search(r"\^~\^~\^ EASPOFF (\d+) ", ln)
        if m:
            off[int(m.group(1))] = ln.split("EASPOFF", 1)[1].strip()
    # [bug-13966] only the mission's own end counts. "FLROUTE done" (the route part), "FLTEST end" (printed whatever was
    # reached) and "DISCBOT done" passed a 1_1 walk that stood at objective 3 of 8 until its time limit
    done = any(k in log for k in ("FLMISSION complete", "FLM end ", "EAMISSION complete"))
    walk_lines.died = died
    return fired, refused, spawned, never, skipped, off, done


def logic31(logic):
    """[flwire 2026-12-17] 3_1 runs the disc's logic (flvm): a soldier record's starters are (a) the trigger records
    (no class) whose slot sends message 4 (start) to a group the record is linked to (link 65536 + group), slot 0 =
    a player enters, slot 2 = an object (a vehicle) enters; (b) for a StartByIdDeathAmbush record, the soldier records
    that share one of its 655360+ links: it spawns when one of them dies. Returns {rec: (kind, [starter], why)} with
    kind 'trig' or 'death', recs 0-based as the FLM lines print them"""
    if not logic:
        return {}
    t = logic.replace("\r", "")
    lk = {}
    for r, v in re.findall(r"level\.flm_rlk\[(\d+)\]\[\d+\] = (\d+)", t):
        lk.setdefault(int(r) - 1, set()).add(int(v))
    cls = {int(r) - 1: c for r, c in re.findall(r'level\.flm_rcls\[(\d+)\] = "([^"]*)"', t)}
    child = {int(r) - 1: c for r, c in re.findall(r'level\.flm_rchild\[(\d+)\] = "([^"]*)"', t)}
    start = {}
    for r, sl in re.findall(r"level\.flm_rsl\[(\d+)\]\[(\d+)\]\[\d+\] = 4\n", t):
        if cls.get(int(r) - 1, "") == "":
            start.setdefault(int(r) - 1, set()).add(int(sl))
    out = {}
    for rec, L in lk.items():
        if not child.get(rec):
            continue
        if cls.get(rec) == "StartByIdDeathAmbush":
            dl = {v for v in L if 655360 <= v < 720896}
            mates = sorted(q for q, M in lk.items() if q != rec and child.get(q) and (M & dl))
            out[rec] = ("death", mates, "a death ambush: spawns when a linked soldier dies")
            continue
        gs = {v for v in L if 65536 <= v < 65536 + 4096}
        ts = sorted("rec%d/%d/4" % (q, sl) for q, sls in start.items() if lk.get(q, set()) & gs for sl in sls)
        out[rec] = ("trig", ts, "")
    return out


def fl_audit(data, log, logic=None):
    fired, refused, spawned, never, skipped, _off, done = walk_lines(log)
    L31 = logic31(logic) if "FLM soldier" in log else {}
    died = getattr(walk_lines, "died", set())
    starters = {}
    for t, _j, g in re.findall(r"level\.fl_trig_send\[(\d+)\]\[(\d+)\] = (\d+)", data):
        starters.setdefault(int(g), set()).add(t)
    for o, g in re.findall(r'level\.fl_obj_grp\["([^"]+)"\] = (\d+)', data):
        starters.setdefault(int(g), set()).add("obj:" + o)
    rows = []
    for side in ("axis", "ally"):
        recs = {int(k): int(v) for k, v in re.findall(r"level\.fl_%s_rec\[(\d+)\] = (\d+)" % side, data)}
        grp = {int(k): int(v) for k, v in re.findall(r"level\.fl_%s_grp\[(\d+)\] = (\d+)" % side, data)}
        state = dict(re.findall(r'level\.fl_%s_state\[(\d+)\] = "([^"]*)"' % side, data))
        cls = dict(re.findall(r'level\.fl_%s_cls\[(\d+)\] = "([^"]*)"' % side, data))
        pos = dict(re.findall(r"level\.fl_%s\[(\d+)\] = \( ([^)]*)\)" % side, data))
        for i in sorted(set(recs) | set(int(k) for k in pos)):
            g = grp.get(i)
            st = sorted(starters.get(g, ()), key=str)
            l31 = L31.get(recs.get(i))
            if l31 and l31[0] == "trig":
                st = l31[1]                     # the disc's own start triggers (FLM trig rec R slot S msg 4)
            elif l31:
                st = ["died:rec%d" % q for q in l31[1]]
                fired = fired | {"died:rec%d" % q for q in died}
            fired_st = [s for s in st if s in fired or s.startswith("obj:")]
            sp = spawned.get((side, i)) or spawned.get(("rec", recs.get(i)))
            r = {"side": side, "i": i, "rec": recs.get(i), "group": g, "class": cls.get(str(i), ""),
                 "start": state.get(str(i), ""), "at": pos.get(str(i), "").strip(), "starters": st,
                 "starters_fired": [s for s in st if s in fired]}
            if sp:
                vis, waited = max(x[0] for x in sp), max(x[1] for x in sp)
                r["verdict"] = "OK"
                r["flags"] = ([] if waited <= LATE_S else ["LATE %.0fs" % waited]) + (["IN_VIEW"] if vis else [])
                late = [x for x in sp if x[1] > LATE_FAIL_S]
                if late and not vis and all(len(x) > 2 and x[1] - x[2] <= LATE_FAIL_S for x in late):
                    x = max(late, key=lambda q: q[1])
                    r["flags"] = ["HELD %.0fs, a player saw the spot %.0fs of it" % (x[1], x[2])]
                r["spawns"] = len(sp)
            elif g in refused:
                r["verdict"] = "REFUSED"
                r["refused_by"] = refused[g]
            elif (side, i) in skipped:
                r["verdict"] = "MISSED"
                r["why"] = "group cleaned up while he waited for an unseen spot"
            elif (side, i) in never or not st:
                r["verdict"] = "NO_STARTER"
            elif r["starters_fired"]:
                r["verdict"] = "MISSED"
            elif l31 and l31[0] == "death":
                r["verdict"] = "NOT_REACHED"
                r["why"] = l31[2] + " (none of %s died in the walk)" % ",".join(st)
            elif fired_st:
                r["verdict"] = "NOT_REACHED"
                r["why"] = "only object starters (%s), not seen in the walk" % ",".join(fired_st)
            else:
                r["verdict"] = "NOT_REACHED"
            rows.append(r)
    return rows, done, sorted(fired, key=str)


def ea_audit(data, log):
    _fired, _refused, spawned, _never, _skipped, off, done = walk_lines(log)
    grp = dict(re.findall(r'level\.ea_sp_grp\[(\d+)\] = "([^"]*)"', data))
    cnt = {k: int(v) for k, v in re.findall(r"level\.ea_sp_cnt\[(\d+)\] = (\d+)", data)}
    name = dict(re.findall(r'level\.ea_sp_name\[(\d+)\] = "([^"]*)"', data))
    team = dict(re.findall(r'level\.ea_sp_team\[(\d+)\] = "([^"]*)"', data))
    pos = dict(re.findall(r"level\.ea_sp_pos\[(\d+)\] = \( ([^)]*)\)", data))
    other = "\n".join(l for l in data.splitlines() if "ea_sp_grp[" not in l)
    rows = []
    for k in sorted(grp, key=int):
        i, g = int(k), grp[k]
        side = "ally" if team.get(k, "") in ("allies", "ally", "american") else "axis"
        sp = spawned.get((side, i)) or spawned.get(("axis" if side == "ally" else "ally", i)) or []
        n = cnt.get(k, 1)
        has_starter = bool(g) and ('"%s"' % g) in other
        r = {"side": team.get(k, ""), "i": i, "group": g, "name": name.get(k, ""), "count": n, "made": len(sp),
             "at": pos.get(k, "").strip(), "starter_in_data": has_starter}
        if sp:
            vis = max(x[0] for x in sp)
            waited = max(x[1] for x in sp)
            r["verdict"] = "OK" if len(sp) >= n else "PARTIAL"
            r["flags"] = ([] if waited <= LATE_S else ["LATE %.0fs" % waited]) + (["IN_VIEW"] if vis else [])
            if len(sp) < n and i in off:
                r["flags"].append("turned off: " + off[i])
        elif i in off:
            r["verdict"] = "NO_STARTER"
            r["why"] = "turned off before it made a man: " + off[i]
        elif has_starter:
            r["verdict"] = "NOT_REACHED"
        else:
            r["verdict"] = "NO_STARTER"
        rows.append(r)
    return rows, done, []


def main():
    pk3, mapname, logp, outdir = sys.argv[1:5]
    os.makedirs(outdir, exist_ok=True)
    data = read_data(pk3, mapname)
    log = open(logp, "rb").read().decode("latin-1")
    if "_ea_" in mapname:
        rows, done, fired = ea_audit(data, log)
    else:
        try:
            z = zipfile.ZipFile(pk3)
            nm = {n.lower(): n for n in z.namelist()}.get("maps/%s_logic.scr" % mapname)
            logic = z.read(nm).decode("latin-1") if nm else None
        except (OSError, zipfile.BadZipFile):
            logic = None
        rows, done, fired = fl_audit(data, log, logic)
    from collections import Counter
    v = Counter(r["verdict"] for r in rows)
    for r in rows:
        if r["verdict"] in ("OK", "PARTIAL") and any(f.startswith("LATE") and float(f.split()[1][:-1]) > LATE_FAIL_S
                                                   for f in r.get("flags", [])):
            r["verdict"] = "LATE"
    v = Counter(r["verdict"] for r in rows)
    fail_kinds = {"MISSED", "REFUSED", "LATE"} | ({"NOT_REACHED"} if done else set())
    fails = [r for r in rows if r["verdict"] in fail_kinds]
    flags = Counter(f.split()[0] for r in rows for f in r.get("flags", []))
    out = {"map": mapname, "log": logp, "walk_completed": done, "records": len(rows), "verdicts": dict(v),
           "flags": dict(flags), "fails": len(fails), "triggers_fired": len(fired), "rows": rows}
    json.dump(out, open(os.path.join(outdir, "spawnaudit.json"), "w"), indent=1)
    keys = ["verdict", "side", "i", "rec", "group", "name", "class", "start", "count", "made", "flags", "starters",
            "starters_fired", "at"]
    with open(os.path.join(outdir, "spawnaudit.tsv"), "w") as f:
        f.write("\t".join(keys) + "\n")
        for r in rows:
            f.write("\t".join(" ".join(map(str, r[k])) if isinstance(r.get(k), list) else str(r.get(k, "")) for k in keys) + "\n")
    print("spawnaudit %s: %d records %s flags %s, walk %s, FAILS %d" % (
        mapname, len(rows), dict(v), dict(flags), "complete" if done else "INCOMPLETE = FAIL", len(fails)))


if __name__ == "__main__":
    main()
