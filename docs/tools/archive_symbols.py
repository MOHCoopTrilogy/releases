"""archive_symbols.py <engine dir> <out dir | --check> <build folder>...   (bug-14285)
The PDB + linker MAP of every shipped program, taken from the build folder whose binary is byte-identical to the shipped one; the PDB's GUID
must be the one the binary names. Any program without a match = exit 1. --check copies nothing (publish preflight)."""
import hashlib, os, shutil, struct, sys

PROGS = {"openmohaa.exe": r"Release\openmohaa", "omohaaded.exe": r"Release\omohaaded", "game.dll": r"code\server\fgame\Release\game",
         "cgame.dll": r"code\client\cgame\Release\cgame", "renderer_opengl1.dll": r"code\renderercommon\renderergl1\Release\renderer_opengl1",
         "renderer_opengl2.dll": r"code\renderercommon\renderergl2\Release\renderer_opengl2"}


def read(p):
    with open(p, "rb") as f: return f.read()


def bin_guid(b):
    i = b.rfind(b"RSDS")
    return b[i + 4:i + 20] if i >= 0 else None


def pdb_guid(b):
    """MSF 7.0: superblock -> directory -> stream 1 (the PDB info stream): version, signature, age, GUID"""
    page, _, _, dirsize, _, mapblk = struct.unpack_from("<6I", b, 32)
    pages = lambda n: 0 if n == 0xffffffff else (n + page - 1) // page
    d = b"".join(b[x * page:x * page + page] for x in struct.unpack_from("<%dI" % pages(dirsize), b, mapblk * page))[:dirsize]
    n = struct.unpack_from("<I", d, 0)[0]; size = struct.unpack_from("<%dI" % n, d, 4)
    first = struct.unpack_from("<I", d, 4 + 4 * n + 4 * pages(size[0]))[0]
    return b[first * page + 12:first * page + 28]


def main(a):
    if len(a) < 3: sys.exit(__doc__)
    eng, out, builds = a[0], a[1], a[2:]; bad = 0; copied = 0
    for name, rel in PROGS.items():
        ship = read(os.path.join(eng, name)); want = hashlib.sha256(ship).digest(); src = None
        for b in builds:
            p = os.path.join(b, rel + os.path.splitext(name)[1])
            if os.path.isfile(p) and hashlib.sha256(read(p)).digest() == want: src = os.path.join(b, rel); break
        if not src: print("symbols: %s: no build folder holds the shipped file" % name); bad += 1; continue
        if not os.path.isfile(src + ".pdb") or bin_guid(ship) is None or pdb_guid(read(src + ".pdb")) != bin_guid(ship):
            print("symbols: %s: the PDB in %s is missing or of another build" % (name, src)); bad += 1; continue
        if out == "--check": continue
        os.makedirs(out, exist_ok=True)
        for e in (".pdb", ".map"):
            if os.path.isfile(src + e): shutil.copy2(src + e, os.path.join(out, os.path.basename(src) + e)); copied += 1
    if bad: print("symbols: %d program(s) without matching symbols" % bad); return 1
    print("symbols: all %d programs match their PDB" % len(PROGS) + ("" if out == "--check" else ", %d files -> %s" % (copied, out)))
    return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
