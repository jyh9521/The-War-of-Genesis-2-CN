"""Names stored in fixed slots: units (SCE, TWN, BLACKBOX.DEF) and ITEM.DAT.

Unit names are matched as whole NUL-terminated strings, longest first, so only
the known slots change.  Unit slots hold 10 bytes + NUL, centred like the
original; villager slots hold 20 bytes; item slots 15 bytes.

Usage: names.py units names.json <in_file_or_dir...> <out_dir>
       names.py items names.json ITEM.DAT <out_file>
       names.py extract <dos_dir> names.json
"""
import glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog as C

HANGUL = re.compile('[가-힣]')


def clean(raw):
    try:
        t = raw.split(b'\0')[0].decode('johab')
    except UnicodeDecodeError:
        return None
    return t if HANGUL.search(t) else None


def entry(i, res, src, kind):
    return C.entry(i, res, kind, 'other', src)


def extract(dos, cat):
    import sce_text as S
    import struct
    units, towns, items = set(), set(), {}
    stride = 0x88
    for f in S.files(os.path.join(dos, 'SCENARIO')):
        d = open(f, 'rb').read()
        p = 0x15 + 4 + 200 + 168 + 2 + 11
        a, b = S.u('<HH', d, p)
        p += 4 + a * b * 2
        for _ in range(4):
            n, = S.u('<H', d, p)
            p += 2
            for _ in range(n):
                for _ in range(2 if S.u('<I', d, p + 0x77)[0] else 1):
                    t = clean(d[p + 2:p + 13])
                    if t:
                        units.add(t)
                    p += stride
    d = open(os.path.join(dos, 'BLACKBOX.DEF'), 'rb').read()
    for p in range(0x4e28, len(d) - 11, stride):
        t = clean(d[p:p + 11])
        if t:
            units.add(t)
    for f in glob.glob(os.path.join(dos, 'CSTLDATA', '*.TWN')):
        d = open(f, 'rb').read()
        # 0x28-byte villager records: name[20] framed by coordinates, fixed word 0x54/0x08...
        for m in re.finditer(rb'(?:[\x88-\xd3][\x41-\x7e\x81-\xfe]|[ ])+\0{3,}', d):
            s = m.group().rstrip(b'\0')
            for cut in (0, 1):
                t = clean(s[cut:])
                if t and (t.replace(' ', '') in KNOWN):
                    towns.add(t)
                    break
    out = [entry(f'unit:{t}', 'SCE/TWN/BLACKBOX.DEF', t, 'unit') for t in sorted(units)]
    out += [entry(f'town:{t}', 'CSTLDATA/*.TWN', t, 'villager') for t in sorted(towns - units)]
    d = open(os.path.join(dos, 'ITEM.DAT'), 'rb').read()
    for k in range(0, len(d) // 0x42):
        t = clean(d[k * 0x42 + 1:k * 0x42 + 16])
        if t:
            out.append(entry(f'item:{k:03d}', 'ITEM.DAT', t, 'item'))
    return out


def load(cat, kinds):
    return [e for e in C.translated(cat).values() if e['context'] in kinds]


def slot(e):
    """-> (source bytes, target bytes), both NUL padded to the same length"""
    s, t = e['source'].encode('johab'), e['target'].encode('gb2312')
    if e['context'] == 'unit':
        if len(t) > 10:
            raise SystemExit(f"{e['id']}: target longer than 10 bytes")
        t = b' ' * ((10 - len(t)) // 2) + t
    elif len(t) > 19:
        raise SystemExit(f"{e['id']}: target longer than 19 bytes")
    n = max(len(s), len(t)) + 1
    return s.ljust(n, b'\0'), t.ljust(n, b'\0')


def patch_units(cat, inputs, out):
    pairs = sorted((slot(e) + (e['context'],) for e in load(cat, ('unit', 'villager'))), key=lambda p: -len(p[0].rstrip(b'\0')))
    os.makedirs(out, exist_ok=True)
    total = 0
    for f in inputs:
        d = bytearray(open(f, 'rb').read())
        size, done = len(d), set()
        for s, t, kind in pairs:
            key = s.rstrip(b'\0') + b'\0'
            i = -1
            while (i := d.find(key, i + 1)) >= 0:
                # villager slots may hold leftovers after the NUL; unit slots must be clean
                if i in done or (kind == 'unit' and any(d[i + len(key):i + len(s)])):
                    continue
                # a longer name that was already replaced must not be touched again
                d[i:i + len(s)] = t
                done.update(range(i, i + len(s)))
                total += 1
        assert len(d) == size
        open(os.path.join(out, os.path.basename(f)), 'wb').write(d)
    print(total, 'name slots written in', len(inputs), 'files')


def patch_items(cat, src, dst):
    d = bytearray(open(src, 'rb').read())
    n = 0
    for e in load(cat, ('item',)):
        p = int(e['id'][5:]) * 0x42 + 1
        if clean(d[p:p + 15]) != e['source']:
            raise SystemExit(e['id'] + ': source does not match')
        t = e['target'].encode('gb2312')
        if len(t) > 14:
            raise SystemExit(e['id'] + ': target longer than 14 bytes')
        d[p:p + 15] = t.ljust(15, b'\0')
        n += 1
    open(dst, 'wb').write(d)
    print(n, 'item names written')


KNOWN = set()
if __name__ == '__main__':
    cmd, cat, *rest = sys.argv[1:]
    if cmd == 'items':
        patch_items(cat, *rest)
    elif cmd == 'units':
        ins = []
        for x in rest[:-1]:
            ins += sorted(glob.glob(os.path.join(x, '*'))) if os.path.isdir(x) else [x]
        patch_units(cat, ins, rest[-1])
    else:
        dos, cat = cat, rest[0]
        mp = json.load(open(rest[1], encoding='utf-8')) if len(rest) > 1 else {}
        KNOWN = set(mp)
        out = extract(dos, cat)
        for e in out:
            t = mp.get(e['id'] if e['context'] == 'item' else e['source'].replace(' ', ''))
            if t:
                e.update(target=t, disposition='translated')
        C.save(cat, out, 'SCENARIO, CSTLDATA, BLACKBOX.DEF, ITEM.DAT')
        print(len(out), 'names,', sum(not e['target'] for e in out), 'untranslated:', [e['source'] for e in out if not e['target']])
