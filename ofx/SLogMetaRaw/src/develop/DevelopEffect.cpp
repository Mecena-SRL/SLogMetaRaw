// SPDX-License-Identifier: GPL-3.0-or-later
#include "DevelopEffect.h"
#include "ofxImageEffectExt.h"

#include <cmath>
#include <cstdio>
#include <memory>

#include "DevelopProcessor.h"
#include "../common/ImageLayout.h"
#include "ToneParams.h"

const double kPresetKelvin[] = { 0.0, 5600.0, 6500.0, 7500.0, 3200.0, 4000.0, 5500.0 };
const char* const kBracketStops[4] = { "bracketDeep", "bracketShadows", "bracketLights", "bracketExtreme" };
const char* const kBracketFc[5] = { "fcBracketDeep", "fcBracketShadows", "fcBracketMid", "fcBracketLights",
                                    "fcBracketExtreme" };

DevelopEffect::DevelopEffect(OfxImageEffectHandle p_Handle)
    : ImageEffect(p_Handle)
{
    // A missing parameter must never throw back into the host: the node disables itself instead.
    try {
        m_DstClip = fetchClip(kOfxImageEffectOutputClipName);
        m_SrcClip = fetchClip(kOfxImageEffectSimpleSourceClipName);
        m_Camera = fetchStringParam("camera");
        for (int i = 0; i < kDetailCount; ++i) m_Details[i] = fetchStringParam(kDetails[i].param);
        m_Status = fetchStringParam("status");
        m_DecodeUsing = fetchChoiceParam("decodeUsing");
        m_WBMode = fetchChoiceParam("whiteBalance");
        m_ColorSpace = fetchChoiceParam("colorSpace");
        m_Gamma = fetchChoiceParam("gamma");
        m_Rendering = fetchChoiceParam("rendering");
        m_HlVib = fetchDoubleParam("highlightVibrance");
        m_GamutCompress = fetchChoiceParam("gamutCompress");
        static const char* const gamutNames[7] = { "gamutThrCyan", "gamutThrMagenta", "gamutThrYellow", "gamutLimCyan",
                                                   "gamutLimMagenta", "gamutLimYellow", "gamutPower" };
        for (int i = 0; i < 7; ++i) m_GamutParams[i] = fetchDoubleParam(gamutNames[i]);
        m_GamutMapping = fetchChoiceParam("gamutMapping");
        m_LutSize = fetchChoiceParam("lutSize");
        m_Temp = fetchDoubleParam("colorTemp");
        m_Tint = fetchDoubleParam("tint");
        m_EI = fetchDoubleParam("exposure");
        m_FcExposure = fetchBooleanParam("fcExposure");
        m_FcTemperature = fetchBooleanParam("fcTemperature");
        m_FcTint = fetchBooleanParam("fcTint");
        m_FcZones = fetchBooleanParam("fcZones");
        m_BkReadings = fetchChoiceParam("bracketReadings");
        for (int i = 0; i < 4; ++i) m_BkStops[i] = fetchDoubleParam(kBracketStops[i]);
        for (int i = 0; i < 5; ++i) m_BkFc[i] = fetchBooleanParam(kBracketFc[i]);
        m_BkSoft = fetchDoubleParam("bracketSoftness");
        m_BkKey = fetchChoiceParam("bracketKey");
        m_BkLocal = fetchDoubleParam("bracketLocal");
        m_BkInfo = fetchStringParam("bracketInfo");
        for (const std::string& name : toneParamNames()) (void)getParam(name);   // all present, or not ready
        m_Tones.bind(*this);
        m_NodeInput = fetchChoiceParam("nodeInput");
        m_InputSpace = fetchChoiceParam("inputSpace");
        m_InputGamma = fetchChoiceParam("inputGamma");
        m_WhitePick = fetchRGBParam("whitePick");
        m_TonesMore = fetchBooleanParam("tonesMore");
        m_NodeInfo = fetchStringParam("nodeInfo");
        m_DataLevel = fetchChoiceParam("dataLevel");
        m_LevelInfo = fetchStringParam("levelInfo");
        m_MeasuredColour = fetchBooleanParam("measuredColour");
        m_MeasuredInfo = fetchStringParam("measuredInfo");
        m_BoundPath = fetchStringParam("boundPath");
        m_BoundId = fetchStringParam("boundId");
        m_ShotTemp = fetchDoubleParam("shotTemp");
        m_ShotTint = fetchDoubleParam("shotTint");
        m_ShotEI = fetchDoubleParam("shotEI");
        m_CamSpace = fetchIntParam("camSpace");
        m_CamGamma = fetchIntParam("camGamma");
        m_CamProfile = fetchIntParam("camProfile");
        m_LevelRequired = fetchIntParam("levelRequired");
        m_LevelHost = fetchIntParam("levelHost");
        m_MetaValid = fetchBooleanParam("metaValid");
        m_Unlock = fetchBooleanParam("unlockNoMeta");
        m_RefSource = fetchIntParam("refSource");
        m_SettingsVersion = fetchIntParam("settingsVersion");
        m_Ready = true;
    } catch (const std::exception& e) {
        fprintf(stderr, "Log MetaRaw: nodo disattivato, parametro mancante (%s)\n", e.what());
        return;
    } catch (...) {
        fprintf(stderr, "Log MetaRaw: nodo disattivato, parametro mancante\n");
        return;
    }
    try {
        m_RefEI = m_ShotEI->getValue();
        fetchLegacyTones(*this);
    } catch (...) {
    }
    // Some hosts refuse parameter changes while an instance is being created; beginEdit retries.
    // Only the cache here: opening a project must never wait for a reader per node.
    try {
        migrateSettings();
        syncMetadata(MetaMode::CacheOnly);
        m_Badge.attach(*this);
    } catch (...) {
    }
}

