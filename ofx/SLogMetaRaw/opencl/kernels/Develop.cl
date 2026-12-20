// SPDX-License-Identifier: GPL-3.0-or-later
// OpenCL C 1.2, compiled at runtime after kOpenCLPrelude (DevelopMath.h): the same pixel maths as the CPU and Metal.
// Buffers as Resolve hands them to an OpenCL plugin: RGBA float, p_RowPixels pixels per row.
__kernel void SLogMetaRawDevelop(int p_Width, int p_Height, int p_RowPixels, __constant DevelopParams* p_Params,
                                 __global const float* p_Input, __global float* p_Output)
{
    const int x = get_global_id(0), y = get_global_id(1);
    if (x >= p_Width || y >= p_Height) return;
    const int i = (y * p_RowPixels + x) * 4;
    const SMf3 in = smf3(p_Input[i], p_Input[i + 1], p_Input[i + 2]);
    const SMf3 o = sm_develop(in, *p_Params);
    p_Output[i] = o.x;
    p_Output[i + 1] = o.y;
    p_Output[i + 2] = o.z;
    p_Output[i + 3] = sm_develop_alpha(in, p_Input[i + 3], *p_Params);
}

// Test only: out = a*b + c must round like the CPU build (no fused multiply-add).
__kernel void SLogMetaRawFmaProbe(__global const float* p_In, __global float* p_Out)
{
    const int id = get_global_id(0);
    p_Out[id] = p_In[id * 3] * p_In[id * 3 + 1] + p_In[id * 3 + 2];
}
