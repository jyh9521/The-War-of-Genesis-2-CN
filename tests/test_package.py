import os, struct, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import package


class PackageTest(unittest.TestCase):
    def test_track_starts(self):
        with tempfile.TemporaryDirectory() as tmp:
            cue = os.path.join(tmp, 'a.cue')
            with open(cue, 'w') as f:
                f.write('TRACK 01 MODE1/2352\n INDEX 01 00:00:00\nTRACK 02 AUDIO\n INDEX 00 00:01:00\n INDEX 01 16:04:16\n')
            self.assertEqual(package.track_starts(cue), [0, 72316])

    def test_empty_iso(self):
        img = package.empty_iso(40)
        self.assertEqual(len(img), 40 * 2048)
        pvd = img[16 * 2048:17 * 2048]
        self.assertEqual(pvd[:6], b'\x01CD001')
        self.assertEqual(struct.unpack_from('<I', pvd, 80)[0], 40)
        self.assertEqual(struct.unpack_from('<I4xI', pvd, 156 + 2), (20, 2048))
        self.assertEqual(pvd[881], 1)
        self.assertEqual(img[17 * 2048:17 * 2048 + 6], b'\xffCD001')


if __name__ == '__main__':
    unittest.main()
