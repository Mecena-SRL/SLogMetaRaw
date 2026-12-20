// SPDX-License-Identifier: GPL-3.0-or-later
#include "OpenCLKernels.h"

#include <cstdlib>
#include <cstring>
#include <initializer_list>
#include <map>
#include <mutex>
#include <utility>
#include <vector>

#if defined(_WIN32)
#include <windows.h>
#else
#include <dlfcn.h>
#endif

#include "OpenCLApi.h"
#include "../gen/OpenCLSource.inc"

namespace {

std::mutex g_Lock;          // kernel objects are not thread safe (clSetKernelArg): one render enqueues at a time
std::string g_LastError;

void* loadLibrary()
{
#if defined(_WIN32)
    // the ICD loader the GPU drivers install in System32, never a copy next to the host executable
    return (void*)LoadLibraryExA("OpenCL.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
#elif defined(__APPLE__)
    return nullptr;         // macOS renders with Metal
#else
    void* h = dlopen("libOpenCL.so.1", RTLD_NOW | RTLD_LOCAL);
    return h ? h : dlopen("libOpenCL.so", RTLD_NOW | RTLD_LOCAL);
#endif
}

void* symbol(void* p_Lib, const char* p_Name)
{
#if defined(_WIN32)
    return (void*)GetProcAddress((HMODULE)p_Lib, p_Name);
#else
    return dlsym(p_Lib, p_Name);
#endif
}

template <typename F> bool bind(void* p_Lib, F& p_Fn, const char* p_Name)
{
    p_Fn = reinterpret_cast<F>(symbol(p_Lib, p_Name));
    return p_Fn != nullptr;
}

const SMOpenCL* load()
{
    void* lib = loadLibrary();
    if (!lib) return nullptr;
    static SMOpenCL cl;
    const bool ok = bind(lib, cl.GetCommandQueueInfo, "clGetCommandQueueInfo")
        && bind(lib, cl.GetDeviceInfo, "clGetDeviceInfo") && bind(lib, cl.RetainContext, "clRetainContext")
        && bind(lib, cl.CreateProgramWithSource, "clCreateProgramWithSource")
        && bind(lib, cl.BuildProgram, "clBuildProgram") && bind(lib, cl.GetProgramBuildInfo, "clGetProgramBuildInfo")
        && bind(lib, cl.ReleaseProgram, "clReleaseProgram") && bind(lib, cl.CreateKernel, "clCreateKernel")
        && bind(lib, cl.SetKernelArg, "clSetKernelArg") && bind(lib, cl.CreateBuffer, "clCreateBuffer")
        && bind(lib, cl.ReleaseMemObject, "clReleaseMemObject")
        && bind(lib, cl.EnqueueNDRangeKernel, "clEnqueueNDRangeKernel")
        && bind(lib, cl.GetPlatformIDs, "clGetPlatformIDs") && bind(lib, cl.GetDeviceIDs, "clGetDeviceIDs")
        && bind(lib, cl.CreateContext, "clCreateContext") && bind(lib, cl.CreateCommandQueue, "clCreateCommandQueue")
        && bind(lib, cl.EnqueueWriteBuffer, "clEnqueueWriteBuffer")
        && bind(lib, cl.EnqueueReadBuffer, "clEnqueueReadBuffer") && bind(lib, cl.Finish, "clFinish");
    return ok ? &cl : nullptr;   // the library stays loaded: kernels built from it live as long as the plugin
}

// One program per context and device, built on first use. The context is retained so that its address can never
// be reused by another context while the cache holds kernels made for it.
struct Built {
    cl_kernel develop = nullptr;
    cl_kernel local = nullptr, down = nullptr, box = nullptr, coef = nullptr;   // Bracketing, local fusion
    bool failed = false;
};
std::map<std::pair<cl_context, cl_device_id>, Built> g_Programs;

const Built* program(const SMOpenCL& cl, cl_context p_Ctx, cl_device_id p_Dev)
{
    auto key = std::make_pair(p_Ctx, p_Dev);
    auto it = g_Programs.find(key);
    if (it != g_Programs.end()) return it->second.failed ? nullptr : &it->second;
    Built& b = g_Programs[key];
    b.failed = true;
    cl.RetainContext(p_Ctx);
    const char* sources[] = { kOpenCLPrelude, kOpenCLDevelop };
    cl_int err = 0;
    cl_program prog = cl.CreateProgramWithSource(p_Ctx, 2, sources, nullptr, &err);
    if (!prog || err != SM_CL_SUCCESS) {
        g_LastError = "clCreateProgramWithSource " + std::to_string(err);
        return nullptr;
    }
    // correctly rounded / and sqrt like the CPU build, where the device has them (an optional OpenCL 1.2 feature)
    cl_bitfield fp = 0;
    cl.GetDeviceInfo(p_Dev, SM_CL_DEVICE_SINGLE_FP_CONFIG, sizeof(fp), &fp, nullptr);
    std::string options = "-cl-std=CL1.2";
    if (fp & SM_CL_FP_CORRECTLY_ROUNDED_DIVIDE_SQRT) options += " -cl-fp32-correctly-rounded-divide-sqrt";
    err = cl.BuildProgram(prog, 1, &p_Dev, options.c_str(), nullptr, nullptr);
    if (err != SM_CL_SUCCESS) {
        size_t n = 0;
        cl.GetProgramBuildInfo(prog, p_Dev, SM_CL_PROGRAM_BUILD_LOG, 0, nullptr, &n);
        std::vector<char> log(n + 1, 0);
        if (n) cl.GetProgramBuildInfo(prog, p_Dev, SM_CL_PROGRAM_BUILD_LOG, n, log.data(), nullptr);
        g_LastError = "clBuildProgram " + std::to_string(err) + ": " + log.data();
        cl.ReleaseProgram(prog);
        return nullptr;
    }
    cl_int e[5] = {};
    b.develop = cl.CreateKernel(prog, "SLogMetaRawDevelop", &e[0]);
    b.local = cl.CreateKernel(prog, "SLogMetaRawDevelopLocal", &e[1]);
    b.down = cl.CreateKernel(prog, "SLogMetaRawBkDown", &e[2]);
    b.box = cl.CreateKernel(prog, "SLogMetaRawBkBox", &e[3]);
    b.coef = cl.CreateKernel(prog, "SLogMetaRawBkCoef", &e[4]);
    cl.ReleaseProgram(prog);   // the kernels keep the program alive
    for (cl_int x : e) err |= x;
    if (!b.develop || !b.local || !b.down || !b.box || !b.coef || err != SM_CL_SUCCESS) {
        g_LastError = "clCreateKernel " + std::to_string(err);
        return nullptr;
    }
    b.failed = false;
    return &b;
}

}  // namespace

const SMOpenCL* smOpenCL()
{
    static const SMOpenCL* cl = load();
    return cl;
}

bool OpenCLAvailable() { return smOpenCL() != nullptr; }

bool OpenCLRenderEnabled()
{
    const char* v = std::getenv("SLOGMETARAW_OPENCL");
    return v && std::strcmp(v, "1") == 0 && OpenCLAvailable();
}

std::string OpenCLLastError()
{
    std::lock_guard<std::mutex> lock(g_Lock);
    return g_LastError;
}

bool RunDevelopKernelCL(void* p_CmdQ, int p_Width, int p_Height, int p_RowPixels, const DevelopParams& p_Params,
                        const void* p_Input, void* p_Output)
{
    const SMOpenCL* cl = smOpenCL();
    if (!cl || !p_CmdQ || !p_Input || !p_Output || p_Width <= 0 || p_Height <= 0) return false;
    cl_command_queue queue = (cl_command_queue)p_CmdQ;
    std::lock_guard<std::mutex> lock(g_Lock);
    cl_context ctx = nullptr;
    cl_device_id dev = nullptr;
    if (cl->GetCommandQueueInfo(queue, SM_CL_QUEUE_CONTEXT, sizeof(ctx), &ctx, nullptr) != SM_CL_SUCCESS
        || cl->GetCommandQueueInfo(queue, SM_CL_QUEUE_DEVICE, sizeof(dev), &dev, nullptr) != SM_CL_SUCCESS) {
        g_LastError = "clGetCommandQueueInfo";
        return false;
    }
    const Built* b = program(*cl, ctx, dev);
    if (!b) return false;
    cl_int err = 0;
    // the parameters travel in a small constant buffer: a struct kernel argument may exceed the 1 KB minimum of
    // CL_DEVICE_MAX_PARAMETER_SIZE. Released at once: OpenCL frees it when the kernel is done with it.
    cl_mem params = cl->CreateBuffer(ctx, SM_CL_MEM_READ_ONLY | SM_CL_MEM_COPY_HOST_PTR, sizeof(DevelopParams),
                                     const_cast<DevelopParams*>(&p_Params), &err);
    if (!params || err != SM_CL_SUCCESS) {
        g_LastError = "clCreateBuffer " + std::to_string(err);
        return false;
    }
    cl_mem in = (cl_mem)p_Input, out = (cl_mem)p_Output;
    // Bracketing with local fusion: the grid passes of math/BracketLocal.h first, on the same in-order queue
    const bool local = p_Params.bkLocal > 0.0f && p_Params.bkLw >= 2 && p_Params.bkLh >= 2;
    cl_mem plane = nullptr, tmp = nullptr;
    auto run = [&](cl_kernel k, int dims, size_t gx, size_t gy) {
        if (err != SM_CL_SUCCESS) return;
        const size_t global[2] = { gx, gy };
        err = cl->EnqueueNDRangeKernel(queue, k, dims, nullptr, global, nullptr, 0, nullptr, nullptr);
        if (err != SM_CL_SUCCESS) g_LastError = "clEnqueueNDRangeKernel " + std::to_string(err);
    };
    auto args = [&](cl_kernel k, std::initializer_list<std::pair<size_t, const void*>> list) {
        cl_uint i = 0;
        for (const auto& a : list) err |= cl->SetKernelArg(k, i++, a.first, a.second);
        if (err != SM_CL_SUCCESS) g_LastError = "clSetKernelArg";
    };
    if (local) {
        const size_t lw = (size_t)p_Params.bkLw, lh = (size_t)p_Params.bkLh, bytes = lw * lh * 2 * sizeof(float);
        plane = cl->CreateBuffer(ctx, SM_CL_MEM_READ_WRITE, bytes, nullptr, &err);
        if (err == SM_CL_SUCCESS) tmp = cl->CreateBuffer(ctx, SM_CL_MEM_READ_WRITE, bytes, nullptr, &err);
        if (err != SM_CL_SUCCESS) g_LastError = "clCreateBuffer " + std::to_string(err);
        args(b->down, { { sizeof(int), &p_Width }, { sizeof(int), &p_Height }, { sizeof(int), &p_RowPixels },
                        { sizeof(cl_mem), &params }, { sizeof(cl_mem), &in }, { sizeof(cl_mem), &plane } });
        run(b->down, 2, lw, lh);
        for (int pass = 0; pass < 2; ++pass) {
            for (int horiz = 1; horiz >= 0; --horiz) {
                cl_mem* from = horiz ? &plane : &tmp;
                cl_mem* to = horiz ? &tmp : &plane;
                args(b->box, { { sizeof(cl_mem), &params }, { sizeof(cl_mem), from }, { sizeof(cl_mem), to },
                               { sizeof(int), &horiz } });
                run(b->box, 2, lw, lh);   // enqueued with its arguments copied: the next SetKernelArg is safe
            }
            if (pass == 0) {
                args(b->coef, { { sizeof(cl_mem), &params }, { sizeof(cl_mem), &plane } });
                run(b->coef, 1, lw * lh, 1);
            }
        }
    }
    cl_kernel k = local ? b->local : b->develop;
    args(k, { { sizeof(int), &p_Width }, { sizeof(int), &p_Height }, { sizeof(int), &p_RowPixels },
              { sizeof(cl_mem), &params }, { sizeof(cl_mem), &in }, { sizeof(cl_mem), &out } });
    if (local) err |= cl->SetKernelArg(k, 6, sizeof(cl_mem), &plane);
    run(k, 2, (size_t)p_Width, (size_t)p_Height);
    // released at once: OpenCL frees them when the enqueued kernels are done with them
    if (plane) cl->ReleaseMemObject(plane);
    if (tmp) cl->ReleaseMemObject(tmp);
    cl->ReleaseMemObject(params);
    return err == SM_CL_SUCCESS;
}
