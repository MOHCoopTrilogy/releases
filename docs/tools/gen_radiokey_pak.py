"""gen_radiokey_pak.py - the SETUP key on the 3D GAMEPLAY radio, in a pak of its own (v1.10.114, first-launch setup).

    python docs/tools/gen_radiokey_pak.py build    # write hzm-mohaa-coop-mod/zzzzzzzzzzzzzzz_coop_radiokey.pk3
    python docs/tools/gen_radiokey_pak.py check    # exit 1 unless the pak equals a rebuild and the gates hold

The menu lives in zzzzzzzzzzzzzz_hzm_menus3d.pk3 (149 MB): one more z in the name here wins over it, and nobody downloads that
pak again for one key. When menus3d is next rebuilt with the key in it, delete this pak and this script.
Gate: the file is the menus3d member plus the two rGASetup* widgets, nothing else (needs the pak; path in HZM_MENUS3D or the GOG root).
"""
import io, os, re, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NAME = "ui/hzm_radio3d_gameplay.urc"
SRC = os.path.join(ROOT, "docs", "tools", "assets", "radiokey", *NAME.split("/"))
PAK = os.path.join(ROOT, "hzm-mohaa-coop-mod", "z" * 15 + "_coop_radiokey.pk3")
M3D = os.environ.get("HZM_MENUS3D") or r"G:\GOG\Medal of Honor - Allied Assault War Chest\maintt" + "\\" + "z" * 14 + "_hzm_menus3d.pk3"


def render():
    b = open(SRC, "rb").read().replace(b"\r\n", b"\n")
    fails = []
    t = b.decode("latin-1")
    bare, n = re.subn(r'resource\n(?:Label|Button)\n\{\n\tname "rGASetup(?:Art)?"\n.*?\n\}\n', "", t, flags=re.S)
    if n != 2:
        fails.append("%d rGASetup widgets, want 2" % n)
    if 'stuffcommand "exec ui/setup/open.cfg"' not in t:
        fails.append("the key does not open the setup")
    if os.path.exists(M3D):
        old = zipfile.ZipFile(M3D).read(NAME).decode("latin-1").replace("\r\n", "\n")
        if bare != old:
            fails.append("more than the SETUP key differs from the menus3d member: make the file again from the current one")
    else:
        fails.append("no menus3d pak to compare with: " + M3D)
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w") as z:
        i = zipfile.ZipInfo(NAME, (2026, 12, 23, 0, 0, 0))
        i.external_attr = 0
        i.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(i, b, compresslevel=9)
    return bio.getvalue(), fails


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("build", "check"):
        print(__doc__)
        return 2
    data, fails = render()
    if sys.argv[1] == "build" and not fails:
        open(PAK, "wb").write(data)
    elif not os.path.exists(PAK) or open(PAK, "rb").read() != data:
        fails.append("the pak is missing or differs, run build")
    for f in fails:
        print("gen_radiokey_pak FAIL:", f)
    if not fails:
        print("radiokey pak ok: %d bytes" % len(data))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
