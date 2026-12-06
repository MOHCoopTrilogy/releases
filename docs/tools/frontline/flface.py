#!/usr/bin/env python3
"""Frontline faces: the disc characters' expressions, blinks and breathing mouth, as MOHAA head-morph clips. Our own
code, stdlib only; runs on the PLAYER's PC inside the converter, output only into the player's own converted pak.
Nothing Frontline-derived is shipped (the tables below are our reading of the game's code, not disc data).

Reverse-engineered 2026-12-02 (flface) from DEFAULT.XBE (USA) and the 1_1 behaviour scripts:

per frame      the character update 0x58a70 (dt in 60 Hz ticks, x 1/59.94 = seconds) plays the lip clip on the head's
               morph array (lip-sync: fllip.py), then writes on top of it:
                 w[28 + int0] = 1.0                     the head shape (flchar HEAD_SHAPES; 0x58b0f)
                 w[11 + eA] = wA, w[11 + eB] = wB       the expression pair (0x58b3a / 0x58b58)
                 w[13] = blink                          eyes closed (0x58cff)
                 w[mslot] = mouth                       a breathing / panting mouth target (0x58d1c, object +0x4730)
               (0x37a90 STORES into the array: the mouth value replaces the lip clip's value of that one target)
expression     SetExpression(e, w) 0x1d7f0: the new expression fades in by 0.25 x w per update while the old one fades
               out by 0.25 x its weight (0x58ba8 loop); a third request during a fade snaps. Target 11 (e = 0) is
               empty on the disc's heads: e = 0 is 'no expression'.
blink          SetBlink 0x1d8c0 / direct writes: a cycle of a random open wait (uniform min..max s, 0x55850), a close
               ramp, a hold closed, an open ramp; w = 1 closed (0x58bef..0x58cfa). Setting the parameters resets the
               timer, which starts a new open wait (a closing mode opens the eyes for one frame first).
mouth          the 0x4730 object (0x5bec0 sets a mode, 0x5bd90 runs it): after a start delay, `count` cycles of a pause,
               a ramp up and a ramp down; output = lo + (hi - lo) x e x sin(e x 90 deg) on head target `slot`; then a
               pause and again (mode 1: once; mode 4: the mouth stays half open).
who sets them  builtin 0xe0 (native 0x2a490 -> 0x27660, 'face state' 0..6) from the soldier scripts (SoldierA_Roamer,
               inherited by every soldier class), 0xe1 SetExpression (InterrogationVictim when shot), 0xe2 SETBLINKSTATE.
               A placed actor (factory type 1, 0x3048e -> init 0x67e90) starts with the idle face and draws his
               COMBAT expression once: 25 % each 13 / 6 / 7 / 5 (0x67f5a).
                 0 idle (b0 12)                  expr 4 (t15); mouth 5 or 6 (50/50); blink 2-4 s, 0.1 / 0.1 / 0.1 s
                 1 curious / alert (b0 14 16 37) 50 % expr 3 (t14) + mouth 5 / 6 (50/50), 50 % expr 1 (t12) + mouth
                                                 6 (30 %) / 5 (70 %); blink 1-2 s, 1-frame
                 2 attack (b0 22 39 55 59)       his combat expression; mouth 3 (20 %) / 2 (40 %) / 6 (40 %); blink
                                                 0.5-2 s, 1-frame
                 3 hit (b0 65 -> b1 906)         50 % expr 11 (t22) at 1.0, 50 % expr 8 (t19) at 0.7; mouth 1 (one
                                                 wince); eyes open, no blinking
                 4 dead / unconscious            expr 8 at 0.7; no mouth; eyes close in 0.5 s and stay closed
                   (AlliedSoldier_DeadGuy, InterrogationVictim tied)
                 5 death (b1 957, before 8301)   20 %: expr 8 at 0.7, mouth 4 (gasps, then half open), eyes open;
                                                 40 %: as 4; 40 %: expr 11 at 0.8, mouth 1, eyes open
                 6 grenade (b0 46-54)            expr 8 at 1.0; mouth 7 (panting); blink 1-2 s, 1-frame
               InterrogationVictim shot (state 3): SetExpression(0, 1.0) + SETBLINKSTATE(7). Jeep_Driver / _Gunner /
               _Passenger and the MG nest's own states never call them: those faces stay as they are.

ours           one clip per face variant (flf*.skc, 60 frames / s, channels = the head targets the face writes, weight
               x MORPH_UNIT), played by the mission (maps/coop_fl_face.scr) as the actor's face layer (engine:
               Actor coop_faceanim, frame slots 14 / 15, cross-faded; morph channels of every slot add, so the face
               adds to the lip clip in the say slot). The disc's random draws (blink waits, cycle counts) are run here
               with a fixed seed per clip: a looping clip is cut at a moment where every channel is at rest, so the
               loop has no seam. One-shot faces (hit, death, dead) have a hold clip (<name>h) the script switches to.
"""
import math
import random

