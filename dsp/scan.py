import re
from asmtext import disasm, T
def L(k): return [int(x,16) for x in open(k+'.hex').read().split()]
def pervoice(a,b):
    A,Bw=L(a),L(b); return [(i,y) for i,(x,y) in enumerate(zip(A,Bw)) if x!=y]
def used_cells(progs):
    used=set()
    for k in progs:
        t,rep=disasm.program(L(k),T)
        for l in t.splitlines():
            for m in re.finditer(r'\[([0-9a-f]{4})\]',l.split(';')[0]): used.add(int(m.group(1),16))
    return used
CORES={'c0':(['c0_1000','c0_1900','c0_2c00','c0_3f00','c0_5700','c0_1400'],'c0_1900','c0_2c00','c0_3f00','c0_5700'),
       'c1':(['c1_0300','c1_1200','c1_2500','c1_3800','c1_5000','c1_0700'],'c1_1200','c1_2500','c1_3800','c1_5000')}
if __name__=='__main__':
    for core,(progs,vA,vB,dA,dB) in CORES.items():
        used=used_cells(progs); u0=set(x for x in used if x<0x800)
        vb=[y for i,y in pervoice(vA,vB) if y<0x800]; db=[y for i,y in pervoice(dA,dB) if y<0x800]
        print(core,'vB bank0 %03x-%03x'%(min(vb),max(vb)),' dcoB bank0 %03x-%03x'%(min(db),max(db)))
        runs=[];s=None
        for a in range(0x800):
            if a not in u0:
                if s is None: s=a
            elif s is not None: runs.append((s,a-1)); s=None
        if s is not None: runs.append((s,0x7ff))
        print('   free runs >=16:',' '.join('%03x-%03x'%r for r in runs if r[1]-r[0]>=15))
        print('   bank1 used',sorted('%04x'%x for x in used if 0x2000<=x<0x2800),' A1 used',sorted('%04x'%x for x in used if 0xa100<=x<0xa200))
