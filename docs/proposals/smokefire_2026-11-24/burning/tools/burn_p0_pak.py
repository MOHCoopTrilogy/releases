"""burn_p0_pak.py - Phase 0 TEST pak for the burning-soldier plan (../../BURNING.md). Never shipped.

    python -I burn_p0_pak.py [out.pk3]     default H:/hzm_work/burning/paks/zzzzzzzzzzzzzzzz_burn_p0.pk3

Builds, from the DEPLOYED paks (read only):
  - models/human/new_generic_human.tik   = the winning deployed copy + one $include of the burn anim pack (CRLF kept)
  - models/human/animation/scripted/coop_burning.tik   the four unaliased / map-only clips under burn_* aliases
  - models/human/german_wehrmact_soldier.tik + heads/german_young_heads.tik   every 4-skin surface gets skins 4-7 =
    <base>_char (the one-step char family on the skin4 bit)
  - scripts/zz_coop_burn_p0.shader   <base>_char = the base shader's body + a multiply char overlay stage
  - textures/coop/burn/char_overlay.tga   procedural char multiply map (generated here, no external art)
  - global/burn_p0.scr   spawn a German at the sf_run look target and play / char / ignite him (cvar driven)
"""
import glob, io, os, re, sys, zipfile
import numpy as np
from PIL import Image

GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"H:\hzm_work\burning\paks\zzzzzzzzzzzzzzzz_burn_p0.pk3"
PAKS = []
for d in ("main", "mainta", "maintt"):
    PAKS += sorted(glob.glob(os.path.join(GOG, d, "*.pk3")), key=lambda p: os.path.basename(p).lower())


def read_last(name):
    """the copy that wins at runtime: last pak (dir order, then name order) holding it"""
    got = None
    for p in PAKS:
        try:
            z = zipfile.ZipFile(p)
        except zipfile.BadZipFile:
            continue
        for n in z.namelist():
            if n.lower() == name.lower():
                got = (p, z.read(n))
    if got is None:
        raise SystemExit("missing " + name)
    return got


# ---- shader bodies (last definition wins, like the engine's override order) ----
SHADERS = {}
for p in PAKS:
    try:
        z = zipfile.ZipFile(p)
    except zipfile.BadZipFile:
        continue
    for n in z.namelist():
        if not n.lower().endswith(".shader"):
            continue
        t = re.sub(r"//[^\n]*", "", z.read(n).decode("latin-1"))
        i = 0
        while True:
            m = re.compile(r"([^\s{}]+)\s*\{").search(t, i)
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
            SHADERS[m.group(1).lower()] = t[m.end():j]
            i = j + 1

OVERLAY = "textures/coop/burn/char_overlay"
STAGE = ("\t{\r\n\t\tmap %s.tga\r\n\t\tblendFunc GL_DST_COLOR GL_ZERO\r\n\t\trgbGen identity\r\n\t}\r\n" % OVERLAY)


def char_shader(base):
    body = SHADERS.get(base.lower())
    if body is None:      # a bare texture name used as a shader
        body = "\r\n\t{\r\n\t\tmap %s\r\n\t\trgbGen lightingSpherical\r\n\t}\r\n" % base
    body = body.replace("\n", "\r\n").replace("\r\r\n", "\r\n").rstrip() + "\r\n"
    return "%s_char\r\n{%s%s}\r\n\r\n" % (base, body, STAGE)


def add_char_skins(text, bases):
    """every run of exactly 4 consecutive `surface X shader ...` lines for one X gains 4 `<first>_char` lines"""
    eol = "\r\n" if "\r\n" in text else "\n"     # keep the file's own line endings (bug-259)
    lines = text.split(eol)
    out, i = [], 0
    rx = re.compile(r"^(\s*)surface\s+(\S+)\s+shader\s+(\S+)")
    while i < len(lines):
        m = rx.match(lines[i])
        if not m:
            out.append(lines[i]); i += 1; continue
        run = [lines[i]]
        k = i + 1
        while k < len(lines):
            m2 = rx.match(lines[k])
            if not m2 or m2.group(2) != m.group(2):
                break
            run.append(lines[k]); k += 1
        out += run
        if len(run) <= 4:     # gear surfaces (1-3 skins) are padded with their clean skin first
            b = m.group(3)
            bases.add(b)
            for _ in range(4 - len(run)):
                out.append("%ssurface %s shader %s	// HZM coop burn P0 - clean pad to index 3" % (m.group(1), m.group(2), b))
            for _ in range(4):
                out.append("%ssurface %s shader %s_char\t// HZM coop burn P0 - char family (skin4)" % (m.group(1), m.group(2), b))
        i = k
    return eol.join(out)


