import sys
sys.path.insert(0, r"C:/mohaa-coop-dev/docs/proposals/flgroups_2026-12-01/tools")
import flfsm
for lv in ("1_1","1_3"):
  for r in map(int, sys.argv[1:]):
    try:
        f = flfsm.family(lv, "SoldierA_Roamer", r)
    except Exception as e:
        print(lv, r, "ERR", e); continue
    print("=====", lv, r, "ok", f["ok"], "ids", f["ids"])
    print(" why:", "; ".join(f["why"])[:1500])
    print(" notes:", "; ".join(f["notes"])[:800])
