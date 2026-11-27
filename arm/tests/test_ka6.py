"""Differential test: Roland's key_asgn (object 0x600C45B4) vs ka6.c at N = 4, same random note sequences.
   Compares the full sequence of NOTE/GATE/MUTE parameter writes. Then exercises N = 6."""
import os,sys,random,sys,struct
os.environ.setdefault('JU_APPLI', os.path.join(os.environ.get('WORK','work'),'six6_appli.bin')); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from emu import *
H=struct.unpack('<25I',mu.mem_read(0x60340000,100))
T=dict(zip(['reset','ringinit','setcount','poly','porta','mono','unison','portamode'],[x&~1 for x in H[17:25]]))
K=0x600C45B4
ev=[]; CLOCK=[0]
def hk(mu,addr,size,u):
    if addr==0x60004c4c: ev.append((mu.reg_read(UC_ARM_REG_R2),mu.reg_read(UC_ARM_REG_R3)))
    elif addr==0x60004c40: mu.reg_write(UC_ARM_REG_R0,CLOCK[0])
    elif addr==0x60004dc6: ev.append(('CHAIN',))
    else: return
    mu.reg_write(UC_ARM_REG_PC,mu.reg_read(UC_ARM_REG_LR))
for a in (0x60004c4c,0x60004c40,0x60004dc6): mu.hook_add(UC_HOOK_CODE,hk,begin=a,end=a)
R={'poly':0x60005eea,'porta':0x60006070,'mono':0x6000517c,'unison':0x600054c0}
def run(fn,*a):
    del ev[:]; r=call(fn,*a)
    assert r=='ok',(hex(fn),r); return list(ev)
def fresh():
    mu.mem_write(K,b'\0'*0x668)
    run(0x6000630a); run(0x60004f02,K); run(0x600056f8,K,4)
    run(T['ringinit']); run(T['reset'],4); run(T['setcount'],4)
def name(e):
    if e[0]=='CHAIN': return 'CHAIN'
    i,v=e; b=0x113 if i<0x11b else 0x11b if i<0x123 else 0x123
    return '%s%d=%d'%({0x113:'N',0x11b:'G',0x123:'M'}[b],i-b+1,v)
fails=0; total=0
for mode in ('poly','porta','mono','unison'):
    for seed in range(300):
        rnd=random.Random(seed); fresh(); held=[]
        if mode=='unison': run(0x60004ed2,K,4)
        steps=[]
        for st in range(rnd.randrange(5,40)):
            CLOCK[0]+=rnd.choice([1,5,30,150,400])
            if rnd.random()<0.03:
                a=run(0x600057f0,K); b=run(T['portamode']); steps.append('portamode')
            elif held and (rnd.random()<0.45 or len(held)>7):
                n=held.pop(rnd.randrange(len(held))); a=run(R[mode],K,n,0); b=run(T[mode],n,0); steps.append('off%d'%n)
            else:
                n=rnd.randrange(36,48)
                v=rnd.randrange(1,128)
                if n not in held: held.append(n)
                a=run(R[mode],K,n,v); b=run(T[mode],n,v); steps.append('on%d/%d'%(n,v))
            total+=1
            if a!=b:
                fails+=1
                if fails<6: print('DIFF',mode,'seed',seed,'after',' '.join(steps[-6:]),'\n  roland',' '.join(map(name,a)),'\n  ka6   ',' '.join(map(name,b)))
                break
    print(mode,'done, fails so far',fails)
print('N=4: %d steps compared, %d mismatching sequences'%(total,fails))
# N = 6 demo
for mode in ('poly','unison','mono'):
    run(T['reset'],6); run(T['setcount'],6)
    print('N=6',mode)
    for n,v in ([(48,100),(52,100),(55,100),(59,100),(62,100),(65,100),(67,100),(65,0),(70,90)] if mode!='unison' else [(48,100),(55,100),(60,100),(64,100),(60,0),(67,80)]):
        e=run(T[mode],n,v)
        print('   %s %d -> %s'%('on ' if v else 'off',n,' '.join(map(name,e))))
