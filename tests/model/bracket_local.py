# SPDX-License-Identifier: GPL-3.0-or-later
"""Bracketing, local fusion, as math/BracketLocal.h: a self-guided filter of the stops on a grid of cells."""
import math

from model import bracket as B

GRID, RADIUS, EPS, REACH = 270, 0.04, 0.25, 2.0


def grid(w, h, cell=0):
    """sm_set_bracket_grid: cell size, grid size and box radius (from the natural grid; cell only forces the size)."""
    f0 = (h + GRID - 1) // GRID if h > GRID else 1
    r = max(1, int(math.floor((h + f0 - 1) // f0 * RADIUS + 0.5)))
    f = cell or f0
    return f, (w + f - 1) // f, (h + f - 1) // f, r


def planes(ev, w, h, f, lw, lh, r):
    """ev: the guide per pixel, ev[y][x]. Returns a, b per cell, [cy][cx]."""
    mean = [[0.0] * lw for _ in range(lh)]
    sq = [[0.0] * lw for _ in range(lh)]
    for cy in range(lh):
        for cx in range(lw):
            vals = [ev[y][x] for y in range(cy * f, min(cy * f + f, h)) for x in range(cx * f, min(cx * f + f, w))]
            mean[cy][cx] = sum(vals) / len(vals)
            sq[cy][cx] = sum(v * v for v in vals) / len(vals)

    def box(p):
        hx = [[sum(p[cy][k] for k in range(max(cx - r, 0), min(cx + r, lw - 1) + 1))
               / (min(cx + r, lw - 1) - max(cx - r, 0) + 1) for cx in range(lw)] for cy in range(lh)]
        return [[sum(hx[k][cx] for k in range(max(cy - r, 0), min(cy + r, lh - 1) + 1))
                 / (min(cy + r, lh - 1) - max(cy - r, 0) + 1) for cx in range(lw)] for cy in range(lh)]
    m, s = box(mean), box(sq)
    a = [[max(s[y][x] - m[y][x] ** 2, 0.0) / (max(s[y][x] - m[y][x] ** 2, 0.0) + EPS) for x in range(lw)]
         for y in range(lh)]
    b = [[m[y][x] - a[y][x] * m[y][x] for x in range(lw)] for y in range(lh)]
    return box(a), box(b)


def sample(pl, x, y, f, lw, lh):
    u = min(max((x + 0.5) / f - 0.5, 0.0), lw - 1)
    v = min(max((y + 0.5) / f - 0.5, 0.0), lh - 1)
    u0, v0 = int(u), int(v)
    u1, v1 = min(u0 + 1, lw - 1), min(v0 + 1, lh - 1)
    fu, fv = u - u0, v - v0
    return (pl[v0][u0] * (1 - fu) * (1 - fv) + pl[v0][u1] * fu * (1 - fv)
            + pl[v1][u0] * (1 - fu) * fv + pl[v1][u1] * fu * fv)


def read_ev(ev, a, b, amount):
    """sm_bk_read_ev: the stops the fusion reads at a pixel."""
    return ev + amount * min(max(a * ev + b - ev, -REACH), REACH)


def fuse_frame(ev, w, h, amount, b, cell=0):
    """The output stops of every pixel (luminance only: the gain is the same on the three channels)."""
    f, lw, lh, r = grid(w, h, cell)
    pa, pb = planes(ev, w, h, f, lw, lh, r)
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            e = read_ev(ev[y][x], sample(pa, x, y, f, lw, lh), sample(pb, x, y, f, lw, lh), amount)
            row.append(ev[y][x] + B.gain(e, b))
        out.append(row)
    return out
