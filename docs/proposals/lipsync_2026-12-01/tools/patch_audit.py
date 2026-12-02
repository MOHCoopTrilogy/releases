"""[lipsync] audit copy: (1) the head .dmf split into its morph targets (mouth / eyes-expressions / head shapes) instead
of one row credited whole; (2) the class-1010 lip clips walked (no SKEL) so their poses are owned, and credited when
the converter decoded them (trace 'lip:<clip>'), NA when no voiced sample of the level names them (LSYN)."""
p = r"H:/hzm_work/lipsync/audit/fl_audit.py"
s = open(p, encoding="utf-8").read()

# (2) the emt walk: a clip without a SKEL is a lip stream (pose indices up to 0xc000)
a = """    for ci in range(len(e.clips)):
        try:
            for kk, v, _t in e.events(ci):
                if kk == "pose":
                    pose_by[v].add(ci)
        except Exception:
            bad += 1
"""
b = """    lipc = set()
    for ci in range(len(e.clips)):
        try:
            for kk, v, _t in e.events(ci):
                if kk == "pose":
                    pose_by[v].add(ci)
        except Exception:
            # [lipsync] class-1010 lip stream: no SKEL, pose indices up to 0xc000 (fllip.lip_frames)
            co = e.clips[ci]
            if struct.unpack_from("<I", b, co + 4)[0] == 0:
                lipc.add(ci)
                o = co + 8
                for _w in range(4096):
                    w = struct.unpack_from("<H", b, o)[0]
                    o += 2
                    if w in (0xc000, 0xc001):
                        break
                    if (w & 0xc000) != 0xc000:
                        pose_by[w].add(ci)
            else:
                bad += 1
    lip_named = set()      # lip clips some voiced sample of this level names (LSYN)
    try:
        import fllip
        idx = {}
        for aid, a_ in e.anims.items():
            if a_["cls"] == 1010 and a_["variants"]:
                idx[aid] = a_["variants"][0][0]
        lv = LEVEL.replace("_", "")
        for nm in ["%sScrBnk.abk" % lv] + ["%sLoad%d.abk" % (lv, k_) for k_ in range(1, 13)]:
            try:
                bb = disc.read("DATA/%s/%s/%s" % (LEVEL.split("_")[0], LEVEL, nm))
            except KeyError:
                continue
            for lid in fllip.bank_lsyn(bb).values():
                if lid in idx:
                    lip_named.add(idx[lid])
    except Exception as e_:
        print("lip LSYN scan failed", e_)
"""
assert s.count(a) == 1, "walk"
s = s.replace(a, b)

a = """    for ci in range(len(e.clips)):
        hit = ci in used
        add(f, member, "clip", "emt.clip", ci, parts.get(("clip", ci), 0), "C" if hit else "D", 1,
            "" if hit else "M", "T flanim.Emt sampled" if hit else "decodes (flanim) but never sampled: a stock MOHAA "
            "clip plays", "character animation clip (header, SKEL, event stream)")
"""
b = """    for ci in range(len(e.clips)):
        hit = ci in used
        if ci in lipc:      # [lipsync]
            if hit:
                add(f, member, "clip", "emt.lipclip", ci, parts.get(("clip", ci), 0), "C", 1, "",
                    "T fllip.lip_frames (LSYN of a voiced sample)", "lip-sync stream (head mouth morphs, class 1010)")
            elif ci in lip_named:
                add(f, member, "clip", "emt.lipclip", ci, parts.get(("clip", ci), 0), "D", 1, "M",
                    "named by a sample's LSYN, not converted", "lip-sync stream (head mouth morphs, class 1010)")
            else:
                add(f, member, "clip", "emt.lipclip", ci, parts.get(("clip", ci), 0), "NA", 0, "",
                    "no voiced sample of this level names it (LSYN): never played", "lip-sync stream, unused here")
            continue
        add(f, member, "clip", "emt.clip", ci, parts.get(("clip", ci), 0), "C" if hit else "D", 1,
            "" if hit else "M", "T flanim.Emt sampled" if hit else "decodes (flanim) but never sampled: a stock MOHAA "
            "clip plays", "character animation clip (header, SKEL, event stream)")
"""
assert s.count(a) == 1, "clips"
s = s.replace(a, b)

a = """        lab = ("pc" if pose_by[pi] & used else "pd" if pose_by[pi] else "pn")
"""
b = """        lab = ("pc" if pose_by[pi] & used else "pn" if pose_by[pi] and pose_by[pi] <= (lipc - lip_named) else
               "pd" if pose_by[pi] else "pn")
"""
assert s.count(a) == 1, "poselab"
s = s.replace(a, b)

