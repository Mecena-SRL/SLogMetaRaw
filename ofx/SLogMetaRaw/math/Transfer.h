// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "Common.h"

// codes: 0 DaVinci Intermediate, 1 Linear, 2 Gamma 2.2, 3 Gamma 2.4, 4 Gamma 2.6,
//        5 Rec.709 (BT.709 OETF), 6 sRGB, 7 SLog, 8 SLog2, 9 SLog3, 10 ACEScct,
//        11 V-Log, 12 Apple Log, 13 D-Log M, 14 D-Log, 15 F-Log, 16 F-Log2, 17 N-Log, 18 C-Log2, 19 C-Log3,
//        20 LogC3 (EI 800), 21 LogC4, 22 Log3G10, 23 BMD Film Gen5, 24 HLG (18% grey at 38%, BT.2408),
//        25 D-Log 2 (DJI Osmo Pocket 4P), 26 Cineon (Kodak printing density: black 95, white 685, 0.002 D per code,
//        negative gamma 0.6)
// Codes 11+ are the other cameras' curves, each from its maker's published formula (sources in
// docs/CAMERAS.md). Canon's and Apple's are defined on the legal range, the others on full code values.

SM_FN float sm_spow(float x, float p) { return x < 0.0f ? -SM_POW(-x, p) : SM_POW(x, p); }

SM_FN float sm_slog_enc(float r) {  // Sony S-Log core, r = reflection / 0.9 (Sony papers)
    float y = r >= 0.0f ? 0.432699f * SM_LOG10(r + 0.037584f) + 0.616596f + 0.03f
                        : r * 5.0f + 0.030001222851889303f;
    return (y * 876.0f + 64.0f) / 1023.0f;
}
SM_FN float sm_slog_dec(float x) {
    float y = (x * 1023.0f - 64.0f) / 876.0f;
    return y >= 0.030001222851889303f ? SM_POW(10.0f, (y - 0.616596f - 0.03f) / 0.432699f) - 0.037584f
                                      : (y - 0.030001222851889303f) / 5.0f;
}

// Canon C-Log2 / C-Log3 on x = reflection / 0.9
SM_FN float sm_clog_enc(float x, float a, float k, float o) {
    return x < 0.0f ? -a * SM_LOG10(-x * k + 1.0f) + o : a * SM_LOG10(x * k + 1.0f) + o;
}
SM_FN float sm_clog_dec(float y, float a, float k, float o) {
    return y < o ? -(SM_POW(10.0f, (o - y) / a) - 1.0f) / k : (SM_POW(10.0f, (y - o) / a) - 1.0f) / k;
}
SM_FN float sm_clog3_enc(float x) {
    if (x < -0.014f) return -0.36726845f * SM_LOG10(-x * 14.98325f + 1.0f) + 0.12783901f;
    if (x <= 0.014f) return 1.9754798f * x + 0.12512219f;
    return 0.36726845f * SM_LOG10(x * 14.98325f + 1.0f) + 0.12240537f;
}
SM_FN float sm_clog3_dec(float y) {
    if (y < 0.097465473f) return -(SM_POW(10.0f, (0.12783901f - y) / 0.36726845f) - 1.0f) / 14.98325f;
    if (y <= 0.15277891f) return (y - 0.12512219f) / 1.9754798f;
    return (SM_POW(10.0f, (y - 0.12240537f) / 0.36726845f) - 1.0f) / 14.98325f;
}
// "c * log10(a * y + b) + d" above cut, "e * y + f" below: F-Log, F-Log2, LogC3
SM_FN float sm_cine_enc(float y, float a, float b, float c, float d, float e, float f, float cut) {
    return y >= cut ? c * SM_LOG10(a * y + b) + d : e * y + f;
}
SM_FN float sm_cine_dec(float x, float a, float b, float c, float d, float e, float f, float cut) {
    return x >= e * cut + f ? (SM_POW(10.0f, (x - d) / c) - b) / a : (x - f) / e;
}
// ARRI LogC4: a = (2^18 - 16) / 117.45, b = 928 / 1023, c = 95 / 1023, s and t from them
#define SM_LC4_A 2231.826309067688f
#define SM_LC4_B 0.9071358748778103f
#define SM_LC4_C 0.0928641251221896f
#define SM_LC4_S 0.1135972086105891f
#define SM_LC4_T -0.0180569961199113f
// DJI D-Log M: DJI publishes no formula, only LUTs, and the curve is not a log (S-shaped, docs/DJI_LOG.md).
// log2 of scene-linear light at codes i/16, i = 1..16, on the legal range: the Osmo Action 6 curve measured with a
// ColorChecker exposure series (jens-krause/dlogm-dctl v1.3), 18% grey at code 0.414. Linear in log2 between
// nodes (0.8/1023 rms from the measured curve), linear to zero below 1/16, constant stops per code above 1.
SM_CONST float SM_DLOGM[16] = {-7.1430240f, -5.7811094f, -4.7320245f, -3.8868240f, -3.2453822f, -2.7471208f,
                               -2.3173791f, -1.9180706f, -1.5247973f, -1.1241255f, -0.7105378f, -0.2958065f,
                               0.1171398f, 0.5602375f, 1.0579305f, 1.6015527f};
