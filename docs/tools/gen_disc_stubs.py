"""gen_disc_stubs.py - the SHIPPED side of the bring-your-own-disc guns (H:\\hzm_work\\discguns\\PLAN.md, section 0 / 2 / 6).

Every Frontline / European Assault gun is a variant of a roster gun. The mod ships, per variant, two files of OUR OWN content:

  models/weapons/byo/<stub>.tik        the STUB: the base gun's own setup block (base mesh, base look) + `$include` of the body
  models/weapons/byo/body/<base>.txt   the shared BODY: everything below the base tik's setup block (init server + client,
                                       animations) - the base gun's exact stats, anims and sounds - with the variant name/rank

A player who converted their own disc gets a pak (written on their PC, never shipped) holding a tik at the SAME path, with its
own setup (the disc mesh fitted onto the base gun's bone block) that `$include`s the same body. So the server always gives the
stub path, every client without the pak sees the base gun, and stats / anims / tags can never drift between the two.

Body transform (the only changes against the effective base tik):
  * `$path <base path>` first: TIKI `path` is per script file, an included body resolves its .skc names against nothing
    otherwise (Phase 0 finding 1)
  * `name` -> the variant display name, `rank` -> a unique disc-band rank (4000-4049 FL, 4050-4099 EA, 4100+ new guns)
  * `surface <clip surface> ...` -> `surface <clip surface>* ...` - the converted mesh may carry its magazine in more than one
    surface (`Clip`, `Clip_2`, one per disc texture); on the base mesh the wildcard matches the one surface it always did
    (Entity::SurfaceCommand prefix match). The gate below proves the prefix hits exactly one base surface.

Also writes scripts/hzm_adssights_stub.txt: one `alias` row per stub (the cgame byo loader, engine e7cc7985), so a stub aims
with its base gun's sight row.

    python docs/tools/gen_disc_stubs.py build    write the stubs, bodies and the alias file into hzm-mohaa-coop-mod/
    python docs/tools/gen_disc_stubs.py check    exit 1 when a written file no longer matches what build would write

The base tik is read from the effective install (the last pak that carries it wins: wpnfix / late / stress copies), $HZM_GAME
(default G:/mohaa-gl2). Nothing disc-derived is read or written here.
"""
import io
import os
import re
import sys
import glob
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MOD = os.environ.get("HZM_MOD") or os.path.join(ROOT, "hzm-mohaa-coop-mod")     # HZM_MOD: a mod worktree
GAME = os.environ.get("HZM_GAME", r"G:/mohaa-gl2")
GAMEDIRS = ("main", "mainta", "maintt")

