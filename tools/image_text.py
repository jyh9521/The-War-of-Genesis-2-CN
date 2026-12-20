"""Redraw the text inside sprite and PCX images from the recipe images.json.

Pressed buttons are bitmaps inside the executables: `address` locates them, and
only pixels that are already opaque are changed, so the size stays the same.
Every entry names one text: file, frame (sprites only), source text, target
text and the SHA-256 of the original pixels, so a different original is
refused.  Steps:
  erase  remove the original letters inside `rect`
           mode clear: make them transparent (sprites)
           mode grow:  repaint letters from the neighbouring background
           mode clone: copy the background from the same image, offset `by`
           `luma` [low, high] selects letter pixels, `pad` widens the selection;
           without `luma` the whole rectangle is taken
  text   draw with GameHanFont: size 10, 12 or 16, `scale` 2 doubles the glyphs
           and rounds their corners; `center` or `at` gives the position
Colours are RGB and are mapped to the nearest colour of the image palette.

Usage: image_text.py build <original_dir> <images.json> <out_dir>
       image_text.py sheet <original_dir> <images.json> <built_dir> <out.png>
       image_text.py hash <original_dir> <images.json>      refresh empty hashes
"""
import hashlib, json, os, struct, sys
import sprite
from le import LE
from make_font import load_small, load_hex

FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'third_party', 'GameHanFont', 'dist')


class Canvas:
    """Pixels as {(x, y): palette index}; absent means transparent."""

    def __init__(self, w, h, px, palette):
        self.w, self.h, self.px, self.pal = w, h, px, palette
        self.cache = {}
        self.fixed = False      # True: transparent pixels must stay transparent

    def index(self, rgb):
        rgb = tuple(rgb)
        if rgb not in self.cache:
            # index 0 and 255 are reserved by the sprite screens
            self.cache[rgb] = min(range(1, 255), key=lambda i: sum((a - b) ** 2 for a, b in zip(self.pal[i], rgb)))
        return self.cache[rgb]

    def luma(self, p):
        r, g, b = self.pal[self.px[p]]
        return (r * 299 + g * 587 + b * 114) // 1000


def load_pcx(data):
    w, h = struct.unpack_from('<2H', data, 8)
    w, h = w + 1, h + 1
    out, p = bytearray(), 128
    while len(out) < w * h:
        b = data[p]
        p += 1
        if b >= 0xC0:
            out += bytes([data[p]]) * (b & 0x3F)
            p += 1
        else:
            out.append(b)
    pal = data[-768:]
    pal = [tuple(pal[3 * i:3 * i + 3]) for i in range(256)]
    return w, h, bytes(out), pal


def save_pcx(data, pixels, w):
    out = bytearray(data[:128])
    for y in range(0, len(pixels), w):
        row, x = pixels[y:y + w], 0
        while x < w:
            n = 1
            while x + n < w and n < 63 and row[x + n] == row[x]:
                n += 1
            if n > 1 or row[x] >= 0xC0:
                out.append(0xC0 | n)
            out.append(row[x])
            x += n
    return bytes(out + data[-769:])


def sprite_palette(root):
    pal = open(os.path.join(root, 'GENESIS.PAL'), 'rb').read()[-768:]
    k = 4 if max(pal) < 64 else 1
    return [tuple(min(255, c * k) for c in pal[3 * i:3 * i + 3]) for i in range(256)]


_fonts = {}


def glyph_rows(ch, size):
    if size not in _fonts:
        name = {10: '10px', 12: '12px', 16: '16px-bold'}[size]
        path = os.path.join(FONT, name, f'GameHanFont-{name}.hex')
        _fonts[size] = load_hex(path) if size == 16 else load_small(path, size)
    g = _fonts[size](ord(ch))
    if g is None:
        raise SystemExit(f'no glyph for {ch!r} at {size}')
    if ord(ch) < 0x80 and size == 16:
        raise SystemExit('16 pixel text must be full width')
    adv = size // 2 if ord(ch) < 0x80 else size
    return [[bool((g[2 * y] << 8 | g[2 * y + 1]) & (0x8000 >> x)) for x in range(size)] for y in range(size)], adv


def scale2(rows):
    """Double the glyph; diagonal steps are rounded (Scale2x rule)."""
    h, w = len(rows), len(rows[0])
    at = lambda x, y: 0 <= x < w and 0 <= y < h and rows[y][x]
    out = [[False] * (2 * w) for _ in range(2 * h)]
    for y in range(h):
        for x in range(w):
            p, a, b, c, d = at(x, y), at(x, y - 1), at(x + 1, y), at(x - 1, y), at(x, y + 1)
            out[2 * y][2 * x] = a if c == a and c != d and a != b else p
            out[2 * y][2 * x + 1] = b if a == b and a != c and b != d else p
            out[2 * y + 1][2 * x] = c if d == c and d != b and c != a else p
            out[2 * y + 1][2 * x + 1] = d if b == d and b != a and d != c else p
    return out


