"""[eagunbass] every WpnFire_NPC_* event of an EA level from the disc's Audio.ubr: records per layer (bank, sample,
volume %, pitch /4096, delay, falloff m, chance), and each record's decoded sample spectrum (centroid, share < 250 Hz).
usage: npcdump.py <level> <outdir>"""
import sys, os, types, json, io, wave, subprocess, tempfile
import numpy as np
sys.path.insert(0, r"H:\hzm_work\decodeaudit\snd\eagun")
from common import disc
import eadiscsfx as X
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spec import an

VGM = r"H:\hzm_work\frontline_tools\hzmconv_release\dist\hzmconv\tools\vgmstream\vgmstream-cli.exe"
lv, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
d = f"DATA/{lv.split('_')[0]}/{lv}/SOUND/"
ev = X.ubr_events(disc.read(d + "Audio.ubr"))
GUNS = ["MP40", "PPSH", "Gewehr", "Kar98", "Kar98K", "Mauser", "MP44", "STG44", "Stg44", "MG42", "MG34", "Thompson",
        "BAR", "M1", "Garand", "Luger", "Walther", "P38", "Panzerschreck", "Bazooka", "Shotgun", "Mosin", "Nagant", "SVT",
        "DP28", "Sten", "Webley", "Lee", "Enfield", "Colt", "Tokarev", "TT33", "PTRD", "Veh_Panzer_IV_Cannon",
        "Veh_Panzer_IV_MG", "Veh_Halftrack_MG", "Grenade", "Gewehr43", "G43", "FG42", "Kar98_Sniper", "MP40_LP",
        "MP40_END", "PPSH_LP", "PPSH_END", "MG42_LP", "MG42_END"]
found = {}
for g in GUNS:
    for pre in ("WpnFire_NPC_", "WpnFire_"):
        n = pre + g
        if X.crc(n) in ev:
            found[n] = ev[X.crc(n)]
# every event that shares a 'set' (FalloffType) value with a found NPC event, unnamed
named = {X.crc(n) for n in found}
tmp = tempfile.mkdtemp(prefix="eagb_")
banks = {}


def sample(bank, idx):
    for bit in sorted(X.BANKS, key=lambda b: (b != bank, b)):
        if bank & bit:
            nm = X.BANKS[bit]
            if nm not in banks:
                try:
                    data = disc.read(d + nm)
                except Exception:
                    banks[nm] = None
                    continue
                banks[nm] = os.path.join(tmp, nm)
                open(banks[nm], "wb").write(data)
            if banks[nm]:
                dst = os.path.join(out, "%s_%d.wav" % (nm.split(".")[0], idx))
                if not os.path.exists(dst):
                    subprocess.run([VGM, "-s", str(idx + 1), "-i", "-o", dst, banks[nm]], stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
                return dst if os.path.exists(dst) else None
    return None


res = {}
for n, recs in found.items():
    print("==", n, len(recs), "records")
    rows = []
    for r in sorted(recs, key=lambda r: (r["layer"], r["bank"], r["idx"])):
        p = sample(r["bank"], r["idx"])
        s = {}
        if p:
            X.SR = 22050
            a = X._read_wav(p)
            pm = (r["pmin"] + r["pmax"]) / 2.0 / 4096.0
            # the sample as played: rate x pitch (a pitch k shifts every frequency by k)
            s = an(22050, a)
            s["cen_played"] = s["cen"] * pm
            s["dur_played"] = s["dur"] / pm
        row = dict(layer=r["layer"], set=r["set"], bank=r["bank"], idx=r["idx"], vol=(r["vmin"], r["vmax"]),
                   pitch=(round(r["pmin"] / 4096, 3), round(r["pmax"] / 4096, 3)), delay=(r["dmin"], r["dmax"]),
                   fall=(r["fstart"], r["fend"]), chance=r["prob"], file=os.path.basename(p) if p else None,
                   cen=round(s.get("cen", 0)), cen_played=round(s.get("cen_played", 0)),
                   sub250=round(s.get("sub250", 0), 2), sub100=round(s.get("sub100", 0), 2),
                   dur=round(s.get("dur_played", 0), 2), peak=round(s.get("peak", 0), 1), E=round(s.get("energy", 0), 1))
        rows.append(row)
        print("  L%d set%d bank%x #%-4d vol %3d-%3d%% pitch %.3f-%.3f delay %s fall %s-%sm ch%d | %s cen %d (played %d) <250 %.2f <100 %.2f dur %.2f peak %.1f E %.1f"
              % (row["layer"], row["set"], row["bank"], row["idx"], row["vol"][0], row["vol"][1], row["pitch"][0],
                 row["pitch"][1], row["delay"], row["fall"][0], row["fall"][1], row["chance"], row["file"], row["cen"],
                 row["cen_played"], row["sub250"], row["sub100"], row["dur"], row["peak"], row["E"]))
    res[n] = rows
json.dump(res, open(os.path.join(out, "npcfire_%s.json" % lv), "w"), indent=1)