# (1) the head dmf split
a = """        return add(f, m, "mesh", "dmf.character", m, len(b), "C" if acc else "D", 1, "" if acc else "M",
"""
b = """        if m.upper().startswith("UHM") and acc:
            return uhm_split(f, m, b, L, T)
        return add(f, m, "mesh", "dmf.character", m, len(b), "C" if acc else "D", 1, "" if acc else "M",
"""
assert s.count(a) == 1, "dmf"
s = s.replace(a, b)

a = """def member_rule(f, m, b, L):
"""
b = '''def _head_targets_out():
    """the head morph targets the converted heads carry (models/human/fl_<level>/*_head.skd morph names flmNN)"""
    out = set()
    for n in PAK.namelist():
        if n.lower().startswith("models/human/fl_%s/" % LEVEL) and n.lower().endswith("_head.skd"):
            hb = PAK.read(n)
            nm, om = struct.unpack_from("<2i", hb, 4 + 4 + 64 + 20 + 40 + 8)
            for t in hb[om:om + 16 * nm].split(b"\\0")[:nm]:
                if t.startswith(b"flm"):
                    out.add(int(t[3:]))
            break
    return out


def uhm_split(f, m, b, L, T):
    """[lipsync] the head: base shape, 37 morph targets (1-10 mouth = lip-sync, 11 empty, 12-27 eyes / brows /
    expressions, 28-37 head shapes); each target's position / uv / palette blocks are its own unit"""
    W = lambda o: struct.unpack_from("<I", b, o)[0]
    own = Owner(len(b))
    for i in range(W(0x28)):
        ws = struct.unpack_from("<15I", b, W(0x2c) + 0x3c * i)
        for j in range(ws[13]):
            npal, pp, nv, vp, up = struct.unpack_from("<5I", b, W(ws[14] + 4 * j))
            own.claim(vp, vp + 12 + 24 * nv, i)
            own.claim(up, up + 12 + 12 * nv, i)
            own.claim(pp, pp + npal, i)
    parts, rest = own.parts()
    lip = _head_targets_out()
    shapes = set()
    try:
        import flchar
        defs = flchar.chardefs(L.files["levelfile.lfc"])
        for h in flchar.actor_chars(L):
            d_ = defs.get(h)
            if d_ and d_.get("ints") and d_.get("head", "").lower() == m.lower():
                shapes.add(28 + d_["ints"][0])
    except Exception as e_:
        print("uhm shapes", e_)
    d = flchar.read_dmf(b)
    for i in range(len(d["meshes"])):
        nb_ = parts.get(i, 0)
        if i == 0:
            add(f, m, "mesh", "dmf.head", "%s base" % m, nb_, "C", 1, "", T, "head base shape")
            continue
        P = [p for _pal, P_, _U in d["meshes"][i]["batches"] for p in P_]
        empty = not any(max(abs(c) for c in p[:6]) > 1e-6 for p in P)
        if empty:
            add(f, m, "mesh", "dmf.morph", "%s t%d" % (m, i), nb_, "NA", 0, "", "all-zero deltas", "empty morph target")
        elif 1 <= i <= 10:
            hit = i in lip
            add(f, m, "mesh", "dmf.morph.mouth", "%s t%d" % (m, i), nb_, "C" if hit else "D", 1, "" if hit else "M",
                "O head .skd morph flm%02d" % i if hit else "", "mouth shape (lip-sync); positions only - the disc also "
                "morphs the normals")
        elif 28 <= i <= 37:
            hit = i in shapes
            add(f, m, "mesh", "dmf.morph.shape", "%s t%d" % (m, i), nb_, "C" if hit else "NA", 1 if hit else 0, "",
                "flchar HEAD_SHAPES (a placed definition's int0)" if hit else "no placed character uses this shape",
                "head shape")
        else:
            add(f, m, "mesh", "dmf.morph.face", "%s t%d" % (m, i), nb_, "D", 1, "M", "decoded (XBE 0x58b1f: expression "
                "w[11 + e] cross-faded by the character code), not converted", "eyes / brows / expression target")
    add(f, m, "rest", "dmf.head.rest", m, rest, "C", 1, "", T, "head header, weights, bones, texture names")
    return None


def member_rule(f, m, b, L):
'''
assert s.count(a) == 1, "member_rule"
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("ok")
