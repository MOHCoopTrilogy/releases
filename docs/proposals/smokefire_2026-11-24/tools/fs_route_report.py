"""fs_route_report.py - per-map table from fs_route_run.py logs (PLAN.md 6b route check).

    python fs_route_report.py <tag>      -> prints a markdown table + writes H:/hzm_work/smokefire/runs/<tag>/REPORT.md

PASS for a map = it loaded, the patrol advanced, no script error / compile failure from firespread or wind, no
fire ever ignited inside a route volume (door / ladder / use trigger) or next to a spawn, allies never took fire
damage (firespread skips them by code; any "allyhurt" would be a FAIL).
"""
import collections, glob, os, re, sys

tag = sys.argv[1]
RUN = os.path.join(r"H:\hzm_work\smokefire\runs", tag)
rows = collections.OrderedDict()
for fn in sorted(glob.glob(os.path.join(RUN, "*.log")), key=os.path.getmtime):
    cur = None
    for ln in open(fn, encoding="latin-1", errors="replace"):
        m = re.search(r"MAPTEST_LOADED (\w+)", ln)
        if m:
            cur = m.group(1)
            rows.setdefault(cur, dict(map=cur, loaded=1, adv=0, death="", stat="", routes="", test="", blk=collections.Counter(),
                                      err=[], hitch=0, src=""))
            continue
        if cur is None:
            continue
        r = rows[cur]
        if "MAPTEST2_ADVANCE" in ln or "MAPTEST_PHASE_END" in ln:
            r["adv"] = 1
        if "MAPTEST2_DEATH_OK" in ln:
            r["death"] = "ok"
        if "MAPTEST2_DEATH_HANG" in ln:
            r["death"] = "HANG"
        if "MAPTEST2_PATROL_SRC" in ln:
            r["src"] = ln.split("src=")[-1].strip()
        m = re.search(r"FIRESPREAD stat \w+ (.*)", ln)
        if m:
            r["stat"] = m.group(1).strip()
        m = re.search(r"FIRESPREAD routes (.*)", ln)
        if m:
            r["routes"] = m.group(1).strip()
        m = re.search(r"FIRESPREAD test \w+ (.*)", ln)
        if m:
            r["test"] = m.group(1).strip()
        m = re.search(r"FIRESPREAD blocked (?:seed |\d+ )(\S+)", ln)
        if m:
            r["blk"][m.group(1)] += 1
        if re.search(r"firespread|wind\.scr|maptest", ln, re.I) and re.search(r"Script Error|Couldn't compile|parse error|not properly loaded", ln, re.I):
            r["err"].append(ln.strip()[:160])
        if "Hitch warning" in ln:
            r["hitch"] += 1

out = ["| map | patrol | death | route volumes | seeds src | stat (last) | blocked by | hitch | errors |", "|---|---|---|---|---|---|---|---|---|"]
for r in rows.values():
    out.append("| %s | %s | %s | %s | %s | %s | %s | %d | %s |" % (
        r["map"], "adv" if r["adv"] else "NO ADVANCE", r["death"], r["routes"], r["test"], r["stat"],
        " ".join("%s %d" % kv for kv in r["blk"].most_common()), r["hitch"], "; ".join(r["err"][:2]) or "0"))
txt = "\n".join(out)
print(txt)
open(os.path.join(RUN, "REPORT.md"), "w").write(txt + "\n")
