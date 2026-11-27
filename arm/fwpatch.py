"""fwpatch.py - JU-06A Appli patcher for the 6-voice project.

Layout of the extension (run address above bss, heap start moved up):
  LOAD 0x600CE380  stub (copies the blob to RUN, then tail-calls Roland's bss memset)
  LOAD+0x40        blob (linked at RUN)
  RUN  0x60340000  blob at run time;  heap (RTOS pool) starts at HEAP 0x60380000 instead of 0x60335778
Patches: 0x60000078 'bl memset' -> 'bl stub';  literal 0x6000B2C0 (heap start) -> HEAP.
The C-library stack top literal (ITCM 0x01007E84 -> 0x60335778, 0x200-byte boot stack) is left alone.
"""
import struct, subprocess, os, sys
B = 0x60000000
LOAD, RUN, HEAP = 0x600CE380, 0x60340000, 0x60380000
STUB_MAX = 0x40
HERE = os.path.dirname(os.path.abspath(__file__))

def thumb_bl(src, dst):
    off = dst - (src + 4); assert -(1 << 24) <= off < (1 << 24) and off % 2 == 0
    s = (off >> 24) & 1; i1 = (off >> 23) & 1; i2 = (off >> 22) & 1
    j1 = (1 - (i1 ^ s)) & 1; j2 = (1 - (i2 ^ s)) & 1
    imm10 = (off >> 12) & 0x3ff; imm11 = (off >> 1) & 0x7ff
    return struct.pack('<HH', 0xF000 | (s << 10) | imm10, 0xD000 | (j1 << 13) | (j2 << 11) | imm11)

def make_stub(src, dst, n):
    asm = f""".syntax unified
.thumb
.global _start
_start:
    ldr r2, =0x{src:08x}
    ldr r3, =0x{dst:08x}
    ldr r12, =0x{n:08x}
1:  ldr r4, [r2], #4
    str r4, [r3], #4
    subs r12, r12, #4
    bgt 1b
    ldr r2, =0x6000009f
    bx r2
.ltorg
"""
    d = os.path.join(HERE, 'build'); os.makedirs(d, exist_ok=True)
    open(d + '/stub.S', 'w').write(asm)
    subprocess.check_call(['arm-none-eabi-gcc', '-mcpu=cortex-m4', '-mthumb', '-nostdlib', '-Wl,-Ttext=0x%x' % LOAD,
                           '-o', d + '/stub.elf', d + '/stub.S'])
    subprocess.check_call(['arm-none-eabi-objcopy', '-O', 'binary', d + '/stub.elf', d + '/stub.bin'])
    b = open(d + '/stub.bin', 'rb').read(); assert len(b) <= STUB_MAX, len(b)
    return b

def u32(img, a): return struct.unpack_from('<I', img, a - B)[0]
def p32(img, a, v): struct.pack_into('<I', img, a - B, v)

def extend(base, blob, patches=()):
    """base Appli bytes + blob (linked at RUN) -> new Appli bytes. patches: list of (addr, bytes, expected_old_bytes)"""
    img = bytearray(base)
    assert len(img) == 0xCE374
    assert img[0x78:0x7c] == thumb_bl(0x60000078, 0x6000009e), 'unexpected bss memset call'
    assert u32(img, 0x6000B2C0) == 0x60335778, 'unexpected heap literal'
    assert len(blob) % 4 == 0 and RUN + len(blob) <= HEAP
    stub = make_stub(LOAD + STUB_MAX, RUN, len(blob))
    img += b'\0' * (LOAD - B - len(img))
    img += stub + b'\0' * (STUB_MAX - len(stub)) + blob
    img[0x78:0x7c] = thumb_bl(0x60000078, LOAD)
    p32(img, 0x6000B2C0, HEAP)
    for a, new, old in patches:
        cur = bytes(img[a - B:a - B + len(new)])
        assert old is None or cur == old, 'patch at %x: found %s expected %s' % (a, cur.hex(), old.hex())
        img[a - B:a - B + len(new)] = new
    return bytes(img)

def build_bq(appli, out_path):
    sys.path.insert(0, HERE)
    from bq_build import build
    out = build(open(os.path.join(HERE, 'orig_BQ_UPD.BIN'), 'rb').read(), appli)
    assert os.path.basename(out_path) == 'BQ_UPD.BIN'
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    open(out_path, 'wb').write(out)
    open(os.path.join(os.path.dirname(out_path), 'Appli_0x60000000.bin'), 'wb').write(appli)
    return out

def thumb_bw(src, dst):
    b = bytearray(thumb_bl(src, dst)); h2 = struct.unpack_from('<H', b, 2)[0]
    struct.pack_into('<H', b, 2, (h2 & ~0x5000) | 0x1000)       # BL (11x1) -> B.W T4 (10x1)
    return bytes(b)
