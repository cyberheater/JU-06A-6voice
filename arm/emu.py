import struct,sys,collections
from unicorn import *
from unicorn.arm_const import *
B=0x60000000
import os; img=open(os.environ['JU_APPLI'],'rb').read()
mu=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
mu.mem_map(B,0x400000); mu.mem_write(B,img)
for base,size in [(0x01000000,0x40000),(0x20000000,0x40000),(0x40000000,0x01000000),(0xE0000000,0x100000),(0x02000000,0x10000),(0x70000000,0x100000),(0x70200000,0x400000)]:
    mu.mem_map(base,size)
mu.mem_write(0x02000000,bytes([0x00,0x20,0x70,0x47]))
mu.mem_write(0x02003000,struct.pack('<1024I',*([0x02000001]*1024)))
def cp(dst,n,src): mu.mem_write(dst,img[src-B:src-B+n])
cp(0x01000300,0xE99C,0x600BF50C); cp(0x01010000,0x64,0x600CDEA8); cp(0x20000000,0x468,0x600CDF0C)
mu.mem_write(0x600BF50C,b'\0'*0x27626c)
log=[]
def w(mu,acc,addr,size,val,u):
    log.append(('W',addr,val&0xffffffff,size,mu.reg_read(UC_ARM_REG_PC)))
mu.hook_add(UC_HOOK_MEM_WRITE,w,begin=0x40000000,end=0x40ffffff)
def unm(mu,acc,addr,size,val,u):
    try: mu.mem_map(addr&~0xfff,0x1000); return True
    except UcError: return False
mu.hook_add(UC_HOOK_MEM_READ_UNMAPPED|UC_HOOK_MEM_WRITE_UNMAPPED|UC_HOOK_MEM_FETCH_UNMAPPED,unm)
HEAP=[0x70200000]
def _new(mu,addr,size,u):
    n=mu.reg_read(UC_ARM_REG_R0) or 1; p=HEAP[0]; HEAP[0]=(p+n+15)&~7
    mu.mem_write(p,b'\0'*n); mu.reg_write(UC_ARM_REG_R0,p)
    mu.reg_write(UC_ARM_REG_PC,mu.reg_read(UC_ARM_REG_LR))
mu.hook_add(UC_HOOK_CODE,_new,begin=0x6004d744,end=0x6004d744)
calls=collections.Counter()
def call(fn,*args,count=5000000,clear=True):
    regs=[UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3]
    for r in regs: mu.reg_write(r,0)
    for r,v in zip(regs,args): mu.reg_write(r,v&0xffffffff)
    mu.reg_write(UC_ARM_REG_SP,0x70080000); mu.reg_write(UC_ARM_REG_LR,0x70000001)
    if clear: del log[:]
    try: mu.emu_start(fn|1,0x70000000,count=count)
    except UcError as e: return 'ERR %s pc %x'%(e,mu.reg_read(UC_ARM_REG_PC))
    pc=mu.reg_read(UC_ARM_REG_PC)
    return 'ok' if pc==0x70000000 else 'stopped pc %x'%pc
def u32(a): return struct.unpack('<I',mu.mem_read(a,4))[0]
def f32(u): return struct.unpack('<f',struct.pack('<I',u))[0]
mu.mem_write(0x40002004,b'\xff\xff\xff\xff')
def show(lg=None,filt=None):
    for t,a,v,s,pc in (lg if lg is not None else log):
        if filt and not filt(a): continue
        print('  pc %08x  [%08x] <- %08x (%s)'%(pc,a,v,('%g'%f32(v)) if s==4 else ''))
def dec(a):
    """address -> (core, 'bank word') description"""
    if 0x40101000<=a<0x40101800:
        o=a-0x40101000; core=o>>10; idx=(o&0x3ff)>>2
        return 'c%d A%03X'%(core,idx)
    if 0x40140000<=a<0x40180000:
        core=(a>>17)&1; o=a&0x1ffff
        if o>=0x10000: return 'c%d PROG+%04x'%(core,o-0x10000)
        page=o&0xf000; i=(o&0xfff)>>4; sub=o&0xf
        return 'c%d %X%03X+%d'%(core,page>>12,i,sub)
    if a in (0x40100900,0x40100904): return 'PORT%s'%('cmd' if a==0x40100900 else 'val')
    return '%08x'%a
def summary(lg=None, only_val=True):
    out=[]
    for t,a,v,s,pc in (lg if lg is not None else log):
        d=dec(a)
        if only_val and d.endswith(('+0','+8','+12')): continue
        out.append((d,v,pc))
    return out
# blob support: copy the extension to RUN as the start code would
if len(img) > 0xCE374:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import fwpatch
    mu.mem_write(fwpatch.RUN, img[fwpatch.LOAD+fwpatch.STUB_MAX-B:])
MODEL=[None]
def _dbget(mu,addr,size,u):
    if MODEL[0] is not None and mu.reg_read(UC_ARM_REG_R1)==0x6b:
        mu.mem_write(mu.reg_read(UC_ARM_REG_R2),struct.pack('<i',MODEL[0]))
        mu.reg_write(UC_ARM_REG_R0,1); mu.reg_write(UC_ARM_REG_PC,mu.reg_read(UC_ARM_REG_LR))
mu.hook_add(UC_HOOK_CODE,_dbget,begin=0x6000a3b4,end=0x6000a3b4)
def queue(q):
    cap,cnt=u32(q),u32(q+4); buf=u32(q+12)
    return cap,[struct.unpack('<3I',mu.mem_read(u32(buf+4*i),12)) for i in range(cnt)]
