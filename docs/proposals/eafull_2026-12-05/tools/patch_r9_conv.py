"""eafull r9 (EA FIDELITY C334): the Panzer's running gear in the converter (eaprops._build_panzer).
- every wheel / sprocket the disc skins to its own joint (sub-meshes 2 and 3: 16 road wheels, 4 sprockets / idlers) goes
  onto its own JT_ROTATION bone under 'tank' (offset = the wheel's centre; no channel = the rest pose)
- one clip per wheel radius, ea_wheels_<n> (33 frames = 0..360 deg about the axle, map +y); its length in seconds is the
  circumference / 100 units, so the cgame drives every clip by distance / 100 alone
- the tread (sub-meshes 0 / 1, TREAD_LEFTShape / RIGHTShape) gets its own shader <pre>_tread with tcMod scroll at the
  sheet's 1.35 per metre, in the same 'distance / 100' clock (the cgame sets the hull's shaderTime from it)
EA_PZWHEELS=0 = the old hull (no wheel bones, no clips, plain tread)."""
import sys

P = r"H:\hzm_work\eafull\root\docs\tools\ea\eaprops.py"
s = open(P, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)


rep('''    "lift": 0.8,
}
''', '''    "lift": 0.8,
    # [eafull r9 2026-12-06] (EA FIDELITY C334) the running gear: sub-meshes whose vertices the disc skins to the wheel /
    # sprocket joints (JO_WHEEL_*: 2 = the four sprockets / idlers, 3 = the 16 road wheels) and the two tread loops
    # (0 / 1 = TREAD_LEFTShape / RIGHTShape: V runs round the loop, ~1.48 per metre); the sheet's tread scroll 1.35
    "wheels": (2, 3), "treads": (0, 1), "tread_scroll": 1.35,
}
''')

rep('''def write_skc(frametime, channels, frames, bounds, radius):''', '''def rot_bone(name, parent, off):
    """[eafull r9] an SKD v6 JT_ROTATION bone record: base data = the offset from its parent (+ pad 1, 1, 1), one
    channel '<name> rot' (none in a clip = the rest pose)"""
    ch = (name + " rot").encode() + b"\\0"
    end = 84 + 24 + len(ch)
    return (name.encode().ljust(32, b"\\0") + parent.encode().ljust(32, b"\\0") +
            struct.pack("<5i", 0, 84, 108, end, end) + struct.pack("<6f", off[0], off[1], off[2], 1.0, 1.0, 1.0) + ch)


def rodrigues(v, a, th):
    """v rotated by th radians about the unit axis a"""
    c, s_ = math.cos(th), math.sin(th)
    k = _cross(a, v)
    d = _dot(a, v)
    return tuple(v[i] * c + k[i] * s_ + a[i] * d * (1 - c) for i in range(3))


def write_skc(frametime, channels, frames, bounds, radius):''')

# the tread shader: a copy of the tread texture's own with tcMod scroll on each stage
rep('''    files["scripts/ea_%s_props.shader" % level] = "\\n".join(sh).encode()
''', '''    # [eafull r9] (C334) the intact hull's tread loops: their texture's shader + tcMod scroll (V, the loop direction) at
    # the sheet's rate per metre, in the cgame's clock (time = distance driven / 100 units; 52 units a metre)
    wheels_on = os.environ.get("EA_PZWHEELS", "1") != "0"
    tread_sh = None
    if wheels_on:
        tkey = (m["meshes"][PANZER["treads"][0]][3] or "").split("#")[0].strip("_").lower()
        for i_, t_ in enumerate(sh):
            if t_.startswith("%s_%s\\n" % (pre, tkey)):
                rate = PANZER["tread_scroll"] * 100.0 / PS
                tread_sh = "%s_%s_tread" % (pre, tkey)
                body = t_[len("%s_%s" % (pre, tkey)):]
                body = re.sub(r"(\\t\\tmap [^\\n]+\\n)", lambda mm: mm.group(1) + "\\t\\ttcMod scroll 0 %.4f\\n" % rate, body)
                sh.append(tread_sh + body)
                break
    files["scripts/ea_%s_props.shader" % level] = "\\n".join(sh).encode()
''')

