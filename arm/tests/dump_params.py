"""dump_params.py APPLI.bin OUT.txt - the parameter table of the JU-06A 1.02 Appli (names at 0x60056150, ranges at
0x600514F0), one line per id, as used by the tests. Output is derived from your firmware: do not publish it."""
import struct, sys
img = open(sys.argv[1], 'rb').read(); B = 0x60000000
u = lambda a: struct.unpack_from('<I', img, a - B)[0]
def cs(a):
    o = a - B; e = img.find(b'\0', o); return img[o:e].decode('latin1')
with open(sys.argv[2], 'w') as f:
    for i in range(0x48a):
        d = struct.unpack_from('<iiBBBBBBBB', img, 0x600514f0 + 16 * i - B)
        f.write('%03x %-32s min %d max %d  %s\n' % (i, cs(u(0x60056150 + 4 * i)), d[0], d[1], ' '.join('%02x' % x for x in d[2:])))
