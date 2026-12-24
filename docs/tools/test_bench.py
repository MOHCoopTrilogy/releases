#!/usr/bin/env python3
"""test_bench.py - the Bench offline: static checks of every generated page + the click paths in cfgsim. HZM_MOD = mod tree."""
import io, os, re, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import cfgsim, gen_loadout as gl, gen_bench as gb, gen_bench_urc as gu
MOD = gl.MOD; bad = []; n_ok = [0]
def ck(c, *m):
    n_ok[0] += 1
    if not c: bad.append(m); print("FAIL", *m)
rd = lambda p: io.open(os.path.join(MOD, p), encoding="latin-1").read()

# ---- 1 static: every exec target exists, every printed value fits its narrowest box, every gate cvar is written somewhere
rows = gl.load(); V = gb.variants(MOD)
gu.build([1, 8, 21], 3); TXT = dict(gu.TXT)
files = [f.replace("\\", "/")[len(MOD.replace("\\", "/")) + 1:] for d in ("ui/loadout/bench", "ui/loadout/bench/u", "ui/loadout", "ui/loadout/skin", "ui/loadout/helm", "ui/loadout/glove") for f in glob.glob(os.path.join(MOD, d, "*.cfg"))]
have = set(files); alltxt = {f: rd(f) for f in files}
U = {n: rd("ui/%s.urc" % n) for n in ("coop_loadout", "coop_bench_pick", "coop_bench_looks", "coop_bench_wear", "coop_custom")}
byc = {}
for (c, f), w in TXT.items(): byc.setdefault(c, []).append((f, w))
seen, wide = set(), {}
for f, t in list(alltxt.items()) + [(k + ".urc", v) for k, v in U.items()]:
    if f.startswith("ui/loadout/") and "bench" not in t and not f.endswith(".urc") and not re.search(r"/(k|c|cand|dm|kbs|wbs|srl|sru|dpub|pubgun|nu|nl|fill|req|pg)", f): pass
    for m in re.finditer(r"exec (ui/[\w/]+\.cfg)", t):
        if m.group(1) not in have and m.group(1) not in seen and not os.path.exists(os.path.join(MOD, m.group(1))):
            seen.add(m.group(1)); ck(False, "missing exec target", m.group(1), "in", f)
    for m in re.finditer(r"set[a]? (coop_\w+) (\"[^\"\n]*\"|[^;\"\n]+)", t):
        c, v = m.group(1), m.group(2).strip().strip('"')
        if c in byc and not v.startswith(("vstr", "exec")):
            for fn, w in byc[c]:
                if v and gu.width(v, fn) * gu.T43 > w + .5: wide[(c, v)] = (round(gu.width(v, fn) * gu.T43), w, f)
print("texts wider than their box on 4:3:", len(wide))
uw = {}
for (c, v), q in wide.items(): uw.setdefault((re.sub(r"\d+", "#", c), v), q)
for k, v in sorted(uw.items()): print("   ", k, v)
blob = "\n".join(alltxt.values()) + rd("coop_mod/loadoutpick.scr") + rd("coop_mod/cosorder.scr") + "\n".join(U.values())
wr = set(re.findall(r"set[au]? (coop_\w+)", blob))
for n, t in U.items():
    for m in re.finditer(r'(enabledcvar|linkcvar|modelxformcvar|modelspincvar|modeltiltcvar) "([^"]+)"', t):
        for tok in m.group(2).split():
            c = re.sub(r"[<>=!]+\d*$", "", tok.lstrip("!"))
            if c.startswith("coop_") and c not in wr and not c.startswith(("coop_byo", "coop_loFit")) and (n, c) not in seen:
                seen.add((n, c)); ck(False, "cvar never written", c, "in", n)
    for m in re.finditer(r"vstr (coop_\w+)", t):
        if m.group(1) not in wr and (n, m.group(1)) not in seen: seen.add((n, m.group(1))); ck(False, "vstr of a cvar nobody writes", m.group(1), n)
    ck(t.count("{") == t.count("}"), "braces", n); print("%-18s %5d widgets %7d bytes" % (n, t.count("resource\n"), len(t)))

# ---- 2 the click paths
def lock(s, i, un):
    """what loadout_ui_exportUnlocks pushes for one gun"""
    s.run("seta coop_loCmt%s exec ui/loadout/%s%s.cfg ; seta coop_loSrt%s exec ui/loadout/%s%s.cfg" % (i, "eq" if un else "lkw", i, i, "sru" if un else "srl", i))


