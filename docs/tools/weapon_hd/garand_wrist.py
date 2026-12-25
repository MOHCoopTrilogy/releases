"""garand_wrist.py - bug-14026: gives garand_scoped_coop.skd / garand_silenced_coop.skd back the wrist, the back of the
receiver and the trigger guard that the scope build of 2026-10-26 cut away.

The two mod meshes are the author's meshes (zzzzz_xw_weapons.pk3, same vertices) with a new scope tube and eyepiece ring;
that build dropped 183 triangles of Skin4 and 233 of Skin8. Both surfaces are copied back whole from the author's mesh.

The scope build's files ship in the assets_tey side pak only (not in git); the repaired ones go into the mod tree (git add -f),
whose pak loads after it.

    python garand_wrist.py [--check]
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vfs  # noqa: E402

# shipped by gen_smallfix_pak.py: a file under models/ of the mod tree would make every player load a big pak again
MOD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "smallfix")
SURF = ("Skin4", "Skin8")


def parts(b):
    """header, [(surface name, bytes)], the rest; and where the surfaces start"""
    nsurf, nbones, ofsb, ofss, ofse = struct.unpack_from("<5i", b, 72)
    off, out = ofss, []
    for _ in range(nsurf):
        end = struct.unpack_from("<i", b, off + 68 + 24)[0]
        out.append((b[off + 4:off + 68].split(b"\0")[0].decode("latin-1"), b[off:off + end]))
        off += end
    return ofss, off, out


def bones(b):
    nb, ofsb = struct.unpack_from("<2i", b, 76)
    out, off = [], ofsb
    for _ in range(nb):
        out.append(b[off:off + 64])
        off += struct.unpack_from("<i", b, off + 80)[0]
    return out


def build(name):
    rel = "models/weapons/garand/%s" % name
    a = vfs.read(rel + ".skd")
    ix = vfs.index()[rel + "_coop.skd"]
    c = vfs.read(rel + "_coop.skd", [i for i, x in enumerate(ix) if x[0].endswith("assets_tey.pk3")][0])
    assert bones(a) == bones(c)[:len(bones(a))], "other skeleton"
    src = dict(parts(a)[2])
    s, e, P = parts(c)
    new = b"".join(src[n] if n in SURF else q for n, q in P)
    d = len(new) - (e - s)
    h = bytearray(c[:s])
    # every header offset behind the surfaces moves with them
    for o in range(80, min(148, len(h)), 4):
        v = struct.unpack_from("<i", c, o)[0]
        if o != 84 and v >= e and v <= len(c):
            struct.pack_into("<i", h, o, v + d)
    return rel + "_coop.skd", c, bytes(h) + new + c[e:]


if __name__ == "__main__":
    bad = 0
    for name in ("garand_scoped", "garand_silenced"):
        rel, old, new = build(name)
        dst = os.path.join(MOD, rel)
        have = os.path.exists(dst) and open(dst, "rb").read() == new
        print(rel, len(old), "->", len(new), "ok" if have else "WRITE")
        if "--check" in sys.argv:
            bad |= not have
        elif not have:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, "wb").write(new)
    sys.exit(bad)
