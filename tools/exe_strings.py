"""In-place adapter for Korean strings stored in the data object of the LE
executables.  A string is a NUL-delimited run that decodes as Johab and holds
at least one Hangul syllable.  Strings that directly follow a constant have no NUL
in front; they are found through the references to them.  Targets are written as GB2312 in the same slot,
padded with NUL; a target longer than the original slot is an error.
English strings and fixed-width table cells are catalogued by hand: the catalog
records the address and the slot size, and the original bytes are verified.

  extract <exe_dir> catalog.json
  build   <exe_dir> catalog.json <out_dir>   (out_dir may already hold patched EXEs)
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
import catalog as C
from le import LE

EXES = ['CHP.EXE', 'PACK.EXE', 'COMBATII.EXE', 'TTL.EXE', 'SNDSETUP.EXE']
TEXT = rb'(?:[\x84-\xd3][\x41-\x7e\x81-\xfe]|[\x20-\x7e\x0a\x0d])+(?=\x00)'
PAT, REF = re.compile(rb'(?<=\x00)' + TEXT), re.compile(TEXT)


def slot_size(e):
    return int(re.match(r'slot (\d+) bytes', e['context'])[1])


def scan(path):
    le = LE(path)
    o = le.objs[1]
    # raw file bytes of the data object (strings never carry fixups)
    out = []
    mem = bytes(le.mem[1][:o['vsize']])
    found = list(PAT.finditer(mem))
    covered = {i for m in found for i in range(*m.span())}
    for t in sorted({f[1] - o['base'] for f in le.fixups}):
        m = REF.match(mem, t) if 0 <= t < len(mem) and t not in covered else None
        if m and len(re.findall('[가-힣]', m.group().decode('johab', 'ignore'))) >= 2:
            found.append(m)
    for m in sorted(found, key=lambda m: m.start()):
        s = m.group()
        try:
            t = s.decode('johab')
        except UnicodeDecodeError:
            continue
        if not any('가' <= c <= '힣' for c in t):
            continue
        va = o['base'] + m.start()
        out.append((va, len(s), t))
    return le, out


def extract(exe_dir, cat_path):
    entries = []
    for name in EXES:
        for va, n, t in scan(os.path.join(exe_dir, name))[1]:
            entries.append(C.entry(f'{name}:{va:06x}', f'{name}@{va:#x}', f'slot {n} bytes', 'other', t))
    seen = {e['id'] for e in entries}
    entries = C.merge(entries, cat_path) + [e for e in C.load(cat_path) if e['id'] not in seen]
    C.save(cat_path, entries, 'DOSINST.ARJ/*.EXE')
    print(f'{len(entries)} strings -> {cat_path}')


def build(exe_dir, cat_path, out_dir):
    by_exe = {}
    for e in C.translated(cat_path).values():
        by_exe.setdefault(e['id'].split(':')[0], []).append(e)
    for name in EXES:
        src = os.path.join(out_dir, name)
        if not os.path.exists(src):
            src = os.path.join(exe_dir, name)
        le = LE(src)
        buf = bytearray(le.data)
        orig = LE(os.path.join(exe_dir, name))
        cnt = 0
        # relocated strings last: some of them use the end of another slot
        for e in sorted(by_exe.get(name, []), key=lambda e: 'relocated to' in e['context']):
            va = int(e['id'].split(':')[1], 16)
            n, want = slot_size(e), e['source'].encode('johab')
            raw = orig.read(va, n + 1)
            if len(want) > n or raw != want.ljust(n + 1, b'\0'):
                raise SystemExit(f"{e['id']}: source changed")
            moved = re.search(r'relocated to (0x[0-9a-f]+), slot (\d+) bytes', e['context'])
            slot = va - 1, va + n
            if moved:     # the layout patch points the code at the new address
                va, n = int(moved[1], 16), int(moved[2])
            try:
                b = C.gb(e['target'])
            except UnicodeEncodeError as ex:
                raise SystemExit(f"{e['id']}: not GB2312: {e['target'][ex.start:ex.end]!r}")
            if len(b) > n:
                raise SystemExit(f"{e['id']}: {len(b)} bytes > slot {n}: {e['target']}")
            off = le.va_to_file(va)
            assert le.va_to_file(va + n - 1) == off + n - 1
            if moved and va not in range(*slot):
                assert not any(buf[off - 1:off + n + 1]), e['id']
            buf[off:off + n] = b + b'\0' * (n - len(b))
            cnt += 1
        os.makedirs(out_dir, exist_ok=True)
        open(os.path.join(out_dir, name), 'wb').write(buf)
        print(f'{name}: {cnt} strings written')


if __name__ == '__main__':
    if sys.argv[1] == 'extract':
        extract(sys.argv[2], sys.argv[3])
    else:
        build(sys.argv[2], sys.argv[3], sys.argv[4])
