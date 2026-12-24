#!/usr/bin/env python3
"""gen_bench.py - "the Bench" (v1.10.114): the co-op Armory as four plain screens on a felt table.

    ui/coop_loadout.urc      Your kit           (the old name is kept: every entry point pushes it)
    ui/coop_bench_pick.urc   Pick your ... gun
    ui/coop_bench_looks.urc  Versions / Finish  (Engraving = ui/coop_custom.urc, engrave/gen_custom_urc.py)
    ui/coop_bench_wear.urc   Uniform / Helmet / Gloves

Called from gen_loadout.render_all (so ONE `gen_loadout.py check` covers it): `build(rows, out, extra, mod)` adds the ui/loadout/bench/ cfgs and
the screens to `extra` and appends to pages that already exist in `out`. Everything the server reads or pushes keeps its name
and format (docs/proposals/armory_pitch_2026-12-23/INVENTORY.md); all new cvars start with coop_bn.

CFG LANGUAGE (cfgsim.py): no branch, no count, no copy, no concatenation. A cvar can only hold a COMMAND, so every "copy" below is a
pointer: the page of a thing sets `set coop_bnX "exec ..."` and the reader runs `vstr coop_bnX`.

    kit        k<id>_<n>.cfg puts gun <id> on the bench at place <n> (archived coop_bnK?<n>, so F7 shows the kit without any refresh);
               kc<n>.cfg empties place <n>; kit.cfg rebuilds all four from the slot archives (coop_loInspectS<n> / coop_loFinPrevS<n>)
    picker     pl<n>.cfg opens it for place <n>; the card chain is gen_armory.py's, coop_bnPg = page of 6, show0 / show1 = owned / locked
    looks      always the gun CARRIED in the place (padlock verdicts are pushed per slot). ff<id>.cfg walks the gun's finishes through
               coop_bnFk<f> (set by lkc<f>_<0|1>.cfg), v<id>_<p>.cfg = versions page p
    wear       the pages of the uniform ring are walked in the server's order (unlocked first) to fill 8 list rows
"""
import io
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
B = "ui/loadout/bench/"
NOP = "set coop_loNop 0"
KIND_N = ["rifle", "sniper rifle", "submachine gun", "heavy gun", "pistol", "grenade"]          # "3 more rifles to earn"
KIND_P = ["rifles", "sniper rifles", "submachine guns", "heavy guns", "pistols", "grenades"]
TAB_P = ["Rifles", "Snipers", "SMGs", "Heavy", "Pistols", "Grenades"]
# the names in the last brackets of the model table are the people who made the model: "by East", not "Gewehr 98 (Bolt) (East)"
AUTHORS = dict.fromkeys(("Stlkid", "Guanshire", "ACME313", "East", "Schutze", "Leon", "DirtyHarry", "Hobbs", "SOARES93", "DarkAngel", "Hobbs & Recoil", "Dr.Deleto",
                         "Static", "Flakrider"), "")
AUTHORS["MOH:PA"] = "from Pacific Assault"
CLASSES = ("rifle", "sniper", "smg", "heavy")
PLACE_TABS = {1: (0, 1, 2, 3), 2: (0, 1, 2, 3), 3: (4,), 4: (5,)}
FIN_NAME = {0: "Standard", 1: "Gold", 2: "Chrome", 3: "Blued", 4: "Bloody", 5: "Woodland", 6: "Winter", 7: "Desert", 40: "Whitewash",
            41: "Afrika Korps", 42: "Kriegsmarine", 43: "Airborne", 44: "Splinter", 45: "Pea dot", 46: "Telo", 47: "Amoeba",
            48: "101st Airborne", 49: "Battle-worn", 50: "Trench art", 51: "Parade", 52: "Captured"}
FIN_KEY = {1: "gold", 2: "chrome", 3: "blued", 4: "bloody", 5: "camo_woodland", 6: "camo_winter", 7: "camo_desert"}
FINS = [0] + list(range(1, 8)) + list(range(40, 53))
DISC_NAME = {60: "Frontline", 70: "European Assault", 71: "European Assault, M9"}
FPAGES = 4                       # 21 finishes, 6 a page
UROWS = 8                        # rows of the uniform list
LROWS = 6                        # rows of the "still to earn" list (name + two lines)

# model boxes, menu units (w, h).  Every gun is framed for ITS box by fit() from the measured 46x25 card renders.
BOX_CARD = (176, 41)
BOX_NADE = (92, 54)           # a grenade is short: it stands beside its name instead of above it
BOX_PAPER = (176, 44)
BOX_LOOKS = (600, 132)
BOX_HELM = (76, 72)          # the helmet by itself on the Uniform screen
BOX_PAPER4 = (168, 120)          # a grenade has nothing to compare: its picture takes the room of the bars
BOX_CELL = (180, 38)
BOX_KIT = {1: (400, 80), 2: (244, 84), 3: (150, 88), 4: (78, 72)}
KIT_FILL = {1: (0.98, 0.94), 2: (0.98, 0.96), 3: (0.96, 0.94), 4: (0.96, 0.96)}


# ------------------------------------------------------------------ tables
def guns():
    g = {}
    for l in io.open(os.path.join(HERE, "bench_guns.tsv"), encoding="utf-8"):
        if l.startswith("#") or l.startswith("id\t") or not l.strip():
            continue
        a = l.rstrip("\r\n").split("\t")
        g[a[0]] = {"name": a[1], "kind": a[2], "fam": a[3].split() if len(a) > 3 and a[3] else []}
    return g


def fits():
    """bench_fit.tsv (measured in game, one row per model): key, tik, "ox oy oz scale pitch yaw roll", the share (width, height) of a box of
    aspect REF_ASPECT the model fills at that scale. key = <gun> | <gun>:<k> model variant | <gun>:<fid> disc version"""
    f = {}
    for l in io.open(os.path.join(HERE, "bench_fit.tsv"), encoding="utf-8"):
        if l.startswith("#") or l.startswith("key\t") or not l.strip():
            continue
        a = l.rstrip("\r\n").split("\t")
        f[a[0]] = [float(v) for v in a[2].split()] + [float(a[3]), float(a[4])]
    return f


REF_ASPECT = (600 / 640.0 * 16) / (326 / 480.0 * 9)       # the measuring box, pixels on a 16:9 screen
_FIT = {}


def fit(key, box, fill=(0.94, 0.90)):
    """model transform "ox oy oz scale pitch yaw roll" that fills `fill` (share of width, share of height) of a box"""
    if not _FIT:
        _FIT.update(fits())
    ox, oy, oz, sc, p, y, r, w0, h0 = _FIT[key]
    aspect = (box[0] / 640.0 * 16) / (box[1] / 480.0 * 9)
    # the 4th number is the camera distance (cl_uistd.cpp: size * scale * 0.5 / 0.268): twice as far = half as big
    s = sc * max(w0 / fill[0], h0 * aspect / REF_ASPECT / fill[1])
    return " ".join("%g" % round(v, 3) for v in (ox, oy, oz, s, p, y, r))


def nice(s):
    """MODEL NAME (AUTHOR) of the variant table in reading case; words with a digit and known short forms keep their form"""
    keep = {"BAR", "STG", "SVT-40", "MP", "KS", "SS", "SMLE", "II", "VI", "MOH:PA", "DR.DELETO", "MK", "EIC", "AUSF", "D", "C96", "PPK"}
    fix = {"STG": "StG", "DR.DELETO": "Dr.Deleto", "MK": "Mk", "EIC": "EIC", "AUSF": "Ausf", "GARAND": "Garand", "98K": "98k", "DARKANGEL": "DarkAngel",
           "DIRTYHARRY": "DirtyHarry", "RECOIL": "Recoil", "DELISLE": "De Lisle"}
    out = []
    for w in s.split():
        m = re.match(r"^(\W*)(.*?)(\W*)$", w)
        a, c, z = m.groups()
        if c in fix:
            c = fix[c]
        elif c in keep or re.search(r"\d", c):
            pass
        else:
            c = c.capitalize()
        out.append(a + c + z)
    return " ".join(out)


