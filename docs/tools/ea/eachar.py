#!/usr/bin/env python3
"""European Assault characters as MOHAA skeletal models (converter 0.7.23). Our own code, stdlib only; runs on the
PLAYER's PC inside the converter, and its output (mesh, textures) goes only into the player's own converted pak.

So far one character: the partisan woman of 1_11 (Body_MRpartisanFemaleA_LOD1, character RussianFemalePartisan),
which the build played with a stock male Soviet model (user decision 2026-11-12: "Just use her model").

Reverse-engineered 2026-11-12 on the user's own Xbox USA disc (1_11, level_a.str):
  - a character body is a self-contained ELF chunk (type 0x88c9c893; ELF at +0x20): symbols __Model:::<name>.mesh,
    __BBOX, per sub-mesh k __RM:::__GP_RM_<name>.mesh_k and __VB:::__GPvb_<s>_<k>_<name>.mesh, s = 16 position
    (f32 x3, metres, z up, facing +Y), 17 uv (f32 x2), 18 colour, 19 packed normal, 20 bone (u8 matrix slot x4, u8);
    each VB starts with a 20-byte header whose word 1 is its byte size (stride in word 2);
  - the sub-mesh's index strip: in its render-method record the words (1, X, count, X + 0x20) give a u16 triangle
    strip of `count` indices at .data + X + 0x20 (repeated indices restart the strip; the disc's winding is clockwise);
  - its textures: a character definition holds (model chunk id, 0x88c9c893) and, under key 0xa768ffbc, the
    (chunk id, 0x0c3ddc52) of its texture chunks (SHPX), the sub-meshes name their shape (BODY, CTR0) by relocation.
The skin: the stock human skeleton (german_officer.skd's bone block, read from the player's install) in a stock
standing pose (bone frames read from the engine, model space, cm; numbers below), scaled to her height with the arms
re-aimed at her own wrists; every vertex rides the nearest bone segment rigidly. The stock human animations drive it.
"""
import math
import struct
import zipfile
import zlib
import glob
import os

import eacpt
import easkin
import shpx

CHUNK_MODEL = 0x88c9c893
CHUNK_TEX = 0x0c3ddc52
KEY_TEXTURE = 0xa768ffbc
STOCK_SKD = "models/human/german_wehrmact_officer/german_officer.skd"
# (disc body, the character names that wear it, label). Each is converted; the map script uses one only once it has
# passed the still-sheet QA (level.ea_chr_own[character], set from OWN below)
CHARS = [("Body_MRpartisanFemaleA_LOD1", ("RussianFemalePartisan",), "partisan_female"),
         ("Body_MGgermanInfantry_LOD1", ("GermanInfantryWinterizedA",), "german_infantry"),
         ("Body_MGofficer_LOD1", ("GermanOfficerA",), "german_officer"),
         ("Body_MGssOfficer_LOD1", ("Nemesis_WaffenSScommander",), "ss_officer"),
         ("Body_MRpartisanLeader_LOD1", ("PartisanLeader",), "partisan_leader"),
         ("Body_MRpartisan_LOD1", ("RussianPartisanA", "RussianPartisanA2", "RussianPartisanA3"), "partisan")]
# the characters whose own models have passed the client still sheet (face, front, side, back, run, fire, no breaks)
OWN = {"RussianFemalePartisan",        # 2026-11-13 user approved SHEET_partisan_female_v1 / v2 (form C)
       "GermanInfantryWinterizedA",    # 2026-11-13 user approved SHEET_german_infantry_v1 (form C)
       "GermanOfficerA", "Nemesis_WaffenSScommander", "PartisanLeader",
       "RussianPartisanA", "RussianPartisanA2", "RussianPartisanA3"}   # 2026-11-13 user approved the four sheets

# the stock human skeleton in a standing pose (soviet_infantry1, AI off; gettagposition / gettagangles, model space cm,
# facing +X): position, (pitch, yaw, roll) - only the bones the skin uses
POSE = {
    "Bip01 Pelvis": ((-1.1, 0.08, 101.69), (-81.5, 86.0, 180.0)),
    "Bip01 Spine": ((-4.32, 1.29, 108.28), (-83.147, 156.656, 111.31)),
    "Bip01 Spine1": ((-5.78, 1.92, 121.45), (-72.634, -178.797, 89.486)),
    "Bip01 Spine2": ((-9.32, 1.84, 132.7), (-85.933, -26.444, -60.778)),
    "Bip01 Neck": ((-7.95, 1.16, 154.39), (-61.386, -0.924, -85.854)),
    "Bip01 Head": ((-4.97, 1.11, 159.85), (-78.0, -4.0, -90.0)),
    "eyes bone": ((0.11, 0.75, 169.5), (2.0, -4.0, 0.0)),
    "Bip01 L Clavicle": ((-2.42, 4.6, 146.14), (-6.283, 106.024, 2.96)),
    "Bip01 L UpperArm": ((-6.45, 18.63, 147.75), (76.852, 92.291, 27.705)),
    "Bip01 L Forearm": ((-6.68, 24.45, 122.82), (68.463, 5.352, -56.729)),
    "Bip01 L Hand": ((2.81, 25.34, 98.66), (62.906, 3.907, -146.392)),
    "Bip01 R Clavicle": ((-2.15, -1.18, 145.94), (-2.421, -100.521, 176.127)),
    "Bip01 R UpperArm": ((-4.82, -15.6, 146.56), (72.8, -112.997, 140.086)),
    "Bip01 R Forearm": ((-7.78, -22.57, 122.1), (73.728, -34.712, -144.044)),
    "Bip01 R Hand": ((-1.8, -26.71, 97.17), (69.346, -60.904, -81.444)),
    "Bip01 L Thigh": ((-0.47, 9.14, 100.33), (73.408, 86.94, 155.846)),
    "Bip01 L Calf": ((0.24, 22.35, 55.91), (71.783, 146.932, -146.455)),
    "Bip01 L Foot": ((-11.82, 30.21, 12.18), (80.442, 157.307, -161.852)),
    "Bip01 L Toe0": ((-5.29, 40.76, 0.72), (2.467, 49.342, 96.088)),
    "Bip01 R Thigh": ((-1.73, -8.98, 103.05), (84.895, -42.191, 54.283)),
    "Bip01 R Calf": ((1.32, -11.75, 56.88), (84.143, -156.109, -59.397)),
    "Bip01 R Foot": ((-2.97, -13.66, 11.08), (89.219, -64.922, 34.185)),
    "Bip01 R Toe0": ((9.74, -15.99, 0.2), (-0.439, -9.105, 89.354)),
}


def _chunks(d):
    n = struct.unpack_from("<I", d, 0x14)[0]
    p = 0x18 + 8 * n
    while p + 16 <= len(d):
        cid, typ, sz, x = struct.unpack_from("<4I", d, p)
        if sz < 16:
            break
        yield p, cid, typ, sz
        p += sz


