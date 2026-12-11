# SPDX-License-Identifier: GPL-3.0-or-later
"""Colori misurati: per-camera colour corrections measured on a ColorChecker, like the flat EQ of a measured microphone.

A profile holds, for one camera model in one log gamut, a white-preserving 3x3 matrix in XYZ (D65) for each light it
was measured under. The Develop node applies it right after the decode, interpolated in mired by the Kelvin of the
shot (as the two illuminants of a DNG profile), only when "Colori misurati" is on. Off, nothing changes.

PROFILES holds only measured cameras, never simulations. On 2026-12-11 there are none: no verifiable public
measurement exists for the FX6, FX30, iPhone 17 Pro, Osmo Action 4 or 5 Pro (docs/CAMERAS.md, "Colori misurati").
A profile is added by measuring the camera:

    1. ColorChecker Classic (24 patches), evenly lit, filling about a third of the frame; native ISO, log profile,
       white balance set on the chart's grey; grey patch about at the camera's 18% grey. Once in daylight, once under
       tungsten (halogen).
    2. In Resolve: Log MetaRaw on the clip, Bilanciamento As shot, Colori misurati off, Rendering display Nessuno,
       Uscita ACES AP0 / Linear. Export a still as 16-bit uncompressed TIFF.
    3. python3 tools/camera_colour.py still.tif --angoli X,Y X,Y X,Y X,Y --kelvin 5600 --model ILME-FX6 --gamut 7
       (--model as in the node's Camera line, --gamut the camera gamut code); corners clockwise from the dark skin patch (top-left with the chart upright). It prints the entry to paste in
       PROFILES with the colour error (CIEDE2000) of the chart before and after; then python3 tools/build_math.py.

Reference: ColorChecker24 "After November 2014" xyY, D50 (X-Rite data, as in colour-science, BSD-3), Bradford to D65.
"""
import argparse
import math
import os
import struct
import sys

from gamut_matrices import cat, inv, matrices, mm, mv

D50, D65 = (0.3457, 0.3585), (0.3127, 0.3290)
CHART_D50_XYY = (  # row by row from dark skin; 19-24 the neutral row from white
    (0.4375, 0.3785, 0.0983), (0.4222, 0.3725, 0.3362), (0.2761, 0.2984, 0.1786), (0.3733, 0.4512, 0.1347),
    (0.3029, 0.2863, 0.2287), (0.2864, 0.3897, 0.4144), (0.5281, 0.4053, 0.3126), (0.2324, 0.2112, 0.1091),
    (0.5044, 0.3271, 0.1890), (0.3335, 0.2506, 0.0628), (0.3989, 0.5041, 0.4332), (0.4936, 0.4443, 0.4293),
    (0.2052, 0.1687, 0.0560), (0.3230, 0.5104, 0.2233), (0.5629, 0.3356, 0.1278), (0.4678, 0.4760, 0.5993),
    (0.4213, 0.2669, 0.1895), (0.2091, 0.3027, 0.1806), (0.3489, 0.3642, 0.8807), (0.3456, 0.3599, 0.5900),
    (0.3441, 0.3592, 0.3649), (0.3458, 0.3591, 0.1906), (0.3426, 0.3576, 0.0882), (0.3438, 0.3561, 0.0315))
NEUTRALS = range(19, 23)   # neutral 8 to 3.5: white may clip, black sits in the noise
AP0 = 9                    # gamut code of the still the measurement reads

# One entry per measured camera and gamut. model: the 'model' field of the clip record (slogmetaraw/plugin_cache.py);
# gamut: the camera gamut code (tools/gamut_matrices.py); measures: one per light, by Kelvin.
# {'model': 'ILME-FX6', 'gamut': 7, 'source': 'ColorChecker, 2026-12, misura di Ivan',
#  'measures': [{'kelvin': 3200, 'matrix': [[...], [...], [...]], 'de_before': 3.1, 'de_after': 1.2}, ...]}
PROFILES = []


def xyy_xyz(c):
    x, y, big_y = c
    return [x * big_y / y, big_y, (1 - x - y) * big_y / y]


def reference_xyz():
    m = cat(D50, D65)
    return [mv(m, xyy_xyz(c)) for c in CHART_D50_XYY]


def lab(xyz, white=None):
    white = white or xyy_xyz(D65 + (1.0,))
    f = [t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116 for t in (c / w for c, w in zip(xyz, white))]
    return [116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])]


