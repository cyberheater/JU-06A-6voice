#!/usr/bin/env python3
# Unpack a Roland Boutique (PX-11 platform) BQ_UPD.BIN.  Usage: python3 bq_lzss.py BQ_UPD.BIN
# Section header (0x40 bytes at 0x10000 / 0x40000 / 0x80000):
#   0x00 name[16]  0x10 build date[16]  0x20 version[8]
#   0x28 load addr  0x2C header size (0x40)  0x30 stored size
#   0x34 checksum = 32-bit byte-sum of the stored data
#   0x38 load addr  0x3C unpacked size  (stored == unpacked -> not compressed)
# LZSS: 4 KB window, zero-filled, write pos 0xFEE, flag byte LSB-first (1 = literal),
#       match = 12-bit position + 4-bit (length - 3).
import struct, sys
def lzss(src, outlen, N=4096, F=18):
    buf = bytearray(N); r = N - F; out = bytearray(); i = 0; flags = 0
    while len(out) < outlen and i < len(src):
        flags >>= 1
        if not flags & 0x100:
            flags = src[i] | 0xff00; i += 1
        if flags & 1:
            c = src[i]; i += 1; out.append(c); buf[r] = c; r = (r + 1) & (N - 1)
        else:
            a, b = src[i], src[i + 1]; i += 2
            p = a | ((b & 0xf0) << 4)
            for k in range((b & 0x0f) + 3):
                c = buf[(p + k) & (N - 1)]; out.append(c); buf[r] = c; r = (r + 1) & (N - 1)
    return bytes(out[:outlen])
if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    for off in (0x10000, 0x40000, 0x80000):
        h = d[off:off + 0x40]
        load, hsz, csz, ck, _, usz = struct.unpack('<6I', h[0x28:0x40])
        c = d[off + hsz:off + hsz + csz]
        assert sum(c) & 0xffffffff == ck, 'checksum mismatch'
        o = c if csz == usz else lzss(c, usz)
        n = h[6:16].decode().strip().replace('-', '_')
        open('%s_%08x.bin' % (n, load), 'wb').write(o); print(n, hex(load), len(o))
