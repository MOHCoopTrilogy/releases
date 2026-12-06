import sys,re,struct
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common
from flcore import Disc
D=Disc(common.EA_ISO)
idx=D.index
files=list(idx.keys()) if isinstance(idx,dict) else list(idx)
print('files',len(files))
pats=[b'MELEE_ENTER',b'ENTER_CLOSE',b'MeleeAttacking',struct.pack('<I',0x9161e4c6),struct.pack('<I',0xddd2e689),struct.pack('<I',0x1bbd7834),struct.pack('<I',0xaa23d8c7)]
tot=0
for f in files:
    try: b=D.read(f)
    except Exception as e: continue
    tot+=len(b)
    for p in pats:
        n=b.count(p)
        if n: print(f,p if len(p)>4 else hex(struct.unpack('<I',p)[0]),n)
print('bytes searched',tot)