from fllip import CHAN, MORPH_UNIT

FPS = 60.0
LOOP_MIN_S = 30.0          # a looping face is at least this long before its seamless cut
LOOP_MAX_S = 75.0
FADE_S = 0.1               # the expression cross-fade: 4 updates of 0.25 (GUESS: the update rate is not fixed - 30 or
                           # 60 per second gives 0.13 / 0.07 s); the engine cross-fades the whole face over it
EYES = 13                  # head target the blink drives
# FC9: the disc STORES the face into the head's weight array after the lip clip (0x37a90), so on a target both write
# (the breathing mouth on 1 / 6 / 9, expression 12) the face replaces the lip value. The engine (skeletor
# GetMorphWeightFrame, flfull 2026-12-06) gives a clip carrying this marker channel that store; an engine without it
# ignores the channel (a value channel no head has) and sums as before. FL_FACESTORE=0: no marker (the sum)
STORE_CHAN = "flfacestore"
FACE_STORE = __import__("os").environ.get("FL_FACESTORE", "1") == "1"

# blink: (wait min, wait max, close, hold, open) seconds; None = no blinking (eyes open); "shut" = close 0.5 s, stay
BLINK_NORMAL = (2.0, 4.0, 0.1, 0.1, 0.1)
BLINK_QUICK12 = (1.0, 2.0, 1 / 60.0, 1 / 60.0, 1 / 60.0)     # 0x3c8b4396 = 0.017
BLINK_QUICK052 = (0.5, 2.0, 1 / 60.0, 1 / 60.0, 1 / 60.0)
BLINK_SHUT = "shut"

# mouth mode: (up, down, pause, lo, hi, count (int or (rand mod, add)), slot, start delay, reload delay, end)
MOUTH = {
    1: (0.15, 5.0, 0.0, 0.0, 0.7, 1, 9, 0.0, None, "stop"),
    2: (0.6, 0.4, 0.2, 0.1, 0.5, (10, 5), 1, 2.0, 2.0, "repeat"),
    3: (0.4, 0.4, 0.1, 0.15, 0.5, (10, 5), 9, 1.0, 1.0, "repeat"),
    4: (0.2, 0.5, 0.0, 0.2, 0.8, 6, 9, 1.5, None, "open"),
    5: (0.4, 1.0, 5.0, 0.0, 1.0, 10, 6, 2.0, 2.0, "repeat"),
    6: (6.0, 8.0, 4.0, 0.0, 0.4, (5, 5), 1, 2.0, 2.0, "repeat"),
    7: (0.4, 0.4, 0.1, 0.15, 0.5, 10, 9, 0.1, 0.1, "repeat"),
}

COMBAT = (13, 6, 7, 5)     # the combat expressions a placed actor draws at spawn, 25 % each


