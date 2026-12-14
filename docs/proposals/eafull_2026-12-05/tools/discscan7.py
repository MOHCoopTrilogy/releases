"""eafull r7: disc-wide raw scan (every file on the user's disc image + DEFAULT.XBE, VIV archive members expanded):
names, CRC32s and ids, LE and BE, ASCII and UTF-16. Usage: discscan7.py term [term...]  (term = text or 0xHEX)"""
import sys, struct, zlib, collections
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common
from flcore import Disc
D = Disc(common.EA_ISO)
pats = {}
for t in sys.argv[1:]:
    if t.startswith("0x"):
        v = int(t, 16); pats[t + " LE"] = struct.pack("<I", v); pats[t + " BE"] = struct.pack(">I", v)
    else:
        for v in {t, t.lower(), t.upper()}:
            pats["'%s'" % v] = v.encode(); pats["'%s' u16" % v] = v.encode("utf-16-le")
            c = zlib.crc32(v.encode()) & 0xffffffff
            pats["crc('%s')=%08x LE" % (v, c)] = struct.pack("<I", c)
            pats["crc('%s')=%08x BE" % (v, c)] = struct.pack(">I", c)
files = sorted(D.index)
srcs = [("DEFAULT.XBE(tools copy)", open("default.xbe", "rb").read())]
nb = 0
hits = collections.defaultdict(list)
def scan(name, b):
    global nb
    nb += len(b)
    low = b.lower()
    for k, p in pats.items():
        hay = low if (p.isascii() and not k.endswith(("LE", "BE")) and "u16" not in k) else b
        q = p.lower() if hay is low else p
        i = hay.find(q)
        while i >= 0:
            hits[k].append("%s@%x" % (name, i))
            if len(hits[k]) > 40: break
            i = hay.find(q, i + 1)
for n, b in srcs: scan(n, b)
nf = 1
nrp = [0]
def refpack(src):
    """EA RefPack (0x10FB / 0x11FB header), the public format"""
    i = 2
    big = src[0] & 0x80
    n = 4 if big else 3
    if src[0] & 0x01: i += n
    usize = int.from_bytes(src[i:i + n], "big"); i += n
    out = bytearray()
    while i < len(src):
        b0 = src[i]
        if b0 < 0x80:
            b1 = src[i + 1]; i += 2
            lit = b0 & 3; out += src[i:i + lit]; i += lit
            ln = ((b0 & 0x1c) >> 2) + 3; off = ((b0 & 0x60) << 3) + b1 + 1
        elif b0 < 0xc0:
            b1, b2 = src[i + 1], src[i + 2]; i += 3
            lit = b1 >> 6; out += src[i:i + lit]; i += lit
            ln = (b0 & 0x3f) + 4; off = ((b1 & 0x3f) << 8) + b2 + 1
        elif b0 < 0xe0:
            b1, b2, b3 = src[i + 1], src[i + 2], src[i + 3]; i += 4
            lit = b0 & 3; out += src[i:i + lit]; i += lit
            ln = ((b0 & 0x0c) << 6) + b3 + 5; off = ((b0 & 0x10) << 12) + (b1 << 8) + b2 + 1
        elif b0 < 0xfc:
            lit = ((b0 & 0x1f) << 2) + 4; i += 1; out += src[i:i + lit]; i += lit; continue
        else:
            lit = b0 & 3; i += 1; out += src[i:i + lit]; break
        st = len(out) - off
        for k in range(ln): out.append(out[st + k])
    return bytes(out)
for p in [f for f in files if not f.upper().endswith("LEVEL_A.STR")]:
    try: b = D.read(p)
    except Exception as e: print("skip", p, e); continue
    nf += 1
    scan(p, b)
    if p.lower().endswith((".viv", ".big")):
        try:
            import viv
            for mn, off, sz in viv.parse_toc(b):
                mb = b[off:off + sz]
                if mb[:2] in (bytes([0x10, 0xfb]), bytes([0x11, 0xfb])):
                    mb = refpack(mb); nrp[0] += 1
                nf += 1; scan(p + "::" + mn, mb)
        except Exception as e:
            print("viv?", p, e)
    if p.lower().endswith(".rez"):
        try:
            import rez
            for e in rez.entries(b):
                nf += 1; scan(p + "::" + e[0], rez.payload(b, e))
        except Exception as e:
            print("rez?", p, e)
print("files scanned %d (refpack members %d), bytes %.1f MB" % (nf, nrp[0], nb / 1e6))
for k in pats:
    print("%-44s %d hits %s" % (k, len(hits[k]), " ".join(hits[k][:12])))
