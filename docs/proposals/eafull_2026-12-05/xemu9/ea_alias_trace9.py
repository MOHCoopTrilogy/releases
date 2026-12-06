# [eafull r9, copy of trace101's; + plans nebA (A at the plunger) / pz (bazooka at the white Panzer)] ea_alias_trace.py <outdir> <plan-name> : European Assault 1_11 on the private xemu (muted): break on the
# sound-event alias lookup 0x1acf40 (callers push the alias + the manager 0x4f5dd8), log every alias with its caller,
# the player position and wall time; drive the player with posted pad input. One gdb client; never grab while attached.
import sys, os, time, struct, threading, json
sys.path.insert(0, r'H:\hzm_work\ref_xemu\tools')
from gdbc import Gdb
import ref
OUT = sys.argv[1]; PLAN = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
AL = {int(a, 16) for a in json.load(open(r'H:\hzm_work\eatrace99\aliases.json'))['aliases']}
BP = 0x1acf40; P = 0x81dbb990 + 0x60
log = open(os.path.join(OUT, 'alias.tsv'), 'a')
g = Gdb(4456); g.bp(BP)
t0 = time.time(); cnt = {}


def W(*f):
    log.write('\t'.join(str(x) for x in f) + '\n'); log.flush()


def where():
    d = g.trymem(P, 12)
    return '%.0f,%.0f,%.0f' % struct.unpack('<3f', d) if d else '?'


def note(m):
    W('NOTE', '%.2f' % (time.time() - t0), where(), m); print('%.1f %s' % (time.time() - t0, m), flush=True)


def pad(s):
    threading.Thread(target=lambda: ref.seq(s), daemon=True).start()


def run_for(secs):
    end = time.time() + secs
    g.cont()
    while time.time() < end:
        p = g.wait(0.25)
        if p is None: continue
        if p.startswith(b'T05') or p.startswith(b'S05'):
            r = g.regs()
            if r['eip'] == BP:
                st = struct.unpack('<4I', g.mem(r['esp'], 16))
                a = st[2] if st[2] in AL else st[1] if st[1] in AL else None
                k = (a, st[0])
                cnt[k] = cnt.get(k, 0) + 1
                if cnt[k] <= 40:
                    W('AL', '%.2f' % (time.time() - t0), where(), '%08x' % a if a is not None else 'na:%08x,%08x' % (st[1], st[2]),
                      'ret=%x' % st[0], 'ecx=%x' % r['ecx'])
                g.bp(BP, False); g.cmd('s'); g.bp(BP)
        g.cont()
    g.interrupt()


PLANS = {
 'nebA': [('settle', '', 2), ('press a', 'a:200', 3), ('press a again', 'a:300', 3), ('hold a', 'a:1500', 4),
          ('rocket / smoke', '', 20), ('after', '', 20)],
 'pz': [('settle', '', 3), ('fire', 'rt:200', 5), ('fire 2', 'rt:200', 5), ('b swap', 'b:150', 3), ('fire 3', 'rt:200', 5),
        ('fire 4', 'rt:200', 5), ('b swap 2', 'b:150', 3), ('fire 5', 'rt:200', 5), ('fire 6', 'rt:200', 5),
        ('b swap 3', 'b:150', 3), ('fire 7', 'rt:200', 5), ('fire 8', 'rt:900', 5), ('watch', '', 20)],
 'stance': [('settle', '', 4), ('crouch tap', 'x:150', 3), ('walk crouched', 'hold:lu wait:2000 rel:lu', 3),
            ('stand tap', 'x:150', 3), ('crouch hold (prone?)', 'x:1200', 3), ('crawl', 'hold:lu wait:2500 rel:lu', 3.5),
            ('stand from prone', 'x:150 wait:400 x:150', 3), ('b swap', 'b:150', 3), ('b swap back', 'b:150', 3),
            ('fire short', 'rt:150', 2), ('fire burst', 'rt:900', 3), ('fire long', 'rt:2500', 4),
            ('y', 'y:200', 2.5), ('a', 'a:200', 2.5), ('lt', 'lt:700', 2.5), ('white', 'white:300', 2.5),
            ('black', 'black:300', 2.5), ('l3', 'l3:200', 2.5), ('r3', 'r3:200', 2.5), ('rb melee? (r3 hold)', 'r3:900', 2.5),
            ('walk + run', 'hold:lu wait:3000 rel:lu', 4), ('strafe', 'hold:lr wait:1500 rel:lr hold:ll wait:1500 rel:ll', 4),
            ('down dpad', 'down:200', 2.5), ('up dpad', 'up:200', 2.5), ('left dpad', 'left:200', 2.5), ('right dpad', 'right:200', 2.5),
            ('crouch hold 2', 'x:1500', 3), ('fire prone', 'rt:900', 3), ('stand', 'x:150 wait:500 x:150', 3),
            ('idle under fire', '', 20)],
 'use': [('settle', '', 2), ('press a', 'a:200', 3), ('hold a', 'a:3000', 5), ('wait', '', 4)],
 'fuse': [('settle', '', 2), ('press a', 'a:200', 3), ('hold a', 'a:3000', 5), ('fuse / stopwatch', '', 14),
          ('after blast', '', 12), ('fire', 'rt:900', 3), ('idle', '', 15)],
 'use6': [('settle', '', 2), ('hold a 6 s', 'a:6500', 9), ('hold a again', 'a:6500', 9), ('wait', '', 3)],
 'fuse6': [('settle', '', 2), ('hold a 6 s', 'a:6500', 9), ('hold a again', 'a:6500', 9), ('fuse / stopwatch', '', 14),
           ('after blast', '', 14), ('idle', '', 10)],
 'post3': [('fuse / stopwatch (no input)', '', 45), ('after blast', '', 25), ('idle', '', 10)],
 'reload': [('settle', '', 2), ('reload y', 'y:200', 6), ('reload x', 'x:200', 4), ('fire', 'rt:1500', 4), ('fire long', 'rt:4000', 8), ('idle', '', 6)],
 'baz': [('settle', '', 4), ('aim lt', 'lt:600', 2), ('fire rocket', 'rt:200', 6), ('reload wait', '', 4),
         ('fire rocket 2', 'rt:200', 6), ('x crouch', 'x:150', 2), ('fire rocket 3', 'rt:200', 6), ('b swap', 'b:150', 3),
         ('fire other', 'rt:900', 3), ('lt grenade?', 'lt:1200', 5), ('black', 'black:400', 5), ('white', 'white:400', 5), ('idle', '', 10)],
}
g.write(0x37279c, bytes([1])); g.write(0x37279e, bytes([1]))   # invincible + ammo (HOWTO cheat bytes)
note('plan %s start' % PLAN)
for name, s, secs in PLANS[PLAN]:
    note(name); 
    if s: pad(s)
    run_for(secs)
note('end; distinct (alias, caller) %d' % len(cnt))
for (a, ret), n in sorted(cnt.items(), key=lambda x: -x[1]):
    W('SUM', '%08x' % a if a is not None else 'na', 'ret=%x' % ret, n)
g.bp(BP, False); g.cont(); g.s.close()