# stub, base tik (models/weapons/<base>.tik), display name, rank[, opts]. Rows are added as each disc gun passes its QA sheet.
# opts (a NEW gun built on a base gun's rig, not a cosmetic variant - PLAN.md phase-1 finding 4b):
#   body       the body file name (default: the base) - a new gun never shares the base's body, and a SECOND disc variant of
#              the same base (European Assault next to Frontline) needs its own: the body carries the variant's name / rank
#   new        a NEW gun (its own roster weapon), not a cosmetic variant: no disc-fid row in loadoutdisc.scr
#   silenced   the fire alias that replaces the base's, and every live `model models/fx/muzflash.tik` frame command is
#              commented out (the mod's silenced convention: greasegun_silenced / mp40silenced / ppsh43silenced)
#   set        {"<mode> <key>": "<value>"} - stat lines of the body replaced (its OWN stats, the rest stay the base's)
STUBS = [
    ("thompsonsmg_fl", "thompsonsmg", "Thompson (Frontline)", 4000),
    ("bar_fl", "bar", "BAR (Frontline)", 4001),
    ("mp40_fl", "mp40", "MP40 (Frontline)", 4002),
    ("mp44_fl", "mp44", "StG 44 (Frontline)", 4003),
    ("shotgun_fl", "shotgun", "Shotgun (Frontline)", 4004),
    # Frontline batch 2 (2026-11-16): the iron-sighted rifle and the three pistols
    ("m1_garand_fl", "m1_garand", "M1 Garand (Frontline)", 4005),
    ("colt45_fl", "colt45", "Colt 45 (Frontline)", 4006),
    ("p38_fl", "p38", "Walther P38 (Frontline)", 4007),
    ("silencedpistol_fl", "silencedpistol", "Hi-Standard Silenced (Frontline)", 4008),
    # Frontline batch 3: the scoped rifles
    ("springfield_fl", "springfield", "Springfield '03 Sniper (Frontline)", 4009),
    ("g43_fl", "g43", "G 43 (Frontline)", 4010),
    # Frontline batch 4: the launchers
    # [standins r7 2026-11-29] its rocket is a byo projectile stub (PROJ): the disc's bazookashell.msh once the player's
    # guns pak overrides the stub's setup, the stock shell otherwise
    ("bazooka_fl", "bazooka", "Bazooka (Frontline)", 4011, {"proj": "fl"}),
    ("panzerschreck_fl", "panzerschreck", "Panzerschreck (Frontline)", 4012),
    # Frontline batch 5: the grenades (include-only base tiks, inlined)
    ("m2frag_grenade_sp_start_fl", "m2frag_grenade_sp_start", "Frag Grenade (Frontline)", 4013),
    ("steilhandgranate_start_fl", "steilhandgranate_start", "Stielhandgranate (Frontline)", 4014),
    # [standins 2026-11-24] Frontline batch 6: the Kar98 (the level's AI-held KAR98.msh fitted as a player gun, flguns MSH)
    # [user 2026-11-29: "Stock"] was off (too blurry). [user 2026-12-20, flgerguns: "make the german weapons from frontline
    # that you cant pickup ... variants too ... full ads and coverage like all of our weapons"] back ON: flguns rebuilds the
    # AI mesh for the eye distance at conversion time (flgunloft), so it gets its loadout row again
    ("kar98_fl", "kar98", "Kar98k (Frontline)", 4015),
    # [flgerguns 2026-12-20, user: "make the german weapons from frontline that you cant pickup ... variants too ... full ads
    # and coverage like all of our weapons"; Sten / Lee-Enfield: "Yes"] batch 7: the guns only AI soldiers carry on the
    # disc, each rebuilt from its AI mesh at conversion time (flgunloft). The Schnellfeuer is a NEW gun on the C96 rig: full
    # auto, the disc's own numbers (weapbul ENEMYMAUSERR713: 30 rounds, refire 5 ticks at 60 Hz = 0.083 s)
    ("mg42portable_fl", "mg42portable", "MG42 (Frontline)", 4016),
    ("mauser_c96_r713_fl", "mauser_c96", "Mauser Schnellfeuer (Frontline)", 4017,
     {"body": "mauser_c96_r713_fl", "new": True, "auto": True,
      "set": {"sp firedelay": "0.0667", "dm firedelay": "0.0667", "realism firedelay": "0.0667", "clipsize": "30",
              "sp startammo": "30", "dm startammo": "90", "sprealism startammo": "30", "dmrealism startammo": "60"}}),
    ("sten_fl", "sten", "Sten (Frontline)", 4018),
    ("enfield_fl", "enfield", "Lee-Enfield (Frontline)", 4019),
    # [coordinator 2026-11-16, 4b + decision 3] EA's Sten is the Mk II(S): its OWN weapon on the Sten rig. Its name does not
    # split to "Sten Mark II", so the base-name lookups (cgame CoopStripSkinSuffix, fgame CoopWeaponBaseName) reach the Sten
    # through its alias row below; its recoil / ROF / pattern rows are its own (coop_mod tables, stem sten_mk2s).
    ("sten_mk2s_ea", "sten", "Sten Mk II(S) (European Assault)", 4100,
     {"body": "sten_mk2s_ea", "new": True, "silenced": "sten_silenced",
      "set": {"dm firedelay": "0.09", "realism firedelay": "0.09"}}),
] + [
    # European Assault (2026-11-16): every EA variant has its own body (its base's first body is the Frontline variant's).
    # The M9 bazooka is the second EA variant of the bazooka (fid 71).
    (stub, base, display, rank, {"body": stub}) for stub, base, display, rank in (
        ("thompsonsmg_ea", "thompsonsmg", "Thompson (European Assault)", 4050),
        ("bar_ea", "bar", "BAR (European Assault)", 4051),
        ("mp40_ea", "mp40", "MP40 (European Assault)", 4052),
        ("mp44_ea", "mp44", "StG 44 (European Assault)", 4053),
        ("ppsh_smg_ea", "ppsh_smg", "PPSh-41 (European Assault)", 4054),
        ("coop_bergmann_ea", "coop_bergmann", "MP28 (European Assault)", 4055),
        ("m1_garand_ea", "m1_garand", "M1 Garand (European Assault)", 4056),
        ("kar98_ea", "kar98", "Kar98k (European Assault)", 4057),
        ("coop_g43_irons_ea", "coop_g43_irons", "G 43 (European Assault)", 4058),
        ("mosin_nagant_rifle_ea", "mosin_nagant_rifle", "Mosin-Nagant 1891 (European Assault)", 4059),
        ("shotgun_ea", "shotgun", "Shotgun (European Assault)", 4060),
        ("colt45_ea", "colt45", "Colt 45 (European Assault)", 4061),
        ("g43_ea", "g43", "G 43 Sniper (European Assault)", 4062),
        ("garand_scoped_ea", "garand_scoped", "M1 Garand Sniper (European Assault)", 4063),
        ("enfieldsniper_ea", "enfieldsniper", "Lee-Enfield No.4 (T) (European Assault)", 4064),
        ("nagant_sniper_ea", "nagant_sniper", "Mosin-Nagant Sniper (European Assault)", 4065),
        ("bazooka_ea", "bazooka", "M1 Bazooka (European Assault)", 4066),
        ("bazooka_ea2", "bazooka", "M9 Bazooka (European Assault)", 4067),
        ("m2frag_grenade_sp_start_ea", "m2frag_grenade_sp_start", "Frag Grenade (European Assault)", 4068),
        ("mills_grenade_sp_start_ea", "mills_grenade_sp_start", "Mills Bomb (European Assault)", 4069),
        ("steilhandgranate_start_ea", "steilhandgranate_start", "Stielhandgranate (European Assault)", 4070),
    )
]
HEADER = "// HZM coop discguns [gen_disc_stubs.py] - generated, do not edit. "

