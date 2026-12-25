// SPDX-License-Identifier: GPL-3.0-or-later
// Runs the Develop kernel through the plugin's OpenCL path (compiled at runtime, as in Resolve) on random pixels and
// compares it with the CPU path, on the first OpenCL device found (in CI: PoCL on the CPU). Rows are padded, as a
// host may hand them over. Prints MAXDIFF and FMA (a*b+c that is exactly 0 only without contraction), or NO_DEVICE.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#include "gen/DevelopMath.h"
#include "gen/OpenCLSource.inc"
#include "opencl/OpenCLApi.h"
#include "opencl/OpenCLKernels.h"
#include "bracket_local_case.h"

static float fmaProbe(const SMOpenCL& cl, cl_context ctx, cl_device_id dev, cl_command_queue q)
{
    const char* sources[] = { kOpenCLPrelude, kOpenCLDevelop };
    cl_int err = 0;
    cl_program prog = cl.CreateProgramWithSource(ctx, 2, sources, nullptr, &err);
    if (cl.BuildProgram(prog, 1, &dev, "-cl-std=CL1.2", nullptr, nullptr) != SM_CL_SUCCESS) return NAN;
    cl_kernel k = cl.CreateKernel(prog, "SLogMetaRawFmaProbe", &err);
    float in[3] = { 1.0f + 0x1p-13f, 1.0f - 0x1p-13f, -1.0f }, out = NAN;
    cl_mem a = cl.CreateBuffer(ctx, SM_CL_MEM_READ_ONLY | SM_CL_MEM_COPY_HOST_PTR, sizeof(in), in, &err);
    cl_mem b = cl.CreateBuffer(ctx, SM_CL_MEM_READ_WRITE, sizeof(float), nullptr, &err);
    cl.SetKernelArg(k, 0, sizeof(cl_mem), &a);
    cl.SetKernelArg(k, 1, sizeof(cl_mem), &b);
    const size_t one = 1;
    cl.EnqueueNDRangeKernel(q, k, 1, nullptr, &one, nullptr, 0, nullptr, nullptr);
    cl.EnqueueReadBuffer(q, b, 1, 0, sizeof(float), &out, 0, nullptr, nullptr);
    cl.ReleaseMemObject(a);
    cl.ReleaseMemObject(b);
    cl.ReleaseProgram(prog);
    return out;
}

