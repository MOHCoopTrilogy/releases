"""fire_inventory_full.py - the COMPLETE fire inventory for the game-wide replica roll-out (PLAN 6c, round 45+).

    python fire_inventory_full.py            -> ../eafire/fire_inventory_full.json + a summary on stdout

Sources swept (read only):
  1. every fire-bearing emitter tik in the retail + installed mod paks (the stock list of fire_inventory.py) plus the
     mod's tracked fx sources (docs/tools/assets/fx/pak*, the coop_fx pak's layers)
  2. map-placed fires: every BSP entity lump in every pak ("model" "<...fire...>.tik")
  3. the mod's scripts / tiks that spawn or cache a fire tik (hzm-mohaa-coop-mod/**/*.scr, *.tik)
  4. the converters: EA 1_11's decoded fire packages (eafire/ea_1_11_fire_decoded.json) and Frontline's particle
     templates whose name says fire / flame (docs/tools/frontline/flpfx.py reads them on the player's PC only - here
     we list the CONVERTER CODE PATHS, nothing from a disc)
Each tik gets a status: replica (pak_fire generates it), replica_stock (gen_eafire_tiks.stock_fires overrides it),
excluded (why), or todo.
"""
import collections
import glob
import json
import os
import re
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
GOG = r"G:/GOG/Medal of Honor - Allied Assault War Chest"
FX = os.path.join(ROOT, "docs", "tools", "assets", "fx")
FIRE_NAME = re.compile(r"fire|flame|burn|inferno|blaze|campfire|torch|brazier", re.I)
FLAME_SPR = re.compile(r"\bmodel\s+(cfx_flame|cfx_fin_flame\w*|cfx_fire_fb|cfx_fire_tk|campfire_0\d|senn_fire1|sharpflame|"
                       r"fire_ring2?|grenadefire|c47skytrain_fiery|cfxe_\w+)\.spr", re.I)
# not sustained fire: explosions / blasts (the Phase 2 explosions agent's afterburn), lights, candles, sparks
EXCLUDE = [(re.compile(r"exp|blast|mortar|gren|bazooka|explos|exploder|tankcrashwall|sideplume|stuka|hallfire|"
                       r"fireball_matrix|dudimpact|treeexplode|flak"), "explosion / blast (Phase 2 explosions agent)"),
           (re.compile(r"candle|lantern|torch|welding|blowtorch"), "small light flame, not a fire (kept stock)"),
           (re.compile(r"fireflies|firefly"), "not fire"),
           (re.compile(r"smoke"), "smoke only (pak_fire smoke_tiks where listed)"),
           (re.compile(r"electrical_fire|firetrail"), "sparks / trail, no flame sprite"),
           (re.compile(r"_burnt|burnt-"), "burnt prop, no fire")]
# reviewed one by one in round 45 (the rest of the sweep's hits)
NOTES = {
    "models/coop_build/light_fire.tik": "build-mode light, no flame sprite",
    "models/coop_build/light_fire_bright.tik": "build-mode light, no flame sprite",
    "models/emitters/coop2_wreck.tik": "Phase 2 explosions agent's layer (pak_p2): hand-off - adopt gen_eafire_tiks.fire_big()",
    "models/emitters/coop_burn_smoulder.tik": "burning.scr smoulder: embers + smoke, no flame layer",
    "models/emitters/coop_wreck_pops.tik": "fireball pops on a wreck: one-shot bursts (Phase 2 afterburn)",
    "models/emitters/rocketgood.tik": "rocket trail",
    "models/fx/c47_collision_fire.tik": "C-47 crash: one-shot originspawn bursts (explosion)",
    "models/fx/c47_collision_firespare.tik": "C-47 crash: one-shot originspawn bursts (explosion)",
    "models/fx/shelldamage_tank.tik": "shell-hit damage burst (explosion)",
    "models/miscobj/sc_p_campfire.tik": "build-mode catalog name, in no pak",
    "models/static/fire.tik": "the retail fire mesh as a static: placed by no map and no script",
    "models/vehicles/cg4aglider_bombed_fire_wing.tik": "glider wing wreck mesh, no flame emitter (its fire is the _fire tik)",
}


