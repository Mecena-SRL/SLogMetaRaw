// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "Params.h"
#include "Transfer.h"
#include "Gamut.h"
#include "Levels.h"
#include "Tone.h"
#include "Color.h"
#include "FalseColor.h"
#include "Display.h"
#include "Bracket.h"

// The code values decoded and their levels fixed: linear light in the node's gamut.
SM_FN SMf3 sm_develop_linear(SMf3 in, SM_CREF(DevelopParams) p) {
    SMf3 lin = smf3(sm_decode(in.x, p.nodeGamma), sm_decode(in.y, p.nodeGamma), sm_decode(in.z, p.nodeGamma));
    return sm_fix_levels(lin, p);
}

// The exposed pixel in scene-linear XYZ after white balance: what the measuring views and the Bracketing read.
SM_FN SMf3 sm_develop_scene(SMf3 lin, SM_CREF(DevelopParams) p) {
    SMf3 xyz = sm_to_xyz(lin, p.nodeSpace);
    if (p.mcOn != 0) xyz = sm_mul_p(p.mc, 0, xyz);   // Colori misurati

    // white balance: von Kries in Bradford LMS, as-shot white -> chosen white
    SMf3 lms = sm_mul(SM_BRADFORD, 0, xyz);
    lms = smf3(lms.x * p.ratioL, lms.y * p.ratioM, lms.z * p.ratioS);
    xyz = sm_mul(SM_BRADFORD, 9, lms);
    return smf3(xyz.x * p.norm, xyz.y * p.norm, xyz.z * p.norm);
}

// The stops the Bracketing reads at this pixel: its own, or with local fusion its neighbourhood's, the guided
// filter's model a * ev + b sampled here (math/BracketLocal.h), kept within SM_BK_REACH stops and blended by bkLocal.
SM_FN float sm_bk_read_ev(SMf3 xyz, float la, float lb, SM_CREF(DevelopParams) p) {
    float ev = sm_bk_ev(xyz);
    if (p.bkLocal <= 0.0f) return ev;
    return ev + p.bkLocal * sm_clamp(la * ev + lb - ev, -SM_BK_REACH, SM_BK_REACH);
}

// la, lb: the local model at this pixel (sm_bkl_sample); unused when the fusion is global.
SM_FN SMf3 sm_develop_at(SMf3 in, float la, float lb, SM_CREF(DevelopParams) p) {
    if (p.bypass != 0 && p.levelFix == 0) return in;
    SMf3 lin = sm_develop_linear(in, p);
    if (p.bypass != 0)   // data level only: the develop is off for this clip
        return smf3(sm_encode(lin.x, p.nodeGamma), sm_encode(lin.y, p.nodeGamma),
                    sm_encode(lin.z, p.nodeGamma));
    lin = smf3(lin.x * p.expo, lin.y * p.expo, lin.z * p.expo);
    SMf3 xyz = sm_develop_scene(lin, p);

    if (p.fcMode == 5) return sm_fc_emit(sm_fc_bracket(xyz, sm_bk_read_ev(xyz, la, lb, p), sm_fc_headroom(lin, p), p), p);
    if (p.fcMode != 0) return sm_fc_emit(sm_false_color(xyz, sm_fc_headroom(lin, p), p), p);
    if (p.bkN != 0) xyz = sm_bracket(xyz, sm_bk_read_ev(xyz, la, lb, p), p);   // Bracketing: fused in scene light, before the tones and the output
    if (p.toneOn != 0 || p.colorOn != 0 || p.curve.roofOn != 0) xyz = sm_tone5(xyz, p);

    if (p.gcOn != 0) xyz = sm_gamut_compress(xyz, p);
    if (p.drt != 0) {   // rendered for a display gamut: the output one, else Rec.709 carried in the output space
        const int ds = p.outSpace >= 1 && p.outSpace <= 5 ? p.outSpace : 1;
        SMf3 d = sm_display(xyz, p.drt, ds, p.gmOn);
        if (p.hlVib > 0.0f) d = sm_highlight_vibrance(d, p.hlVib, ds);
        if (ds != p.outSpace) d = sm_from_xyz(sm_to_xyz(d, ds), p.outSpace);
        return smf3(sm_encode(d.x, p.outGamma), sm_encode(d.y, p.outGamma), sm_encode(d.z, p.outGamma));
    }
    const int space = p.convert != 0 ? p.outSpace : p.nodeSpace;
    const int gamma = p.convert != 0 ? p.outGamma : p.nodeGamma;
    SMf3 o = sm_from_xyz(xyz, space);
    if (p.gmOn != 0) o = sm_gamut_map(o);
    return smf3(sm_encode(o.x, gamma), sm_encode(o.y, gamma), sm_encode(o.z, gamma));
}

SM_FN SMf3 sm_develop(SMf3 in, SM_CREF(DevelopParams) p) { return sm_develop_at(in, 1.0f, 0.0f, p); }

// The alpha the node writes: the input's, or the Bracketing Key.
SM_FN float sm_develop_alpha_at(SMf3 in, float a, float la, float lb, SM_CREF(DevelopParams) p) {
    if (p.bypass != 0 || p.bkN == 0 || p.bkKeyLo < 0) return a;
    SMf3 lin = sm_develop_linear(in, p);
    SMf3 xyz = sm_develop_scene(smf3(lin.x * p.expo, lin.y * p.expo, lin.z * p.expo), p);
    return sm_bk_alpha(sm_bk_read_ev(xyz, la, lb, p), a, p);
}
SM_FN float sm_develop_alpha(SMf3 in, float a, SM_CREF(DevelopParams) p) {
    return sm_develop_alpha_at(in, a, 1.0f, 0.0f, p);
}
