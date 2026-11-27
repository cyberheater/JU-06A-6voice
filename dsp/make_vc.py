"""Voice C (5th/6th voice) = voice B + DCO B relocated, as one program for the free JUNO-60 helper slot.
Relocation is done word by word at the positions where Roland's voice A and voice B copies differ
(= the per-voice operands); everything else (shared inputs, constants, code) is kept bit-exact."""
import sys
from scan import L, used_cells, CORES
# bank-0 cells of voice B / DCO B moved block by block into free cells BELOW 0x400 (Roland never uses more)
BLOCKS = {'c0': [(0x126, 0x199, 0x2EE), (0x2B6, 0x2ED, 0x362)],
          'c1': [(0x1C6, 0x239, 0x2C6), (0x356, 0x38D, 0x38E)]}
def map0(core, y):
    for a, b, to in BLOCKS[core]:
        if a <= y <= b: return y - a + to
    raise ValueError('bank-0 cell %03x outside the per-voice blocks' % y)
MAP = {
 'c0': dict(core='c0', slot=0x6700, A=-0x20, C=+0x48, B1={0x2030: 0x2024, 0x2031: 0x2025}, dco=(0xC0B9, 0xC0BA), a1={}),
 'c1': dict(core='c1', slot=0x6000, A=+0x20, C=+0x4F, B1={0x202A: 0x2020, 0x202B: 0x2021}, dco=(0xC0B2, 0xC0B3), a1={0xA10C: 0xA10A, 0xA107: 0xA106}),
}
def reloc(a, b, m):
    A, Bw = L(a), L(b); out = list(Bw); log = []
    for i, (x, y) in enumerate(zip(A, Bw)):
        if x == y: continue
        if y < 0x800: z = map0(m['core'], y)
        elif y in m['B1']: z = m['B1'][y]
        elif 0xA000 <= y < 0xA100: z = y + m['A']
        elif y in m['a1']: z = m['a1'][y]
        elif y == m['dco'][0]: z = m['dco'][1]
        elif 0xC000 <= y < 0xC100: z = y + m['C']
        else: raise ValueError('unclassified diff at %d: %04x %04x' % (i, x, y))
        out[i] = z; log.append((i, y, z))
    return out, log
def build(core):
    progs, vA, vB, dA, dB = CORES[core]; m = MAP[core]
    v, lv = reloc(vA, vB, m); d, ld = reloc(dA, dB, m)
    assert v[-5:] == [0x0a02, 0xff70, 0x0b02, 0x00f8, 0x0001] or v[-4:] == [0x0a02, 0xff70, 0x0b02, 0x00f8], [hex(x) for x in v[-5:]]
    # ONE program: the voice without its end marker (0a02 ff70) and return, then the DCO without its start
    # marker (0a02 ff71). Every Roland program has exactly one of each (a second ff70 ends the program early).
    k = max(i for i in range(len(v) - 1) if v[i:i + 2] == [0x0a02, 0xff70])
    assert d[:2] == [0x0a02, 0xff71]
    w = v[:k] + d[2:]
    assert w.count(0xff70) == 1 and w.count(0xff71) == 1
    if len(w) % 2: w.append(0x0001)
    # checks: every new address is unused by Roland's programs on this core, no overlap voice/dco
    used = used_cells(progs)
    new = set(z for i, y, z in lv + ld)
    bad = sorted(z for z in new if z in used)
    assert not bad, ['%04x' % z for z in bad[:10]]
    assert m['slot'] + 2 * len(w) <= 0x7FF2
    assert all(z < 0x400 for z in new if z < 0x800) and all(z <= 0x203F for z in new if 0x2000 <= z < 0x3000)
    return w, lv, ld
if __name__ == '__main__':
    for core in ('c0', 'c1'):
        w, lv, ld = build(core)
        open('%s_vc.hex' % core, 'w').write(' '.join('%04x' % x for x in w) + '\n')
        b0 = [z for i, y, z in lv + ld if z < 0x800]
        print('%s voice C: %d words (%d bytes) at %04x..%04x; bank0 %03x-%03x; %d+%d operands moved; out cell %s' % (
            core, len(w), 2 * len(w), MAP[core]['slot'], MAP[core]['slot'] + 2 * len(w), min(b0), max(b0), len(lv), len(ld),
            [('%04x->%04x' % (y, z)) for i, y, z in lv if i > len(L(CORES[core][2])) - 12]))
