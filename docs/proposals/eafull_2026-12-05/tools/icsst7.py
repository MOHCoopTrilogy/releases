import sys
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common, eagraph, eaanim
from flcore import Disc
d = Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
bank = eaanim.Bank(d)
G = {"d87469ac":"crouchedpartisanfemale","3d64633c":"hidejumpover01","7ac419ec":"hidejumpover02","47a4305c":"hidejumpover03",
"66bc4f38":"hidingincover01","898d0278":"jumpoverwall","6fa26db1":"placingcharge","45d7352a":"polishingweapon","0eef4efc":"tyingbootlaces",
"cd4f7d2d":"blockingdoor","58b3d971":"callsplayer","8a0755ac":"cheering01","cda72f7c":"cheering02","f0c706cc":"cheering03","a4e6e778":"explainsplan",
"40cb643f":"guardatpost","d666e9a5":"guardidling","6e3982b9":"guardstopsplayer","3051db7e":"hidingincover2","ddfb5af6":"jumpintochurch01",
"9a5b2026":"jumpintochurch02","aceb1d29":"kickopengate","dbc630a9":"nemesisorders","d66cdc9f":"partisanidling","19ffa875":"partisanleadersaysgofight",
"c82b0fe4":"speakingintomike","4964a24d":"deadposeflatonground01","02bea96a":"MMG","ae13bfa3":"MMGTower","9ccf1b09":"prone?"}
sc = eagraph.state_clips(d)
for gid, rows in sorted(sc.items()):
    k = "%08x" % gid
    if k not in G: continue
    out = []
    for sid, name, cl, sel in rows:
        if name and ("ENTER" in name or "EXIT" in name or name in ("ACTION","IDLE") or "CROUCH" in name):
            out.append("%s=%s" % (name, "/".join("%08x(%.2fs)" % (c, bank.clip(c).dur if hasattr(bank.clip(c),'dur') else -1) if c in bank.clips else "%08x" % c for c in cl)))
    print(G[k], k, " ; ".join(out))
