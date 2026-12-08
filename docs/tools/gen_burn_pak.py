"""gen_burn_pak.py - the BURNING SOLDIERS content pak (docs/proposals/smokefire_2026-11-24/BURNING.md).

    python docs/tools/gen_burn_pak.py build    write hzm-mohaa-coop-mod/zzzzzzzzzzzzzzzzz_coop_burn.pk3
    python docs/tools/gen_burn_pak.py check    exit 1 if the pak no longer matches what build would write

Out of band (like the fx / fixes paks) so the 1.3 GB assets_tex pak keeps its sha256 (build.ps1 TEX PAK BASELINE GATE).
Seventeen z so it wins over every other copy of the files it carries. Everything in it is DERIVED - nothing is hand-edited:

  models/human/new_generic_human.tik   the copy that wins today (the last out-of-band pak holding it, else the mod
                                       tree) + one `$include` of the burn anim pack. Re-derived on every build, so a
                                       later edit to the winning copy is picked up, never shadowed (TRAPS T12).
  models/human/animation/scripted/coop_burning.tik   burn_death_fire, burn_writhe, burn_getup_knees/_stand
  models/human/<german_*|italian_*>.tik + the heads tiks they $include   every surface's skin list padded to 4 with
                                       its clean skin, then skins 4-7 = <base>_char (the skin4 bit, BURNING.md 3d).
                                       Gore writes skin bits 0-1 and keeps bit 6, so charred + gore compose.
  scripts/coop_burnchar.shader         <base>_char = the base shader's own body + one multiply char stage
  textures/coop/burn/char_overlay.tga  procedural soot map (no external art)
  models/emitters/coop_burn_torso / _limb / _smoulder.tik   silent (bug-2313); scalemin/scalemax are ABSOLUTE (bug-11609)

Assertion gates (DECISIONS "assertion gates, not review"): no surface over 8 skins (MAX_TIKI_SHADER, bug-2082), every
char shader resolves to a base body, the generic human gained exactly one include, line endings kept (bug-259).
"""
import glob, io, os, re, sys, zipfile
import numpy as np
from PIL import Image

ROOT = r"C:\mohaa-coop-dev"
MOD = os.path.join(ROOT, "hzm-mohaa-coop-mod")
GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
OUT = os.path.join(MOD, "zzzzzzzzzzzzzzzzz_coop_burn.pk3")
STAMP = (2026, 11, 24, 0, 0, 0)
INCLUDE = "$include models/human/animation/scripted/coop_burning.tik"
ANCHOR = "$include models/human/animation/scripted/coop_wounded.tik"
OVERLAY = "textures/coop/burn/char_overlay"


def paks():
    out = []
    for d in ("main", "mainta", "maintt"):
        out += sorted(glob.glob(os.path.join(GOG, d, "*.pk3")), key=lambda p: os.path.basename(p).lower())
    own = sorted(glob.glob(os.path.join(MOD, "*.pk3")), key=lambda p: os.path.basename(p).lower())
    names = {os.path.basename(p).lower() for p in own}
    out = [p for p in out if os.path.basename(p).lower() not in names]      # the repo copy of a deployed pak wins
    out += own
    return [p for p in out if os.path.basename(p).lower() != os.path.basename(OUT).lower()]


PAKS = paks()
_ZC = {}


def zf(p):
    if p not in _ZC:
        try:
            _ZC[p] = zipfile.ZipFile(p)
        except (zipfile.BadZipFile, OSError):
            _ZC[p] = None
    return _ZC[p]


def winner(name, mod_first=False):
    """(source, bytes) of the copy that loads: the mod tree file is the assets_tex source; later paks override it"""
    got = None
    mp = os.path.join(MOD, name.replace("/", os.sep))
    if mod_first and os.path.exists(mp):
        return ("mod tree", open(mp, "rb").read())
    for p in PAKS:
        z = zf(p)
        if z is None:
            continue
        for n in z.namelist():
            if n.lower() == name.lower():
                got = (os.path.basename(p), z.read(n))
    if got is None and os.path.exists(mp):
        got = ("mod tree", open(mp, "rb").read())
    if got is None:
        raise SystemExit("gen_burn_pak: missing " + name)
    return got


