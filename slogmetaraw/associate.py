# SPDX-License-Identifier: GPL-3.0-or-later
"""Pair the clips that carry no camera data of their own (ProRes RAW, external recorders) with the camera clip
recorded at the same time, so its lens, exposure and gyro data can follow.

Evidence, strongest first:
  timecode   the recorder gets the camera's timecode over SDI/HDMI: the camera clip that covers most of the
             recording, at least half of it, wins; the gap between the two starts is the offset in frames;
  orario     no common timecode: the recording times written in the files (creation date + length);
  sequenza   nothing else: on the same day, the n-th clip of each side in recording order, when the counts match.

A different model or serial named on both sides, or recordings more than 12 hours apart, rule a pair out.
Each pair says how sure it is ('alta', 'media', 'bassa') and why; nothing is written here.
"""
import datetime
import os
import re

from . import extract

MIN_COVER = 0.5          # the camera clip must cover at least half of the recording
WALL_TOLERANCE = 3.0     # seconds of slack on the recording times written by two different clocks
MAX_APART = 12 * 3600    # recordings further apart than this are never the same take
CONFIDENCE = ('alta', 'media', 'bassa')
MODEL_NOISE = re.compile(r'^(sony|apple|ilme|ilce|pxw|iphone)|[^a-z0-9]', re.I)


def wall_seconds(text):
    """Seconds since the epoch of an ISO date with or without a zone ('+0100', '+01:00', 'Z'); None if unreadable."""
    m = re.match(r'(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d):(\d\d)(?:\.\d+)?\s*(Z|[+-]\d\d:?\d\d)?', str(text or ''))
    if not m:
        return None
    y, mo, d, h, mi, s = (int(x) for x in m.groups()[:6])
    try:
        t = datetime.datetime(y, mo, d, h, mi, s)
    except ValueError:
        return None
    zone = m.group(7)
    off = 0
    if zone and zone != 'Z':
        z = zone.replace(':', '')
        off = (1 if z[0] == '+' else -1) * (int(z[1:3]) * 3600 + int(z[3:5]) * 60)
    return (t - datetime.datetime(1970, 1, 1)).total_seconds() - off


def _model_key(model):
    return MODEL_NOISE.sub('', str(model or '').lower()).replace('pro13mm', 'pro')


def role(meta):
    """'target' for a clip without camera data of its own, 'source' for a camera clip, None otherwise."""
    if meta.get('raw_format'):
        return 'target'
    if meta.get('profile_source') == 'stimato' and not (meta.get('manufacturer') or meta.get('model')):
        return 'target'
    if meta.get('manufacturer') or meta.get('model'):
        return 'source'
    return None


def facts(key, r, resolve=None):
    """What the pairing needs from a read_clip() result; resolve: the clip properties Resolve gives
    ('Start TC', 'FPS', 'Frames', 'Date Created'), used where the file says nothing."""
    m, rp = r['meta'], resolve or {}
    fps = m.get('fps') or _num(rp.get('FPS')) or extract._fps_value(m.get('tc_fps'))
    frames = m.get('frames') or m.get('duration_frames') or _num(rp.get('Frames'))
    tc = m.get('start_tc') or rp.get('Start TC') or None
    base = extract._tc_rate(extract._fps_value(m.get('tc_fps')) or fps or 25)
    start = None
    if tc:
        try:
            start = extract.tc_to_frames(tc, base) / float(base)
        except (ValueError, TypeError):
            start = None
    duration = frames / fps if frames and fps else (m.get('duration_s') or 0)
    wall = wall_seconds(m.get('recording_time') or m.get('creation_date') or rp.get('Date Created'))
    return {'key': key, 'name': os.path.basename(r['path']), 'path': r['path'],
            'folder': os.path.dirname(r['path']), 'role': role(m), 'fps': fps or 0, 'tc': tc,
            'start': start, 'duration': duration or 0, 'wall': wall,
            'model': _model_key(m.get('model')), 'serial': str(m.get('serial') or '')}


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0