SM_FN float sm_dlogm_dec(float x) {
    if (x < 0.0625f) return x * 16.0f * SM_EXP2(SM_DLOGM[0]);
    if (x >= 1.0f) return SM_EXP2(SM_DLOGM[15] + (x - 1.0f) * 16.0f * (SM_DLOGM[15] - SM_DLOGM[14]));
    int i = (int)(x * 16.0f);
    return SM_EXP2(SM_DLOGM[i - 1] + (x * 16.0f - (float)i) * (SM_DLOGM[i] - SM_DLOGM[i - 1]));
}
SM_FN float sm_dlogm_enc(float y) {
    if (y < SM_EXP2(SM_DLOGM[0])) return y / (16.0f * SM_EXP2(SM_DLOGM[0]));
    float l = SM_LOG2(y);
    if (l >= SM_DLOGM[15]) return 1.0f + (l - SM_DLOGM[15]) / (16.0f * (SM_DLOGM[15] - SM_DLOGM[14]));
    int i = 1;
    while (SM_DLOGM[i] <= l) i++;
    return ((float)i + (l - SM_DLOGM[i - 1]) / (SM_DLOGM[i] - SM_DLOGM[i - 1])) / 16.0f;
}
// DJI D-Log 2 (Osmo Pocket 4P, 2026): linear toe, pure log up to 18% grey (code 312/1023), then a log with offset that
// ends at 475. Constants of the public IDT AJ3DVFX/dji-dlog2-to-aces-idt (MIT); DJI's document was not found
// (docs/DJI_LOG.md, section 4). SM_DL2_K = 475 / (2^SM_DL2_E - 1).
#define SM_DL2_CUT 0.148314799066323f
#define SM_DL2_SLOPE 2.960935254549225f
#define SM_DL2_LIN 0.028961695254132f
#define SM_DL2_GREY 0.304985337243402f
#define SM_DL2_C 0.059439398321493f
#define SM_DL2_E 16.285770761945304f
#define SM_DL2_K 0.005945570646f
SM_FN float sm_dlog2_enc(float y) {
    if (y < SM_DL2_LIN) return (y - SM_DL2_LIN) * SM_DL2_SLOPE + SM_DL2_CUT;
    if (y < 0.18f) return SM_LOG2(y / 0.18f) * SM_DL2_C + SM_DL2_GREY;
    return SM_LOG2(y / SM_DL2_K + 1.0f) / SM_DL2_E;
}
SM_FN float sm_dlog2_dec(float x) {
    if (x < SM_DL2_CUT) return (x - SM_DL2_CUT) / SM_DL2_SLOPE + SM_DL2_LIN;
    if (x < SM_DL2_GREY) return 0.18f * SM_EXP2((x - SM_DL2_GREY) / SM_DL2_C);
    return SM_DL2_K * (SM_EXP2(SM_DL2_E * x) - 1.0f);
}
// Cineon: 300 codes per decade of exposure, linear 1 at code 685, 0 at code 95 (the offset keeps black at 0).
#define SM_CINEON_OFF 0.010797752f   // 10^((95 - 685) / 300)
SM_FN float sm_cineon_enc(float y) {
    return (685.0f + 300.0f * SM_LOG10(SM_MAX(y * (1.0f - SM_CINEON_OFF) + SM_CINEON_OFF, 1e-6f))) / 1023.0f;
}
SM_FN float sm_cineon_dec(float x) {
    return (SM_POW(10.0f, (x * 1023.0f - 685.0f) / 300.0f) - SM_CINEON_OFF) / (1.0f - SM_CINEON_OFF);
}
// HLG: BT.2100 inverse OETF scaled so that BT.2408's 38% signal is 18% grey
#define SM_HLG_A 0.17883277f
#define SM_HLG_B 0.28466892f
#define SM_HLG_C 0.55991073f
#define SM_HLG_GREY 3.7396122f
SM_FN float sm_hlg_enc(float y) {
    float e = SM_MAX(y, 0.0f) / SM_HLG_GREY;
    return e <= 1.0f / 12.0f ? SM_SQRT(3.0f * e) : SM_HLG_A * SM_LOG(12.0f * e - SM_HLG_B) + SM_HLG_C;
}
SM_FN float sm_hlg_dec(float x) {
    float e = x <= 0.5f ? x * x / 3.0f : (SM_EXP((x - SM_HLG_C) / SM_HLG_A) + SM_HLG_B) / 12.0f;
    return e * SM_HLG_GREY;
}

