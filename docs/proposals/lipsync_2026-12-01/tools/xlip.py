#!/usr/bin/env python3
r"""[lipsync 2026-12-01] xemu reference of a talking disc character (LOCAL ONLY). Run from H:\hzm_work\ref_xemu\tools with
the reference xemu already launched by xemu_safe_launch.sh (REF_GDB=4456), under a SOLO screen_slot hold.
    xlip.py <outdir> <snapshot> <tp x,y,z metres> <face x,y disc units> <secs> [pitch_ms]
loadvm <snapshot>, teleport, face the point, then a breakpoint on the lip-sync start (XBE 0x66240: [esp+4] = the lip
animation id, ecx = the character) while the window is grabbed as fast as it goes (by handle); every grab and every
hit is stamped with the game tick (float 0x185f3c, 60/s) so the frames line up with the clip."""
import os, sys, time, struct, json, threading
sys.path.insert(0, r"H:\hzm_work\ref_xemu\tools")
import ref, tp, fl_face  # noqa: E402
from gdbc import Gdb  # noqa: E402

out, snap = sys.argv[1], sys.argv[2]
TP = tuple(float(v) for v in sys.argv[3].split(","))
FACE = tuple(float(v) for v in sys.argv[4].split(","))
SECS = float(sys.argv[5])
PITCH = int(sys.argv[6]) if len(sys.argv) > 6 else 0
os.makedirs(out, exist_ok=True)
LIPF = 0x66240
TICK = 0x185f3c

ref.hmp("loadvm %s" % snap, wait=3.0)
time.sleep(2.0)
g = Gdb(4456)
print("teleport copies", tp.run(g, TP))
g.cont(); g.s.close()
time.sleep(0.8)
print("face", fl_face.face(FACE[0], FACE[1]))
if PITCH:
    ref.seq("rd:%d" % PITCH) if PITCH > 0 else ref.seq("ru:%d" % -PITCH)

hits, grabs = [], []
stop = threading.Event()


def grabber():
    k = 0
    while not stop.is_set():
        try:
            im = ref.grab()
        except Exception:
            time.sleep(0.01)
            continue
        if im is None:
            continue
        t = time.time()
        p = os.path.join(out, "g%05d.jpg" % k)
        im.save(p, quality=92)
        grabs.append((k, t))
        k += 1


g = Gdb(4456)
g.bp(LIPF)
t0 = time.time()
th = threading.Thread(target=grabber, daemon=True)
th.start()
g.cont()
while time.time() - t0 < SECS:
    p = g.wait(0.5)
    if p is None:
        continue
    r = g.regs()
    esp = r.get("esp")
    try:
        lid = struct.unpack("<H", g.mem(esp + 4, 2))[0]
        ecx = r.get("ecx", 0)
        tick = g.f32(TICK)
    except Exception as e:
        lid, ecx, tick = -1, 0, -1
        print("read failed", e)
    hits.append({"t": time.time() - t0, "id": lid, "char": "%08x" % ecx, "tick": tick})
    print("LIP START id %d char %08x tick %.0f at %.2f s" % (lid, ecx, tick, time.time() - t0))
    g.bp(LIPF, False)
    g.cmd("s")
    g.bp(LIPF)
    g.cont()
try:
    g.interrupt()
    g.bp(LIPF, False)
    g.cont()
except Exception as e:
    print("bp cleanup", e)
stop.set()
th.join(5)
json.dump({"hits": hits, "grabs": [(k, t - t0) for k, t in grabs]}, open(os.path.join(out, "xlip.json"), "w"), indent=1)
print("grabs", len(grabs), "hits", hits)
