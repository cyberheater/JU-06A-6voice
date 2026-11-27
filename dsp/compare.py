import subprocess, numpy as np, sys
fs=44100; N=1<<15
def run(b,args):
    out=subprocess.run(['./'+b]+[str(a) for a in list(args[:5])+[N+4096,0,args[5]]],capture_output=True,text=True).stdout.split()
    return np.array([float(x) for x in out])
def analyse(x,f0):
    w=np.hanning(len(x)); X=np.abs(np.fft.rfft((x-x.mean())*w)); fr=np.fft.rfftfreq(len(x),1/fs)
    k=np.argmax(X[5:])+5; fpk=fr[k]; harm=[]; mask=np.zeros_like(X,bool)
    for h in range(1,int(20000/f0)+1):
        i=int(round(h*f0*len(x)/fs)); s=slice(max(i-6,0),i+7); harm.append(X[s].max()); mask[s]=True
    harm=np.array(harm); ref=max(harm.max(),1e-12)
    alias=X[(~mask)&(fr>30)&(fr<20000)]
    return fpk, 20*np.log10(harm/ref+1e-12), 20*np.log10(np.sqrt(np.mean(alias**2))/ref+1e-12)
tests=[('saw',1,0,0,0,0),('square',0,1,0,0,-0.5),('pulse ~25%',0,1,0,0,-0.25),('sub',0,0,1,0,0),('saw+sq+sub',1,1,1,0,-0.5)]
for pitch in (2.75,4.75,6.75,7.75):
    f0=440*2**(pitch-4.75); print('=== pitch %.2f (%.0f Hz)'%(pitch,f0))
    for name,s,p,u,pw,cb in tests:
        o=run('h_old',[pitch,s,p,u,pw,cb]); n=run('h_new',[pitch,s,p,u,pw,cb])
        fo,ho,ao=analyse(o,f0); fn,hn,an=analyse(n,f0)
        lvl=20*np.log10(np.std(n)/max(np.std(o),1e-12))
        d=np.abs(ho-hn); strong=ho>-40   # compare harmonics that matter (within 40 dB of the strongest)
        l15=max(int(15000/f0),1)
        print('  %-12s peak %7.1f/%7.1f Hz | level %+.2f dB | max diff (strong harmonics) <15k %.2f dB, <20k %.2f dB | alias old %.0f new %.0f dB'%(
            name,fo,fn,lvl,(d[:l15][strong[:l15]]).max(),(d[strong]).max(),ao,an))