def sim(unlocked=()):
    s = cfgsim.Sim(MOD)
    s.run("exec ui/loadout/armory_defaults.cfg")
    for i in unlocked: lock(s, i, True)
    s.run("exec ui/loadout/bench/boot.cfg"); return s


g = lambda s, c: s.cv.get(c.lower(), "")
if __name__ == "__main__":
    s = sim(); print("boot steps", s.steps if hasattr(s, "steps") else "?")
    ck(g(s, "coop_bnKN1") == "Map default" and g(s, "coop_bnKV1") == "0", "empty kit", g(s, "coop_bnKN1"))
    s.run("exec ui/loadout/bench/pl1.cfg")
    print("fresh pick:", {k: g(s, k) for k in ("coop_bnCu", "coop_bnCl", "coop_loLkTxt", "coop_loWn0", "coop_loWp0", "coop_loTc0", "coop_bnNone", "coop_loTA0")}, [g(s, "coop_loK%dT1" % c) for c in range(6) if g(s, "coop_loK%dV" % c) == "1"])
    s.run("exec ui/loadout/bench/show1.cfg ; vstr coop_loRefill")
    print("locked:", [(g(s, "coop_loK%dT1" % c), g(s, "coop_loK%dT2" % c), g(s, "coop_bnKp%d" % c)) for c in range(18) if g(s, "coop_loK%dV" % c) == "1"])
    s.run("vstr coop_loK0Go"); print("locked sel:", {k: g(s, k) for k in ("coop_bnNm", "coop_bnKd", "coop_bnKe", "coop_bnRq0", "coop_bnRq1", "coop_loHeroLk", "coop_loCanEq", "coop_bnMine", "coop_loReqPg")})
    allids = sorted({w["id"] for w in rows}); s = sim(allids); s.run("exec ui/loadout/bench/pl1.cfg")
    print("full:", g(s, "coop_bnCu"), g(s, "coop_bnCl"), g(s, "coop_loLkTxt"), [g(s, "coop_loK%dT1" % c) for c in range(18) if g(s, "coop_loK%dV" % c) == "1"])
    s.run("vstr coop_loK1Go"); print("sel:", {k: g(s, k) for k in ("coop_bnNm", "coop_bnMine", "coop_loCanEq", "coop_bnKA1", "coop_loCv0", "coop_loDl0", "coop_loDl1", "coop_loKs1")})
    s.run("exec ui/loadout/bench/take.cfg"); print("took:", {k: g(s, k) for k in ("coop_bnKN1", "coop_bnKM1", "coop_bnKV1", "coop_bnKX1", "lp_w1", "coop_lo1")})
    s.run("exec ui/loadout/bench/pl1.cfg"); print("again:", {k: g(s, k) for k in ("coop_bnNm", "coop_bnMine", "coop_bnNone", "coop_bnKA1", "coop_loCanEq", "coop_loPrev")}, "carrying", [c for c in range(18) if g(s, "coop_loEqP%d" % c) == "1"], "sel", [c for c in range(18) if g(s, "coop_loKs%d" % c) == "1"])
    s.run("vstr coop_loK0Go"); print("compare:", [(g(s, "coop_loCv%d" % r), g(s, "coop_loDl%d" % r), g(s, "coop_loCpl%d" % r), g(s, "coop_loCmi%d" % r)) for r in range(5)])
    s.run("exec ui/loadout/bench/take_looks.cfg")
    for m in range(1, 5): s.run('seta coop_loMast1_%d "exec ui/loadout/lkc%d_1.cfg"' % (m, m))
    for m in (5, 6, 7) + tuple(range(40, 53)): s.run('seta coop_loMast1_%d "exec ui/loadout/lkc%d_0.cfg"' % (m, m))
    s.run('seta coop_loMast1 "exec ui/loadout/lkfs1.cfg"'); s.run('seta coop_loMvO1 "exec ui/loadout/bench/mo2.cfg"'); s.run('seta coop_bnSt1 "set coop_loNop 0"'); s.run("vstr coop_loMastApply")
    fc = lambda: [(g(s, "coop_bnQn%d" % c), g(s, "coop_bnQ%d" % c), g(s, "coop_bnQs%d" % c), g(s, "coop_bnQl%d" % c)) for c in range(6)]
    print("fin:", g(s, "coop_bnNm"), g(s, "coop_bnFn"), g(s, "coop_bnFc"), g(s, "coop_bnFcl"), g(s, "coop_bnStc"), fc())
    s.run("exec ui/loadout/bench/fpg1_0.cfg"); print("fin locked p0:", fc()); s.run("vstr coop_bnQgo0"); print("deny:", g(s, "coop_loFinNm"), g(s, "coop_bnMsg"))
    s.run("exec ui/loadout/bench/fpg0_0.cfg ; vstr coop_bnQgo2"); print("fin2:", fc(), g(s, "coop_bnKM1"), g(s, "coop_loPrev"), g(s, "lp_f1"))
    vc = lambda: [(g(s, "coop_bnVt%d" % c), g(s, "coop_bnVr%d" % c), g(s, "coop_bnVv%d" % c), g(s, "coop_bnVl%d" % c), g(s, "coop_bnVsel%d" % c)) for c in range(6) if g(s, "coop_bnVv%d" % c) != "0"]
    print("ver:", vc(), g(s, "coop_bnVn"), g(s, "coop_bnVnF"), g(s, "coop_bnVnE"))
    s.run("vstr coop_bnVgo2"); print("ver2:", vc(), g(s, "coop_bnKM1"), g(s, "lp_f1"))
    s.run("exec ui/loadout/bench/wear.cfg")
    ur = lambda: (g(s, "coop_bnUct"), g(s, "coop_bnUpt"), g(s, "coop_bnUhp"), g(s, "coop_bnUhn"), [(g(s, "coop_bnUn%d" % k), g(s, "coop_bnUq%d" % k), g(s, "coop_bnUL%d" % k), g(s, "coop_bnUs%d" % k)) for k in range(8) if g(s, "coop_bnUv%d" % k) == "1"])
    print("uni:", ur(), g(s, "coop_loChar")); a = ur()
    s.run("exec ui/loadout/bench/ushow1.cfg"); b = ur(); print("uni locked:", b); s.run("vstr coop_bnUgn"); c = ur(); print("p2", c); s.run("vstr coop_bnUgn"); s.run("vstr coop_bnUgp"); ck(ur() == c, "back = page 2", ur()); s.run("vstr coop_bnUgp"); ck(ur() == b, "back = page 1", ur())
    seen = []; 
    for k in range(40):
        seen += [x[0] for x in ur()[4]]
        if ur()[3] != "1": break
        s.run("vstr coop_bnUgn")
    print("locked walk", len(seen), ur()[0])
    s.run("vstr coop_bnUg0 ; vstr coop_bnUgo ; exec ui/loadout/bench/umark.cfg"); print("locked click", {k: g(s, k) for k in ("coop_loCosLk", "coop_bnUhow0", "coop_bnUhow1", "coop_loChar")})
    s.run("exec ui/loadout/bench/weardone.cfg"); ck(g(s, "coop_loDnShow") == "1", "gate"); print("gate", g(s, "coop_loDnM2"), "|", g(s, "coop_loDnM3"))
    s.run("exec ui/loadout/bench/wearesc.cfg"); print("esc", g(s, "coop_loChar"), g(s, "coop_loDnShow"), g(s, "coop_loCosLk"))
    s.run("exec ui/loadout/done.cfg"); ck(g(s, "coop_loDnShow") == "0", "done ok after esc")
    for t, nm in ((1, "helm"), (2, "glove")): s.run("exec ui/loadout/bench/wt%d.cfg" % t); print(nm, ur(), g(s, "coop_loHelm"), g(s, "coop_loGlove"))
    s.run("vstr coop_bnUg0 ; vstr coop_bnUgo ; exec ui/loadout/bench/umark.cfg"); print(ur())
    s.run("exec ui/loadout/bench/default.cfg"); print("default", [g(s, "coop_bnKN%d" % n) for n in (1, 2, 3, 4)], [g(s, "coop_bnKV%d" % n) for n in (1, 2, 3, 4)])
    print("cvars in the sim:", len(s.cv), "of them coop_bn:", sum(k.startswith("coop_bn") for k in s.cv))
    print("%d checks, %d failed" % (n_ok[0], len(bad))); sys.exit(bool(bad))
