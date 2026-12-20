// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "Params.h"
#include "FalseColor.h"

// Bracketing: the clip read again at other EIs, as if bracketed, and fused in scene-linear light. Each pixel takes
// the reading that suits its luminance: the brighter readings in the shadows, the node's own EI on grey and skin, the
// darker ones in the lights. One clip holds one exposure: the readings add no range, they lay it out by zones.
//
// The fusion is a gain in stops on luminance, the same on the three channels (hue and saturation stay). In a zone
// the gain is constant, so the zone keeps its contrast; between two readings it eases from one to the other with a
// smoothstep. sm_set_bracket makes every transition wide enough that the curve keeps a slope of SM_BK_MIN_SLOPE or
// more: the image can never invert or flatten, whatever the sliders say. Grey and skin (SM_BK_MID_LO..HI stops) stay
// on the node's EI untouched.
#define SM_BK_MID_LO -1.0f
#define SM_BK_MID_HI 1.3f
#define SM_BK_MIN_SLOPE 0.3f
#define SM_BK_REACH 2.0f     // local fusion: the neighbourhood is never read further than this from the pixel

// stops of scene luminance over 18% grey, as the exposure false colour reads them
SM_FN float sm_bk_ev(SMf3 xyz) { return SM_LOG2((xyz.y > 1e-9f ? xyz.y : 1e-9f) / 0.18f); }

