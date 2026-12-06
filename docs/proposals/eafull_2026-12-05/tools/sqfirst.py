import sys, re
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eadb
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
db = eadb.DB(d)
own = {}
objs = {}
for r in db.of("SquadObjective_New"):
    m = re.match(r"^(?:JA|BR|JP|AG|END|DR)_SquadObjective_(.+?)_(\d+)$", r.name)
    if not m: continue
    o = r.s(43) if len(r.w) > 43 else ""
    g = r.u(49) if len(r.w) > 49 and eadb.is_group(r.u(49)) else None
    own[o] = r.name
    objs.setdefault(m.group(1), []).append((int(m.group(2)), r.name, g, o))
mis = 0; tot = 0
for r in db.of("SquadDefinition"):
    sq = re.sub(r"^(?:JA|BR|JP|AG|END|DR)_SquadDefinition_", "", r.name)
    f = r.s(17) if len(r.w) > 17 else ""
    disc = own.get(f)
    L = sorted(objs.get(sq, []))
    modf = next((n for num, n, g, o in L if not g), None)
    tot += 1
    if disc != modf:
        mis += 1
        print(sq, "| disc first:", f, "->", disc, "| mod first:", modf)
print("squads", tot, "mismatch", mis)
print('--- own-number vs suffix')
for sq, L in objs.items():
    for num, n, g, o in L:
        m = re.match(r"^(.*)_OBJ_(\d+)$", o or "")
        if not m or int(m.group(2)) != num or m.group(1) != sq:
            print(sq, num, n, repr(o), g)
print('--- spawn points of mismatched squads')
for r in db.of("NPCSpawnPoint"):
    for s in ("Protect_Tank", "DestroyBridgeEncounter1", "DeadBodyPrefab0"):
        if s in r.name: print(r.name)
