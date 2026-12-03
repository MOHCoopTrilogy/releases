import io,wave,sys,numpy as np
def load(data):
    w=wave.open(io.BytesIO(data) if isinstance(data,bytes) else data); sr=w.getframerate(); ch=w.getnchannels(); sw=w.getsampwidth(); n=w.getnframes()
    raw=w.readframes(n)
    if sw==2: x=np.frombuffer(raw,dtype='<i2').astype(float)/32768
    elif sw==1: x=(np.frombuffer(raw,dtype=np.uint8).astype(float)-128)/128
    elif sw==4: x=np.frombuffer(raw,dtype='<i4').astype(float)/2**31
    else: x=np.frombuffer(raw,dtype='<i2').astype(float)/32768
    return sr,x.reshape(-1,ch).mean(1)
def an(sr,x):
    X=np.abs(np.fft.rfft(x))**2; f=np.fft.rfftfreq(len(x),1/sr)
    t=X.sum()+1e-20
    cen=(X*f).sum()/t
    return dict(sr=sr,dur=len(x)/sr,cen=cen,sub250=X[f<250].sum()/t,sub100=X[f<100].sum()/t,
        mid=X[(f>=250)&(f<2000)].sum()/t,hi=X[f>=2000].sum()/t,
        peak=20*np.log10(np.abs(x).max()+1e-9),energy=10*np.log10((x**2).sum()/sr+1e-12),
        rms100=20*np.log10(np.sqrt((x[:int(.1*sr)]**2).mean())+1e-9))
def lp_energy_db(sr,x,fc=250):
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/sr)
    lo=np.fft.irfft(X*(f<fc),len(x)); hi=x-lo
    return 10*np.log10((lo**2).sum()/sr+1e-12),10*np.log10((hi**2).sum()/sr+1e-12)
