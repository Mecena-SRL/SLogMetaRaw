# SPDX-License-Identifier: GPL-3.0-or-later
"""Bracketing (math/Bracket.h): the C++ matches tests/model/bracket.py, and no slider can break the picture."""
import math
import os
import random
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
import develop_model as dm  # noqa: E402
from model import bracket as B  # noqa: E402
from plugin_build import test_bin  # noqa: E402

SLOG3, SGAMUT3_CINE, LINEAR, REC709 = 9, 8, 1, 1


def random_panel(rnd):
    return dict(readings=rnd.randrange(4), deep=rnd.uniform(0, 6), shadows=rnd.uniform(0, 4),
                lights=rnd.uniform(-4, 0), extreme=rnd.uniform(-6, 0), soft=rnd.uniform(0, 1))


def curve(b, lo=-16.0, hi=16.0, n=3200):
    """(scene stops, output stops) of the fusion on a grey ramp."""
    pts = []
    for i in range(n + 1):
        e = lo + (hi - lo) * i / n
        pts.append((e, e + B.gain(e, b)))
    return pts


class BracketModel(unittest.TestCase):
    def test_no_panel_inverts_or_flattens_the_picture(self):
        """Whatever the sliders say, the output rises with the scene with a slope of at least 30%."""
        rnd = random.Random(3)
        panels = [random_panel(rnd) for _ in range(300)]
        panels += [dict(readings=3, deep=6, shadows=4, lights=-4, extreme=-6, soft=0.0),
                   dict(readings=2, shadows=4, lights=-4, soft=0.0), dict(readings=2, shadows=0, lights=0)]
        for panel in panels:
            pts = curve(B.setup(**panel))
            for (e0, o0), (e1, o1) in zip(pts, pts[1:]):
                self.assertGreaterEqual((o1 - o0) / (e1 - e0), B.MIN_SLOPE - 1e-6, (panel, e0))

    def test_grey_and_skin_stay_on_the_nodes_EI(self):
        rnd = random.Random(5)
        for _ in range(200):
            b = B.setup(**random_panel(rnd))
            for e in (-1.0, -0.5, 0.0, 0.5, 1.0, 1.3):
                self.assertEqual(B.gain(e, b), 0.0, e)

    def test_each_zone_takes_its_reading_whole(self):
        """Far from grey the gain is the reading's own stops: the zone keeps its contrast."""
        b = B.setup(readings=2, shadows=2, lights=-2)
        self.assertAlmostEqual(B.gain(-12, b), 2.0)
        self.assertAlmostEqual(B.gain(12, b), -2.0)
        b = B.setup(readings=3, deep=4, shadows=2, lights=-2, extreme=-4)
        self.assertAlmostEqual(B.gain(-20, b), 4.0)
        self.assertAlmostEqual(B.gain(20, b), -4.0)

    def test_the_key_zones_share_every_pixel(self):
        """Ombre + Medio + Luci = 1 everywhere: the masks of a 3-reading fusion tile the picture."""
        for readings in range(4):
            bs = [B.setup(readings=readings, key=k) for k in (1, 2, 3)]
            for i in range(-64, 65):
                e = i / 4.0
                total = sum(B.alpha([0, 0.18 * 2 ** e, 0], 1.0, b) for b in bs)
                self.assertAlmostEqual(total, 1.0, msg=(readings, e))

    def test_a_missing_side_keys_nothing(self):
        b = B.setup(readings=0, key=1)   # medio + luci: no shadow reading
        self.assertEqual(B.alpha([0, 0.001, 0], 0.7, b), 0.0)
        self.assertEqual(B.alpha([0, 0.001, 0], 0.7, B.setup(readings=0, key=0)), 0.7)


class BracketCpp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = test_bin('ofx_math_test')
        if not cls.exe:
            raise unittest.SkipTest('binari di test non compilabili qui')

    def run_cases(self, rows):
        out = subprocess.run([self.exe, '--bracket'], input='\n'.join(rows) + '\n', capture_output=True, text=True,
                             check=True).stdout
        return [[float(x) for x in line.split()] for line in out.splitlines()]

    def test_the_render_matches_the_model(self):
        """Fusion, Key and the false colour of each reading, from S-Log3 to S-Log3, Rec.709 and linear."""
        rnd = random.Random(8)
        rows, want = [], []
        for out_space, out_gamma in ((SGAMUT3_CINE, SLOG3), (REC709, 5), (0, 0), (SGAMUT3_CINE, LINEAR)):
            for _ in range(40):
                panel = random_panel(rnd)
                key, fc = rnd.randrange(4), rnd.choice([-1, -1, 0, 1, 2, 3, 4])
                rgb = [rnd.uniform(0.0, 0.95) for _ in range(3)]
                a = rnd.random()
                b = B.setup(key=key, fc=fc, **panel)
                rows.append(' '.join(repr(v) for v in rgb + [a, SGAMUT3_CINE, SLOG3, out_space, out_gamma]
                                     + [panel['readings'], panel['deep'], panel['shadows'], panel['lights'],
                                        panel['extreme'], panel['soft'], key, fc]))
                o = dm.develop(rgb, SGAMUT3_CINE, SLOG3, out_space=out_space, out_gamma=out_gamma, bracket=b)
                xyz = self.scene(rgb)
                want.append(o + [B.alpha(xyz, a, b)])
        got = self.run_cases(rows)
        self.assertEqual(len(got), len(want))
        for g, w, row in zip(got, want, rows):
            for x, y in zip(g, w):
                self.assertAlmostEqual(x, y, delta=5e-5, msg=row)

    @staticmethod
    def scene(rgb):
        lin = [dm.decode1(c, SLOG3) for c in rgb]
        return dm.mul(dm.MATS[SGAMUT3_CINE][0], lin)

    def test_off_and_on_agree_on_grey_and_skin(self):
        """Bracketing on: grey and skin come out as without it, the shadows open, the lights come down."""
        enc = lambda y: dm.encode1(y, SLOG3)   # noqa: E731
        rows = []
        for y in (0.18, 0.18 * 2 ** 0.9, 0.18 * 2 ** -8, 0.18 * 2 ** 6):
            c = enc(y)
            rows.append('%r %r %r 1 %d %d %d %d 2 4 2 -2 -4 0 0 -1' % (c, c, c, SGAMUT3_CINE, SLOG3, SGAMUT3_CINE,
                                                                        LINEAR))
        grey, skin, dark, bright = [g[1] for g in self.run_cases(rows)]
        self.assertAlmostEqual(grey, 0.18, delta=1e-5)
        self.assertAlmostEqual(skin, 0.18 * 2 ** 0.9, delta=1e-5)
        self.assertGreater(dark, 0.18 * 2 ** -8 * 3.5)    # +2 stops, nearly whole that deep
        self.assertLess(bright, 0.18 * 2 ** 6 / 2.5)

    def test_without_a_key_the_alpha_passes_through(self):
        got = self.run_cases(['0.4 0.4 0.4 0.25 %d %d %d %d 2 4 2 -2 -4 0 0 -1' % (SGAMUT3_CINE, SLOG3, REC709, 5)])
        self.assertEqual(got[0][3], 0.25)


if __name__ == '__main__':
    unittest.main()
