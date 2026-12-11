# SPDX-License-Identifier: GPL-3.0-or-later
"""Apple ProRes RAW (QuickTime 'aprn' / 'aprh'): what each frame says about the sensor and the as-shot development.

Every frame starts with a header (layout from FFmpeg's prores_raw decoder and Apple's CVProResRawMetadata):

    u32 frame size, 'prrf', u16 header size (counts itself), then the body:
    u8 reserved, u8 version (0 recorders, 1 iPhone 17), 4 bytes vendor ('atm0' Atomos, 'apl0' Apple, 'peac' Panasonic),
    u16 width, u16 height, u8 crop left/right/top/bottom, u16 Bayer pattern (low 2 bits),
    u16 sensel range (white level = range + 256; black is fixed at 256),
    f32 white balance red factor, f32 blue factor, 9 x f32 camera RGB -> CIE XYZ (D65) matrix, row-major,
    f32 gain after the matrix, u16 white balance CCT in kelvin (0 = unknown), u16 flags
    (bit 0: 64-byte quantization matrix follows, bits 1-3: tile alignment, bit 4: 8 x u16 linearization curve follows).

Bytes left in the header after these are kept as extensions: Apple names them 'psim' items
(u32 size, 'psim', Pascal string key, payload). Where a recorder puts them is not documented; they are listed as read.

The header carries no ISO and no log curve. Resolve develops the RAW before any node: what a node receives is the
choice of the Camera Raw panel (RAW to Log), not the camera's recorded profile.
"""
import math
import struct

FOURCCS = {'aprn': 'ProRes RAW', 'aprh': 'ProRes RAW HQ'}
VENDORS = {'atm0': 'Atomos', 'apl0': 'Apple', 'peac': 'Panasonic'}
BAYER = ('RGGB', 'GRBG', 'GBRG', 'BGGR')
BLACK_LEVEL = 256
FIXED_BODY = 70
HEADER_READ = 4096          # bytes read per frame: the header is about 70-230 bytes
EXT_MAX = 32                # extension items kept per frame
# What the node assumes Resolve hands over: RAW to Log = None, Apple's standard conversion (scene-linear Rec.2020)
NODE_GAMMA, NODE_PRIMARIES = 'Linear', 'Rec.2020'


def is_prores_raw(fourcc):
    return (fourcc or '') in FOURCCS


def _f32(b, pos):
    v = struct.unpack_from('>f', b, pos)[0]
    return v if math.isfinite(v) else None


def _text(raw):
    """A payload as text when it is printable, else its numbers or its size."""
    s = raw.rstrip(b'\0')
    try:
        t = s.decode('utf-8')
        if t and all(c.isprintable() for c in t):
            return t
    except UnicodeDecodeError:
        pass
    if len(raw) == 4:
        f = struct.unpack('>f', raw)[0]
        i = struct.unpack('>i', raw)[0]
        return '%d' % i if abs(i) < 1 << 20 else ('%g' % f if math.isfinite(f) else raw.hex())
    if len(raw) == 2:
        return '%d' % struct.unpack('>H', raw)[0]
    return raw.hex() if len(raw) <= 16 else '%d byte' % len(raw)


def extensions(b):
    """'psim' items in the bytes after the known header fields: {key: printable value}."""
    out, pos = {}, 0
    while pos + 9 <= len(b) and len(out) < EXT_MAX:
        size = struct.unpack_from('>I', b, pos)[0]
        if size < 9 or pos + size > len(b) or b[pos + 4:pos + 8] != b'psim':
            break
        n = b[pos + 8]
        if 9 + n > size:
            break
        key = b[pos + 9:pos + 9 + n].decode('latin1')
        out[key] = _text(b[pos + 9 + n:pos + size])
        pos += size
    return out


