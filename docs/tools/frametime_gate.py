r"""Release gate [bug-14041]: frame time with ten damaged men in view against the last release.  v1.10.114 nearly shipped heads
that cost 130 ms a frame as soon as ten of them were in view; every still and clip of ONE head looked fine.
  python -I frametime_gate.py --old <folder> --new <folder> [--paks <folder>] [--rounds 4] [--limit 0.3] [--out <json>]
--old / --new: a folder each with openmohaa.exe, cgame.dll, game.dll, the renderers, SDL2.dll, OpenAL64.dll, libcurl.dll and paks\
(or --paks for both). One muted client at a time on the second screen, old and new in turn, no frame cap; nothing else may run
(take the heavy lock with the word SOLO). Ten soldiers stand in front of the player: whole, then hit in the face three times, then
until the head is gone. PASS (exit 0) = in every state the new median is at most --limit ms over the old one."""
import argparse, json, os, re, shutil, statistics, sys, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "byoaudit")]
os.environ["ALSOFT_DRIVERS"] = "null"
MAP, PORT, PAK = "m5l1a", 14990, "z" * 38 + "_frametime.pk3"
STATES = ("whole", "three hits in the face", "head destroyed")
SCR = """main:{
	while( $player == NULL || $player.size < 1 ){ wait 0.5 }
	local.p = $player[1]
	while( !( isAlive local.p ) || local.p.dmteam == "spectator" ){ wait 0.5 }
	wait 6
	thread clean
	local.p nodamage
	local.f = angles_toforward ( 0 local.p.viewangles[1] 0 )
	local.l = angles_toleft ( 0 local.p.viewangles[1] 0 )
	for( local.i = 1; local.i <= 10; local.i++ ){
		local.a = spawn models/human/german_wehrmact_soldier.tik
		local.a.origin = local.p.origin + ( vector_scale local.f 95 ) + ( vector_scale local.l ( ( local.i - 5.5 ) * 17 ) )
		local.a.angles = ( 0 ( local.p.viewangles[1] + 180 ) 0 )
		local.a.targetname = "ftman"
		local.a.enableEnemy = 0
		local.a.fixedleash = 1
		local.a.leash = 0
		local.a.health = 90000
		local.a physics_off
		local.a ai_off
	}
	wait 2
	println ( "^~^~^ FT ready " + $ftman.size )
	while( 1 ){
		wait 0.25
		if( getcvar( "ft_hits" ) == "" ){ continue }
		local.n = int( getcvar( "ft_hits" ) )
		setcvar "ft_hits" ""
		for( local.k = 1; local.k <= local.n; local.k++ ){
			for( local.i = 1; local.i <= $ftman.size; local.i++ ){
				local.a = $ftman[local.i]
				local.h = local.a gettagposition "Bip01 Head"
				local.s = ( ( local.k - 1 ) % 3 ) - 1
				if( local.a == NULL ){ continue }
				if( isAlive local.a ){ local.a.health = 90000 }
				local.a damage local.p 40 local.p ( local.h + ( vector_scale local.l ( local.s * 3 ) ) + ( vector_scale local.f -4 ) ) local.f ( vector_scale local.f -1 ) 0 0 9 0
			}
			wait 0.15
		}
		wait 4
		println ( "^~^~^ FT hit " + local.n + " men " + $ftman.size )
	}
}end
clean:{
	while( 1 ){
		for( local.i = 1; local.i <= $axis.size; local.i++ ){ if( $axis[local.i] != NULL && $axis[local.i].targetname != "ftman" ){ $axis[local.i] remove } }
		wait 1
	}
}end
"""


