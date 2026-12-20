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
