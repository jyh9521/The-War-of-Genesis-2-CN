"""Build the replacement NEWHAN.FNT: 87x94 GB2312 cells, 16x16, 32 bytes each,
2 bytes per row, MSB = leftmost pixel (same bit layout as the original font).

Sources:
  --hex FILE   GameHanFont .hex (or .hex.gz); used for release builds
  --ttf FILE   any TTF/TTC rendered with Pillow; for local experiments only
Usage: make_font.py (--hex F | --ttf F [--size N]) -o NEWHAN.FNT [--preview out.png]
"""
import argparse, gzip

ROWS, COLS = 87, 94
# GB2312 code points absent from GameHanFont -> equivalent glyph in the same font
ALIASES = {0x30FB: 0x00B7, 0x2015: 0x2014}


def gb_char(i):
    lead, trail = 0xA1 + i // COLS, 0xA1 + i % COLS
    try:
        return bytes([lead, trail]).decode('gb2312')
    except UnicodeDecodeError:
        return None


def load_hex(path):
    op = gzip.open if path.endswith('.gz') else open
    glyphs = {}
    with op(path, 'rt', encoding='ascii') as f:
        for line in f:
            cp, bits = line.strip().split(':')
            if len(bits) == 64:
                glyphs[int(cp, 16)] = bytes.fromhex(bits)
    return glyphs.get


def load_ttf(path, size):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(path, size)

    def get(cp):
        img = Image.new('1', (16, 16), 0)
        ImageDraw.Draw(img).text((0, 0), chr(cp), font=font, fill=1)
        out = bytearray()
        for y in range(16):
            v = 0
            for x in range(16):
                if img.getpixel((x, y)):
                    v |= 0x8000 >> x
            out += v.to_bytes(2, 'big')
        return bytes(out)
    return get


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--hex'); g.add_argument('--ttf')
    ap.add_argument('--size', type=int, default=16)
    ap.add_argument('-o', required=True)
    ap.add_argument('--preview')
    a = ap.parse_args()
    get = load_hex(a.hex) if a.hex else load_ttf(a.ttf, a.size)
    out = bytearray()
    missing = []
    for i in range(ROWS * COLS):
        ch = gb_char(i)
        glyph = get(ord(ch)) if ch else None
        if ch and glyph is None and ord(ch) in ALIASES:
            glyph = get(ALIASES[ord(ch)])
        if ch and glyph is None:
            missing.append(ch)
        out += glyph or bytes(32)
    open(a.o, 'wb').write(out)
    print(f'{a.o}: {len(out)} bytes, {len(missing)} GB2312 chars without glyph')
    if a.preview:
        from PIL import Image
        img = Image.new('L', (COLS * 17, 20 * 17), 255)
        for r in range(20):  # first 20 rows (symbols + first hanzi rows)
            for c in range(COLS):
                gl = out[(r * COLS + c) * 32:(r * COLS + c + 1) * 32]
                for y in range(16):
                    v = gl[2 * y] << 8 | gl[2 * y + 1]
                    for x in range(16):
                        if v & (0x8000 >> x):
                            img.putpixel((c * 17 + x, r * 17 + y), 0)
        img.save(a.preview)


if __name__ == '__main__':
    main()
