// SPDX-License-Identifier: GPL-3.0-or-later
// CPU only: parameter preparation, never compiled into a kernel.
#pragma once
#include "Params.h"
#include "Gamut.h"
#ifndef SM_GPU

// Planckian locus in CIE 1960 uv (Krystek 1985): smooth, within 1.4e-4 of the Planck integral on
// 1500-15000 K, with an analytic tangent. The Kim et al. piecewise cubic it replaces had seams at
// 2222 K and 4000 K that made the sliders reverse.
static const double SM_WB_KMIN = 1500.0, SM_WB_KMAX = 15000.0, SM_WB_TINT_MAX = 150.0;
static inline void sm_locus_uv(double t, double* u, double* v, double* nu, double* nv) {
    t = t < SM_WB_KMIN ? SM_WB_KMIN : (t > SM_WB_KMAX ? SM_WB_KMAX : t);
    const double au = 0.860117757 + 1.54118254e-4 * t + 1.28641212e-7 * t * t;
    const double bu = 1.0 + 8.42420235e-4 * t + 7.08145163e-7 * t * t;
    const double av = 0.317398726 + 4.22806245e-5 * t + 4.20481691e-8 * t * t;
    const double bv = 1.0 - 2.89741816e-5 * t + 1.61456053e-7 * t * t;
    const double du = ((1.54118254e-4 + 2.0 * 1.28641212e-7 * t) * bu - au * (8.42420235e-4 + 2.0 * 7.08145163e-7 * t)) / (bu * bu);
    const double dv = ((4.22806245e-5 + 2.0 * 4.20481691e-8 * t) * bv - av * (-2.89741816e-5 + 2.0 * 1.61456053e-7 * t)) / (bv * bv);
    const double len = sqrt(du * du + dv * dv);
    *u = au / bu;
    *v = av / bv;
    *nu = -dv / len;   // unit normal towards +v: a greener illuminant
    *nv = du / len;
    if (*nv < 0.0) { *nu = -*nu; *nv = -*nv; }
}
// Colori misurati: one light a camera was measured under on a ColorChecker (tools/camera_colour.py, gen/CameraColour.h)
struct SMCameraMeasure { float kelvin; float m[9]; float deBefore; float deAfter; };
// The measures m[0..count), by rising mired, at the Kelvin of the shot: linear in mired between the two around it,
// held past the ends (tools/camera_colour.matrix_for).
static inline void sm_set_measured(DevelopParams* p, const SMCameraMeasure* m, int count, double kelvin) {
    const double mired = 1e6 / kelvin;
    int lo = 0, hi = 0;
    double t = 0.0;
    if (mired > 1e6 / m[0].kelvin) {
        lo = hi = count - 1;
        for (int i = 0; i + 1 < count; ++i) {
            const double a = 1e6 / m[i].kelvin, b = 1e6 / m[i + 1].kelvin;
            if (mired <= b) { lo = i; hi = i + 1; t = (mired - a) / (b - a); break; }
        }
    }
    for (int k = 0; k < 9; ++k) p->mc[k] = (float)((1.0 - t) * m[lo].m[k] + t * m[hi].m[k]);
    p->mcOn = 1;
}
static inline void sm_uv_xyz(double u, double v, double out[3]) {
    const double d = 2.0 * u - 8.0 * v + 4.0, x = 3.0 * u / d, y = 2.0 * v / d;
    out[0] = x / y; out[1] = 1.0; out[2] = (1.0 - x - y) / y;
}
static inline double sm_bradford_s(double u, double v) {
    double w[3];
    sm_uv_xyz(u, v, w);
    return (double)SM_BRADFORD[6] * w[0] + (double)SM_BRADFORD[7] * w[1] + (double)SM_BRADFORD[8] * w[2];
}
// A green tint at low Kelvin drives the white's Bradford S cone through zero, and the adaptation then
// inverts. The green side is soft-limited so S keeps at least 30% of its value on the locus.
static inline double sm_green_limit(double u, double v, double nu, double nv) {
    const double target = 0.3 * sm_bradford_s(u, v);
    double lo = 0.0, hi = 0.2;
    for (int i = 0; i < 60; ++i) {
        const double m = 0.5 * (lo + hi);
        if (sm_bradford_s(u + nu * m, v + nv * m) > target) lo = m; else hi = m;
    }
    return lo;
}
// White of an illuminant at temperature k with tint (Duv * 3000, positive = greener illuminant, so
// raising Tint makes the image more magenta), as XYZ with Y = 1.
static inline void sm_white_xyz(double k, double tint, double out[3]) {
    double u, v, nu, nv;
    sm_locus_uv(k, &u, &v, &nu, &nv);
    tint = tint < -SM_WB_TINT_MAX ? -SM_WB_TINT_MAX : (tint > SM_WB_TINT_MAX ? SM_WB_TINT_MAX : tint);
    double d = tint / 3000.0;
    if (d > 0.0) {
        const double lim = sm_green_limit(u, v, nu, nv), a = 0.5 * lim, b = lim - a;
        if (d > a) d = a + b * (1.0 - exp(-(d - a) / b));
    }
    sm_uv_xyz(u + nu * d, v + nv * d, out);
}
static inline void sm_bradford(const double in[3], double out[3], int inverse) {
    const float* m = SM_BRADFORD + (inverse ? 9 : 0);
    for (int i = 0; i < 3; ++i)
        out[i] = m[i * 3] * in[0] + m[i * 3 + 1] * in[1] + m[i * 3 + 2] * in[2];
}
// White-balance fields of DevelopParams from as-shot and chosen Kelvin/tint.
static inline void sm_set_white_balance(DevelopParams* p, double shotK, double shotTint, double k, double tint) {
    double ws[3], wt[3], ls[3], lt[3];
    sm_white_xyz(shotK, shotTint, ws);
    sm_white_xyz(k, tint, wt);
    sm_bradford(ws, ls, 0);
    sm_bradford(wt, lt, 0);
    double r[3] = { ls[0] / lt[0], ls[1] / lt[1], ls[2] / lt[2] };
    const double d65[3] = { 0.95046, 1.0, 1.08906 };
    double l65[3], lr[3], nw[3];
    sm_bradford(d65, l65, 0);
    for (int i = 0; i < 3; ++i) lr[i] = l65[i] * r[i];
    sm_bradford(lr, nw, 1);
    p->ratioL = (float)r[0];
    p->ratioM = (float)r[1];
    p->ratioS = (float)r[2];
    p->norm = nw[1] > 0.0 ? (float)(1.0 / nw[1]) : 1.0f;
}

