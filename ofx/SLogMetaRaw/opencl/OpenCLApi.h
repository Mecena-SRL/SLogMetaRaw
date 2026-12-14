// SPDX-License-Identifier: GPL-3.0-or-later
// The few OpenCL 1.2 entry points the plugin and its tests use, loaded at runtime: no OpenCL SDK is needed to build
// and the plugin loads on a machine without an OpenCL driver. Types and constants as in Khronos' cl.h.
#pragma once
#include <cstddef>
#include <cstdint>

#if defined(_WIN32)
#define SM_CL_CALL __stdcall
#else
#define SM_CL_CALL
#endif

typedef int32_t cl_int;
typedef uint32_t cl_uint;
typedef uint64_t cl_bitfield;
typedef struct _cl_platform_id* cl_platform_id;
typedef struct _cl_device_id* cl_device_id;
typedef struct _cl_context* cl_context;
typedef struct _cl_command_queue* cl_command_queue;
typedef struct _cl_mem* cl_mem;
typedef struct _cl_program* cl_program;
typedef struct _cl_kernel* cl_kernel;
typedef struct _cl_event* cl_event;

enum : cl_uint {
    SM_CL_SUCCESS = 0,
    SM_CL_DEVICE_SINGLE_FP_CONFIG = 0x101B,
    SM_CL_DEVICE_NAME = 0x102B,
    SM_CL_QUEUE_CONTEXT = 0x1090,
    SM_CL_QUEUE_DEVICE = 0x1091,
    SM_CL_PROGRAM_BUILD_LOG = 0x1183,
};
static const cl_bitfield SM_CL_DEVICE_TYPE_ALL = 0xFFFFFFFFu;
static const cl_bitfield SM_CL_FP_CORRECTLY_ROUNDED_DIVIDE_SQRT = 1u << 7;
static const cl_bitfield SM_CL_MEM_READ_WRITE = 1u << 0;
static const cl_bitfield SM_CL_MEM_READ_ONLY = 1u << 2;
static const cl_bitfield SM_CL_MEM_COPY_HOST_PTR = 1u << 5;

struct SMOpenCL {
    // used by the plugin
    cl_int (SM_CL_CALL* GetCommandQueueInfo)(cl_command_queue, cl_uint, size_t, void*, size_t*);
    cl_int (SM_CL_CALL* GetDeviceInfo)(cl_device_id, cl_uint, size_t, void*, size_t*);
    cl_int (SM_CL_CALL* RetainContext)(cl_context);
    cl_program (SM_CL_CALL* CreateProgramWithSource)(cl_context, cl_uint, const char**, const size_t*, cl_int*);
    cl_int (SM_CL_CALL* BuildProgram)(cl_program, cl_uint, const cl_device_id*, const char*,
                                      void (SM_CL_CALL*)(cl_program, void*), void*);
    cl_int (SM_CL_CALL* GetProgramBuildInfo)(cl_program, cl_device_id, cl_uint, size_t, void*, size_t*);
    cl_int (SM_CL_CALL* ReleaseProgram)(cl_program);
    cl_kernel (SM_CL_CALL* CreateKernel)(cl_program, const char*, cl_int*);
    cl_int (SM_CL_CALL* SetKernelArg)(cl_kernel, cl_uint, size_t, const void*);
    cl_mem (SM_CL_CALL* CreateBuffer)(cl_context, cl_bitfield, size_t, void*, cl_int*);
    cl_int (SM_CL_CALL* ReleaseMemObject)(cl_mem);
    cl_int (SM_CL_CALL* EnqueueNDRangeKernel)(cl_command_queue, cl_kernel, cl_uint, const size_t*, const size_t*,
                                              const size_t*, cl_uint, const cl_event*, cl_event*);
    // used only by the tests, which make their own context
    cl_int (SM_CL_CALL* GetPlatformIDs)(cl_uint, cl_platform_id*, cl_uint*);
    cl_int (SM_CL_CALL* GetDeviceIDs)(cl_platform_id, cl_bitfield, cl_uint, cl_device_id*, cl_uint*);
    cl_context (SM_CL_CALL* CreateContext)(const intptr_t*, cl_uint, const cl_device_id*,
                                           void (SM_CL_CALL*)(const char*, const void*, size_t, void*), void*, cl_int*);
    cl_command_queue (SM_CL_CALL* CreateCommandQueue)(cl_context, cl_device_id, cl_bitfield, cl_int*);
    cl_int (SM_CL_CALL* EnqueueWriteBuffer)(cl_command_queue, cl_mem, cl_uint, size_t, size_t, const void*, cl_uint,
                                            const cl_event*, cl_event*);
    cl_int (SM_CL_CALL* EnqueueReadBuffer)(cl_command_queue, cl_mem, cl_uint, size_t, size_t, void*, cl_uint,
                                           const cl_event*, cl_event*);
    cl_int (SM_CL_CALL* Finish)(cl_command_queue);
};

// The loaded entry points, or null when there is no OpenCL library (looked up once).
const SMOpenCL* smOpenCL();