def de2000(lab1, lab2):
    """CIEDE2000 (Sharma, Wu, Dalal 2005)."""
    (l1, a1, b1), (l2, a2, b2) = lab1, lab2
    cbar = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = 0.5 * (1 - math.sqrt(cbar ** 7 / (cbar ** 7 + 25 ** 7)))
    a1p, a2p = a1 * (1 + g), a2 * (1 + g)
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360 if c1p else 0.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360 if c2p else 0.0
    dlp, dcp = l2 - l1, c2p - c1p
    dh = h2p - h1p if abs(h2p - h1p) <= 180 else h2p - h1p - 360 * math.copysign(1, h2p - h1p)
    dhp = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh / 2)) if c1p * c2p else 0.0
    lbar, cbarp = (l1 + l2) / 2, (c1p + c2p) / 2
    if not c1p * c2p:
        hbar = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbar = (h1p + h2p) / 2
    else:
        hbar = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    t = (1 - 0.17 * math.cos(math.radians(hbar - 30)) + 0.24 * math.cos(math.radians(2 * hbar))
         + 0.32 * math.cos(math.radians(3 * hbar + 6)) - 0.20 * math.cos(math.radians(4 * hbar - 63)))
    sl = 1 + 0.015 * (lbar - 50) ** 2 / math.sqrt(20 + (lbar - 50) ** 2)
    sc, sh = 1 + 0.045 * cbarp, 1 + 0.015 * cbarp * t
    rt = (-2 * math.sqrt(cbarp ** 7 / (cbarp ** 7 + 25 ** 7))
          * math.sin(math.radians(60 * math.exp(-((hbar - 275) / 25) ** 2))))
    return math.sqrt((dlp / sl) ** 2 + (dcp / sc) ** 2 + (dhp / sh) ** 2 + rt * (dcp / sc) * (dhp / sh))


def mean_de(xyz, ref):
    return sum(de2000(lab(a), lab(b)) for a, b in zip(xyz, ref)) / len(ref)


def balance(measured, ref):
    """Exposure and white of the measured chart set on the reference neutrals (von Kries, Bradford): the white balance
    is the colourist's job, the profile keeps only the colour."""
    from gamut_matrices import BR
    mean = lambda rows: [sum(rows[i][k] for i in NEUTRALS) / len(NEUTRALS) for k in range(3)]  # noqa: E731
    s, d = mv(BR, mean(measured)), mv(BR, mean(ref))
    m = mm(inv(BR), mm([[d[0] / s[0], 0, 0], [0, d[1] / s[1], 0], [0, 0, d[2] / s[2]]], BR))
    return [mv(m, c) for c in measured]


def fit(measured, ref):
    """White-preserving 3x3 (M w = w, w = D65) by least squares on the errors relative to each patch's luminance."""
    w = xyy_xyz(D65 + (1.0,))
    rows = []
    for j in range(3):
        # row j: m0 x + m1 y + m2 z with m2 = (w_j - m0 w0 - m1 w1) / w2
        a = [[(c[0] - c[2] * w[0] / w[2]) / r[1], (c[1] - c[2] * w[1] / w[2]) / r[1]] for c, r in zip(measured, ref)]
        b = [(r[j] - c[2] * w[j] / w[2]) / r[1] for c, r in zip(measured, ref)]
        ata = [[sum(x[i] * x[k] for x in a) for k in range(2)] for i in range(2)]
        atb = [sum(x[i] * y for x, y in zip(a, b)) for i in range(2)]
        det = ata[0][0] * ata[1][1] - ata[0][1] * ata[1][0]
        m0 = (atb[0] * ata[1][1] - atb[1] * ata[0][1]) / det
        m1 = (atb[1] * ata[0][0] - atb[0] * ata[1][0]) / det
        rows.append([m0, m1, (w[j] - m0 * w[0] - m1 * w[1]) / w[2]])
    return rows


def measure(patches_ap0, kelvin):
    """24 linear ACES AP0 patches of the chart -> one entry of a profile's measures."""
    ap0 = matrices()[AP0][1]
    ref = reference_xyz()
    measured = balance([mv(ap0, c) for c in patches_ap0], ref)
    m = fit(measured, ref)
    return {'kelvin': kelvin, 'matrix': [[round(v, 6) for v in r] for r in m],
            'de_before': round(mean_de(measured, ref), 2),
            'de_after': round(mean_de([mv(m, c) for c in measured], ref), 2)}


