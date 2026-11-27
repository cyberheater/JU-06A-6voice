# Okumura-style LZSS encoder (N=4096, F=18, THRESHOLD=2), zero-filled window, r starts at N-F,
# binary-tree match search. Matches the Roland Boutique BQ_UPD.BIN section compression.
N, F, TH = 4096, 18, 2
NIL = N
def encode(data):
    text = bytearray(N + F - 1)
    lson = [NIL] * (N + 1); rson = [NIL] * (N + 257); dad = [NIL] * (N + 1)
    mp = [0, 0]  # match_position, match_length
    def insert(r):
        cmp = 1; p = N + 1 + text[r]
        rson[r] = lson[r] = NIL; mp[1] = 0
        while True:
            if cmp >= 0:
                if rson[p] != NIL: p = rson[p]
                else: rson[p] = r; dad[r] = p; return
            else:
                if lson[p] != NIL: p = lson[p]
                else: lson[p] = r; dad[r] = p; return
            i = 1
            while i < F:
                cmp = text[r + i] - text[p + i]
                if cmp != 0: break
                i += 1
            if i > mp[1]:
                mp[0] = p; mp[1] = i
                if i >= F: break
        dad[r] = dad[p]; lson[r] = lson[p]; rson[r] = rson[p]
        dad[lson[p]] = r; dad[rson[p]] = r
        if rson[dad[p]] == p: rson[dad[p]] = r
        else: lson[dad[p]] = r
        dad[p] = NIL
    def delete(p):
        if dad[p] == NIL: return
        if rson[p] == NIL: q = lson[p]
        elif lson[p] == NIL: q = rson[p]
        else:
            q = lson[p]
            if rson[q] != NIL:
                while rson[q] != NIL: q = rson[q]
                rson[dad[q]] = lson[q]; dad[lson[q]] = dad[q]
                lson[q] = lson[p]; dad[lson[p]] = q
            rson[q] = rson[p]; dad[rson[p]] = q
        dad[q] = dad[p]
        if rson[dad[p]] == p: rson[dad[p]] = q
        else: lson[dad[p]] = q
        dad[p] = NIL
    out = bytearray(); code = bytearray([0]); mask = 1
    pos = 0; n = len(data); s = 0; r = N - F
    ln = 0
    while ln < F and pos < n:
        text[r + ln] = data[pos]; pos += 1; ln += 1
    if ln == 0: return bytes(out)
    for i in range(1, F + 1): insert(r - i)
    insert(r)
    while True:
        if mp[1] > ln: mp[1] = ln
        if mp[1] <= TH:
            mp[1] = 1; code[0] |= mask; code.append(text[r])
        else:
            code.append(mp[0] & 0xFF); code.append(((mp[0] >> 4) & 0xF0) | (mp[1] - (TH + 1)))
        mask = (mask << 1) & 0xFF
        if mask == 0:
            out += code; code = bytearray([0]); mask = 1
        last = mp[1]; i = 0
        while i < last and pos < n:
            c = data[pos]; pos += 1
            delete(s); text[s] = c
            if s < F - 1: text[s + N] = c
            s = (s + 1) & (N - 1); r = (r + 1) & (N - 1); insert(r); i += 1
        while i < last:
            i += 1
            delete(s); s = (s + 1) & (N - 1); r = (r + 1) & (N - 1)
            ln -= 1
            if ln: insert(r)
        if ln <= 0: break
    if len(code) > 1: out += code
    return bytes(out)