def _compatible(t, s):
    if t['model'] and s['model'] and t['model'] not in s['model'] and s['model'] not in t['model']:
        return False
    if t['serial'] and s['serial'] and t['serial'] != s['serial']:
        return False
    if t['wall'] is not None and s['wall'] is not None and abs(t['wall'] - s['wall']) > MAX_APART:
        return False
    return True


def _cover(t_start, t_dur, s_start, s_dur, slack=0.0):
    """Share of the recording [t_start, t_start + t_dur] that the camera clip covers."""
    if t_dur <= 0:
        return 0.0
    overlap = min(t_start + t_dur, s_start + s_dur + slack) - max(t_start, s_start - slack)
    return max(0.0, min(1.0, overlap / t_dur))


def _candidates(t, sources):
    out = []
    for s in sources:
        if not _compatible(t, s):
            continue
        if t['start'] is not None and s['start'] is not None and s['duration']:
            c = _cover(t['start'], t['duration'], s['start'], s['duration'])
            if c >= MIN_COVER:
                out.append((2.0 + c, 'timecode', s, t['start'] - s['start']))
                continue
        if t['wall'] is not None and s['wall'] is not None and s['duration']:
            c = _cover(t['wall'], t['duration'], s['wall'], s['duration'], WALL_TOLERANCE)
            if c >= MIN_COVER:
                out.append((1.0 + c, 'orario', s, t['wall'] - s['wall']))
    return sorted(out, key=lambda x: -x[0])


def _pair(t, s, method, gap, confidence, note):
    fps = s['fps'] or t['fps'] or 25
    return {'target': t['key'], 'source': s['key'], 'target_name': t['name'], 'source_name': s['name'],
            'method': method, 'offset': round(gap * fps, 3), 'confidence': confidence, 'note': note}


def associate(items):
    """items: facts() of every clip read. Returns (pairs, unmatched target keys); a pair is a dict with target,
    source, names, method, offset (frames of the camera clip), confidence and a note."""
    sources = [i for i in items if i['role'] == 'source']
    targets = [i for i in items if i['role'] == 'target']
    pairs, left = [], []
    for t in targets:
        cands = _candidates(t, sources)
        if not cands:
            left.append(t)
            continue
        score, method, s, gap = cands[0]
        rivals = [c for c in cands[1:] if c[1] == method]
        if method == 'timecode':
            conf = 'media' if rivals else 'alta'
            note = 'TC %s su %s (copre %d%%)' % (t['tc'], s['tc'], round((score - 2.0) * 100))
        else:
            conf = 'bassa' if rivals else 'media'
            note = 'orari dei file a %+.0f s' % gap + ('; offset da verificare' if abs(gap) > 0 else '')
        if rivals:
            note += '; altre candidate: ' + ', '.join(c[2]['name'] for c in rivals[:3])
        pairs.append(_pair(t, s, method, gap, conf, note))
    pairs += _by_sequence(left, [s for s in sources if s['key'] not in {p['source'] for p in pairs}])
    matched = {p['target'] for p in pairs}
    return pairs, [t['key'] for t in targets if t['key'] not in matched]


def _day(i):
    if i['wall'] is None:
        return None
    return (datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=i['wall'])).date()


def _order(i):
    return (i['wall'] if i['wall'] is not None else float('inf'), i['start'] if i['start'] is not None else 0,
            [int(p) if p.isdigit() else p.lower() for p in re.split(r'(\d+)', i['name'])])


def _by_sequence(targets, sources):
    """Same day (or no date on either side), same count: the n-th recording with the n-th camera clip."""
    pairs = []
    days = {}
    for i in targets:
        days.setdefault(_day(i), ([], []))[0].append(i)
    for i in sources:
        if _day(i) in days:
            days[_day(i)][1].append(i)
    for day, (ts, ss) in days.items():
        ss = [s for s in ss if all(_compatible(t, s) for t in ts)]
        if not ts or len(ts) != len(ss):
            continue
        for n, (t, s) in enumerate(zip(sorted(ts, key=_order), sorted(ss, key=_order))):
            pairs.append(_pair(t, s, 'sequenza', 0.0, 'bassa',
                               '%s: %d° di %d in ordine di registrazione' % (day or 'senza data', n + 1, len(ts))))
    return pairs
