"""core-0 post program (0x1400, JUNO-60): add voice 5 (bank-0 cell 0361, same core) to the core-0 voice sum and
voice 6 (A10A, from core 1) to the core-1 voice sum. 4 instructions added, everything else unchanged."""
from asmtext import chunks, assemble, body
from scan import L, used_cells, CORES
C = chunks(L('c0_1400'))
assert assemble(C) == L('c0_1400')
b = [body(c).strip() for c in C]
i6 = b.index('ld r0, [00d1]@0 | ld r1, [0199]@1'); i8 = i6 + 2
assert b[i8].startswith('addxy r6, r0, r1 | addxy r7, r2, r3')
SCR = 0x03F0
assert SCR not in used_cells(CORES['c0'][0])
def ins(text): return [text]
new = C[:i6] + [ins('ld r0, [a10a]@0'), ins('st r0, [%04x]@0' % SCR)] + C[i6:i8 + 1] + \
      [ins('ld r0, [0361]@0 | ld r1, [%04x]@1' % SCR), ins('addxy r6, r6, r0 | addxy r7, r7, r1')] + C[i8 + 1:]
w = assemble(new)
open('c0_1400_6v.hex', 'w').write(' '.join('%04x' % x for x in w) + '\n')
# round trip of the new program
C2 = chunks(w); print('post: %d -> %d instructions, %d words' % (len(C), len(C2), len(w)))
for c in C2[i6 - 1:i8 + 6]: print('   ', body(c).strip())
