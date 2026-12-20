"""Extract and rebuild dialogue in SCENARIO/*.SCE (battle event scripts).

Layout (COMBATII.EXE loaders 0x4edxx and 0x53000):
  fixed map header, four unit lists of 0x88-byte records, 12-byte object list,
  12 x u32 section end offsets, event data (buffer limit 0xFA00 bytes).
Each section is a list of events: section-specific header whose last field is a
u16 body size, body = 29 bytes of conditions followed by opcodes that are read
strictly forward, so text may change length once sizes and offsets are updated.
Text opcodes: 02 team unit len16 text\\n\\0   (copied to a 100-byte stack buffer)
              73 time16    len16 text\\n\\0   (narration)

Usage: sce_text.py extract <scenario_dir> catalog.json
       sce_text.py build   <scenario_dir> catalog.json <out_dir>
"""
import glob, os, re, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog as C

HEADER = [8, 8, 10, 7, 7, 8, 8, 11, 7, 5, 5, 5]
BLOB_LIMIT = 0xFA00
MAX_BYTES = {0x02: 100, 0x73: 191}
GOAL, GOAL_SIZE, GOAL_WIDTH = 0xE1, 168, 24   # fixed field; half-width columns of its window
SCATTERED = 15                # leading spaces that mark a deliberate layout
WIDTH, LINES = 32, 3          # dialogue box: half-width columns, rows
NO_START = '，。、！？：；）》」』”’…·～'
NO_END = '（《「『“‘'

u = struct.unpack_from


def blob_start(d):
    p = 0x15 + 4 + 200 + 168 + 2 + 11
    a, b = u('<HH', d, p)
    p += 4 + a * b * 2
    for _ in range(4):
        n, = u('<H', d, p)
        p += 2
        for _ in range(n):
            linked, = u('<I', d, p + 0x77)
            p += 0x110 if linked else 0x88
    n, = u('<H', d, p)
    return p + 2 + 12 * n


def sections(d):
    p = blob_start(d)
    ends, blob = u('<12I', d, p), d[p + 48:]
    if ends[11] != len(blob) or list(ends) != sorted(ends):
        raise ValueError('section table does not match the file')
    prev = 0
    for e in ends:
        yield blob[prev:e]
        prev = e


def events(sec, hl):
    q = 0
    while True:
        h = sec[q:q + hl]
        size, = u('<H', h, hl - 2)
        if size == 0:
            if q + hl != len(sec):
                raise ValueError('event list does not end at the section end')
            yield h, None
            return
        yield h, sec[q + hl:q + hl + size]
        q += hl + size


def texts(body):
    """-> [(op offset, opcode, text bytes without NUL)]"""
    out, k = [], 29
    while k + 5 < len(body):
        if body[k] in MAX_BYTES:
            n, = u('<H', body, k + 3)
            t = body[k + 5:k + 5 + n]
            if 2 <= n <= 400 and len(t) == n and t.find(0) == n - 1 and t[-2] == 10:
                try:
                    t[:-1].decode('johab')
                    out.append((k, body[k], t[:-1]))
                    k += 5 + n
                    continue
                except UnicodeDecodeError:
                    pass
        k += 1
    return out


def wrap(s, width=WIDTH):
    """Break at `width` half-width columns; '\\n' in the text is kept."""
    lines = []
    for para in s.split('\n'):
        cur, w = '', 0
        for ch in para:
            cw = len(C.gb(ch))
            if w + cw > width:
                if ch in NO_START or cur[-1] in NO_END or (cw == 1 and ch != ' ' and cur[-1:].isascii() and cur[-1] != ' '):
                    k = len(cur) - 1
                    while k > 1 and (cur[k] in NO_START or cur[k - 1] in NO_END):
                        k -= 1
                    lines.append(cur[:k])
                    cur = cur[k:]
                else:
                    lines.append(cur)
                    cur = ''
                w = len(C.gb(cur))
            cur += ch
            w += cw
        lines.append(cur)
    return lines


def files(root):
    def key(f):
        name = os.path.basename(f)
        return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', name)]
    return sorted(glob.glob(os.path.join(root, '*.SCE')), key=lambda f: [(isinstance(x, str), x) for x in key(f)])


def goal(d):
    return d[GOAL:GOAL + GOAL_SIZE].split(b'\0')[0].decode('johab')


