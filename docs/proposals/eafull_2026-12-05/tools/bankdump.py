"""eafull r2: dump the EA locomotion bank as DEFAULT.XBE builds it (entry = 0x5ebb0(crc, graph, kind, p0..p3);
variants = (slot, crc) nodes appended to entry+0x88). Simple register tracker over the builder."""
import sys, json, re, capstone
sys.path.insert(0, r"H:\hzm_work\trace101")
import xbe
img, base = xbe.image(r"H:\hzm_work\eafull\tools\default.xbe")
sc = json.load(open(r"H:\hzm_work\eafull\tools\statecrc.json"))
nm = lambda c: str(c) if isinstance(c, str) else sc.get("%08x" % c, "%08x" % c).split(" / ")[0].replace("Locomotion:", "")
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
a0, a1 = int(sys.argv[1], 16), int(sys.argv[2], 16)
regs = {}; pushes = []; cur = None; out = []
for i in md.disasm(img[a0 - base:a1 - base], a0):
    m, o = i.mnemonic, i.op_str
    r = re.match(r"(e[a-z]x|e[sb]p|e[sd]i), (0x[0-9a-f]+|\d+)$", o)
    if m == "mov" and r: regs[r.group(1)] = int(r.group(2), 0)
    elif m == "xor" and re.match(r"(\w+), \1$", o): regs[o.split(",")[0]] = 0
    elif m == "push":
        pushes.append(int(o, 0) if re.match(r"(0x[0-9a-f]+|\d+)$", o) else regs.get(o, o))
    elif m == "call" and o == "0x5ebb0":
        a = pushes[-1:-8:-1]; cur = [nm(a[0]), a[2:]]; out.append(cur); pushes = []
        print("%x %-62s kind %s p %s" % (i.address, cur[0], a[2], a[3:]))
    elif m == "call": pushes = []
    elif m == "mov" and cur and re.match(r"dword ptr \[ecx \+ 4\], (e\w+)", o):
        v = regs.get(o.split(", ")[1]); s = regs.get("edx") if o.endswith("edx") else None
    if m == "mov" and re.match(r"dword ptr \[(eax|ecx) \+ 0x(8c|94)\], ", o):
        pass
    if i.address >= a1: break
# variant nodes: (slot, crc) written as [ecx] = slot, [ecx+4] = crc after a 0x10 alloc
print("--- variant nodes")
last = None; slot = None
for i in md.disasm(img[a0 - base:a1 - base], a0):
    m, o = i.mnemonic, i.op_str
    if m == "call" and o == "0x5ebb0": last = i.address
    r = re.match(r"(e\w\w), (0x[0-9a-f]+|\d+)$", o)
    if m == "mov" and r:
        v = int(r.group(2), 0)
        if "%08x" % v in sc: print("  after %x slot %s %s" % (last or 0, slot, nm(v)))
        elif v < 16: slot = v
