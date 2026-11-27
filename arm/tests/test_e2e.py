"""End to end in the emulator: casgn-level wrapper -> allocator -> parameter writes -> (DB notify simulated) ->
   synth vt[13] hook -> DSP writes. JUNO-60 (6 voices) vs JUNO-106 (4 voices) vs JUNO-60 + chain (Roland, 4)."""
import os,sys,struct
os.environ.setdefault('JU_APPLI', os.path.join(os.environ.get('WORK','work'),'six6_appli.bin')); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from emu import *
H=struct.unpack('<25I',mu.mem_read(0x60340000,100))
W=dict(zip(['setcount','monoinit','setn','chain','portamode','mono','unison','porta','poly','reset'],[x&~1 for x in H[7:17]]))
K=0x600C45B4; O=0x60108990
call(0x6004b4d4,O); vt=u32(O)
q=[]
def hk(mu,addr,size,u):
    if addr==0x60004c4c: q.append((mu.reg_read(UC_ARM_REG_R2),mu.reg_read(UC_ARM_REG_R3)))
    elif addr==0x60004dc6: q.append(('CHAIN',mu.reg_read(UC_ARM_REG_R1)))
    elif addr==0x60004c40: mu.reg_write(UC_ARM_REG_R0,0)
    else: return
    mu.reg_write(UC_ARM_REG_PC,mu.reg_read(UC_ARM_REG_LR))
for a in (0x60004c4c,0x60004dc6,0x60004c40): mu.hook_add(UC_HOOK_CODE,hk,begin=a,end=a)
def play(label,notes):
    voices=set(); dsp=set()
    for n,v in notes:
        del q[:]; r=call(W['poly'],K,n,v); assert r=='ok',r
        evs=list(q)
        for e in evs:
            if e[0]=='CHAIN': voices.add('chain->MIDI'); continue
            i,val=e
            if 0x113<=i<0x11b: voices.add(i-0x113+1)
            call(u32(vt+13*4)&~1,O,i,1,val,clear=True)
            for d,x,pc in summary():
                if d.split()[1][:2] in ('A0',): dsp.add(d)
    print('%-28s voices used %s'%(label,sorted(voices,key=str)))
    print('   DSP pitch/gate words written:',' '.join(sorted(d for d in dsp if d[-1] in '01')))
mu.mem_write(K,b'\0'*0x668); call(0x6000630a); call(W['reset'],K); call(W['setcount'],K,4)
chord=[(48+3*i,100) for i in range(7)]+[(48+3*i,0) for i in range(7)]
mu.mem_write(O+0xd4,struct.pack('<i',0)); play('JUNO-60, chain off',chord)
mu.mem_write(O+0xd4,struct.pack('<i',1)); play('JUNO-106',chord)
mu.mem_write(O+0xd4,struct.pack('<i',0)); call(W['chain'],K,1); play('JUNO-60, chain on',chord)
call(W['chain'],K,0); play('JUNO-60, chain off again',chord)
