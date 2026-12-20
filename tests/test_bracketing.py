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
from model import bracket_local as BL  # noqa: E402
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

    def test_every_panel_setting_is_safe(self):
        """The panel has two controls, Letture and Scarto: each of their settings keeps the slope, grey and skin."""
        for readings in range(4):
            for tenth in range(10, 31):
                b = B.setup_step(readings, tenth / 10.0)
                pts = curve(b)
                for (e0, o0), (e1, o1) in zip(pts, pts[1:]):
                    self.assertGreaterEqual((o1 - o0) / (e1 - e0), B.MIN_SLOPE - 1e-6, (readings, tenth, e0))
                for e in (-1.0, 0.0, 1.3):
                    self.assertEqual(B.gain(e, b), 0.0)
        self.assertEqual(B.setup_step(3, 2.0)['s'], [4.0, 2.0, 0.0, -2.0, -4.0])
        self.assertEqual(B.setup_step(0, 9.0)['s'], [0.0, -3.0])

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



def slog3(stops):
    """S-Log3 code value of a grey `stops` over 18%."""
    return dm.encode1(0.18 * 2.0 ** stops, SLOG3)


class BracketLocal(unittest.TestCase):
    """The local fusion, on frames run through the CPU path of the plugin (--bracket-local)."""

    @classmethod
    def setUpClass(cls):
        cls.exe = test_bin('ofx_math_test')
        if not cls.exe:
            raise unittest.SkipTest('binari di test non compilabili qui')

    def frame(self, stops, amount, cell=0, readings=2, key=0, soft=0.0):
        """stops[y][x] of a grey frame -> output stops (luminance) and alpha per pixel."""
        h, w = len(stops), len(stops[0])
        lines = ['%d %d %r %d %d 4 2 -2 -4 %r %d' % (w, h, amount, cell, readings, soft, key)]
        for row in stops:
            for e in row:
                c = slog3(e)
                lines.append('%r %r %r 0.5' % (c, c, c))
        out = subprocess.run([self.exe, '--bracket-local'], input='\n'.join(lines) + '\n', capture_output=True,
                             text=True, check=True).stdout.split('\n')
        vals = [[float(v) for v in line.split()] for line in out if line.strip()]
        lum = [[math.log2(max(sum(vals[y * w + x][:3]) / 3.0, 1e-12) / 0.18) for x in range(w)] for y in range(h)]
        alpha = [[vals[y * w + x][3] for x in range(w)] for y in range(h)]
        return lum, alpha

    def test_at_zero_it_is_the_global_fusion(self):
        rnd = random.Random(4)
        stops = [[rnd.uniform(-9, 6) for _ in range(24)] for _ in range(12)]
        got, _ = self.frame(stops, 0.0)
        b = B.setup(2)
        for row, out in zip(stops, got):
            for e, o in zip(row, out):
                self.assertAlmostEqual(o, e + B.gain(e, b), delta=2e-4)

    def test_the_render_matches_the_model(self):
        rnd = random.Random(6)
        for cell in (0, 3):
            stops = [[rnd.uniform(-9, 6) if rnd.random() < 0.3 else -4 + 0.3 * x for x in range(30)]
                     for _ in range(14)]
            got, _ = self.frame(stops, 0.8, cell=cell)
            want = BL.fuse_frame(stops, 30, 14, 0.8, B.setup(2), cell=cell)
            for y in range(14):
                for x in range(30):
                    self.assertAlmostEqual(got[y][x], want[y][x], delta=2e-3, msg=(cell, x, y))

    def test_a_flat_area_gets_its_reading(self):
        """Far from any edge the local fusion reads the area, which is the pixel: same as the global one."""
        got, _ = self.frame([[-7.0] * 40 for _ in range(20)], 1.0)
        b = B.setup(2)
        for row in got:
            for o in row:
                self.assertAlmostEqual(o, -7.0 + B.gain(-7.0, b), delta=1e-3)

    def test_texture_in_the_shadows_keeps_more_contrast(self):
        """A fine pattern in the transition of the shadows: the global fusion compresses it, the local keeps it."""
        stops = [[-4.0 + (0.2 if (x + y) % 2 else -0.2) for x in range(40)] for y in range(20)]
        glob, _ = self.frame(stops, 0.0)
        loc, _ = self.frame(stops, 1.0)
        spread = lambda img: abs(img[10][20] - img[10][21])   # noqa: E731
        self.assertGreater(spread(loc), spread(glob) + 0.1)
        self.assertAlmostEqual(spread(loc), 0.4, delta=0.06)   # nearly the scene's own step

    def test_no_halo_across_a_strong_edge(self):
        """A dark room next to a bright window: a few cells from the edge both sides read as the global fusion."""
        stops = [[-6.0 if x < 30 else 4.0 for x in range(60)] for _ in range(30)]
        glob, _ = self.frame(stops, 0.0)
        loc, _ = self.frame(stops, 1.0)
        for x in list(range(0, 24)) + list(range(36, 60)):
            self.assertAlmostEqual(loc[15][x], glob[15][x], delta=0.05, msg=x)
        for x in range(60):   # and never more than the reach from it, even at the edge
            self.assertLessEqual(abs(loc[15][x] - glob[15][x]), 2.0 + 1e-6, x)

    def test_the_keys_still_share_every_pixel(self):
        rnd = random.Random(8)
        stops = [[rnd.uniform(-9, 6) for _ in range(20)] for _ in range(10)]
        total = None
        for key in (1, 2, 3):
            _, a = self.frame(stops, 0.7, key=key)
            total = a if total is None else [[t + v for t, v in zip(tr, ar)] for tr, ar in zip(total, a)]
        for row in total:
            for v in row:
                self.assertAlmostEqual(v, 1.0, delta=1e-5)


if __name__ == '__main__':
    unittest.main()
