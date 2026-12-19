"""eacptfx.py - the three level-art shaders of European Assault with a composite of their own (eacore.FX_SHADERS).

Decoded from the disc's EAGLRM.O (Xbox vertex programs + register combiners, full-detail permutation 3):
  Moh4_Cpt_SubAlphaEnvMap "wet"     dest - T1.rgb * T1.a * v.a + T3.rgb * T2.a * C0.a * v.a      (dark wet smears in the snow)
                                    T3 uv = 0.875 * (V.x, V.z), V = unit vector eye -> vertex
  Moh4_Cpt_Texture1AlphaMap "flick" dest + 2 * v.rgb * T2.rgb * T1.a * v.a                       (firelight cards)
  Moh3_Cpt_Falloff_Texture1 "beam"  dest + 2 * v.rgb * T1.rgb * T1.a * v.a * max(0, N.E)^3       (light beams)
Drawn exactly with three shader words of the ea-pass107-eng renderers (0.7.69): blendFunc subtract (dest - src.rgb * src.a,
clamped at black), tcGen hzmViewDir (V.x, V.z) and alphaGen hzmDistFade2 / hzmDotCube. v.a of the wet smears and firelight
cards is multiplied by the level cell's distance fade, clamp((far^2 - d^2) / (far^2 - near^2)), near 30 m, far 40 m: the
grid cells' values (DEFAULT.XBE 0x10a848 / 0x71990, read in RAM; cell 0, the far cell, has none)."""
import math
import struct
FADE = (30.0, 40.0)         # m, every grid cell of 1_11
# [eawire 108] the "2 *" of the flick and beam programs (register-combiner scale-by-two): a vertex colour cannot carry it
# (0..1), so the additive stage is drawn twice - exactly 2x, as on the disc. Both drew at half strength before (the beam
# measured 0.6x the disc, the firelight cards fainter). HELD at 1x (main 2026-12-19): the beam68 A/B read ~1.3x with 2x, inside
# no accept band yet; EA_CPT_X2=1 = the two-stage 2x draw (opt-in until a clean A/B accepts it)
import os as _os
X2 = 2 if _os.environ.get("EA_CPT_X2") == "1" else 1
U = 52.0                    # map units a metre


# Texture-matrix tracks (MatAnim). Header: f32 rate low, high (keys per 1/30 s), u32 0/1, u32 mode, 3 words, u32 matrix,
# u32 draw, u32 object, u32 nkeys at +0x28; then nkeys x 7 f32 (translate u, v, scale u, v, 0, 0, 0).
# Seen running in the emulator's RAM (the rows of the matrices the decoded draws hand to the vertex program).
FLICK_FRAMES = 16           # images per sweep of the noise strip (0 -> -0.5)
FLICK_PINGPONG = True       # mode 2
# [eapass 2026-12-14] the glowing strips (valves, embers: textures mkoh, wsPb) slide one texture width with a smoothstep
# in 20 keys at 0.15 keys per 1/30 s = 4.44 s: smoothstep(t) = t - 0.0962 sin(2 pi t) to 0.002
SLIDE = {"1_11": {"mkoh": 20 / (0.15 * 30), "wsPb": 20 / (0.15 * 30)}}


def slide_tcmod(level, key):
    T = SLIDE.get(level, {}).get(str(key).split("#")[0])
    return "\t\ttcMod scroll %.4f 0\n\t\ttcMod wavetrans sin 0 0.0962 0 %.4f\n" % (-1 / T, 1 / T) if T else ""


def flick_rate(cpt):
    """the rate of the cell's flicker track (two keys, 0 and -0.5 of the strip), in the file's first object"""
    i = -1
    while True:
        i = cpt.find(struct.pack("<2f", -0.5, 0.0), i + 1)
        if i < 0:
            raise ValueError("flicker track not found")
        h = i - 28 - 0x2c
        if h >= 0 and struct.unpack_from("<2I", cpt, h + 8) == (0, 2) and struct.unpack_from("<I", cpt, h + 0x28)[0] == 2:
            a, b = struct.unpack_from("<2f", cpt, h)
            return (a + b) / 2.0


def _tga(flconvert_tga, w, h, rows):
    return flconvert_tga(w, h, bytes(rows))