def plain_req(req):
    """the gun's unlock line in plain words, from the derived hover text ("UNLOCK: 100 kills w/ Kar98k")"""
    t = req.replace("UNLOCK:", "").strip()
    m = re.match(r"Rank: (.+)$", t)
    if m:
        return "Reach the rank of " + m.group(1)
    if t.startswith("your own"):
        return "Needs " + t
    t = t.replace(" w/ ", " with the ")
    t = t.replace("with the .30 Cal", "with the .30 cal").replace("Kar98 Sniper", "scoped Kar98k").replace("Mosin Sniper", "scoped Mosin")
    t = t.replace(" Bar", " BAR").replace(" Shotgun", " shotgun").replace("the L42A1", "the Enfield L42A1").replace("Colt .45", "Colt")
    return t[:1].upper() + t[1:]


def short_req(req):
    """the same for a card (one line)"""
    t = plain_req(req).replace("Reach the rank of ", "Rank of ").replace("Needs your own ", "Needs your ")
    return t.replace(" infantry", " soldiers") if "Wehrmacht" in t else t


# ------------------------------------------------------------------ variant table (loadoutskins.scr / mvchal_gen.scr / mvp pages)
def variants(mod):
    """{gun id: [(k, fid, tik, name, need text, hero xfm)]}, k = 1.. in chain order"""
    sk = io.open(os.path.join(mod, "coop_mod", "loadoutskins.scr"), encoding="latin-1").read()
    ch = io.open(os.path.join(mod, "coop_mod", "mvchal_gen.scr"), encoding="latin-1").read()
    both = sk + "\n" + ch
    tile = dict(re.findall(r'coop_skinMvTile\["([^"]+)"\]\s*=\s*"([^"]+)"', both))
    name = {(g, int(f)): n for g, f, n in re.findall(r'coop_skinMvName\["([^"]+)"\]\[(\d+)\]\s*=\s*"([^"]+)"', both)}
    kk = {(g, int(f)): int(k) for g, f, k in re.findall(r'coop_skinMvK\["([^"]+)"\]\[(\d+)\]\s*=\s*(\d+)', both)}
    tok = {(g, int(f)): t for g, f, t in re.findall(r'coop_skinMvTok\["([^"]+)"\]\[(\d+)\]\s*=\s*"([^"]+)"', both)}
    cid = {(g, int(f)): c for g, f, c in re.findall(r'coop_skinMvChal\["([^"]+)"\]\[(\d+)\]\s*=\s*"([^"]+)"', both)}
    need = {c: int(n) for c, n in re.findall(r'chal_def "([^"]+)" "[^"]*" "[^"]*" "[^"]*" "[^"]*" (\d+)', ch)}
    out = {}
    for (g, f), n in sorted(name.items()):
        if g not in tile:
            continue
        k = kk.get((g, f), f - 7)
        out.setdefault(tile[g], []).append([k, f, n, need.get(cid.get((g, f))), tok.get((g, f))])
    for gid, L in out.items():
        L.sort()
        assert [x[0] for x in L] == list(range(1, len(L) + 1)), (gid, L)
        # the server pushes HOW MANY of a gun's variants are open (coop_loMvO<n>): only right while a later one is never open before an earlier one
        nd = [x[3] for x in L]
        assert len(L) == 1 or (None not in nd and nd == sorted(nd) and not any(x[4] for x in L)), ("variant order", gid, L)
        for x in L:
            p = os.path.join(mod, "ui", "loadout", "mvp%s_%d_s1.cfg" % (gid, x[0]))
            t = io.open(p, encoding="latin-1").read()
            x.append(re.search(r'set coop_loPrev "([^"]+)"', t).group(1))
            x.append(re.search(r'set coop_loXfmHero "([^"]+)"', t).group(1))
    return out


# ------------------------------------------------------------------ appended blocks in pages this generator does not own
MARK = "// bench (gen_bench.py)"


def patched(text, tail=(), head=()):
    """text + a marked block at the end (and one at the start); idempotent"""
    t = text.replace("\r\n", "\n")
    t = re.sub(re.escape(MARK) + r" begin\n.*?" + re.escape(MARK) + r" end\n", "", t, flags=re.S)
    if not t.endswith("\n"):
        t += "\n"
    blk = lambda L: MARK + " begin\n" + "\n".join(L) + "\n" + MARK + " end\n"
    return (blk(head) if head else "") + t + (blk(tail) if tail else "")


def cos_texts(mod):
    """{(kind, NN): (name, how to earn it | "")} - the full condition from the tables that grant the unlock (gen_cos_reqs.py's sources)"""
    rd = lambda f: io.open(os.path.join(mod, "coop_mod", f), encoding="latin-1").read()
    chal = {}
    for m in re.finditer(r'chal_def\s+"[^"]+"\s+"[^"]+"\s+"([^"]*)"\s+"([^"]*)"\s+"[^"]*"\s+\S+\s+"([^"]*)"', rd("challenges.scr")):
        if m.group(3).lower().startswith(("models/", "glv_")):
            chal[m.group(3).strip().lower()] = re.sub(r" to unlock .*$", "", m.group(2))
    xp = rd("xp.scr")
    rn = dict(re.findall(r'coop_xp_rankName\[(\d+)\]\s*=\s*"([^"]+)"', xp))
    rank = {}
    for r, a in re.findall(r'coop_xp_rankUnlock\[(\d+)\]\[.*\]\s*=\s*"([^"]+)"', xp):
        rank.setdefault(a.strip().lower(), rn.get(r, "rank " + r))
    gtok = dict(re.findall(r'coop_gloveTok\[(\d+)\]\s*=\s*"([^"]+)"', rd("gloves.scr")))
    out = {}
    for kind, d, l, cv in (("skin", "skin", "s", "coop_loChar"), ("helm", "helm", "h", "coop_loHelm"), ("glove", "glove", "g", None)):
        base = os.path.join(mod, "ui", "loadout", d)
        for f in sorted(os.listdir(base)):
            m = re.match(l + r"(\d+)\.cfg$", f)
            if not m:
                continue
            t = io.open(os.path.join(base, f), encoding="latin-1").read()
            nm = re.search(r'set coop_lo(?:CharNm|HelmNm|GloveNm) "([^"]*)"', t).group(1)
            gated = re.search(r"(?m)^set coop_loCosLk 1", t) is not None
            how = ""
            if gated:
                rk = ch = None
                if cv:
                    tik = re.sub(r"_(nohat|fps)\.tik$", ".tik", re.search(r'set %s\s+"([^"]*)"' % cv, t).group(1).strip().lower())
                    ch, rk = chal.get(tik), rank.get(tik)
                else:                       # gloves: the page named the rank by its number and cut the challenge up ("to the unlock Wool Mittens")
                    tik = gtok.get(str(int(m.group(1))), "")
                    ch, rk = chal.get(tik), rank.get(tik)
                m3 = re.search(r"coop_loDnM3 ([^\"\n]*)\"", t)
                if ch and rk:
                    how = "Rank of %s, or: %s" % (rk, ch)
                elif ch or rk:
                    how = ch or ("Reach the rank of " + rk)
                elif m3:
                    how = m3.group(1).strip()
            how = how.replace(" (Elite)", "")
            out[(kind, m.group(1))] = (nm, how.replace('"', "'").replace(";", ","), t, gated, (ch or (how if kind == "glove" else None)) if gated else None)
    seen = {}                                                  # different pieces with one name get a number: "Ranger", "Ranger 2" ...
    for k in sorted(out):
        q = (k[0], out[k][0])
        seen[q] = seen.get(q, 0) + 1
        if seen[q] > 1:
            out[k] = ("%s %d" % (out[k][0], seen[q]),) + out[k][1:]
    return out


