"""Emulator check of six_ctl: every voice-5/6 write must equal the voice-2/4 write moved by the address map."""
import os,sys,re,sys
os.environ.setdefault('JU_APPLI', os.path.join(os.environ.get('WORK','work'),'six6_appli.bin')); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from emu import *
O=0x60108990
assert call(0x6004b4d4,O)=='ok'
vt=u32(O)
def vcall(n,*a): return call(u32(vt+4*n)&~1,O,*a)
def parse(d):
    m=re.match(r'c(\d) ([AC])0([0-9A-F]{2})(\+4)?$',d)
    return (int(m.group(1)),m.group(2),int(m.group(3),16)) if m else None
def who(p):
    c,b,i=p
    if i==0xFF: return 'spare'
    if c==0 and ((b=='A' and 0xA0<=i<=0xAC) or (b=='C' and (0xC0<=i<=0xE3 or i==0xBA))): return 'v5'
    if c==1 and ((b=='A' and 0xC0<=i<=0xCC) or (b=='C' and (0xC0<=i<=0xE3 or i==0xB3))): return 'v6'
    if c==0 and ((b=='A' and 0xC0<=i<=0xCC) or (b=='C' and (0x78<=i<=0x9B or i==0xB9))): return 'v2'
    if c==1 and ((b=='A' and 0xA0<=i<=0xAC) or (b=='C' and (0x71<=i<=0x94 or i==0xB2))): return 'v4'
    return 'other'
def mapped(p):
    c,b,i=p
    if c==0: return (0,b,i-0x20) if b=='A' else (0,b,0xBA if i==0xB9 else i+0x48)
    return (1,b,i+0x20) if b=='A' else (1,b,0xB3 if i==0xB2 else i+0x4F)
def groups(s):
    g={}
    for d,v,pc in s:
        p=parse(d)
        if p: g.setdefault(who(p),[]).append((p,v))
    return g
def check(label,s,ignore=()):
    g=groups(s); bad=[]
    for src,dst in (('v2','v5'),('v4','v6')):
        exp=sorted((mapped(p),v) for p,v in g.get(src,[]) if mapped(p) not in ignore)
        got=sorted((p,v) for p,v in g.get(dst,[]) if p not in ignore)
        if exp!=got: bad.append((src,dst,exp,got))
    return bad
names={int(l[:3],16):l[4:36].strip() for l in open('' + os.environ.get('WORK','work') + '/params.txt')}
lines=open('' + os.environ.get('WORK','work') + '/params.txt').readlines()
fails=0
# 1. init (vt4): analog tables differ on purpose for the VCF pair / DCO drift / detune
r=vcall(4,1,1,1); s=summary()
g=groups(s)
diff=check('vt4',s)
print('vt4',r,'v5 writes',len(g.get('v5',[])),'v6',len(g.get('v6',[])),'spare',len(g.get('spare',[])))
for src,dst,exp,got in diff:
    e=dict(exp); gg=dict(got)
    for k in sorted(set(e)|set(gg)):
        if e.get(k)!=gg.get(k): print('   %s->%s %s: voice-%s value %s, ours %s'%(src,dst,k,src[1],e.get(k) and '%.6g'%f32(e[k]),gg.get(k) and '%.6g'%f32(gg[k])))
for n in (5,6,7):
    r=vcall(n,0,0,0); s=summary(); print('vt%d'%n,r,'mismatch' if check('',s) else 'v5/v6 = v2/v4 moved', len(groups(s).get('v5',[])))
# 2. every parameter, min/mid/max
for pid in range(0x48a):
    if names[pid]=='_reserve_' or pid in (0x6b,) or 0x113<=pid<=0x12a: continue
    mn,mx=[int(x) for x in re.findall(r'min (-?\d+) max (-?\d+)',lines[pid])[0]]
    for v in sorted(set([mn,(mn+mx)//2,mx])):
        r=vcall(13,pid,1,v); s=summary()
        ign=()
        if pid==0x2a5: ign=((0,'C',0xC1),(1,'C',0xC1))   # unison detune: our own values
        bad=check('',s,ign)
        if bad or r!='ok':
            fails+=1; print('MISMATCH param %03x %s=%d'%(pid,names[pid],v),r,bad[:1])
# unison detune values
for v in (0,3):
    vcall(13,0x2a5,1,v); print('ASSIGN MODE %d detune:'%v,' '.join('%s=%.6g'%(d,f32(x)) for d,x,pc in summary() if parse(d) and parse(d)[2] in (0x39,0x79,0x32,0x72,0xC1)))
# 3. notes/gates/mutes: voice 5 with value v == voice 2 with v, moved; nothing else touched
for k,(a,b) in enumerate(((0x117,0x114),(0x11f,0x11c),(0x127,0x124),(0x118,0x116),(0x120,0x11e),(0x128,0x126))):
    for v in (0,1,60,100,127):
        vcall(13,b,1,v); ref=groups(summary())
        vcall(13,a,1,v); got=groups(summary())
        src='v2' if k<3 else 'v4'; dst='v5' if k<3 else 'v6'
        exp=sorted((mapped(p),x) for p,x in ref.get(src,[])); g2=sorted(got.get(dst,[]))
        others=[x for x in got if x!=dst]
        if exp!=g2 or others: fails+=1; print('MISMATCH %x vs %x v=%d'%(a,b,v),exp,g2,others)
print('voice 5/6 note-gate-mute checks done')
# ids 7/8 ignored
vcall(13,0x119,1,60); print('CTRL NOTE 7 writes:',len(summary()))
# 4. resend-all
r=vcall(10,1,0,0); g=groups(summary()); print('vt10',r,{k:len(v) for k,v in g.items()})
# 5. JUNO-106 mode: hooks must add nothing
mu.mem_write(O+0xd4,struct.pack('<I',1))
extra=0
for pid in list(range(0x1a1,0x268))+[0xf,0x113,0x117,0x11b,0x11f,0x149]:
    vcall(13,pid,1,1); g=groups(summary()); extra+=len(g.get('spare',[]))
    for d,x,pc in summary():
        if pc>=0x60340000 and pc<0x60380000: extra+=1
vcall(4,1,1,1); vcall(10,1,0,0)
print('JUNO-106 mode: writes from our code / spare:',extra)
print('FAILS',fails)
