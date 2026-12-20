// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <algorithm>
#include <vector>

#include "ofxsImageEffect.h"
#include "ofxsProcessing.h"

#include "../../gen/DevelopMath.h"
#include "../../metal/MetalKernels.h"
#include "../../opencl/OpenCLKernels.h"

class DevelopProcessor : public OFX::ImageProcessor
{
public:
    explicit DevelopProcessor(OFX::ImageEffect& p_Instance) : OFX::ImageProcessor(p_Instance) {}

    void processImagesMetal() override
    {
#ifdef __APPLE__
        const OfxRectI& b = _srcImg->getBounds();
        _failed = !RunDevelopKernel(_pMetalCmdQ, b.x2 - b.x1, b.y2 - b.y1, _srcImg->getRowBytes() / 16, _params,
                                    static_cast<float*>(_srcImg->getPixelData()),
                                    static_cast<float*>(_dstImg->getPixelData()));
#endif
    }

    // Windows / Linux, offered only when OpenCLRenderEnabled(): the pixel pointers are cl_mem buffers
    void processImagesOpenCL() override
    {
#ifndef __APPLE__
        const OfxRectI& b = _srcImg->getBounds();
        _failed = !RunDevelopKernelCL(_pOpenCLCmdQ, b.x2 - b.x1, b.y2 - b.y1, _srcImg->getRowBytes() / 16, _params,
                                      _srcImg->getPixelData(), _dstImg->getPixelData());
#endif
    }

    // CPU: the local fusion's grid (math/BracketLocal.h) over the whole source, before the rows are shared out
    void preProcess() override
    {
        _plane.clear();
        if (_isEnabledMetalRender || _isEnabledOpenCLRender || _params.bkLocal <= 0.0f || !_srcImg) return;
        const OfxRectI& b = _srcImg->getBounds();
        const int w = b.x2 - b.x1, h = b.y2 - b.y1, row = _srcImg->getRowBytes() / 16;
        const float* img = static_cast<const float*>(_srcImg->getPixelData());
        const size_t n = (size_t)_params.bkLw * _params.bkLh * 2;
        _plane.assign(n, 0.0f);
        std::vector<float> tmp(n);
        sm_bkl_planes(img, w, h, row, &_params, _plane.data(), tmp.data());
    }

    void multiThreadProcessImages(OfxRectI p_ProcWindow) override
    {
        const OfxRectI b = _srcImg ? _srcImg->getBounds() : OfxRectI{0, 0, 0, 0};
        const int sx1 = std::max(p_ProcWindow.x1, b.x1), sx2 = std::min(p_ProcWindow.x2, b.x2);
        for (int y = p_ProcWindow.y1; y < p_ProcWindow.y2; ++y) {
            if (_effect.abort()) break;
            float* dst = static_cast<float*>(_dstImg->getPixelAddress(p_ProcWindow.x1, y));
            if (!dst) continue;
            const float* row = sx1 < sx2 && y >= b.y1 && y < b.y2
                ? static_cast<const float*>(_srcImg->getPixelAddress(sx1, y)) : nullptr;
            for (int x = p_ProcWindow.x1; x < p_ProcWindow.x2; ++x, dst += 4) {
                if (row && x >= sx1 && x < sx2) {
                    const float* src = row + (size_t)(x - sx1) * 4;
                    const SMf3 in = smf3(src[0], src[1], src[2]);
                    const SMf3 ab = _plane.empty() ? smf3(1.0f, 0.0f, 0.0f)
                                                   : sm_bkl_sample(x - b.x1, y - b.y1, _plane.data(), _params);
                    const SMf3 o = sm_develop_at(in, ab.x, ab.y, _params);
                    dst[0] = o.x; dst[1] = o.y; dst[2] = o.z;
                    dst[3] = sm_develop_alpha_at(in, src[3], ab.x, ab.y, _params);
                } else {
                    dst[0] = dst[1] = dst[2] = dst[3] = 0.0f;
                }
            }
        }
    }

    void setSrcImg(OFX::Image* p_Src) { _srcImg = p_Src; }
    void setParams(const DevelopParams& p) { _params = p; }
    bool failed() const { return _failed; }

private:
    OFX::Image* _srcImg = nullptr;
    DevelopParams _params = {};
    bool _failed = false;
    std::vector<float> _plane;   // the local fusion's a, b per grid cell (CPU)
};
