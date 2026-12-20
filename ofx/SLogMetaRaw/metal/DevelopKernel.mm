// SPDX-License-Identifier: GPL-3.0-or-later
#include "MetalKernels.h"

#include <algorithm>

#include "MetalContext.h"
#include "../gen/MetalSource.inc"

namespace {

void dispatch2(id<MTLComputeCommandEncoder> e, id<MTLComputePipelineState> ps, int w, int h)
{
    const NSUInteger tw = ps.threadExecutionWidth;
    const NSUInteger th = std::min<NSUInteger>(16, std::max<NSUInteger>(1, ps.maxTotalThreadsPerThreadgroup / tw));
    [e dispatchThreads:MTLSizeMake(w, h, 1) threadsPerThreadgroup:MTLSizeMake(tw, th, 1)];
}

}  // namespace

bool RunDevelopKernel(void* p_CmdQ, int p_Width, int p_Height, int p_RowPixels, const DevelopParams& p_Params,
                      const float* p_Input, float* p_Output)
{
    id<MTLCommandQueue> queue = (__bridge id<MTLCommandQueue>)p_CmdQ;
    id<MTLDevice> device = queue.device;
    // Bracketing with local fusion: the grid passes of math/BracketLocal.h first, in the same command buffer
    const bool local = p_Params.bkLocal > 0.0f && p_Params.bkLw >= 2 && p_Params.bkLh >= 2;
    id<MTLComputePipelineState> pipeline =
        metalPipeline(device, kMetalDevelop, local ? "SLogMetaRawDevelopLocal" : "SLogMetaRawDevelop");
    if (!pipeline) return false;
    id<MTLComputePipelineState> down = nil, box = nil, coef = nil;
    id<MTLBuffer> plane = nil, tmp = nil;
    if (local) {
        down = metalPipeline(device, kMetalDevelop, "SLogMetaRawBkDown");
        box = metalPipeline(device, kMetalDevelop, "SLogMetaRawBkBox");
        coef = metalPipeline(device, kMetalDevelop, "SLogMetaRawBkCoef");
        const NSUInteger bytes = (NSUInteger)p_Params.bkLw * p_Params.bkLh * 2 * sizeof(float);
        // kept alive by the command buffer until it completes
        plane = [device newBufferWithLength:bytes options:MTLResourceStorageModePrivate];
        tmp = [device newBufferWithLength:bytes options:MTLResourceStorageModePrivate];
        if (!down || !box || !coef || !plane || !tmp) return false;
    }
    id<MTLBuffer> src = (__bridge id<MTLBuffer>)(void*)p_Input;
    id<MTLBuffer> dst = (__bridge id<MTLBuffer>)(void*)p_Output;
    id<MTLCommandBuffer> commands = [queue commandBuffer];
    commands.label = @"SLogMetaRawDevelop";
    id<MTLComputeCommandEncoder> encoder = [commands computeCommandEncoder];   // serial: each pass sees the last
    if (!encoder) return false;
    [encoder setBytes:&p_Width length:sizeof(int) atIndex:11];
    [encoder setBytes:&p_Height length:sizeof(int) atIndex:12];
    [encoder setBytes:&p_Params length:sizeof(DevelopParams) atIndex:13];
    [encoder setBytes:&p_RowPixels length:sizeof(int) atIndex:14];
    if (local) {
        const int lw = p_Params.bkLw, lh = p_Params.bkLh;
        [encoder setComputePipelineState:down];
        [encoder setBuffer:src offset:0 atIndex:0];
        [encoder setBuffer:plane offset:0 atIndex:1];
        dispatch2(encoder, down, lw, lh);
        for (int pass = 0; pass < 2; ++pass) {
            for (int horiz = 1; horiz >= 0; --horiz) {
                [encoder setComputePipelineState:box];
                [encoder setBuffer:horiz ? plane : tmp offset:0 atIndex:0];
                [encoder setBuffer:horiz ? tmp : plane offset:0 atIndex:1];
                [encoder setBytes:&horiz length:sizeof(int) atIndex:2];
                dispatch2(encoder, box, lw, lh);
            }
            if (pass == 0) {
                [encoder setComputePipelineState:coef];
                [encoder setBuffer:plane offset:0 atIndex:1];
                [encoder dispatchThreads:MTLSizeMake(lw * lh, 1, 1)
                   threadsPerThreadgroup:MTLSizeMake(coef.threadExecutionWidth, 1, 1)];
            }
        }
        [encoder setBuffer:plane offset:0 atIndex:1];
    }
    [encoder setComputePipelineState:pipeline];
    const NSUInteger width = pipeline.threadExecutionWidth;
    [encoder setBuffer:src offset:0 atIndex:0];
    [encoder setBuffer:dst offset:0 atIndex:8];
    [encoder dispatchThreadgroups:MTLSizeMake((p_Width + width - 1) / width, p_Height, 1)
            threadsPerThreadgroup:MTLSizeMake(width, 1, 1)];
    [encoder endEncoding];
    [commands commit];
    return true;
}

bool RunCopy(void* p_CmdQ, size_t p_Bytes, const float* p_Input, float* p_Output)
{
    id<MTLCommandQueue> queue = (__bridge id<MTLCommandQueue>)p_CmdQ;
    id<MTLBuffer> src = (__bridge id<MTLBuffer>)(void*)p_Input;
    id<MTLBuffer> dst = (__bridge id<MTLBuffer>)(void*)p_Output;
    const size_t bytes = std::min<size_t>(p_Bytes, std::min<size_t>(src.length, dst.length));
    id<MTLCommandBuffer> commands = [queue commandBuffer];
    commands.label = @"SLogMetaRawCopy";
    id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
    if (!blit) return false;
    [blit copyFromBuffer:src sourceOffset:0 toBuffer:dst destinationOffset:0 size:bytes];
    [blit endEncoding];
    [commands commit];
    return true;
}
