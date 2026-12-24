#!/usr/bin/env python3
"""test_armory_sim.py - offline proof of the Armory cfg chains (sorting, equipped/selected marks, compare join, progress join).

Builds the generated cfgs in memory, writes them (plus the real mod tree) to a scratch overlay, and runs them through cfgsim.Sim.
    python docs/tools/test_armory_sim.py            # exit 1 on the first failed expectation
"""
import io
import os
import random
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cfgsim
import gen_armory as ga
import gen_loadout as gl
import gen_weapon_stats as gws

FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + str(detail) if (detail and not ok) else ""))
    if not ok:
        FAILS.append(name)


def layout(sim):
    """{card position: gun id} of the visible cards"""
    out = {}
    for c in range(ga.NC):
        if sim.get("coop_loK%dV" % c) == "1":
            out[c] = sim.get("coop_loK%dGo" % c).replace("exec ui/loadout/t", "").replace(".cfg", "")
    return out


def main():
    rows = gl.load()
    files, _clipped = gl.render_all(rows)          # ui/loadout pages by name, everything else (ui/loadout/bench/, the screens) by its path
    out = gl.EXTRA
    tmp = tempfile.mkdtemp(prefix="armsim_")
    try:
        for rel, text in out.items():
            p = os.path.join(tmp, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            io.open(p, "w", encoding="latin-1", newline="").write(text)
        import gen_bench as gb
        for name, text in files.items():           # the generated gun pages too (t<id>, p<id>, eq/lkw ...)
            p = os.path.join(tmp, "ui", "loadout", name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            io.open(p, "w", encoding="latin-1", newline="").write(text)
        tabs = ga.tabs_of(rows)
        stats = gws.load()
        rnd = random.Random(7)
        for trial in range(6):
            unl = set(w["id"] for t in tabs.values() for w in t if rnd.random() < (0.15 + 0.15 * trial))
            if trial == 0:
                unl = {"01", "24", "48", "64"}
            sim = cfgsim.Sim(tmp)
            sim.exec("ui/loadout/armory_defaults.cfg")
            for t in tabs.values():
                for w in t:
                    sim.run('set coop_loSrt%s "exec ui/loadout/%s%s.cfg"' % (w["id"], "sru" if w["id"] in unl else "srl", w["id"]))
            for t in range(6):
                ids = [w["id"] for w in tabs[t]]
                un = [i for i in ids if i in unl]
                lk = [i for i in ids if i not in unl]
                for view, mine in ((0, un), (1, lk)):       # [bench] what you own / what is still to earn
                    sim.exec("ui/loadout/bench/show%d.cfg" % view)
                    sim.exec("ui/loadout/fill%d.cfg" % t)
                    lay = layout(sim)
                    want = {c: g for c, g in enumerate(mine)}
                    nm = "trial %d tab %d view %d " % (trial, t, view)
                    check(nm + "layout (tab order)", lay == want, (lay, want))
                    locks = {c: sim.get("coop_loK%dL" % c) for c in lay}
                    check(nm + "lock flags", all(locks[c] == ("0" if lay[c] in unl else "1") for c in lay), locks)
                    check(nm + "counts", sim.get("coop_bnCu") == "%d" % len(un) and sim.get("coop_bnCl") == "%d" % len(lk) and sim.get("coop_loLkTxt") == ga.more_text(t, len(lk)),
                          (sim.get("coop_bnCu"), sim.get("coop_bnCl"), sim.get("coop_loLkTxt")))
                    # "Next:" = the first locked gun, in tab order
                    shown = sim.get("coop_loWv0") == "1"
                    check(nm + "next gun", shown == bool(lk) and (not shown or sim.get("coop_loWn0") == "Next: " + gb.guns()[lk[0]]["name"]), sim.get("coop_loWn0"))
        # equipped / selected marks follow the card position
        sim = cfgsim.Sim(tmp)
        sim.exec("ui/loadout/armory_defaults.cfg")
        for t in tabs.values():
            for w in t:
                sim.run('set coop_loSrt%s "exec ui/loadout/%s%s.cfg"' % (w["id"], "sru" if w["id"] in {"01", "02", "24"} else "srl", w["id"]))
        sim.exec("ui/loadout/bench/show0.cfg")
        sim.exec("ui/loadout/fill0.cfg")
        pos = [c for c, g in layout(sim).items() if g == "02"][0]
        sim.run("vstr coop_loEqOn02")
        check("equipped mark lands on the card of gun 02 (pos %d)" % pos, sim.get("coop_loEqP%d" % pos) == "1")
        sim.run("vstr coop_loSlOn02")
        check("selected mark lands on the card of gun 02", sim.get("coop_loKs%d" % pos) == "1")
        # compare join: equipped 01 (garand) vs candidate 03 (kar98k)
        sim.exec("ui/loadout/pubgun01.cfg")
        sim.exec("ui/loadout/cand03.cfg")
        s1, s3 = stats["01"], stats["03"]
        check("raw texts", sim.get("coop_loCv0") == "110" and sim.get("coop_loEv0") == "50", (sim.get("coop_loCv0"), sim.get("coop_loEv0")))
        check("damage: candidate level %s vs equipped %s -> green + mark" % (s3["dmgL"], s1["dmgL"]),
              sim.get("coop_loCpl0") == "1" and sim.get("coop_loCmi0") == "0" and sim.get("coop_loCbg0_%s" % s3["dmgL"]) == "1")
        check("rate: candidate below equipped -> red -", sim.get("coop_loCmi1") == "1" and sim.get("coop_loCpl1") == "0")
        check("equipped bar level", sim.get("coop_loEb0_%s" % s1["dmgL"]) == "1" and sim.get("coop_loEb0_%d" % (int(s1["dmgL"]) + 1)) == "0")
        # n/a: the Welrod (63) has no reload time (gun 04 got its real one from the _start clip)
        sim.exec("ui/loadout/cand63.cfg")
        check("n/a reload shows n/a, no bar, no mark", sim.get("coop_loCv4") == "n/a" and sim.get("coop_loCpl4") == "0"
              and sim.get("coop_loCmi4") == "0" and sim.get("coop_loCeq4") == "0"
              and all(sim.get("coop_loCb%s4_%d" % (c, i)) == "0" for c in "ngr" for i in range(1, 11)))
        # progress join on a locked card
        sim.exec("ui/loadout/bench/show1.cfg")
        sim.exec("ui/loadout/fill0.cfg")
        lpos = [c for c, g in layout(sim).items() if g == "05"][0]
        sim.run('set coop_loPgA05 "vstr coop_loPgX7"')
        sim.exec("ui/loadout/pll_05_%d.cfg" % lpos)
        check("locked card progress level 7 lights step 7 only", sim.get("coop_loKb%d_7" % lpos) == "1" and sim.get("coop_loKb%d_6" % lpos) == "0")
        # numeric deltas: kar98k (dmg 110, 55 rpm) against the garand (dmg 50, 333 rpm)
        sim.exec("ui/loadout/pubgun01.cfg")
        sim.exec("ui/loadout/cand03.cfg")
        d_dmg, d_rpm = sim.get("coop_loDl0"), sim.get("coop_loDl1")
        check("delta text kar98k vs garand (dmg %s, rate %s)" % (d_dmg, d_rpm),
              d_dmg == "%+g better" % (float(stats["03"]["dmg"]) - float(stats["01"]["dmg"])) and d_rpm == "%+g worse" % (float(stats["03"]["rpm"]) - float(stats["01"]["rpm"])))
        sim.exec("ui/loadout/cand63.cfg")
        check("delta of an n/a stat is blank", sim.get("coop_loDl4") == "")
        sim.exec("ui/loadout/cand01.cfg")
        check("delta against itself is \"same\"", all(sim.get("coop_loDl%d" % r) in ("same", "") for r in range(5)))
        # slot tile name
        sim.exec("ui/loadout/nsn1_05.cfg")
        check("slot tile name", sim.get("coop_loNs1") != "")
        bad = [l for l in sim.log if l.startswith("exec: missing")]
        check("no missing cfg files", not bad, bad[:5])
        print("generated files:", len(out))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("FAILED %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