def face_variants():
    """{clip name: (expr e, expr weight, mouth mode or 0, blink, loop?)} and {face state: [(probability, clip)]}"""
    V, S = {}, {}
    V["flf0a"] = (4, 1.0, 5, BLINK_NORMAL, True)
    V["flf0b"] = (4, 1.0, 6, BLINK_NORMAL, True)
    S[0] = [(0.5, "flf0a"), (0.5, "flf0b")]
    V["flf1a"] = (3, 1.0, 5, BLINK_QUICK12, True)
    V["flf1b"] = (3, 1.0, 6, BLINK_QUICK12, True)
    V["flf1c"] = (1, 1.0, 6, BLINK_QUICK12, True)
    V["flf1d"] = (1, 1.0, 5, BLINK_QUICK12, True)
    S[1] = [(0.25, "flf1a"), (0.25, "flf1b"), (0.15, "flf1c"), (0.35, "flf1d")]
    for c in COMBAT:
        for m, p in ((3, 0.2), (2, 0.4), (6, 0.4)):
            n = "flf2_%d_%d" % (c, m)
            V[n] = (c, 1.0, m, BLINK_QUICK052, True)
            S.setdefault("2_%d" % c, []).append((p, n))
    V["flf3a"] = (11, 1.0, 1, None, False)
    V["flf3b"] = (8, 0.7, 1, None, False)
    S[3] = [(0.5, "flf3a"), (0.5, "flf3b")]
    V["flf4"] = (8, 0.7, 0, BLINK_SHUT, False)
    S[4] = [(1.0, "flf4")]
    V["flf5a"] = (8, 0.7, 4, None, False)
    V["flf5c"] = (11, 0.8, 1, None, False)
    S[5] = [(0.2, "flf5a"), (0.4, "flf4"), (0.4, "flf5c")]
    V["flf6"] = (8, 1.0, 7, BLINK_QUICK12, True)
    S[6] = [(1.0, "flf6")]
    V["flfv"] = (0, 1.0, 0, BLINK_SHUT, False)        # the interrogation victim shot (after flf4)
    S["v"] = [(1.0, "flfv")]
    return V, S


def targets(V=None):
    """every head target a face clip writes"""
    V = V or face_variants()[0]
    t = {EYES}
    for e, _w, m, _b, _l in V.values():
        if e:
            t.add(11 + e)
        if m:
            t.add(MOUTH[m][6])
    return sorted(t)


class _Blink:
    def __init__(self, mode, rng):
        self.m, self.rng, self.t = mode, rng, 0.0
        self.f8 = self.fc = self.c = 0.0

    def step(self, dt):
        if self.m is None:
            return 0.0
        if self.m == BLINK_SHUT:
            mn, mx, close, hold, opn = 0.0, 0.0, 0.5, 86400.0, 0.0
        else:
            mn, mx, close, hold, opn = self.m
        self.t -= dt
        if self.t <= 0:
            self.f8 = opn
            self.fc = self.f8 + hold
            self.c = self.fc + close
            self.t = self.c + self.rng.uniform(mn, mx)
        t = self.t
        if self.f8 <= t <= self.fc:
            return 1.0
        if self.fc < t < self.c:
            return 1.0 - (t - self.fc) / (self.c - self.fc)
        if t < self.f8:
            return t / self.f8
        return 0.0

    def at_rest(self):
        """in the open wait (not inside a blink): a seam-free cut point"""
        return self.m is None or (self.m != BLINK_SHUT and self.t > self.c + 1.0 / FPS)


class _Mouth:
    def __init__(self, mode, rng):
        self.mode = mode
        if not mode:
            return
        up, down, pause, lo, hi, cnt, slot, start, reload, end = MOUTH[mode]
        self.up, self.down, self.pause, self.lo, self.hi = up, down, pause, lo, hi
        self.slot, self.reload, self.end = slot, reload, end
        self.count = cnt if isinstance(cnt, int) else rng.randrange(1 << 15) % cnt[0] + cnt[1]
        self.creload = self.count
        self.timer, self.flag, self.a, self.b = start, True, 0.0, 0.0
        self.stopped = False

    def step(self, dt):
        """the output on self.slot (0x5bd90)"""
        if not self.mode:
            return 0.0
        if self.stopped:
            return self.lo if self.end != "stop" else 0.0
        self.timer -= dt
        w = 0.0
        if self.flag:
            if self.timer <= 0:
                self.flag = False
        elif self.timer <= 0:
            if self.count > 0:
                self.count -= 1
                self.a = self.down
                self.b = self.a + self.up
                self.timer = self.b + self.pause
            elif self.end == "open":         # mode 4: half open from here on (0x5be1b)
                self.a, self.b, self.timer, self.hi = 86400.0, 86400.5, 86401.0, 0.5
                self.count = 0
                self.end = "held"
            elif self.end == "stop":
                self.stopped = True
            else:
                self.flag, self.count, self.timer = True, self.creload, self.reload
        else:
            t = self.timer
            if t > self.a:
                if t < self.b:
                    w = 1.0 - (t - self.a) / (self.b - self.a)
            else:
                w = t / self.a if self.a > 0 else 0.0
        return self.lo + (self.hi - self.lo) * w * math.sin(w * math.pi / 2)

    def at_rest(self):
        return (not self.mode) or self.flag or (self.timer > self.b and self.timer > 0 and not self.stopped)


