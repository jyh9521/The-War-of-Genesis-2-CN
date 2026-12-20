import struct, sys
d = open(sys.argv[1], 'rb').read()
pos = 0
first = True
while pos < len(d):
    assert d[pos:pos+2] == b'\x60\xea', hex(pos)
    bsize, = struct.unpack_from('<H', d, pos+2)
    if bsize == 0:
        break
    h = d[pos+4:pos+4+bsize]
    fhs = h[0]; method = h[5]; ftype = h[6]
    csize, osize, crc = struct.unpack_from('<III', h, 12)
    name = h[fhs:].split(b'\0')[0].decode('cp949', 'replace')
    p = pos + 4 + bsize + 4
    while True:
        ext, = struct.unpack_from('<H', d, p); p += 2
        if ext == 0: break
        p += ext + 4
    if not first:
        print(name, method, ftype, csize, osize, f'{crc:08x}', p)
        p += csize
    first = False
    pos = p
