"""Synthetic checks for the game adapters; no original file is needed."""
import os, struct, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import numpy as np
import catalog, image_text, intro, places, sce_text, sprite


def sprite_file(frames):
    head = bytearray(0x80)
    head[:len(sprite.MAGIC)] = sprite.MAGIC
    struct.pack_into('<H', head, 0x42, len(frames))
    return bytes(head) + b''.join(map(sprite.encode_frame, frames))


class Sprite(unittest.TestCase):
    frame = dict(w=5, h=2, x=-2, y=-1, pix={0: 9, 1: 8, 3: 7, 320: 1, 321: 2, 322: 3, 323: 4, 324: 5})

    def test_round_trip(self):
        data = sprite_file([self.frame])
        f = sprite.frames(data)[0]
        self.assertEqual({k: f[k] for k in self.frame}, self.frame)
        self.assertEqual(sprite.rebuild(data, {}), data)
        self.assertEqual(sprite.rebuild(data, {0: f}), data)

    def test_transparent_tail_ends_the_row(self):
        body = sprite.encode_frame(self.frame)
        count, = struct.unpack_from('<H', body, 12)
        self.assertEqual(count, 4)        # two runs, the empty tail, the second row

    def test_other_frames_are_untouched(self):
        other = dict(self.frame, pix={2: 6})
        data = sprite_file([self.frame, other])
        new = sprite.rebuild(data, {0: dict(self.frame, pix={0: 1})})
        self.assertTrue(new.endswith(sprite.encode_frame(other)))


class Pcx(unittest.TestCase):
    def test_round_trip(self):
        w, h = 70, 3
        px = bytes((x * y) % 256 for y in range(h) for x in range(w))
        head = bytearray(128)
        struct.pack_into('<6H', head, 4, 0, 0, w - 1, h - 1, w, h)
        data = image_text.save_pcx(bytes(head) + b'\x0c' + bytes(768), px, w)
        self.assertEqual(image_text.load_pcx(data)[:3], (w, h, px))


class Places(unittest.TestCase):
    def test_labels(self):
        data = bytearray(places.MAP0 + places.MAPS * places.MAP_SIZE)
        data[places.MAP0:places.MAP0 + 16] = b'castle of heaven'
        data[places.MAP0 + places.RECORD] = ord('?')
        self.assertEqual(list(places.labels(bytes(data))), [(places.MAP0, 'castle of \nheaven')])

    def test_every_name_fits_one_line(self):
        for e in catalog.load(os.path.join(ROOT, 'locales', 'zh-CN', 'catalog', 'places.json')):
            if e['disposition'] == 'translated':
                self.assertLessEqual(len(catalog.gb(e['target'])), places.LINE, e['id'])


class Narration(unittest.TestCase):
    def test_lines_are_centred(self):
        self.assertEqual(sce_text.centre('\n\n  一二三四\n12 \n' + '字' * 16),
                         '\n\n' + ' ' * 12 + '一二三四\n' + ' ' * 15 + '12\n' + '字' * 16)

    def test_scattered_layout_is_kept(self):
        text = '\n哇！\n' + ' ' * 21 + '哇！'
        self.assertEqual(sce_text.centre(text), text)


class Animation(unittest.TestCase):
    def test_round_trip(self):
        rng = np.random.default_rng(1)
        shots = [np.zeros((200, 320), np.uint8)]
        for k in (0, 1, 40, 3000, 64000):
            cur = shots[-1].copy()
            at = rng.integers(0, 64000, k)
            cur.reshape(-1)[at] = rng.integers(0, 256, k)
            cur[50:60, 3:300] = k % 251
            shots.append(cur)
        data = bytes(128) + b''.join(intro.encode(a, b) for a, b in zip(shots, shots[1:]))
        for want, (_, _, scr, _) in zip(shots[1:], intro.decode(data), strict=True):
            self.assertEqual(bytes(scr), want.tobytes())

    def test_repaint(self):
        mask = np.zeros((200, 320), bool)
        mask[10:13, 10:13] = True
        img = np.full((200, 320, 3), 7.)
        img[mask] = 200
        self.assertTrue(np.allclose(intro.neighbours(mask)(img), 7))


if __name__ == '__main__':
    unittest.main()