def shader(key, names, tex, name, files, tga_bytes, env_alpha=1.0):
    """-> the shader text for tex key `key`; writes its images into files"""
    kind, _, st = key.split("#")[1].partition(".")
    head = name + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n\tsurfaceparm nonsolid\n"
    fade = "\t\talphaGen hzmDistFade2 %g %g\n" % (FADE[0] * U, FADE[1] * U)
    if kind == "wet":
        s, a, e = (tex(n) for n in names[:3])
        files[name + ".tga"] = _tga(tga_bytes, s["w"], s["h"], s["rgba"])
        px = a["rgba"]; out = bytearray()
        for i in range(3, len(px), 4):
            out += bytes((255, 255, 255, min(255, int(round(px[i] * env_alpha)))))
        files[name + "_m.tga"] = _tga(tga_bytes, a["w"], a["h"], out)
        out = bytearray(e["rgba"]); out[3::4] = b"\xff" * (len(out) // 4)
        files[name + "_e.tga"] = _tga(tga_bytes, e["w"], e["h"], out)
        # no fog on either stage, as on the disc (the program has none). [eawire 2026-12-16] 'nofog' is a STAGE keyword in
        # both renderers (gl1 tr_shader.c ParseStage, gl2 the same); at shader level it was ignored with a warning
        return (head + "\tpolygonOffset\n\tcull none\n"
                + f"\t{{\n\t\tclampmap {name}.tga\n\t\tblendFunc subtract\n\t\trgbGen identityLighting\n{fade}\t\tnofog\n\t}}\n"
                + f"\t{{\n\t\tmap {name}_e.tga\n\t\tblendFunc alphaadd\n\t\trgbGen identityLighting\n{fade}\t\tnofog\n"
                + f"\t\ttcGen hzmViewDir\n\t\ttcMod scale 0.875 0.875\n\t\tnextBundle\n\t\tclampmap {name}_m.tga\n\t}}\n}}\n")
    if kind == "flick":
        # dest + 2 v.rgb * strip(u2 + track) * T1.a * v.a: the whole card lies on one column of the strip
        t, s = tex(names[0]), tex(names[1]); rate, col = (int(x) for x in st.split("."))
        n, W = FLICK_FRAMES, s["w"]; fr = []
        for j in range(n):
            x = (col - 0.5 * W * (j + 0.5) / n) % W - 0.5; i = int(math.floor(x)); f = x - i
            q = (s["rgba"][4 * (i % W)] * (1 - f) + s["rgba"][4 * ((i + 1) % W)] * f) / 255.0
            fr.append(f"{name}_{j}.tga")
            files[fr[-1]] = _tga(tga_bytes, t["w"], t["h"], b"".join(
                bytes((int(round(t["rgba"][k] * q)),) * 3) + b"\xff" for k in range(3, len(t["rgba"]), 4)))
        seq = fr + fr[::-1] if FLICK_PINGPONG else fr
        st1 = (f"\t{{\n\t\tanimMap {n * rate / 1000.0 * 30:.2f} {' '.join(seq)}\n"
               f"\t\tblendFunc alphaadd\n\t\trgbGen vertex\n{fade}\t}}\n")
        return head + "\tcull none\n" + st1 * X2 + "}\n"
    t = tex(names[0]); px = t["rgba"]; out = bytearray()
    for i in range(0, len(px), 4):
        al = px[i + 3] / 255.0
        out += bytes(int(round(px[i + k] * al)) for k in range(3)) + b"\xff"
    files[name + ".tga"] = _tga(tga_bytes, t["w"], t["h"], out)
    # Culled as on the disc (SetCullEnable=true, its own winding); its program has no distance fade
    st1 = f"\t{{\n\t\tmap {name}.tga\n\t\tblendFunc alphaadd\n\t\trgbGen vertex\n\t\talphaGen hzmDotCube\n\t}}\n"
    return head + st1 * X2 + "}\n"


def vertex_colours(m, names, tex):
    """the draw's vertex colours for its shader"""
    kind = m["tex"].split("#")[1].split(".")[0]
    if kind == "wet":
        return m["cols"]            # white, opaque on every 1_11 patch
    if kind == "flick":
        return [tuple(int(round(c[k] * c[3] / 255.0)) for k in range(3)) + (255,) for c in m["cols"]]
    # the stage's alpha is the cube: the vertex alpha goes into the colour (same product)
    return [tuple(int(round(c[k] * c[3] / 255.0)) for k in range(3)) + (255,) for c in m["cols"]]