def simulate(name, spec, seed):
    """-> (frames [{target: weight}], loop?) at FPS"""
    e, ew, m, blink, loop = spec
    rng = random.Random(seed)
    B, M = _Blink(blink, rng), _Mouth(m, rng)
    dt = 1.0 / FPS
    rows = []
    if loop:
        limit = int(LOOP_MAX_S * FPS)
        for i in range(limit):
            r = {}
            if e:
                r[11 + e] = ew
            if blink is not None:
                r[EYES] = B.step(dt)
            if m:
                r[M.slot] = M.step(dt)
            rows.append(r)
            if i >= LOOP_MIN_S * FPS and B.at_rest() and M.at_rest():
                break
        return rows, True
    # one-shot: run until every channel has reached its held value (+ 0.25 s), at most 12 s
    n = int(12.0 * FPS)
    for i in range(n):
        r = {}
        if e:
            r[11 + e] = ew
        if blink is not None:
            r[EYES] = B.step(dt)
        if m:
            r[M.slot] = M.step(dt)
        rows.append(r)
        settled = (blink is None or blink != BLINK_SHUT or B.t < B.fc) and (
            not m or M.stopped or M.end == "held" and M.timer < M.a)
        if settled and i > 0.25 * FPS:
            break
    return rows, False


def _skc(rows, chans, loop):
    import mohskel
    cn = [CHAN % k for k in chans]
    fr = [{CHAN % k: (r.get(k, 0.0) * MORPH_UNIT, 0.0, 0.0, 0.0) for k in chans} for r in rows]
    if FACE_STORE:
        cn.append(STORE_CHAN)
        for f in fr:
            f[STORE_CHAN] = (1.0, 0.0, 0.0, 0.0)
    return mohskel.write_skc(1.0 / FPS, cn, fr, flags=0x20 if loop else 0)


def build(level, head_targets, files, log=print):
    """the level's face clips: models/human/fl_<level>/face/flf*.skc, an animations include
    models/human/fl_<level>/fl_face.tik, -> (include line, data-script lines). head_targets: the targets the converted
    heads carry (a face clip writes only those)"""
    V, S = face_variants()
    have = set(head_targets)
    rows, lines = [], []
    for k, (name, spec) in enumerate(sorted(V.items())):
        fr, loop = simulate(name, spec, 0xf1face + k)
        chans = sorted({t for r in fr for t in r} & have)
        if not chans:
            continue
        files["models/human/fl_%s/face/%s.skc" % (level, name)] = _skc(fr, chans, loop)
        rows.append("\t%s\t\tface/%s.skc" % (name, name))
        lines.append('\tlevel.fl_face_len["%s"] = %.3f' % (name, len(fr) / FPS))
        if not loop:        # the hold: the one-shot's last frame, two frames, looping
            files["models/human/fl_%s/face/%sh.skc" % (level, name)] = _skc([fr[-1], fr[-1]], chans, True)
            rows.append("\t%sh\t\tface/%sh.skc" % (name, name))
            lines.append('\tlevel.fl_face_hold["%s"] = "%sh"' % (name, name))
    for st, lst in sorted(S.items(), key=lambda x: str(x[0])):
        acc = 0.0
        for j, (p, n) in enumerate(lst, 1):
            acc += p
            lines.append('\tlevel.fl_face_v["%s"][%d] = "%s"' % (st, j, n))
            lines.append('\tlevel.fl_face_p["%s"][%d] = %.3f' % (st, j, acc))
        lines.append('\tlevel.fl_face_n["%s"] = %d' % (st, len(lst)))
    files["models/human/fl_%s/fl_face.tik" % level] = (
        "// GENERATED on this PC by docs/tools/frontline/flface.py: the disc characters' faces (expressions, blinks,\n"
        "// breathing), as the game's code drives them\nanimations\n{\n\t$path models/human/fl_%s\n%s\n}\n" % (
            level, "\n".join(rows))).encode()
    lines.append("\tlevel.fl_faceOn = 1")
    log("flface: %d face clips on head targets %s" % (len(rows), ",".join(str(k) for k in sorted(have & set(targets(V))))))
    return "$include models/human/fl_%s/fl_face.tik\n" % level, lines
