r"""Release gate [bug-14041]: frame time with ten damaged men in view against the last release.  v1.10.114 nearly shipped heads
that cost 130 ms a frame as soon as ten of them were in view; every still and clip of ONE head looked fine.
  python -I frametime_gate.py --old <folder> --new <folder> [--paks <folder>] [--rounds 4] [--limit 0.3] [--out <json>]
--old / --new: a folder each with openmohaa.exe, cgame.dll, game.dll, the renderers, SDL2.dll, OpenAL64.dll, libcurl.dll and paks\
(or --paks for both). One muted client at a time on the second screen, no frame cap; nothing else may run (take both heavy lanes with
the word SOLO). Ten soldiers stand in front of the player: whole, then hit in the face three times (no head comes off), then until every
head is off. Order of the clients: old new new old new old old new. PASS (exit 0) = in every state the new median is at most --limit ms
over the old one, and so is the rise from whole men to hurt men. Look at the stills it names.
[bug-14097] v1.10.114's first run measured the 125 cap (8.0 ms) and a random mix of heads: the cap and coop_decapChance are now set by
rcon and read back, and a whole-men median beside a cap (5.0, 8.0, 16.7 ms) is refused (exit 2). One build differs by up to 0.8 ms between
two client starts, so 0.30 ms needs many rounds; --first / --add <json> go on with rounds measured before."""
import argparse, json, os, re, shutil, statistics, subprocess, sys, time, zipfile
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


def cap(c, name="com_maxfps"):
    for _ in range(5):
        q = re.search(name + r'\W+is:?\W*"?(\d+)', re.sub(r"\^\d", "", c.rcon(name)))
        if q: return int(q.group(1))
        time.sleep(1)
    raise RuntimeError("%s cannot be read back: %r" % (name, c.rcon(name)))


def uncap(c):
    for n in ("com_maxfps", "com_maxfpsUnfocused", "com_maxfpsMinimized", "r_swapInterval"): c.rcon("set %s 0" % n)
    time.sleep(1); limits(c, "before")


def limits(c, when):   # the frame cap and vsync: with either one on, the screen's rate is measured and not the game
    v = [cap(c, n) for n in ("com_maxfps", "r_swapInterval")]; print("   limits %s: com_maxfps %d, r_swapInterval %d" % (when, v[0], v[1]), flush=True)
    if any(v): raise RuntimeError("com_maxfps %d / r_swapInterval %d, not 0" % tuple(v))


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
            uncap(c); time.sleep(60)   # start_server.cfg sets com_maxfps 125 after our own cfg ran [bug-14097]; one minute to warm up
            for st, hits in zip(STATES, (0, 3, 15)):
                if hits:   # no head may come off at three hits, every head must come off at fifteen (it was a 30 % roll)
                    want = 0 if hits == 3 else 100; c.rcon("set coop_decapChance %d" % want); assert cap(c, "coop_decapChance") == want, "coop_decapChance"
                    print("   coop_decapChance read back: %d" % want, flush=True)
                    n = b.log_size(c.log); c.rcon("set ft_hits %d" % hits); assert c.wait(r"FT hit %d men 10" % hits, 60, n), "hits never landed"
                W = []
                for _ in range(5):
                    n = b.log_size(c.log); c.rcon("gfxresettiming"); time.sleep(4); c.rcon("gfxprobe"); q = c.wait(r"wall_frame p50=(\S+) p99=(\S+)", 20, n); assert q, "no timing"
                    W.append(float(q.group(1)))
                g = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,clocks.gr,clocks.mem,pstate", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
                R[st] = (statistics.median(W), max(W) - min(W), W)
                print("   %s %-24s %s | gpu %s" % (tag, st, " ".join("%.2f" % x for x in W), g), flush=True)
                limits(c, "after " + st)
                sh = "ft_%s_%d_%s" % (tag, STATES.index(st), time.strftime("%H%M%S")); c.rcon("screenshotJPEG " + sh); time.sleep(1.5)
                sp = os.path.join(mt, "screenshots", sh + ".jpg"); print("   still %s %s" % (sp, os.path.exists(sp)), flush=True)
    except RuntimeError as e:
        code = proc.poll()
        raise SystemExit("frametime_gate: %s (%s) %s, exit code %s" % (e, tag, folder, "none" if code is None else "0x%08x" % (code & 0xffffffff)))
    finally:
        for _ in range(20):
            try: os.remove(os.path.join(mt, PAK)); break
            except OSError: time.sleep(1)
    return R


