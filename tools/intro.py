"""Redraw the text of the opening animation SOFTMAX.FLI from the recipe intro.json.

The animation is a recording, so text is replaced per frame.  A plate is one
frame where the text is fully visible: the letters are found by palette index,
painted over from the neighbouring pixels, and the new text is drawn on that.
  blend  same position; how much of the old letters is visible is measured per
         place, so whatever covers or fades them treats the new text alike
  warp   the picture swings away; [a, b, s0, s1, c] or a six value mapping
         gives for each frame pixel the pixel of the plate
  scroll labels of the scrolling map, found again in every frame
Frames without text keep their original bytes.

Usage: intro.py build <SOFTMAX.FLI> <intro.json> <out.FLI>
       intro.py verify <SOFTMAX.FLI> <intro.json> <out.FLI>
"""
import hashlib, json, os, struct, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from image_text import text_mask

W, H = 320, 200


def decode(data):
    """Yield (offset, size, screen, palette); the screen array is reused."""
    scr, pal, p = bytearray(W * H), bytearray(768), 128
    while p + 16 <= len(data):
        size, kind, chunks = struct.unpack_from('<IHH', data, p)
        if kind != 0xF1FA:
            raise SystemExit(f'unexpected block at {p:#x}')
        q = p + 16
        for _ in range(chunks):
            cs, ct = struct.unpack_from('<IH', data, q)
            b = q + 6
            if ct == 11:
                n, = struct.unpack_from('<H', data, b)
                b, i = b + 2, 0
                for _ in range(n):
                    i += data[b]
                    c = data[b + 1] or 256
                    pal[3 * i:3 * (i + c)] = bytes(v * 4 for v in data[b + 2:b + 2 + 3 * c])
                    i, b = i + c, b + 2 + 3 * c
            elif ct == 16:
                scr[:] = data[b:b + W * H]
            elif ct in (12, 15):
                y0, lines = struct.unpack_from('<HH', data, b) if ct == 12 else (0, H)
                b += 4 if ct == 12 else 0
                for y in range(y0, y0 + lines):
                    x, end, packets = y * W, (y + 1) * W, data[b]
                    b += 1
                    while packets if ct == 12 else x < end:
                        if ct == 12:
                            x += data[b]
                            b, packets = b + 1, packets - 1
                        c = data[b]
                        b += 1
                        if (c < 128) == (ct == 12):
                            c = c if c < 128 else 256 - c
                            scr[x:x + c] = data[b:b + c]
                            b += c
                        else:
                            c = c if c < 128 else 256 - c
                            scr[x:x + c] = data[b:b + 1] * c
                            b += 1
                        x += c
            else:
                raise SystemExit(f'unexpected chunk {ct}')
            q += cs
        yield p, size, scr, pal
        p += size


def encode(prev, cur):
    """One frame: byte deltas, or a full copy when that is shorter."""
    rows = np.flatnonzero((prev != cur).any(1))
    if not len(rows):
        rows = np.array([0])
    out = bytearray(struct.pack('<HH', rows[0], rows[-1] - rows[0] + 1))
    for y in range(rows[0], rows[-1] + 1):
        a, b = prev[y].tolist(), cur[y].tolist()
        packets, x, last = [], 0, 0
        while True:
            while x < W and a[x] == b[x]:
                x += 1
            if x == W:
                break
            while x - last > 255:
                packets.append(bytes([255, 0]))
                last += 255
            skip = x - last
            n = 1
            while x + n < W and n < 127 and b[x + n] == b[x]:
                n += 1
            if n >= 4:
                packets.append(bytes([skip, 256 - n, b[x]]))
            else:
                n = 0
                while x + n < W and n < 127:
                    if a[x + n:x + n + 4] == b[x + n:x + n + 4] or (x + n + 4 <= W and len(set(b[x + n:x + n + 4])) == 1):
                        break
                    n += 1
                n = max(n, 1)
                packets.append(bytes([skip, n]) + bytes(b[x:x + n]))
            x += n
            last = x
        if len(packets) > 255:
            out = None
            break
        out.append(len(packets))
        out += b''.join(packets)
    kind = 12
    if out is None or len(out) >= W * H:
        kind, out = 16, cur.tobytes()
    if len(out) % 2:
        out += b'\0'
    chunk = struct.pack('<IH', 6 + len(out), kind) + out
    return struct.pack('<IHH', 16 + len(chunk), 0xF1FA, 1) + bytes(8) + chunk


def blur(a, s):
    r = int(3 * s + 1)
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    for ax in (0, 1):
        pad = [(r, r) if i == ax else (0, 0) for i in range(a.ndim)]
        b = np.pad(a, pad)
        a = sum(w * np.take(b, range(i, i + a.shape[ax]), ax) for i, w in enumerate(k))
    return a


