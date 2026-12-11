// SPDX-License-Identifier: GPL-3.0-or-later
#include "CameraColour.h"

#include <cstdio>

#include "../../gen/CameraColour.h"

int cameraProfile(const std::string& p_Model, int p_Gamut)
{
    for (int i = 0; i < kCameraProfileCount; ++i)
        if (p_Model == kCameraProfiles[i].model && p_Gamut == kCameraProfiles[i].gamut) return i;
    return -1;
}

bool cameraMeasured(int p_Profile) { return p_Profile >= 0 && p_Profile < kCameraProfileCount; }

bool setCameraColour(int p_Profile, double p_Kelvin, DevelopParams* p)
{
    if (!cameraMeasured(p_Profile) || !(p_Kelvin > 0.0)) return false;
    sm_set_measured(p, kCameraMeasures + kCameraProfiles[p_Profile].first, kCameraProfiles[p_Profile].count, p_Kelvin);
    return true;
}

std::string cameraProfileText(int p_Profile, double p_Kelvin)
{
    if (!cameraMeasured(p_Profile)) return "Nessuna misura per questa camera: la spunta resta spenta";
    const SMCameraProfile& pr = kCameraProfiles[p_Profile];
    std::string lights;
    double before = 0.0, after = 0.0;
    for (int i = 0; i < pr.count; ++i) {
        const SMCameraMeasure& m = kCameraMeasures[pr.first + i];
        lights += (i ? " e " : "") + std::to_string((int)m.kelvin) + " K";
        before += m.deBefore / pr.count;
        after += m.deAfter / pr.count;
    }
    char buf[160];
    snprintf(buf, sizeof(buf), " · ΔE2000 medio sulla carta %.1f -> %.1f · applicata a %d K", before, after,
             (int)p_Kelvin);
    return "Misurata a " + lights + buf;
}
