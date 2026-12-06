"""[flsnd 2026-12-06] the AEMS blocks a .cbs builds: push M; store [0]; push E; store [1] (Player.cbs 0x1a5c = the traced
{1, 31} dry-fire send, 0x29fd1). -> {(module, event): [(file, offset)]} for every cbs of a level (level files + comp.viv)"""
import sys, struct, re
sys.path.insert(0, r"H:\hzm_work\flsnd\root\docs\tools\frontline"); sys.path.insert(1, r"H:\hzm_work\flsnd\audit")
import common, flcore
RX = re.compile(rb"\x11\x00\x00\x00(.{4})\x0f\x00\x02\x00\x1c\x00\x00\x00\x11\x00\x00\x00(.{4})\x0f\x00\x02\x00\x1c\x00\x01\x00", re.S)
def sends(lv, disc=None):
    disc = disc or flcore.Disc(common.FL_ISO)
    L = flcore.Level(disc, lv)
    out = {}
    for n, d in list(L.comp.items()) + list(L.files.items()):
        if not n.lower().endswith(".cbs"):
            continue
        for m in RX.finditer(d):
            k = (struct.unpack("<i", m.group(1))[0], struct.unpack("<i", m.group(2))[0])
            out.setdefault(k, []).append((n, hex(m.start())))
    return out
if __name__ == "__main__":
    for lv in sys.argv[1:]:
        s = sends(lv)
        for mod in sorted({k[0] for k in s}):
            print(lv, "module", mod, sorted({k[1] for k in s if k[0] == mod}))
