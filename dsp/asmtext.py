import sys, os, re
sys.path.insert(0, os.path.join(os.environ.get('PLUGOUT', os.path.expanduser('~/roland-plugout-reveng')), 'asm'))
import isa, disasm, asm
T = isa.Table.load()
def chunks(words):
    """disassemble -> list of instruction chunks (each a list of lines incl. its directives)"""
    text, rep = disasm.program(words, T)
    assert rep['raw'] == 0 and not rep['verbatim']
    out, cur = [], []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s.startswith(';'): continue
        cur.append(ln)
        if not s.startswith('.'): out.append(cur); cur = []
    return out
def assemble(chs):
    r = asm.assemble('\n'.join(l for c in chs for l in c), T, allow_inferred=True)
    assert not r.errors, r.errors[:5]
    return r.words
def body(ch): return ch[-1].split(';')[0].rstrip()
def load(path): return [int(x, 16) for x in open(path).read().split()]
