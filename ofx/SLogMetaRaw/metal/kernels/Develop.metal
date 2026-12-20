// SPDX-License-Identifier: GPL-3.0-or-later
// Compiled at runtime after kMetalPrelude (metal_stdlib + DevelopMath.h).
kernel void SLogMetaRawDevelop(constant int& p_Width [[buffer(11)]], constant int& p_Height [[buffer(12)]],
                               constant DevelopParams& p_Params [[buffer(13)]],
                               constant int& p_RowPixels [[buffer(14)]],
                               const device float* p_Input [[buffer(0)]], device float* p_Output [[buffer(8)]],
                               uint2 id [[thread_position_in_grid]])
{
    if ((int)id.x >= p_Width || (int)id.y >= p_Height) return;
    const int i = ((int)id.y * p_RowPixels + (int)id.x) * 4;
    const SMf3 in = smf3(p_Input[i], p_Input[i + 1], p_Input[i + 2]);
    SMf3 o = sm_develop(in, p_Params);
    p_Output[i] = o.x;
    p_Output[i + 1] = o.y;
    p_Output[i + 2] = o.z;
    p_Output[i + 3] = sm_develop_alpha(in, p_Input[i + 3], p_Params);
}

// Bracketing, local fusion (math/BracketLocal.h): the grid passes, then the develop reading the grid.
kernel void SLogMetaRawBkDown(constant int& p_Width [[buffer(11)]], constant int& p_Height [[buffer(12)]],
                              constant DevelopParams& p_Params [[buffer(13)]], constant int& p_RowPixels [[buffer(14)]],
                              const device float* p_Input [[buffer(0)]], device float* p_Plane [[buffer(1)]],
                              uint2 id [[thread_position_in_grid]])
{
    if ((int)id.x >= p_Params.bkLw || (int)id.y >= p_Params.bkLh) return;
    sm_bkl_down((int)id.x, (int)id.y, p_Input, p_Width, p_Height, p_RowPixels, p_Plane, p_Params);
}

kernel void SLogMetaRawBkBox(constant DevelopParams& p_Params [[buffer(13)]], const device float* p_Src [[buffer(0)]],
                             device float* p_Dst [[buffer(1)]], constant int& p_Horiz [[buffer(2)]],
                             uint2 id [[thread_position_in_grid]])
{
    if ((int)id.x >= p_Params.bkLw || (int)id.y >= p_Params.bkLh) return;
    sm_bkl_box((int)id.x, (int)id.y, p_Src, p_Dst, p_Horiz, p_Params);
}

kernel void SLogMetaRawBkCoef(constant DevelopParams& p_Params [[buffer(13)]], device float* p_Plane [[buffer(1)]],
                              uint id [[thread_position_in_grid]])
{
    if ((int)id >= p_Params.bkLw * p_Params.bkLh) return;
    sm_bkl_coef((int)id, p_Plane, p_Params);
}

kernel void SLogMetaRawDevelopLocal(constant int& p_Width [[buffer(11)]], constant int& p_Height [[buffer(12)]],
                                    constant DevelopParams& p_Params [[buffer(13)]],
                                    constant int& p_RowPixels [[buffer(14)]],
                                    const device float* p_Input [[buffer(0)]], const device float* p_Plane [[buffer(1)]],
                                    device float* p_Output [[buffer(8)]], uint2 id [[thread_position_in_grid]])
{
    if ((int)id.x >= p_Width || (int)id.y >= p_Height) return;
    const int i = ((int)id.y * p_RowPixels + (int)id.x) * 4;
    const SMf3 in = smf3(p_Input[i], p_Input[i + 1], p_Input[i + 2]);
    const SMf3 ab = sm_bkl_sample((int)id.x, (int)id.y, p_Plane, p_Params);
    SMf3 o = sm_develop_at(in, ab.x, ab.y, p_Params);
    p_Output[i] = o.x;
    p_Output[i + 1] = o.y;
    p_Output[i + 2] = o.z;
    p_Output[i + 3] = sm_develop_alpha_at(in, p_Input[i + 3], ab.x, ab.y, p_Params);
}

// Test only: out = a*b + c must round like the CPU build (no fused multiply-add).
kernel void SLogMetaRawFmaProbe(const device float* p_In [[buffer(0)]], device float* p_Out [[buffer(1)]],
                                uint id [[thread_position_in_grid]])
{
    p_Out[id] = p_In[id * 3] * p_In[id * 3 + 1] + p_In[id * 3 + 2];
}