std::string DevelopEffect::sourcePath() const
{
    return getPropertySet().propGetString(kOfxImageEffectPropSrcFilePath, false);
}

void DevelopEffect::beginEdit()
{
    if (!m_Ready) return;
    try {
        migrateSettings();
        syncMetadata(MetaMode::Read);
        m_Badge.refresh(true);
    } catch (...) {
    }
}

void DevelopEffect::changedClip(const OFX::InstanceChangedArgs&, const std::string& p_ClipName)
{
    if (!m_Ready) return;
    if (p_ClipName == kOfxImageEffectSimpleSourceClipName) syncMetadata(MetaMode::Read);
    m_Badge.refresh(false);
}

void DevelopEffect::changedParam(const OFX::InstanceChangedArgs& p_Args, const std::string& p_ParamName)
{
    if (!m_Ready) return;
    const bool user = (p_Args.reason == OFX::eChangeUserEdit);
    if (p_ParamName == "reload") {
        syncMetadata(MetaMode::Reload);
    } else if (p_ParamName == "exportLut") {
        exportLut(p_Args.time);
    } else if (p_ParamName == "version") {
        m_Badge.clicked();
    } else if (p_ParamName == "unlockNoMeta" && user) {
        onUnlockChanged();
    } else if ((p_ParamName == "shotEI" || p_ParamName == "shotTemp" || p_ParamName == "shotTint") && user) {
        onReferenceChanged(p_ParamName);
    } else if (p_ParamName == "whitePick" && user) {
        pickWhite();
    } else if (p_ParamName == "inputReset") {
        m_InputSpace->setValue(0);
        m_InputGamma->setValue(0);
        updateEnabledness();
        refreshNodeInfo();
    } else if (p_ParamName == "levelReset") {
        m_DataLevel->setValue(0);
        updateEnabledness();
        refreshNodeInfo();
    } else if (p_ParamName == "rendering" && user) {
        proposeGamut();
        updateEnabledness();
        refreshNodeInfo();
    } else if (p_ParamName == "gamutCompress") {
        updateEnabledness();
    } else if (p_ParamName == "tonesMore") {
        updateEnabledness();
    } else if (p_ParamName == "decodeUsing") {
        updateEnabledness();
    } else if (p_ParamName == "inputSpace" || p_ParamName == "inputGamma" || p_ParamName == "dataLevel"
               || p_ParamName == "measuredColour") {
        updateEnabledness();
        refreshNodeInfo();
    } else if (p_ParamName == "fcExposure" || p_ParamName == "fcTemperature" || p_ParamName == "fcTint"
               || p_ParamName == "fcZones" || p_ParamName.compare(0, 9, "fcBracket") == 0) {
        if (user) {   // the views measure different things: only one can be on
            OFX::BooleanParam* const toggles[] = { m_FcExposure, m_FcTemperature, m_FcTint, m_FcZones, m_BkFc[0],
                                                   m_BkFc[1], m_BkFc[2], m_BkFc[3], m_BkFc[4] };
            for (OFX::BooleanParam* t : toggles)
                if (p_ParamName != t->getName() && t->getValue()) t->setValue(false);
        }
        refreshNodeInfo();
    } else if (p_ParamName == "bracketReadings" || p_ParamName == "bracketLocal") {
        updateEnabledness();
        refreshNodeInfo();
    } else if (p_ParamName.compare(0, 7, "bracket") == 0 || (p_ParamName == "exposure" && user)) {
        refreshNodeInfo();
    } else if (p_ParamName == "toneReset") {
        resetTones(*this);
        m_LegacyNote.clear();
        updateEnabledness();
        refreshNodeInfo();
    } else if (p_ParamName == "zoneReset") {
        resetZones(*this);
        updateEnabledness();
    } else if (user && !m_LegacyNote.empty() && p_ParamName.compare(0, 4, "tone") == 0) {
        clearLegacyTones(*this);   // the first edit of the new tones retires the 1.1 values and their note
        m_LegacyNote.clear();
        refreshNodeInfo();
    } else if (p_ParamName == "whiteBalance" && user) {
        int wb = 0;
        m_WBMode->getValue(wb);
        if (wb == 0) {
            m_Temp->setValue(m_ShotTemp->getValue());
            m_Tint->setValue(m_ShotTint->getValue());
        } else if (wb > 0 && wb < kWBCustom) {
            m_Temp->setValue(kPresetKelvin[wb]);
            m_Tint->setValue(0.0);
        }
    } else if ((p_ParamName == "colorTemp" || p_ParamName == "tint") && user) {
        int wb = 0;
        m_WBMode->getValue(wb);
        if (wb != kWBCustom) m_WBMode->setValue(kWBCustom);   // like Camera Raw: moving a slider means Custom
    }
    if (p_ParamName != "version") m_Badge.refresh(false);
}