def shaders():
    S = {}
    srcs = []
    for p in PAKS:
        z = zf(p)
        if z is None:
            continue
        for n in z.namelist():
            if n.lower().endswith(".shader") and not n.lower().endswith("coop_burnchar.shader"):
                srcs.append(z.read(n).decode("latin-1"))
    for f in sorted(glob.glob(os.path.join(MOD, "scripts", "*.shader"))):
        if not f.lower().endswith("coop_burnchar.shader"):
            srcs.append(open(f, encoding="latin-1").read())
    rx = re.compile(r"([^\s{}]+)\s*\{")
    for t in srcs:
        t = re.sub(r"//[^\n]*", "", t)
        i = 0
        while True:
            m = rx.search(t, i)
            if not m:
                break
            depth, j = 0, m.end() - 1
            while j < len(t):
                if t[j] == "{":
                    depth += 1
                elif t[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            S[m.group(1).lower()] = t[m.end():j]
            i = j + 1
    return S


def _split(text):
    """physical lines WITH their own ending: the mod tree mixes CRLF and bare LF inside one tik (bug-731 gore lines)"""
    return text.splitlines(True)


def _body(line):
    return line.rstrip("\r\n")


def add_char(text, bases):
    # [v1.10.103 bug-giant-officer] (a) lines keep their own ending - splitting on the file's first ending glued the
    # bare-LF gore lines to their neighbours, so a 4-skin run read short and was padded twice (10-12 skins). (b) all the
    # added skins ride ONE `surface X shader a shader b ...` line - a line per skin overflowed the engine's setup op buffer.
    lines = _split(text)
    dom = "\r\n" if "\r\n" in text else "\n"
    rx = re.compile(r"^(\s*)surface\s+(\S+)\s+shader\s+(\S+)")
    out, i, n = [], 0, 0
    scopes = [set()]   # surfaces given skins per open { } scope; a nested run for a surface an outer scope already
    while i < len(lines):  # skinned would stack past MAX_TIKI_SHADER (kradshutzen `inside`), so it is commented out
        m = rx.match(lines[i])
        if not m:
            for ch in _body(lines[i]).split("//")[0]:
                if ch == "{":
                    scopes.append(set())
                elif ch == "}" and len(scopes) > 1:
                    scopes.pop()
            out.append(lines[i]); i += 1; continue
        run, k = [lines[i]], i + 1
        while k < len(lines):
            m2 = rx.match(lines[k])
            if not m2 or m2.group(2) != m.group(2):
                break
            run.append(lines[k]); k += 1
        nsk = sum(len(re.findall(r"\bshader\s+\S+", _body(l).split("//")[0])) for l in run)
        assert nsk <= 8, "surface %s already has %d skins (MAX_TIKI_SHADER 8)" % (m.group(2), nsk)
        if not run[-1].endswith(("\n", "\r")):
            run[-1] += dom
        if any(m.group(2).lower() in sc for sc in scopes[:-1]):
            out += ["%s// HZM coop burn - dropped, an outer scope already skins '%s' (MAX_TIKI_SHADER 8): %s"
                    % (m.group(1), m.group(2), l.lstrip()) for l in run]
            i = k
            continue
        scopes[-1].add(m.group(2).lower())
        out += run
        if nsk <= 4:
            b = m.group(3)
            bases.add(b)
            sh = [b] * (4 - nsk) + [b + "_char"] * 4
            out.append("%ssurface %s %s\t// HZM coop burn - clean pad to index 3, then the char family (skin4)%s"
                       % (m.group(1), m.group(2), " ".join("shader " + x for x in sh), dom))
            n += 4
        i = k
    t = "".join(out)
    if not text.endswith(("\n", "\r")) and t.endswith(dom):
        t = t[:-len(dom)]
    return t, n


def hoist_scale(text):
    """[v1.10.103 bug-giant-officer] a top-level `scale` that sits after the first `case` moves to the top of the setup
    block (no op-buffer cut can drop it again), and a repeat of the same scale is removed (a repeat straddling the cut
    writes a torn float, bug-1228). Comments are free: they never reach the op buffer."""
    lines = _split(text)
    try:
        s0 = next(i for i, l in enumerate(lines) if re.match(r"^\s*setup\b", l, re.I))
        o = next(i for i in range(s0, len(lines)) if "{" in lines[i].split("//")[0])
    except StopIteration:
        return text
    depth, first_case, scs = 0, None, []
    for i in range(o, len(lines)):
        code = _body(lines[i]).split("//")[0]
        if first_case is None and re.match(r"^\s*case\b", code, re.I):
            first_case = i
        if depth == 1 and re.match(r"^\s*scale\s+\S+", code, re.I):
            scs.append(i)
        depth += code.count("{") - code.count("}")
        if depth == 0 and i > o:
            break
    if not scs:
        return text
    vals = [re.match(r"^\s*scale\s+(\S+)", _body(lines[i]).split("//")[0], re.I).group(1) for i in scs]
    assert len(set(float(v) for v in vals)) == 1, "conflicting top-level scales %s" % vals

    def eol(l):
        return l[len(_body(l)):] or "\n"
    for i in scs[1:]:
        lines[i] = "\t// redundant repeat of the scale removed (gen_burn_pak.py hoist_scale, bug-1228)" + eol(lines[i])
    if first_case is not None and scs[0] > first_case:
        e = eol(lines[scs[0]])
        lines[scs[0]] = "\t// scale moved to the top of the setup block (gen_burn_pak.py hoist_scale)" + e
        lines.insert(o + 1, "\tscale %s\t// HZM coop burn - hoisted above the case blocks (setup op buffer)%s" % (vals[0], e))
    return "".join(lines)


def skin_gate(name, text):
    """[v1.10.103] the engine adds every `shader` a surface gets in the setup scopes that apply: the top level plus each
    case block it nests in. Fail the build if any chain gives one surface more than MAX_TIKI_SHADER (8) skins."""
    lines = _split(text)
    s0 = next((i for i, l in enumerate(lines) if re.match(r"^\s*setup\b", l, re.I)), None)
    opened = s0 is None          # a heads fragment ($include'd) has no setup line: it is already inside a setup scope
    s0 = s0 or 0
    stack, cur = [], {}
    pending = False
    for l in lines[s0:]:
        code = _body(l).split("//")[0]
        if re.match(r"^\s*case\b", code, re.I):
            pending = True
        m = re.match(r"^\s*surface\s+(\S+)(.*)$", code, re.I)
        if m:
            k = m.group(1).lower()
            cur[k] = cur.get(k, 0) + len(re.findall(r"\bshader\s+\S+", m.group(2)))
            tot = sum(sc.get(k, 0) for sc in stack) + cur[k]
            assert tot <= 8, "%s: surface %s gets %d skins in one setup scope chain (MAX_TIKI_SHADER 8)" % (name, k, tot)
        for ch in code:
            if ch == "{":
                if not opened:
                    opened = True
                    continue
                stack.append(cur); cur = {}; pending = False
            elif ch == "}":
                if not stack:
                    return
                cur = stack.pop()


def overlay():
    rng = np.random.default_rng(7)
    n = 256
    acc = np.zeros((n, n))
    for o in range(1, 7):
        g = 2 ** o
        up = np.kron(rng.random((g, g)), np.ones((n // g, n // g)))
        h = n // g // 2
        up = (up + np.roll(up, h, 0) + np.roll(up, h, 1) + np.roll(np.roll(up, h, 0), h, 1)) / 4
        acc += up / (o ** 1.1)
    acc = (acc - acc.min()) / (acc.max() - acc.min())
    v = 0.22 + 0.50 * acc ** 1.3        # Phase 0 approved look: soot with scorched patches, cloth still reads
    rgb = np.stack([v, v * 0.90, v * 0.80], -1)
    b = io.BytesIO()
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB").save(b, "TGA")
    return b.getvalue()


def emitter(name, flame, embers, smoke, light):
    em = []
    on = []
    em.append("""originemitter flame
		(
			spawnrate %s
			model cfx_flame.spr
			fadein 0.06
			fadedelay 0.22
			alpha 0.85
			life 0.5 0.2
			scale %s
			scalemin %s
			scalemax %s
			offset crandom %s crandom %s range %s
			randvel crandom 4 crandom 4 range 22 46
		)""" % flame)
    on.append("flame")
    if embers:
        em.append("""originemitter embers
		(
			spawnrate %s
			model cfx_ember.spr
			color 1 0.62 0.22
			alpha 1
			life 1.4 0.8
			scale 0.008
			scalemin 0.006
			scalemax 0.012
			offset crandom 6 crandom 6 range 0 24
			randvel crandom 24 crandom 24 range 40 110
			accel crandom 12 crandom 12 30
			friction 0.35
			fadedelay 0.8
			fade
		)""" % embers)
        on.append("embers")
    if smoke:
        em.append("""originemitter smoke
		(
			spawnrate %s
			model cfx_puff.spr
			color 0.22 0.20 0.19
			alpha %s
			life 3.0 1.0
			scale 0.20
			scalerate 0.5
			offset crandom 5 crandom 5 range 20 34
			randvel crandom 6 crandom 6 range 30 55
			accel crandom 8 crandom 8 12
			fadein 0.3
			fadedelay 1.2
			spritegridlighting
		)""" % smoke)
        on.append("smoke")
    if light:
        em.append("""originemitter lt
		(
			firelight %s
			offset 0 0 10
		)""" % light)
        on.append("lt")
    t = "TIKI\n// HZM coop burn - %s. Generated by docs/tools/gen_burn_pak.py. Silent (bug-2313).\n" % name
    t += "setup\n{\n\tscale 1.0\n\tpath models/fx/dummy\n\tskelmodel dummy3.skd\n}\n"
    t += "init\n{\n\tserver\n\t{\n\t\tclassname effectentity\n\t\tnotsolid\n\t\trendereffects +dontdraw\n\t}\n\tclient\n\t{\n"
    t += "\n".join(em) + "\n\t}\n}\n"
    t += "animations\n{\n\tidle dummy3.skc\n\tstart dummy3.skc\n\t{\n\t\tclient\n\t\t{\n"
    t += "".join("\t\t\tenter emitteron %s\n" % e for e in on) + "\t\t}\n\t}\n\tstop dummy3.skc\n\t{\n\t\tclient\n\t\t{\n"
    t += "".join("\t\t\tenter emitteroff %s\n" % e for e in on) + "\t\t}\n\t}\n}\n"
    return t.replace("\n", "\r\n").encode("ascii")


ANIMPACK = "\r\n".join([
    "// HZM coop burn - the burning-soldier clips (BURNING.md 1b, Phase 0 checked by eye). Included unconditionally",
    "// from new_generic_human.tik like coop_wounded.tik (bug-1818): an alias a model lacks makes killed.scr's",
    "// `waittill flaggedanimdone` hang (bug-1921), so every alias burning.scr plays lives here.",
    "animations",
    "{",
    "\t$path models/human/animation",
    "\tburn_death_fire\tdeaths/death_fire.skc",
    "\tburn_writhe\tscripted/e1l1/A_11_writhing_idle.skc",
    "\tburn_getup_knees\tweapon_grenade/major_pain/grenade_pain_floortoknees.skc",
    "\tburn_getup_stand\tweapon_grenade/major_pain/grenade_pain_kneestostand.skc",
    "}", ""]).encode("ascii")


def build_files():
    files = {}
    src, b = winner("models/human/new_generic_human.tik")
    t = b.decode("latin-1")
    if INCLUDE not in t:
        assert t.count(ANCHOR) == 1, "generic human: coop_wounded include anchor not found exactly once"
        eol = "\r\n" if "\r\n" in t else "\n"
        t = t.replace(ANCHOR, ANCHOR + eol + "\t" + INCLUDE)
    assert t.count(INCLUDE) == 1
    files["models/human/new_generic_human.tik"] = t.encode("latin-1")
    files["models/human/animation/scripted/coop_burning.tik"] = ANIMPACK
    bases, heads, nchar = set(), set(), 0
    tiks = sorted(f for f in os.listdir(os.path.join(MOD, "models", "human"))
                  if re.match(r"(german|italian)_.*\.tik$", f, re.I))
    for f in tiks:
        name = "models/human/" + f
        src_, b = winner(name, mod_first=True)
        t = b.decode("latin-1")
        heads.update(m.lower() for m in re.findall(r"\$include\s+(models/human/heads/\S+\.tik)", t, re.I))
        t2, n = add_char(t, bases)
        t2 = hoist_scale(t2)
        skin_gate(name, t2)
        nchar += n
        files[name] = t2.encode("latin-1")
    for h in sorted(heads):
        src_, b = winner(h, mod_first=True)
        t2, n = add_char(b.decode("latin-1"), bases)
        skin_gate(h, t2)
        nchar += n
        files[h] = t2.encode("latin-1")
    S = shaders()
    sh = ["// HZM coop burn - the char family (BURNING.md 3d). GENERATED by docs/tools/gen_burn_pak.py - do not edit.", ""]
    bare = []
    for base in sorted(bases, key=lambda b: (b.lower(), b)):
        body = S.get(base.lower())
        if body is None:
            bare.append(base)
            body = "\n\t{\n\t\tmap %s\n\t\trgbGen lightingSpherical\n\t}\n" % base
        body = body.replace("\r\n", "\n").rstrip() + "\n"
        sh.append("%s_char\n{%s\t{\n\t\tmap %s.tga\n\t\tblendFunc GL_DST_COLOR GL_ZERO\n\t\trgbGen identity\n\t}\n}\n" % (base, body, OVERLAY))
    files["scripts/coop_burnchar.shader"] = "\r\n".join(sh).replace("\n", "\r\n").replace("\r\r\n", "\r\n").encode("latin-1")
    files[OVERLAY + ".tga"] = overlay()
    files["models/emitters/coop_burn_torso.tik"] = emitter("flames on a burning man's torso (Bip01 Spine1)",
                                                           (20, 0.15, 0.11, 0.19, 8, 8, "-18 28"), 6, (2, 0.32), "1.0 0.5 0.18 260 0.22")
    files["models/emitters/coop_burn_limb.tik"] = emitter("flames on a burning man's arm or leg",
                                                          (9, 0.08, 0.06, 0.11, 4, 4, "-4 10"), 3, None, None)
    files["models/emitters/coop_burn_smoulder.tik"] = emitter("a burnt body smouldering",
                                                              (3, 0.05, 0.035, 0.07, 6, 6, "-6 6"), 4, (1.5, 0.28), "1.0 0.45 0.15 140 0.35")
    # the CC0 screams, once gen_burn_screams.py has cut them (absent = the temporary retail chain, nothing to pack)
    for f in sorted(glob.glob(os.path.join(ROOT, "docs", "tools", "assets", "burn", "sound", "coop_burn", "*"))):
        if f.lower().endswith((".wav", ".md")):
            files["sound/coop_burn/" + os.path.basename(f)] = open(f, "rb").read()
    return files, {"tiks": len(tiks), "heads": len(heads), "char_lines": nchar, "shaders": len(bases), "bare": bare,
                   "generic_from": src}


def pak_bytes(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(files):
            zi = zipfile.ZipInfo(n, STAMP)
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, files[n])
    return b.getvalue()


def main():
    global OUT
    mode = sys.argv[1] if len(sys.argv) > 1 else "build"
    if len(sys.argv) > 2:                    # [v1.10.103] build into a scratch path (a test home) without touching the tree
        OUT = sys.argv[2]
    files, info = build_files()
    data = pak_bytes(files)
    if mode == "check":
        if not os.path.exists(OUT) or open(OUT, "rb").read() != data:
            print("gen_burn_pak: STALE - run: python docs/tools/gen_burn_pak.py build")
            sys.exit(1)
        print("gen_burn_pak: OK", info)
        return
    open(OUT, "wb").write(data)
    print("gen_burn_pak: wrote", OUT, len(data), "bytes", info)


main()
