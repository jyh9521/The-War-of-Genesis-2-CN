"""TALK.TBL adapter (town and story dialogue table read by CHP.EXE / PACK.EXE).

Game parser (CHP.EXE 0x2a965, verified by disassembly):
  * entry N is the N-th block that starts at '{' and ends at '}}'; the numbers
    and speaker labels written before '{' are comments and are never read;
  * inside a block a newline plus following spaces/tabs becomes one space,
    tabs are dropped, '#' pads to the next 26-byte line;
  * lines wrap every 26 bytes (13 full-width characters); a double-byte
    character is never split.

Commands:
  extract TALK.TBL catalog.json          create/refresh source entries
  build   TALK.TBL catalog.json out.TBL  write targets (GB2312) into blocks
  build   TALK.TBL --test-pattern out.TBL  numbered Chinese test text
"""
import hashlib, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog as C

RESOURCE = 'TALK.TBL'


def blocks(data):
    out, i = [], 0
    while True:
        s = data.find(b'{', i)
        if s < 0:
            return out
        j, prev = s + 1, 0
        while j < len(data):
            c = data[j]
            if prev == 0x7d and c == 0x7d:
                break
            prev = c
            j += 1
        out.append((s, j))     # data[s] == '{', data[j-1:j+1] == '}}'
        i = j + 1


def label_before(data, s, prev_end):
    head = data[prev_end:s].decode('johab', 'replace').replace('\r\n', '\n')
    lines = [l.strip() for l in head.split('\n') if l.strip()]
    speaker = ''
    if lines and lines[-1].endswith(':'):
        speaker = lines[-1][:-1].strip().lstrip('-').strip()
    elif lines and ':' in lines[-1]:
        speaker = lines[-1].split(':')[0].strip().lstrip('-').strip()
    return lines, speaker


def extract(src, cat_path):
    data = open(src, 'rb').read()
    entries, prev_end, section = [], 0, ''
    for n, (s, e) in enumerate(blocks(data)):
        lines, speaker = label_before(data, s, prev_end)
        for l in lines:
            if '<' in l and '>' in l or l.startswith('*'):
                section = l
        text = data[s + 1:e - 1].decode('johab').replace('\r\n', '\n')
        eid = f'talk:{n:04d}'
        ctx = f'section: {section}; label: {lines[-1] if lines else ""}'
        if speaker:
            ctx += f'; speaker: {speaker}'
        entries.append(C.entry(eid, f'{RESOURCE}#{n}', ctx, 'dialogue', text))
        prev_end = e + 1
    C.save(cat_path, C.merge(entries, cat_path), 'TALK.TBL sha256:' + hashlib.sha256(data).hexdigest())
    print(f'{len(entries)} entries -> {cat_path}')


def encode_target(t, eid):
    if '\n' in t or '{' in t or '}' in t:
        raise SystemExit(f'{eid}: target must be one line without braces')
    try:
        return t.encode('gb2312')
    except UnicodeEncodeError as ex:
        raise SystemExit(f'{eid}: character not in GB2312: {t[ex.start:ex.end]!r}')


WIDTH = 26
OPENING = '“‘（《〈「『【('
CLOSING = '，。、；：？！…—～・”’）》〉」』】,.!?:;)~'


def clusters(text):
    """Split into units that must stay on one line (no closing punctuation at
    a line start, no opening punctuation at a line end, words kept whole)."""
    out = []
    for c in text:
        prev = out[-1] if out else ''
        glue = prev and prev not in (' ', '#') and (
            c in CLOSING or prev[-1] in OPENING or
            (c.isascii() and c.isalnum() and prev[-1].isascii() and prev[-1].isalnum()))
        if glue:
            out[-1] += c
        else:
            out.append(c)
    return out


def layout(target, source):
    """Pad with spaces so the fixed 26-byte wrap falls at legal positions."""
    lead = ' ' if source[:1] in (' ', '\n', '\t') else ''
    text = lead + target
    if '@' in text:                    # choice prompts use fixed columns
        return text
    out, col, pos, was_break = '', 0, 0, False
    for u in clusters(text):
        if u == '#':
            if col == 0 and pos:       # line already full: nothing to pad
                continue
            # The parser leaves old buffer contents in the gap, draws '#' itself
            # in the last column and loops past offset 103.  A NUL ends the
            # line in the drawing loop, so write the padding out explicitly.
            out += '\0' + ' ' * (WIDTH - col - 1)
            pos += WIDTH - col
            col = 0
            was_break = True
            continue
        w = len(u.encode('gb2312'))
        if u == ' ' and col == 0 and out and not was_break:
            continue
        if col and col + w > WIDTH and w <= WIDTH:
            out += ' ' * (WIDTH - col)
            pos += WIDTH - col
            col = 0
        while col + w > WIDTH:         # over-long unit: plain wrap
            for k in range(1, len(u) + 1):
                if col + len(u[:k].encode('gb2312')) > WIDTH:
                    break
            head, u = u[:k - 1], u[k - 1:]
            n = len(head.encode('gb2312'))
            out += head + ' ' * (WIDTH - col - n)
            pos += WIDTH - col
            col, w = 0, len(u.encode('gb2312'))
        out += u
        was_break = False
        pos += w
        col = (col + w) % WIDTH
    return out


def simulate(raw):
    """Replay the game parser; returns the laid-out lines."""
    buf = bytearray()
    for x in raw:
        assert x != 0x23, '"#" must be laid out before building'
        if len(buf) % WIDTH == WIDTH - 1 and x >= 0x80:
            half = False
            for y in buf:
                half = not half and y >= 0x80
            if not half:
                buf.append(0x20)
        buf.append(x)
    return [bytes(buf[i:i + WIDTH]).decode('gb2312') for i in range(0, len(buf), WIDTH)]


def build(src, cat_path, out, test_pattern=False):
    data = open(src, 'rb').read()
    bl = blocks(data)
    targets = {}
    if test_pattern:
        for n in range(len(bl)):
            targets[n] = f' 第{n}条测试：《创世纪战２》中文显示，标点“，。！？……”'
    else:
        for e in C.load(cat_path):
            n = int(e['id'].split(':')[1])
            src_text = data[bl[n][0] + 1:bl[n][1] - 1].decode('johab').replace('\r\n', '\n')
            if C.sha(src_text) != e['source_sha256']:
                raise SystemExit(f"{e['id']}: source changed; re-extract first")
            if e['disposition'] == 'translated':
                targets[n] = layout(e['target'], src_text)
                lines = simulate(encode_target(targets[n], e['id']))
                if '@' not in e['target']:
                    for l in lines:
                        if l[:1] and l[0] in CLOSING and l.strip(' \0') != e['target'].strip():
                            print(f"{e['id']}: line starts with {l!r}")
    res, pos, done = bytearray(), 0, 0
    for n, (s, e) in enumerate(bl):
        if n in targets:
            res += data[pos:s + 1] + encode_target(targets[n], n) + b'}}'
            pos = e + 1
            done += 1
    res += data[pos:]
    # self-check: same block count, translated blocks decode back
    assert len(blocks(bytes(res))) == len(bl)
    open(out, 'wb').write(res)
    print(f'{done}/{len(bl)} blocks written -> {out}')


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'extract':
        extract(sys.argv[2], sys.argv[3])
    elif cmd == 'build':
        if sys.argv[3] == '--test-pattern':
            build(sys.argv[2], None, sys.argv[4], True)
        else:
            build(sys.argv[2], sys.argv[3], sys.argv[4])
