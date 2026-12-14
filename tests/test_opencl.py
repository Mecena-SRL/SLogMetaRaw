# SPDX-License-Identifier: GPL-3.0-or-later
"""The OpenCL kernel of the Develop node (Windows/Linux, compiled at runtime as in Resolve) matches the CPU path.

Runs on the first OpenCL device found: in CI PoCL, an OpenCL implementation on the CPU (`pocl-opencl-icd`)."""
import os
import subprocess
import unittest

from plugin_build import test_bin

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class OpenCL(unittest.TestCase):
    def test_kernel_matches_cpu(self):
        exe = test_bin('opencl_test')
        if not exe:
            self.skipTest('binari di test non compilabili qui (o macOS: lì si usa Metal)')
        res = subprocess.run([exe], capture_output=True, text=True, timeout=600)
        out = res.stdout.strip()
        if out.startswith('NO_DEVICE'):
            if os.environ.get('SLOGMETARAW_REQUIRE_OPENCL') == '1':
                self.fail('nessun dispositivo OpenCL, ma la CI lo richiede: ' + out)
            self.skipTest('nessun dispositivo OpenCL: ' + out)
        self.assertEqual(res.returncode, 0, out + res.stderr)
        fields = out.split()
        self.assertEqual(fields[0], 'MAXDIFF', out)
        self.assertLess(float(fields[1]), 2e-4)
        self.assertEqual(float(fields[3]), 0.0, 'il kernel OpenCL contrae a*b+c in una FMA')

    def test_source_is_opencl_c(self):
        """gen/OpenCLSource.inc is current and carries what OpenCL C 1.2 needs (no contraction, struct typedefs)."""
        with open(os.path.join(ROOT, 'ofx', 'SLogMetaRaw', 'gen', 'OpenCLSource.inc'), encoding='utf-8') as fh:
            src = fh.read()
        self.assertIn('kOpenCLPrelude', src)
        self.assertIn('kOpenCLDevelop', src)
        self.assertIn('#pragma OPENCL FP_CONTRACT OFF', src)
        self.assertIn('typedef struct DevelopParams DevelopParams;', src)


if __name__ == '__main__':
    unittest.main()
