"""Decoder/encoder for SOFTMAX 'New Fast&Compress Sprite Ver3.0' files.

  0x00 signature; 0x40 u16 0x031e; 0x42 u16 frame count; 0x80 frames
  frame: u32 size (bytes after this 12-byte header), u16 width, u16 height,
         i16 x, i16 y; then u16 record count, records
  record: u16 skip (on a 320-pixel screen), u8 dwords, u8 bytes, pixels
"""
import struct

MAGIC = b'New Fast&Compress Sprite Ver3.0'
SCREEN = 320


def frames(data):
    assert data.startswith(MAGIC)
    n, = struct.unpack_from('<H', data, 0x42)
    p, out = 0x80, []
    for _ in range(n):
        if p + 14 > len(data):
            break
        size, w, h, x, y, rec = struct.unpack_from('<IHHhhH', data, p)
        q, pos, pix = p + 14, 0, {}
        for _ in range(rec):
            skip, dw, by = struct.unpack_from('<HBB', data, q)
            q += 4
            pos += skip
            for b in data[q:q + dw * 4 + by]:
                pix[pos] = b
                pos += 1
            q += dw * 4 + by
        out.append(dict(offset=p, size=size, w=w, h=h, x=x, y=y, pix=pix, end=q))
        p += size + 12
    return out


def encode_frame(f):
    """Inverse of frames(): the 12-byte header, record count and records.

    Like the original files, every row ends at the right edge of the frame: a
    transparent tail is stored as a record without pixels.  The game clips by
    row and depends on this.
    """
    recs, at = [], 0
    for y in range(f['h']):
        row, x = y * SCREEN, 0
        while x < f['w']:
            while x < f['w'] and row + x not in f['pix']:
                x += 1
            first = x
            while x < f['w'] and row + x in f['pix']:
                x += 1
            px = bytes(f['pix'][row + i] for i in range(first, x))
            recs.append((row + first - at, px))
            at = row + x
    body = struct.pack('<H', len(recs))
    for skip, px in recs:
        body += struct.pack('<HBB', skip, len(px) // 4, len(px) % 4) + px
    return struct.pack('<IHHhh', len(body), f['w'], f['h'], f['x'], f['y']) + body


def rebuild(data, changed):
    """Replace frames {index: frame}; all other frames are copied byte for byte."""
    out, p = bytearray(data[:0x80]), 0x80
    for i, f in enumerate(frames(data)):
        assert f['offset'] == p
        p += f['size'] + 12
        out += encode_frame(changed[i]) if i in changed else data[f['offset']:p]
    return bytes(out + data[p:])
