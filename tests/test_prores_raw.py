# SPDX-License-Identifier: GPL-3.0-or-later
"""ProRes RAW: synthetic MOV files whose frames carry the header laid out as FFmpeg's prores_raw decoder and Apple's
CVProResRawMetadata describe it (no real clip has been read yet: docs/PRORES_RAW.md)."""
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))

from slogmetaraw import camera, datalevel, extract, plugin_cache, prores_raw, resolve_io  # noqa: E402
from clip_fixtures import _box, build_mp4  # noqa: E402
from test_cameras import BLACKMAGIC_KEYS, keys_meta, trak, visual_entry  # noqa: E402

MATRIX = (0.6, 0.25, 0.1, 0.25, 0.75, 0.0, 0.0, 0.05, 1.0)


def psim(key, payload):
    k = key.encode()
    return struct.pack('>I', 9 + len(k) + len(payload)) + b'psim' + bytes([len(k)]) + k + payload


def frame(vendor=b'atm0', version=0, cct=5600, gain=1.0, wb=(2.0, 1.5), curve=None, ext=b'', size=(4264, 2408),
          crop=(4, 4, 2, 2)):
    flags = (2 << 1) | (16 if curve else 0)
    body = (b'\0' + bytes([version]) + vendor + struct.pack('>HH', *size) + bytes(crop) + struct.pack('>H', 0)
            + struct.pack('>H', 4095 - 256) + struct.pack('>ff', *wb) + struct.pack('>9f', *MATRIX)
            + struct.pack('>f', gain) + struct.pack('>HH', cct, flags))
    if curve:
        body += struct.pack('>8H', *curve)
    body += ext
    head = b'prrf' + struct.pack('>H', len(body) + 2) + body + b'\0' * 64   # tile data follows the header
    return struct.pack('>I', len(head) + 4) + head


class ProResRaw(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def mov(self, name, frames, fourcc=b'aprh', keys=None, entry_children=b''):
        ftyp = _box(b'ftyp', b'qt  \0\0\0\0qt  ')
        start = len(ftyp) + 8
        offsets, pos = [], start
        for s in frames:
            offsets.append(pos)
            pos += len(s)
        moov = _box(b'moov', trak(b'vide', visual_entry(fourcc, entry_children), frames, offsets)
                    + (keys_meta(keys) if keys else b''))
        path = os.path.join(self.dir, name)
        with open(path, 'wb') as fh:
            fh.write(ftyp + _box(b'mdat', b''.join(frames)) + moov)
        return path

    def test_header_fields(self):
        h = prores_raw.parse_header(frame(curve=[0, 600, 1200, 2400, 4800, 9600, 19200, 38400],
                                          version=1, vendor=b'apl0', ext=psim('ISO', struct.pack('>i', 800))))
        self.assertEqual((h['version'], h['vendor'], h['width'], h['height'], h['crop'], h['bayer']),
                         (1, 'apl0', 4264, 2408, (4, 4, 2, 2), 'RGGB'))
        self.assertEqual((h['white_level'], h['cct'], h['curve'][1]), (4095, 5600, 600))
        self.assertAlmostEqual(h['matrix'][4], 0.75)
        self.assertEqual(h['extensions'], {'ISO': '800'})
        self.assertIsNone(prores_raw.parse_header(b'\0' * 200))

    def test_atomos_recording_of_an_fx6(self):
        frames = [frame(cct=5600 if i < 10 else 4300, gain=2.0) for i in range(30)]
        r = extract.read_clip(self.mov('FX6_RAW.MOV', frames, keys={'com.apple.proapps.manufacturer': 'Sony',
                                                                   'com.apple.proapps.modelname': 'ILME-FX6'}))
        m = r['meta']
        self.assertEqual((m['manufacturer'], m['model'], m['raw_format'], m['raw_recorder']),
                         ('Sony', 'ILME-FX6', 'ProRes RAW HQ', 'Atomos'))
        self.assertEqual((m['raw_active'], m['raw_exposure_ev'], m['white_balance_k']), ('4256 x 2404', 1.0, 5600))
        self.assertEqual(r['changes']['white_balance_k']['last'], 4300)   # sampled across the clip
        self.assertEqual((camera.camera_space(m), m['profile_source']), (('Rec.2020', 'Linear'), 'raw'))
        self.assertIsNone(datalevel.required_level(m)[0])                 # Resolve develops it in float
        rec = plugin_cache._record(r)
        self.assertEqual((rec['camera_found'], rec['noise_codec'], rec['cam_gamma'], rec['level_fix']),
                         (1, 'raw', camera.GAMMA_CODE['Linear'], 0))
        self.assertIn('RAW to Log = Nessuno', rec['color'])
        self.assertIn('guadagno RAW +1.00 EV', rec['exposure'])
        self.assertTrue(any(title == 'PRORES RAW' for title, _ in r['sections']))
        self.assertIn('in Resolve: RAW to Log = Nessuno', resolve_io.notes_block(r))

    def test_iphone_with_blackmagic_camera_keeps_the_recorded_profile_as_a_hint(self):
        logs = _box(b'logs', b'com.apple.apple-wide-gamut.apple-log')
        r = extract.read_clip(self.mov('A001.mov', [frame(vendor=b'apl0', version=1, cct=4100)] * 3,
                                       keys=BLACKMAGIC_KEYS, entry_children=logs))
        m = r['meta']
        self.assertEqual((m['manufacturer'], m['iso'], m['white_balance_k']), ('Apple', 200, 4100))   # header CCT
        self.assertEqual(m['raw_log_hint'], 'Apple Wide Gamut/Apple Log')
        self.assertEqual(camera.camera_space(m), ('Rec.2020', 'Linear'))

    def test_a_recorder_file_without_camera_keys_still_drives_the_node(self):
        r = extract.read_clip(self.mov('RAW_0001.MOV', [frame(cct=0)], fourcc=b'aprn'))
        rec = plugin_cache._record(r)
        self.assertEqual((rec['camera_found'], rec['camera_name'], rec['wb_estimated']),
                         (1, 'ProRes RAW · Atomos', 1))

    def test_unreadable_header_is_reported(self):
        r = extract.read_clip(self.mov('BAD.MOV', [b'\0' * 200]))
        self.assertEqual((r['meta']['raw_format'], r['meta']['profile_source']), ('ProRes RAW HQ', 'raw'))
        self.assertTrue(any('intestazione' in w for w in r['warnings']))

    def test_sony_values_copied_onto_a_prores_raw_keep_its_development(self):
        sony = os.path.join(self.dir, 'C0001.MP4')
        build_mp4(sony, frames=10)
        result = extract.read_clip(sony, max_samples=4)
        target_path = self.mov('RAW_0002.MOV', [frame(cct=5000)] * 3)
        clip = mock.Mock()
        clip.GetClipProperty.side_effect = lambda k: target_path if k == 'File Path' else ''
        clip.GetMetadata.return_value = {}
        clip.SetMetadata.return_value = True
        with mock.patch.object(plugin_cache, 'CACHE_DIR', os.path.join(self.dir, 'cache')):
            resolve_io.apply_copy(clip, result, 'C0001.MP4')
            with open(plugin_cache.cache_path(target_path), encoding='utf-8') as fh:
                rec = json.load(fh)
        self.assertEqual((rec['cam_gamma'], rec['cam_space'], rec['shot_temp'], rec['shot_ei']),
                         (camera.GAMMA_CODE['Linear'], camera.SPACE_CODE['Rec.2020'], 5000, 3200))
        self.assertIn('camera: S-Gamut3.Cine/S-Log3', rec['color'])


if __name__ == '__main__':
    unittest.main()