# [standins r7 2026-11-29] the disc launchers' ROCKETS. A level pak cannot override a stock path, and the player's disc
# bazooka fires the stock models/projectiles/bazookashell(_dm).tik from its shipped body. So the mod ships a projectile
# STUB per stock shell: `$include` of a shipped SETUP (the stock shell's own setup block) + the stock shell's init and
# animations. The player's converted guns pak overrides only the setup (flguns.shell_files: the disc's bazookashell.msh on
# the stock skeleton), so a player without the disc keeps the stock rocket, and stats / trail / sound never drift. A STUBS
# row's opt "proj": <game> points its body's projectile and cache lines at that game's stubs.
# game -> [(stock shell tik, stub name)]; the first stub's name is the shared setup's name
PROJ = {"fl": [("models/projectiles/bazookashell.tik", "bazookashell_fl"),
               ("models/projectiles/bazookashell_dm.tik", "bazookashell_dm_fl")]}


def _paks():
    out = []
    for d in GAMEDIRS:
        ps = glob.glob(os.path.join(GAME, d, "*.pk3"))
        ps.sort(key=lambda p: os.path.basename(p).lower())
        out += ps
    return out


_IDX = None


def effective(path):
    global _IDX
    if _IDX is None:
        _IDX = {}
        for p in _paks():
            try:
                z = zipfile.ZipFile(p)
            except (zipfile.BadZipFile, OSError):
                continue
            for n in z.namelist():
                _IDX[n.lower()] = (p, n)
    hit = _IDX.get(path.lower())
    if not hit:
        return None, None
    return zipfile.ZipFile(hit[0]).read(hit[1]).decode("latin-1"), os.path.basename(hit[0])


