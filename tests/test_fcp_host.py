"""Final Cut Pro effect (fcp/): the parts that can drift from the Resolve node without anybody building it.

The FxPlug itself needs Xcode and Apple's SDK. Its panel -> DevelopParams step is plain C++ (DevelopBuild.h), so it is
built here against the current maths, and the menus of the Swift panel are compared with those of the OpenFX plugin."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, 'fcp', 'Sources', 'Plugin')

MAIN = r'''
#include <cstdio>
#include "DevelopBuild.h"
int main() {
    printf("size %d\n", (int)sizeof(DevelopParams));
    LMRDevelopControls c = LMRDevelopControls();
    c.shotEI = c.ei = 800; c.shotTemp = c.temp = 5600;
    c.inSpace = 8; c.inGamma = 9; c.outSpace = c.outGamma = -1; c.projSpace = 1; c.projGamma = 3;
    const float grey = 420.0f / 1023.0f;   // S-Log3, 18% grey
    for (int r = 0; r <= 5; ++r) {
        c.rendering = r; c.outGamma = r ? 5 : -1;   // a rendering turns Rec.709 (camera OETF) into Gamma 2.4
        const DevelopParams p = lmr_build_params(&c);
        const SMf3 o = sm_develop(smf3(grey, grey, grey), p);
        printf("out %d %d %.6f %.6f %.6f\n", p.outSpace, p.outGamma, o.x, o.y, o.z);
    }
    c.rendering = 0; c.outGamma = -1; c.ei = 1600;
    const DevelopParams p = lmr_build_params(&c);
    printf("ei %.6f\n", sm_develop(smf3(grey, grey, grey), p).x);
}
'''


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


def names(text, start, end):
    i = text.index(start) + len(start)
    return re.findall(r'"([^"]*)"', text[i:text.index(end, i)])


class FcpHostTest(unittest.TestCase):
    def test_menus_match_the_openfx_plugin(self):
        swift = read('fcp', 'Sources', 'Plugin', 'DevelopEffect.swift')
        cpp = read('ofx', 'SLogMetaRaw', 'src', 'common', 'ColourSpaces.cpp')
        build = read('fcp', 'Sources', 'Plugin', 'DevelopBuild.h')
        spaces = names(cpp, 'kSpaceNames[kSpaceCount] = {', '}')
        gammas = names(cpp, 'kGammaNames[kGammaNameCount] = {', '}')
        self.assertEqual(gammas.pop(), 'Cineon')   # internal, never in a menu
        self.assertEqual(names(swift, 'let spaceNames = [', ']'), spaces)
        self.assertEqual(names(swift, 'let gammaNames = [', ']'), gammas)
        self.assertIn('kSpaceCount = %d;' % len(spaces), build)
        self.assertIn('kGammaCount = %d;' % len(gammas), build)

    def test_panel_builds_against_the_current_maths(self):
        cxx = shutil.which('c++') or shutil.which('g++') or shutil.which('clang++')
        if not cxx:
            self.skipTest('no C++ compiler on the PATH')
        with tempfile.TemporaryDirectory() as d:
            src, exe = os.path.join(d, 'main.cpp'), os.path.join(d, 'host.exe')
            with open(src, 'w') as f:
                f.write(MAIN)
            r = subprocess.run([cxx, '-std=c++17', '-I', PLUGIN, src, '-o', exe], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, universal_newlines=True)
            self.assertEqual(r.returncode, 0, r.stdout[-3000:])
            out = subprocess.run([exe], stdout=subprocess.PIPE, universal_newlines=True, check=True).stdout.split('\n')
        self.assertLessEqual(int(out[0].split()[1]), 4096)   # Metal's limit for setFragmentBytes
        rows = [line.split() for line in out if line.startswith('out')]
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertEqual(row[1:3], ['1', '3'])           # Rec.709 / Gamma 2.4
            r, g, b = map(float, row[3:])
            self.assertLess(max(r, g, b) - min(r, g, b), 2e-3)
            self.assertTrue(0.25 < g < 0.6, row)
        self.assertAlmostEqual(float(rows[0][4]), 0.18 ** (1 / 2.4), delta=1e-3)
        ei = float(next(line for line in out if line.startswith('ei')).split()[1])
        self.assertAlmostEqual(ei, 0.36 ** (1 / 2.4), delta=2e-3)   # EI doubled: one stop up

    @unittest.skipUnless(sys.platform == 'darwin', 'Objective-C++ needs macOS')
    def test_objective_c_face_compiles(self):
        r = subprocess.run(['xcrun', 'clang++', '-std=c++17', '-fobjc-arc', '-fsyntax-only',
                            os.path.join(PLUGIN, 'DevelopHost.mm')], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:])


if __name__ == '__main__':
    unittest.main()