def parse_header(sample):
    """The frame header of one sample, None when the bytes are not a ProRes RAW frame."""
    if len(sample) < 10 + FIXED_BODY or sample[4:8] != b'prrf':
        return None
    hsize = struct.unpack_from('>H', sample, 8)[0]
    if hsize < FIXED_BODY + 2:
        return None
    body = sample[10:10 + hsize - 2]
    if len(body) < FIXED_BODY:
        return None
    version = body[1]
    width, height = struct.unpack_from('>HH', body, 6)
    if version > 1 or not width or not height:
        return None
    crop = tuple(body[10:14])
    bayer = struct.unpack_from('>H', body, 14)[0] & 3
    white = struct.unpack_from('>H', body, 16)[0] + BLACK_LEVEL
    matrix = [_f32(body, 26 + 4 * i) for i in range(9)]
    cct, flags = struct.unpack_from('>HH', body, 66)
    pos = FIXED_BODY + (64 if flags & 1 else 0)
    curve = None
    if (flags >> 4) & 1 and len(body) >= pos + 16:
        curve = list(struct.unpack_from('>8H', body, pos))
        pos += 16
    h = {
        'version': version,
        'vendor': body[2:6].decode('latin1'),
        'width': width, 'height': height,
        'crop': crop,     # left, right, top, bottom: sensels to discard after the demosaic
        'bayer': BAYER[bayer],
        'white_level': white,
        'wb_red': _f32(body, 18), 'wb_blue': _f32(body, 22),
        'matrix': matrix if None not in matrix else None,
        'gain': _f32(body, 62),
        'cct': cct,
        'quant_matrix': bool(flags & 1),
        'curve': curve,
        'extensions': extensions(body[pos:]),
    }
    return h


def clip_values(h, fourcc):
    """Normalised keys (the ones vendors.py and camera.py use) plus the raw_* facts of the first frame."""
    l, r, t, b = h['crop']
    out = {
        'raw_format': FOURCCS.get(fourcc, 'ProRes RAW'),
        'raw_version': h['version'],
        'raw_vendor': h['vendor'],
        'raw_recorder': VENDORS.get(h['vendor'], h['vendor'].strip() or '?'),
        'raw_sensor': '%d x %d' % (h['width'], h['height']),
        'raw_active': '%d x %d' % (h['width'] - l - r, h['height'] - t - b),
        'raw_crop': '%d/%d/%d/%d' % (l, r, t, b),
        'raw_bayer': h['bayer'],
        'raw_black_level': BLACK_LEVEL,
        'raw_white_level': h['white_level'],
        'raw_curve': 'propria (%s)' % ' '.join(str(p) for p in h['curve']) if h['curve'] else 'standard',
        'raw_quant_matrix': 'propria' if h['quant_matrix'] else 'standard',
        'width': h['width'] - l - r, 'height': h['height'] - t - b,
    }
    if h['matrix']:
        out['raw_matrix'] = [round(v, 6) for v in h['matrix']]
    if h['extensions']:
        out['raw_extensions'] = h['extensions']
    out.update(frame_values(h))
    return out


def frame_values(h):
    """What can change from frame to frame: white balance and gain."""
    out = {}
    if h['cct'] and 1000 <= h['cct'] <= 50000:
        out['white_balance_k'] = int(h['cct'])
    if h['wb_red'] and h['wb_blue'] and h['wb_red'] > 0 and h['wb_blue'] > 0:
        out['raw_wb_factors'] = (round(h['wb_red'], 4), round(h['wb_blue'], 4))
    if h['gain'] and h['gain'] > 0:
        out['raw_gain'] = round(h['gain'], 4)
        out['raw_exposure_ev'] = round(math.log2(h['gain']), 2)
    return out


def develop(meta):
    """After the vendor keys: the encoding a node receives is Resolve's development, not the recorded profile."""
    recorded = meta.get('capture_gamma')
    if recorded and recorded != NODE_GAMMA:
        meta['raw_log_hint'] = '%s/%s' % (meta['color_primaries'], recorded) if meta.get('color_primaries') else recorded
    meta['capture_gamma'], meta['color_primaries'] = NODE_GAMMA, NODE_PRIMARIES
    meta['profile_source'] = 'raw'
    if not meta.get('manufacturer') and meta.get('raw_vendor') == 'apl0':
        meta['manufacturer'] = 'Apple'
    size = meta.get('raw_sensor', '').replace(' ', '')
    meta['format_name'] = ' '.join(x for x in (meta.get('raw_format'), size,
                                               '(%s)' % meta['raw_recorder'] if meta.get('raw_recorder') else '') if x)