def widen(m, n=1):
    for _ in range(n):
        b = np.pad(m, 1)
        m = np.any([b[1 + j:H + 1 + j, 1 + i:W + 1 + i] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
    return m


def neighbours(mask):
    """Function that repaints the masked pixels from the background on their four sides."""
    ys, xs = np.nonzero(mask)
    src, wt = [], []
    for dy, dx in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        y, x, dist = ys.copy(), xs.copy(), np.zeros(len(ys))
        live = np.ones(len(ys), bool)
        while live.any():
            y[live] += dy
            x[live] += dx
            dist[live] += 1
            out = (y < 0) | (y >= H) | (x < 0) | (x >= W)
            dist[live & out] = 1e6
            live &= ~out
            live[live] = mask[y[live], x[live]]
        src.append(np.clip(y, 0, H - 1) * W + np.clip(x, 0, W - 1))
        wt.append(1 / dist ** 2)
    src, wt = np.array(src), np.array(wt)
    wt /= wt.sum(0)

    def fill(img):
        out = img.copy()
        out[ys, xs] = (img.reshape(-1, 3)[src] * wt[..., None]).sum(0)
        return out
    return fill


def glyphs(t):
    """Boolean letter mask and letter row of one text."""
    m, row = np.zeros((H, W), bool), np.zeros((H, W), int)
    px = text_mask(t['text'], t['size'], 1, t.get('gap', 0))
    x0, y0 = t['at']
    for x, y in px:
        if 0 <= x + x0 < W and 0 <= y + y0 < H:
            m[y + y0, x + x0], row[y + y0, x + x0] = True, y
    return m, row, max(y for _, y in px) + 1


def paint(img, t, pal, where=None):
    m, row, h = glyphs(t)
    ok = np.ones((H, W), bool) if where is None else where
    out = img.copy()
    out[widen(m) & ~m & ok] = t['outline']
    fill = np.array(t['fill'])
    out[m & ok] = fill[np.minimum(row * len(fill) // h, len(fill) - 1)][m & ok]
    return out


class Plate:
    def __init__(self, spec, idx, pal):
        self.core = np.zeros((H, W), bool)
        for r in spec['old']:
            x, y, w, h = r['rect']
            self.core[y:y + h, x:x + w] |= np.isin(idx[y:y + h, x:x + w], r['letters'])
        self.mask = widen(self.core, spec['grow'])
        self.fill = neighbours(self.mask)
        self.old = pal[idx].astype(float)
        self.clean = self.fill(self.old)
        self.new = self.clean
        self.ink = np.zeros((H, W), bool)
        for t in spec['new']:
            self.new = paint(self.new, t, pal)
            self.ink |= glyphs(t)[0]
        self.touched = self.mask | (self.new != self.clean).any(2)


def blend(pl, idx, pal, glow):
    cur = pal[idx].astype(float)
    base = pl.fill(cur)
    d, e = pl.old - pl.clean, cur - base
    num, den = (d * e).sum(2), (d * d).sum(2)
    near, far = blur(np.stack([num, den], 2), 1.6), blur(np.stack([num, den], 2), 5)
    tot = np.where(near[..., 1:] > 60, near, far)
    k = np.clip(tot[..., 0] / np.maximum(tot[..., 1], 1), 0, 1)
    k[k > .88] = 1
    k[k < .1] = 0
    new = pl.new
    if glow:
        full = pl.core & (k == 1)
        if full.sum() > 30:
            gain = cur[full].mean(0) / pl.old[full].mean(0)
            new = np.where(pl.ink[..., None], np.minimum(pl.new * gain, 255), pl.new)
    out = base + k[..., None] * (new - pl.clean)
    return out, pl.touched & (k > 0)


def warp(pl, plain, idx, pal, q, edge):
    y, x = np.mgrid[0:H, 0:W].astype(float)
    if len(q) == 5:
        u, v = q[0] * x + q[1], q[4] + (y - q[4]) / (q[2] + q[3] * x)
        inside = x < edge
    else:
        w = q[5] * y + 1
        v, u = (q[0] * y + q[1]) / w, (q[2] * y + q[3] * x + q[4]) / w
        inside = y < edge
    inside &= (u >= 0) & (u < W) & (v >= 0) & (v < H)
    u, v = np.clip(u, 0, W - 1).astype(int), np.clip(v, 0, H - 1).astype(int)
    return pl.new[v, u], inside & widen(pl.touched)[v, u]


def scroll(spec, f, idx, still, pal):
    out, changed = pal[idx].astype(float), np.zeros((H, W), bool)
    n = f - spec['frames'][0]
    for lab in spec['labels']:
        if not lab['offsets'][n]:
            continue
        dx, dy = lab['offsets'][n]
        shown = np.ones((H, W), bool)
        if f < spec['still']:       # the map is only partly uncovered
            y, x = np.mgrid[0:H, 0:W]
            y, x = np.clip(y - dy, 0, H - 1), np.clip(x - dx, 0, W - 1)
            near = np.abs(pal[idx].astype(float) - pal[still[y, x]]).sum(2) < 110
            shown = blur(near[..., None].astype(float), 1.2)[..., 0] > .5
        x, y, w, h = lab['rect']
        box = np.zeros((H, W), bool)
        box[max(0, y + dy):max(0, y + dy + h), max(0, x + dx):max(0, x + dx + w)] = True
        letter = max(spec['letter'], key=lambda i: (box & (idx == i)).sum())
        core = box & (idx == letter)
        mask = core | (widen(core, 2) & box & (idx == spec['outline']))
        out = neighbours(mask)(out)
        t = dict(lab, at=[lab['at'][0] + dx, lab['at'][1] + dy], size=spec['size'],
                 fill=[pal[letter].tolist()], outline=pal[spec['outline']].tolist())
        new = paint(out, t, pal, shown)
        changed |= mask | (new != out).any(2)
        out = new
    return out, changed


class Nearest:
    def __init__(self, pal):
        self.pal, self.cache = pal.astype(int), {}

    def __call__(self, rgb):
        rgb = np.rint(rgb).astype(int)
        keys, inv = np.unique(rgb, axis=0, return_inverse=True)
        d = ((keys[:, None] - self.pal[None]) ** 2).sum(2)
        return d.argmin(1)[inv.ravel()].astype(np.uint8)


def load(data, path):
    spec = json.load(open(path, encoding='utf-8'))
    if hashlib.sha256(data).hexdigest() != spec['source_sha256']:
        raise SystemExit('SOFTMAX.FLI: unexpected contents')
    need = {u['plate'] for u in spec['uses']} | {spec['map']['still']}
    keep = {}
    for n, (_, _, scr, pal) in enumerate(decode(data)):
        if n in need:
            keep[n] = np.frombuffer(bytes(scr), np.uint8).reshape(H, W)
        if n == 0:
            colours = np.frombuffer(bytes(pal), np.uint8).reshape(256, 3)
    plates = {int(n): Plate(p, keep[int(n)], colours) for n, p in spec['plates'].items()}
    return spec, keep, plates, colours


def change(spec, keep, plates, pal, near, f, idx):
    res = None
    for u in spec['uses']:
        if not u['frames'][0] <= f <= u['frames'][1]:
            continue
        if 'warp' in u:
            q = u['warp'][f - u['frames'][0]]
            res = warp(plates[u['plate']], None, idx, pal, q, u['edge'][f - u['frames'][0]])
        else:
            res = blend(plates[u['plate']], idx, pal, u.get('glow'))
    m = spec['map']
    if m['frames'][0] <= f <= m['frames'][1]:
        res = scroll(m, f, idx, keep[m['still']], pal)
    if res is None:
        return idx
    out = idx.copy()
    if res[1].any():
        out[res[1]] = near(res[0][res[1]])
    return out


def build(src, recipe, out):
    data = open(src, 'rb').read()
    spec, keep, plates, pal = load(data, recipe)
    near, prev, dirty, n = Nearest(pal), None, False, 0
    with open(out, 'wb') as w:
        w.write(data[:128])
        for f, (p, size, scr, _) in enumerate(decode(data)):
            idx = np.frombuffer(bytes(scr), np.uint8).reshape(H, W)
            new = change(spec, keep, plates, pal, near, f, idx)
            same = new is idx or (new == idx).all()
            if same and not dirty:
                w.write(data[p:p + size])
            else:
                w.write(encode(prev, new))
                n += 1
            prev, dirty = new, not same
        total = w.tell()
        w.seek(0)
        w.write(struct.pack('<I', total))
    print(f'opening animation: {n} frames rewritten, {total} bytes')


def verify(src, recipe, out):
    a, b = open(src, 'rb').read(), open(out, 'rb').read()
    spec, keep, plates, pal = load(a, recipe)
    near, changed = Nearest(pal), 0
    if struct.unpack_from('<I', b)[0] != len(b) or a[4:128] != b[4:128]:
        raise SystemExit('animation header differs')
    frames = 0
    for f, (x, y) in enumerate(zip(decode(a), decode(b), strict=True)):
        idx = np.frombuffer(bytes(x[2]), np.uint8).reshape(H, W)
        new = change(spec, keep, plates, pal, near, f, idx)
        if new.tobytes() != bytes(y[2]) or x[3] != y[3]:
            raise SystemExit(f'frame {f} differs')
        changed += not (new == idx).all()
        frames += 1
    print(f'opening animation PASS: {frames} frames, {changed} with new text')


if __name__ == '__main__':
    {'build': build, 'verify': verify}[sys.argv[1]](*sys.argv[2:5])
