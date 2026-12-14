"""eacptfx.py - the three level-art shaders of European Assault with a composite of their own (eacore.FX_SHADERS).

Decoded from the disc's EAGLRM.O (Xbox vertex programs + register combiners, full-detail permutation 3):
  Moh4_Cpt_SubAlphaEnvMap "wet"     dest - T1.rgb * T1.a * v.a + T3.rgb * T2.a * C0.a * v.a      (dark wet smears in the snow)
                                    T3 uv = 0.875 * (V.x, V.z), V = unit vector eye -> vertex
  Moh4_Cpt_Texture1AlphaMap "flick" dest + 2 * v.rgb * T2.rgb * T1.a * v.a                       (firelight cards)
  Moh3_Cpt_Falloff_Texture1 "beam"  dest + 2 * v.rgb * T1.rgb * T1.a * v.a * max(0, N.E)^3       (light beams)
id Tech 3 has no subtracting blend: dest - S is written as dest * (1 - S / m), m = the brightness of the ground under the
vertex (equal where dest = m). The reflection is exact: stock tcGen environment on a flat patch is
(0.5 + V.y / 2, 0.5 - |V.z| / 2), and the tcMod below turns that into 0.875 * (V.y, V.z) - the original's with the map's
x and y exchanged."""
import math
import struct
STEP = 1.12         # the ground brightness under a smear, in steps of 12 %: one image per step. The village ground is
                    # 0.05-0.35 and S reaches 0.32, so S / m passes 1 (the original clamps at black): a vertex-alpha split of
                    # S and 1 / m would clip at the wrong place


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


def step_of(m):
    return int(round(math.log(max(0.04, min(1.0, m)) / 0.04) / math.log(STEP)))


def bucket(m, ground, stats):
    """the wet draw's own tex key: <key>.<brightness step of the ground under it>"""
    v = m["verts"]; pts = list(v)
    for a, b, c in m["tris"]:
        pts.append(tuple((v[a][k] + v[b][k] + v[c][k]) / 3.0 for k in range(3)))
    ok = [x for x in (ground.at(p) for p in pts) if x]
    if not ok:
        stats["wet_no_ground"] = stats.get("wet_no_ground", 0) + 1
    mid = sum(ok) / len(ok) if ok else 0.12
    stats.setdefault("wet_ground", []).append(round(mid, 3))
    return "%s.%d" % (m["tex"], step_of(mid))


def _tga(flconvert_tga, w, h, rows):
    return flconvert_tga(w, h, bytes(rows))


def shader(key, names, tex, name, files, tga_bytes, env_alpha=1.0):
    """-> the shader text for tex key `key`; writes its images into files"""
    kind, _, st = key.split("#")[1].partition(".")
    head = name + "\n{\n\tsurfaceparm nolightmap\n\tsurfaceparm trans\n\tsurfaceparm nonsolid\n"
    if kind == "wet":
        s, a, e = (tex(n) for n in names[:3])
        px = s["rgba"]; out = bytearray()
        for i in range(0, len(px), 4):
            v = (px[i] + px[i + 1] + px[i + 2]) / 3.0 * px[i + 3] / 255.0
            out += bytes((0, 0, 0, min(255, int(round(v / (0.04 * STEP ** int(st)))))))
        files[name + ".tga"] = _tga(tga_bytes, s["w"], s["h"], out)
        px = a["rgba"]; out = bytearray()
        for i in range(0, len(px), 4):
            v = min(255, int(round(px[i + 3] * env_alpha)))
            out += bytes((v, v, v, 255))
        files[name + "_m.tga"] = _tga(tga_bytes, a["w"], a["h"], out)
        files[name + "_e.tga"] = _tga(tga_bytes, e["w"], e["h"], e["rgba"])
        return (head + "\tpolygonOffset\n\tcull none\n"
                + f"\t{{\n\t\tclampmap {name}.tga\n\t\tblendFunc blend\n\t\trgbGen identity\n\t}}\n"
                + f"\t{{\n\t\tclampmap {name}_m.tga\n\t\tblendFunc add\n\t\trgbGen identityLighting\n\t\tnextBundle\n"
                + f"\t\tmap {name}_e.tga\n\t\ttcGen environment\n\t\ttcMod transform 1.75 0 0 1.75 -0.875 -0.875\n\t}}\n}}\n")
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
        return (head + f"\tcull none\n\t{{\n\t\tanimMap {n * rate / 1000.0 * 30:.2f} {' '.join(seq)}\n"
                "\t\tblendFunc add\n\t\trgbGen vertex\n\t}\n}\n")
    t = tex(names[0]); px = t["rgba"]; out = bytearray()
    for i in range(0, len(px), 4):
        al = px[i + 3] / 255.0
        out += bytes(int(round(px[i + k] * al)) for k in range(3)) + b"\xff"
    files[name + ".tga"] = _tga(tga_bytes, t["w"], t["h"], out)
    # max(0, N.E)^3 on MOHAA's alphaGen dot (squared): 1.25 x^2 - 0.25 has the cube's value at 1 and its integral (0.24 for 0.25).
    # Culled as on the disc (SetCullEnable=true, its own winding)
    return (head + f"\t{{\n\t\tmap {name}.tga\n\t\tblendFunc GL_SRC_ALPHA GL_ONE\n\t\trgbGen vertex\n"
            "\t\talphaGen dot -0.25 1\n\t}\n}\n")