BUSY = r"""$a=@{}; Get-Process | % { $a[$_.Id]=$_.CPU }; $t=Get-Date; Start-Sleep 4; $n=((Get-Date)-$t).TotalSeconds
$w=@{}; Get-CimInstance Win32_Process | % { $w[[int]$_.ProcessId]=$_ }
Get-Process | ? { $a.ContainsKey($_.Id) -and $_.Id -gt 4 } | % { $c=100*($_.CPU-$a[$_.Id])/$n; $k=$_.Name -match '^(openmohaa|omohaaded|cl|link)$' -or ($_.Name -eq 'MSBuild' -and $c -ge 5)
 if($c -ge 50 -or $k){ $p=$w[[int]$_.Id]; $q=$w[[int]$p.ParentProcessId]; $l=([string]$p.CommandLine); $m=([string]$q.CommandLine)
  "{0}`t{1}`t{2:n0}`t{3}`t{4}`t{5}" -f $_.Id,$_.Name,$c,$p.CreationDate,$l.Substring(0,[Math]::Min(160,$l.Length)),$m.Substring(0,[Math]::Min(100,$m.Length)) } }"""
WORK = {"openmohaa", "omohaaded", "cl", "link", "msbuild", "grep", "python", "python3", "blender", "ffmpeg", "cmake", "node", "7z"}


def quiet(wait=300):
    """Before every client: no other game, no build, and no worker process with half a core or more. Names what it waits for; after 5 minutes it gives up."""
    end = time.time() + wait
    while True:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", BUSY], capture_output=True, text=True, errors="replace")
        if r.returncode or r.stderr.strip(): print("frametime_gate: cannot list the processes: " + r.stderr.strip()[:300]); return False
        block = []
        for l in filter(None, (x.strip() for x in r.stdout.splitlines())):
            f = l.split("\t", 5); b = f[1].lower() in WORK and int(f[0]) != os.getpid(); block += [l] if b else []
            print("   %s pid %s %s, %s %% of a core, since %s: %s (parent: %s)" % ("BUSY" if b else "also running", f[0], f[1], f[2], f[3], f[4], f[5] if len(f) > 5 else "?"), flush=True)
        if not block: return True
        if time.time() >= end: print("frametime_gate: the machine is not quiet after %d s, stopped; see BUSY above" % wait, flush=True); return False
        time.sleep(20)


def main():
    a = argparse.ArgumentParser(); a.add_argument("--old", required=True); a.add_argument("--new", required=True); a.add_argument("--paks")
    a.add_argument("--rounds", type=int, default=4); a.add_argument("--limit", type=float, default=0.3); a.add_argument("--first", type=int, default=0); a.add_argument("--add", nargs="*", default=[]); a.add_argument("--out"); a = a.parse_args()
    T = {"old": [], "new": []}
    for f in a.add:   # rounds already measured in the same way
        for w, xs in json.load(open(f))["states"]["samples"].items(): T[w] += [{k: (statistics.median(v), max(v) - min(v), v) for k, v in x.items()} for x in xs]
    for r in range(a.first, a.first + a.rounds):
        for w in (("old", "new") if r % 4 in (0, 3) else ("new", "old")):
            if not quiet(): return 2
            f = getattr(a, w); x = one(f, a.paks or os.path.join(f, "paks"), w, r == 0); T[w].append(x)
            print("round %d %s: %s" % (r + 1, w, ", ".join("%s %.2f" % (s, x[s][0]) for s in STATES)), flush=True)
    bad, J = 0, {}
    for s in STATES:
        o, n = (sorted(x[s][0] for x in T[w]) for w in ("old", "new")); d = statistics.median(n) - statistics.median(o)
        if s == STATES[0]:
            for m in (statistics.median(o), statistics.median(n)):
                for k in (5.0, 8.0, 16.7):
                    if abs(m - k) <= 0.2: print("frametime_gate: whole men %.2f ms sits on a frame cap (%.1f ms), nothing measured" % (m, k)); return 2
        J[s] = dict(old=o, new=n, diff=round(d, 3)); bad += d > a.limit
        print("%-24s old %.2f ms, new %.2f ms, %+.2f ms (limit %.2f) %s" % (s, statistics.median(o), statistics.median(n), d, a.limit, "FAIL" if d > a.limit else "ok"))
    for s in STATES[1:]:   # the rise inside each client, whole men -> hurt men
        o, n = ([round(x[s][0] - x[STATES[0]][0], 2) for x in T[w]] for w in ("old", "new")); d = statistics.median(n) - statistics.median(o); bad += d > a.limit
        J["rise " + s] = dict(old=o, new=n, diff=round(d, 3)); print("rise to %-23s old %s, new %s, %+.2f ms (limit %.2f) %s" % (s, o, n, d, a.limit, "FAIL" if d > a.limit else "ok"))
    J["samples"] = {w: [{k: v[2] for k, v in x.items()} for x in T[w]] for w in T}
    print("largest spread of the five samples: old %.2f, new %.2f ms" % tuple(max(x[s][1] for x in T[w] for s in STATES) for w in ("old", "new")))
    print("frametime_gate: " + ("FAIL" if bad else "PASS"))
    if a.out: json.dump(dict(passed=not bad, limit=a.limit, states=J), open(a.out, "w"), indent=1)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