def put_goal(d, e, errors):
    text = '\n' + e['target'].strip('\n') + '\n'
    raw = C.gb(text)
    if len(raw) >= GOAL_SIZE or any(len(C.gb(x)) > GOAL_WIDTH for x in text.split('\n')) or text.count('\n') > 6:
        errors.append(f"{e['id']}: goal does not fit")
    return d[:GOAL] + raw.ljust(GOAL_SIZE, b'\0')[:GOAL_SIZE] + d[GOAL + GOAL_SIZE:]


def extract(root, cat):
    out = []
    for f in files(root):
        name, n = os.path.basename(f), 0
        d = open(f, 'rb').read()
        if goal(d):
            out.append(C.entry(name[:-4] + ':goal', 'SCENARIO/' + name, 'battle goal', 'other', goal(d)))
        for si, sec in enumerate(sections(d)):
            for _, body in events(sec, HEADER[si]):
                for k, op, raw in texts(body or b''):
                    n += 1
                    src = raw.decode('johab')
                    out.append(C.entry(f'{name[:-4]}:{n:03d}', 'SCENARIO/' + name,
                                       f'speaker {body[k+1]}/{body[k+2]}' if op == 2 else 'narration',
                                       'dialogue' if op == 2 else 'story', src))
    C.save(cat, C.merge(out, cat), 'SCENARIO/*.SCE')
    print(len(out), 'strings')


def centre(t):
    """Centre narration in its 32-column area; scattered shouts keep their layout."""
    lines = t.split('\n')
    if any(x.strip() and len(x) - len(x.lstrip(' ')) >= SCATTERED for x in lines):
        return t
    return '\n'.join(' ' * ((WIDTH - len(C.gb(x.strip(' ')))) // 2) + x.strip(' ') if x.strip() else '' for x in lines)


def encode(e, op, errors):
    t = e['target'] if op == 2 else centre(e['target'])
    if op == 2:
        lines = wrap(t.rstrip('\n'))
        if len(lines) > LINES:
            errors.append(f"{e['id']}: {len(lines)} lines (max {LINES})")
        t = '\n'.join(lines)
    raw = C.gb(t.rstrip('\n') + '\n') + b'\0'
    if len(raw) > MAX_BYTES[op]:
        errors.append(f"{e['id']}: {len(raw)} bytes (max {MAX_BYTES[op]})")
    return raw


def build(root, cat, out):
    by = {e['id']: e for e in C.load(cat)}
    os.makedirs(out, exist_ok=True)
    errors, done, total = [], 0, 0
    for f in files(root):
        d = open(f, 'rb').read()
        name, n, blob, ends = os.path.basename(f), 0, b'', []
        e = by.get(name[:-4] + ':goal')
        if goal(d) != (e['source'] if e else ''):
            raise SystemExit(name + ': battle goal does not match')
        if e:
            total += 1
            if e['disposition'] == 'translated':
                d = put_goal(d, e, errors)
                done += 1
        for si, sec in enumerate(sections(d)):
            for h, body in events(sec, HEADER[si]):
                if body is not None:
                    new, prev = b'', 0
                    for k, op, raw in texts(body):
                        n += 1
                        total += 1
                        e = by[f'{name[:-4]}:{n:03d}']
                        if e['source'] != raw.decode('johab'):
                            raise SystemExit(e['id'] + ': source does not match')
                        if e['disposition'] == 'translated':
                            t = encode(e, op, errors)
                            new += body[prev:k + 3] + struct.pack('<H', len(t)) + t
                            prev = k + 5 + len(raw) + 1
                            done += 1
                    body = new + body[prev:]
                    h = h[:-2] + struct.pack('<H', len(body))
                blob += h + (body or b'')
            ends.append(len(blob))
        if len(blob) > BLOB_LIMIT:
            errors.append(f'{name}: event data too large')
        p = blob_start(d)
        res = d[:p] + struct.pack('<12I', *ends) + blob
        list(map(lambda x: list(events(*x)), zip(sections(res), HEADER)))   # must parse again
        if not any(by[i]['disposition'] == 'translated' for i in by if i.startswith(name[:-4] + ':')) and res != d:
            raise SystemExit(name + ': round trip failed')
        open(os.path.join(out, name), 'wb').write(res)
    if errors:
        raise SystemExit('\n'.join(errors))
    print(f'{done}/{total} texts written')


if __name__ == '__main__':
    {'extract': extract, 'build': build}[sys.argv[1]](*sys.argv[2:])
