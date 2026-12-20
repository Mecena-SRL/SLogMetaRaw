// SPDX-License-Identifier: GPL-3.0-or-later
// Runs gen/DevelopMath.h on the cases read from stdin (one per line) for tests/test_ofx_math.py.
//   default:     r g b nodeSpace nodeGamma outSpace outGamma shotK shotTint shotEI k tint ei
//                levelFix levelSpace levelGamma levelGain levelOffset fcMode fcU fcV fcKu fcKv fcTu fcTv TONE
//                [drt [hlVib [gamutCompress gamutMap [thrC thrM thrY limC limM limY power]]]] -> the developed pixel
//                (gamutCompress 1 = reference, 2 = the 7 values; without them the pair the rendering proposes)
//   --dump-tone: outSpace convert expo TONE -> every tone field sm_set_tone writes
//   --curve lo hi n: expo TONE -> n + 1 lines "e d hl hw" of sm_t5_curve at e = lo..hi (float32), then "end"
//   --bracket:   r g b a nodeSpace nodeGamma outSpace outGamma readings deep shadows lights extreme soft key fc
//                -> the developed pixel and its alpha, with Bracketing
//   --bracket-local: a frame through the local fusion (see below)
//   --fma a b c: a*b+c, exactly 0 for the probe values only without contraction
// TONE = contrast highlights shadows whites blacks vibrance saturation zonePivot zoneExp[4] zoneSat[4]
//        zoneRange[4] zoneFalloff[4] softClip softClipLevel softClipColor   (27 values)
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <sstream>
#include <string>
#include <vector>

#include "gen/DevelopMath.h"

static const size_t kToneValues = 27;

static SMToneControls tone(const double* v)
{
    SMToneControls c = sm_tone_defaults();
    c.contrast = v[0]; c.highlights = v[1]; c.shadows = v[2]; c.whites = v[3];
    c.blacks = v[4]; c.vibrance = v[5]; c.saturation = v[6]; c.zonePivot = v[7];
    for (int z = 0; z < 4; ++z) {
        c.zoneExp[z] = v[8 + z];
        c.zoneSat[z] = v[12 + z];
        c.zoneRange[z] = v[16 + z];
        c.zoneFalloff[z] = v[20 + z];
    }
    c.softClip = (int)v[24];
    c.softClipLevel = v[25];
    c.softClipColor = v[26];
    return c;
}

static void printArray(const char* name, const float* a, int n)
{
    printf("%s", name);
    for (int i = 0; i < n; ++i) printf(" %.9g", a[i]);
    printf("\n");
}

static void dumpTone(const DevelopParams& p)
{
    printf("toneOn %d\nblkA %.9g\nblkRenorm %.9g\nconC %.9g\nconPivot %.9g\n", p.toneOn, p.blkA, p.blkRenorm,
           p.curve.conC, p.curve.conPivot);
    printf("hlE %.9g\nhlStart %.9g\n", p.curve.hlE, p.curve.hlStart);
    printArray("zoneE", p.curve.zoneE, SM_T5_SLOTS);
    printArray("zoneEdge", p.curve.zoneEdge, SM_T5_SLOTS);
    printArray("zoneK", p.curve.zoneK, SM_T5_SLOTS);
    printArray("zoneFill", p.curve.zoneFill, SM_T5_SLOTS);
    printf("roofOn %d\nroofStops %.9g\nroofRenorm %.9g\nroofPurity %.9g\nroofLin %.9g\n", p.curve.roofOn,
           p.curve.roofStops, p.curve.roofRenorm, p.roofPurity, p.roofLin);
    printf("hlAmount %.9g\nhlWhiteLin %.9g\nhlTaperSpace %d\n", p.hlAmount, p.hlWhiteLin, p.hlTaperSpace);
    printf("colorOn %d\nrefSpace %d\nsat %.9g\nvib %.9g\n", p.colorOn, p.refSpace, p.sat, p.vib);
    printArray("zSat", p.zSat, 4);
    printArray("zNomEdge", p.zNomEdge, 4);
    printArray("zNomInvF", p.zNomInvF, 4);
    printf("end\n");
}