int main()
{
    const SMOpenCL* cl = smOpenCL();
    if (!cl) { printf("NO_DEVICE no OpenCL library\n"); return 2; }
    cl_platform_id plats[8];
    cl_uint np = 0;
    if (cl->GetPlatformIDs(8, plats, &np) != SM_CL_SUCCESS || np == 0) { printf("NO_DEVICE no platform\n"); return 2; }
    cl_device_id dev = nullptr;
    for (cl_uint i = 0; i < np && !dev; ++i) {
        cl_uint nd = 0;
        if (cl->GetDeviceIDs(plats[i], SM_CL_DEVICE_TYPE_ALL, 1, &dev, &nd) != SM_CL_SUCCESS || nd == 0) dev = nullptr;
    }
    if (!dev) { printf("NO_DEVICE no device\n"); return 2; }
    char name[256] = {0};
    cl->GetDeviceInfo(dev, SM_CL_DEVICE_NAME, sizeof(name) - 1, name, nullptr);
    cl_int err = 0;
    cl_context ctx = cl->CreateContext(nullptr, 1, &dev, nullptr, nullptr, &err);
    cl_command_queue q = cl->CreateCommandQueue(ctx, dev, 0, &err);
    if (!ctx || !q) { printf("NO_DEVICE no context\n"); return 2; }

    const int W = 61, H = 17, ROW = 64, N = ROW * H * 4;   // 61 pixels used of 64 per row
    srand(7);
    double worst = 0.0;
    // ns, ng, os, og, levelFix, levelSpace, levelGamma, hostFull, fcMode (same cases as tests/metal_test.mm)
    int configs[][9] = { {0,0,0,0, 0,0,0,0, 0}, {0,0,1,3, 0,0,0,0, 0}, {8,9,8,9, 0,0,0,0, 0},
                         {6,8,0,0, 0,0,0,0, 0}, {10,10,1,5, 0,0,0,0, 0}, {0,0,2,6, 0,0,0,0, 0},
                         {8,9,8,9, 1,8,9,0, 0}, {0,0,0,0, 1,8,9,0, 0}, {0,0,1,3, 1,7,9,1, 0},
                         {10,10,10,10, 1,8,9,0, 0}, {6,8,6,8, 1,6,8,1, 0},
                         {8,9,8,9, 0,0,0,0, 1}, {0,0,1,3, 0,0,0,0, 1}, {8,9,8,9, 0,0,0,0, 2},
                         {0,0,0,0, 0,0,0,0, 2}, {10,10,1,5, 0,0,0,0, 3}, {8,9,8,9, 1,8,9,0, 2},
                         {1,5,1,5, 0,0,0,0, 1}, {11,11,1,5, 0,0,0,0, 1}, {12,12,1,3, 0,0,0,0, 2},
                         {19,13,1,5, 0,0,0,0, 1}, {2,24,2,24, 0,0,0,0, 3}, {2,15,1,5, 0,0,0,0, 1},
                         {8,9,8,9, 0,0,0,0, 4}, {11,11,1,5, 0,0,0,0, 4}, {20,25,1,5, 0,0,0,0, 1},
                         {8,9,20,25, 0,0,0,0, 0} };
    std::vector<float> ip(N), op(N);
    for (auto& c : configs) {
        DevelopParams p = {};
        p.nodeSpace = c[0]; p.nodeGamma = c[1]; p.outSpace = c[2]; p.outGamma = c[3];
        p.convert = (c[0] != c[2] || c[1] != c[3]);
        if (c[4]) sm_set_level_fix(&p, c[5], c[6], c[7]);
        p.fcMode = c[8];
        if (p.fcMode >= 2) sm_fc_calibrate(&p, 5600.0, 0.0);
        p.expo = 1.4f;
        sm_set_white_balance(&p, 4000.0, 0.0, 6200.0, 8.0);
        SMToneControls tone = sm_tone_defaults();
        const int variant = (int)(&c - configs) % 4;
        tone.contrast = 15; tone.highlights = -30; tone.shadows = 20; tone.saturation = 10; tone.vibrance = 30;
        if (variant == 1) {
            tone.blacks = -100; tone.whites = 100; tone.zoneExp[1] = -6; tone.zoneSat[0] = -100; tone.highlights = -100;
        }
        if (variant == 2) { tone.blacks = 100; tone.softClip = 1; tone.softClipLevel = 1.5; tone.softClipColor = 60; }
        if (variant == 3) {
            tone.contrast = -100; tone.zoneExp[2] = 6; tone.zoneExp[3] = -6; tone.zoneFalloff[3] = 0.5; tone.highlights = 100;
        }
        sm_set_tone(&p, &tone, p.outSpace, p.convert, p.expo);
        if ((&c - configs) % 3 == 2) {   // Colori misurati: the matrix travels inside the parameters
            p.mcOn = 1;
            const float m[9] = { 1.02f, -0.03f, 0.01f, 0.02f, 0.97f, 0.01f, -0.01f, 0.04f, 0.97f };
            for (int k = 0; k < 9; ++k) p.mc[k] = m[k];
        }
        for (int i = 0; i < N; ++i) {
            const float r = rand() / (float)RAND_MAX;
            ip[i] = (i / 4) % 8 == 7 ? -0.05f + 1.3f * r : 0.1f + 0.7f * r;
            op[i] = -7.0f;   // padding must stay untouched
        }
        cl_mem in = cl->CreateBuffer(ctx, SM_CL_MEM_READ_ONLY | SM_CL_MEM_COPY_HOST_PTR, N * sizeof(float), ip.data(), &err);
        cl_mem out = cl->CreateBuffer(ctx, SM_CL_MEM_READ_WRITE | SM_CL_MEM_COPY_HOST_PTR, N * sizeof(float), op.data(), &err);
        if (!RunDevelopKernelCL(q, W, H, ROW, p, in, out)) {
            printf("KERNEL_FAILED %s\n", OpenCLLastError().c_str());
            return 1;
        }
        cl->EnqueueReadBuffer(q, out, 1, 0, N * sizeof(float), op.data(), 0, nullptr, nullptr);
        cl->ReleaseMemObject(in);
        cl->ReleaseMemObject(out);
        for (int y = 0; y < H; ++y)
            for (int x = 0; x < ROW; ++x) {
                const int i = (y * ROW + x) * 4;
                if (x >= W) {
                    if (op[i] != -7.0f || op[i + 3] != -7.0f) { printf("PADDING_WRITTEN\n"); return 1; }
                    continue;
                }
                SMf3 cpu = sm_develop(smf3(ip[i], ip[i + 1], ip[i + 2]), p);
                const float gpu[3] = { op[i], op[i + 1], op[i + 2] }, ref[3] = { cpu.x, cpu.y, cpu.z };
                const int gamma = p.convert ? p.outGamma : p.nodeGamma;
                for (int k = 0; k < 3; ++k) {
                    if (std::isnan(gpu[k]) != std::isnan(ref[k])) { printf("NAN_MISMATCH\n"); return 1; }
                    // as in tests/metal_test.mm: near 0 a pure power curve turns float noise into visible code
                    // differences while the light differs by nothing
                    if (fabs(sm_decode(ref[k], gamma) - sm_decode(gpu[k], gamma)) <= 2e-5f) continue;
                    worst = fmax(worst, fabs(ref[k] - gpu[k]) / fmax(1.0, fabs(ref[k])));
                }
                if (op[i + 3] != ip[i + 3]) { printf("ALPHA_MISMATCH\n"); return 1; }
            }
    }
    // Bracketing, local fusion: the grid passes and the develop that samples them, cells of 1 and 4 pixels
    for (int cell : { 0, 4 }) {
        const DevelopParams p = bracketLocalParams(W, H, cell);
        if (p.bkLocal <= 0.0f) { printf("LOCAL_OFF\n"); return 1; }
        for (int i = 0; i < N; ++i) {
            const float r = rand() / (float)RAND_MAX;
            ip[i] = (i / 4) % 8 == 7 ? -0.05f + 1.3f * r : 0.1f + 0.7f * r;   // S-Log3 code values, some extreme
            op[i] = -7.0f;
        }
        cl_mem in = cl->CreateBuffer(ctx, SM_CL_MEM_READ_ONLY | SM_CL_MEM_COPY_HOST_PTR, N * sizeof(float), ip.data(), &err);
        cl_mem out = cl->CreateBuffer(ctx, SM_CL_MEM_READ_WRITE | SM_CL_MEM_COPY_HOST_PTR, N * sizeof(float), op.data(), &err);
        if (!RunDevelopKernelCL(q, W, H, ROW, p, in, out)) {
            printf("KERNEL_FAILED %s\n", OpenCLLastError().c_str());
            return 1;
        }
        cl->EnqueueReadBuffer(q, out, 1, 0, N * sizeof(float), op.data(), 0, nullptr, nullptr);
        cl->ReleaseMemObject(in);
        cl->ReleaseMemObject(out);
        const double d = bracketLocalDiff(p, ip.data(), op.data(), W, H, ROW);
        if (d < 0.0) { printf("LOCAL_MISMATCH\n"); return 1; }
        worst = fmax(worst, d);
    }
    printf("MAXDIFF %.8f FMA %.10g DEVICE %s\n", worst, fmaProbe(*cl, ctx, dev, q), name);
    return 0;
}