def overlay_tga():
    rng = np.random.default_rng(7)
    n = 256
    acc = np.zeros((n, n))
    for o in range(1, 7):                              # tileable value-noise fbm
        g = 2 ** o
        v = rng.random((g, g))
        up = np.kron(v, np.ones((n // g, n // g)))
        up = (up + np.roll(up, n // g // 2, 0) + np.roll(up, n // g // 2, 1) + np.roll(np.roll(up, n // g // 2, 0), n // g // 2, 1)) / 4
        acc += up / (o ** 1.1)
    acc = (acc - acc.min()) / (acc.max() - acc.min())
    v = 0.22 + 0.50 * acc ** 1.3                      # soot with scorched patches; cloth detail still reads through
    rgb = np.stack([v * 1.00, v * 0.90, v * 0.80], -1)  # slightly warm, never orange (multiply can only darken)
    img = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB")
    b = io.BytesIO()
    img.save(b, "TGA")
    return b.getvalue()


ANIMPACK = "\r\n".join([
    "// HZM coop burn P0 - the burning-soldier clips (BURNING.md 1b). Retail clips, aliased for every actor model.",
    "animations",
    "{",
    "\t$path models/human/animation",
    "\tburn_death_fire\tdeaths/death_fire.skc",
    "\tburn_writhe\tscripted/e1l1/A_11_writhing_idle.skc",
    "\tburn_panic\tscripted/e2L1/A_21_passenger1_panic.skc",
    "\tburn_diveroll\tscripted/T2L4/24A207_DiveRoll.skc",
    "}", ""])

SCR = r"""// burn_p0.scr - Phase 0 test overlay (private client only; sf_run.py drives it with cvars)
spawn:
	if(level.burn_a != NIL && level.burn_a != NULL){ level.burn_a remove }
	if(level.burn_f != NIL && level.burn_f != NULL){ level.burn_f remove }
	waitframe
	local.x = int( getcvar "sf_lx" )
	local.y = int( getcvar "sf_ly" )
	local.gz = int( getcvar "sf_gz" )
	local.g = trace ( local.x local.y ( local.gz + 600 ) ) ( local.x local.y ( local.gz - 1200 ) ) 1
	local.os = local.x + " " + local.y + " " + ( local.g[2] + 1 )
	local.a = spawn models/human/german_wehrmact_soldier.tik "origin" local.os
	level.burn_a = local.a
	local.a.flags["coop_sceneActor"] = 1
	local.a.no_idle = 1
	waitframe
	local.yaw = float( getcvar "burn_yaw" )
	local.a.angles = ( 0 local.yaw 0 )
	local.a.enableEnemy = 0
	local.a nolongpain 1
	if( getcvar "burn_char" == "1" ){ local.a surface "all" "+skin4" }
	if( getcvar "burn_flame" == "1" ){
		local.fm = "models/emitters/" + ( getcvar "burn_fmodel" ) + ".tik"
		if( getcvar "burn_fmode" == "direct" ){
			local.f = spawn local.fm
		}else{
			local.f = spawn script_model
			local.f model local.fm
		}
		waitframe
		local.f notsolid
		if( getcvar "burn_fmode" != "plain" ){ local.f rendereffects "+dontdraw" }
		local.f anim start
		local.f attach local.a "Bip01 Spine1" 0 ( 0 0 0 )
		level.burn_f = local.f
		if( getcvar "burn_limbs" == "1" ){
			local.l1 = spawn script_model
			local.l1 model "models/emitters/coop_burn_limb.tik"
			local.l2 = spawn script_model
			local.l2 model "models/emitters/coop_burn_limb.tik"
			waitframe
			local.l1 notsolid
			local.l2 notsolid
			local.l1 rendereffects "+dontdraw"
			local.l2 rendereffects "+dontdraw"
			local.l1 anim start
			local.l2 anim start
			local.l1 attach local.a "Bip01 R Forearm" 0 ( 0 0 0 )
			local.l2 attach local.a "Bip01 L Calf" 0 ( 0 0 0 )
		}
	}
	local.an = getcvar "burn_anim"
	println ( "^~^~^ BURNP0 spawn " + local.os + " anim " + local.an + " char " + ( getcvar "burn_char" ) )
	wait float( getcvar "burn_delay" )
	if( local.an != "" && local.an != "-" && local.a != NULL ){ local.a anim_scripted local.an }
end
"""


TORSO = """TIKI
// HZM coop burn P0 - flames on a burning man's torso (attached to Bip01 Spine1). Silent (bug-2313). TEST.
setup
{
	scale 1.0
	path models/fx/dummy
	skelmodel dummy3.skd
}
init
{
	server
	{
		classname effectentity
		notsolid
		rendereffects +dontdraw
	}
	client
	{
originemitter flame
		(
			spawnrate 20
			model cfx_flame.spr
			fadein 0.06
			fadedelay 0.22
			alpha 0.85
			life 0.5 0.2
			scale 0.075
			scalemin 0.11
			scalemax 0.19
			offset crandom 8 crandom 8 range -18 28
			randvel crandom 4 crandom 4 range 22 46
		)
originemitter embers
		(
			spawnrate 6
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
		)
originemitter smoke
		(
			spawnrate 3
			model cfx_puff.spr
			color 0.18 0.16 0.15
			alpha 0.45
			life 3.5 1.0
			scale 0.22
			scalerate 0.5
			offset crandom 5 crandom 5 range 20 34
			randvel crandom 6 crandom 6 range 30 55
			accel crandom 8 crandom 8 12
			fadein 0.3
			fadedelay 1.6
			spritegridlighting
		)
originemitter lt
		(
			firelight 1.0 0.5 0.18 260 0.22
			offset 0 0 10
		)
	}
}
animations
{
	idle dummy3.skc
	start dummy3.skc
	{
		client
		{
			enter emitteron flame
			enter emitteron embers
			enter emitteron smoke
			enter emitteron lt
		}
	}
	stop dummy3.skc
	{
		client
		{
			enter emitteroff flame
			enter emitteroff embers
			enter emitteroff smoke
			enter emitteroff lt
		}
	}
}
""".replace("\n", "\r\n")


def main():
    bases = set()
    files = {"models/emitters/coop_burn_torso.tik": TORSO.encode("ascii")}
    limb = (TORSO.replace("spawnrate 20", "spawnrate 9").replace("scalemin 0.11", "scalemin 0.06")
            .replace("scalemax 0.19", "scalemax 0.11").replace("range -18 28", "range -4 10")
            .replace("enter emitteron smoke", "// no smoke").replace("enter emitteron lt", "// no light"))
    files["models/emitters/coop_burn_limb.tik"] = limb.encode("ascii")
    # [smoke&fire fire-smooth, PLAN 6c] the shared EA fire system's body flames replace the cfx_flame ones above when
    # they have been generated (gen_eafire_tiks.py -> docs/tools/assets/fx/pak_fire); the torso keeps this light
    for nm in ("coop_burn_torso", "coop_burn_limb"):
        fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "tools", "assets", "fx",
                          "pak_fire", "models", "emitters", nm + ".tik")
        if os.path.exists(fp):
            files["models/emitters/%s.tik" % nm] = open(fp, "rb").read().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    for em in ("flame", "embers", "smoke", "lt"):          # P0 isolation: one emitter per tik
        t = TORSO
        for other in ("flame", "embers", "smoke", "lt"):
            if other != em:
                t = t.replace("enter emitteron " + other, "// emitter off: " + other)
        files["models/emitters/coop_burn_t_%s.tik" % em] = t.encode("ascii")
    p, b = read_last("models/human/new_generic_human.tik")
    t = b.decode("latin-1")
    anchor = "$include models/human/animation/scripted/coop_wounded.tik"
    assert t.count(anchor) == 1, "anchor"
    eol = "\r\n" if "\r\n" in t else "\n"
    t = t.replace(anchor, anchor + eol + "\t$include models/human/animation/scripted/coop_burning.tik")
    files["models/human/new_generic_human.tik"] = t.encode("latin-1")
    print("generic human from", os.path.basename(p))
    files["models/human/animation/scripted/coop_burning.tik"] = ANIMPACK.encode("latin-1")
    for n in ("models/human/german_wehrmact_soldier.tik", "models/human/heads/german_young_heads.tik"):
        p, b = read_last(n)
        t = b.decode("latin-1")
        t2 = add_char_skins(t, bases)
        print(n, "from", os.path.basename(p), "char lines", t2.count("_char\t"))
        files[n] = t2.encode("latin-1")
    sh = "// HZM coop burn P0 - char family (BURNING.md 3d). Generated by burn_p0_pak.py. TEST ONLY.\r\n\r\n"
    missing = []
    for b_ in sorted(bases):
        if b_.lower() not in SHADERS:
            missing.append(b_)
        sh += char_shader(b_)
    files["scripts/zz_coop_burn_p0.shader"] = sh.encode("latin-1")
    files[OVERLAY + ".tga"] = overlay_tga()
    files["global/burn_p0.scr"] = SCR.replace("\r\n", "\n").encode("ascii")
    assert all(ord(c) < 128 for c in SCR), "non-ascii in script (T1)"
    print("char shaders", len(bases), "bare-texture bases", missing)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in sorted(files.items()):
            z.writestr(n, d)
    print("wrote", OUT, os.path.getsize(OUT))


main()
