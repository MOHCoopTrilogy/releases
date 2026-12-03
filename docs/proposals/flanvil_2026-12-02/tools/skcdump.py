"""[flanvil] root / feet track of a converted skc: skcdump.py <pak> alias,..."""
import struct, sys, zipfile
def load(b):
    fr_t = struct.unpack_from("<f", b, 16)[0]
    nch, ofc, nfr = struct.unpack_from("<3i", b, 36)
    names = [b[ofc + 32 * i: ofc + 32 * i + 32].split(b"\0")[0].decode() for i in range(nch)]
    frames = []
    for f in range(nfr):
        o = 48 + 48 * f
        delta = struct.unpack_from("<3f", b, o + 28)
        ov = struct.unpack_from("<i", b, o + 44)[0]
        vals = {names[c]: struct.unpack_from("<4f", b, ov + 16 * c) for c in range(nch)}
        frames.append((delta, vals))
    return fr_t, names, frames
if __name__ == "__main__":
    z = zipfile.ZipFile(sys.argv[1]); nl = z.namelist()
    for a in sys.argv[2].split(","):
        n = next(x for x in nl if x.endswith("/%s.skc" % a))
        ft, names, fr = load(z.read(n))
        if a == sys.argv[2].split(",")[0]:
            print([x for x in names if "pos" in x][:12])
        def p(f, ch): return tuple(round(v, 1) for v in fr[f][1].get(ch, (0, 0, 0, 0))[:3])
        print(a, "frames", len(fr), "ft %.3f" % ft, "root0", p(0, "Bip01 pos"), "rootN", p(-1, "Bip01 pos"),
              "deltasum", tuple(round(sum(f[0][i] for f in fr), 1) for i in range(3)))