def wrap(s, w, maxl=2):
    """break into lines that fit w menu units on a 4:3 screen too"""
    import gen_bench_urc as gu
    L, cur = [], ""
    for wd in s.split():
        if cur and not gu.fits(cur + " " + wd, w):
            L.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    L.append(cur)
    assert len(L) <= maxl, ("too long", s, L)
    return L + [""] * (maxl - len(L))


# ------------------------------------------------------------------ build
def build(rows, out, extra, mod):
    import gen_finish_ui as gfu
    import gen_loadout as gl
    G = guns()
    ids = []
    byid = {}
    for w in rows:
        if w["id"] not in byid:
            ids.append(w["id"])
            byid[w["id"]] = w
    assert set(ids) == set(G), "bench_guns.tsv and loadout_weapons.tsv differ: %s" % sorted(set(ids) ^ set(G))
    V = variants(mod)
    fin_rungs = finish_rungs(mod)

    def put(name, L):
        assert B + name not in extra, name
        extra[B + name] = "// GENERATED by docs/tools/gen_bench.py\n" + "\n".join(L) + "\n"

    def old(name):
        """the current text of a ui/loadout page: this build's, else the file on disk"""
        return out[name] if name in out else io.open(os.path.join(mod, "ui", "loadout", name), encoding="latin-1", newline="").read()

    def app(name, tail=(), head=()):
        out[name] = patched(old(name), tail, head)

    kd2 = lambda g: wrap(g["kind"], 168)
    req_of = lambda i: (re.search(r'coop_loReq "([^"]*)"', out.get("req%s.cfg" % i, "")) or [0, ""])[1]
    slots_of = lambda i: [int(s) for s in byid[i]["slots"]]
    give = lambda w: (w["give"] or w["tik"]).lower()
    paper = lambda key: fit(key, BOX_PAPER4 if byid[key.split(":")[0]]["tab"] == "5" else BOX_PAPER)

    dv0 = lambda i: gl.disc_variants().get(give(byid[i]), {})
    assert not [i for i in ids if byid[i]["tab"] == "5" and (V.get(i) or any("finp%s_%d.cfg" % (i, f) in out for f in FINS[1:]))], "a grenade has looks now"
    # ================================================================ the kit
    for n in (1, 2, 3, 4):
        put("kc%d.cfg" % n, ["seta coop_bnKM%d \"\"" % n, "seta coop_bnKV%d 0" % n, "seta coop_bnKN%d \"Map default\"" % n,
                             "seta coop_bnKA%d \"\"" % n, "seta coop_bnIs%d \"%s\"" % (n, NOP), "seta coop_bnXo%d \"%s\"" % (n, NOP),
                             "set coop_bnPk%d \"%s\"" % (n, NOP), "set coop_bnFp%d \"%s\"" % (n, NOP)])
    for i in ids:
        for n in slots_of(i):
            put("k%s_%d.cfg" % (i, n), [
                'seta coop_bnKM%d "%s"' % (n, byid[i]["tik"]), "seta coop_bnKV%d 1" % n,
                'seta coop_bnKX%d "%s"' % (n, fit(i, BOX_KIT[n], KIT_FILL[n])),
                'seta coop_bnKN%d "%s"' % (n, G[i]["name"]),
                'seta coop_bnKA%d "Your %s"' % (n, G[i]["name"]),
                'seta coop_bnIs%d "vstr coop_bnMe%s"' % (n, i),
                'seta coop_bnXo%d "%s"' % (n, ("set coop_bnXc_%s set coop_bnClash 1" % byid[i]["cls"]) if n < 3 and byid[i]["cls"] else NOP)])
    L = ["set coop_loPrev \"\""]
    for n in (1, 2, 3, 4):
        L += ["exec ui/loadout/bench/kc%d.cfg" % n, "vstr coop_loInspectS%d" % n, "vstr coop_bnPk%d" % n, "vstr coop_loFinPrevS%d" % n, "vstr coop_bnFp%d" % n]
    L += ["exec ui/loadout/bench/noins.cfg", "exec ui/loadout/s1sel.cfg"]
    put("kit.cfg", L)
    # nothing inspected yet (the place is empty)
    put("noins.cfg", ['set coop_loPrev ""', "set coop_bnNone 1", "set coop_loHero 0", "set coop_loHeroLk 0", "set coop_loCanEq 0", "set coop_bnMine 0",
                      "set coop_bnClash 0", 'set coop_bnNm ""', 'set coop_bnKd ""', 'set coop_bnKe ""', 'set coop_bnPm ""', "set coop_loMvOn 0", "set coop_bnFs 0"]
        + ["set coop_loDiscV%d 0" % f for f in gfu.DISC_FIDS] + ["exec ui/loadout/hpg0.cfg", "exec ui/loadout/kselclr.cfg"]
        + ["exec ui/loadout/cmclr%d.cfg" % r for r in range(5)] + ['set coop_loCv%d ""' % r for r in range(5)] + ['set coop_loDl%d ""' % r for r in range(5)])
    # launch: the kit cvars are archived, but every other page needs init.cfg once (F7 pushes the menu without open.cfg)
    put("boot.cfg", ["vstr coop_loOpenGlove", "exec ui/loadout/init.cfg", "exec ui/loadout/bench/show0.cfg", 'set coop_loDnSv "set coop_loDnNop 0"',
                     "exec ui/loadout/bench/kit.cfg", "exec ui/loadout/bench/wt0.cfg"])
    put("esc.cfg", ["set coop_loDnShow 0", "exec ui/loadout/donego.cfg"])
    # "Use map default": the four places empty, on the server too (,w0c in reset.cfg)
    put("default.cfg", ["exec ui/coop_armory_snd.cfg", "exec ui/loadout/reset.cfg"]
        + ['seta coop_loFinPrevS%d ""' % n for n in (1, 2, 3, 4)]
        + ['seta coop_loPubS%d "exec ui/loadout/bench/pubnone.cfg"' % n for n in (1, 2, 3, 4)]
        + ['seta coop_loEqR%d_%d ""' % (t, n) for t in range(6) for n in (1, 2, 3, 4)]
        + ['seta coop_loWho_%s ""' % c for c in CLASSES] + ['seta coop_loUnregP%d ""' % n for n in (1, 2)]
        + ['set lp_w%d ""' % n for n in (1, 2, 3, 4)] + ['set lp_f%d ""' % n for n in (1, 2, 3, 4)] + ["exec ui/loadout/bench/kit.cfg"])
    for nm, n in [("clrP1", 1), ("clrP2", 2), ("clr3", 3), ("clr4", 4)] + [("clrk%d" % n, n) for n in (1, 2, 3, 4)]:
        if os.path.exists(os.path.join(mod, "ui", "loadout", nm + ".cfg")):
            app(nm + ".cfg", ["exec ui/loadout/bench/kc%d.cfg" % n, 'seta coop_loPubS%d "exec ui/loadout/bench/pubnone.cfg"' % n, 'seta coop_loInspectS%d ""' % n])

    # ================================================================ per gun: inspect page, commit, locked page
    for i in ids:
        w, g = byid[i], G[i]
        t = int(w["tab"])
        out["p%s.cfg" % i] += "\n".join(
            [MARK, "set coop_bnNone 0", 'set coop_bnNm "%s"' % g["name"], 'set coop_bnKd "%s"' % kd2(g)[0], 'set coop_bnKe "%s"' % kd2(g)[1], 'set coop_bnPm "%s"' % w["tik"],
             'set coop_bnPx "%s"' % paper(i), 'set coop_bnXL "%s"' % fit(i, BOX_LOOKS)]
            # a grenade has no finishes and no models: "Looks and versions" is there only for the owner of a disc with its own one
            + ["set coop_bnLk %d" % (t < 5), "set coop_bnLkF %d" % (t == 5 and 60 in dv0(i)), "set coop_bnLkE %d" % (t == 5 and bool(set(dv0(i)) - {60}))] + [
             "set coop_bnTg \"exec ui/loadout/lktab%d.cfg\"" % t, 'set coop_bnSlMe "vstr coop_loSlOn%s"' % i]
            + ["set coop_bnPk%d \"exec ui/loadout/bench/k%s_%d.cfg\"" % (n, i, n) for n in slots_of(i)]
            + ["set coop_bnFp%d \"%s\"" % (n, NOP) for n in slots_of(i)]
            + ["set coop_bnVq%d \"exec ui/loadout/bench/vs%s_%d.cfg\"" % (n, i, n) for n in slots_of(i)]
            + ['set coop_bnFsel "vstr coop_bnFz0"', 'set coop_bnVsq "vstr coop_bnVz0"', 'set coop_bnFfill "exec ui/loadout/bench/ff%s.cfg"' % i,
               'set coop_bnVfill "exec ui/loadout/bench/v%s_0.cfg"' % i,
               "vstr coop_bnMeClr", 'set coop_bnMeClr "set coop_bnMe%s %s"' % (i, NOP), "set coop_bnMine 0", 'set coop_bnMe%s "set coop_bnMine 1"' % i,
               "vstr coop_bnMineQ", "set coop_bnClash 0"] + (["vstr coop_bnXc_%s" % w["cls"]] if w["cls"] else [])) + "\n"
        for n in slots_of(i):
            f = "w%s_s%d.cfg" % (i, n)
            fpk = "vstr coop_loFPk%s\n" % i
            assert out[f].endswith(fpk), f
            out[f] = out[f][:-len(fpk)] + "exec ui/loadout/bench/k%s_%d.cfg\n" % (i, n) + 'seta coop_bnSt%d "exec ui/loadout/bench/stale.cfg"\n' % n + fpk \
                + 'set coop_bnMine 1\n'
        out["lkw%s.cfg" % i] += "\n".join(
            [MARK, "set coop_bnNone 0", "set coop_bnMine 0", "set coop_bnClash 0", 'set coop_bnNm "%s"' % g["name"], 'set coop_bnKd "%s"' % kd2(g)[0], 'set coop_bnKe "%s"' % kd2(g)[1],
             'set coop_bnPm "%s"' % w["tik"], 'set coop_bnPx "%s"' % paper(i)]
            + ['set coop_bnRq%d "%s"' % (q, s) for q, s in enumerate(wrap(plain_req(req_of(i)) if req_of(i) else "", 168))]) + "\n"
        # finish / disc previews: the kit's picture, the paper picture, the selected mark
        for f in FINS[1:] + list(gfu.DISC_FIDS):
            nm = "finp%s_%d.cfg" % (i, f)
            if nm not in out:
                continue
            tik = re.search(r'set coop_loPrev "([^"]+)"', out[nm]).group(1)
            out[nm] += "\n".join(['set coop_bnFp%d "seta coop_loFinPrevS%d exec ui/loadout/%s ; seta coop_bnKM%d %s%s"' % (n, n, nm, n, tik, (" ; seta coop_bnKX%d %s" % (n, fit("%s:%d" % (i, f), BOX_KIT[n], KIT_FILL[n]))) if f >= 60 else "") for n in slots_of(i)]
                                 + ['set coop_bnFsel "vstr coop_bnFz%d"' % (f if f < 60 else 0),
                                    'set coop_bnVsq "vstr coop_bnVz%d"' % (f if f >= 60 else 0), 'set coop_bnPm "%s"' % tik]
                                 + (['set coop_bnXL "%s"' % fit("%s:%d" % (i, f), BOX_LOOKS), 'set coop_bnPx "%s"' % paper("%s:%d" % (i, f))] if f >= 60 else [])) + "\n"
        for k, x in [(0, None)] + [(x[0], x) for x in V.get(i, [])]:
            for n in slots_of(i):
                nm = "mvp%s_%d_s%d.cfg" % (i, k, n)
                if not os.path.exists(os.path.join(mod, "ui", "loadout", nm)):
                    continue
                if x is None:
                    app(nm, ["exec ui/loadout/bench/k%s_%d.cfg" % (i, n), 'set coop_bnXL "%s"' % fit(i, BOX_LOOKS), 'set coop_bnFsel "vstr coop_bnFz0"',
                             'set coop_bnVsq "vstr coop_bnVz0"', 'set coop_bnFp%d "%s"' % (n, NOP)])
                else:
                    app(nm, ['seta coop_bnKM%d "%s"' % (n, x[5]), 'seta coop_bnKX%d "%s"' % (n, vfit(i, x, BOX_KIT[n], KIT_FILL[n])),
                             'set coop_bnFp%d "%s"' % (n, NOP), 'set coop_bnPm "%s"' % x[5], 'set coop_bnXL "%s"' % vfit(i, x, BOX_LOOKS),
                             'set coop_bnFsel "%s"' % NOP, 'set coop_bnVsq "vstr coop_bnVz%d"' % k])
    for n in (1, 2, 3, 4):
        app("fin0_s%d.cfg" % n, ["vstr coop_bnPk%d" % n, "exec ui/loadout/bench/qs.cfg"])
        for f in FINS[1:] + list(gfu.DISC_FIDS):
            nm = "fin%d_s%d.cfg" % (f, n)
            if nm in out or os.path.exists(os.path.join(mod, "ui", "loadout", nm)):
                app(nm, ["vstr coop_bnFp%d" % n, "exec ui/loadout/bench/qs.cfg"])
        # s<n>sel: whose gun is "mine", which class the OTHER place holds, fail-locked finish verdicts, how many models are open
        out["s%dsel.cfg" % n] = re.sub(r"(?m)^(exec ui/loadout/ffill\d\.cfg|set coop_loMastApply .*)\n", "", old("s%dsel.cfg" % n).replace("\r\n", "\n"))
        app("s%dsel.cfg" % n,
            head=['set coop_bnMineQ "vstr coop_bnIs%d"' % n, 'set coop_bnVq "vstr coop_bnVq%d"' % n]
            + ['set coop_bnXc_%s "%s"' % (c, NOP) for c in CLASSES] + (["vstr coop_bnXo%d" % (3 - n)] if n < 3 else [])
            + ['set coop_bnFk%d "exec ui/loadout/bench/fl%d.cfg"' % (f, f) for f in FINS[1:]] + ["set coop_bnStc 0"],
            tail=["vstr coop_loMvO%d" % n, "vstr coop_bnSt%d" % n,
                  'set coop_loMastApply "exec ui/loadout/lkfin.cfg ; vstr coop_loMast%d ; vstr coop_loMvLk%d ; set coop_bnStc 0 ; vstr coop_loMvO%d ; vstr coop_bnSt%d ; vstr coop_bnLkRe"' % (n, n, n, n)])
        put("pl%d.cfg" % n, ["set coop_bnPl %d" % n, "exec ui/loadout/bench/noins.cfg", "exec ui/loadout/bench/show0.cfg", "set coop_bnPg 0",
                             'set coop_bnTg "%s"' % NOP, 'set coop_bnSlMe "%s"' % NOP, "exec ui/loadout/s%dsel.cfg" % n, "vstr coop_bnTg", "vstr coop_bnSlMe",
                             "pushmenu coop_bench_pick"])
        # after a pick: back on the bench, the kit file already moved the gun there
    # the verdicts of the gun that WAS in the place are no longer true and the server has not answered yet: everything can be picked, no padlock,
    # one line says that the locks are not checked yet (the server checks the pick when the player is in a game)
    put("stale.cfg", ["set coop_bnStc 1", "exec ui/loadout/bench/mo%d.cfg" % max(len(v) for v in V.values())]
        + ['set coop_bnFk%d "exec ui/loadout/bench/fo%d.cfg"' % (f, f) for f in FINS[1:]] + ['set coop_loFcmt%d "vstr coop_loFgo%d"' % (f, f) for f in FINS[1:]])

    # ================================================================ picker: owned / still to earn
    import gen_armory as ga
    for q in range(6):
        put("tab%d.cfg" % q, ["set coop_loNP0 0"] + ["set coop_loP%d %d" % (j, j == q) for j in range(1, 6)] + ["set coop_bnPg 0", "exec ui/loadout/lktab%d.cfg" % q])
    put("show0.cfg", ["set coop_bnShow 0", "set coop_bnPg 0"] + ['set coop_bnPu%d "vstr coop_loJU%d"' % (k, k) for k in range(ga.NC)]
        + ['set coop_bnPv%d "%s"' % (k, NOP) for k in range(ga.NC)])
    put("show1.cfg", ["set coop_bnShow 1", "set coop_bnPg 0"] + ['set coop_bnPu%d "%s"' % (k, NOP) for k in range(ga.NC)]
        + ['set coop_bnPv%d "vstr coop_loJL%d"' % (k, k) for k in range(ga.NC)])

    # ================================================================ looks: finishes
    fclr = ["set coop_bnFc 0", "set coop_bnFcl 0"]
    for c in range(6):
        fclr += ["set coop_bnQ%d 99" % c, 'set coop_bnQn%d ""' % c, "set coop_bnQs%d 0" % c, "set coop_bnQl%d 0" % c, 'set coop_bnQgo%d "%s"' % (c, NOP)]
    fclr += ['set coop_bnFz%d "%s"' % (f, NOP) for f in FINS]
    put("fclr.cfg", fclr)
    put("qs.cfg", ["set coop_bnQs%d 0" % c for c in range(6)] + ["set coop_bnVsel%d 0" % c for c in range(6)] + ["vstr coop_bnFsel", "vstr coop_bnVsq"])
    NF = len(FINS)
    for p in list(range(FPAGES)) + [9]:                       # page 9 = only count
        for k in range(NF + 1):
            nx = "%d_%d" % (p, k + 1) if k < NF else None
            put("fn%d_%d.cfg" % (p, k), ["set coop_bnFc %d" % (k + 1)] + (["vstr coop_bnFJ%d" % (k - 6 * p)] if 0 <= k - 6 * p < 6 else [])
                + ['set coop_bnFU "%s"' % ("exec ui/loadout/bench/fn%s.cfg" % nx if nx else NOP)])
            put("fm%d_%d.cfg" % (p, k), ["set coop_bnFcl %d" % (k + 1)] + (["vstr coop_bnFJ%d" % (k - 6 * p)] if 0 <= k - 6 * p < 6 else [])
                + ['set coop_bnFL "%s"' % ("exec ui/loadout/bench/fm%s.cfg" % nx if nx else NOP)])
    for f in FINS:
        for c in range(6):
            base = ["set coop_bnQ%d %d" % (c, f), 'set coop_bnQn%d "%s"' % (c, FIN_NAME[f]),
                    'set coop_bnQgo%d "%s"' % (c, "vstr coop_loFcmt%d" % f if f else "vstr coop_loFgo0"), 'set coop_bnFz%d "set coop_bnQs%d 1"' % (f, c)]
            put("fp%d_%d.cfg" % (f, c), base + ["set coop_bnQl%d 0" % c])
            if f:
                put("fq%d_%d.cfg" % (f, c), base + ["set coop_bnQl%d 1" % c])
        put("fo%d.cfg" % f, ['set coop_bnFJ%d "exec ui/loadout/bench/fp%d_%d.cfg"' % (c, f, c) for c in range(6)] + ["vstr coop_bnFU"])
        if f:
            put("fl%d.cfg" % f, ['set coop_bnFJ%d "exec ui/loadout/bench/fq%d_%d.cfg"' % (c, f, c) for c in range(6)] + ["vstr coop_bnFL"])
            for v, a in ((0, "fo"), (1, "fl")):
                app("lkc%d_%d.cfg" % (f, v), ['set coop_bnFk%d "exec ui/loadout/bench/%s%d.cfg"' % (f, a, f)])
            app("fdeny%d.cfg" % f, ["set coop_bnMsg 1"], ['set coop_loFinNm "Not yours yet"'])
    for m in (0, 1):
        for p in range(FPAGES):
            put("fpg%d_%d.cfg" % (m, p), ["set coop_bnFShow %d" % m, "set coop_bnFPg %d" % p, "set coop_bnMsg 0",
                                          'set coop_bnFU0 "set coop_bnFU exec ui/loadout/bench/fn%d_0.cfg"' % (p if m == 0 else 9),
                                          'set coop_bnFL0 "set coop_bnFL exec ui/loadout/bench/fm%d_0.cfg"' % (p if m == 1 else 9), "vstr coop_bnFfill"])
    counts = set()
    for i in ids:
        w = byid[i]
        stem = os.path.splitext(os.path.basename(w["tik"]))[0]
        fs = {0: w["tik"]}
        for f in FINS[1:]:
            nm = "finp%s_%d.cfg" % (i, f)
            if nm in out:
                fs[f] = re.search(r'set coop_loPrev "([^"]+)"', out[nm]).group(1)
        n = len(fs)
        counts.add(n)
        L = ["exec ui/loadout/bench/fclr.cfg", "set coop_bnFn %d" % n, 'set coop_bnFx "%s"' % fit(i, BOX_CELL)]
        L += ['set coop_bnFm%d "%s"' % (f, tik) for f, tik in fs.items()]
        for f in fs:
            r = fin_rungs.get(give(w), {}).get(f)
            if f:
                L.append('set coop_bnFr%d "%s"' % (f, "%d kills with this gun" % r if r else "Not available yet"))
        L += ["vstr coop_bnFU0", "vstr coop_bnFL0", "exec ui/loadout/bench/fo0.cfg"] + ["vstr coop_bnFk%d" % f for f in fs if f] + ["exec ui/loadout/bench/qs.cfg"]
        put("ff%s.cfg" % i, L)

    # ================================================================ looks: versions
    kmax = max(len(v) for v in V.values())
    for k in range(kmax + 1):
        put("mo%d.cfg" % k, ["set coop_bnMo %d" % k] + ['set coop_bnMu%d "%s"' % (j, "vstr coop_bnMx" if j <= k else NOP) for j in range(1, kmax + 1)])
    vclr = ['set coop_bnVz0 "%s"' % NOP] + ['set coop_bnVz%d "%s"' % (k, NOP) for k in list(range(1, kmax + 1)) + list(gfu.DISC_FIDS)]
    for c in range(6):
        vclr += ["set coop_bnVv%d 0" % c, "set coop_bnVl%d 0" % c, "set coop_bnVsel%d 0" % c, 'set coop_bnVr%d ""' % c, 'set coop_bnVa%d ""' % c]
    vclr += ["set coop_bnVcl 0"]
    put("vclr.cfg", vclr)
    import gen_bench_urc as gu

    def author(s):
        """who made the model, from the brackets at the end of the variant table's name -> (name without it, "by ...")"""
        m = re.match(r"^(.*\S)\s*\((%s)\)$" % "|".join(map(re.escape, AUTHORS)), nice(s))
        return (m.group(1), AUTHORS[m.group(2)] or "by " + m.group(2)) if m else (nice(s), "")

    def mvname(s):
        s = author(s)[0]
        return s if gu.fits(s, 178) else re.sub(r"^[^(]*\(([^)]*)\)", r"\1", s)      # "Thompson (27A1 Commando) (Flakrider)" -> "27A1 Commando (Flakrider)"

    dv = gl.disc_variants()
    vpages = 0
    for i in ids:
        w, g = byid[i], G[i]
        cells = []                      # (kind, name, model, xfm, req, fn(c) -> lines)
        fam = sorted(set([i] + g["fam"]), key=ids.index)         # the same order whichever of them is carried
        for m in fam:
            if m == i:
                cells.append(("self", g["name"], w["tik"], fit(i, BOX_CELL), "", "0"))
            else:
                cells.append(("gun", G[m]["name"], byid[m]["tik"], fit(m, BOX_CELL), short_req(req_of(m)) if req_of(m) else "", m))
        for x in V.get(i, []):
            cells.append(("mv", mvname(x[2]), x[5], vfit(i, x, BOX_CELL), ("%d kills with this gun" % x[3]) if x[3] else ("Rank of " + tok_rank(mod, x[4])), x[0], author(x[2])[1]))
        dsc = [("disc", DISC_NAME[f], tik, fit("%s:%d" % (i, f), BOX_CELL), "", f) for f, tik in sorted(dv.get(give(w), {}).items())]
        cells += dsc
        np = (len(cells) + 5) // 6
        vpages = max(vpages, np)
        for p in range(np):
            C = cells[p * 6:p * 6 + 6]
            L = ["exec ui/loadout/bench/vclr.cfg", "vstr coop_bnVq", 'set coop_bnVfill "exec ui/loadout/bench/v%s_%d.cfg"' % (i, p), "set coop_bnClash 0"]
            nxt = cells[p * 6 + 6:]
            only = {c[5] for c in nxt if c[0] == "disc"} if nxt and all(c[0] == "disc" for c in nxt) else None
            L += ["set coop_bnVp %d" % p, "set coop_bnVnF %d" % (1 if only and 60 in only else 0), "set coop_bnVnE %d" % (1 if only and only - {60} else 0),
                  "set coop_bnVn %d" % (1 if nxt and only is None else 0), 'set coop_bnVgn "exec ui/loadout/bench/v%s_%d.cfg"' % (i, min(p + 1, np - 1)),
                  'set coop_bnVgp "exec ui/loadout/bench/v%s_%d.cfg"' % (i, max(p - 1, 0))]
            for c, (kd, nm, tik, xf, rq, key, *by) in enumerate(C):
                vis = 1 if kd != "disc" else (2 if key == 60 else 3)
                L += ["set coop_bnVv%d %d" % (c, vis), 'set coop_bnVm%d "%s"' % (c, tik), 'set coop_bnVx%d "%s"' % (c, xf), 'set coop_bnVt%d "%s"' % (c, nm),
                      'set coop_bnVr%d "%s"' % (c, rq)] + (['set coop_bnVa%d "%s"' % (c, by[0])] if by and by[0] else [])
                if kd == "self":
                    L += ['set coop_bnVgo%d "vstr coop_loFgo0"' % c, 'set coop_bnVz0 "set coop_bnVsel%d 1"' % c]
                elif kd == "gun":
                    L += ['set coop_bnVl%d 1' % c, 'set coop_bnVgo%d "vstr coop_loDeny"' % c,
                          'set coop_loNxU "set coop_bnVl%d 0 ; set coop_bnVgo%d exec ui/loadout/bench/vg%s.cfg"' % (c, c, key), 'set coop_loNxL "%s"' % NOP,
                          "vstr coop_loSrt%s" % key]
                    if byid[key]["cls"] and byid[key]["cls"] != w["cls"]:
                        L += ["vstr coop_bnXc_%s" % byid[key]["cls"]]
                elif kd == "mv":
                    L += ['set coop_bnVl%d 1' % c, 'set coop_bnVgo%d "vstr coop_loDeny"' % c, 'set coop_bnVz%d "set coop_bnVsel%d 1"' % (key, c),
                          'set coop_bnMx "set coop_bnVl%d 0 ; set coop_bnVgo%d vstr coop_bnVk%d"' % (c, c, key), "vstr coop_bnMu%d" % key]
                else:
                    L += ['set coop_bnVgo%d "vstr coop_loFgo%d"' % (c, key), 'set coop_bnVz%d "set coop_bnVsel%d 1"' % (key, c)]
            L += ["exec ui/loadout/bench/qs.cfg"]
            put("v%s_%d.cfg" % (i, p), L)
        put("vg%s.cfg" % i, ["exec ui/loadout/p%s.cfg" % i, "vstr coop_loCcur", "exec ui/loadout/bench/lkin.cfg"])
        for n in slots_of(i):
            put("vs%s_%d.cfg" % (i, n), ['set coop_bnVk%d "exec ui/loadout/bench/mv%s_%d_%d.cfg"' % (x[0], i, x[0], n) for x in V.get(i, [])] or [NOP])
            for x in V.get(i, []):
                fid = 88 if x[1] == 8 else x[1]        # 8 means "next model" to the server; 88 = exactly model 8 (loadoutpick.scr)
                put("mv%s_%d_%d.cfg" % (i, x[0], n), ["exec ui/loadout/mvp%s_%d_s%d.cfg" % (i, x[0], n), "append name ,f%d%d" % (n, fid),
                                                       "set lp_f%d %d" % (n, fid), 'seta coop_loFinPrevS%d "exec ui/loadout/mvp%s_%d_s%d.cfg"' % (n, i, x[0], n), "exec ui/loadout/bench/qs.cfg"])
    # the looks screen: Versions (0) or Finish (1); lkin = refresh for the gun now carried in the active place
    put("lkin.cfg", ["set coop_bnSpin 0", "set coop_bnTilt 0", "vstr coop_loMastApply", "exec ui/loadout/bench/fpg0_0.cfg", "vstr coop_bnVfill",
                     'set coop_bnLkRe "vstr coop_bnFfill ; vstr coop_bnVfill"'])
    put("lk0.cfg", ["set coop_bnLt 0"])
    put("lk1.cfg", ["set coop_bnLt 1"])
    put("looks.cfg", ["set coop_bnLt 0", "exec ui/loadout/bench/lkin.cfg", "pushmenu coop_bench_looks"])
    # from the picker with a gun that is not carried yet: it is taken first (padlocks belong to the carried gun)
    put("take_looks.cfg", ["exec ui/coop_armory_snd.cfg", "vstr coop_loCcur", "exec ui/loadout/bench/looks.cfg"])
    put("take.cfg", ["exec ui/coop_armory_snd.cfg", "vstr coop_loCcur", "exec ui/loadout/bench/back.cfg"])
    put("back.cfg", ["exec ui/loadout/bench/kit.cfg", "popmenu 0"])       # back to the kit: the soldier holds the first gun again, not the last one looked at
    put("lkdone.cfg", ["popmenu 0", "wait 80", "exec ui/loadout/bench/back.cfg"])   # Done on the looks screen: past the picker, straight to the kit (a pop locks the menus for a frame)
    # engraving: the bench edits coop_loPrev; leaving it (hzmcust done) pops back to the looks screen
    put("engrave.cfg", ["set coop_bnEf 0", "hzmcust open", "hzmcust item 0", "pushmenu coop_custom"])

    wear(out, extra, mod, put, app)
    # ---------------------------------------------------------------- open.cfg: refresh the bench before it is shown
    import gen_bench_urc as gu
    o = old("open.cfg").replace("\r\n", "\n")
    o = re.sub(re.escape(MARK) + r" begin\n.*?" + re.escape(MARK) + r" end\n", "", o, flags=re.S)
    blk = "%s begin\nset coop_bnLkRe \"%s\"\nexec ui/loadout/bench/show0.cfg\nexec ui/loadout/bench/kit.cfg\n%s end\n" % (MARK, NOP, MARK)
    assert o.count("pushmenu coop_loadout\n") == 1
    # the glove seed used to be page g00 itself, which also ARCHIVES "bare hands": opened without a server, the Armory forgot the gloves.
    # The archived page is replayed instead (its default is g00, wear_defaults)
    o = o.replace("exec ui/loadout/glove/g00.cfg\n", "vstr coop_loOpenGlove\n")
    out["open.cfg"] = o.replace("pushmenu coop_loadout\n", blk + "pushmenu coop_loadout\n")
    d = extra["ui/loadout/armory_defaults.cfg"]
    d += "// the Bench\n" + "".join('seta coop_bnKN%d "Map default"\nseta coop_bnKV%d 0\nseta coop_loMvO%d "exec ui/loadout/bench/mo0.cfg"\n' % (n, n, n) for n in (1, 2, 3, 4))
    d += "\n".join(wear_defaults()) + "\n"
    extra["ui/loadout/armory_defaults.cfg"] = d
    for nm, text in gu.build(sorted(counts), vpages).items():
        extra["ui/%s.urc" % nm] = text


