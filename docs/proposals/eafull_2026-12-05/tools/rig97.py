import sys,re,struct
sys.path.insert(0, r"H:\hzm_work\eafull\root\docs\tools\ea"); sys.path.insert(1, r"H:\hzm_work\eafull\audit")
import common
from flcore import Disc
d=Disc(common.EA_ISO).read("DATA/1/1_11/LEVEL_A.STR")
a=0x91ba00; b=d[a:a+10984]
n=struct.unpack_from('<I',b,0x1c)[0]; print('n?',n, struct.unpack_from('<8I',b,0x10))
o=0x1060
while o+0xa0<=len(b):
    if struct.unpack_from('<I',b,o+0x40)[0]!=o+0x40: o+=0x10; continue
    nl=struct.unpack_from('<I',b,o+0x44)[0]; par=struct.unpack_from('<I',b,o+0x50)[0]
    nm=b[o+0x60:o+0x60+nl].decode('latin-1')
    t=struct.unpack_from('<3f',b,o+0x30)
    print('%-26s parent %05x  t (%.3f %.3f %.3f)'%(nm,par,*t))
    o+=0xa0
