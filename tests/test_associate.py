# SPDX-License-Identifier: GPL-3.0-or-later
"""Pairing clips without camera data (ProRes RAW, recorders) with the camera clip recorded at the same time."""
import os
import shutil
import struct
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))

from slogmetaraw import associate, extract  # noqa: E402
from clip_fixtures import _box, build_mp4  # noqa: E402
from test_cameras import trak, visual_entry  # noqa: E402
from test_prores_raw import frame  # noqa: E402


def item(key, role, tc=None, dur=10.0, wall=None, model='', serial='', fps=25.0, name=None):
    start = None
    if tc:
        h, m, s, f = (int(x) for x in tc.split(':'))
        start = h * 3600 + m * 60 + s + f / fps
    return {'key': key, 'name': name or key, 'path': '/' + key, 'folder': '/', 'role': role, 'fps': fps, 'tc': tc,
            'start': start, 'duration': dur, 'wall': wall, 'model': associate._model_key(model), 'serial': serial}


class Associate(unittest.TestCase):
    def test_timecode_wins_and_gives_the_offset(self):
        pairs, left = associate.associate([
            item('C0001', 'source', '10:00:00:00', 60, model='ILME-FX6V'),
            item('C0002', 'source', '10:05:00:00', 60, model='ILME-FX6V'),
            item('RAW_0001', 'target', '10:00:02:00', 30)])
        self.assertEqual(left, [])
        p = pairs[0]
        self.assertEqual((p['source'], p['method'], p['offset'], p['confidence']), ('C0001', 'timecode', 50.0, 'alta'))

    def test_the_model_tells_two_cameras_on_the_same_timecode_apart(self):
        cams = [item('FX30', 'source', '10:00:00:00', 60, model='ILME-FX30'),
                item('FX6', 'source', '10:00:00:00', 60, model='ILME-FX6V')]
        pairs, _ = associate.associate(cams + [item('RAW', 'target', '10:00:01:00', 20, model='FX6')])
        self.assertEqual((pairs[0]['source'], pairs[0]['confidence']), ('FX6', 'alta'))
        pairs, _ = associate.associate(cams + [item('RAW', 'target', '10:00:01:00', 20)])
        self.assertEqual(pairs[0]['confidence'], 'media')   # nothing names the camera: two candidates
        self.assertIn('altre candidate', pairs[0]['note'])

    def test_file_times_when_there_is_no_common_timecode(self):
        pairs, _ = associate.associate([item('C1', 'source', dur=60, wall=1000.0),
                                        item('R1', 'target', dur=40, wall=1004.0)])
        self.assertEqual((pairs[0]['method'], pairs[0]['confidence'], pairs[0]['offset']), ('orario', 'media', 100.0))

    def test_order_in_the_day_as_last_resort(self):
        pairs, left = associate.associate([item('C2', 'source'), item('C1', 'source'),
                                           item('A002', 'target'), item('A001', 'target')])
        self.assertEqual(sorted((p['target'], p['source'], p['confidence']) for p in pairs),
                         [('A001', 'C1', 'bassa'), ('A002', 'C2', 'bassa')])
        _, left = associate.associate([item('C1', 'source'), item('A001', 'target'), item('A002', 'target')])
        self.assertEqual(sorted(left), ['A001', 'A002'])   # counts differ: nothing guessed

    def test_other_day_or_other_serial_never_pairs(self):
        far = item('R', 'target', '10:00:00:00', 10, wall=0.0)
        _, left = associate.associate([item('C', 'source', '10:00:00:00', 10, wall=86400.0 * 3), far])
        self.assertEqual(left, ['R'])
        _, left = associate.associate([item('C', 'source', '10:00:00:00', 10, serial='1'),
                                       item('R', 'target', '10:00:00:00', 10, serial='2')])
        self.assertEqual(left, ['R'])

    def test_dates_as_cameras_write_them(self):
        self.assertEqual(associate.wall_seconds('1970-01-01T01:00:00+0100'), 0.0)
        self.assertEqual(associate.wall_seconds('1970-01-01T00:00:10Z'), 10.0)
        self.assertEqual(associate.wall_seconds('2026-11-21T20:42:57+01:00'),
                         associate.wall_seconds('2026-11-21T19:42:57Z'))
        self.assertIsNone(associate.wall_seconds('ieri'))


class FromFiles(unittest.TestCase):
    """A Sony clip and an Atomos ProRes RAW with its QuickTime timecode track, read from disk."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_raw_recording_finds_its_sony_clip(self):
        sony = os.path.join(self.dir, 'C0001.MP4')
        build_mp4(sony, frames=250)                      # 10:00:00:00, 10 s at 25p
        frames = [frame() for _ in range(100)]
        tc_sample = struct.pack('>I', 10 * 3600 * 25 + 25)   # 10:00:01:00
        ftyp = _box(b'ftyp', b'qt  \0\0\0\0qt  ')
        start = len(ftyp) + 8
        offsets = [start + i * len(frames[0]) for i in range(len(frames))]
        tc_off = start + sum(len(f) for f in frames)
        tmcd = _box(b'tmcd', b'\0' * 6 + struct.pack('>H', 1) + b'\0' * 4 + struct.pack('>IIIBB', 0, 25, 1, 25, 0))
        moov = _box(b'moov', trak(b'vide', visual_entry(b'aprn', b''), frames, offsets)
                    + trak(b'tmcd', tmcd, [tc_sample], [tc_off]))
        raw = os.path.join(self.dir, 'RAW_0001.MOV')
        with open(raw, 'wb') as fh:
            fh.write(ftyp + _box(b'mdat', b''.join(frames) + tc_sample) + moov)
        r_raw, r_sony = extract.read_clip(raw, max_samples=4), extract.read_clip(sony, max_samples=4)
        self.assertEqual(r_raw['meta']['start_tc'], '10:00:01:00')
        pairs, left = associate.associate([associate.facts('raw', r_raw), associate.facts('sony', r_sony)])
        self.assertEqual((pairs[0]['source'], pairs[0]['method'], pairs[0]['offset']), ('sony', 'timecode', 25.0))


if __name__ == '__main__':
    unittest.main()