def vfit(gid, x, box, fill=(0.94, 0.90)):
    return fit("%s:%d" % (gid, x[0]), box, fill)


def tok_rank(mod, tok):
    xp = io.open(os.path.join(mod, "coop_mod", "xp.scr"), encoding="latin-1").read()
    rn = dict(re.findall(r'coop_xp_rankName\[(\d+)\]\s*=\s*"([^"]+)"', xp))
    for r, a in re.findall(r'coop_xp_rankUnlock\[(\d+)\]\[.*\]\s*=\s*"([^"]+)"', xp):
        if a.lower() == tok.lower():
            return rn[r]
    raise SystemExit("gen_bench: no rank grants %s" % tok)


def finish_rungs(mod):
    """{give (lower): {fid: kills}} from finchal_gen.scr through finish_challenges' own gun -> stat map"""
    import finish_challenges as fc
    fg = io.open(os.path.join(mod, "coop_mod", "finchal_gen.scr"), encoding="latin-1").read()
    cid = {(w, int(f)): c for w, f, c in re.findall(r'coop_finCid\["([^"]+)"\]\[(\d+)\]\s*=\s*"([^"]+)"', fg)}
    tgt = {c: int(t) for c, t in re.findall(r'chal_def "([^"]+)" "[^"]*" "[^"]*" "[^"]*" "[^"]*" (\d+)', fg)}
    chain = fc.wid_chain(io.open(os.path.join(mod, "coop_mod", "challenges.scr"), encoding="latin-1").read())
    sk = io.open(os.path.join(mod, "coop_mod", "loadoutskins.scr"), encoding="latin-1").read()
    out = {}
    for g in set(re.findall(r'coop_skinGive\["([^"]+)"\]', sk)):
        w = fc.wid_of(chain, g)
        out[g.lower()] = {f: tgt[c] for (a, f), c in cid.items() if a == w and c in tgt}
    return out