bool DevelopEffect::isIdentity(const OFX::IsIdentityArguments& p_Args, OFX::Clip*& p_IdentityClip, double& p_IdentityTime)
{
    if (!m_Ready) {
        p_IdentityClip = m_SrcClip;
        p_IdentityTime = p_Args.time;
        return true;
    }
    DevelopParams p;
    buildParams(p_Args.time, p);
    const bool neutral = p.levelFix == 0 && p.fcMode == 0
                         && (p.bypass || (p.convert == 0 && std::fabs(p.expo - 1.0f) < 1e-6f
                         && std::fabs(p.ratioL - 1.0f) < 1e-6f && std::fabs(p.ratioM - 1.0f) < 1e-6f
                         && std::fabs(p.ratioS - 1.0f) < 1e-6f
                         && p.toneOn == 0 && p.colorOn == 0 && p.curve.roofOn == 0 && p.gcOn == 0 && p.gmOn == 0
                         && p.bkN == 0));
    if (neutral) {
        p_IdentityClip = m_SrcClip;
        p_IdentityTime = p_Args.time;
    }
    return neutral;
}

void DevelopEffect::render(const OFX::RenderArguments& p_Args)
{
    if (!m_Ready || !m_DstClip || !m_SrcClip) return;
    if (m_DstClip->getPixelDepth() != OFX::eBitDepthFloat || m_DstClip->getPixelComponents() != OFX::ePixelComponentRGBA)
        OFX::throwSuiteStatusException(kOfxStatErrUnsupported);
    std::unique_ptr<OFX::Image> dst(m_DstClip->fetchImage(p_Args.time));
    std::unique_ptr<OFX::Image> src(m_SrcClip->fetchImage(p_Args.time));
    if (!dst || !src) OFX::throwSuiteStatusException(kOfxStatErrValue);
    if (src->getPixelDepth() != dst->getPixelDepth() || src->getPixelComponents() != dst->getPixelComponents())
        OFX::throwSuiteStatusException(kOfxStatErrValue);
    // the Metal and OpenCL kernels walk dst with the src geometry; the CPU path addresses each image on its own
#ifdef __APPLE__
    if (p_Args.isEnabledMetalRender && !sameLayout(*src, *dst)) OFX::throwSuiteStatusException(kOfxStatErrImageFormat);
#else
    if (p_Args.isEnabledOpenCLRender && !sameLayout(*src, *dst)) OFX::throwSuiteStatusException(kOfxStatErrImageFormat);
#endif
    DevelopParams params;
    buildParams(p_Args.time, params);
    const OfxRectI& sb = src->getBounds();
    sm_set_bracket_grid(&params, sb.x2 - sb.x1, sb.y2 - sb.y1, params.bkLocal);
    DevelopProcessor processor(*this);
    processor.setDstImg(dst.get());
    processor.setSrcImg(src.get());
    processor.setGPURenderArgs(p_Args);
    processor.setRenderWindow(p_Args.renderWindow);
    processor.setParams(params);
    processor.process();
    if (processor.failed()) OFX::throwSuiteStatusException(kOfxStatFailed);
}