SM_FN float sm_encode(float y, int g) {
    if (g == 0) return y <= 0.00262409f ? y * 10.44426855f : (SM_LOG2(y + 0.0075f) + 7.0f) * 0.07329248f;
    if (g == 2) return sm_spow(y, 1.0f / 2.2f);
    if (g == 3) return sm_spow(y, 1.0f / 2.4f);
    if (g == 4) return sm_spow(y, 1.0f / 2.6f);
    if (g == 5) return y < 0.018f ? 4.5f * y : 1.099f * SM_POW(y, 0.45f) - 0.099f;
    if (g == 6) return y <= 0.0031308f ? 12.92f * y : 1.055f * SM_POW(y, 1.0f / 2.4f) - 0.055f;
    if (g == 7) return sm_slog_enc(y / 0.9f);
    if (g == 8) return sm_slog_enc(y * 155.0f / 219.0f / 0.9f);
    if (g == 9) return y >= 0.01125f ? (420.0f + SM_LOG10((y + 0.01f) / 0.19f) * 261.5f) / 1023.0f
                                     : (y * (171.2102946929f - 95.0f) / 0.01125f + 95.0f) / 1023.0f;
    if (g == 10) return y <= 0.0078125f ? 10.5402377416545f * y + 0.0729055341958355f : (SM_LOG2(y) + 9.72f) / 17.52f;
    if (g == 11) return y < 0.01f ? 5.6f * y + 0.125f : 0.241514f * SM_LOG10(y + 0.00873f) + 0.598206f;
    if (g == 12) return y >= 0.01f ? 0.08550479f * SM_LOG2(y + 0.00964052f) + 0.69336945f
                                   : (y >= -0.05641088f ? 47.28711236f * (y + 0.05641088f) * (y + 0.05641088f) : 0.0f);
    if (g == 13) return sm_dlogm_enc(y);
    if (g == 14) return y <= 0.0078f ? 6.025f * y + 0.0929f : SM_LOG10(y * 0.9892f + 0.0108f) * 0.256663f + 0.584555f;
    if (g == 15) return sm_cine_enc(y, 0.555556f, 0.009468f, 0.344676f, 0.790453f, 8.735631f, 0.092864f, 0.00089f);
    if (g == 16) return sm_cine_enc(y, 5.555556f, 0.064829f, 0.245281f, 0.384316f, 8.799461f, 0.092864f, 0.000889f);
    if (g == 17) return y < 0.328f ? 650.0f * sm_spow(y + 0.0075f, 1.0f / 3.0f) / 1023.0f : (150.0f * SM_LOG(y) + 619.0f) / 1023.0f;
    if (g == 18) return sm_clog_enc(y / 0.9f, 0.24136077f, 87.09937546f, 0.092864125f);
    if (g == 19) return sm_clog3_enc(y / 0.9f);
    if (g == 20) return sm_cine_enc(y, 5.555556f, 0.052272f, 0.247190f, 0.385537f, 5.367655f, 0.092809f, 0.010591f);
    if (g == 21) return y >= SM_LC4_T ? (SM_LOG2(SM_LC4_A * y + 64.0f) - 6.0f) / 14.0f * SM_LC4_B + SM_LC4_C
                                      : (y - SM_LC4_T) / SM_LC4_S;
    if (g == 22) return y + 0.01f < 0.0f ? (y + 0.01f) * 15.1927f : 0.224282f * SM_LOG10((y + 0.01f) * 155.975327f + 1.0f);
    if (g == 23) return y < 0.005f ? 8.283605932402494f * y + 0.09246575342465753f
                                   : 0.08692876065491224f * SM_LOG(y + 0.005494072432257808f) + 0.5300133392291939f;
    if (g == 24) return sm_hlg_enc(y);
    if (g == 25) return sm_dlog2_enc(y);
    if (g == 26) return sm_cineon_enc(y);
    return y;
}
SM_FN float sm_decode(float x, int g) {
    if (g == 0) return x <= 0.02740668f ? x / 10.44426855f : SM_EXP2(x / 0.07329248f - 7.0f) - 0.0075f;
    if (g == 2) return sm_spow(x, 2.2f);
    if (g == 3) return sm_spow(x, 2.4f);
    if (g == 4) return sm_spow(x, 2.6f);
    if (g == 5) return x < 0.081f ? x / 4.5f : SM_POW((x + 0.099f) / 1.099f, 1.0f / 0.45f);
    if (g == 6) return x <= 0.04045f ? x / 12.92f : SM_POW((x + 0.055f) / 1.055f, 2.4f);
    if (g == 7) return sm_slog_dec(x) * 0.9f;
    if (g == 8) return sm_slog_dec(x) * 0.9f * 219.0f / 155.0f;
    if (g == 9) return x >= 171.2102946929f / 1023.0f ? SM_POW(10.0f, (x * 1023.0f - 420.0f) / 261.5f) * 0.19f - 0.01f
                                                      : (x * 1023.0f - 95.0f) * 0.01125f / (171.2102946929f - 95.0f);
    if (g == 10) return x <= 0.155251141552511f ? (x - 0.0729055341958355f) / 10.5402377416545f : SM_EXP2(x * 17.52f - 9.72f);
    if (g == 11) return x < 0.181f ? (x - 0.125f) / 5.6f : SM_POW(10.0f, (x - 0.598206f) / 0.241514f) - 0.00873f;
    if (g == 12) return x >= 0.20855532f ? SM_EXP2((x - 0.69336945f) / 0.08550479f) - 0.00964052f
                                        : (x > 0.0f ? SM_SQRT(x / 47.28711236f) - 0.05641088f : -0.05641088f);
    if (g == 13) return sm_dlogm_dec(x);
    if (g == 14) return x <= 0.14f ? (x - 0.0929f) / 6.025f : (SM_POW(10.0f, 3.89616f * x - 2.27752f) - 0.0108f) / 0.9892f;
    if (g == 15) return sm_cine_dec(x, 0.555556f, 0.009468f, 0.344676f, 0.790453f, 8.735631f, 0.092864f, 0.00089f);
    if (g == 16) return sm_cine_dec(x, 5.555556f, 0.064829f, 0.245281f, 0.384316f, 8.799461f, 0.092864f, 0.000889f);
    if (g == 17) { float v = x * 1023.0f; return v < 452.0f ? SM_POW(v / 650.0f, 3.0f) - 0.0075f : SM_EXP((v - 619.0f) / 150.0f); }
    if (g == 18) return sm_clog_dec(x, 0.24136077f, 87.09937546f, 0.092864125f) * 0.9f;
    if (g == 19) return sm_clog3_dec(x) * 0.9f;
    if (g == 20) return sm_cine_dec(x, 5.555556f, 0.052272f, 0.247190f, 0.385537f, 5.367655f, 0.092809f, 0.010591f);
    if (g == 21) return x >= 0.0f ? (SM_EXP2(14.0f * (x - SM_LC4_C) / SM_LC4_B + 6.0f) - 64.0f) / SM_LC4_A
                                  : x * SM_LC4_S + SM_LC4_T;
    if (g == 22) return x < 0.0f ? x / 15.1927f - 0.01f : (SM_POW(10.0f, x / 0.224282f) - 1.0f) / 155.975327f - 0.01f;
    if (g == 23) return x < 0.13388378308667f ? (x - 0.09246575342465753f) / 8.283605932402494f
                                                 : SM_EXP((x - 0.5300133392291939f) / 0.08692876065491224f) - 0.005494072432257808f;
    if (g == 24) return sm_hlg_dec(x);
    if (g == 25) return sm_dlog2_dec(x);
    if (g == 26) return sm_cineon_dec(x);
    return x;
}
