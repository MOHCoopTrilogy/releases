r"""Release gate: a real client loads every campaign map once, on the map change of a dedicated server (the way a coop game gets
there).  A server boot does not see a client that crashes while it loads (m6l3b, 2026-12-24).
  python mapload_gate.py --folder <folder> [--maps a,b,c] [--port 15300] [--stay 12] [--out <json>]
<folder>: openmohaa.exe, omohaaded.exe, cgame.dll, game.dll, renderers, dlls, home\maintt and srvhome\maintt with the release paks.
Several runs side by side: one folder, one port block and one part of the map list each (--part 1/4).  One muted client per run.
A map that fails on the change is tried again as a first load.  Exit 0 = every map loaded on the change and the client stayed."""
import argparse, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "byoaudit")]
os.environ["ALSOFT_DRIVERS"] = "null"
import byoclient as b  # noqa: E402
MAPS = ("m1l1 m1l2a m1l2b m1l3a m1l3b m1l3c m2l1 m2l2a m2l2b m2l2c m2l3 m3l1a m3l1b m3l2 m4l0 m4l1 m4l2 m4l3 m5l1a m5l1b m5l2a m5l2b "
        "m5l3 m6l1a m6l1b m6l1c m6l2a m6l2b m6l3a m6l3b m6l3c m6l3d m6l3e t1l1 t1l2 t1l3 t2l1 t2l2 t2l3 t2l4 t3l1 t3l2 "
        "e1l1 e1l2 e1l3 e1l4 e2l1 e2l2 e2l3 e3l1 e3l2 e3l3 e3l4").split()
NAME = "maploader"
VK_F8 = 0x77      # the prompt at a gun mount, on by hand: a client was once lost when the map changed with it up (it drew while the next map loaded)


class Pair:
    def __init__(self, a, m, tag):
        self.a, self.m, self.tag = a, m, tag
        S = [("coop_dev", "1"), ("sv_maxbots", "0"), ("coop_health", "5000")]
        self.s = b.Server(m, sets=S, folder=a.folder, port=a.port)
        self.c = b.Client(m, folder=a.folder, port=a.port + 1, w=640, h=360, name=NAME, connect="127.0.0.1:%d" % a.port,
                          sets=[("com_maxfps", "40"), ("com_maxfpsUnfocused", "40")],
                          cfg=['bind F8 "set coop_braceAvail 1; echo MOUNTPROMPT ON"'])
        self.n = 0

    def up(self):
        self.s.__enter__()
        if not self.s.wait(r"initialising coop weapon loadout", 200):
            return "server never came up"
        self.c.__enter__()
        return self.seen(0)

    def seen(self, at):
        """the client reached the map and is still there after the stay"""
        try:
            if not self.s.wait(r"CS_ACTIVE for " + NAME, 200, at, clients=(self.c,)):
                return "client never entered"
            t = time.time()
            while time.time() - t < self.a.stay:
                self.c.check(); time.sleep(0.5)
        except RuntimeError as e:
            p = self.c.c.proc if self.c.c else None
            code = p.poll() if p else None
            return "%s (exit code %s)" % (e, "none" if code is None else "0x%08x" % (code & 0xffffffff))
        return ""

    def change(self, m):
        self.n += 1; self.prompt = ""
        if self.n % 2:      # every second change with the mount prompt up
            k = b.log_size(self.c.log)
            for _ in range(3):
                self.c.c.post_key(VK_F8)
                if self.c.wait(r"MOUNTPROMPT ON", 3, k): self.prompt = " + prompt"; break
            else: return "the mount prompt could not be switched on"
        at = b.log_size(self.s.log); self.s.rcon("map " + m); return self.seen(at)

    def down(self):
        for x, n in ((self.c, "client"), (self.s, "server")):
            try:
                if os.path.exists(x.log) and self.a.out: x_log = b.read_log(x.log); open("%s.%s_%s.log" % (self.a.out, self.tag, n), "w", encoding="latin-1", newline="").write(x_log[-400000:])
            except Exception as e: print("log:", e)
            try: x.__exit__(None, None, None)
            except Exception as e: print("exit:", e)


def main():
    p = argparse.ArgumentParser(); p.add_argument("--folder", required=True); p.add_argument("--maps"); p.add_argument("--part", default="1/1")
    p.add_argument("--port", type=int, default=15300); p.add_argument("--stay", type=int, default=12); p.add_argument("--out"); a = p.parse_args()
    k, n = map(int, a.part.split("/")); L = a.maps.split(",") if a.maps else MAPS
    if not a.maps:
        c = -(-len(L) // n); L = L[max(0, (k - 1) * c - 1):k * c]      # one map of overlap: every change is made once
    R, P = {}, None
    for m in L:
        t = time.time(); how = "change" if P else "first load"
        if P: r = P.change(m); how += P.prompt
        else: P = Pair(a, m, m); r = P.up()
        R[m] = dict(how=how, bad=r, secs=round(time.time() - t))
        print("%-6s %-17s %s (%d s)" % (m, how, r or "ok", R[m]["secs"]), flush=True)
        if r:
            P.tag = m; P.down(); P = Pair(a, m, m + "_again"); r2 = P.up(); R[m]["again"] = r2 or "ok"
            print("%-6s %-17s %s" % (m, "again", r2 or "ok"), flush=True)
            if r2: P.down(); P = None
    if P: P.tag = "last"; P.down()
    bad = [m for m in R if R[m]["bad"]]
    print("mapload_gate: %s, %d maps%s" % ("FAIL" if bad else "PASS", len(R), " - " + ", ".join(bad) if bad else ""))
    if a.out: json.dump(R, open(a.out, "w"), indent=1)
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
