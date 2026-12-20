# SPDX-License-Identifier: GPL-3.0-or-later
"""Bracketing, as math/Bracket.h: readings of one clip at other EIs fused by the luminance they read best."""
import math

MID_LO, MID_HI, MIN_SLOPE = -1.0, 1.3, 0.3
ROLES = ('deep', 'shadows', 'mid', 'lights', 'extreme')


def setup(readings=2, deep=4.0, shadows=2.0, lights=-2.0, extreme=-4.0, soft=0.0, key=0, fc=-1):
    """sm_set_bracket: the readings' stops, their transitions (start, width), the keyed range and the shown reading."""
    if readings not in (0, 1, 2, 3):
        readings = 2
    shadows = min(max(shadows, 0.0), 4.0)
    deep = min(max(deep, shadows), 6.0)
    lights = max(min(lights, 0.0), -4.0)
    extreme = max(min(extreme, lights), -6.0)
    s = ([deep] if readings == 3 else []) + ([shadows] if readings >= 1 else [])
    mid = len(s)
    s += [0.0] + ([lights] if readings != 1 else []) + ([extreme] if readings == 3 else [])
    n = len(s)
    widen = 1.0 + 1.5 * min(max(soft, 0.0), 1.0)
    w = [max(1.0, 1.5 * abs(s[k + 1] - s[k]) / (1.0 - MIN_SLOPE)) * widen for k in range(n - 1)]
    a = [0.0] * (n - 1)
    edge = MID_LO
    for k in range(mid - 1, -1, -1):
        edge -= w[k]
        a[k] = edge
    edge = MID_HI
    for k in range(mid, n - 1):
        a[k] = edge
        edge += w[k]
    lo = {1: 0, 2: mid, 3: mid + 1}.get(key, -1)
    hi = {1: mid - 1, 2: mid, 3: n - 1}.get(key, -1)
    at = [0 if readings == 3 else -1, mid - 1 if readings >= 1 else -1, mid,
          mid + 1 if readings != 1 else -1, mid + 2 if readings == 3 else -1]
    shown = at[fc] if 0 <= fc < 5 else -1
    return {'s': s, 'mid': mid, 'a': a, 'w': w, 'key': (lo, hi), 'fc': shown}


LOCAL = 0.7   # SM_BK_LOCAL: the panel's fusion, fixed


def setup_step(readings=2, step=2.0, key=0, fc=-1):
    """sm_set_bracket_step, the panel: readings step stops apart, the outer ones of five twice as far."""
    step = min(max(step, 1.0), 3.0)
    return setup(readings, 2 * step, step, -step, -2 * step, 0.0, key, fc)


def ev(xyz):
    return math.log2(max(xyz[1], 1e-9) / 0.18)


def step(e, k, b):
    t = min(max((e - b['a'][k]) / b['w'][k], 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def gain(e, b):
    s, mid, g = b['s'], b['mid'], 0.0
    for k in range(len(s) - 1):
        t = step(e, k, b)
        g += (1.0 - t) * (s[k] - s[k + 1]) if k < mid else t * (s[k + 1] - s[k])
    return g


def weight(e, lo, hi, b):
    n = len(b['s'])
    return (step(e, lo - 1, b) if lo > 0 else 1.0) - (step(e, hi, b) if hi + 1 < n else 0.0)


def fuse(xyz, b):
    k = 2.0 ** gain(ev(xyz), b)
    return [c * k for c in xyz]


def alpha(xyz, a, b):
    lo, hi = b['key']
    if lo < 0:
        return a
    if hi < lo:
        return 0.0
    return weight(ev(xyz), lo, hi, b)


def false_color(xyz, head, b, fc_exposure):
    e, i = ev(xyz), b['fc']
    s = b['s'][i]
    c = fc_exposure(e + s, head - s)
    w = weight(e, i, i, b)
    mono = 0.5 * min(max((e + s + 6.0) / 11.5, 0.06), 0.92) * (1.0 - w)
    return [v * w + mono for v in c]