class Ground:
    """brightness (0..1, the original's own texture mean x vertex light) of the opaque level art under a point, metres"""
    CELL = 2.0

    def __init__(self, meshes, tex, tex2, white):
        self.g, mean = {}, {}

        def lum(t):
            px = t["rgba"]; n = len(px) // 4
            return sum(px[0::4]) / n / 255.0, sum(px[1::4]) / n / 255.0, sum(px[2::4]) / n / 255.0
        for m in meshes:
            k = m["tex"]
            if not k or "#" in k or not m["tris"]:
                continue
            if k not in mean:
                a, b = tex(k), (tex2(k) if "+" in k else None)
                mean[k] = (lum(a), lum(b) if b else None) if a and a["rgba"] else None
            if not mean[k]:
                continue
            for t in m["tris"]:
                P = [m["verts"][i] for i in t]
                d = (P[1][0] - P[0][0]) * (P[2][1] - P[0][1]) - (P[2][0] - P[0][0]) * (P[1][1] - P[0][1])
                if abs(d) < 1e-6:
                    continue
                C = [tuple(white) + (c[3],) if c[0] == c[1] == c[2] == 255 else c for c in (m["cols"][i] for i in t)]
                r = (P, d, C, mean[k])
                x0, x1 = min(p[0] for p in P), max(p[0] for p in P); y0, y1 = min(p[1] for p in P), max(p[1] for p in P)
                for i in range(int(x0 // self.CELL), int(x1 // self.CELL) + 1):
                    for j in range(int(y0 // self.CELL), int(y1 // self.CELL) + 1):
                        self.g.setdefault((i, j), []).append(r)

    def at(self, p, reach=0.4):
        best = None
        for P, d, C, (m1, m2) in self.g.get((int(p[0] // self.CELL), int(p[1] // self.CELL)), ()):
            b = ((p[0] - P[0][0]) * (P[2][1] - P[0][1]) - (P[2][0] - P[0][0]) * (p[1] - P[0][1])) / d
            c = ((P[1][0] - P[0][0]) * (p[1] - P[0][1]) - (p[0] - P[0][0]) * (P[1][1] - P[0][1])) / d
            a = 1 - b - c
            if min(a, b, c) < -0.02:
                continue
            dz = abs(a * P[0][2] + b * P[1][2] + c * P[2][2] - p[2])
            if dz > reach or (best and dz >= best[0]):
                continue
            col = [a * C[0][k] + b * C[1][k] + c * C[2][k] for k in range(4)]; w = col[3] / 255.0 if m2 else 0.0
            v = sum(col[k] / 255.0 * (m1[k] * (1 - w) + (m2[k] * w if m2 else 0.0)) for k in range(3)) / 3.0
            best = (dz, v)
        return best[1] if best else None


def vertex_colours(m, names, tex):
    """the draw's vertex colours for its shader"""
    kind = m["tex"].split("#")[1].split(".")[0]
    if kind == "wet":
        return m["cols"]            # white, opaque on every 1_11 patch
    if kind == "flick":
        return [tuple(int(round(c[k] * c[3] / 255.0)) for k in range(3)) + (255,) for c in m["cols"]]
    return [tuple(c[:3]) + (c[3],) for c in m["cols"]]