def stock_tiks():
    out = collections.defaultdict(list)
    paks = sorted(glob.glob(GOG + "/main/*.pk3")) + sorted(glob.glob(GOG + "/mainta/*.pk3")) + sorted(glob.glob(GOG + "/maintt/*.pk3"))
    for p in paks:
        try:
            z = zipfile.ZipFile(p)
        except Exception:
            continue
        for n in z.namelist():
            nl = n.lower()
            if not nl.endswith(".tik"):
                continue
            base = os.path.basename(nl)
            if not (FIRE_NAME.search(base) or "emitter" in nl or "/fx/" in nl):
                continue
            t = z.read(n).decode("latin-1")
            if FLAME_SPR.search(t) or (FIRE_NAME.search(base) and ("emitter" in t.lower() or "skelmodel fire.skd" in t.lower())):
                out[nl].append(os.path.relpath(p, GOG).replace("\\", "/"))
    for d in glob.glob(os.path.join(FX, "pak*")):
        for f in glob.glob(os.path.join(d, "models", "**", "*.tik"), recursive=True):
            t = open(f, encoding="utf-8", errors="replace").read()
            if FLAME_SPR.search(t):
                out[os.path.relpath(f, d).replace("\\", "/").lower()].append("assets/fx/" + os.path.basename(d))
    return out


def bsp_fires():
    hits = collections.defaultdict(set)
    for p in sorted(glob.glob(GOG + "/main*/*.pk3")):
        try:
            z = zipfile.ZipFile(p)
        except Exception:
            continue
        for n in z.namelist():
            if n.lower().endswith(".bsp"):
                d = z.read(n)
                for m in re.finditer(rb'"model"\s+"([^"]+\.tik)"', d):
                    t = m.group(1).decode("latin-1").lower().replace("//", "/")
                    if FIRE_NAME.search(os.path.basename(t)):
                        hits["models/" + t].add(os.path.basename(n)[:-4])
    return hits


def script_users():
    hits = collections.defaultdict(set)
    mod = os.path.join(ROOT, "hzm-mohaa-coop-mod")
    rx = re.compile(r"(models/)?((?:emitters|fx|animate|miscobj|vehicles)/[\w\-]*(?:fire|flame|inferno|burn)[\w\-]*\.tik)", re.I)
    for f in glob.glob(os.path.join(mod, "**", "*.scr"), recursive=True) + glob.glob(os.path.join(mod, "**", "*.tik"), recursive=True):
        try:
            t = open(f, encoding="latin-1").read()
        except Exception:
            continue
        for m in rx.finditer(t):
            hits["models/" + m.group(2).lower()].add(os.path.relpath(f, mod).replace("\\", "/"))
    return hits


def pak_fire_files():
    d = os.path.join(FX, "pak_fire")
    return {os.path.relpath(f, d).replace("\\", "/").lower() for f in glob.glob(os.path.join(d, "models", "**", "*.tik"), recursive=True)}


def main():
    tiks, bsp, scr, pf = stock_tiks(), bsp_fires(), script_users(), pak_fire_files()
    allk = sorted(set(tiks) | set(bsp) | set(scr))
    rows = {}
    for k in allk:
        st = "todo"
        why = ""
        if k in pf:
            st = "replica"
        elif k in NOTES:
            st, why = "excluded", NOTES[k]
        else:
            for rx, w in EXCLUDE:
                if rx.search(os.path.basename(k)):
                    st, why = "excluded", w
                    break
        rows[k] = dict(status=st, why=why, paks=tiks.get(k, []), maps=sorted(bsp.get(k, [])), scripts=sorted(scr.get(k, []))[:12],
                       n_scripts=len(scr.get(k, [])))
    dec = json.load(open(os.path.join(HERE, "..", "eafire", "ea_1_11_fire_decoded.json")))
    conv = {"ea_1_11_packages": sorted(dec), "ea_path": "docs/tools/ea/eafx.py (FIRE_MASK_TEX: flame sheet + glow get "
            "qer_hzmFireMask; fire_look compensation for rus1_rooffire; the disc's own flame pixels stay - the replica "
            "never replaces disc art in the player's pak)",
            "frontline_path": "docs/tools/frontline/flpfx.py (disc sprites + decoded numbers per system; additive "
            "fire templates such as ExpSmDirt_Fire1 - mask keyword status in the json 'frontline_mask')"}
    out = dict(rows=rows, converters=conv,
               counts=collections.Counter(r["status"] for r in rows.values()))
    json.dump(out, open(os.path.join(HERE, "..", "eafire", "fire_inventory_full.json"), "w"), indent=1)
    for k, r in rows.items():
        if r["status"] != "excluded":
            print("%-9s %-55s maps %-3d scripts %-3d %s" % (r["status"], k, len(r["maps"]), r["n_scripts"], ",".join(r["paks"])[:60]))
    print(dict(out["counts"]))


if __name__ == "__main__":
    main()
