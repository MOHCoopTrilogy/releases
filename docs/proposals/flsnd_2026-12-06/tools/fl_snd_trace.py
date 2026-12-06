# [flsnd 2026-12-05] fl_snd_trace.py <outdir> <plan> : Frontline on the private xemu (muted), as fltrace99 fl_send_trace.py:
# break on the AEMS sends 0x7f780 / 0x7f7e0, log every block {module, p1..p7} with its time and caller. Plans drive the
# player through weapon selection (module 10 tells the selected ammo type), grenade throws, reloads, moves and jumps.
import sys, os, time, struct, threading
sys.path.insert(0, r'H:\hzm_work\ref_xemu\tools')
from gdbc import Gdb
import ref
OUT = sys.argv[1]; PLAN = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
BPS = {0x7f780: 'SEND', 0x7f7e0: 'SEND2'}
log = open(os.path.join(OUT, 'send.tsv'), 'a')
g = Gdb(4456)
for a in BPS: g.bp(a)
t0 = time.time(); cnt = {}; last10 = [None]; recent = []


def W(*f):
    log.write('\t'.join(str(x) for x in f) + '\n'); log.flush()


def note(m):
    W('NOTE', '%.2f' % (time.time() - t0), m); print('%.1f %s' % (time.time() - t0, m), flush=True)


def pad(s):
    threading.Thread(target=lambda: ref.seq(s), daemon=True).start()


def run_for(secs):
    end = time.time() + secs
    g.cont()
    while time.time() < end:
        p = g.wait(0.25)
        if p is None: continue
        if p.startswith(b'T05') or p.startswith(b'S05'):
            r = g.regs(); e = r['eip']
            if e in BPS:
                st = struct.unpack('<3I', g.mem(r['esp'], 12))
                blk = g.trymem(st[1], 32)
                ws = struct.unpack('<8I', blk) if blk else ()
                key = (BPS[e], ws[0] if ws else None, ws[1] if ws else None, st[0])
                cnt[key] = cnt.get(key, 0) + 1
                if ws and ws[0] == 10:
                    last10[0] = ws[1]
                if cnt[key] <= 40 or (ws and ws[0] in (1, 4, 10)):
                    W(BPS[e], '%.3f' % (time.time() - t0), 'ret=%x' % st[0], 'blk=' + ' '.join('%x' % x for x in ws))
                g.bp(e, False); g.cmd('s'); g.bp(e)
        g.cont()
    g.interrupt()


def select(want, keys=('white', 'black'), tries=8):
    """press the weapon keys until module 10 reports one of the wanted ammo types"""
    for k in range(tries):
        pad('%s:150' % keys[k % 2 if len(keys) > 1 else 0])
        run_for(2.0)
        note('selected ammo type %s' % last10[0])
        if last10[0] in want:
            return True
    return False


def step(name, s, secs):
    note(name)
    if s: pad(s)
    run_for(secs)


note('plan %s start' % PLAN)
step('settle', '', 4)
if PLAN in ('gren', 'gren13'):
    if select({26, 20, 21, 24, 0x1a}, keys=('white',)) or select({26, 20, 21, 24, 0x1a}, keys=('black',)):
        for i in range(3):
            step('throw tap %d' % i, 'rt:200', 5)
        step('throw cooked', 'rt:2500', 7)
    for k in range(6):                      # every other weapon: fire, reload, switch
        select(set(range(1, 40)), keys=('white',), tries=1)
        step('fire', 'rt:150', 1.5)
        step('fire', 'rt:150', 1.5)
        step('reload', 'x:150', 4)
if PLAN == 'ev32':                          # [flsnd 2026-12-06] which button reaches Player.cbs state 7 (event 32)
    select({7, 2, 15, 16, 4, 5}, keys=('white',), tries=6)
    for b_ in ('x:150', 'x:1200', 'a:150', 'l3:150', 'r3:150', 'up:150', 'down:150', 'left:150', 'right:150',
               'back:150', 'y:150', 'b:150', 'b:150', 'lt:150'):
        step('fire', 'rt:150', 1.5)
        step('press ' + b_, b_, 4)
    step('hold aim + x', 'hold:lt wait:300 x:150 wait:1500 rel:lt', 3)
    select(set(range(1, 40)), keys=('black',), tries=1)
    step('fire', 'rt:150', 1.5)
    for b_ in ('x:150', 'a:150', 'l3:150', 'r3:150', 'up:150', 'down:150'):
        step('press ' + b_, b_, 4)
if PLAN in ('move', 'gren', 'gren13'):
    step('walk', 'hold:lu wait:2500 rel:lu', 3.5)
    step('crouch', 'b:150', 2)
    step('crouch walk', 'hold:lu wait:2500 rel:lu', 3.5)
    step('stand', 'b:150', 2)
    step('jump', 'y:150', 2.5)
    step('run jump', 'hold:lu wait:300 y:150 wait:1500 rel:lu', 3)
    step('strafe l', 'hold:ll wait:1500 rel:ll', 2.5)
    step('back', 'hold:ld wait:1500 rel:ld', 2.5)
    step('idle', '', 6)
note('end; distinct %d' % len(cnt))
for k, n in sorted(cnt.items(), key=lambda x: -x[1]):
    W('SUM', k[0], 'mod=%s' % k[1], 'p1=%s' % k[2], 'ret=%x' % k[3], n)
for a in BPS: g.bp(a, False)
g.cont(); g.s.close()
