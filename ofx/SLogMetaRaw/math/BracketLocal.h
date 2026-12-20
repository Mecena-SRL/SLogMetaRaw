// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "Params.h"
#include "Develop.h"

// Bracketing, local fusion: like a camera's HDR merge, each pixel takes its readings from the luminance of its
// neighbourhood instead of its own. A small texture keeps the gain of the area it sits in, so it keeps its own
// contrast (slope 1) even where the global fusion would compress it; a large area still gets its reading.
//
// The neighbourhood is a guided filter of the stops (He et al. 2013, self-guided), which follows edges stronger than
// sqrt(bkEps) stops instead of blurring across them: no halo around a window or a lamp. It runs on a grid of
// bkF x bkF cells and comes back to full size guided by the pixel itself (fast guided filter, He & Sun 2015).
// The neighbourhood is never trusted beyond SM_BK_REACH stops from the pixel, and bkLocal blends it with the pixel's
// own stops: at 0 the fusion is the global one exactly.
//
// The passes, the same on the CPU, Metal and OpenCL: down (mean of the stops and of their squares per cell), box
// horizontal and vertical, coef (the linear model a, b of each window), box again, then the develop, which samples
// a and b at the pixel. Planes hold two floats per cell.
#define SM_BKL_GRID 270     // grid height for any frame size: the same look in a proxy and in the final render
#define SM_BKL_RADIUS 0.04f // box radius, as a fraction of the grid height

#if defined(__OPENCL_C_VERSION__)
#define SM_GIN __global const float*
#define SM_GOUT __global float*
#elif defined(__METAL_VERSION__)
#define SM_GIN device const float*
#define SM_GOUT device float*
#else
#define SM_GIN const float*
#define SM_GOUT float*
#endif

// integer min / max: fmin and fmax are float-only in OpenCL C
SM_FN int sm_imin(int a, int b) { return a < b ? a : b; }
SM_FN int sm_imax(int a, int b) { return a > b ? a : b; }

// The guide: the pixel's stops over 18% grey, after exposure and white balance.
SM_FN float sm_bkl_guide(SMf3 in, SM_CREF(DevelopParams) p) {
    SMf3 lin = sm_develop_linear(in, p);
    return sm_bk_ev(sm_develop_scene(smf3(lin.x * p.expo, lin.y * p.expo, lin.z * p.expo), p));
}

// Cell (cx, cy) of the grid: mean stops and mean squared stops of its pixels. img: RGBA, rowPixels per row.
SM_FN void sm_bkl_down(int cx, int cy, SM_GIN img, int w, int h, int rowPixels, SM_GOUT plane,
                       SM_CREF(DevelopParams) p) {
    int x0 = cx * p.bkF, y0 = cy * p.bkF;
    int x1 = sm_imin(x0 + p.bkF, w), y1 = sm_imin(y0 + p.bkF, h);
    float s = 0.0f, s2 = 0.0f;
    int n = 0;
    for (int y = y0; y < y1; ++y)
        for (int x = x0; x < x1; ++x) {
            int i = (y * rowPixels + x) * 4;
            float e = sm_bkl_guide(smf3(img[i], img[i + 1], img[i + 2]), p);
            s += e;
            s2 += e * e;
            ++n;
        }
    int o = (cy * p.bkLw + cx) * 2;
    plane[o] = n > 0 ? s / (float)n : 0.0f;
    plane[o + 1] = n > 0 ? s2 / (float)n : 0.0f;
}

// Mean over 2 bkR + 1 cells along x (horiz) or y, both values of the plane; the window shrinks at the borders.
SM_FN void sm_bkl_box(int cx, int cy, SM_GIN src, SM_GOUT dst, int horiz, SM_CREF(DevelopParams) p) {
    int c = horiz != 0 ? cx : cy, len = horiz != 0 ? p.bkLw : p.bkLh;
    int lo = sm_imax(c - p.bkR, 0), hi = sm_imin(c + p.bkR, len - 1);
    float a = 0.0f, b = 0.0f;
    for (int k = lo; k <= hi; ++k) {
        int i = (horiz != 0 ? cy * p.bkLw + k : k * p.bkLw + cx) * 2;
        a += src[i];
        b += src[i + 1];
    }
    float inv = 1.0f / (float)(hi - lo + 1);
    int o = (cy * p.bkLw + cx) * 2;
    dst[o] = a * inv;
    dst[o + 1] = b * inv;
}

