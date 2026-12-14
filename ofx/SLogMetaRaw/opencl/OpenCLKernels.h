// SPDX-License-Identifier: GPL-3.0-or-later
// OpenCL render on Windows and Linux (any vendor: NVIDIA, AMD, Intel). The host hands the plugin its cl_command_queue
// and cl_mem buffers (ofxGPURender.h); kernels are enqueued on that queue and never waited for. OpenCL is loaded at
// runtime (OpenCL.dll, libOpenCL.so.1): without a driver the plugin still loads and renders on the CPU.
// A false return means nothing was enqueued: the caller falls back or fails the render.
#pragma once
#include <string>

#include "../gen/DevelopMath.h"

// True when the OpenCL library could be loaded and has every entry point the plugin uses.
bool OpenCLAvailable();
// Whether the Develop node offers OpenCL render to the host: off unless SLOGMETARAW_OPENCL=1 while it is
// unverified in a real Resolve (the kernel itself is verified against the CPU path by tests/opencl_test.cpp).
bool OpenCLRenderEnabled();
// p_Input, p_Output: cl_mem buffers of RGBA float pixels, p_RowPixels pixels per row.
bool RunDevelopKernelCL(void* p_CmdQ, int p_Width, int p_Height, int p_RowPixels, const DevelopParams& p_Params,
                        const void* p_Input, void* p_Output);
// The last build log, or the reason the last call failed (tests and diagnostics).
std::string OpenCLLastError();
