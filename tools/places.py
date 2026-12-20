"""World map place names in CHAPDATA/*.CHP.

A chapter file holds 20 maps from 0x40 in steps of 0x14FE bytes.  Each map
starts with 30 location records of 66 bytes: two label lines of 10 bytes, then
flags, coordinates and the scene number.  The label is drawn by patch_ui.py
with 12 pixel glyphs, so the translation uses the first line (at most five
characters) and clears the second one.

Usage: places.py extract <original_dir> <catalog.json>
       places.py build <original_dir> <catalog.json> <out_dir>
"""
import os, sys
import catalog as C

MAPS, MAP0, MAP_SIZE, RECORDS, RECORD = 20, 0x40, 0x14fe, 30, 66
LINE = 10


def chapters(root):
    d = os.path.join(root, 'CHAPDATA')
    return [(n, open(os.path.join(d, n), 'rb').read()) for n in sorted(os.listdir(d)) if n.upper().endswith('.CHP')]


def labels(data):
    for m in range(MAPS):
        for k in range(RECORDS):
            at = MAP0 + m * MAP_SIZE + k * RECORD
            lines = [data[at + i:at + i + LINE].split(b'\0')[0] for i in (0, LINE)]
            if lines[0] and not lines[0].startswith(b'?'):
                yield at, b'\n'.join(lines).decode('ascii')


def entry_id(source):
    return 'CHP:' + ' '.join(source.split()).lower()


def extract(root, path):
    old = {e['source']: e for e in C.load(path)} if os.path.exists(path) else {}
    found = {}
    for name, data in chapters(root):
        for _, s in labels(data):
            found.setdefault(s, []).append(name[:-4])
    out, ids = [], {}
    for s in sorted(found, key=lambda s: (entry_id(s), s)):
        ident = entry_id(s)
        ids[ident] = ids.get(ident, 0) + 1
        if ids[ident] > 1:
            ident += f'#{ids[ident]}'
        e = old.get(s) or C.entry(ident, 'CHAPDATA/*.CHP', '', 'other', s)
        e['context'] = 'chapters ' + ' '.join(sorted(set(found[s]), key=int)) + '; two lines of 10 bytes'
        out.append(e)
    C.save(path, out, 'CHAPDATA/*.CHP')
    print(len(out), 'place names')


def build(root, path, out):
    text = {e['source']: C.gb(e['target']) for e in C.translated(path).values()}
    n = 0
    os.makedirs(os.path.join(out, 'CHAPDATA'), exist_ok=True)
    for name, data in chapters(root):
        buf = bytearray(data)
        for at, s in labels(data):
            b = text.get(s)
            if b is None:
                continue
            if len(b) > LINE:
                raise SystemExit(f'{s!r}: translation longer than {LINE} bytes')
            buf[at:at + 2 * LINE] = b.ljust(2 * LINE, b'\0')
            n += 1
        open(os.path.join(out, 'CHAPDATA', name), 'wb').write(buf)
    print(n, 'place labels written')


if __name__ == '__main__':
    {'extract': extract, 'build': build}[sys.argv[1]](*sys.argv[2:])
