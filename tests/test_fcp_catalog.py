# SPDX-License-Identifier: GPL-3.0-or-later
"""Index of the Final Cut libraries' camera files: the timing an FxPlug sees -> the file and its as-shot values."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from slogmetaraw import camera, fcp_catalog  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = {
    '/m/A.MXF': {'fps': 25.0, 'start': 62342.36, 'duration': 279.88, 'values': {'camera': 'A'}},
    '/m/B.MXF': {'fps': 25.0, 'start': 62700.0, 'duration': 60.0, 'values': {'camera': 'B'}},
    '/m/C.MP4': {'fps': 30000 / 1001, 'start': 0.0, 'duration': 10.0, 'values': {'camera': 'C'}},
}


class CatalogTest(unittest.TestCase):
    def test_exact_start_and_duration(self):
        # values logged by the effect in Final Cut Pro 13 for C006C096 (FX6, 25p)
        self.assertEqual(fcp_catalog.match(FILES, 62342.36, 279.88, 0.04, 62386.32)[0], '/m/A.MXF')

    def test_trimmed_clip_found_by_the_frame_it_renders(self):
        self.assertEqual(fcp_catalog.match(FILES, 62710.0, 5.0, 0.04, 62712.0)[0], '/m/B.MXF')

    def test_other_frame_rate_never_matches(self):
        self.assertIsNone(fcp_catalog.match(FILES, 62342.36, 279.88, 1001 / 24000, 62386.32))

    def test_start_seconds_from_timecode(self):
        self.assertAlmostEqual(fcp_catalog.start_seconds({'start_tc': '17:19:02:09'}, 25.0), 62342.36)
        ntsc = 30000 / 1001
        self.assertAlmostEqual(fcp_catalog.start_seconds({'start_tc': '00:00:01:00'}, ntsc), 30 * 1001 / 30000)
        self.assertEqual(fcp_catalog.start_seconds({}, 25.0), 0.0)



class SameMenusAsResolve(unittest.TestCase):
    """The Final Cut effect keeps its own copy of the colour lists: an index must mean the same as in the Resolve node."""
    def test_spaces_and_curves(self):
        def text(*parts):
            with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
                return fh.read()
        swift, host = text('fcp', 'Sources', 'Plugin', 'DevelopEffect.swift'), text('fcp', 'Sources', 'Plugin', 'DevelopHost.mm')
        for name, count, codes in (('spaceNames', 'kSpaceCount', camera.SPACE_CODE), ('gammaNames', 'kGammaCount', camera.GAMMA_CODE)):
            names = re.findall(r'"([^"]+)"', re.search(r'let %s = \[(.*?)\]' % name, swift, re.S).group(1))
            self.assertEqual(names, sorted(codes, key=codes.get), name)
            self.assertEqual(int(re.search(r'%s = (\d+)' % count, host).group(1)), len(codes), count)


    @unittest.skipUnless(shutil.which('g++') or shutil.which('clang++'), 'nessun compilatore C++')
    def test_the_bridge_compiles_with_the_current_maths(self):
        """fcp/ is not built by the CI: a change of gen/DevelopMath.h broke it unseen. Foundation is stubbed."""
        plugin = os.path.join(ROOT, 'fcp', 'Sources', 'Plugin')
        with open(os.path.join(plugin, 'DevelopHost.mm'), encoding='utf-8') as fh:
            code = fh.read()
        code = re.sub(r'\[NSData dataWithBytes:.*?\];', '(NSData*)nullptr;', code).replace('#import', '#include')
        code = code.replace('"../../../ofx/', '"%s/ofx/' % ROOT.replace(os.sep, '/'))
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, 'Foundation'))
            with open(os.path.join(tmp, 'Foundation', 'Foundation.h'), 'w') as fh:
                fh.write('#pragma once\n#include <cstddef>\nstruct NSData {};\n')
            src = os.path.join(tmp, 'host.cpp')
            with open(src, 'w', encoding='utf-8') as fh:
                fh.write(code)
            run = subprocess.run([shutil.which('g++') or shutil.which('clang++'), '-std=c++17', '-w', '-fsyntax-only',
                                  '-I', tmp, '-I', plugin, src], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(run.returncode, 0, run.stdout.decode('utf-8', 'replace')[:2000])


if __name__ == '__main__':
    unittest.main()