def one(folder, paks, tag, shots):
    import byoclient as b
    mt = os.path.join(folder, "home", "maintt"); os.makedirs(mt, exist_ok=True)
    for f in os.listdir(mt):
        if f.endswith(".pk3"): os.remove(os.path.join(mt, f))
    for f in os.listdir(paks):
        if f.endswith(".pk3"): os.link(os.path.join(paks, f), os.path.join(mt, f))
    code = zipfile.ZipFile(os.path.join(paks, "zzzzzz_co-op_hzm_mod_code.pk3")); m = code.read("maps/%s.scr" % MAP)
    i = m.index(b"\n", m.index(b"waitthread coop_mod/main.scr::main")) + 1
    with zipfile.ZipFile(os.path.join(mt, PAK), "w") as z:
        z.writestr("maps/%s.scr" % MAP, m[:i] + b"thread dztest/ft.scr::main\r\n" + m[i:]); z.writestr("dztest/ft.scr", SCR)
    R = {}
    try:
        with b.Client(MAP, folder=folder, port=PORT, w=1152, h=648, name="ft", cfg=[
                "set com_maxfps 0", "set com_maxfpsUnfocused 0", "set r_swapInterval 0", "seta coop_gore 2", "set coop_dynWeather 0", "set r_gfxProbe 3", "set coop_hudOff 1",
                'bind F9 "+attackprimary"', "set coop_limbNeck 0"], sets=[("r_swapInterval", "0")]) as c:
            proc = c.c.proc; assert c.wait(r"Detected Coop for ft", 420), "no player"
            time.sleep(6); c.c.post_key(0x78, 200); assert c.wait(r"FT ready 10", 90), "the ten men never stood"
            for st, hits in zip(STATES, (0, 3, 15)):
                if hits:
                    n = b.log_size(c.log); c.rcon("set ft_hits %d" % hits); assert c.wait(r"FT hit %d men 10" % hits, 60, n), "hits never landed"
                n = b.log_size(c.log); c.rcon("gfxresettiming"); time.sleep(5); c.rcon("gfxprobe"); q = c.wait(r"wall_frame p50=(\S+) p99=(\S+)", 20, n); assert q, "no timing"
                R[st] = (float(q.group(1)), float(q.group(2)))
                if shots: c.grab and c.rcon("screenshotJPEG ft_%s_%d" % (tag, STATES.index(st))); time.sleep(1)
    except RuntimeError as e:
        code = proc.poll()
        raise SystemExit("frametime_gate: %s (%s) %s, exit code %s" % (e, tag, folder, "none" if code is None else "0x%08x" % (code & 0xffffffff)))
    finally:
        for _ in range(20):
            try: os.remove(os.path.join(mt, PAK)); break
            except OSError: time.sleep(1)
    return R


def main():
    a = argparse.ArgumentParser(); a.add_argument("--old", required=True); a.add_argument("--new", required=True); a.add_argument("--paks")
    a.add_argument("--rounds", type=int, default=4); a.add_argument("--limit", type=float, default=0.3); a.add_argument("--out"); a = a.parse_args()
    T = {"old": [], "new": []}
    for r in range(a.rounds):
        for w in (("old", "new") if r % 2 == 0 else ("new", "old")):
            f = getattr(a, w); x = one(f, a.paks or os.path.join(f, "paks"), w, r == 0); T[w].append(x)
            print("round %d %s: %s" % (r + 1, w, ", ".join("%s %.2f" % (s, x[s][0]) for s in STATES)), flush=True)
    bad, J = 0, {}
    for s in STATES:
        o, n = (sorted(x[s][0] for x in T[w]) for w in ("old", "new")); d = statistics.median(n) - statistics.median(o)
        if min(o + n) > 16.0: print("frametime_gate: the frame rate was capped, nothing measured"); return 2
        J[s] = dict(old=o, new=n, diff=round(d, 3)); bad += d > a.limit
        print("%-24s old %.2f ms, new %.2f ms, %+.2f ms (limit %.2f) %s" % (s, statistics.median(o), statistics.median(n), d, a.limit, "FAIL" if d > a.limit else "ok"))
    print("frametime_gate: " + ("FAIL" if bad else "PASS"))
    if a.out: json.dump(dict(passed=not bad, limit=a.limit, states=J), open(a.out, "w"), indent=1)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