def split_setup(t):
    """-> (text before setup, the setup block, text after it). Brace-matched, comments respected."""
    m = re.search(r"(?mi)^\s*setup\s*\{", t)
    if not m:
        raise ValueError("no setup block")
    i, depth = m.end() - 1, 0
    while i < len(t):
        if t.startswith("//", i):
            i = t.find("\n", i)
            continue
        c = t[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return t[:m.start()], t[m.start():i + 1], t[i + 1:]
        i += 1
    raise ValueError("unbalanced setup block")


def clip_surface(base_text):
    """the surface the base anims toggle with frame commands (`surface <name> +/-nodraw`)"""
    names = sorted(set(re.findall(r"(?mi)^[^/\n]*\bsurface\s+(\S+)\s+[+-]\w+", base_text)))
    return [n for n in names if n.lower() != "all"]     # `surface all` is the TIKI keyword for every surface, not a name


def inline_includes(text, depth=0):
    """[discguns grenades 2026-11-16] the grenade tiks are include-only (`TIKI` + `$include models/weapons/<x>_base.txt` + an
    extra init block): every `$include <file>` line is replaced by the effective copy of that file (recursively, 4 deep), so
    the stub gets the real setup block and the shipped body is self-contained (no include chain left to resolve)."""
    def sub(m):
        if depth >= 4:
            raise SystemExit("$include nested too deep: %s" % m.group(1))
        inc, _pak = effective(m.group(1))
        if inc is None:
            raise SystemExit("$include target not found: %s" % m.group(1))
        inc = re.sub(r"(?mi)^\s*TIKI\s*$", "", inc)
        return "// [gen_disc_stubs] inlined from %s\n%s\n// [gen_disc_stubs] end of %s" % (m.group(1), inline_includes(inc, depth + 1),
                                                                                         m.group(1))
    return re.sub(r"(?mi)^[ \t]*\$include[ \t]+(\S+)[ \t\r]*$", sub, text)


def make(stub, base, display, rank, opts=None):
    opts = opts or {}
    bodyname = opts.get("body", base)
    text, pak = effective("models/weapons/%s.tik" % base)
    if text is None:
        raise SystemExit("base tik not found: %s" % base)
    if re.search(r"(?mi)^\s*\$include", text):
        text = inline_includes(text)
    pre, setup, post = split_setup(text)
    path = re.search(r"(?mi)^\s*path\s+(\S+)", setup).group(1)
    pre = re.sub(r"(?mi)^\s*TIKI\s*$", "", pre).strip()
    if re.search(r"(?mi)^\s*\$include", pre + post):
        raise SystemExit("%s: base tik has $include lines - extend gen_disc_stubs before stubbing it" % base)
    body = post
    body, n = re.subn(r'(?m)^(\s*name\s+)"[^"]*"', lambda m: '%s"%s"' % (m.group(1), display), body, count=1)
    if n != 1:
        raise SystemExit("%s: no name line" % base)
    body, n = re.subn(r"(?mi)^(\s*rank\s+)\d+\s+\d+", lambda m: "%s%d %d" % (m.group(1), rank, rank), body, count=1)
    if n != 1:
        raise SystemExit("%s: no rank line" % base)
    for s in clip_surface(text):
        body = re.sub(r"(?mi)(\bsurface\s+)%s(\s+[+-]\w+)" % re.escape(s), r"\g<1>%s*\2" % s, body)
    for k, v in sorted(opts.get("set", {}).items()):
        # "<mode> <key>" or a bare "<key>" ([flgerguns] "clipsize")
        body, n = re.subn(r"(?mi)^(\s*%s\s+)\S+" % r"\s+".join(re.escape(w) for w in k.split()),
                          lambda m: m.group(1) + v, body, count=1)
        if n != 1:
            raise SystemExit("%s: no '%s' line to set" % (base, k))
    if opts.get("auto"):        # [flgerguns] a select-fire variant of a semi-auto base (the Schnellfeuer): no semiauto line
        body, n = re.subn(r"(?mi)^(\s*)semiauto\b", r"\1// [gen_disc_stubs] full auto: semiauto", body)
        if n != 1:
            raise SystemExit("%s: auto, but %d semiauto lines" % (base, n))
    if opts.get("proj"):
        for stock, pst in PROJ[opts["proj"]]:
            body, n = re.subn(r"(?i)(?<![\w/])%s(?!\w)" % re.escape(stock), "models/projectiles/byo/%s.tik" % pst, body)
            if not n:
                raise SystemExit("%s: proj, but the body never names %s" % (base, stock))
    if opts.get("silenced"):
        fire = sorted(set(re.findall(r"(?mi)^[^/\n]*\bentry\s+sound\s+(\S+_snd_fire)\b", body)))
        if len(fire) != 1:
            raise SystemExit("%s: silenced needs exactly one fire alias, found %s" % (base, fire))
        body = re.sub(r"(?m)\b%s\b" % re.escape(fire[0]), opts["silenced"], body)
        body, n = silence_flash(body)
        if not n:
            raise SystemExit("%s: silenced, but no muzzle flash frame command found" % base)
    body, rl = row_sounds(body)         # [gunsync] one sound name per reload row
    body = add_client_lines(body, rl)
    if bodyname == base and base in RAISE:          # [flsnd 2026-12-06] the Frontline bodies only (EA's have their own)
        body = raise_sound(body, RAISE[base])
    if bodyname == base and base in BASH:           # [flsnd SX26] the Frontline bodies' rifle-butt / pistol-whip sound
        body = bash_sound(body, BASH[base])
    hdr = HEADER + ("BODY of the NEW gun %s on the rig of models/weapons/%s.tik\n" % (display, base) if opts.get("new") else
                    "Shared BODY of the disc-gun variants of models/weapons/%s.tik\n" % base if bodyname == base else
                    "BODY of the disc-gun variant %s of models/weapons/%s.tik\n" % (display, base)) + \
        "// (effective copy: %s): everything below its setup block, name/rank of the variant, clip wildcard.\n" % pak + \
        "// Included by the shipped stub AND by a converted disc tik at the same path - one source of stats and anims.\n"
    body_txt = hdr + "$path %s\n\n" % path + (pre + "\n\n" if pre else "") + body.lstrip("\n")
    stub_txt = "TIKI\n" + HEADER + "Shipped STUB: the base %s look. A converted disc pak (made on the player's own\n" % base + \
        "// PC, never shipped) overrides this path with the disc mesh.\n" + setup + "\n\n" + \
        "$include models/weapons/byo/body/%s.txt\n" % bodyname
    return body_txt, stub_txt, text


FLASH = re.compile(r"muzflash\.tik|muzsprite\.spr|corona_util\.spr", re.I)


def silence_flash(body):
    """the silenced convention (greasegun_silenced / mp40silenced): every live muzzle-flash light and every live tagspawn
    block that spawns a flash (muzflash.tik, muzsprite.spr, corona_util.spr) commented out whole; smoke and shells stay.
    -> (body, number of commands commented)"""
    lines = body.split("\n")
    out, i, n = [], 0, 0
    while i < len(lines):
        ln = lines[i]
        code = ln.split("//")[0]
        if re.match(r"\s*entry\s+tagdlight\b", code):
            out.append("//" + ln)
            n += 1
            i += 1
            continue
        if re.match(r"\s*entry\s+tagspawn(linked)?\s+\S+\s*$", code) and i + 1 < len(lines) and \
                lines[i + 1].split("//")[0].strip() == "(":
            j = i + 1
            while j < len(lines) and lines[j].split("//")[0].strip() != ")":
                j += 1
            block = lines[i:j + 1]
            if any(FLASH.search(b.split("//")[0]) for b in block):
                out += ["//" + b for b in block]
                n += 1
                i = j + 1
                continue
        out.append(ln)
        i += 1
    return "\n".join(out), n


def skd_surfaces(b):
    """surface names of an SKMD (header: numSurfaces @72, ofsSurfaces @84; each surface chains by its ofsEnd @92)"""
    import struct
    ns = struct.unpack_from("<i", b, 72)[0]
    o = struct.unpack_from("<i", b, 84)[0]
    names = []
    for _ in range(ns):
        names.append(b[o + 4:o + 68].split(b"\0")[0].decode("latin-1"))
        o += struct.unpack_from("<i", b, o + 92)[0]
    return names


def clip_gate(base, text):
    """every wildcarded surface must prefix-match exactly ONE surface of the base mesh"""
    setup = split_setup(text)[1]
    path = re.search(r"(?mi)^\s*path\s+(\S+)", setup).group(1)
    skd = re.search(r"(?mi)^\s*skelmodel\s+(\S+)", setup).group(1)
    effective("x")
    hit = _IDX.get(("%s/%s" % (path, skd)).lower())
    if not hit:
        raise SystemExit("%s: skd %s/%s not found" % (base, path, skd))
    names = skd_surfaces(zipfile.ZipFile(hit[0]).read(hit[1]))
    for s in clip_surface(text):
        m = [n for n in names if n.lower().startswith(s.lower())]
        if len(m) != 1:
            raise SystemExit("%s: wildcard %s* matches %s on the base mesh" % (base, s, m))


def outputs():
    out, alias = {}, []
    bodies = {}
    for row in STUBS:
        stub, base, display, rank = row[:4]
        opts = row[4] if len(row) > 4 else {}
        bodyname = opts.get("body", base)
        body, st, text = make(stub, base, display, rank, opts)
        clip_gate(base, text)
        bodies.setdefault(bodyname, body)
        if bodies[bodyname] != body:
            # one body per base: a second variant of the same base needs its own body file (name / rank differ)
            raise SystemExit("two stubs share body %s: give the body a per-stub name" % bodyname)
        out["models/weapons/byo/body/%s.txt" % bodyname] = body
        out["models/weapons/byo/%s.tik" % stub] = st
        # [standins 2026-11-24] the setup block alone, for the disc missions' AI-only gun copies (flpack / eapack
        # _ai_guns: `$include models/weapons/byo/setup/<stub>.txt`): the base look here, the disc mesh once the player's
        # converted gun pak overrides this path (flgunfit.write_gun writes the same block as the converted tik)
        out["models/weapons/byo/setup/%s.txt" % stub] = (
            HEADER + "Shipped SETUP of %s: the base %s look (a converted disc pak overrides it).\n" % (stub, base)
            + split_setup(st)[1] + "\n")
        bname = re.search(r'(?m)^\s*name\s+"([^"]*)"', split_setup(text)[2]).group(1)
        alias.append('alias models/weapons/byo/%s.tik models/weapons/%s.tik "%s" "%s"' % (stub, base, display, bname))
    out.update(proj_outputs())
    out["coop_mod/loadoutdisc.scr"] = disc_table()
    out["scripts/hzm_adssights_stub.txt"] = (
        "// HZM coop discguns [gen_disc_stubs.py] - SHIPPED: each disc-gun stub is its base gun under another name, so it\n"
        "// aims with the base gun's sight row (cgame byo loader). A converted gun pak adds `sight` rows that win for its tikis.\n"
        + "\n".join(alias) + "\n")
    return out


def proj_outputs():
    """[standins r7] PROJ: per game one shipped setup (the stock look) + one stub per stock shell"""
    out = {}
    for game, rows in sorted(PROJ.items()):
        setup_name = rows[0][1]
        first = None
        for stock, pst in rows:
            text, pak = effective(stock)
            if text is None:
                raise SystemExit("stock projectile not found: %s" % stock)
            text = text.replace("\r\n", "\n")
            pre, setup, post = split_setup(text)
            path = re.search(r"(?mi)^\s*path\s+(\S+)", setup).group(1)
            if re.search(r"(?mi)^\s*\$include", pre + post):
                raise SystemExit("%s: $include lines - extend gen_disc_stubs before stubbing it" % stock)
            if first is None:
                first = setup
                out["models/projectiles/byo/setup/%s.txt" % setup_name] = (
                    HEADER + "Shipped SETUP of the %s disc rocket stubs: the stock look\n" % game
                    + "// (effective copy of %s: %s). A converted disc guns pak overrides it with the disc mesh.\n"
                    % (stock, pak) + setup + "\n")
            elif setup != first:
                raise SystemExit("%s: its setup differs from %s - give it its own setup" % (stock, rows[0][0]))
            out["models/projectiles/byo/%s.tik" % pst] = (
                "TIKI\n" + HEADER + "Shipped projectile STUB: %s (effective copy: %s) on an\n" % (stock, pak)
                + "// included setup, which a converted disc guns pak overrides with the disc's own rocket mesh.\n"
                + "$include models/projectiles/byo/setup/%s.txt\n$path %s\n" % (setup_name, path) + post)
    return out


# [discguns unlock 2026-11-16] the loadout's disc-variant fids (PLAN.md section 6): 60 = Frontline, 70.. = European Assault (a
# second EA variant of the same base gun takes 71). A NEW gun (opts "body", e.g. the Sten Mk II(S)) is its own roster weapon,
# not a variant, and is not in this table.
DISC_GAMES = {"fl": (60, "Medal of Honor: Frontline", "FRONTLINE"), "ea": (70, "Medal of Honor: European Assault", "EUROPEAN ASSAULT")}
# [discguns ship 2026-11-22] a second variant of the same base gun gets its own chip name (gen_finish_ui.DISC must agree)
DISC_FIDNAME = {71: "EUROPEAN ASSAULT M9"}


def disc_table():
    """coop_mod/loadoutdisc.scr: level.coop_skinGive[<base give>][<fid>] = the stub, + the per-fid game key and titles, read by
    loadoutpick.scr (loadout_finish / loadout_finResolve / loadout_discOwned). CRLF like the other coop_mod tables."""
    L = ["//GENERATED by docs/tools/gen_disc_stubs.py - do not edit. The bring-your-own-disc gun variants: fids 60-79 of the",
         "//loadout finish slots (60 = Frontline, 70+ = European Assault). Each is the base gun's SHIPPED stub; only a player whose",
         "//PC converted that disc (userinfo \"byo\" carries guns_fl / guns_ea - engine CL_ByoInit) is given it, and only that",
         "//player's own client draws the disc mesh. Run after loadoutskins.scr::skin_init (it owns level.coop_skinGive).",
         "disc_init:{",
         "\tif( level.coop_discN != NIL ){ end }"]
    rows, used, new = [], {}, []
    for row in STUBS:
        stub, base = row[:2]
        opts = row[4] if len(row) > 4 else {}
        if opts.get("off"):
            continue
        if opts.get("new"):
            # [discguns ship 2026-11-22] a NEW disc gun is a roster weapon (loadoutroster.scr) whose UNLOCK is the disc:
            # loadoutpick.scr loadout_isUnlocked grants it only to a player whose userinfo "byo" carries guns_<game>
            new.append('\tlevel.coop_discGun["models/weapons/byo/%s.tik"] = "%s"' % (stub, stub.rsplit("_", 1)[1].rstrip("0123456789")))
            continue
        g = stub.rsplit("_", 1)[1].rstrip("0123456789")      # bazooka_ea2 -> ea
        fid0 = DISC_GAMES[g][0]
        give = "models/weapons/%s.tik" % base
        fid = fid0 + used.get((give, g), 0)
        used[(give, g)] = used.get((give, g), 0) + 1
        assert 60 <= fid <= 79, (stub, fid)
        rows.append('\tlevel.coop_skinGive["%s"][%d] = "models/weapons/byo/%s.tik"' % (give, fid, stub))
    L.append("\tlevel.coop_discN = %d" % len(rows))
    for g, (fid0, title, chip) in sorted(DISC_GAMES.items(), key=lambda kv: kv[1][0]):
        for f in range(fid0, fid0 + 10):
            if any(('][%d] =' % f) in r for r in rows):
                L += ['\tlevel.coop_discGame[%d] = "%s"' % (f, g), '\tlevel.coop_discTitle[%d] = "%s"' % (f, title),
                      '\tlevel.coop_skinFinName[%d] = "%s"' % (f, DISC_FIDNAME.get(f, chip))]
    L += rows + new + ["}end", ""]
    return "\r\n".join(L)


# [gunsync 2026-12-03] ONE SOUND NAME PER RELOAD ROW. A base body plays one reload alias at the entry of up to nine rows (hip /
# aimed, loaded / empty, calm / stress `_s` / mishap `_m`), and a converted disc gun can only override an alias, never a
# row (a TIKI anim block defined twice is not a reliable override, bug-11963). So the body names each reload row's sound
# `<alias>_g<row code>[_s|_m]` (frontline/flgunrl.row_alias: reload r, reload_empty e, reload_ads_empty ae,
# reload_ads_loaded al) and defines every such name in its init client block with the stock clip behind the old alias:
# the stub sounds exactly as before, and a converted tik's own aliascache of the same name (read first) wins, timed to
# that row's frames. `_s` / `_m` stay behind a `_` because the engine's random pick takes every alias that goes on from
# the name with anything else.
ROW_RX = re.compile(r"^reload(_ads)?(_empty|_loaded)?(_s|_m)?$")
ROW_MAPS = 'always maps "m e t dm lib obj train c b"'


def row_alias(alias, row):
    m = ROW_RX.match(row)
    code = "".join(t[1] for t in (m.group(1), m.group(2)) if t) or "r"
    return "%s_g%s%s" % (alias, code, m.group(3) or "")


_UBER = None


def uber_defs(alias):
    """the effective ubersound aliascache lines of `alias` (and of numbered random takes alias1..): [(name, wav, parms)]"""
    global _UBER
    if _UBER is None:
        effective("x")
        _UBER = []
        for low, (p, n) in sorted(_IDX.items()):
            if low.startswith("ubersound/") and low.endswith(".scr"):
                _UBER += zipfile.ZipFile(p).read(n).decode("latin-1").splitlines()
    rx = re.compile(r"(?i)^\s*aliascache\s+(%s\d*)\s+(\S+)\s+soundparms\s+((?:\S+\s+){6}\S+)(.*)$" % re.escape(alias))
    hits = {}
    for ln in _UBER:
        m = rx.match(ln.split("//")[0])
        if m:
            dm = re.search(r'maps\s+"[^"]*\bdm\b', m.group(4)) is not None
            # the multiplayer definition (maps "... dm ...") wins over the single-player one; else the last one read
            if m.group(1).lower() not in hits or dm or not hits[m.group(1).lower()][3]:
                hits[m.group(1).lower()] = (m.group(1), m.group(2), " ".join(m.group(3).split()), dm)
    return [h[:3] for _k, h in sorted(hits.items())]


def row_sounds(body):
    """-> (body with every reload row's entry sound renamed per row, [aliascache lines for the new names])"""
    spans = []
    for m in re.finditer(r"(?m)^[ \t]*(\w+)[ \t]+\S+\.skc[^\n]*\n\s*\{", body):
        if not ROW_RX.match(m.group(1)):
            continue
        i, depth = m.end() - 1, 0
        for j in range(i, len(body)):
            if body[j] == "{":
                depth += 1
            elif body[j] == "}":
                depth -= 1
                if depth == 0:
                    break
        spans.append((m.end(), j, m.group(1)))
    new, lines, last, done = [], [], 0, {}
    for a, b, row in spans:
        blk = body[a:b]

        def sub(mm, row=row):
            alias = mm.group(2)
            na = row_alias(alias, row)
            if len(na) >= 40:
                raise SystemExit("row alias too long (MAX_ALIAS_NAME_LENGTH 40): %s" % na)
            done.setdefault(na, alias)
            return mm.group(1) + na
        blk = re.sub(r"(?mi)^([^/\n]*\bentry\s+sound\s+)(\S+)", sub, blk)
        new += [body[last:a], blk]
        last = b
    new.append(body[last:])
    body2 = "".join(new)
    for na, alias in sorted(done.items()):
        local = re.findall(r"(?mi)^[^/\n]*\baliascache\s+(%s\d*)\s+(\S+)\s+soundparms\s+((?:\S+\s+){6}\S+)" % re.escape(alias),
                           body)
        defs = [(n, w, " ".join(p.split())) for n, w, p in local] or uber_defs(alias)
        if not defs:
            raise SystemExit("row alias %s: no definition of %s in the body or ubersound" % (na, alias))
        for n, w, p in defs:
            lines.append("\t\taliascache %s%s %s soundparms %s loaded %s // [gunsync] %s on this row" % (
                na, n[len(alias):], w, p, ROW_MAPS, n))
    return body2, lines


# [flsnd 2026-12-06, user decision 3, FL FIDELITY SX20] the disc's weapon-switch sound (GunBnk module 10, set 0xa98,
# picked by the selected weapon's ammo type: pistol / rifle / grenade / MG). MOHAA has no switch sound: the body's `raise`
# anim (Sentient::ActivateWeapon -> SetWeaponAnim("raise"), the player's draw; the AI carry their own gun tiks) plays this
# alias, which ONLY a converted disc pak defines with the disc clip (flgunfit SOUNDS, read before this body). The body's
# own definition is a silent fallback (volume 0) so the shipped stub stays as quiet as the base gun and never logs a
# missing alias.
RAISE = {
    "colt45": "fl_colt45_snd_raise",
    "p38": "fl_p38_snd_raise",
    "silencedpistol": "fl_silpis_snd_raise",
    "m1_garand": "fl_m1_snd_raise",
    "springfield": "fl_spring_snd_raise",
    "g43": "fl_g43_snd_raise",
    "shotgun": "fl_shotgun_snd_raise",
    "thompsonsmg": "fl_thompson_snd_raise",
    "mp40": "fl_mp40_snd_raise",
    "mp44": "fl_mp44_snd_raise",
    "bar": "fl_bar_snd_raise",
    "m2frag_grenade_sp_start": "fl_m2frag_snd_raise",
    "steilhandgranate_start": "fl_stick_snd_raise",
    "bazooka": "fl_bazooka_snd_raise",
    "panzerschreck": "fl_panzer_snd_raise",
}
RAISE_FALLBACK = "sound/weapons/foley/M1_Ping.WAV"


def raise_sound(body, alias):
    """the body with a `raise` anim (the idle's .skc when the base has none) that plays alias at its start, and alias's
    silent fallback definition in the init client block"""
    nl = "\r\n" if "\r\n" in body else "\n"
    b = body.replace("\r\n", "\n")
    fb = "\t\taliascache %s %s soundparms 0.0 0.0 1.0 0.0 160 1000 item loaded %s // [flsnd SX20] silent fallback: " \
         "a converted disc pak defines the disc's switch sound first" % (alias, RAISE_FALLBACK, ROW_MAPS)
    cut = re.search(r"(?mi)^\s*animations\b", b)
    head = b[:cut.start()]
    m = re.search(r"(?mi)^[ \t]*client\s*\{[ \t]*\n", head)
    if m:
        b = b[:m.end()] + fb + "\n" + b[m.end():]
    else:
        m = re.search(r"(?mi)^[ \t]*server\s*\{", head)
        if not m:
            raise SystemExit("raise sound: no init server block")
        i, depth = m.end() - 1, 0
        for j in range(i, len(head)):
            depth += {"{": 1, "}": -1}.get(head[j], 0)
            if depth == 0:
                break
        e = head.index("\n", j) + 1
        b = b[:e] + "\tclient\n\t{\n" + fb + "\n\t}\n" + b[e:]
    cut = re.search(r"(?mi)^\s*animations\b", b)
    snd = "\t\tclient\n\t\t{\n\t\t\tenter sound %s item // [flsnd SX20] the disc's weapon-switch sound\n\t\t}\n" % alias
    r = re.compile(r"(?mi)^[ \t]*raise[ \t]+\S+\.skc[^\n]*\n")
    m = r.search(b, cut.end())
    if m:
        m2 = re.match(r"[ \t]*\{[ \t]*\n", b[m.end():])
        if m2:
            k = m.end() + m2.end()
            b = b[:k] + snd + b[k:]
        else:
            b = b[:m.end()] + "\t{\n" + snd + "\t}\n" + b[m.end():]
    else:
        m = re.compile(r"(?mi)^[ \t]*idle[ \t]+(\S+\.skc)[^\n]*\n").search(b, cut.end())
        if not m:
            raise SystemExit("raise sound: no idle anim")
        if re.match(r"\s*\{", b[m.end():]):
            raise SystemExit("raise sound: the idle anim has a block - extend raise_sound")
        b = b[:m.end()] + "\traise\t\t%s\t// [flsnd SX20] MOHAA's gun has no raise anim: the idle pose, for the sound\n" \
            "\t{\n%s\t}\n" % (m.group(1), snd) + b[m.end():]
    return b.replace("\n", nl)


# [flsnd 2026-12-06, FIDELITY SX26, xemu trace xt/ev32] the melee: R3 puts Player.cbs in state 7 (anim 8007, any gun but
# the grenades), and 20 ticks in (0.33 s, the hit) it sends GunBnk module 1 event 32 (0x29fd1) = body set 0x2c2 index 31,
# a 0.8 s clip. MOHAA's melee is the gun's `secondaryfire` anim (`entry shoot secondary`: the hit lands at its entry), so
# the sound goes at that entry. As RAISE: the converted disc pak defines the alias first, the body a silent fallback.
# Only the Frontline player guns whose base has a melee (the Springfield / G43 / launchers have none in MOHAA)
BASH = {
    "colt45": "fl_colt45_snd_bash",
    "p38": "fl_p38_snd_bash",
    "silencedpistol": "fl_silpis_snd_bash",
    "m1_garand": "fl_m1_snd_bash",
    "shotgun": "fl_shotgun_snd_bash",
    "thompsonsmg": "fl_thompson_snd_bash",
    "mp40": "fl_mp40_snd_bash",
    "mp44": "fl_mp44_snd_bash",
    "bar": "fl_bar_snd_bash",
}


def bash_sound(body, alias):
    """the body's secondaryfire anim plays alias at its entry; alias's silent fallback in the init client block"""
    nl = "\r\n" if "\r\n" in body else "\n"
    b = body.replace("\r\n", "\n")
    fb = "\t\taliascache %s %s soundparms 0.0 0.0 1.0 0.0 160 1000 item loaded %s // [flsnd SX26] silent fallback: " \
         "a converted disc pak defines the disc's melee sound first" % (alias, RAISE_FALLBACK, ROW_MAPS)
    cut = re.search(r"(?mi)^\s*animations\b", b)
    m = re.search(r"(?mi)^[ \t]*client\s*\{[ \t]*\n", b[:cut.start()])
    if not m:
        raise SystemExit("bash sound: no init client block (raise_sound runs first and makes one)")
    b = b[:m.end()] + fb + "\n" + b[m.end():]
    cut = re.search(r"(?mi)^\s*animations\b", b)
    m = re.compile(r"(?mi)^[ \t]*secondaryfire[ \t]+\S+\.skc[^\n]*\n[ \t]*\{[ \t]*\n").search(b, cut.end())
    if not m:
        raise SystemExit("bash sound: no secondaryfire anim with a block")
    snd = "\t\tclient\n\t\t{\n\t\t\tentry sound %s item // [flsnd SX26] the disc's melee sound\n\t\t}\n" % alias
    b = b[:m.end()] + snd + b[m.end():]
    return b.replace("\n", nl)


def add_client_lines(body, lines):
    """the lines at the top of the body's init { client { } } block (the first client block before `animations`)"""
    if not lines:
        return body
    cut = re.search(r"(?mi)^\s*animations\b", body)
    head = body[:cut.start()] if cut else body
    m = re.search(r"(?mi)^\s*client\s*\{[ \t]*\r?\n", head)
    if not m:
        raise SystemExit("row sounds: no init client block")
    return body[:m.end()] + "\t\t// [gunsync] one sound per reload row (gen_disc_stubs.row_sounds): the stock clip\n" + \
        "\n".join(lines) + "\n" + body[m.end():]


def main(mode):
    out = outputs()
    bad = 0
    for rel, txt in sorted(out.items()):
        p = os.path.join(MOD, rel.replace("/", os.sep))
        old = io.open(p, encoding="latin-1", newline="").read() if os.path.exists(p) else None
        if mode == "check":
            # line endings do not count: a core.autocrlf checkout holds CRLF copies of what git stores as LF, and the
            # bodies carry CRLF text read out of the checked-out base tiks (int102: 118 of 119 read STALE, all CRLF only)
            if old is None or old.replace("\r\n", "\n") != txt.replace("\r\n", "\n"):
                print("STALE", rel)
                bad += 1
        elif old != txt:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            io.open(p, "w", encoding="latin-1", newline="\n").write(txt)
            print("wrote", rel)
    if mode == "check":
        print("gen_disc_stubs check: %d stale of %d" % (bad, len(out)))
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "check"))