rep('''    bb, bnames = skd_bones(sk["PanzerIV_w/PanzerIV_w_base"])
    ib = bnames.index("tank")
    hull_k = [k for k in PANZER["intact"]]''', '''    bb, bnames = skd_bones(sk["PanzerIV_w/PanzerIV_w_base"])
    ib = bnames.index("tank")
    # [eafull r9] (C334) one rotation bone per disc wheel joint (its vertices' centre), grouped by radius
    tank_fr = frame(SB, "tank")
    wheel_of, wheels = {}, []
    if wheels_on:
        grp = {}
        for k in PANZER["wheels"]:
            for j, p in enumerate(m["meshes"][k][0]):
                if db[k] is not None:
                    grp.setdefault(db[k][j], []).append(p)
        for b in sorted(grp):
            ps = grp[b]
            lo = [min(p[i] for p in ps) for i in range(3)]
            hi = [max(p[i] for p in ps) for i in range(3)]
            c = _add(to_map(tuple((lo[i] + hi[i]) / 2 for i in range(3)), PS), shift)
            wheel_of[b] = len(bnames) + len(wheels)
            wheels.append(("ea_wheel_%02d" % b, c, round((hi[2] - lo[2]) / 2, 2) * PS))
        for nm_, c, r_ in wheels:
            off_ = tuple(_dot(_sub(tuple(v / SB["scale"] for v in c), tuple(v / SB["scale"] for v in tank_fr[0])),
                              tank_fr[1][i]) for i in range(3))
            bb += rot_bone(nm_, "tank", off_)

    def hull_bone(k, j):
        if k in PANZER["wheels"] and db[k] is not None and db[k][j] in wheel_of:
            w = wheels[wheel_of[db[k][j]] - len(bnames)]
            return wheel_of[db[k][j]], (w[1], tank_fr[1]), SB["scale"]
        return ib, tank_fr, SB["scale"]
    hull_k = [k for k in PANZER["intact"]]''')

rep('''        lambda k, j: (ib, frame(SB, "tank"), SB["scale"]), "pz_hull",
        keep=lambda k, j: db[k] is None or db[k][j] not in turret_set)
    files["%s/panzer_base.skd" % mdir] = write_skd("ea_panzer_base", bb, len(bnames),
                                                    [(s[0], s[1], s[2]) for s in hull_surfs])''', '''        hull_bone, "pz_hull",
        keep=lambda k, j: db[k] is None or db[k][j] not in turret_set)
    files["%s/panzer_base.skd" % mdir] = write_skd("ea_panzer_base", bb, len(bnames) + len(wheels),
                                                    [(s[0], s[1], s[2]) for s in hull_surfs])
    # [eafull r9] (C334) the wheel clips: one per radius, one turn about the axle (map +y: forward travel along +x turns
    # the top forward), 33 frames (the last = the first), length = circumference / 100 s
    wheel_anims = []
    if wheels:
        allh = [v[0] for s_ in hull_surfs for v in s_[1]]
        hlo = tuple(min(v[i] for v in allh) / SB["scale"] - 8 for i in range(3))
        hhi = tuple(max(v[i] for v in allh) / SB["scale"] + 8 for i in range(3))
        hrad = math.sqrt(max(_dot(hlo, hlo), _dot(hhi, hhi)))
        axle = (0.0, 1.0, 0.0)
        pax = tank_fr[1]
        for n_, r_ in enumerate(sorted({w[2] for w in wheels})):
            names_ = [w[0] for w in wheels if w[2] == r_]
            frs = []
            for i in range(33):
                th = 2 * math.pi * i / 32
                ax_ = [rodrigues(pax[q], axle, th) for q in range(3)]
                lr = [[_dot(ax_[q], pax[u]) for u in range(3)] for q in range(3)]
                qq = rows_to_quat(lr)
                frs.append({nm_ + " rot": qq for nm_ in names_})
            fn = "ea_%s_wheels_%d.skc" % (level, n_)
            files["models/vehicles/PanzerIV_w/%s" % fn] = write_skc(2 * math.pi * r_ / 100.0 / 32, [nm_ + " rot" for nm_ in names_],
                                                                    frs, (hlo, hhi), hrad)
            wheel_anims.append("\\tea_wheels_%d\\t%s" % (n_, fn))''')

rep('''    tik["base"] = _retarget_tik(base_tik, mdir, "panzer_base.skd", surf_lines(hull_surfs), "models/vehicles/PanzerIV_w",''',
    '''    hull_lines = surf_lines(hull_surfs)
    if tread_sh:
        tr_names = {s_[0] for s_ in hull_surfs if int(s_[0].split("_")[2]) in PANZER["treads"]}
        hull_lines = [ln_.replace(" shader %s" % shader_of(m["meshes"][PANZER["treads"][0]][3]), " shader %s" % tread_sh)
                      if ln_.split()[1] in tr_names else ln_ for ln_ in hull_lines]
    base_t = base_tik
    if wheel_anims:
        base_t = re.sub(r"(?im)^(animations\\s*\\{[^\\n]*\\n)", lambda mm: mm.group(1) + "\\n".join(wheel_anims) + "\\n", base_t.replace("\\r\\n", "\\n"), count=1)
    tik["base"] = _retarget_tik(base_t, mdir, "panzer_base.skd", hull_lines, "models/vehicles/PanzerIV_w",''')

rep('''        "ring shift %.1f %.1f; trunnion %s muzzle %s)" % (level, len(hull_surfs), len(can_surfs), len(wr_surfs),''',
    '''        "ring shift %.1f %.1f; trunnion %s muzzle %s; wheel bones %d, clips %d, tread %s)" % (level, len(hull_surfs), len(can_surfs), len(wr_surfs),''')
rep('''                                                           tuple(round(v, 1) for v in muz)))
    return 1''', '''                                                           tuple(round(v, 1) for v in muz), len(wheels), len(wheel_anims), tread_sh))
    return 1''')

open(P, "w", encoding="utf-8", newline="").write(s.replace("\n", nl))
print("ok", len(s))
