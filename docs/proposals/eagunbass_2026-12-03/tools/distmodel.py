"""[eagunbass] what an EA NPC shot sounds like at distance d: the ORIGINAL (each disc layer through its own
FalloffStart..End, linear [PROV: curve type not decoded]) against the CONVERTED pool (all layers baked at their close
ratio, one alias falloff), plus the mod's own layers on the same shot (coop_gunSub from Weapon::Shoot for every shooter,
coop_gunTail past coop_gunTailDist), in v1.10.97 (3D gain = base) and v1.10.98 (alias volume honoured).
Band energies are of the wav as played (pitch applied); low = < 250 Hz."""
import sys, os, json, glob
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spec import load

U = 48.0          # units per metre (eadiscsfx falloff x 48)
SR = 22050
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
dump = json.load(open(os.path.join(D, "disc", "npcfire_1_11.json")))


def rd(p):
    sr, x = load(open(p, "rb").read())
    if sr != SR:
        t = np.arange(int(len(x) * SR / sr)) * (sr / SR)
        x = np.interp(t, np.arange(len(x)), x)
    return x


def pitch(a, p):
    if abs(p - 1) < 1e-3:
        return a
    return np.interp(np.arange(0, len(a) - 1, p), np.arange(len(a)), a)


def bands(a):
    X = np.abs(np.fft.rfft(a)) ** 2
    f = np.fft.rfftfreq(len(a), 1 / SR)
    return X[f < 250].sum() / SR, X[f >= 250].sum() / SR, X[f >= 2000].sum() / SR


def lin(d, a, b):
    return float(np.clip(1 - (d - a) / max(b - a, 1e-6), 0, 1)) if d > a else 1.0


def db(x):
    return 10 * np.log10(max(x, 1e-12))


def layers(ev):
    """one mean record per layer (energy averaged over the layer's records), as played: pitch, mean volume"""
    out = {}
    for r in ev:
        p = os.path.join(D, "disc", r["file"])
        a = pitch(rd(p), sum(r["pitch"]) / 2) * (sum(r["vol"]) / 200.0)
        lo, hi, vhi = bands(a)
        out.setdefault(r["layer"], []).append((lo, hi, vhi, r["fall"], sum(r["delay"]) / 2))
    res = {}
    for ln, rs in out.items():
        res[ln] = dict(lo=np.mean([x[0] for x in rs]), hi=np.mean([x[1] for x in rs]), vhi=np.mean([x[2] for x in rs]),
                       fall=rs[0][3])
    return res


PAK = os.path.join(D, "wav")
GUN = {"WpnFire_NPC_MP40": ("sfx_ea_npcfire_mp40_*.wav", 1.32, 0.05, 240, 2160, "light"),
       "WpnFire_NPC_PPSH": ("sfx_ea_npcfire_ppsh_*.wav", 1.82, 0.01, 144, 2880, "light"),
       "WpnFire_NPC_Gewehr": ("sfx_ea_npcfire_gewehr_*.wav", 0.80, 0.20, 144, 1680, "mid")}
SUB = {"light": (r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod\sound\coop_fx\gun_sub_light.wav", 0.75, 0.05, 600, 2600),
       "mid": (r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod\sound\coop_fx\gun_sub_mid.wav", 0.95, 0.06, 800, 3600)}
TAILS = [r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod\sound\coop_fx\gun_tail_mid1.wav",
         r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod\sound\coop_fx\gun_tail_mid2.wav"]
TAILF = [r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod\sound\coop_fx\gun_tail_far1.wav",
         r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod\sound\coop_fx\gun_tail_far2.wav"]


def mean_bands(paths, p=1.0, g=1.0):
    b = np.array([bands(pitch(rd(x), p) * g) for x in paths])
    return b.mean(0)


tl_mid = mean_bands(TAILS, 1.025)      # tail mid alias pitch 1.0+0.05/2
tl_far = mean_bands(TAILF, 0.975)
dists = [5, 10, 15, 20, 25, 30, 40, 50]
report = {}
for ev, (pat, av, avr, mn, mx, subk) in GUN.items():
    L = layers(dump[ev])
    paks = sorted(glob.glob(os.path.join(PAK, pat)))
    import re as _re
    al = [l for l in open(os.path.join(D, "ubers_ubersound_ea_1_11_sfx.scr")).read().splitlines()
          if pat.split("_*")[0].replace("sfx_", "") + " " in l or pat.split("_*")[0].replace("sfx_", "") + "#" in l]
    ap = float(al[0].split()[6]) + float(al[0].split()[7]) / 2
    pk = mean_bands(paks, ap)
    sb = SUB[subk]
    sbb = mean_bands([sb[0]], 1.02)
    print("\n==", ev, "| layers:", {k: (round(db(v["lo"]), 1), round(db(v["hi"]), 1), v["fall"]) for k, v in L.items()})
    print("   d(m)  ORIGINAL lo-hi dB  low%  | PAK lo-hi low% | .97 total(+sub+tail) low% lo-hi | .98 total low% lo-hi | level .98-.97 dB")
    rows = []
    for dm in dists:
        d = dm * U
        olo = sum(v["lo"] * lin(dm, *v["fall"]) ** 2 for v in L.values())
        ohi = sum(v["hi"] * lin(dm, *v["fall"]) ** 2 for v in L.values())
        g = lin(d, mn, mx) ** 2
        plo, phi = pk[0] * g, pk[1] * g
        gs = lin(d, sb[3], sb[4]) ** 2
        tail = tl_far if d > 2800 else (tl_mid if d > 1400 else np.zeros(3))
        gt = lin(d, 1000, 6000) ** 2 if d <= 2800 else lin(d, 1600, 10000) ** 2
        tv98 = 1.5 if d > 2800 else 1.3
        # 1.10.97: every 3D one-shot at gain 1.0
        lo97 = plo + sbb[0] * gs + tail[0] * gt
        hi97 = phi + sbb[1] * gs + tail[1] * gt
        av98, sv98 = av + avr / 2, sb[1] + sb[2] / 2
        lo98 = plo * av98 ** 2 + sbb[0] * gs * sv98 ** 2 + tail[0] * gt * tv98 ** 2
        hi98 = phi * av98 ** 2 + sbb[1] * gs * sv98 ** 2 + tail[1] * gt * tv98 ** 2
        r = dict(d=dm, orig_lomhi=db(olo) - db(ohi), orig_low=olo / (olo + ohi + 1e-20),
                 pak_lomhi=db(plo) - db(phi), pak_low=plo / (plo + phi + 1e-20),
                 v97_low=lo97 / (lo97 + hi97 + 1e-20), v97_lomhi=db(lo97) - db(hi97),
                 v98_low=lo98 / (lo98 + hi98 + 1e-20), v98_lomhi=db(lo98) - db(hi98),
                 lvl98m97=db(lo98 + hi98) - db(lo97 + hi97),
                 orig_tot=db(olo + ohi), pak_tot=db(plo + phi))
        rows.append(r)
        print("   %4d   %+6.1f        %4.0f%%   | %+5.1f %4.0f%% | %4.0f%% %+5.1f | %4.0f%% %+5.1f | %+5.1f" % (
            dm, r["orig_lomhi"], 100 * r["orig_low"], r["pak_lomhi"], 100 * r["pak_low"], 100 * r["v97_low"],
            r["v97_lomhi"], 100 * r["v98_low"], r["v98_lomhi"], r["lvl98m97"]))
    report[ev] = rows
json.dump(report, open(os.path.join(D, "distmodel.json"), "w"), indent=1, default=float)