def _elf(d, e):
    shoff = struct.unpack_from("<I", d, e + 0x20)[0]
    shnum, shstr = struct.unpack_from("<HH", d, e + 0x30)
    sh = [struct.unpack_from("<10I", d, e + shoff + 40 * i) for i in range(shnum)]
    symk = next(i for i, s in enumerate(sh) if s[1] == 2)
    st = sh[sh[symk][6]]
    syms = {}
    for i in range(sh[symk][4], sh[symk][4] + sh[symk][5], 16):
        nm, val, size, info, oth, shn = struct.unpack_from("<IIIBBH", d, e + i)
        z = d.index(b"\0", e + st[4] + nm)
        syms[d[e + st[4] + nm:z].decode("latin-1")] = val
    datak = next(i for i, s in enumerate(sh) if s[1] == 1)
    relk = next((i for i, s in enumerate(sh) if s[1] == 9), None)
    names = [None] * (sh[symk][5] // 16)
    for j, i in enumerate(range(sh[symk][4], sh[symk][4] + sh[symk][5], 16)):
        nm = struct.unpack_from("<I", d, e + i)[0]
        z = d.index(b"\0", e + st[4] + nm)
        names[j] = d[e + st[4] + nm:z].decode("latin-1")
    rel = []
    if relk is not None:
        for i in range(sh[relk][4], sh[relk][4] + sh[relk][5], 8):
            off, info = struct.unpack_from("<II", d, e + i)
            rel.append((off, names[info >> 8]))
    return e + sh[datak][4], sh[datak][5], syms, rel


def _strip_tris(idx):
    return [t for t in eacpt.strip_tris(idx) if len(set(t)) == 3]


def _def_tex(d, q):
    """the texture chunk ids the character definition round the model reference at q lists"""
    ids = []
    for o in range(max(0, q - 600), min(q + 600, len(d) - 20), 4):
        if struct.unpack_from("<III", d, o)[:3] == (KEY_TEXTURE, 6, 8):
            tid, tty = struct.unpack_from("<II", d, o + 12)
            if tty == CHUNK_TEX and tid not in ids:
                ids.append(tid)
    return ids


def _tex_images(d, tex_ids):
    textures = {}
    for p2, cid2, typ2, sz2 in _chunks(d):
        if typ2 == CHUNK_TEX and cid2 in tex_ids:
            s = d.find(b"SHPX", p2, p2 + sz2)
            if s >= 0:
                for im in shpx.decode(d, s):
                    if im.get("rgba") is not None:
                        textures.setdefault(im["name"], im)
    return textures


def read_model(d, name, chr_names=()):
    """{meshes: [(pos, uv, tris, shape)], textures: {shape: shpx image}, outfits: {character: textures}} or None.
    [ea-scenes] outfits: characters that share this body but name their own texture chunks (RussianPartisanA: dark vest,
    pale sleeves, A2: blue shirt, A3: cream sheepskin vest). Only the first definition used to be read, so every partisan
    wore A3's vest, which looked lit from inside in the dark cellar"""
    key = ("__Model:::%s.mesh" % name).encode()
    at = d.find(key)
    if at < 0:
        return None
    for p, cid, typ, sz in _chunks(d):
        if typ == CHUNK_MODEL and p <= at < p + sz and d[p + 0x20:p + 0x24] == b"\x7fELF":
            break
    else:
        return None
    data, dsize, syms, rel = _elf(d, p + 0x20)
    rms = sorted((v, n) for n, v in syms.items() if n.startswith("__RM:::__GP_RM_%s.mesh_" % name))
    meshes = []
    for k, (rv, rn) in enumerate(rms):
        kk = rn.rsplit("_", 1)[1]
        vb = {s: syms.get("__VB:::__GPvb_%d_%s_%s.mesh" % (s, kk, name)) for s in (16, 17)}
        if None in vb.values():
            continue
        n = struct.unpack_from("<I", d, data + vb[16] + 4)[0] // 12
        pos = [struct.unpack_from("<3f", d, data + vb[16] + 20 + 12 * i) for i in range(n)]
        uv = [struct.unpack_from("<2f", d, data + vb[17] + 20 + 8 * i) for i in range(n)]
        hi = rms[k + 1][0] if k + 1 < len(rms) else dsize
        w = struct.unpack_from("<%dI" % ((hi - rv) // 4), d, data + rv)
        idx = None
        for i in range(len(w) - 3):
            if w[i] == 1 and 3 <= w[i + 2] < 65536 and w[i + 3] == w[i + 1] + 0x20 and w[i + 3] + 2 * w[i + 2] <= dsize:
                cand = struct.unpack_from("<%dH" % w[i + 2], d, data + w[i + 3])
                if max(cand) < n:
                    idx = cand
                    break
        if idx is None:
            continue
        shape, blend = None, False
        for off, sn in rel:
            if rv <= off < hi and "SHAPENAME=" in (sn or ""):
                shape = sn.split("SHAPENAME=")[1].split(",")[0]
            if rv <= off < hi and "GeoPrimState" in (sn or "") and "ABM_BLEND" in sn:
                blend = True
        # an alpha-blended sub-mesh (the face's eye cards, the cap) is cut out at half alpha: '#a' on its shape
        meshes.append((pos, uv, _strip_tris(idx), (shape + "#a") if shape and blend else shape))
    # textures: the character definition naming this model chunk lists its texture chunks
    ref = struct.pack("<II", cid, CHUNK_MODEL)
    q = d.find(ref, p + sz)
    if q < 0:
        q = d.find(ref, 0, p)
    tex_ids = _def_tex(d, q) if q >= 0 else []
    textures = _tex_images(d, tex_ids)
    # one definition per character: the CRC32 of its name stands just before its model reference
    outfits, q = {}, -1
    while len(chr_names) > 1:
        q = d.find(ref, q + 1)
        if q < 0:
            break
        if p <= q < p + sz:
            continue
        at = {n: d.rfind(struct.pack("<I", zlib.crc32(n.encode())), max(0, q - 400), q) for n in chr_names}
        n = max(at, key=at.get)
        ids = _def_tex(d, q)
        if at[n] >= 0 and ids and set(ids) != set(tex_ids):
            outfits[n] = _tex_images(d, ids)
    return {"meshes": meshes, "textures": textures, "outfits": outfits}


# ---------------- small vector helpers ----------------
def _sub(a, b): return tuple(a[i] - b[i] for i in range(3))
def _add(a, b): return tuple(a[i] + b[i] for i in range(3))
def _mul(a, s): return tuple(v * s for v in a)
def _dot(a, b): return sum(a[i] * b[i] for i in range(3))
def _cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    l = math.sqrt(_dot(a, a)) or 1.0
    return _mul(a, 1.0 / l)


def _axes(p, y, r):
    p, y, r = (math.radians(v) for v in (p, y, r))
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    fwd = (cp * cy, cp * sy, -sp)
    right = (-sr * sp * cy + cr * sy, -sr * sp * sy - cr * cy, -sr * cp)
    up = (cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp)
    return [fwd, _mul(right, -1.0), up]


def _rot_between(u, v):
    u, v = _norm(u), _norm(v)
    c = _dot(u, v)
    ax = _cross(u, v)
    s = math.sqrt(_dot(ax, ax))
    if s < 1e-6:
        return lambda x: x
    k = _mul(ax, 1.0 / s)
    return lambda x: _add(_add(_mul(x, c), _mul(_cross(k, x), s)), _mul(k, _dot(k, x) * (1 - c)))


def _stock_bones(mohaa_base):
    for pk in sorted(glob.glob(os.path.join(mohaa_base, "main", "*.pk3"))):
        try:
            z = zipfile.ZipFile(pk)
        except zipfile.BadZipFile:
            continue
        for n in z.namelist():
            if n.lower() == STOCK_SKD:
                b = z.read(n)
                nsurf, nbones, ofsb = struct.unpack_from("<3i", b, 72)
                o, idx = ofsb, {}
                for i in range(nbones):
                    idx[b[o:o + 32].split(b"\0")[0].decode()] = i
                    o += struct.unpack_from("<i", b, o + 80)[0]
                return b[ofsb:o], nbones, idx
    return None


# ---- talking jaw (user-approved 2026-11-15; the original has NO mouth movement - FIDELITY records it as an addition).
# The disc faces skin ~46 verts to JO_jaw; the stock MOHAA skeleton has no jaw. With EA_JAW=1 the disc characters' own
# skeletons get a 'Bip01 Jaw' rotation bone under the head (stock clips carry no channel for it: it stays shut), the
# jaw verts follow it, and every converted voice line gets a jaw-only clip from its loudness (eajaw_v<NNN>), played in
# the actor's say slot: a clip without the upper-body channels goes to its own slot and, channel by channel, only the
# jaw is blended (fgame actor.cpp EventSetSayAnim, skeletorbones GetSlerpValue).
JAW_ON = os.environ.get("EA_JAW", "1") == "1"  # on by default from v1.10.81 (EA_JAW=0 = off)
JAW_NAME = "Bip01 Jaw"
JAW_MAX_DEG = 20.0            # the original: 0.349 rad at full-scale peak, quadratic in the peak level (XBE 0x44d70)
JAW_SLEW = 0.25               # the original: the level moves at most 0.25 per update toward the frame's peak (0x52030)
JAW_CAP_DEG = 20.0            # = the original (user "Yes to 20"); the chin crease is handled by _jaw_falloff
JAW_FALLOFF_ITERS = 5         # edge-relaxation passes of the jaw share below the lower lip
JAW_CORNER = (1.2, 3.0)       # cm off the head centre line: jaw share fades from full to 35 % (mouth corners)
JAW_POS = {}                  # set by build(): the jaw pivot in the stock pose (model space, cm x girth scale)


def _jaw_bone(skel):
    """(skd bone record, pivot in the stock pose) for 'Bip01 Jaw' under 'Bip01 Head', or (None, None)"""
    ji = next((i for i, b in enumerate(skel) if b["name"] == "JO_jaw"), None)
    if ji is None:
        return None, None
    J = {nm: (p, _axes(*a)) for nm, (p, a) in POSE.items()}
    T, s = repose(skel, J)
    p = skel[ji]["pos"]
    x = (p[1] * 100.0 * s, -p[0] * 100.0 * s, p[2] * 100.0 * s)
    P = _xf(T.get(ji) or T[1], x)
    hp, hax = J["Bip01 Head"]
    off = [_dot(_sub(P, hp), hax[k]) for k in range(3)]
    chan = (JAW_NAME + " rot").encode().ljust(20, b"\0")     # padded: readers take 10 floats at the value offset
    rec = (JAW_NAME.encode().ljust(32, b"\0") + b"Bip01 Head".ljust(32, b"\0") +
           struct.pack("<5i", 0, 84, 108, 108 + len(chan), 108 + len(chan)) +
           struct.pack("<6f", off[0], off[1], off[2], 1.0, 1.0, 1.0) + chan)
    return rec, P


def _jaw_falloff(V, W, tris, s, iters=JAW_FALLOFF_ITERS):
    """a smooth jaw-to-head band under the mouth: the disc weights the chin fully to the jaw and the throat fully to
    the head, which creased at the jawline once the jaw opened past ~14 deg. Below the lower lip (2 cm under the top of
    the jaw-weighted verts) the jaw share is relaxed over the mesh edges a few times (head + jaw total kept), so the
    skin between chin and throat stretches over several rows instead of one."""
    jw = [dict(w).get(JAW_NAME, 0.0) for w in W]
    js = [z for z, j in zip((v[2] for v in V), jw) if j > 0.5]
    if not js:
        return W
    lim = max(js) - 2.0 * (s or 1.0)
    nb = [set() for _ in V]
    for a, b, c in tris:
        nb[a].update((b, c)); nb[b].update((a, c)); nb[c].update((a, b))
    hj = [dict(w).get(JAW_NAME, 0.0) + dict(w).get("Bip01 Head", 0.0) for w in W]
    free = [V[i][2] < lim and hj[i] > 0.3 and (jw[i] > 0.0 or any(jw[n] > 0.0 for n in nb[i]))
            for i in range(len(V))]
    for _ in range(iters):
        nj = list(jw)
        for i, f in enumerate(free):
            if f and nb[i]:
                nj[i] = 0.5 * jw[i] + 0.5 * sum(jw[n] for n in nb[i]) / len(nb[i])
        jw = nj
        free = [f or (V[i][2] < lim and hj[i] > 0.3 and any(jw[n] > 0.0 for n in nb[i])) for i, f in enumerate(free)]
    out = []
    for i, w in enumerate(W):
        d = dict(w)
        if hj[i] > 0.3 and (JAW_NAME in d or jw[i] > 1e-4):
            j = max(0.0, min(hj[i], jw[i]))
            d[JAW_NAME], d["Bip01 Head"] = j, hj[i] - j
            d = {k: v for k, v in d.items() if v > 1e-4}
        out.append(sorted(d.items(), key=lambda q: -q[1]))
    return out


def _jaw_falloff_all(pre, s):
    """_jaw_falloff over all sub-meshes at once: vertices at the same position in different sub-meshes (the seams
    between face, head and collar surfaces) are welded for the relaxation, so the band crosses the seams and both
    copies of a seam vertex end with the same jaw share (no crack)"""
    key, V, W, T, back = {}, [], [], [], []
    for m, (k, Vm, Nm, Wm, uv, tris, shape) in enumerate(pre):
        loc = []
        for i, v in enumerate(Vm):
            q = (round(v[0] * 20), round(v[1] * 20), round(v[2] * 20))
            if q not in key:
                key[q] = len(V)
                V.append(v)
                W.append(Wm[i])
            loc.append(key[q])
            back.append((m, i, key[q]))
        T += [(loc[a], loc[b], loc[c]) for a, b, c in tris]
    W2 = _jaw_falloff(V, W, T, s)
    for m, i, g in back:
        if dict(W2[g]).get(JAW_NAME, 0.0) or JAW_NAME in dict(pre[m][3][i]):
            hj = dict(pre[m][3][i]).get(JAW_NAME, 0.0) + dict(pre[m][3][i]).get("Bip01 Head", 0.0)
            if hj > 0.3:
                d = dict(pre[m][3][i])
                j = min(hj, dict(W2[g]).get(JAW_NAME, 0.0))
                d[JAW_NAME], d["Bip01 Head"] = j, hj - j
                pre[m][3][i] = sorted(((bn, w) for bn, w in d.items() if w > 1e-4), key=lambda q: -q[1])


def _jaw_quat(deg):
    """the jaw's local rotation (head space) for an opening of deg degrees: about the head's own left-right axis,
    the mouth opening for positive deg (checked by FK: the chin goes down)"""
    J = {nm: (p, _axes(*a)) for nm, (p, a) in POSE.items()}
    hax = J["Bip01 Head"][1]
    k = [hax[i][1] for i in range(3)]             # model +Y (the model's left) in head-local components
    n = math.sqrt(sum(c * c for c in k)) or 1.0
    k = [c / n for c in k]
    h = math.radians(deg) * JAW_SIGN / 2.0
    return (k[0] * math.sin(h), k[1] * math.sin(h), k[2] * math.sin(h), math.cos(h))


JAW_SIGN = -1.0             # FK check 2026-11-15: +1 pressed the chin up into the lip


def _wav_env(b, fps=30.0):
    """per-frame PEAK level 0..1 of a PCM .wav (bytes): max |sample| / 32768 in 1/fps windows - what the original's
    speech code feeds its jaw (DEFAULT.XBE 0xf0935: peak of the decoded samples x 1/32768, kept per speaking entity)"""
    import array
    import io
    import wave
    with wave.open(io.BytesIO(b)) as w:
        ch, sw, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        return []
    a = array.array("h")
    a.frombytes(raw[:len(raw) // 2 * 2])
    if ch > 1:
        a = a[::ch]
    step = max(1, int(rate / fps))
    out = []
    for i in range(0, len(a), step):
        seg = a[i:i + step]
        if not seg:
            break
        out.append(min(1.0, max(abs(min(seg)), abs(max(seg))) / 32768.0))
    return out


def _jaw_clips(level, files, log=print):
    """eajaw_v<NNN>: a jaw-only clip per converted voice line (sound/ea/<level>/v<NNN>.wav, written by eapack.voices
    earlier in the conversion). Returns (tik rows, data-script lines)."""
    import re as _re
    import mohskel
    rows, dl = [], []
    for path in sorted(files):
        m = _re.match(r"sound/ea/%s/v(\d+)\.wav$" % _re.escape(level), path)
        if not m:
            continue
        env = _wav_env(files[path])
        if len(env) < 3:
            continue
        # the original's jaw (DEFAULT.XBE 0x52030 / 0x44d70): the value moves toward the frame's peak by at most
        # JAW_SLEW per update, and the jaw opens -min(v^2 x 0.349, 0.349) rad (20 deg at full scale)
        sm, cur = [], 0.0
        for v in env:
            cur = min(v, cur + JAW_SLEW) if v > cur else max(v, cur - JAW_SLEW)
            sm.append(cur)
        sm = [0.0] + sm + [0.0, 0.0]
        frames = [{JAW_NAME + " rot": _jaw_quat(min(min(v * v, 1.0) * JAW_MAX_DEG, JAW_CAP_DEG))} for v in sm]
        # flagged looping: as a one-shot the CLIENT dropped the say slot after ~1.5 s (mouth shut while the server's
        # jaw tag stayed open, 2026-11-15); looped it renders the whole line. The map script stops it when the line
        # ends (`say` with no argument), so the envelope never repeats audibly out of sync.
        skc = mohskel.write_skc(1.0 / 30.0, [JAW_NAME + " rot"], frames, flags=0x20)
        alias = "eajaw_v%s" % m.group(1)
        files["models/human/ea_%s/anim/%s.skc" % (level, alias)] = skc
        rows.append("\t%s\t\tanim/%s.skc" % (alias, alias))
        dl.append('\tlevel.ea_jaw["ea%s_v%s"] = "%s"' % (level.replace("_", ""), m.group(1), alias))
    # eajaw_rest: a closed mouth, two frames, NOT looping - the map script ends a line with `say eajaw_rest`, valid
    # whatever state the say slot is in (a bare `say` is refused once AI hand-back or pain has already ended the slot)
    files["models/human/ea_%s/anim/eajaw_rest.skc" % level] = mohskel.write_skc(
        1.0 / 30.0, [JAW_NAME + " rot"], [{JAW_NAME + " rot": _jaw_quat(0.0)}] * 2)
    rows.append("\teajaw_rest\t\tanim/eajaw_rest.skc")
    log("eachar: talking jaw: %d voice-line clips + eajaw_rest" % (len(rows) - 1))
    return rows, dl


def _stock_reader(mohaa_base):
    """path -> bytes (or None) from the player's own install: main, mainta, maintt paks in the engine's order (a later
    pak overrides). Read only - nothing of it is written anywhere except what the caller derives (speeds, flags)."""
    idx = {}
    for root in ("main", "mainta", "maintt"):
        for pk in sorted(glob.glob(os.path.join(mohaa_base, root, "*.pk3"))):
            try:
                z = zipfile.ZipFile(pk)
            except (zipfile.BadZipFile, OSError):
                continue
            for n in z.namelist():
                idx[n.lower()] = (z, n)

    def read(path):
        e = idx.get(path.lower())
        return e[0].read(e[1]) if e else None
    return read


def _tga(im):
    w, h, rgba = im["w"], im["h"], bytes(im["rgba"])
    px = bytearray(len(rgba))
    px[0::4], px[1::4], px[2::4], px[3::4] = rgba[2::4], rgba[1::4], rgba[0::4], rgba[3::4]
    # rows written bottom-up: the engine's TGA loader IGNORES the top-down flag (it warns "declares top-down image,
    # ignoring") - a top-down file loads upside down, which put her face texture on her legs and the boot on her face
    rows = [bytes(px[i * w * 4:(i + 1) * w * 4]) for i in range(h)]
    return struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 0x08) + b"".join(reversed(rows))


def _mm(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _mv(A, x):
    return tuple(A[i][0] * x[0] + A[i][1] * x[1] + A[i][2] * x[2] for i in range(3))


_I3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def _rot_mat(u, v):
    """the 3x3 matrix turning direction u onto direction v the short way (no twist about either)"""
    u, v = _norm(u), _norm(v)
    c = _dot(u, v)
    ax = _cross(u, v)
    s = math.sqrt(_dot(ax, ax))
    if s < 1e-9:
        if c > 0:
            return [r[:] for r in _I3]
        p = _norm(_cross(u, (1.0, 0.0, 0.0) if abs(u[0]) < 0.9 else (0.0, 1.0, 0.0)))
        return [[2 * p[i] * p[j] - (1.0 if i == j else 0.0) for j in range(3)] for i in range(3)]
    k = _mul(ax, 1.0 / s)
    K = [[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]]
    K2 = _mm(K, K)
    return [[_I3[i][j] + s * K[i][j] + (1 - c) * K2[i][j] for j in range(3)] for i in range(3)]


# Re-posing a disc body onto the stock skeleton. Each piece is a group of EA bones that moves as one: its EA joint ->
# tip direction is turned onto the stock bone's joint -> tip direction (the turn chained from the parent piece, so a
# limb swings without twisting), its EA joint lands on the stock joint (or, 'chain', where the parent piece carries
# it), and it is stretched along that direction to the stock bone length ('stretch'; 'rigid' keeps her own size).
# (piece, EA bones, EA joint, EA tip, stock joint, stock tip, parent, mode)
#   an EA tip is a bone, a pair of bones (their midpoint), or ('fwd', bone) = 6 cm straight ahead of that bone;
#   a stock tip ('x', bone) is that bone's own x axis.
def _pieces():
    P = [("torso", ("character_root", "JO_anchor", "JO_csw", "JO_pelvis", "JO_lumbar1", "JO_lumbar2", "JO_thoracic",
                    "JO_aim"), "JO_pelvis", "JO_neck", "Bip01 Pelvis", "Bip01 Neck", None, "stretch"),
         ("neck", ("JO_neck",), "JO_neck", "JO_head", "Bip01 Neck", "Bip01 Head", "torso", "rigid"),
         ("head", ("JO_head", "JO_helmet", "JO_jaw", "JO_bonehead", "JO_eyeLid_L", "JO_eyeLid_R", "JO_brow_L",
                   "JO_brow_R"), "JO_head", ("fwd", "JO_head"), "Bip01 Head", ("x", "eyes bone"), "neck", "chain")]
    # (the head: her straight-ahead gaze onto the stock 'eyes bone' x axis, which is the stock gaze; the eye
    # POSITIONS differ - the stock eyes sit 62 degrees above the head joint, hers 33 - and aiming one at the
    # other tipped her face 29 degrees up)
    for s in "LR":
        fing = tuple("JO_%s%s_%s" % (f, j, s) for f in ("thm", "pnt", "rng") for j in "ABC")
        P += [("clav" + s, ("JO_clavicleScapula_" + s,), "JO_clavicleScapula_" + s, "JO_shoulder_" + s,
               "Bip01 %s Clavicle" % s, "Bip01 %s UpperArm" % s, "torso", "stretch"),
              ("upper" + s, ("JO_shoulder_" + s, "JO_uparm_" + s), "JO_shoulder_" + s, "JO_elbow_" + s,
               "Bip01 %s UpperArm" % s, "Bip01 %s Forearm" % s, "clav" + s, "stretch"),
              ("fore" + s, ("JO_elbow_" + s, "JO_loarm_" + s), "JO_elbow_" + s, "JO_wrist_" + s,
               "Bip01 %s Forearm" % s, "Bip01 %s Hand" % s, "upper" + s, "stretch"),
              ("hand" + s, ("JO_wrist_" + s, "JO_object_" + s) + fing, "JO_wrist_" + s,
               ("JO_pntA_" + s, "JO_rngA_" + s), "Bip01 %s Hand" % s, ("x", "Bip01 %s Hand" % s), "fore" + s, "rigid"),
              ("thigh" + s, ("JO_hip_" + s,), "JO_hip_" + s, "JO_knee_" + s, "Bip01 %s Thigh" % s,
               "Bip01 %s Calf" % s, "torso", "stretch"),
              ("calf" + s, ("JO_knee_" + s,), "JO_knee_" + s, "JO_ankle_" + s, "Bip01 %s Calf" % s,
               "Bip01 %s Foot" % s, "thigh" + s, "stretch"),
              ("foot" + s, ("JO_ankle_" + s,), "JO_ankle_" + s, "JO_ball_" + s, "Bip01 %s Foot" % s,
               "Bip01 %s Toe0" % s, "calf" + s, "stretch"),
              ("toe" + s, ("JO_ball_" + s,), "JO_ball_" + s, ("fwd", "JO_ball_" + s), "Bip01 %s Toe0" % s,
               ("x", "Bip01 %s Toe0" % s), "foot" + s, "rigid")]
    return P


def _xf(t, x):
    a, sa, R, u, k = t
    r = _mv(R, _sub(x, a))
    return _add(sa, _add(r, _mul(u, (k - 1.0) * _dot(r, u))))


def repose(skel, pose):
    """({EA bone index: (EA joint, stock joint, R, axis, k)}, s): the transforms carrying her bind pose (EA model space
    turned to MOHAA's: (y, -x, z) x 100 x s) onto the stock pose {bone: (pos, axes)}; s = her girth scale"""
    byname = {b["name"]: i for i, b in enumerate(skel)}
    ea = lambda nm: skel[byname[nm]]["pos"]
    s = math.dist(pose["Bip01 Pelvis"][0], pose["Bip01 Neck"][0]) / (100.0 * math.dist(ea("JO_pelvis"), ea("JO_neck")))
    E = {b["name"]: (b["pos"][1] * 100.0 * s, -b["pos"][0] * 100.0 * s, b["pos"][2] * 100.0 * s) for b in skel}

    def ea_pt(t):
        if isinstance(t, str):
            return E[t]
        if t[0] == "fwd":
            return _add(E[t[1]], (6.0, 0.0, 0.0))
        return _mul(_add(E[t[0]], E[t[1]]), 0.5)
    out, piece = {}, {}
    for name, bones, ej, et, sj, stp, parent, mode in _pieces():
        if ej not in E or sj not in pose:
            continue
        a, b = E[ej], ea_pt(et)
        sa = pose[sj][0]
        sb = _add(sa, _mul(pose[stp[1]][1][0], math.dist(a, b))) if isinstance(stp, tuple) else pose[stp][0]
        R0 = piece[parent][2] if parent in piece else _I3
        R = _mm(_rot_mat(_mv(R0, _sub(b, a)), _sub(sb, sa)), R0)
        u = _norm(_sub(sb, sa))
        k = max(0.6, min(1.6, math.dist(sa, sb) / max(0.1, math.dist(a, b)))) if mode == "stretch" else 1.0
        if mode == "chain" and parent in piece:
            sa = _xf(piece[parent], a)
        piece[name] = (a, sa, R, u, k)
        for bn in bones:
            if bn in byname:
                out[byname[bn]] = piece[name]
    # fingers: her bind hand is flat; the stock hands are modelled in a grip (the stock animations never move
    # fingers), so her fingers are curled toward the palm at each knuckle before the hand piece carries them
    for side in "LR":
        h = piece.get("hand" + side)
        w, kn = "JO_wrist_" + side, ("JO_pntA_" + side, "JO_rngA_" + side)
        if not h or w not in E or any(x not in E for x in kn):
            continue
        hu = _norm(_sub(ea_pt(kn), E[w]))
        across = _sub(E[kn[0]], E[kn[1]])
        pn = _norm(_cross(hu, across))
        mid = _mul(_add(E["JO_pelvis"], E["JO_neck"]), 0.5)
        if _dot(pn, _sub(mid, E[w])) < 0:           # the palm faces her body in the A-pose
            pn = _mul(pn, -1.0)
        for f, angs in (("pnt", FINGER_CURL), ("rng", FINGER_CURL), ("thm", THUMB_CURL)):
            M, t = h[2], _sub(h[1], _mv(h[2], h[0]))     # the hand piece as x -> M x + t
            for j, ang in zip("ABC", angs):
                jn = "JO_%s%s_%s" % (f, j, side)
                if jn not in E:
                    break
                nxt = "JO_%s%s_%s" % (f, chr(ord(j) + 1), side)
                fd = _norm(_sub(E[nxt], E[jn])) if nxt in E else hu
                Rc = _axis_rot(_norm(_cross(fd, pn)), math.radians(ang))
                # compose: x -> M (p + Rc (x - p)) + t
                p = E[jn]
                t = _add(t, _mv(M, _sub(p, _mv(Rc, p))))
                M = _mm(M, Rc)
                if jn in byname:
                    out[byname[jn]] = ((0.0, 0.0, 0.0), t, M, h[3], 1.0)
    return out, s


FINGER_CURL = (30.0, 45.0, 30.0)      # knuckle, middle, tip
THUMB_CURL = (10.0, 15.0, 15.0)


def _axis_rot(k, a):
    c, s = math.cos(a), math.sin(a)
    K = [[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]]
    K2 = _mm(K, K)
    return [[_I3[i][j] + s * K[i][j] + (1 - c) * K2[i][j] for j in range(3)] for i in range(3)]


# One level of Loop subdivision on the body sub-meshes (user decision 2026-11-13, option C: rounder elbows, knees and
# shoulders, no bloat), the Loop positions blended with the plain midpoint split by SMOOTH (1 = full Loop, which
# shrinks the mesh); weights and uvs interpolated linearly; head and neck vertices keep their place. The 4x triangles
# are cut into engine-sized surfaces in skin(). SUBDIV: per-label override (0 = off).
SMOOTH = 0.6
SUBDIV = {}
TIKI_MAX_VERTS = 999       # tiki_shared.h TIKI_MAX_VERTEXES 1000 / TIKI_MAX_TRIANGLES 2000, refused when exceeded
TIKI_MAX_TRIS = 1999


DRAPE = {}             # label -> pelvis share kept by loose thigh cloth (see skin()); per character, sheet-tested
DRAPE_MIN_OFF = 11.0   # cm off the stock thigh bone (times her girth scale): closer than this the cloth hugs the leg


def _segdist(p, a, b):
    ab = _sub(b, a)
    t = max(0.0, min(1.0, _dot(_sub(p, a), ab) / (_dot(ab, ab) or 1.0)))
    return math.dist(p, _add(a, _mul(ab, t)))


def _subdivide(V, N, W, uv, tris, k):
    edges = {}
    for t in tris:
        for a, b, c in ((t[0], t[1], t[2]), (t[1], t[2], t[0]), (t[2], t[0], t[1])):
            edges.setdefault((min(a, b), max(a, b)), []).append(c)
    nb = [set() for _ in V]
    bnd = [[] for _ in V]
    # the body only: anything riding the head or neck keeps its shape (the face shrank off its mouth card)
    kv = [0.0 if any(bn in ("Bip01 Head", "Bip01 Neck") for bn, _w in w) else 1.0 for w in W]
    for (a, b), opp in edges.items():
        nb[a].add(b)
        nb[b].add(a)
        if len(opp) != 2:
            bnd[a].append(b)
            bnd[b].append(a)

    def mixw(ws):
        acc = {}
        for wl, f in ws:
            for bn, w in wl:
                acc[bn] = acc.get(bn, 0.0) + w * f
        return sorted(acc.items(), key=lambda q: -q[1])
    V2, N2, W2, uv2 = [], list(N), list(W), list(uv)
    for i, v in enumerate(V):
        if bnd[i]:
            if len(bnd[i]) == 2:
                lp = _add(_mul(v, 0.75), _mul(_add(V[bnd[i][0]], V[bnd[i][1]]), 0.125))
            else:
                lp = v                        # a corner / non-manifold vertex stays put
        else:
            n = len(nb[i])
            beta = 3.0 / 16.0 if n == 3 else 3.0 / (8.0 * n)
            s = (0.0, 0.0, 0.0)
            for j in nb[i]:
                s = _add(s, V[j])
            lp = _add(_mul(v, 1.0 - n * beta), _mul(s, beta))
        V2.append(_add(v, _mul(_sub(lp, v), k * kv[i])))
    mid = {}
    for (a, b), opp in edges.items():
        lin = _mul(_add(V[a], V[b]), 0.5)
        if len(opp) == 2:
            lp = _add(_mul(_add(V[a], V[b]), 0.375), _mul(_add(V[opp[0]], V[opp[1]]), 0.125))
        else:
            lp = lin
        mid[(a, b)] = len(V2)
        V2.append(_add(lin, _mul(_sub(lp, lin), k * min(kv[a], kv[b]))))
        N2.append(_norm(_add(N[a], N[b])))
        W2.append(mixw(((W[a], 0.5), (W[b], 0.5))))
        uv2.append(((uv[a][0] + uv[b][0]) * 0.5, (uv[a][1] + uv[b][1]) * 0.5))
    T2 = []
    for t in tris:
        m01, m12, m20 = (mid[(min(x, y), max(x, y))] for x, y in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])))
        T2 += [(t[0], m01, m20), (m01, t[1], m12), (m20, m12, t[2]), (m01, m12, m20)]
    return V2, N2, W2, uv2, T2


def skin(model, sdata, skel, bone_block, nbones, bidx, label):
    """SKD v5 bytes: her sub-meshes on the stock skeleton, re-posed to the stock standing pose (POSE) piece by piece and
    weighted with the disc's own one- and two-bone blends, each EA bone carried by its Bip01 counterpart"""
    J = {nm: (p, _axes(*a)) for nm, (p, a) in POSE.items()}
    T, s = repose(skel, J)
    if JAW_NAME in bidx and "p" in JAW_POS:
        J[JAW_NAME] = (JAW_POS["p"], J["Bip01 Head"][1])
    blobs, surf_names, pre = [], [], []
    smooth = SUBDIV.get(label, SMOOTH)
    model["smoothed"] = smooth
    for k, ((pos, uv, tris, shape), sd) in enumerate(zip(model["meshes"], sdata)):
        V, N, W = [], [], []
        for j, p in enumerate(pos):
            x = (p[1] * 100.0 * s, -p[0] * 100.0 * s, p[2] * 100.0 * s)
            n0 = sd["nrm"][j] if sd["nrm"] else (0.0, 0.0, 1.0)
            n0 = (n0[1], -n0[0], n0[2])
            acc, nacc, tw, merged = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 0.0, {}
            for bi, w in sd["wts"][j]:
                t = T.get(bi) or T[1]
                acc = _add(acc, _mul(_xf(t, x), w))
                nacc = _add(nacc, _mul(_mv(t[2], n0), w))
                tw += w
                bip = easkin.EA_TO_BIP.get(skel[bi]["name"], "Bip01 Pelvis")
                if skel[bi]["name"] == "JO_jaw" and JAW_NAME in J:
                    bip = JAW_NAME
                merged[bip] = merged.get(bip, 0.0) + w
            tw = tw or 1.0
            V.append(_mul(acc, 1.0 / tw))
            N.append(_norm(nacc))
            wl = [(bn, w / tw) for bn, w in merged.items()]
            share = DRAPE.get(label, 0.0)
            if share and set(merged) <= {"Bip01 Pelvis", "Bip01 L Thigh", "Bip01 R Thigh"} and len(merged) > 0 \
                    and (set(merged) & {"Bip01 L Thigh", "Bip01 R Thigh"}):
                # loose cloth over the thighs (a skirt panel: thigh-weighted, well off the thigh bone) keeps a pelvis
                # share, so a raised thigh lifts it only part way: lying down with the knees up, the disc's own weights
                # stood her skirt up as a flat flap (dbx, 2026-11-13). Leg-hugging cloth stays on the thigh.
                off = min(_segdist(V[-1], J["Bip01 %s Thigh" % sd_][0], J["Bip01 %s Calf" % sd_][0]) for sd_ in "LR")
                if off > DRAPE_MIN_OFF * s:
                    wl = [(bn, w * (1.0 - share)) for bn, w in wl]
                    wl.append(("Bip01 Pelvis", share))
                    acc_ = {}
                    for bn, w in wl:
                        acc_[bn] = acc_.get(bn, 0.0) + w
                    wl = list(acc_.items())
            jw = dict(wl).get(JAW_NAME, 0.0)
            if jw:
                # the mouth corners follow the jaw only partly (coordinator QA 2026-11-15: fully jaw-weighted corners
                # stretched the partisan's lips into a grin): from 1.2 cm off the head's centre line, down to 35 % of
                # the jaw share by 3 cm, the rest to the head
                yo = abs(V[-1][1] - J["Bip01 Head"][0][1]) / (s or 1.0)
                f = 1.0 if yo <= JAW_CORNER[0] else max(0.8, 1.0 - (yo - JAW_CORNER[0]) /
                                                        (JAW_CORNER[1] - JAW_CORNER[0]) * 0.2)
                if f < 1.0:
                    acc_ = {}
                    for bn, w in wl:
                        if bn == JAW_NAME:
                            acc_[JAW_NAME] = acc_.get(JAW_NAME, 0.0) + w * f
                            acc_["Bip01 Head"] = acc_.get("Bip01 Head", 0.0) + w * (1.0 - f)
                        else:
                            acc_[bn] = acc_.get(bn, 0.0) + w
                    wl = list(acc_.items())
            W.append(sorted(wl, key=lambda q: -q[1]))
        pre.append((k, V, N, W, uv, tris, shape))
    if JAW_NAME in J:
        _jaw_falloff_all(pre, s)
    for k, V, N, W, uv, tris, shape in pre:
        # winding: each triangle faces the way the disc's own normals say (MOHAA wants (e1 x e2) outward)
        out_t = []
        for t in tris:
            fn = _cross(_sub(V[t[1]], V[t[0]]), _sub(V[t[2]], V[t[0]]))
            out_t.append(t if _dot(fn, _add(_add(N[t[0]], N[t[1]]), N[t[2]])) >= 0 else (t[0], t[2], t[1]))
        if smooth and shape and "#a" not in shape:
            V, N, W, uv, out_t = _subdivide(V, N, W, list(uv), out_t, smooth)
        # the engine's skeletal loader refuses a surface over 1,000 vertices or 2,000 triangles (TIKI_MAX_VERTEXES /
        # _TRIANGLES; the whole model then fails to load): long sub-meshes are cut into chunks, each its own surface
        # with the same shader (chunk-edge vertices are duplicated with identical position, normal and weights)
        chunks, cur, cmap = [], [], {}
        for t in out_t:
            new = sum(1 for x in t if x not in cmap)
            if cur and (len(cmap) + new > TIKI_MAX_VERTS or len(cur) + 1 > TIKI_MAX_TRIS):
                chunks.append((cur, cmap))
                cur, cmap = [], {}
            for x in t:
                if x not in cmap:
                    cmap[x] = len(cmap)
            cur.append(t)
        if cur:
            chunks.append((cur, cmap))
        for c, (ct, cmap) in enumerate(chunks):
            order = sorted(cmap, key=cmap.get)
            vb = bytearray()
            for j in order:
                bp, ax = J[W[j][0][0]]
                nn = N[j]
                vb += struct.pack("<3f2f2i", _dot(nn, ax[0]), _dot(nn, ax[1]), _dot(nn, ax[2]), uv[j][0], uv[j][1],
                                  len(W[j]), 0)
                for bn, w in W[j]:
                    bp, ax = J[bn]
                    dv = _sub(V[j], bp)
                    vb += struct.pack("<if3f", bidx[bn], w, _dot(dv, ax[0]), _dot(dv, ax[1]), _dot(dv, ax[2]))
            tb = b"".join(struct.pack("<3i", cmap[t[0]], cmap[t[1]], cmap[t[2]]) for t in ct)
            nV, nT = len(order), len(ct)
            sn = "%s_%d" % (label, k) if len(chunks) == 1 else "%s_%d_%d" % (label, k, c)
            surf_names.append((sn, shape))
            ofsTri = 100
            ofsVerts = ofsTri + len(tb)
            ofsColl = ofsVerts + len(vb)
            ofsCollIdx = ofsColl + 4 * nV
            ofsEnd = ofsCollIdx + 4 * nV
            hdr = struct.pack("<4s64s8i", b"SKL ", sn.encode().ljust(64, b"\0"), nT, nV, 0, ofsTri, ofsVerts, ofsColl,
                              ofsEnd, ofsCollIdx)
            blobs.append(hdr + tb + bytes(vb) + struct.pack("<%di" % nV, *range(nV))
                         + struct.pack("<%di" % nV, *([0] * nV)))
    body = b"".join(blobs)
    total = 148 + len(bone_block) + len(body)
    head = struct.pack("<4si64s5i10i4i", b"SKMD", 5, ("ea_" + label).encode().ljust(64, b"\0"), len(blobs), nbones,
                       148, 148 + len(bone_block), total, *([0] * 10), 0, total, 0, total)
    return head + bone_block + body, surf_names


# Held props of the scene rigs (eaanimconv.ICS_PROP): the original's NPC weapon mesh as a static model in the frame of
# the EA object joint it rides (JO_object_R; the disc attaches the NPC weapon there unturned - its left-hand grip checks
# out on the walk / run / crouch clips, 3-6 cm from the barrel jacket). The scene clip writes that joint's frame onto
# tag_weapon_right, so the model is attached to that tag at offset 0 / angles 0. 52 u/m, the characters' scale; the tik
# is unscaled (an attached entity does not take the actor's 0.52)
# 0.7.46: an actor ignores the clip's tag channels (eaanimconv.HELD_CLIPS), so the prop also carries one clip per scene
# clip, named as the actor's scene alias (e.g. ea_ics_explainsplan_1): its root follows the object joint against
# the stock right hand, and the scene attaches it to "Bip01 R Hand" at 0 / 0 and plays that clip with the actor's
# (level.ea_held_hand)
HELD = {"ppsh": "NpcWpn_PPSH_Art_0"}
# 0.7.48: the disc characters (and their held props) take the light grid as it is - the original lights a character
# with its probe x texture (eairrad), and the grid now carries that probe. MOHAA's lightingSpherical would scale the
# grid by 0.18 over the worldspawn ambientlight (gl2 tr_sphere_shade.cpp RB_Sphere_ResetPointColors), which is why a
# 3x grid moved the cellar faces only 1.2-1.3x. EA_CHAR_GRIDLIGHT=0 = lightingSpherical as before
CHAR_RGBGEN = "lightingGrid" if os.environ.get("EA_CHAR_GRIDLIGHT", "1") != "0" else "lightingSpherical"
HELD_SCALE = 0.52      # the character tiks' scale: the hand-relative positions are model units


def held_props(stream, level, files, bone_block, log=print):
    """write models/human/ea_<level>_held_<key>.tik per HELD entry; returns the data-script lines"""
    import eaprops
    out = []
    S = eaprops._sob_store(stream)
    jt, ov, oc, orf, oe = struct.unpack_from("<5i", bone_block, 64)
    root = bone_block[:oe]                          # the stock root bone record (Bip01, pos + rot)
    mdir = "models/human/ea_%s" % level
    for key, part in HELD.items():
        ms = S.mesh(part) if part in S.models else None
        if not ms:
            log("eachar: held prop %s not in the level stream" % part)
            continue
        tex = eaprops._shapes(stream, {(x["tex"] or "").split("+")[0] for x in ms})
        surfs, tik_surf, sh = [], [], []
        for k, x in enumerate(ms):
            V = [tuple(v * 52.0 for v in q) for q in x["pos"]]
            N = [(0.0, 0.0, 0.0)] * len(V)
            for a, b, c in x["tris"]:
                fn_ = _cross(_sub(V[b], V[a]), _sub(V[c], V[a]))
                for i in (a, b, c):
                    N[i] = _add(N[i], fn_)
            N = [_norm(n) if any(n) else (0.0, 0.0, 1.0) for n in N]
            verts = [(V[j], N[j], x["uv"][j], [(0, 1.0, V[j])]) for j in range(len(V))]
            sn = "held_%s_%d" % (key, k)
            surfs.append((sn, verts, [tuple(tr) for tr in x["tris"]]))
            shape = (x["tex"] or "").split("+")[0]
            im = tex.get(shape)
            if im is None:
                continue
            tname = "textures/ea_%s/held_%s_%s.tga" % (level, key, shape.lower())
            files[tname] = _tga(im)
            shname = "ea_%s_held_%s_%s" % (level, key, shape.lower())
            sh.append("%s\n{\n\tcull none\n\t{\n\t\tmap %s\n\t\trgbGen %s\n\t}\n}\n" % (shname, tname, CHAR_RGBGEN))
            tik_surf.append("\tsurface %s shader %s\n" % (sn, shname))
        if any(len(s[1]) > TIKI_MAX_VERTS or len(s[2]) > TIKI_MAX_TRIS for s in surfs):
            log("eachar: held prop %s over the engine's surface limits; skipped" % part)
            continue
        files["%s/held_%s.skd" % (mdir, key)] = eaprops.write_skd("held_" + key, root, 1, surfs)
        allv = [v[0] for s in surfs for v in s[1]]
        lo = tuple(min(v[i] for v in allv) for i in range(3))
        hi = tuple(max(v[i] for v in allv) for i in range(3))
        rad = math.sqrt(max(_dot(lo, lo), _dot(hi, hi)))
        files["%s/held_%s.skc" % (mdir, key)] = eaprops.write_skc(
            0.05, ["Bip01 pos", "Bip01 rot"], [{"Bip01 pos": (0.0, 0.0, 0.0, 0.0), "Bip01 rot": (0.0, 0.0, 0.0, 1.0)}],
            (lo, hi), rad)
        hand_rows = []
        try:
            import eaanimconv
            clips = dict(eaanimconv.HELD_CLIPS)
        except Exception:
            clips = {}
        for alias, frs in sorted(clips.items()):
            pf = [{"Bip01 pos": tuple(p[k] * HELD_SCALE for k in range(3)) + (0.0,), "Bip01 rot": tuple(q)}
                  for p, q in frs]
            far = max(math.sqrt(sum(f["Bip01 pos"][k] ** 2 for k in range(3))) for f in pf) + rad
            files["%s/held_%s_%s.skc" % (mdir, key, alias)] = eaprops.write_skc(
                1.0 / 30.0, ["Bip01 pos", "Bip01 rot"], pf, ((-far,) * 3, (far,) * 3), far)
            hand_rows.append("\t%s held_%s_%s.skc\n" % (alias, key, alias))
            out.append('\tlevel.ea_held_hand["%s"] = 1' % alias)
        files.setdefault("scripts/ea_%s_chars.shader" % level, b"")
        files["scripts/ea_%s_chars.shader" % level] += "".join(sh).encode()
        tikp = "models/human/ea_%s_held_%s.tik" % (level, key)
        files[tikp] = (("TIKI\nsetup\n{\n\tscale 1.0\n\tpath %s\n\tskelmodel held_%s.skd\n%s}\n\ninit\n{\n\tserver\n"
                        "\t{\n\t\tclassname Animate\n\t}\n}\n\nanimations\n{\n\tidle held_%s.skc\n%s}\n") % (
            mdir, key, "".join(tik_surf), key, "".join(hand_rows))).encode()
        out.append('\tlevel.ea_held_tik["%s"] = "%s"' % (key, tikp))
        log("eachar: held prop %s -> %s (%d verts)" % (part, tikp, len(allv)))
    return out


def build(stream, level, mohaa_base, files, lines, log=print):
    """write each known character's model into the converted pak; the data script names its .tik"""
    if not mohaa_base:
        return 0
    sk = _stock_bones(mohaa_base)
    if not sk:
        log("eachar: stock skeleton not found in the install; characters keep the stock models")
        return 0
    bone_block, nbones, bidx = sk
    skel = easkin.skeleton(stream)
    made = 0
    jaw_rows, jaw_lines = [], []
    if JAW_ON and skel:
        rec, P = _jaw_bone(skel)
        if rec:
            bone_block, bidx = bone_block + rec, dict(bidx)
            bidx[JAW_NAME] = nbones
            nbones += 1
            JAW_POS["p"] = P
    # the level's own animations (eaanimconv: the MG gunner set, scene clips), one set for every character
    anim_block = ""
    if skel:
        try:
            import eaanimconv
            anim_block = eaanimconv.build(stream, level, bytes(72) + struct.pack("<3i", 0, nbones, 84) + bone_block,
                                          files, log=log, stock=_stock_reader(mohaa_base))
            for _rig, _turn in sorted(eaanimconv.ICS_TURN.items()):     # the map script turns the head look with it
                lines.append('\tlevel.ea_icsTurn["%s"] = %g' % (_rig, _turn))
            # [eafull r3] the scene rigs' single-frame state poses (EA FIDELITY C316: maps/coop_ea_1_11.scr ea_ics_pose)
            for _k, _al in sorted(eaanimconv.SCENE_POSE_OUT.get(level, {}).items()):
                lines.append('\tlevel.ea_icsPose["%s"] = "%s"' % (_k, _al))
            # [eafull r7] the rig entry / exit definitions (EA FIDELITY C330 / C331: maps/coop_ea_1_11.scr ea_rig_play)
            lines.extend(eaanimconv.RIG_IO_OUT.get(level, []))
            # [animgaps-14] the cover enter / exit clips' travel (world units: the tik's scale 0.52) and length, for the
            # engine's stop envelope (anim/idle.scr / runto_inopen.scr through coop_flstop)
            for _w, (_d, _t) in sorted(eaanimconv.COVER3_MOVE.get(level, {}).items()):
                lines.append('\tlevel.ea_cv3d["%s"] = %.1f\n\tlevel.ea_cv3t["%s"] = %.3f' % (_w, _d * 0.52, _w, _t))
            # [ealeft] the melee blow time on the chained lift + swing (anim/attack.scr), the injured turns' lengths
            # (coop_mod/eatactic.scr turns: the engine turns him over the clip)
            # [ealoco 2026-12-03] the locomotion starts / stops / steps: travel (world units), length, turn, for the
            # engine's stop envelope and the yaw the stop leaves him on (anim/ea_loco.scr)
            for _w, (_d, _t, _n) in sorted(eaanimconv.LOCO_MOVE.get(level, {}).items()):
                lines.append('\tlevel.ea_lod["%s"] = %.1f\n\tlevel.ea_lotm["%s"] = %.3f\n\tlevel.ea_lotn["%s"] = %.1f' % (
                    _w, _d, _w, _t, _w, _n))
            # [ealoco-eng] a turn in motion's straight-on travel before the path corner (anim/ea_loco.scr::turnwatch)
            for _w, _p in sorted(eaanimconv.LOCO_PRE.get(level, {}).items()):
                lines.append('\tlevel.ea_lopre["%s"] = %.1f' % (_w, _p))
            # [ealoco] the cover graph's direct moves this pak carries (anim/ea_cover.scr: level.ea_cvd["<from>|<to>"])
            for _w, (_al, _d, _t, _e) in sorted(eaanimconv.CVD_MOVE.get(level, {}).items()):
                lines.append('\tlevel.ea_cvd["%s"] = "%s"\n\tlevel.ea_cvdd["%s"] = %.1f\n\tlevel.ea_cvdt["%s"] = %.3f' % (
                    _w, _al, _al, _d, _al, _t))
            if eaanimconv.MELEE_LIFT_S > 0:
                lines.append('\tlevel.ea_meleet = %.3f' % (eaanimconv.MELEE_LIFT_S + 0.38))
            # [eaanim 2026-12-02] the cover hit / death reaction stems this pak carries (anim/ea_cover.scr plays only these)
            for _a in eaanimconv.CVR_ALIASES:
                lines.append('\tlevel.ea_cvr["%s"] = 1' % _a)
            # [eaanim r3] and every open-ground death's (ea_death_pick: the clear-path pick, FIDELITY C118)
            for _a, ((_ex, _ey), (_mx, _my)) in sorted(list(eaanimconv.CVR_TRAVEL.items()) + list(eaanimconv.DEATH_TRAVEL.items())):
                lines.append('\tlevel.ea_cvrd["%s"] = ( %.1f %.1f 0 )\n\tlevel.ea_cvrm["%s"] = ( %.1f %.1f 0 )' % (_a, _ex, _ey, _a, _mx, _my))
            # [ea100 2026-12-04] the fixed-fire aim poses' routes (anim/ea_fire.scr: level.ea_fsn["<from>|<to>"] = the next
            # pose) and the lengths of the pose switches, shots and cover throws (level.ea_fsl[alias])
            for _w, _n in sorted(eaanimconv.FS_NEXT.get(level, {}).items()):
                lines.append('	level.ea_fsn["%s"] = "%s"' % (_w, _n))
            for _w, _t in sorted(eaanimconv.FS_LEN.get(level, {}).items()):
                lines.append('	level.ea_fsl["%s"] = %.2f' % (_w, _t))
            for _w, _hx in sorted(eaanimconv.TURNS_INJ.items()):
                if int(_hx, 16) in eaanimconv.LAST_BANK_CLIPS:
                    lines.append('\tlevel.ea_turnit["%s"] = %.3f' % (_w, eaanimconv.LAST_BANK_CLIPS[int(_hx, 16)]))
        except Exception as e:     # never fail the conversion: the characters keep the stock animations only
            log("eachar: animations skipped (%s)" % e)
    if JAW_NAME in bidx:
        try:
            jaw_rows, jaw_lines = _jaw_clips(level, files, log)
        except Exception as e:
            log("eachar: talking jaw clips skipped (%s)" % e)
        if jaw_rows:
            if anim_block:
                anim_block = anim_block.rstrip().rstrip("}") + "\n" + "\n".join(jaw_rows) + "\n}\n"
            else:
                anim_block = "animations\n{\n\t$path models/human/ea_%s\n%s\n}\n" % (level, "\n".join(jaw_rows))
            lines.extend(jaw_lines)
            lines.append("\tlevel.ea_jawOn = 1")
    if skel and anim_block:
        try:
            lines.extend(held_props(stream, level, files, bone_block, log))
        except Exception as e:     # never fail the conversion: the scene keeps the actor's own weapon
            log("eachar: held props skipped (%s)" % e)
    for mname, chr_names, label in CHARS:
        m = read_model(stream, mname, chr_names)
        if not m or not m["meshes"]:
            continue
        sd = easkin.skin_data(stream, mname)
        if not skel or not sd or len(sd) != len(m["meshes"]) or any(x["wts"] is None for x in sd):
            log("eachar: %s: no disc skeleton / skin weights; the character keeps the stock model" % mname)
            continue
        skd, surfs = skin(m, sd, skel, bone_block, nbones, bidx, label)
        mdir = "models/human/ea_%s" % level
        files["%s/%s.skd" % (mdir, label)] = skd
        sets = [(label, m["textures"], tuple(n for n in chr_names if n not in m["outfits"]))]
        sets += [("%s_%s" % (label, n.lower()[-2:].lstrip("n")), t, (n,)) for n, t in sorted(m["outfits"].items())]
        for wear, tex_set, wearers in sets:
            shader_lines, tik_surf = [], []
            for sn, shape_f in surfs:
                shape, cut = (shape_f.split("#")[0], "#a" in shape_f) if shape_f else (None, False)
                im = tex_set.get(shape) if shape else None
                if im is None:
                    continue
                tname = "textures/ea_%s/%s_%s.tga" % (level, wear, shape.lower())
                files[tname] = _tga(im)
                shname = "ea_%s_%s_%s%s" % (level, wear, shape.lower(), "_a" if cut else "")
                if shname not in shader_lines:
                    shader_lines.append(shname)
                    files.setdefault("scripts/ea_%s_chars.shader" % level, b"")
                    files["scripts/ea_%s_chars.shader" % level] += (
                        "%s\n{\n\tcull none\n\t{\n\t\tmap %s\n%s\t\trgbGen %s\n\t}\n}\n\n" % (
                            shname, tname, "\t\tblendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA\n\t\tdepthWrite\n" if cut
                            else "", CHAR_RGBGEN)).encode()
                    # '#a' (GeoPrimState ABM_BLEND) pieces are alpha-BLENDED as on the disc: the German helmet carries a
                    # soft shadow card under its brim (alpha 0..222 gradient) that an alpha test drew as a solid black
                    # band across his eyes; the opaque texels still write depth
                tik_surf.append("\tsurface %s shader %s\n" % (sn, shname))
            axis = label.startswith(("german", "ss_"))   # as the stock German tiks: 'german' and the German dialogue
            tik = ("TIKI\nsetup\n{\n\tscale 0.52\n\tpath %s\n\tskelmodel %s.skd\n%s\tpath models/human/protoanimations\n"
                   "\tradius 20\n}\n\ninit\n{\n\tserver\n\t{\n\t\tclassname Actor\n\t\tsetsize \"-16 -16 0\" \"16 16 92\"\n"
                   "\t\t%s\n\t\thealth 100\n\t}\n}\n\n$include models/human/animation/dialogue/%s.tik\n"
                   "%s\n$include models/human/new_generic_human.tik\n") % (
                mdir, label, "".join(tik_surf), "german" if axis else "american",
                "generic_dialogue_german" if axis else "generic_dialogue_ru", anim_block)
            tikp = "models/human/ea_%s_%s.tik" % (level, wear)
            files[tikp] = tik.encode()
            for chr_name in wearers:
                lines.append('\tlevel.ea_chr_tik["%s"] = "%s"' % (chr_name, tikp))
                if chr_name in OWN:
                    lines.append('\tlevel.ea_chr_own["%s"] = 1' % chr_name)
        log("eachar: %s -> %s (%d sub-meshes, %d verts, textures %s, %s)" % (
            mname, tikp, len(surfs), sum(len(x[0]) for x in m["meshes"]), sorted(m["textures"]),
            "smoothed" if m.get("smoothed") else "own mesh"))
        made += 1
    return made
