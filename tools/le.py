"""Minimal reader for DOS/4GW LE executables (Watcom) of this game.
Loads objects at their preferred base and applies internal fixups, keeping
a list of fixup sites so code/data references can be searched."""
import struct, sys

class LE:
    def __init__(self, path):
        self.path = path
        d = self.data = open(path, 'rb').read()
        h = self.h = struct.unpack_from('<I', d, 0x3c)[0]
        assert d[h:h + 2] == b'LE', 'not LE'
        u = lambda o: struct.unpack_from('<I', d, h + o)[0]
        self.page_size = u(0x28); self.last_page = u(0x2c)
        self.npages = u(0x14)
        self.eip_obj, self.eip = u(0x18), u(0x1c)
        objtab, nobj = u(0x40), u(0x44)
        self.pagemap_off = h + u(0x48)
        self.fixpage = h + u(0x68); self.fixrec = h + u(0x6c)
        self.datapages = u(0x80)
        self.objs = []
        for i in range(nobj):
            vsize, base, flags, pidx, pcnt, _ = struct.unpack_from('<6I', d, h + objtab + i * 24)
            self.objs.append(dict(vsize=vsize, base=base, flags=flags, pidx=pidx, pcnt=pcnt))
        self.mem = {}
        self.records = []
        self.fixups = []  # (site_va, target_va, srctype, obj_index_of_target, target_off)
        for oi, o in enumerate(self.objs):
            buf = bytearray(o['vsize'] + self.page_size)
            for k in range(o['pcnt']):
                pn = o['pidx'] + k  # 1-based logical page
                e = d[self.pagemap_off + (pn - 1) * 4:self.pagemap_off + pn * 4]
                phys = (e[0] << 16 | e[1] << 8 | e[2])
                foff = self.datapages + (phys - 1) * self.page_size
                size = self.last_page if phys == self.npages else self.page_size
                buf[k * self.page_size:k * self.page_size + size] = d[foff:foff + size]
            o['file_pages'] = [(o['pidx'] + k) for k in range(o['pcnt'])]
            self.mem[oi] = buf
        for oi, o in enumerate(self.objs):
            for k in range(o['pcnt']):
                pn = o['pidx'] + k
                a, b = struct.unpack_from('<II', d, self.fixpage + (pn - 1) * 4)
                p = self.fixrec + a; end = self.fixrec + b
                while p < end:
                    src, flg = d[p], d[p + 1]; p += 2
                    if src & 0x20:
                        cnt = d[p]; p += 1; offs = None
                    else:
                        so, = struct.unpack_from('<h', d, p); p += 2; offs = [so]
                    tt = flg & 3
                    assert tt == 0, 'non-internal fixup'
                    if flg & 0x40: tobj, = struct.unpack_from('<H', d, p); p += 2
                    else: tobj = d[p]; p += 1
                    toff = 0; toff_pos = None; is32 = False
                    if (src & 0xf) != 2:
                        toff_pos = p
                        if flg & 0x10: toff, = struct.unpack_from('<I', d, p); p += 4; is32 = True
                        else: toff, = struct.unpack_from('<H', d, p); p += 2
                    if offs is None:
                        offs = list(struct.unpack_from('<%dh' % cnt, d, p)); p += 2 * cnt
                    self.records.append(dict(toff_pos=toff_pos, is32=is32, tobj=tobj - 1, toff=toff,
                        sites=[o['base'] + k * self.page_size + so for so in offs], src=src & 0xf))
                    for so in offs:
                        site = o['base'] + k * self.page_size + so
                        tgt = self.objs[tobj - 1]['base'] + toff
                        self.fixups.append((site, tgt, src & 0xf, tobj - 1, toff))
                        if (src & 0xf) == 7:
                            loc = k * self.page_size + so
                            if 0 <= loc <= len(self.mem[oi]) - 4:
                                struct.pack_into('<I', self.mem[oi], loc, tgt)
        self.file_off_cache = None

    def obj_of(self, va):
        for i, o in enumerate(self.objs):
            if o['base'] <= va < o['base'] + o['vsize']:
                return i
        return None

    def read(self, va, n):
        i = self.obj_of(va)
        o = self.objs[i]
        return bytes(self.mem[i][va - o['base']:va - o['base'] + n])

    def va_to_file(self, va):
        i = self.obj_of(va); o = self.objs[i]
        rel = va - o['base']; k = rel // self.page_size
        pn = o['pidx'] + k
        e = self.data[self.pagemap_off + (pn - 1) * 4:self.pagemap_off + pn * 4]
        phys = (e[0] << 16 | e[1] << 8 | e[2])
        return self.datapages + (phys - 1) * self.page_size + rel % self.page_size

    def file_to_va(self, off):
        for i, o in enumerate(self.objs):
            for k in range(o['pcnt']):
                pn = o['pidx'] + k
                e = self.data[self.pagemap_off + (pn - 1) * 4:self.pagemap_off + pn * 4]
                phys = (e[0] << 16 | e[1] << 8 | e[2])
                fo = self.datapages + (phys - 1) * self.page_size
                if fo <= off < fo + self.page_size:
                    return o['base'] + k * self.page_size + off - fo
        return None

    def refs_to(self, va):
        return [f for f in self.fixups if f[1] == va]

if __name__ == '__main__':
    le = LE(sys.argv[1])
    for i, o in enumerate(le.objs):
        print(i, hex(o['base']), hex(o['vsize']), hex(o['flags']), o['pidx'], o['pcnt'])
    print('eip', le.eip_obj, hex(le.eip), 'fixups', len(le.fixups))
