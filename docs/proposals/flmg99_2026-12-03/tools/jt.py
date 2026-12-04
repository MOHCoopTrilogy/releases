import struct
d=open(r"H:/hzm_work/frontline_study/x/DEFAULT.XBE","rb").read()
base=struct.unpack_from("<I",d,0x104)[0]
nsec=struct.unpack_from("<I",d,0x11c)[0]; sh=struct.unpack_from("<I",d,0x120)[0]-base
def v2f(va):
    for i in range(nsec):
        fl,va0,vs,ra,rs=struct.unpack_from("<5I",d,sh+i*56)
        if va0<=va<va0+rs: return ra+va-va0
off=v2f(0x22f30)
print([hex(x) for x in struct.unpack_from("<11I",d,off)])
