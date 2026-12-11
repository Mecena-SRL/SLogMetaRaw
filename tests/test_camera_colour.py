# SPDX-License-Identifier: GPL-3.0-or-later
"""Colori misurati: the fit of tools/camera_colour.py, the measured profiles and their generated table."""
import os
import random
import struct
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import build_math  # noqa: E402
import camera_colour as cc  # noqa: E402
from gamut_matrices import matrices, mm, mv  # noqa: E402

D65 = cc.xyy_xyz(cc.D65 + (1.0,))


def white_preserving(rows):
    rows = [list(r) for r in rows]
    for r, w in zip(rows, D65):
        r[2] = (w - r[0] * D65[0] - r[1] * D65[1]) / D65[2]
    return rows


class Fit(unittest.TestCase):
    def test_de2000_matches_the_published_test_pairs(self):
        """Sharma, Wu, Dalal 2005, table 1: pairs 1, 7, 17 and 25."""
        pairs = (((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425), ((50, 0, 0), (50, -1, 2), 2.3669),
                 ((50, 2.5, 0), (73, 25, -18), 27.1492), ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387),
                                                          1.2644))
        for a, b, de in pairs:
            self.assertAlmostEqual(cc.de2000(a, b), de, places=4)

    def test_a_camera_off_by_a_matrix_is_measured_back_to_the_chart(self):
        """A chart seen through a known white-preserving error, at any exposure and white: the fit undoes the error."""
        ref = cc.reference_xyz()
        rnd = random.Random(3)
        for _ in range(5):
            err = white_preserving([[1 + rnd.uniform(-0.1, 0.1), rnd.uniform(-0.1, 0.1), 0],
                                    [rnd.uniform(-0.1, 0.1), 1 + rnd.uniform(-0.1, 0.1), 0],
                                    [rnd.uniform(-0.1, 0.1), rnd.uniform(-0.1, 0.1), 0]])
            gain = [rnd.uniform(0.4, 0.8) * g for g in (1, rnd.uniform(0.95, 1.05), rnd.uniform(0.95, 1.05))]
            seen = [[g * v for g, v in zip(gain, mv(err, c))] for c in ref]
            entry = cc.measure([mv(matrices()[cc.AP0][2], c) for c in seen], 5600)
            self.assertLess(entry['de_after'], 0.15, entry)
            self.assertGreater(entry['de_before'], entry['de_after'])

    def test_the_fit_keeps_white(self):
        rnd = random.Random(5)
        ref = cc.reference_xyz()
        measured = [[v * rnd.uniform(0.9, 1.1) for v in c] for c in ref]
        for got, want in zip(mv(cc.fit(measured, ref), D65), D65):
            self.assertAlmostEqual(got, want, places=9)

    def test_the_matrix_moves_in_mired_between_the_lights_and_holds_past_them(self):
        p = {'measures': [{'kelvin': 3200, 'matrix': [[2, 0, 0], [0, 2, 0], [0, 0, 2]]},
                          {'kelvin': 5600, 'matrix': [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}]}
        mid = 1e6 / ((1e6 / 3200 + 1e6 / 5600) / 2)
        for k, want in ((9000, 1), (5600, 1), (mid, 1.5), (3200, 2), (2000, 2)):
            self.assertAlmostEqual(cc.matrix_for(p, k)[0][0], want, places=9)

    def test_the_still_is_sampled_inside_each_patch(self):
        """A 16-bit TIFF of a synthetic chart, patches at their place: each one read back, its own value."""
        w, h = 120, 80
        value = lambda col, row: [(row * 6 + col + 1) / 30.0, 0.5, 0.25]  # noqa: E731
        px = []
        for y in range(h):
            for x in range(w):
                px += [int(round(v * 65535)) for v in value(x * 6 // w, y * 4 // h)]
        ifd = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, 3, 0), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, 0),
               (277, 3, 1, 3), (279, 4, 1, 2 * len(px)), (284, 3, 1, 1)]
        bps_at, data_at = 8 + 2 + 12 * len(ifd) + 4, 8 + 2 + 12 * len(ifd) + 4 + 6
        ifd = [(t, ty, n, bps_at if t == 258 else data_at if t == 273 else v) for t, ty, n, v in ifd]
        blob = b'II*\x00' + struct.pack('<I', 8) + struct.pack('<H', len(ifd))
        for t, ty, n, v in ifd:
            blob += struct.pack('<HHI', t, ty, n) + (struct.pack('<HH', v, 0) if ty == 3 and n == 1
                                                      else struct.pack('<I', v))
        blob += b'\x00' * 4 + struct.pack('<HHH', 16, 16, 16) + struct.pack('<%dH' % len(px), *px)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'carta.tif')
            with open(path, 'wb') as fh:
                fh.write(blob)
            _w, _h, pixel = cc.read_tiff16(path)
            patches = cc.chart_patches(pixel, [(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)])
        for i, got in enumerate(patches):
            for g, want in zip(got, value(i % 6, i // 6)):
                self.assertAlmostEqual(g, want, places=4)


class Profiles(unittest.TestCase):
    def test_only_measured_cameras_with_sound_matrices(self):
        """Each profile: a camera model, a camera gamut, a source, measures that keep white and lower the error."""
        seen = set()
        for p in cc.PROFILES:
            key = (p['model'], p['gamut'])
            self.assertNotIn(key, seen)
            seen.add(key)
            self.assertTrue(p['model'] and p['source'])
            self.assertTrue(6 <= p['gamut'] < len(matrices()), p)
            kelvins = [e['kelvin'] for e in p['measures']]
            self.assertEqual(len(set(kelvins)), len(kelvins))
            for e in p['measures']:
                self.assertTrue(1500 <= e['kelvin'] <= 12000)
                self.assertLess(e['de_after'], e['de_before'])
                for got, want in zip(mv(e['matrix'], D65), D65):
                    self.assertAlmostEqual(got, want, places=4)

    def test_the_generated_table_is_up_to_date(self):
        with open(os.path.join(ROOT, 'ofx', 'SLogMetaRaw', 'gen', 'CameraColour.h'), encoding='utf-8') as fh:
            self.assertEqual(fh.read(), build_math.camera_colour_header(),
                             'gen/CameraColour.h: python3 tools/build_math.py')
        self.assertIn('kCameraProfileCount = %d;' % len(cc.PROFILES), build_math.camera_colour_header())


if __name__ == '__main__':
    unittest.main()
