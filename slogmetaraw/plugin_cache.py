# SPDX-License-Identifier: GPL-3.0-or-later
"""Per-clip JSON records read by the SLogMetaRaw OpenFX plugin.

The plugin looks for <paths.support_dir()>/cache/<fnv1a64(canonical path)>.json; the
script writes these records, and the plugin runs `--cache <path>` itself when one is
missing. The hash and the path canonicalisation are duplicated in the plugin (Files.cpp).
"""
import json
import os
import sys
import unicodedata

from . import camera, datalevel, paths, resolve_io

CACHE_DIR = os.path.join(paths.support_dir(), 'cache')
VERSION = 7   # the plugin re-reads older records (7: noise_* fields for the Noise node)


def fnv1a64(text):
    h = 0xcbf29ce484222325
    for b in text.encode('utf-8'):
        h ^= b
        h = (h * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return '%016x' % h


def canonical_path(clip_path):
    """The path spelling hashed for the cache file name: the same as canonicalPath in the plugin's Files.cpp.

    macOS and Linux resolve symlinks (Resolve may report the physical path); macOS also folds NFD to NFC.
    Windows takes the full path with forward slashes, as _wfullpath does there.
    """
    p = os.path.expanduser(clip_path)
    if os.name == 'nt':
        return os.path.abspath(p).replace('\\', '/')
    p = os.path.realpath(p)
    return unicodedata.normalize('NFC', p) if sys.platform == 'darwin' else p


def cache_path(clip_path):
    return os.path.join(CACHE_DIR, fnv1a64(canonical_path(clip_path)) + '.json')


def resolve_status_path(clip_path):
    """Outcome of the last "Rileggi metadata" write into Resolve (--to-resolve)."""
    return os.path.join(CACHE_DIR, fnv1a64(canonical_path(clip_path)) + '.resolve.json')


def _file_identity(clip_path):
    """Return cheap fields that let the node reject a stale cache record.

    Size plus nanosecond mtime avoids hashing multi-gigabyte XAVC media. Zeroes
    preserve useful records made from synthetic inputs used by automated tests.
    """
    try:
        st = os.stat(clip_path)
    except OSError:
        return 0, 0
    return int(st.st_size), int(st.st_mtime_ns)


LEVEL_CODE = {datalevel.VIDEO: 0, datalevel.FULL: 1}


def _join(*parts):
    return ' · '.join(str(p) for p in parts if p not in (None, ''))


def noise_codec(m):
    """How the recording treats shadow noise, for the Noise plugin: raw (ProRes RAW, no in-camera
    noise reduction), intra (ProRes, XAVC Intra / S-I), long (10-bit Long GOP), long8 (8 bit); '' unknown."""
    fourcc = m.get('v_fourcc') or ''
    if fourcc in ('aprn', 'aprh'):
        return 'raw'
    if fourcc.startswith('ap'):
        return 'intra'
    if 'Intra' in (m.get('format_name') or '') or 'S-I' in (m.get('format_name') or ''):
        return 'intra'
    if m.get('v_bit_depth') == 8:
        return 'long8'
    return 'long' if m.get('v_codec') or m.get('video_codec') else ''


def _num(v):
    """A positive finite number for the flat record, else 0."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0
    return f if f > 0 and f == f and f != float('inf') else 0


def noise_format(m):
    """What the Noise node needs to pick its profile besides the codec class: the gain the camera recorded with,
    and the stream (bitrate, bit depth, chroma, size, frame rate). 0 or '' = unknown."""
    return {
        'noise_iso': _num(m.get('iso')),
        'noise_bitrate': _num(m.get('bitrate_mbps')),
        'noise_bit_depth': int(_num(m.get('v_bit_depth'))),
        'noise_chroma': str(m.get('v_chroma') or m.get('chroma') or ''),
        'noise_width': int(_num(m.get('v_width') or m.get('width'))),
        'noise_height': int(_num(m.get('v_height') or m.get('height'))),
        'noise_fps': _num(m.get('v_fps') or m.get('fps')),
    }


def _record(r):
    """Flat record with the values the plugin shows and uses (strings and numbers only)."""
    m, d = r['meta'], r['display']
    k, tint, ei, estimated = camera.shot_values(m)
    try:
        cam_gamut, cam_gamma = camera.camera_space(m)
        supported = 1
    except camera.NotSupported:
        cam_gamut, cam_gamma, supported = '', '', 0
    iso = m.get('iso')
    lv = datalevel.decide(m, m.get('resolve_data_level') or datalevel.AUTO)

    focal = d.get('focal_length_mm') or ''
    if focal and d.get('focal_length_35mm'):
        focal += ' (35mm eq. %s)' % d['focal_length_35mm']
    shutter = resolve_io.shutter_text(m)
    if shutter and isinstance(m.get('shutter_angle'), (int, float)):
        shutter += ' (%g°)' % round(m['shutter_angle'], 1)
    raw_gain = ('guadagno RAW %+.2f EV' % m['raw_exposure_ev']) if isinstance(m.get('raw_exposure_ev'), (int, float)) else ''
    exposure = _join('ISO %s' % iso if iso else '', raw_gain,
                     'EI %s' % m['exposure_index'] if m.get('exposure_index') and m.get('exposure_index') != iso else '',
                     'gain %s' % d['master_gain_db'] if m.get('master_gain_db') else '')
    wb = _join('%dK' % k + (' stimato' if estimated else ''), 'Tint %g' % tint,
               m.get('awb_mode'), m.get('lighting_preset'))
    fps = m.get('capture_fps') or ''
    if m.get('sq'):
        fps = 'S&Q %gp -> %sp' % (m.get('capture_fps_value') or 0, ('%g' % m['fps']) if m.get('fps') else '?')
    labels = {'iris_fnumber': 'diaframma', 'focus_distance_m': 'fuoco', 'focal_length_mm': 'focale',
              'shutter_speed': 'shutter', 'shutter_angle': 'shutter', 'iso': 'ISO', 'exposure_index': 'EI',
              'master_gain_db': 'gain', 'white_balance_k': 'WB', 'tint': 'tint', 'nd_filter': 'ND',
              'awb_mode': 'modo WB', 'raw_exposure_ev': 'guadagno RAW'}
    changes = ', '.join(dict.fromkeys(labels.get(key, key) for key in (r.get('changes') or {})))
    sampling = r.get('sampling') or {}
    partial = 1 if sampling.get('partial') else 0
    if partial and not changes:
        changes = 'non verificato'

    stab = {'enabled': 'attivo', 'disabled': 'spento'}.get(m.get('image_stabilizer'), m.get('image_stabilizer'))
    model = m.get('model') or ''
    short = resolve_io._short_model(model) if m.get('manufacturer') == 'Sony' else ''

    canonical = canonical_path(r['path'])
    file_size, file_mtime_ns = _file_identity(canonical)
    return {
        'version': VERSION,
        'path': canonical,
        # Kept flat/numeric for the plugin's deliberately tiny JSON reader.
        'file_size': file_size,
        'file_mtime_ns': file_mtime_ns,
        'supported': supported,
        # 0: nothing names the camera or its profile (recorders, DV): the node keeps its manual route
        # a ProRes RAW always counts: Resolve develops it, so the encoding the node receives does not depend on the camera
        'camera_found': 0 if m.get('profile_source') == 'stimato' and not (m.get('manufacturer') or m.get('model')) else 1,
        'shot_temp': k,
        'shot_tint': tint,
        'shot_ei': ei,
        'wb_estimated': 1 if estimated else 0,
        'cam_space': camera.SPACE_CODE.get(cam_gamut, -1),
        'cam_gamma': camera.GAMMA_CODE.get(cam_gamma, -1),
        'model': m.get('model') or '',
        'noise_codec': noise_codec(m),
        **noise_format(m),
        'color_space': m.get('color_space') or '',
        # shown by the plugin (read-only fields)
        'camera_name': (('%s %s' % (m.get('manufacturer') or '', model)).strip()
                        + (' (%s)' % short if short and short != model else ''))
                       or (_join(m.get('raw_format'), m.get('raw_recorder')) if m.get('raw_format') else ''),
        'lens': m.get('lens') or '—',
        'focal': focal or '—',
        'iris': ('f/%.1f' % m['iris_fnumber']) if isinstance(m.get('iris_fnumber'), (int, float)) and m['iris_fnumber'] else '—',
        'focus': resolve_io.distance_text(m) or '—',
        'shutter': shutter or '—',
        'exposure': exposure or '—',
        'white_balance': wb,
        'color': _join(m.get('color_space'), 'lettura %s' % m['profile_source'] if m.get('profile_source') else '',
                       'RAW to Log = Nessuno in Resolve' if m.get('raw_format') else '',
                       'camera: %s' % m['raw_log_hint'] if m.get('raw_log_hint') else '',
                       'Data level %s' % m['data_level'] if m.get('data_level') else ''),
        # data level: everything the node needs to put the image on the scale the
        # capture gamma is defined on. Codes: -1 unknown, 0 Video (64-940), 1 Full.
        'level_required': LEVEL_CODE.get(lv['required'], -1),
        'level_host': LEVEL_CODE.get(lv['host'], -1),
        'level_declared': LEVEL_CODE.get(lv['declared'], -1),
        'level_gain': lv['gain'],
        'level_offset': lv['offset'],
        'level_fix': lv['fix'],
        'level_note': lv['note'],
        'data_level': m.get('data_level') or '',
        'fps': _join(fps, 'varia: %s' % changes if changes else '') or '—',
        'nd_stab': _join('ND %s' % m['nd_filter'] if m.get('nd_filter') else '',
                         'stabilizzatore %s' % stab if stab else '') or '—',
        'lut': m.get('monitoring_descriptions') or m.get('lut_file') or '—',
        'file': _join(os.path.basename(r['path']), m.get('format_name'), 'SN %s' % m['serial'] if m.get('serial') else ''),
        'samples_read': int(sampling.get('read') or 0),
        'samples_planned': int(sampling.get('planned') or 0),
        'partial': partial,
    }


def build_record(r):
    """The record of one clip; values copied from a Sony clip keep the data level neutral."""
    rec = _record(r)
    if r.get('copied_from'):
        # Values copied from a Sony clip onto another recording (e.g. an external recorder's
        # ProRes): the data level belongs to the Sony file, so the node leaves it alone.
        rec.update(level_required=-1, level_host=-1, level_declared=-1, level_gain=1.0,
                   level_offset=0.0, level_fix=0, data_level='',
                   level_note='copiato da %s: data level non toccato' % r['copied_from'],
                   file=_join(os.path.basename(r['path']), 'copiato da %s' % r['copied_from']))
    return rec


def _complete_record_at(path, rec):
    """True when path holds a complete record of this version for the same file."""
    try:
        with open(path, encoding='utf-8') as fh:
            old = json.load(fh)
    except (OSError, ValueError):
        return False
    return (isinstance(old, dict) and old.get('version') == VERSION and old.get('partial') == 0
            and all(old.get(k) == rec[k] for k in ('path', 'file_size', 'file_mtime_ns')))


def write_cache(r, keep_complete=False):
    """Write the plugin record; a partial record never replaces a complete one.

    keep_complete: leave any complete record in place (the plugin's --cache mode).
    """
    rec = build_record(r)
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, fnv1a64(rec['path']) + '.json')
    if (rec['partial'] or keep_complete) and _complete_record_at(path, rec):
        return path
    paths.write_json(path, rec)
    return path
