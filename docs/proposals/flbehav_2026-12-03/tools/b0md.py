"""[flbehav] b0map json -> markdown table (one row per behaviour-0 state). usage: b0md.py <json> <out.md>"""
import json, sys
d = json.load(open(sys.argv[1]))
NOTE = {"12": "idle", "14": "curious", "16": "alert", "20": "alert -> MG (b1 975)", "22": "MG gunner (b1 981)",
        "37": "alert at a cover point (b1 180)", "39": "attack (by weapon class: b1 227 long gun / 339 magazine / 448 / 513 pistol)",
        "45": "attack stance by weapon class (b1 324 / 433 / 499 / 619)", "46": "grenade at his feet in his attack",
        "47": "-> b1 818 (magazine gun: pick up + throw in place)", "48": "-> b1 824 (pick up + throw in place)",
        "49": "grenade: run to it, pick up, throw (b1 830)", "50": "grenade: run to it, kick (b1 852)",
        "52": "grenade: dive on it (b1 865)", "53": "grenade: run from it", "58": "move to a cover point (b1 78)",
        "65": "hit (b1 906)", "66": "killed by a blast (event 176)", "68": "thrown by the blast (b1 888 / 897 by f35)",
        "69": "killed", "70": "death (b1 957)"}
out = ["| b0 state | parent | situation | b1 requests | voice (b2) | face | timers (ticks, event) | events handled |",
       "|---:|---:|---|---|---|---|---|---|"]
for s, e in d.items():
    b1 = sorted({x for b in [e["entry"]] + list(e["ev"].values()) for x in b.get("b1", [])}, key=lambda v: (len(v), v))
    vo = sorted({x for b in [e["entry"]] + list(e["ev"].values()) for x in b.get("voice", [])})
    fa = sorted({x for b in [e["entry"]] + list(e["ev"].values()) for x in b.get("face", [])})
    tm = sorted({x for b in [e["entry"]] + list(e["ev"].values()) for x in b.get("timer", [])})
    out.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (s, e["parent"], NOTE.get(s, ""), " ".join(b1), " ".join(vo),
                                                         " ".join(fa), "; ".join(tm)[:90], " ".join(sorted(e["ev"], key=int))))
open(sys.argv[2], "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print(len(out) - 2, "states")
