// SPDX-License-Identifier: GPL-3.0-or-later
// The Bracketing local-fusion cases shared by tests/metal_test.mm and tests/opencl_test.cpp: the parameters, and the
// CPU reference the GPU output is compared with (math/BracketLocal.h, sm_bkl_planes then sm_develop_at).
#pragma once
#include <cmath>
#include <vector>

// S-Log3 / S-Gamut3.Cine to Rec.709 Gamma 2.4, 5 readings with a Key on the shadows; cell forces the grid's cell size
// (0 = what sm_set_bracket_grid picks for the frame).
static DevelopParams bracketLocalParams(int w, int h, int cell)
{
    DevelopParams p = {};
    p.nodeSpace = 8; p.nodeGamma = 9; p.outSpace = 1; p.outGamma = 3; p.convert = 1;
    p.expo = 1.0f;
    sm_set_white_balance(&p, 5600.0, 0.0, 5600.0, 0.0);
    const double stops[4] = { 4.0, 2.0, -2.0, -4.0 };
    sm_set_bracket(&p, 3, stops, 0.2, 1, -1);
    sm_set_bracket_grid(&p, w, h, 0.8);
    if (cell > 0) {
        p.bkF = cell;
        p.bkLw = (w + cell - 1) / cell;
        p.bkLh = (h + cell - 1) / cell;
    }
    return p;
}

// The largest relative difference of RGB and alpha between out and the CPU path; -1 if an alpha differs by more
// than 1e-4 or a NaN appears on one side only.
static double bracketLocalDiff(const DevelopParams& p, const float* in, const float* out, int w, int h, int rowPixels)
{
    std::vector<float> plane((size_t)p.bkLw * p.bkLh * 2), tmp(plane.size());
    sm_bkl_planes(in, w, h, rowPixels, &p, plane.data(), tmp.data());
    double worst = 0.0;
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            const int i = (y * rowPixels + x) * 4;
            const SMf3 px = smf3(in[i], in[i + 1], in[i + 2]);
            const SMf3 ab = sm_bkl_sample(x, y, plane.data(), p);
            const SMf3 cpu = sm_develop_at(px, ab.x, ab.y, p);
            const float ref[3] = { cpu.x, cpu.y, cpu.z };
            for (int k = 0; k < 3; ++k) {
                if (std::isnan(ref[k]) != std::isnan(out[i + k])) return -1.0;
                if (std::fabs(sm_decode(ref[k], 3) - sm_decode(out[i + k], 3)) <= 2e-5f) continue;
                worst = std::fmax(worst, std::fabs(ref[k] - out[i + k]) / std::fmax(1.0, std::fabs(ref[k])));
            }
            if (std::fabs(sm_develop_alpha_at(px, in[i + 3], ab.x, ab.y, p) - out[i + 3]) > 1e-4f) return -1.0;
        }
    return worst;
}
