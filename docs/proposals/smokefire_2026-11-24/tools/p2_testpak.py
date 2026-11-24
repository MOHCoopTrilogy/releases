"""p2_testpak.py - smoke & fire Phase 2 test pak (PLAN.md Phase 2 design P2-C / P2-D), for sf_run.py. Built from the
COMMITTED mod scripts + the retail halftrack / stationaryweapons scripts with the Phase 2 hooks applied in memory; nothing
enters the mod tree until the user signs the look off. Includes everything fs_testpak.py ships (living fire 6b), because
a Phase 2 wreck feeds firespread -> burning.

    python p2_testpak.py      -> H:/hzm_work/smokefire/paks/p2/zzzzzzzzzzzzzz_p2_test.pk3

The hooks, all gated by the server cvar coop_fx2 (fxwreck.scr::fx2: 1 only when coop_fx2 is "1" and the map is not
Omaha m3l1a/m3l1b):
  - every vehicle death site spawns models/fx/coop2/vehdeath.tik instead of the retail death blast (a truck's second
    blast: coop2/cookoff.tik), and calls fxwreck.scr::wreck where it did not before (vehicles_thinkers truck / bike /
    sdkfz / flak88 / tanks, retail halftrack.scr, retail stationaryweapons.scr);
  - fxwreck's rank 1..3 full wrecks spawn models/emitters/coop2_wreck.tik (volumetric column + 3 flames).
"""
import io, os, re, subprocess, zipfile

MOD = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
GOG_TT = r"G:\GOG\Medal of Honor - Allied Assault War Chest\maintt\pak1.pk3"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = r"H:\hzm_work\smokefire\paks\p2\zzzzzzzzzzzzzz_p2_test.pk3"

FX2 = "local.fx2 = waitthread coop_mod/fxwreck.scr::fx2"
WRECK_FX2_LABEL = """
// [smoke&fire Phase 2, staged] 1 = use the Phase 2 vehicle-death / wreck set: server cvar coop_fx2 "1" (the A/B key, default
// off until the user signs the look off), never on Omaha (user rule: the beach stays as it is)
fx2:{
	local.r = 0
	if( getcvar( "coop_fx2" ) == "1" ){
		local.m = getcvar( "mapname" )
		if( local.m != "m3l1a" && local.m != "m3l1b" ){ local.r = 1 }
	}
}end local.r
"""


def committed(rel):
    return subprocess.run(["git", "-C", MOD, "show", "HEAD:" + rel], capture_output=True, check=True).stdout.decode("latin-1")


def retail(rel):
    with zipfile.ZipFile(GOG_TT) as z:
        return z.read(rel).decode("latin-1")


def nl_of(s):
    return "\r\n" if "\r\n" in s else "\n"


def swap(s, old_model, new_model, count):
    """every line that spawns old_model -> fx2 ? (same line with new_model) : (the line)"""
    nl = nl_of(s)
    out, n = [], 0
    for ln in s.split(nl):
        body = ln.split("//")[0]
        if old_model in body and ("spawn" in body or "spawn_fx" in body):
            ind = ln[:len(ln) - len(ln.lstrip())]
            new = body.rstrip().replace(old_model, new_model)
            out.append(ind + FX2 + "  //[smoke&fire Phase 2, staged]")
            out.append(ind + "if( local.fx2 == 1 ){ %s }else{ %s }" % (new.strip(), body.strip()))
            n += 1
        else:
            out.append(ln)
    assert n == count, (old_model, n, count)
    return nl.join(out)


def after(s, anchor, line, count=1):
    nl = nl_of(s)
    out, n = [], 0
    for ln in s.split(nl):
        out.append(ln)
        if ln.split("//")[0].strip() == anchor:
            ind = ln[:len(ln) - len(ln.lstrip())]
            out.append(ind + "if( local.fx2 == 1 ){ %s }" % line + "  //[smoke&fire Phase 2, staged] burning wreck (new site: Phase 2 only)")
            n += 1
    assert n == count, (anchor, n, count)
    return nl.join(out)


def sub1(s, old, new):
    assert s.count(old) == 1, (old[:50], s.count(old))
    return s.replace(old, new)


FILES = {}
# --- living fire 6b, exactly as fs_testpak.py (main.scr hooks, fxwreck -> firespread source)
m = committed("coop_mod/main.scr")
nl = nl_of(m)
a = "\tthread coop_mod/holdout.scr::holdout_init"
m = sub1(m, a + nl, a + nl + "\tthread coop_mod/wind.scr::init\t//[smokefire 6b] the map wind (coop_wind), every map" + nl
         + "\tthread coop_mod/firespread.scr::init\t//[smokefire 6b] living fire (coop_fireSpread)" + nl)
FILES["coop_mod/main.scr"] = m
w = committed("coop_mod/fxwreck.scr")
nl = nl_of(w)
w = sub1(w, "\tlevel.coop_wreckState[local.i] = 0" + nl, "\tlevel.coop_wreckState[local.i] = 0" + nl
         + "\tthread coop_mod/firespread.scr::source local.org 2\t//[smokefire 6b] a wreck may spread fire" + nl)
# --- Phase 2: the wreck burns ON the hull, not inside it (round 1d: a killed tank's coop2_wreck flames sat at the
# vehicle origin = ground level inside the hull - only the column showed). Trace down onto the wreck (entities count:
# pass flag 0) from 160 u up; with no vehicle there (tests, set pieces) the trace lands on the ground as before.
w = sub1(w, "	level.coop_wreckOrg[local.i] = local.org" + nl,
         "	level.coop_wreckOrg[local.i] = local.org" + nl
         + "	" + FX2 + nl
         + "	if( local.fx2 == 1 ){" + nl
         + "		local.tt = trace ( local.org + ( 0 0 160 ) ) ( local.org + ( 0 0 4 ) ) 0" + nl
         + "		level.coop_wreckOrg[local.i] = local.tt" + nl + "	}" + nl)