def matrix_for(profile, kelvin):
    """The profile's matrix at a Kelvin: linear in mired between the two nearest measures, held past the ends."""
    ms = sorted(profile['measures'], key=lambda e: -e['kelvin'])   # by rising mired
    mired = 1e6 / kelvin
    if mired <= 1e6 / ms[0]['kelvin']:
        return ms[0]['matrix']
    for lo, hi in zip(ms, ms[1:]):
        a, b = 1e6 / lo['kelvin'], 1e6 / hi['kelvin']
        if mired <= b:
            t = (mired - a) / (b - a)
            return [[(1 - t) * x + t * y for x, y in zip(r, s)] for r, s in zip(lo['matrix'], hi['matrix'])]
    return ms[-1]['matrix']


def read_tiff16(path):
    """Width, height and rows of (r, g, b) of an uncompressed 16-bit RGB(A) TIFF, as Resolve exports it."""
    with open(path, 'rb') as fh:
        data = fh.read()
    e = {b'II': '<', b'MM': '>'}.get(data[:2])
    if not e:
        sys.exit('non e un TIFF: %s' % path)
    off = struct.unpack(e + 'I', data[4:8])[0]
    tags = {}
    for i in range(struct.unpack(e + 'H', data[off:off + 2])[0]):
        tag, typ, count, val = struct.unpack(e + 'HHI4s', data[off + 2 + 12 * i:off + 14 + 12 * i])
        size = {3: 2, 4: 4}.get(typ, 1)
        fmt = e + ('H' if typ == 3 else 'I') * count
        raw = val if size * count <= 4 else data[struct.unpack(e + 'I', val)[0]:][:size * count]
        tags[tag] = struct.unpack(fmt, raw[:size * count]) if typ in (3, 4) else ()
    w, h, spp = tags[256][0], tags[257][0], tags.get(277, (1,))[0]
    if tags.get(259, (1,))[0] != 1 or set(tags[258]) != {16} or spp < 3 or tags.get(284, (1,))[0] != 1:
        sys.exit('serve un TIFF a 16 bit RGB non compresso (export di Resolve, Uscita ACES AP0 / Linear)')
    pixels = b''.join(data[o:o + n] for o, n in zip(tags[273], tags[279]))
    vals = struct.unpack(e + 'H' * (w * h * spp), pixels[:2 * w * h * spp])
    return w, h, lambda x, y: [v / 65535 for v in vals[(y * w + x) * spp:(y * w + x) * spp + 3]]


def chart_patches(pixel, corners):
    """Mean of the central third of each of the 6 x 4 patches, from the chart's corners (clockwise from dark skin)."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = corners
    out = []
    for row in range(4):
        for col in range(6):
            acc, n = [0.0, 0.0, 0.0], 0
            for v in range(5):
                for u in range(5):
                    s, t = (col + 1 / 3 + u / 12) / 6, (row + 1 / 3 + v / 12) / 4
                    x = (1 - t) * ((1 - s) * x0 + s * x1) + t * ((1 - s) * x3 + s * x2)
                    y = (1 - t) * ((1 - s) * y0 + s * y1) + t * ((1 - s) * y3 + s * y2)
                    acc = [a + c for a, c in zip(acc, pixel(int(round(x)), int(round(y))))]
                    n += 1
            out.append([a / n for a in acc])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('tiff')
    ap.add_argument('--angoli', nargs=4, required=True, metavar='X,Y')
    ap.add_argument('--kelvin', type=float, required=True, help='Kelvin di ripresa (bilanciamento della camera)')
    ap.add_argument('--model', required=True, help="campo 'model' della clip, es. ILME-FX6")
    ap.add_argument('--gamut', type=int, required=True, help='codice del gamut della camera (docs/CAMERAS.md)')
    a = ap.parse_args(argv)
    _w, _h, pixel = read_tiff16(a.tiff)
    corners = [tuple(float(v) for v in c.split(',')) for c in a.angoli]
    entry = measure(chart_patches(pixel, corners), a.kelvin)
    print('# %s, %s: ΔE2000 medio %.2f -> %.2f' % (a.model, os.path.basename(a.tiff), entry['de_before'],
                                                     entry['de_after']))
    print({'model': a.model, 'gamut': a.gamut, 'source': 'ColorChecker, %s' % os.path.basename(a.tiff),
           'measures': [entry]})


if __name__ == '__main__':
    main()