// how far transition k has gone at ev, 0..1
SM_FN float sm_bk_step(float ev, int k, SM_CREF(DevelopParams) p) {
    float t = sm_clamp((ev - p.bkA[k]) * p.bkInvW[k], 0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

// the gain in stops at ev, summed outwards from the medium reading: exactly 0 on grey and skin
SM_FN float sm_bk_gain(float ev, SM_CREF(DevelopParams) p) {
    float g = 0.0f;
    for (int k = 0; k + 1 < p.bkN; ++k) {
        float t = sm_bk_step(ev, k, p);
        g += k < p.bkMid ? (1.0f - t) * (p.bkS[k] - p.bkS[k + 1]) : t * (p.bkS[k + 1] - p.bkS[k]);
    }
    return g;
}

// the weight of readings lo..hi at ev: they sum to 1 over all the readings
SM_FN float sm_bk_weight(float ev, int lo, int hi, SM_CREF(DevelopParams) p) {
    float below = lo > 0 ? sm_bk_step(ev, lo - 1, p) : 1.0f;
    float above = hi + 1 < p.bkN ? sm_bk_step(ev, hi, p) : 0.0f;
    return below - above;
}

// ev: the stops the fusion reads, the pixel's own (sm_bk_ev) or its neighbourhood's (local fusion)
SM_FN SMf3 sm_bracket(SMf3 xyz, float ev, SM_CREF(DevelopParams) p) {
    float k = SM_EXP2(sm_bk_gain(ev, p));
    return smf3(xyz.x * k, xyz.y * k, xyz.z * k);
}

// Key: the alpha the node writes, the weight of the keyed readings (a soft mask of their zone) or the input's
SM_FN float sm_bk_alpha(float ev, float a, SM_CREF(DevelopParams) p) {
    if (p.bkN == 0 || p.bkKeyLo < 0) return a;
    if (p.bkKeyHi < p.bkKeyLo) return 0.0f;
    return sm_bk_weight(ev, p.bkKeyLo, p.bkKeyHi, p);
}

// fcMode 5: reading bkFc through the exposure false colour where it is the one used, the rest dimmed grey.
// read: the stops the fusion reads (sm_bracket); head: sm_fc_headroom at the node's EI.
SM_FN SMf3 sm_fc_bracket(SMf3 xyz, float read, float head, SM_CREF(DevelopParams) p) {
    float ev = sm_bk_ev(xyz), s = p.bkS[p.bkFc];
    SMf3 c = sm_fc_exposure(ev + s, head - s);
    float w = sm_bk_weight(read, p.bkFc, p.bkFc, p);
    float mono = 0.5f * sm_clamp((ev + s + 6.0f) / 11.5f, 0.06f, 0.92f) * (1.0f - w);
    return smf3(c.x * w + mono, c.y * w + mono, c.z * w + mono);
}

#ifndef SM_GPU
// Readings: 0 medium + lights, 1 shadows + medium, 2 shadows, medium, lights, 3 the five. Stops: deep shadows,
// shadows, lights, extreme lights over the node's EI; each is kept on its side of grey and beyond its neighbour
// nearer grey. soft 0..1 widens every transition (gentler, the compression spread over more stops). key: 0 none,
// 1 the shadow readings, 2 the medium one, 3 the light ones. fc: the reading shown in false colour, by role, or -1.
static inline void sm_set_bracket(DevelopParams* p, int readings, const double stops[4], double soft, int key, int fc) {
    if (readings < 0 || readings > 3) readings = 2;
    const double shadows = fmin(fmax(stops[1], 0.0), 4.0), deep = fmin(fmax(stops[0], shadows), 6.0);
    const double lights = fmin(fmax(stops[2], -4.0), 0.0), extreme = fmax(fmin(stops[3], lights), -6.0);
    double s[SM_BK_MAX];
    int n = 0;
    if (readings == 3) s[n++] = deep;
    if (readings >= 1) s[n++] = shadows;
    const int mid = n;
    s[n++] = 0.0;
    if (readings != 1) s[n++] = lights;
    if (readings == 3) s[n++] = extreme;
    p->bkN = n;
    p->bkMid = mid;
    for (int i = 0; i < n; ++i) p->bkS[i] = (float)s[i];
    // transition k eases from reading k to k + 1; wide enough that the slope 1 - 1.5 dS / W stays >= the minimum
    const double widen = 1.0 + 1.5 * fmin(fmax(soft, 0.0), 1.0);
    double w[SM_BK_MAX - 1];
    for (int k = 0; k + 1 < n; ++k)
        w[k] = fmax(1.0, 1.5 * fabs(s[k + 1] - s[k]) / (1.0 - SM_BK_MIN_SLOPE)) * widen;
    double edge = SM_BK_MID_LO;   // outwards from grey: the shadow transitions end where the next one starts
    for (int k = mid - 1; k >= 0; --k) {
        edge -= w[k];
        p->bkA[k] = (float)edge;
    }
    edge = SM_BK_MID_HI;
    for (int k = mid; k + 1 < n; ++k) {
        p->bkA[k] = (float)edge;
        edge += w[k];
    }
    for (int k = 0; k + 1 < n; ++k) p->bkInvW[k] = (float)(1.0 / w[k]);
    // key: an empty side (no shadow reading, say) keys nothing
    p->bkKeyLo = key == 1 ? 0 : key == 2 ? mid : key == 3 ? mid + 1 : -1;
    p->bkKeyHi = key == 1 ? mid - 1 : key == 2 ? mid : key == 3 ? n - 1 : -1;
    // fc: 0 deep shadows, 1 shadows, 2 medium, 3 lights, 4 extreme lights; a role these readings lack shows the picture
    const int at[SM_BK_MAX] = { readings == 3 ? 0 : -1, readings >= 1 ? mid - 1 : -1, mid,
                                readings != 1 ? mid + 1 : -1, readings == 3 ? mid + 2 : -1 };
    if (fc >= 0 && fc < SM_BK_MAX && at[fc] >= 0) { p->fcMode = 5; p->bkFc = at[fc]; }
}

// The panel: readings step stops apart (1..3), the outer ones of five twice as far; transitions at their narrowest
// safe width; local fusion at SM_BK_LOCAL (render() lays the grid, sm_set_bracket_grid).
#define SM_BK_LOCAL 0.7
static inline void sm_set_bracket_step(DevelopParams* p, int readings, double step, int key, int fc) {
    step = fmin(fmax(step, 1.0), 3.0);
    const double stops[4] = { 2.0 * step, step, -step, -2.0 * step };
    sm_set_bracket(p, readings, stops, 0.0, key, fc);
    p->bkLocal = (float)SM_BK_LOCAL;
}
#endif