def text_mask(text, size, scale, gap):
    x, px = 0, []
    for ch in text:
        rows, adv = glyph_rows(ch, size)
        if scale == 2:
            rows, adv = scale2(rows), adv * 2
        px += [(x + i, y) for y, r in enumerate(rows) for i, v in enumerate(r) if v]
        x += adv + gap
    x0 = min(p[0] for p in px)
    y0 = min(p[1] for p in px)
    return {(a - x0, b - y0) for a, b in px}


def erase(cv, s):
    x0, y0, w, h = s['rect']
    area = [(x, y) for y in range(y0, y0 + h) for x in range(x0, x0 + w)]
    if 'luma' in s:
        lo, hi = s['luma']
        core = {p for p in area if p in cv.px and lo <= cv.luma(p) <= hi}
        pad = s.get('pad', 1)
        mask = {p for p in area if any((p[0] + i, p[1] + j) in core
                                       for i in range(-pad, pad + 1) for j in range(-pad, pad + 1))}
    else:
        mask = set(area)
    if s['mode'] == 'clear':
        for p in mask:
            cv.px.pop(p, None)
    elif s['mode'] == 'clone':
        dx, dy = s['by']
        new = {p: cv.px[p[0] + dx, p[1] + dy] for p in mask}
        cv.px.update(new)
    elif s['mode'] == 'grow':
        seed = 1
        while mask:
            ring = {}
            for p in sorted(mask):
                near = [(p[0] + i, p[1] + j) for i, j in ((-1, 0), (1, 0), (0, -1), (0, 1), (-2, 0), (2, 0), (0, -2), (0, 2))]
                near = [q for q in near if q in cv.px and q not in mask]
                if near:
                    seed = (seed * 1103515245 + 12345) & 0x7fffffff
                    ring[p] = cv.px[near[(seed >> 16) % len(near)]]
            cv.px.update(ring)
            mask -= set(ring)
    else:
        raise SystemExit('unknown erase mode ' + s['mode'])


