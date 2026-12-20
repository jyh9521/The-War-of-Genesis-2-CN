"""Minimal ARJ (methods 0-3) extractor for the original DOSINST.ARJ.
Usage: arj_extract.py archive.arj outdir"""
import os, struct, sys, zlib

NC, NP, NT = 510, 17, 19
CBIT, PBIT, TBIT = 9, 5, 5
DICSIZ = 26624

class Bits:
    def __init__(self, data):
        self.d = data + b'\0' * 8
        self.pos = 0
    def peek(self, n):
        p = self.pos
        v = int.from_bytes(self.d[p >> 3:(p >> 3) + 4], 'big')
        return (v >> (32 - (p & 7) - n)) & ((1 << n) - 1)
    def get(self, n):
        if n == 0:
            return 0
        v = self.peek(n); self.pos += n; return v
    def skip(self, n):
        self.pos += n

def make_table(lens):
    maxlen = max(lens) if lens else 0
    if maxlen == 0:
        return None, 0
    table = [None] * (1 << maxlen)
    code = 0
    for L in range(1, maxlen + 1):
        for sym, l in enumerate(lens):
            if l == L:
                span = 1 << (maxlen - L)
                start = code << (maxlen - L)
                for k in range(start, start + span):
                    table[k] = (sym, L)
                code += 1
        code <<= 1
    return table, maxlen

class Table:
    def __init__(self, lens=None, const=None):
        self.const = const
        if const is None:
            self.table, self.maxlen = make_table(lens)
    def decode(self, b):
        if self.const is not None:
            return self.const
        sym, L = self.table[b.peek(self.maxlen)]
        b.skip(L)
        return sym

def read_pt_len(b, nn, nbit, special):
    n = b.get(nbit)
    if n == 0:
        c = b.get(nbit)
        return Table(const=c), [0] * nn
    lens = []
    while len(lens) < n:
        c = b.peek(3)
        if c == 7:
            b.skip(3)
            while b.get(1):
                c += 1
        else:
            b.skip(3)
        lens.append(c)
        if len(lens) == special:
            lens.extend([0] * b.get(2))
    lens += [0] * (nn - len(lens))
    return Table(lens[:nn]), lens

def read_c_len(b, pt):
    n = b.get(CBIT)
    if n == 0:
        return Table(const=b.get(CBIT))
    lens = []
    while len(lens) < n:
        c = pt.decode(b)
        if c <= 2:
            if c == 0: cnt = 1
            elif c == 1: cnt = b.get(4) + 3
            else: cnt = b.get(CBIT) + 20
            lens.extend([0] * cnt)
        else:
            lens.append(c - 2)
    lens += [0] * (NC - len(lens))
    return Table(lens[:NC])

def decode(data, osize):
    b = Bits(data)
    out = bytearray()
    blocksize = 0
    while len(out) < osize:
        if blocksize == 0:
            blocksize = b.get(16)
            pt, _ = read_pt_len(b, NT, TBIT, 3)
            ct = read_c_len(b, pt)
            pp, _ = read_pt_len(b, NP, PBIT, -1)
        blocksize -= 1
        c = ct.decode(b)
        if c < 256:
            out.append(c)
        else:
            ln = c - 253
            j = pp.decode(b)
            if j:
                j -= 1
                j = (1 << j) + b.get(j)
            dist = j + 1
            start = len(out) - dist
            for k in range(ln):
                out.append(out[start + k])
    return bytes(out[:osize])

def decode_fast(data, osize):
    # method 4
    b = Bits(data)
    out = bytearray()
    while len(out) < osize:
        # length
        c = 0; w = 1
        while c < 7 and b.get(1):
            c += 1
        ln = (b.get(c) + (1 << c) - 1) if c else 0
        if ln == 0:
            out.append(b.get(8)); continue
        ln += 2
        c = 0
        while c < 4 and b.get(1):
            c += 1
        dist = b.get(c + 9) + ((1 << (c + 9)) - 512)
        start = len(out) - dist - 1
        for k in range(ln):
            out.append(out[start + k])
    return bytes(out[:osize])

def main(arc, outdir):
    d = open(arc, 'rb').read()
    os.makedirs(outdir, exist_ok=True)
    pos = 0; first = True; bad = 0
    while pos < len(d):
        bsize, = struct.unpack_from('<H', d, pos + 2)
        if bsize == 0:
            break
        h = d[pos + 4:pos + 4 + bsize]
        fhs = h[0]; method = h[5]
        csize, osize, crc = struct.unpack_from('<III', h, 12)
        name = h[fhs:].split(b'\0')[0].decode('latin1')
        p = pos + 4 + bsize + 4
        while True:
            ext, = struct.unpack_from('<H', d, p); p += 2
            if ext == 0: break
            p += ext + 4
        if not first:
            comp = d[p:p + csize]
            if method == 0: data = comp
            elif method in (1, 2, 3): data = decode(comp, osize)
            else: data = decode_fast(comp, osize)
            ok = (zlib.crc32(data) & 0xffffffff) == crc
            if not ok:
                bad += 1
            dst = os.path.join(outdir, name.replace('\\', os.sep))
            os.makedirs(os.path.dirname(dst) or outdir, exist_ok=True)
            with open(dst, 'wb') as f:
                f.write(data)
            print(name, osize, 'OK' if ok else 'CRC_FAIL', flush=True)
            p += csize
        first = False
        pos = p
    print('crc failures:', bad)

if __name__ == '__main__':
    main(*sys.argv[1:3])
