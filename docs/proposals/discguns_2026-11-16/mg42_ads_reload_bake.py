"""[flgerguns, bug-13743] the MG42's aimed reload (row coopr_mg42_reload_ads, both MG42s): the released hand-keyed belt reload
(viewmodel/coop_reload/mg42_reload.skc) on the MG42's aim pose (bar_charge = viewmodel/bar_stand00.skc), the hands keeping
the released hand-to-gun relation frame by frame (hold_bake), the gun lowered straight down under the centre box and
pitched muzzle-down for the cover and belt work (the open cover must stay under the box), never rolled; back to the
exact aim. The belt prop rides tag_weapon_left as in the hip art (hold_bake free_tag).
    python mgads.py probe | bake <out.skc>      env MG_LOW = drop u, roll, pitch (muzzle down), side, back
"""
import sys, os, json, hashlib
sys.path.insert(0, r"C:\Users\curry\AppData\Roaming\Python\Python314\site-packages")
import numpy as np
T = r"C:\mohaa-coop-dev\docs\proposals\ads_bolt_2026-10-04\tools"
sys.path.insert(0, T)
_c = os.getcwd(); os.chdir(T)
import hold_bake as H
os.chdir(_c)
R = H.R
HIP = 'viewmodel/coop_reload/mg42_reload.skc'
AIM = 'viewmodel/bar_stand00.skc'
LOW = tuple(float(x) for x in os.environ.get('MG_LOW', '9,0,4,5,-6').split(','))
if sys.argv[1] == 'probe':
    hip = R.load(R.ANIM + HIP)
    print('frames', hip.numFrames, 'ft', hip.frameTime)
    W0 = R.evaluate(R.pose_dict(hip, 0))
    rel0 = W0['Bip01 L Hand'] @ R.inv(W0['tag_weapon_right'])
    for f in range(0, hip.numFrames, 3):
        W = R.evaluate(R.pose_dict(hip, f))
        rel = W['Bip01 L Hand'] @ R.inv(W['tag_weapon_right'])
        g = W['tag_weapon_right']
        print(f, 'L-off-grip %.1f u' % (np.linalg.norm(rel[3, 0:3] - rel0[3, 0:3]) * R.S),
              'gun pos', np.round(g[3, 0:3] * R.S, 1))
    sys.exit()
hip = R.load(R.ANIM + HIP)
n = hip.numFrames - 1
K = json.loads(os.environ.get('MG_KEYS', '[2,12,-12,-1]'))     # down from / at, up from / at (negative = from the end)
k = [x if x >= 0 else n + x for x in K]
z = (0.0,) * 5
dip = {0: z, k[0]: z, k[1]: LOW, k[2]: LOW, k[3]: z, n: z}
rc = dict(gun='mg42', hip=HIP, charge=AIM, offhand=(-1, -1), enter=8, exit=8, slide={}, weight=dict(max_rot=1.5),
          dip=dip, dip_pivot=float(os.environ.get('MG_PIVOT', '20')))
# [bug-13896] the left elbow swings out to the left / up for the cover and belt work, as in the hip art: pinned under the
# gun (the aim pose's elbow) the wrist bent 100-128 deg and the sleeve showed inside out.  MG_ELB = camera x,y,z,weight
_e = [float(x) for x in os.environ.get('MG_ELB', '0,1,0.5,2').split(',')]
_ek = json.loads(os.environ.get('MG_ELBK', '[2,14,-11,-1]'))
_ek = [x if x >= 0 else n + x for x in _ek]
if _e[3]:
    rc['elbow_vec'] = {'L': tuple(_e[:3])}
    rc['elbow_down'] = {'L': [(_ek[0], 0.0), (_ek[1], _e[3]), (_ek[2], _e[3]), (_ek[3], 0.0)]}
H.RECIPES['coopr_mg42_reload'] = rc
ctl = json.load(open(os.path.join(T, '..', 'assets', 'ctl_stand.json')))
sk, rep = H.bake('coopr_mg42_reload', ctl)
b = R.skc_io.write(sk)
open(sys.argv[2], 'wb').write(b)
print('wrote', sys.argv[2], sk.numFrames, 'frames', len(b), hashlib.md5(b).hexdigest()[:8], 'LOW', LOW, 'keys', k)