// CIE 1960 uv where a neutral (D65, the matrices' white) lands after the white balance.
static inline void sm_neutral_uv(double shotK, double shotT, double k, double t, double* u, double* v) {
    DevelopParams q = DevelopParams();
    sm_set_white_balance(&q, shotK, shotT, k, t);
    const double d65[3] = { 0.95046, 1.0, 1.08906 };
    double lms[3], xyz[3];
    sm_bradford(d65, lms, 0);
    lms[0] *= q.ratioL;
    lms[1] *= q.ratioM;
    lms[2] *= q.ratioS;
    sm_bradford(lms, xyz, 1);
    const double X = xyz[0] * q.norm, Y = xyz[1] * q.norm, Z = xyz[2] * q.norm;
    const double d = X + 15.0 * Y + 3.0 * Z;
    *u = d > 1e-9 ? 4.0 * X / d : 0.0;
    *v = d > 1e-9 ? 6.0 * Y / d : 0.0;
}

// Inverse of the WB sliders' response at k/t, so the temperature and tint views read in
// slider units. Returns 0 on a degenerate basis (the caller then shows the picture).
static inline int sm_fc_calibrate(DevelopParams* p, double k, double t) {
    double u0, v0, uk, vk, ut, vt;
    const double dk = k + 100.0 <= SM_WB_KMAX ? 100.0 : -100.0;   // the locus stops at KMAX
    const double dt = t + 5.0 <= SM_WB_TINT_MAX ? 5.0 : -5.0;
    sm_neutral_uv(k, t, k, t, &u0, &v0);
    sm_neutral_uv(k, t, k + dk, t, &uk, &vk);
    sm_neutral_uv(k, t, k, t + dt, &ut, &vt);
    const double a = (uk - u0) / dk, c = (vk - v0) / dk;
    const double b = (ut - u0) / dt, e = (vt - v0) / dt;
    const double det = a * e - b * c;
    p->fcU = (float)u0;
    p->fcV = (float)v0;
    if (fabs(det) <= 1e-12) return 0;
    p->fcKu = (float)(e / det);
    p->fcKv = (float)(-b / det);
    p->fcTu = (float)(-c / det);
    p->fcTv = (float)(a / det);
    return 1;
}

