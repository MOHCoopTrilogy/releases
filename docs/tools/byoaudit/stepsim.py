"""stepsim - engine-faithful player move (ported from H:/hzm_work/doorsweep engsim.py + sweep.straight, our code).
Engine-faithful player move (HZM bg_slidemove.cpp PM_StepSlideMove with pm_hzmStepSize / pm_hzmCapsuleStep,
bg_pmove.cpp PM_GroundTrace + the 'don't fall down stairs' snap) on a converted pak's brushes (byoaudit mapgeo).
Derived from dbfix tools/pmsim.py; adds the map's step size, the capsule rule, jump and a continuous follower."""
import sys
import numpy as np
sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools\byoaudit")
from mapgeo import MapGeo  # noqa: E402,F401

MWN, OVER, G = 0.7, 1.001, 800.0


class P:
    pass


class Sim:
    def __init__(self, M, step=None, capsule=None):
        self.M = M
        ws = next((e for e in M.entities if e.get("classname") == "worldspawn"), {})
        self.step = step if step is not None else float(ws.get("hzm_stepsize", 0) or 18)
        self.capsule = capsule if capsule is not None else int(ws.get("hzm_capsulestep", 0) or 0)
        self.h = 94.0

    def tr(self, a, b):
        f, e, br, n, ss = self.M.trace(tuple(a), tuple(b), (-15.0, -15.0, 0.0), (15.0, 15.0, self.h))
        t = P()
        t.f, t.end, t.b, t.n, t.ss = f, np.array(e, float), br, np.array(n, float), ss
        t.allsolid = (f == 0.0 and ss)
        return t

    @staticmethod
    def clipv(v, n):
        b = v.dot(n)
        b = b * OVER if b < 0 else b / OVER
        return v - n * b

    def slide(self, s, gravity, dt):
        endv = s.v.copy()
        if gravity:
            endv[2] -= G * dt
            s.v[2] = (s.v[2] + endv[2]) * 0.5
            if s.gp is not None:
                s.v = self.clipv(s.v, s.gp)
        tl = dt
        planes = [s.gp.copy()] if s.gp is not None else []
        nv = s.v / (np.linalg.norm(s.v) or 1)
        planes.append(nv)
        bump = 0
        for bump in range(4):
            end = s.o + s.v * tl
            t = self.tr(s.o, end)
            if t.allsolid:
                s.v[2] = 0
                return True
            if t.f > 0:
                s.o = t.end.copy()
            if t.f == 1:
                break
            n = t.n.copy()
            if n[2] < MWN and n[2] > 0 and n.dot(s.v) <= 0:
                n[2] = 0
                n /= np.linalg.norm(n)
            s.hits.append(int(t.b))
            tl -= tl * t.f
            if len(planes) >= 5:
                s.v[:] = 0
                return True
            for p in planes:
                if n.dot(p) > 0.99:
                    s.v += n
                    break
            else:
                planes.append(n)
                for i, pi in enumerate(planes):
                    if s.v.dot(pi) >= 0.1:
                        continue
                    cv = self.clipv(s.v, pi)
                    ce = self.clipv(endv, pi)
                    for j, pj in enumerate(planes):
                        if j == i or cv.dot(pj) >= 0.1:
                            continue
                        cv = self.clipv(cv, pj)
                        ce = self.clipv(ce, pj)
                        if cv.dot(pi) >= 0:
                            continue
                        d = np.cross(pi, pj)
                        d /= (np.linalg.norm(d) or 1)
                        cv = d * d.dot(s.v)
                        ce = d * d.dot(endv)
                        for k, pk in enumerate(planes):
                            if k in (i, j) or cv.dot(pk) >= 0.1:
                                continue
                            s.v[:] = 0
                            return True
                    s.v, endv = cv, ce
                    break
        if gravity:
            s.v = endv
        return bump != 0

    def stepslide(self, s, dt):
        so, sv = s.o.copy(), s.v.copy()
        if not self.slide(s, True, dt):
            return "flat"
        t = self.tr(so, so - [0, 0, self.step])
        if s.v[2] > 0 and (t.f == 1 or t.n[2] < MWN):
            return "noup-vel"
        good = s.gp is not None and s.gp[2] >= MWN
        up = so + [0, 0, self.step]
        t = self.tr(up, up)
        why = "step"
        if t.allsolid:
            up[2] -= 9
            t = self.tr(up, up)
            if t.allsolid:
                if not self.capsule:
                    return "headroom"
                while True:
                    up[2] -= 4
                    if up[2] <= so[2] + 2:
                        return "headroom"
                    t = self.tr(up, up)
                    if not t.allsolid:
                        break
                why = "capsule"
        no, nvv = s.o.copy(), s.v.copy()
        s.o, s.v = up.copy(), sv.copy()
        self.slide(s, True, dt)
        t = self.tr(s.o, s.o - [0, 0, self.step])
        if not t.allsolid:
            if not self.capsule and good and t.f < 1 and t.n[2] < MWN:
                s.o, s.v = no, nvv
                return "reverted"
            s.o = t.end.copy()
        if t.f < 1:
            s.v = self.clipv(s.v, t.n)
        return why

    def ground(self, s):
        t = self.tr(s.o, s.o - [0, 0, 0.25])
        if t.f == 1 or t.allsolid or t.n[2] < MWN or s.v[2] > 180:
            s.gp = None
            return False
        s.gp = t.n.copy()
        s.o = t.end.copy()
        return True

    def start(self, p):
        s = P()
        t = self.tr(np.array(p, float) + [0, 0, 24], np.array(p, float) - [0, 0, 400])
        s.o = t.end.copy()
        s.v = np.zeros(3)
        s.gp = None
        s.hits = []
        return s

    def frame(self, s, d, speed, dt, jump=False):
        was = self.ground(s)
        if jump and was:
            s.v = np.array([d[0] * speed, d[1] * speed, 299.0])  # ~56u apex at g 800
            s.gp = None
        elif s.gp is not None:
            fw = self.clipv(np.array([d[0], d[1], 0.0]), s.gp)
            fw /= np.linalg.norm(fw)
            s.v = self.clipv(fw * speed, s.gp)
        else:
            s.v[0], s.v[1] = d[0] * speed, d[1] * speed
        s.hits = []
        r = self.stepslide(s, dt)
        now = self.ground(s)
        if was and not now and s.v[2] <= 0:   # bg_pmove: don't fall down stairs
            t = self.tr(s.o, s.o - [0, 0, self.step])
            if t.f < 1 and not t.allsolid:
                s.o = t.end.copy()
                self.ground(s)
        return r


DT = 1 / 60.0
SPEED = 250.0


def straight(S, a, b, h, lane=0.0, jump_at_stall=False, frames=240):
    S.h = h
    d = np.array([b[0] - a[0], b[1] - a[1]], float)
    L = np.linalg.norm(d)
    d /= L
    nrm = np.array([-d[1], d[0]])
    a2 = np.array([a[0] + nrm[0] * lane, a[1] + nrm[1] * lane, a[2] + 4])
    s = S.start(a2)
    if S.tr(s.o, s.o + [0, 0, 0.01]).allsolid:
        return "startsolid", None, None
    o0 = s.o.copy()
    stall, jumped, last = 0, False, None
    for fr in range(frames):
        before = s.o.copy()
        j = jump_at_stall and stall > 6 and not jumped
        if j:
            jumped = True
        r = S.frame(s, d, SPEED, DT, jump=j)
        pr = (s.o - before)[:2].dot(d)
        if (s.o - o0)[:2].dot(d) >= L:
            return ("jump" if jumped else "pass"), s.o, None
        if pr < 0.3:
            stall += 1
            last = (r, list(s.hits[:4]), s.o.copy())
        else:
            stall = 0
        if stall > 30:
            return "stuck", s.o, last
    return "timeout", s.o, last