# ------------------------------------------------------------------ uniform / helmet / gloves
KINDS = [("skin", "skin", "s", "Sk", "coop_loOpenSkin", "coop_loASkinGo"), ("helm", "helm", "h", "Hm", "coop_loOpenHelm", "coop_loAHelmGo"),
         ("glove", "glove", "g", "Gl", "coop_loOpenGlove", "coop_loAGloveGo")]


def wear_defaults():
    """never connected: the pages without a gate are open, in their natural order (gen_armory_cos.defaults orders the pointers the same way)"""
    import gen_armory_cos as gac
    L = ['set coop_bnUwalk "vstr coop_bnUsv"', 'set coop_bnUsa "vstr coop_bnUsaP"', 'set coop_bnUre "%s"' % NOP, 'set coop_bnLkRe "%s"' % NOP,
         'seta coop_loOpenGlove "exec ui/loadout/glove/g00.cfg"', 'seta coop_bnUaSk "exec ui/loadout/skin/s34.cfg"',
         'seta coop_bnUaHm "exec ui/loadout/helm/h01.cfg"', 'seta coop_bnUaGl "exec ui/loadout/glove/g00.cfg"',
         "set coop_bnUcSk exec ui/loadout/skin/s34.cfg", "set coop_bnUcHm exec ui/loadout/helm/h01.cfg", "set coop_bnUcGl exec ui/loadout/glove/g00.cfg"]
    for kind, d, l, K, _o, _g in KINDS:
        order, k = gac.natural(kind)
        L.append('seta coop_bnUo%s "exec ui/loadout/bench/uc%s%d.cfg"' % (K, K, k))
        L.append('seta coop_bnUf%s "exec ui/loadout/%s/%s%s.cfg"' % (K, d, l, gac.pad(order[0])))
        L.append('seta coop_bnUl%s "exec ui/loadout/%s/%s%s.cfg"' % (K, d, l, gac.pad(order[k] if k < len(order) else order[0])))
    return L