// The eyedropper: the (k, tint) whose white balance turns one sample into a neutral. xyz is the sample in the
// node's linear working space. The sample is seen under an illuminant lt, and the white balance maps the as-shot
// white ls onto lt, so lt = ls * (sample in Bradford LMS) / (D65 in LMS); (k, tint) is then found on CIE 1960 uv
// by Newton from the Kelvin of the current slider. Returns 0 when the sample has no chromaticity (black, negative
// cone response) or the search does not settle; k and tint come back inside the sliders' range.
static inline int sm_wb_from_xyz(double shotK, double shotT, const double xyz[3], double* k, double* tint) {
    const double d65[3] = { 0.95046, 1.0, 1.08906 };
    double ws[3], ls[3], l65[3], s[3], lt[3], wt[3];
    sm_white_xyz(shotK, shotT, ws);
    sm_bradford(ws, ls, 0);
    sm_bradford(d65, l65, 0);
    sm_bradford(xyz, s, 0);
    if (!(s[0] > 0.0 && s[1] > 0.0 && s[2] > 0.0)) return 0;
    for (int i = 0; i < 3; ++i) lt[i] = ls[i] * s[i] / l65[i];
    sm_bradford(lt, wt, 1);
    const double den = wt[0] + 15.0 * wt[1] + 3.0 * wt[2];
    if (!(den > 1e-9)) return 0;
    const double tu = 4.0 * wt[0] / den, tv = 6.0 * wt[1] / den;
    auto uv = [](double kk, double tt, double* u, double* v) {
        double w[3];
        sm_white_xyz(kk, tt, w);
        const double d = w[0] + 15.0 * w[1] + 3.0 * w[2];
        *u = 4.0 * w[0] / d;
        *v = 6.0 * w[1] / d;
    };
    double kk = 5600.0, tt = 0.0, u, v;
    uv(kk, tt, &u, &v);
    double err = (u - tu) * (u - tu) + (v - tv) * (v - tv);
    for (int it = 0; it < 80 && err > 1e-14; ++it) {
        const double dk = kk * 0.01, dt = 1.0;
        double uk, vk, ut, vt;
        uv(kk + dk, tt, &uk, &vk);
        uv(kk, tt + dt, &ut, &vt);
        const double a = (uk - u) / dk, c = (vk - v) / dk, b = (ut - u) / dt, e = (vt - v) / dt;
        const double det = a * e - b * c;
        if (fabs(det) < 1e-18) return 0;
        double sk = (e * (tu - u) - b * (tv - v)) / det, st = (-c * (tu - u) + a * (tv - v)) / det;
        double scale = 1.0;
        for (int half = 0; half < 20; ++half, scale *= 0.5) {   // keep the step only if it gets closer
            const double nk = fmin(fmax(kk + sk * scale, SM_WB_KMIN), SM_WB_KMAX);
            const double nt = fmin(fmax(tt + st * scale, -SM_WB_TINT_MAX), SM_WB_TINT_MAX);
            double nu, nv;
            uv(nk, nt, &nu, &nv);
            const double ne = (nu - tu) * (nu - tu) + (nv - tv) * (nv - tv);
            if (ne < err) { kk = nk; tt = nt; u = nu; v = nv; err = ne; break; }
            if (half == 19) it = 80;
        }
    }
    if (err > 1e-8) return 0;   // ~1e-4 in uv, a few tens of Kelvin: further than that is not a white
    *k = fmin(fmax(kk, 2000.0), 15000.0);
    *tint = fmin(fmax(tt, -100.0), 100.0);
    return 1;
}

// Code-value remap for a clip decoded on the wrong scale (hostFull: 1 = Resolve decoded Full).
static inline void sm_set_level_fix(DevelopParams* p, int space, int gamma, int hostFull) {
    p->levelFix = 1;
    p->levelSpace = space;
    p->levelGamma = gamma;
    p->levelGain = hostFull ? 1023.0f / 876.0f : 876.0f / 1023.0f;
    p->levelOffset = hostFull ? -64.0f / 876.0f : 64.0f / 1023.0f;
}

// A rendering writes display light. Rec.709 is the camera OETF: on display light it reads as the BT.1886 display,
// Gamma 2.4, so it becomes Gamma 2.4. Any other choice is kept: a scene gamut (DaVinci WG, ACES...) carries the
// picture rendered for Rec.709, a scene curve (DaVinci Intermediate, log...) encodes that display light, so a Color
// Space Transform back to Rec.709 / Gamma 2.4 without tone mapping gives the rendered picture again.
static inline void sm_display_encoding(int* gamma) {
    if (*gamma == 5) *gamma = 3;
}

// Up to 3.1.0 each rendering had its gamut steps built in; they are now Compressione gamut (1 = ACES reference) and
// Mappatura gamut (1 = saturation compression). A node saved before is migrated to these, and choosing a rendering
// proposes them. Index = the Tone mapping choice (Params.h drt; 6 = Bracketing, a conversion like Nessuno).
static const int SM_DRT_GAMUT_COMPRESS[7] = { 0, 0, 1, 1, 1, 0, 0 };
static const int SM_DRT_GAMUT_MAP[7] = { 0, 0, 1, 1, 0, 0, 1 };
// ACES 1.3 Reference Gamut Compression: thresholds and limits (cyan, magenta, yellow), then the power.
static const double SM_RGC_REFERENCE[7] = { 0.815, 0.803, 0.880, 1.147, 1.264, 1.312, 1.2 };

// Gamut compression on, with v as in SM_RGC_REFERENCE, kept where the curve exists (threshold < 1 < limit).
static inline void sm_set_gamut_compress(DevelopParams* p, const double v[7]) {
    p->gcOn = 1;
    for (int i = 0; i < 3; ++i) {
        p->gcThr[i] = (float)fmin(fmax(v[i], 0.0), 0.99);
        p->gcLim[i] = (float)fmax(v[3 + i], 1.001);
    }
    p->gcPwr = (float)fmin(fmax(v[6], 0.5), 4.0);
}
#endif
