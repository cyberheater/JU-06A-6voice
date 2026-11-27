#!/usr/bin/env python3
"""bq_build.py - rebuild a Roland Boutique (PX-11) BQ_UPD.BIN with a replacement Appli image.

    python3 bq_build.py ORIGINAL_BQ_UPD.BIN APPLI_0x60000000.bin OUT_BQ_UPD.BIN

Safety rules enforced (see NOTES.md, recovery path):
  * bytes 0x000000-0x03FFFF (loader + Updater) copied unchanged from the original
  * SUB-CPU section unchanged; 16-byte tail unchanged (Updater writes flash 0x040000-0x2FFFFF only)
  * only the PX-11:Appli section (0x080000) is replaced: LZSS-compressed, header stored size + byte-sum updated
  * output name must be BQ_UPD.BIN (never BQ_ROM.BIN / PX11_ROM.BIN, which can rewrite the loader)
The new Appli is decoded again and compared with the input before the file is written.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lzss_enc import encode
from bq_lzss import lzss as decode

APPLI_OFF, SAFE_END, TAIL = 0x80000, 0x40000, 16

def build(orig, appli):
    assert orig[:9] == b'ESC91.000', 'not an ESC91 image'
    assert len(orig) == 0x400010, 'unexpected size'
    tail = orig[-TAIL:]
    first, last, sect, length = struct.unpack('<4I', tail)
    assert (first, sect, length) == (0x40, 0x1000, 0x400000), 'unexpected tail'
    lim = (last + 1) * sect
    h = bytearray(orig[APPLI_OFF:APPLI_OFF + 0x40])
    assert h[:16] == b'PX-11:Appli     ', 'no Appli section at 0x80000'
    load, hsz, csz, ck, load2, usz = struct.unpack('<6I', h[0x28:0x40])
    comp = encode(appli)
    assert decode(comp, len(appli)) == appli, 'round-trip decode mismatch'
    end = APPLI_OFF + hsz + len(comp)
    assert end <= lim, 'Appli too large for the update range'
    struct.pack_into('<I', h, 0x30, len(comp))
    struct.pack_into('<I', h, 0x34, sum(comp) & 0xFFFFFFFF)
    struct.pack_into('<I', h, 0x3C, len(appli))
    out = bytearray(orig[:APPLI_OFF]) + h + comp
    out += b'\xff' * (0x400000 - len(out))
    out += tail
    # rules
    assert out[:SAFE_END] == orig[:SAFE_END], 'loader/Updater changed'
    assert out[0x40000:APPLI_OFF] == orig[0x40000:APPLI_OFF], 'SUB-CPU changed'
    assert out[-TAIL:] == tail and len(out) == len(orig)
    return bytes(out)

if __name__ == '__main__':
    o, a, dst = sys.argv[1:4]
    assert os.path.basename(dst).upper() == 'BQ_UPD.BIN', 'output must be named BQ_UPD.BIN'
    out = build(open(o, 'rb').read(), open(a, 'rb').read())
    open(dst, 'wb').write(out)
    print('wrote', dst, len(out), 'bytes;', 'IDENTICAL to original' if out == open(o, 'rb').read() else 'differs from original')
