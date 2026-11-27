"""make_dco2x.py - JUNO-60 DCO at 2x oversampling, built from Roland's own 4x DCO program (JU-06A 1.02).

    python3 make_dco2x.py IN.hex OUT.hex [--taps 16]

Edits, as assembler text (repo asm/disasm.py <-> asm/asm.py, exact round trip):
  * instr 18: phase increment scale x2 (0.004988662 -> 0.009977324): sub-sample rate 176.4 -> 88.2 kHz
  * sub-sample blocks 1-2 kept (instr 26-127), blocks 3-4 dropped; ramp-width constants (#0.2, #0.1) x2 so the
    band-limiting ramps keep Roland's width in time
  * block 2's last instruction becomes the filter start (stores its output, first coefficient, first pair)
  * Roland's 32-tap decimation FIR (16 pairs) -> 16-tap symmetric LS fit to Roland's response (8 pairs),
    taps n = 2d + k  (cell = base + 8k + d), same layout convention as Roland's (proven 4d + k ordering)
  * state saves (st r0,[base-5], st r6,[base-7]) and the output tail (instr 246-256) unchanged
"""
import sys, os, re
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asmtext import chunks, assemble, body, load

def fmt(v): return repr(float('%.10g' % v))

def sub_imm(line, old, new):
    pat = re.compile(r'#' + re.escape(old) + r'(@[0-9:]+)?')
    out, n = pat.subn(lambda m: '#' + new + (m.group(1) or ''), line, count=1)
    assert n == 1, (old, line)
    return out

def build(words, taps=16):
    h = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fir2x_L%d.npy' % taps))
    M = taps // 2
    C = chunks(words)
    assert len(C) == 257 and assemble(C) == words
    # base cell = block-1 output store (instr 76: st r7, [base])
    base = int(re.search(r'st r7, \[([0-9a-f]{4})\]', body(C[76])).group(1), 16)
    assert re.search(r'st r7, \[%04x\]' % (base + 8), body(C[127]))
    def edit(ch, f):
        ch = list(ch); ch[-1] = f(ch[-1]); return ch
    new = []
    for i in range(0, 26):
        new.append(edit(C[i], lambda l: sub_imm(l, '0.004988662', '0.009977324')) if i == 18 else C[i])
    for blk in (26, 77):
        for j in range(51):
            i = blk + j
            if blk == 77 and j == 50: break                # replaced by the filter start
            ch = C[i]
            if j == 6:  ch = edit(ch, lambda l: sub_imm(l, '0.2', '0.4'))
            if j == 26: ch = edit(ch, lambda l: sub_imm(l, '0.1', '0.2'))
            if j == 40: ch = edit(ch, lambda l: sub_imm(l, '0.1', '0.2'))
            new.append(ch)
    cell = lambda n: base + 8 * (n % 2) + n // 2
    pairs = [(h[n], cell(n), cell(taps - 1 - n)) for n in range(M)]
    def loads(line, a, b):
        return re.sub(r'ld r1, \[[0-9a-f]{4}\](@\d+) \| ld r2, \[[0-9a-f]{4}\](@\d+)',
                      lambda m: 'ld r1, [%04x]%s | ld r2, [%04x]%s' % (a, m.group(1), b, m.group(2)), line)
    def coef(line, v):
        return re.sub(r'mov r7, #[-0-9.e]+', 'mov r7, #' + fmt(v), line, count=1)
    # filter start (template: instr 229), storing block 2's output at base+8
    t = C[229]; t = edit(t, lambda l: re.sub(r'st r7, \[[0-9a-f]{4}\]', 'st r7, [%04x]' % (base + 8), l))
    t = edit(t, lambda l: loads(coef(l, pairs[0][0]), pairs[0][1], pairs[0][2])); new.append(t)
    # first MAC + state saves (template 230)
    t = edit(C[230], lambda l: loads(coef(l, pairs[1][0]), pairs[1][1], pairs[1][2])); new.append(t)
    for j in range(2, M):
        t = edit(C[231], lambda l, j=j: loads(coef(l, pairs[j][0]), pairs[j][1], pairs[j][2])); new.append(t)
    new.append(C[245])                                     # last MAC + tail loads
    new += C[246:257]
    out = assemble(new)
    return out, len(new), base

if __name__ == '__main__':
    a = sys.argv[1:]; taps = 16
    if '--taps' in a: taps = int(a[a.index('--taps') + 1])
    w = load(a[0]); out, n, base = build(w, taps)
    open(a[1], 'w').write(' '.join('%04x' % x for x in out) + '\n')
    print('%s: %d instructions (Roland %d), %d words, base cell %04x' % (a[1], n, 257, len(out), base))