// The window's linear model out = a * stops + b, from its mean and mean square: a near 1 across an edge (kept),
// near 0 on a flat area (the area's mean).
SM_FN void sm_bkl_coef(int i, SM_GOUT plane, SM_CREF(DevelopParams) p) {
    float m = plane[i * 2], var = SM_MAX(plane[i * 2 + 1] - m * m, 0.0f);
    float a = var / (var + p.bkEps);
    plane[i * 2] = a;
    plane[i * 2 + 1] = m - a * m;
}

// a and b at pixel (x, y), bilinear between cell centres: x = a, y = b.
SM_FN SMf3 sm_bkl_sample(int x, int y, SM_GIN plane, SM_CREF(DevelopParams) p) {
    float inv = 1.0f / (float)p.bkF;
    float u = sm_clamp(((float)x + 0.5f) * inv - 0.5f, 0.0f, (float)(p.bkLw - 1));
    float v = sm_clamp(((float)y + 0.5f) * inv - 0.5f, 0.0f, (float)(p.bkLh - 1));
    int u0 = (int)u, v0 = (int)v;
    int u1 = sm_imin(u0 + 1, p.bkLw - 1), v1 = sm_imin(v0 + 1, p.bkLh - 1);
    float fu = u - (float)u0, fv = v - (float)v0;
    int i00 = (v0 * p.bkLw + u0) * 2, i10 = (v0 * p.bkLw + u1) * 2;
    int i01 = (v1 * p.bkLw + u0) * 2, i11 = (v1 * p.bkLw + u1) * 2;
    float w00 = (1.0f - fu) * (1.0f - fv), w10 = fu * (1.0f - fv), w01 = (1.0f - fu) * fv, w11 = fu * fv;
    return smf3(plane[i00] * w00 + plane[i10] * w10 + plane[i01] * w01 + plane[i11] * w11,
                plane[i00 + 1] * w00 + plane[i10 + 1] * w10 + plane[i01 + 1] * w01 + plane[i11 + 1] * w11, 0.0f);
}

#ifndef SM_GPU
// The grid for a w x h frame, and the local amount (0..1). A grid needs at least 2 x 2 cells, else the fusion stays
// global.
static inline void sm_set_bracket_grid(DevelopParams* p, int w, int h, double amount) {
    p->bkLocal = 0.0f;
    if (p->bkN == 0 || !(amount > 0.0) || w < 2 || h < 2) return;
    p->bkF = h > SM_BKL_GRID ? (h + SM_BKL_GRID - 1) / SM_BKL_GRID : 1;
    p->bkLw = (w + p->bkF - 1) / p->bkF;
    p->bkLh = (h + p->bkF - 1) / p->bkF;
    p->bkR = (int)fmax(1.0, floor(p->bkLh * (double)SM_BKL_RADIUS + 0.5));
    p->bkEps = 0.25f;
    if (p->bkLw < 2 || p->bkLh < 2) return;
    p->bkLocal = (float)fmin(amount, 1.0);
}

// The grid passes on the CPU, as the kernels run them. plane, tmp: bkLw * bkLh * 2 floats; a, b end in plane.
static inline void sm_bkl_planes(const float* img, int w, int h, int rowPixels, const DevelopParams* p, float* plane,
                                 float* tmp) {
    for (int cy = 0; cy < p->bkLh; ++cy)
        for (int cx = 0; cx < p->bkLw; ++cx) sm_bkl_down(cx, cy, img, w, h, rowPixels, plane, *p);
    for (int pass = 0; pass < 2; ++pass) {
        for (int cy = 0; cy < p->bkLh; ++cy)
            for (int cx = 0; cx < p->bkLw; ++cx) sm_bkl_box(cx, cy, plane, tmp, 1, *p);
        for (int cy = 0; cy < p->bkLh; ++cy)
            for (int cx = 0; cx < p->bkLw; ++cx) sm_bkl_box(cx, cy, tmp, plane, 0, *p);
        if (pass == 0)
            for (int i = 0; i < p->bkLw * p->bkLh; ++i) sm_bkl_coef(i, plane, *p);
    }
}
#endif