int main(int argc, char** argv)
{
    if (argc == 5 && !strcmp(argv[1], "--fma")) {
        volatile float a = strtof(argv[2], nullptr), b = strtof(argv[3], nullptr), c = strtof(argv[4], nullptr);
        printf("%.10g\n", a * b + c);
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "--wb-pick")) {
        // "shotK shotTint r g b" (linear Rec.709): the eyedropper's answer, then the sample through the develop with it
        double shotK, shotT, r, g, b;
        while (scanf("%lf %lf %lf %lf %lf", &shotK, &shotT, &r, &g, &b) == 5) {
            DevelopParams p = {};
            p.nodeSpace = p.outSpace = 1;
            p.nodeGamma = p.outGamma = 1;
            p.expo = 1.0f;
            const SMf3 xyz = sm_to_xyz(smf3((float)r, (float)g, (float)b), 1);
            const double sample[3] = { xyz.x, xyz.y, xyz.z };
            double k = 0.0, tint = 0.0;
            const int ok = sm_wb_from_xyz(shotK, shotT, sample, &k, &tint);
            sm_set_white_balance(&p, shotK, shotT, k, tint);
            const SMf3 o = sm_develop(smf3((float)r, (float)g, (float)b), p);
            printf("%d %.6g %.6g %.9g %.9g %.9g\n", ok, k, tint, o.x, o.y, o.z);
        }
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "--measured")) {
        // "r g b nodeSpace nodeGamma outSpace outGamma m0..m8": the develop with Colori misurati on
        double v[16];
        while (scanf("%lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf", v, v + 1, v + 2, v + 3, v + 4,
                     v + 5, v + 6, v + 7, v + 8, v + 9, v + 10, v + 11, v + 12, v + 13, v + 14, v + 15) == 16) {
            DevelopParams p = {};
            p.nodeSpace = (int)v[3]; p.nodeGamma = (int)v[4]; p.outSpace = (int)v[5]; p.outGamma = (int)v[6];
            p.convert = (p.outSpace != p.nodeSpace || p.outGamma != p.nodeGamma) ? 1 : 0;
            p.expo = 1.0f;
            sm_set_white_balance(&p, 5600.0, 0.0, 5600.0, 0.0);
            p.mcOn = 1;
            for (int k = 0; k < 9; ++k) p.mc[k] = (float)v[7 + k];
            const SMf3 o = sm_develop(smf3((float)v[0], (float)v[1], (float)v[2]), p);
            printf("%.9g %.9g %.9g\n", o.x, o.y, o.z);
        }
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "--measured-matrix")) {
        // "kelvin count (k m0..m8)*count": sm_set_measured's matrix
        double kelvin;
        int count;
        while (scanf("%lf %d", &kelvin, &count) == 2 && count > 0 && count <= 8) {
            SMCameraMeasure m[8] = {};
            for (int i = 0; i < count; ++i) {
                if (scanf("%f", &m[i].kelvin) != 1) return 1;
                for (int k = 0; k < 9; ++k)
                    if (scanf("%f", &m[i].m[k]) != 1) return 1;
            }
            DevelopParams p = {};
            sm_set_measured(&p, m, count, kelvin);
            for (int k = 0; k < 9; ++k) printf("%.9g%c", p.mc[k], k == 8 ? '\n' : ' ');
        }
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "--bracket-local")) {
        // "w h amount cell readings deep shadows lights extreme soft key", then w*h lines "r g b a" (S-Log3 /
        // S-Gamut3.Cine, row by row from y = 0): the frame through the local fusion on the CPU, out in linear
        // S-Gamut3.Cine -> w*h lines "r g b alpha". cell 0 = the grid sm_set_bracket_grid picks.
        int w, h, cell, readings, key;
        double amount, st[4], soft;
        if (scanf("%d %d %lf %d %d %lf %lf %lf %lf %lf %d", &w, &h, &amount, &cell, &readings, st, st + 1, st + 2,
                  st + 3, &soft, &key) != 11 || w < 1 || h < 1)
            return 1;
        std::vector<float> img((size_t)w * h * 4);
        for (float& v : img)
            if (scanf("%f", &v) != 1) return 1;
        DevelopParams p = {};
        p.nodeSpace = p.outSpace = 8; p.nodeGamma = 9; p.outGamma = 1; p.convert = 1;
        p.expo = 1.0f;
        sm_set_white_balance(&p, 5600.0, 0.0, 5600.0, 0.0);
        sm_set_bracket(&p, readings, st, soft, key, -1);
        sm_set_bracket_grid(&p, w, h, amount);
        if (cell > 0 && p.bkLocal > 0.0f) {
            p.bkF = cell; p.bkLw = (w + cell - 1) / cell; p.bkLh = (h + cell - 1) / cell;
        }
        std::vector<float> plane(p.bkLocal > 0.0f ? (size_t)p.bkLw * p.bkLh * 2 : 0), tmp(plane.size());
        if (!plane.empty()) sm_bkl_planes(img.data(), w, h, w, &p, plane.data(), tmp.data());
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x) {
                const float* px = &img[((size_t)y * w + x) * 4];
                const SMf3 in = smf3(px[0], px[1], px[2]);
                const SMf3 ab = plane.empty() ? smf3(1.0f, 0.0f, 0.0f) : sm_bkl_sample(x, y, plane.data(), p);
                const SMf3 o = sm_develop_at(in, ab.x, ab.y, p);
                printf("%.9g %.9g %.9g %.9g\n", o.x, o.y, o.z, sm_develop_alpha_at(in, px[3], ab.x, ab.y, p));
            }
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "--bracket")) {
        // "r g b a nodeSpace nodeGamma outSpace outGamma readings deep shadows lights extreme soft key fc": the develop
        // with Bracketing (shot 5600 K, EI unchanged) -> "r g b alpha"
        double v[16];
        while (scanf("%lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf", v, v + 1, v + 2, v + 3, v + 4,
                     v + 5, v + 6, v + 7, v + 8, v + 9, v + 10, v + 11, v + 12, v + 13, v + 14, v + 15) == 16) {
            DevelopParams p = {};
            p.nodeSpace = (int)v[4]; p.nodeGamma = (int)v[5]; p.outSpace = (int)v[6]; p.outGamma = (int)v[7];
            p.convert = (p.outSpace != p.nodeSpace || p.outGamma != p.nodeGamma) ? 1 : 0;
            p.expo = 1.0f;
            sm_set_white_balance(&p, 5600.0, 0.0, 5600.0, 0.0);
            sm_set_bracket(&p, (int)v[8], &v[9], v[13], (int)v[14], (int)v[15]);
            const SMf3 in = smf3((float)v[0], (float)v[1], (float)v[2]);
            const SMf3 o = sm_develop(in, p);
            printf("%.9g %.9g %.9g %.9g\n", o.x, o.y, o.z, sm_develop_alpha(in, (float)v[3], p));
        }
        return 0;
    }
    const bool dump = argc == 2 && !strcmp(argv[1], "--dump-tone");
    const bool curve = argc == 5 && !strcmp(argv[1], "--curve");
    std::string line;
    char buf[8192];
    while (fgets(buf, sizeof(buf), stdin)) {
        std::istringstream in(buf);
        std::vector<double> v;
        double x;
        while (in >> x) v.push_back(x);
        if (dump) {
            if (v.size() != 3 + kToneValues) continue;
            DevelopParams p = {};
            const SMToneControls c = tone(&v[3]);
            sm_set_tone(&p, &c, (int)v[0], (int)v[1], v[2]);
            dumpTone(p);
            continue;
        }
        if (curve) {
            if (v.size() != 1 + kToneValues) continue;
            DevelopParams p = {};
            const SMToneControls c = tone(&v[1]);
            sm_set_tone(&p, &c, SM_T5_REF, 0, v[0]);
            const double lo = atof(argv[2]), hi = atof(argv[3]);
            const int n = atoi(argv[4]);
            for (int i = 0; i <= n; ++i) {
                const float e = (float)(lo + (hi - lo) * i / n);
                const SMToneOut o = sm_t5_curve(e, p.curve);
                printf("%.9g %.9g %.9g %.9g\n", e, o.d, o.hl, o.hw);
            }
            printf("end\n");
            continue;
        }
        const size_t n = v.size(), base = 25 + kToneValues;
        if (n < base || (n > base + 2 && n != base + 4 && n != base + 11)) continue;
        DevelopParams p = {};
        p.nodeSpace = (int)v[3]; p.nodeGamma = (int)v[4]; p.outSpace = (int)v[5]; p.outGamma = (int)v[6];
        p.convert = (p.outSpace != p.nodeSpace || p.outGamma != p.nodeGamma) ? 1 : 0;
        p.expo = (float)(v[12] / v[9]);
        sm_set_white_balance(&p, v[7], v[8], v[10], v[11]);
        p.levelFix = (int)v[13]; p.levelSpace = (int)v[14]; p.levelGamma = (int)v[15];
        p.levelGain = (float)v[16]; p.levelOffset = (float)v[17];
        p.fcMode = (int)v[18];
        p.fcU = (float)v[19]; p.fcV = (float)v[20]; p.fcKu = (float)v[21]; p.fcKv = (float)v[22];
        p.fcTu = (float)v[23]; p.fcTv = (float)v[24];
        const SMToneControls c = tone(&v[25]);
        sm_set_tone(&p, &c, p.outSpace, p.convert, p.expo);
        if (n > base) p.drt = (int)v[base];
        if (n > base + 1) p.hlVib = (float)v[base + 1];
        int gc = SM_DRT_GAMUT_COMPRESS[p.drt], gm = SM_DRT_GAMUT_MAP[p.drt];
        if (n > base + 2) { gc = (int)v[base + 2]; gm = (int)v[base + 3]; }
        if (gc == 1) sm_set_gamut_compress(&p, SM_RGC_REFERENCE);
        if (gc == 2) sm_set_gamut_compress(&p, &v[base + 4]);
        p.gmOn = gm;
        SMf3 o = sm_develop(smf3((float)v[0], (float)v[1], (float)v[2]), p);
        printf("%.9g %.9g %.9g\n", o.x, o.y, o.z);
    }
    return 0;
}
