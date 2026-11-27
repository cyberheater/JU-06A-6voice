"""Run the Appli start code (0x60000000 .. jump to ITCM main 0x01008ABD) in unicorn and check the extension."""
import sys,struct
from unicorn import *
from unicorn.arm_const import *
import fwpatch
app=open(sys.argv[1],'rb').read(); blob=open(sys.argv[2],'rb').read()
mu=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
mu.mem_map(0x60000000,0x01000000); mu.mem_write(0x60000000,app)
for b,s in [(0x01000000,0x40000),(0x20000000,0x40000),(0x40000000,0x01000000)]: mu.mem_map(b,s)
mu.reg_write(UC_ARM_REG_SP,0x0100f000)
try: mu.emu_start(0x60000001,0x01008abc,count=20000000)
except UcError as e: print('ERR',e,hex(mu.reg_read(UC_ARM_REG_PC)))
pc=mu.reg_read(UC_ARM_REG_PC); print('stopped at',hex(pc))
run=bytes(mu.mem_read(fwpatch.RUN,len(blob))); print('blob at RUN identical:',run==blob)
bss=bytes(mu.mem_read(0x600BF50C,0x27626c)); print('bss all zero:',bss==b'\0'*len(bss))
itcm=bytes(mu.mem_read(0x01000300,0xE99C)); print('ITCM copy ok:',itcm==app[0xBF50C:0xBF50C+0xE99C])
print('heap literal:',hex(struct.unpack('<I',mu.mem_read(0x6000b2c0,4))[0]))