def draw(cv, text, s):
    m = text_mask(text, s['size'], s.get('scale', 1), s.get('gap', 0))
    w = max(x for x, _ in m) + 1
    h = max(y for _, y in m) + 1
    if 'center' in s:
        x0, y0 = s['center'][0] - w // 2, s['center'][1] - h // 2
    else:
        x0, y0 = s['at']
    m = {(x + x0, y + y0) for x, y in m}
    under = {}
    if 'shadow' in s:
        under.update({(x + 1, y + 1): s['shadow'] for x, y in m})
    if 'outline' in s:
        under.update({(x + i, y + j): s['outline'] for x, y in m
                      for i in (-1, 0, 1) for j in (-1, 0, 1) if s.get('corners', True) or not (i and j)})
    for p, c in under.items():
        if p not in m and (p in cv.px or not cv.fixed):
            put(cv, p, c, s)
    fill = s['fill'] if isinstance(s['fill'][0], list) else [s['fill']]
    for x, y in m:
        put(cv, (x, y), fill[min(len(fill) - 1, (y - y0) * len(fill) // h)], s)


def put(cv, p, rgb, s):
    if not (0 <= p[0] < cv.w and 0 <= p[1] < cv.h):
        raise SystemExit(f'text leaves the image at {p}: {s}')
    cv.px[p] = cv.index(rgb)


def digest(cv, rect=None):
    x0, y0, w, h = rect or (0, 0, cv.w, cv.h)
    raw = b''.join(struct.pack('<h', cv.px.get((x, y), -1)) for y in range(y0, y0 + h) for x in range(x0, x0 + w))
    return hashlib.sha256(struct.pack('<2H', w, h) + raw).hexdigest()


def sprite_canvas(f, pal):
    return Canvas(f['w'], f['h'], {(p % sprite.SCREEN, p // sprite.SCREEN): b for p, b in f['pix'].items()}, pal)


def exe_bitmap(le, va):
    """(width, height, {(x, y): file offset}) of a sprite body stored at va."""
    n, = struct.unpack('<H', le.read(va, 2))
    va, pos, where = va + 2, 0, {}
    for _ in range(n):
        skip, dw, by = struct.unpack('<HBB', le.read(va, 4))
        va, pos = va + 4, pos + skip
        for i in range(dw * 4 + by):
            where[pos % sprite.SCREEN, pos // sprite.SCREEN] = le.va_to_file(va + i)
            pos += 1
        va += dw * 4 + by
    return max(x for x, _ in where) + 1, max(y for _, y in where) + 1, where


def exe_canvas(root, name, data, address):
    w, h, where = exe_bitmap(LE(os.path.join(root, name)), int(address, 16))
    pal = load_pcx(open(os.path.join(root, 'STATUS.PCX'), 'rb').read())[3]
    cv = Canvas(w, h, {p: data[o] for p, o in where.items()}, pal)
    cv.fixed = True
    return cv, where


def apply(e, cv):
    for s in e['steps']:
        if 'grow_frame' in s:                 # left, top, right, bottom
            l, t, r, b = s['grow_frame']
            cv.px = {(x + l, y + t): v for (x, y), v in cv.px.items()}
            cv.w, cv.h = cv.w + l + r, cv.h + t + b
        elif 'mode' in s:
            erase(cv, s)
        else:
            draw(cv, s.get('text', e['target']), s)


def load(path):
    by_file = {}
    for e in json.load(open(path, encoding='utf-8'))['images']:
        by_file.setdefault(e['file'], []).append(e)
    return by_file


def check(e, cv):
    if digest(cv, e.get('region')) != e['source_sha256']:
        raise SystemExit(f"{e['id']}: original pixels changed")


def build(root, path, out, refresh=False):
    n = 0
    for name, items in load(path).items():
        data = open(os.path.join(root, name), 'rb').read()
        if name.endswith('.PCX'):
            w, h, px, pal = load_pcx(data)
            cv = Canvas(w, h, {(i % w, i // w): b for i, b in enumerate(px)}, pal)
            for e in items:
                if refresh:
                    e['source_sha256'] = digest(cv, e['region'])
                check(e, cv)
            for e in items:
                apply(e, cv)
            new = save_pcx(data, bytes(cv.px[x, y] for y in range(h) for x in range(w)), w)
            assert load_pcx(new)[2] == bytes(cv.px[x, y] for y in range(h) for x in range(w))
        elif name.endswith('.EXE'):
            patched = os.path.join(out, name) if out else ''
            new = bytearray(open(patched, 'rb').read() if os.path.exists(patched) else data)
            for e in items:
                cv, where = exe_canvas(root, name, data, e['address'])
                if refresh:
                    e['source_sha256'] = digest(cv)
                check(e, cv)
                apply(e, cv)
                if cv.px.keys() != where.keys():
                    raise SystemExit(e['id'] + ': text leaves the button')
                for p, o in where.items():
                    if new[o] != data[o]:
                        raise SystemExit(e['id'] + ': bytes already changed by another step')
                    new[o] = cv.px[p]
        else:
            frames, pal, changed = sprite.frames(data), sprite_palette(root), {}
            for e in items:
                f = frames[e['frame']]
                cv = sprite_canvas(f, pal)
                if refresh:
                    e['source_sha256'] = digest(cv)
                check(e, cv)
                apply(e, cv)
                grow = next((s['grow_frame'] for s in e['steps'] if 'grow_frame' in s), [0, 0, 0, 0])
                changed[e['frame']] = dict(w=cv.w, h=cv.h, x=f['x'] - grow[0], y=f['y'] - grow[1],
                                           pix={y * sprite.SCREEN + x: b for (x, y), b in cv.px.items()})
            new = sprite.rebuild(data, changed)
            assert all(a['pix'] == changed.get(i, b)['pix'] for i, (a, b) in enumerate(zip(sprite.frames(new), frames)))
        n += len(items)
        if not refresh:
            os.makedirs(os.path.dirname(os.path.join(out, name)), exist_ok=True)
            open(os.path.join(out, name), 'wb').write(new)
    return n


def sheet(root, path, built, png, zoom=3):
    """Original above result for every entry."""
    from PIL import Image, ImageDraw
    cells = []
    for name, items in load(path).items():
        for e in items:
            pair = []
            for d in (root, built):
                data = open(os.path.join(d, name), 'rb').read()
                if name.endswith('.PCX'):
                    w, h, px, pal = load_pcx(data)
                    x, y, rw, rh = e['region']
                    im = Image.new('RGB', (rw, rh))
                    im.putdata([pal[px[(y + j) * w + x + i]] for j in range(rh) for i in range(rw)])
                else:
                    if name.endswith('.EXE'):
                        cv, _ = exe_canvas(root, name, data, e['address'])
                    else:
                        cv = sprite_canvas(sprite.frames(data)[e['frame']], sprite_palette(root))
                    im = Image.new('RGB', (cv.w, cv.h), (90, 0, 90))
                    for p, b in cv.px.items():
                        im.putpixel(p, cv.pal[b])
                pair.append(im.resize((im.width * zoom, im.height * zoom), 0))
            cells.append((e['id'], pair))
    W, x, y, tall, pos = 1500, 4, 4, 0, []
    for ident, (a, b) in cells:
        w, h = max(a.width, b.width, len(ident) * 6 + 4), a.height + b.height + 18
        if x + w > W:
            x, y, tall = 4, y + tall + 6, 0
        pos.append((x, y))
        x, tall = x + w + 8, max(tall, h)
    im = Image.new('RGB', (W, y + tall + 4), (20, 20, 20))
    d = ImageDraw.Draw(im)
    for (ident, (a, b)), (x, y) in zip(cells, pos):
        d.text((x, y), ident, fill='white')
        im.paste(a, (x, y + 13))
        im.paste(b, (x, y + 16 + a.height))
    im.save(png)


if __name__ == '__main__':
    cmd, root, path = sys.argv[1:4]
    if cmd == 'build':
        print(build(root, path, sys.argv[4]), 'image texts redrawn')
    elif cmd == 'sheet':
        sheet(root, path, *sys.argv[4:6])
    elif cmd == 'hash':
        doc = json.load(open(path, encoding='utf-8'))
        by = {}
        for e in doc['images']:
            by.setdefault(e['file'], []).append(e)
        load = lambda _: by
        build(root, path, None, refresh=True)
        json.dump(doc, open(path, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