# --- Phase 2: full wrecks
w = sub1(w, '\t\t\t\t\tlocal.e = spawn "models/emitters/coop_wreck.tik"' + nl,
         "\t\t\t\t\t" + FX2 + nl + '\t\t\t\t\tif( local.fx2 == 1 ){ local.e = spawn "models/emitters/coop2_wreck.tik" }'
         '\telse{ local.e = spawn "models/emitters/coop_wreck.tik" }' + nl)
FILES["coop_mod/fxwreck.scr"] = w.rstrip() + nl + WRECK_FX2_LABEL.replace("\n", nl)

# --- Phase 2: vehicle death sites
t = committed("global/autotank.scr")
FILES["global/autotank.scr"] = swap(t, "models/emitters/explosion_tank.tik", "models/fx/coop2/vehdeath.tik", 1)
t = committed("global/autotruck.scr")
t = re.sub(r"(local\.explosion2 = spawn script_model model )models/fx/fx_truck_explosion\.tik",
           r"\1models/fx/HZMCOOKOFF", t)
t = swap(t, "models/fx/fx_truck_explosion.tik", "models/fx/coop2/vehdeath.tik", 4)
t = swap(t, "models/fx/HZMCOOKOFF", "models/fx/coop2/cookoff.tik", 4).replace("models/fx/HZMCOOKOFF", "models/fx/fx_truck_explosion.tik")
FILES["global/autotruck.scr"] = t
t = committed("coop_mod/alarmveh.scr")
FILES["coop_mod/alarmveh.scr"] = swap(t, '"models/fx/fx_tank_explosion.tik"', '"models/fx/coop2/vehdeath.tik"', 1)
t = committed("global/vehicles_thinkers.scr")
t = re.sub(r"(local\.explosion2 = spawn script_model model )models/fx/fx_truck_explosion\.tik", r"\1models/fx/HZMCOOKOFF", t)
t = sub1(t, "self thread spawn_fx models/fx/fx_truck_explosion.tik", "self thread spawn_fx models/fx/HZMCOOKOFF")   # the motorbike: no vehicle-size blast
t = swap(t, "models/fx/fx_truck_explosion.tik", "models/fx/coop2/vehdeath.tik", 1)
t = swap(t, "models/fx/HZMCOOKOFF", "models/fx/coop2/cookoff.tik", 2).replace("models/fx/HZMCOOKOFF", "models/fx/fx_truck_explosion.tik")
t = swap(t, "models/fx/fx_tank_explosion.tik", "models/fx/coop2/vehdeath.tik", 2)
t = swap(t, "models/emitters/explosion_tank.tik", "models/fx/coop2/vehdeath.tik", 2)
t = after(t, 'local.explosion1.angles = self gettagangles "engine1"', "thread coop_mod/fxwreck.scr::wreck local.explosion1.origin")
t = after(t, "if( local.fx2 == 1 ){ self thread spawn_fx models/fx/coop2/vehdeath.tik }else{ self thread spawn_fx models/fx/fx_tank_explosion.tik }",
          "thread coop_mod/fxwreck.scr::wreck self.origin", 2)
t = after(t, "if( local.fx2 == 1 ){ self thread spawn_fx models/fx/coop2/vehdeath.tik }else{ self thread spawn_fx models/emitters/explosion_tank.tik }",
          "thread coop_mod/fxwreck.scr::wreck self.origin", 2)
FILES["global/vehicles_thinkers.scr"] = t
# retail scripts (not in the mod tree): the shipped TA copy + the hook
t = retail("global/halftrack.scr")
t = swap(t, "models/fx/fx_tank_explosion.tik", "models/fx/coop2/vehdeath.tik", 1)
t = after(t, "if( local.fx2 == 1 ){ self thread spawn_fx models/fx/coop2/vehdeath.tik }else{ self thread spawn_fx models/fx/fx_tank_explosion.tik }",
          "thread coop_mod/fxwreck.scr::wreck self.origin")
FILES["global/halftrack.scr"] = t
t = retail("global/stationaryweapons.scr")
t = swap(t, "models/fx/fx_truck_explosion.tik", "models/fx/coop2/vehdeath.tik", 1)
t = after(t, "if( local.fx2 == 1 ){ self thread spawn_fx models/fx/coop2/vehdeath.tik }else{ self thread spawn_fx models/fx/fx_truck_explosion.tik }",
          "thread coop_mod/fxwreck.scr::wreck self.origin")
FILES["global/stationaryweapons.scr"] = t

# parse guard: every hook line is brace-balanced on its own, so the file's depth profile is the original's (TRAPS T1;
# docs/tools/depthscan2.py + linecheck run on the extracted copies before a test)
for rel, s in FILES.items():
    for ln in s.splitlines():
        if "[smoke&fire Phase 2" in ln or ("if( local.fx2 == 1 )" in ln and "}" in ln):
            code = re.sub(r'"[^"]*"', "", ln.split("//")[0])
            assert code.count("{") == code.count("}"), (rel, ln)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for fn in ("firespread.scr", "wind.scr"):
        z.write(os.path.join(HERE, "..", "proto", "coop_mod", fn), "coop_mod/" + fn)
    z.writestr("coop_mod/burning.scr", committed("coop_mod/burning.scr"))
    for rel, s in sorted(FILES.items()):
        z.writestr(rel, s.encode("latin-1"))
print("wrote", OUT, sorted(FILES))