def wear(out, extra, mod, put, app):
    """Eight list rows filled by walking the server's page ring (coop_lo<K>Nx<NN> = the next page, unlocked first).

    A page body (ui/loadout/skin/s<NN>.cfg) ends with `vstr coop_bnUwalk`. Normally that notes the page as the current one; during a walk it
    runs the row file u/<l><NN>.cfg, which writes its name into row k and steps on. The walked bodies overwrite the "current page" cvars, so a
    walk ends by running the body of the page that really is current (coop_bnUc<K>).
    The server pushes how many pages of a kind are open (coop_bnUo<K> = exec ui/loadout/bench/uc<K><k>.cfg) and the first open / first locked page."""
    listgo = lambda q, c, R: "set coop_bnUlst exec ui/loadout/bench/uwalk%d.cfg ; exec ui/loadout/bench/%s%d_0.cfg" % ((c - 1) % R + 1, q, (c + R - 1) // R) if c else "exec ui/loadout/bench/unone.cfg"
    T = cos_texts(mod)
    ring = json.load(open(os.path.join(HERE, "assets", "armory_cos_ring.json")))
    for t, (kind, d, l, K, opn, go) in enumerate(KINDS):
        for (kd, nn), (nm, how, text, gated, chal) in sorted(T.items()):
            if kd != kind:
                continue
            page = "%s/%s%s.cfg" % (d, l, nn)
            me = "ui/loadout/" + page
            body = text
            if gated and chal:           # the Done banner named an older target on four pages (s02 s27 s36 s77): the challenge table is the truth
                body = re.sub(r'(coop_loDnM3 )[^"\n]*"', lambda m: m.group(1) + chal.replace(";", ",").replace('"', "'") + '"', body)
            head = ['set coop_bnUsaP "seta coop_bnUa%s exec %s"' % (K, me)]
            tail = (["vstr coop_bnUok", "vstr coop_bnUsa"] if not gated else ['set coop_bnUhow0 "%s is not yours yet."' % nm, 'set coop_bnUhow1 "%s"' % how]) + ['set coop_bnUr "exec ui/loadout/bench/u/%s%s.cfg"' % (l, nn),
                    'set coop_bnUsv "set coop_bnUc%s exec %s"' % (K, me), 'set coop_bnUme "vstr coop_bnUz%s%s"' % (K, nn), "vstr coop_bnUwalk"]
            if kind == "helm":           # the measured framing of the helmet by itself (the shared 1.00 transform cut its top off)
                m = re.search(r'set coop_loXfmH "([^"]+)"', body)
                tail.insert(0, 'set coop_bnXH "%s"' % (fit("h" + nn, BOX_HELM) if "h" + nn in (_FIT or fits()) else m.group(1) if m else "-2 8 -1 1.00 -90 120 150"))
            out[page] = patched(body, tail, head)
            hl = wrap(how.replace(" all still on ", " all on "), 230) if how else ["", ""]
            L = []
            for k in range(UROWS):
                c = ["set coop_bnUn%d %s" % (k, nm)] + (["set coop_bnUq%d %s" % (k, hl[0])] if hl[0] else []) + (["set coop_bnUw%d %s" % (k, hl[1])] if hl[1] else [])
                c += ["set coop_bnUg%d exec %s" % (k, me), "set coop_bnUz%s%s set coop_bnUs%d 1" % (K, nn, k), "set coop_bnUzc%d set coop_bnUz%s%s %s" % (k, K, nn, NOP)]
                s = " ; ".join(c)
                assert len(s) < 700 and "//" not in s, s
                L.append('set coop_bnUJ%d "%s"' % (k, s))
            L += ['set coop_bnUnx "vstr coop_lo%sNx%s"' % (K, nn), 'set coop_bnUpv "vstr coop_lo%sPv%s"' % (K, nn),
                  'set coop_bnUafter "set coop_bnUnxt vstr coop_lo%sNx%s"' % (K, nn), 'set coop_bnUfirst "set coop_bnUprv vstr coop_lo%sPv%s"' % (K, nn),
                  'set coop_bnUhere "set coop_bnUst exec %s"' % me, "vstr coop_bnUp"]
            put("u/%s%s.cfg" % (l, nn), L)
        app("%s/uok.cfg" % d, ["vstr coop_bnUok", "vstr coop_bnUsa"])
        N = len(ring[kind])
        for k in range(N + 1):
            c1 = N - k
            put("uc%s%d.cfg" % (K, k), ['set coop_bnUct "Yours: %d of %d"' % (k, N), "set coop_bnUcl %d" % c1,
                                        'set coop_bnUm0 "%s"' % listgo("uq", k, UROWS),
                                        'set coop_bnUm1 "%s"' % listgo("ul", c1, LROWS)])
        # wt<t>: open the list of this kind on the owned page 1; coop_bnUf<K> / coop_bnUl<K> = first open / first locked page (server)
        put("wt%d.cfg" % t, ["set coop_bnWt %d" % t, 'set coop_bnUcur "vstr coop_bnUc%s"' % K, 'set coop_bnUacc "vstr coop_bnUa%s"' % K,
                             'set coop_bnUre "exec ui/loadout/bench/wt%d.cfg"' % t, 'set coop_bnUgo "vstr %s"' % go,
                             'set coop_bnUf "vstr coop_bnUf%s"' % K, 'set coop_bnUl "vstr coop_bnUl%s"' % K, "vstr coop_bnUo%s" % K,
                             "set coop_loHelmView %d" % (1 if t == 1 else 0), "exec ui/loadout/bench/ushow0.cfg"])
    nmax = max(len(ring[k]) for k in ring)
    put("ushow0.cfg", ["set coop_bnUShow 0", 'set coop_bnUst "vstr coop_bnUf"', "vstr coop_bnUm0"])
    put("ushow1.cfg", ["set coop_bnUShow 1", 'set coop_bnUst "vstr coop_bnUl"', "vstr coop_bnUm1"])
    # <q><P>_<p>.cfg = page p of P (b = reached with "back"); coop_bnUlst walks the rows of the last page
    for R, q in ((UROWS, "uq"), (LROWS, "ul")):
        for P in range(1, (nmax + R - 1) // R + 1):
            for p in range(P):
                last = p == P - 1
                head = ['set coop_bnUpt "%s"' % ("Page %d of %d" % (p + 1, P) if P > 1 else ""), "set coop_bnUhn %d" % (not last), "set coop_bnUhp %d" % (p > 0),
                        'set coop_bnUgn "set coop_bnUst vstr coop_bnUnxt ; exec ui/loadout/bench/%s%d_%d.cfg"' % (q, P, min(p + 1, P - 1)),
                        'set coop_bnUgp "exec ui/loadout/bench/%s%d_%db.cfg"' % (q, P, max(p - 1, 0))]
                put("%s%d_%d.cfg" % (q, P, p), head + ["vstr coop_bnUlst" if last else "exec ui/loadout/bench/uwalk%d.cfg" % R])
                if not last or P == 1:        # the walk first steps R - 1 pages back from the page before row 1
                    put("%s%d_%db.cfg" % (q, P, p), head + ["exec ui/loadout/bench/uback%d.cfg" % R] if P > 1 else [NOP])
    clr = ["vstr coop_bnUzc%d" % k for k in range(UROWS)] + ["set coop_bnUv%d 0" % k for k in range(UROWS)] + ["set coop_bnUs%d 0" % k for k in range(UROWS)] \
        + ['set coop_bnU%s%d ""' % (a, k) for a in "qw" for k in range(UROWS)]
    put("uclr.cfg", clr)
    # walk of r rows: ur<r>_<k> = "row k was just published by its row file" -> write it, then go to the next page or finish
    for r in range(1, UROWS + 1):
        put("uwalk%d.cfg" % r, ["exec ui/loadout/bench/uclr.cfg", 'set coop_bnUsa "%s"' % NOP, 'set coop_bnUwalk "vstr coop_bnUr"', "set coop_bnUL0 1", 'set coop_bnUok "set coop_bnUL0 0"',
                                'set coop_bnUp "exec ui/loadout/bench/ur%d_0.cfg"' % r, "vstr coop_bnUst"])
        for k in range(r):
            L = ["vstr coop_bnUJ%d" % k, "set coop_bnUv%d 1" % k] + (["vstr coop_bnUfirst"] if k == 0 else [])
            if k < r - 1:
                L += ["set coop_bnUL%d 1" % (k + 1), 'set coop_bnUok "set coop_bnUL%d 0"' % (k + 1), 'set coop_bnUp "exec ui/loadout/bench/ur%d_%d.cfg"' % (r, k + 1), "vstr coop_bnUnx"]
            else:
                L += ["vstr coop_bnUafter", "exec ui/loadout/bench/uend.cfg"]
            put("ur%d_%d.cfg" % (r, k), L)
    # step back: coop_bnUprv is the page before row 1 = the last row of the page wanted; R - 1 more steps back, then a normal walk from there
    for R in (UROWS, LROWS):
        put("uback%d.cfg" % R, ['set coop_bnUsa "%s"' % NOP, 'set coop_bnUwalk "vstr coop_bnUr"', 'set coop_bnUok "%s"' % NOP,
                                'set coop_bnUp "exec ui/loadout/bench/ub%d_1.cfg"' % R, "vstr coop_bnUprv"])
        for k in range(1, R):
            put("ub%d_%d.cfg" % (R, k), ['set coop_bnUp "exec ui/loadout/bench/ub%d_%d.cfg"' % (R, k + 1), "vstr coop_bnUpv"])
        put("ub%d_%d.cfg" % (R, R), ["vstr coop_bnUhere", "exec ui/loadout/bench/uwalk%d.cfg" % R])
    # the walk is over: the current page again (its cvars are what Done, the padlock texts and the soldier read), then the "wearing" mark
    put("uend.cfg", ['set coop_bnUp "%s"' % NOP, 'set coop_bnUok "%s"' % NOP, 'set coop_bnUwalk "vstr coop_bnUsv"', 'set coop_bnUsa "vstr coop_bnUsaP"',
                     "vstr coop_bnUacc", "vstr coop_bnUcur", "exec ui/loadout/bench/umark.cfg"])
    put("umark.cfg", ["set coop_bnUs%d 0" % k for k in range(UROWS)] + ["vstr coop_bnUme"])
    put("unone.cfg", ["exec ui/loadout/bench/uclr.cfg", 'set coop_bnUpt ""', "set coop_bnUhn 0", "set coop_bnUhp 0"])
    # Done / "< Your kit": a locked piece on show holds the player here with the banner (verdicts of the three pages); ESC goes back to the pieces
    # that were accepted last
    put("weardone.cfg", ["set coop_loDnShow 0", 'set coop_loDnFin "popmenu 0"', "vstr coop_loDnS", "vstr coop_loDnH", "vstr coop_loDnG", "vstr coop_loDnFin"])
    # OK on the banner: the pieces accepted last go back on, in the list that is open (else Done -> banner -> OK -> Done goes round in a circle)
    put("wearback.cfg", ["set coop_loDnShow 0", "vstr coop_bnUaSk", "vstr coop_bnUaHm", "vstr coop_bnUaGl", "vstr coop_bnUre"])
    put("wearesc.cfg", ["set coop_loDnShow 0", "vstr coop_bnUaSk", "vstr coop_bnUaHm", "vstr coop_bnUaGl", "popmenu 0"])
    for k in range(15):          # the arrows turn the soldier in 24 degree steps
        put("tn%d.cfg" % k, ["set coop_loCharSpin %d" % (k * 24), 'set coop_bnTl "exec ui/loadout/bench/tn%d.cfg"' % ((k - 1) % 15), 'set coop_bnTr "exec ui/loadout/bench/tn%d.cfg"' % ((k + 1) % 15)])
    put("wear.cfg", ["exec ui/loadout/bench/tn0.cfg", "exec ui/loadout/bench/wt0.cfg", "pushmenu coop_bench_wear"])
