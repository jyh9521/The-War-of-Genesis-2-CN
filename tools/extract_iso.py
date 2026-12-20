"""Extract the MODE1/2352 data track of the original disc image into a plain
ISO9660 image and unpack its file tree. Original inputs are only read."""
import os, struct, sys

def bin_to_iso(bin_path, iso_path, sectors):
    with open(bin_path, 'rb') as f, open(iso_path, 'wb') as o:
        for _ in range(sectors):
            raw = f.read(2352)
            if len(raw) < 2352:
                break
            o.write(raw[16:16 + 2048])

def walk(iso, lba, size, path, out):
    iso.seek(lba * 2048)
    data = iso.read(size)
    pos = 0
    while pos < len(data):
        n = data[pos]
        if n == 0:
            pos = (pos // 2048 + 1) * 2048
            continue
        rec = data[pos:pos + n]
        elba, = struct.unpack_from('<I', rec, 2)
        esize, = struct.unpack_from('<I', rec, 10)
        flags = rec[25]
        nl = rec[32]
        name = rec[33:33 + nl]
        pos += n
        if name in (b'\x00', b'\x01'):
            continue
        name = name.decode('latin1').split(';')[0]
        p = os.path.join(path, name)
        if flags & 2:
            os.makedirs(os.path.join(out, p), exist_ok=True)
            walk(iso, elba, esize, p, out)
        else:
            iso.seek(elba * 2048)
            with open(os.path.join(out, p), 'wb') as w:
                w.write(iso.read(esize))
            print(f'{p}\t{esize}\tlba={elba}')

if __name__ == '__main__':
    bin_path, iso_path, out = sys.argv[1:4]
    sectors = (16 * 60 + 4) * 75 + 16  # track 02 starts at 16:04:16
    bin_to_iso(bin_path, iso_path, sectors)
    with open(iso_path, 'rb') as iso:
        iso.seek(16 * 2048)
        pvd = iso.read(2048)
        root = pvd[156:156 + 34]
        lba, = struct.unpack_from('<I', root, 2)
        size, = struct.unpack_from('<I', root, 10)
        os.makedirs(out, exist_ok=True)
        walk(iso, lba, size, '', out)
