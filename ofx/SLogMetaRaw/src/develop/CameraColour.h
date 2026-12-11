// SPDX-License-Identifier: GPL-3.0-or-later
// Colori misurati: the cameras measured on a ColorChecker (tools/camera_colour.py -> gen/CameraColour.h).
#pragma once
#include <string>

#include "../../gen/DevelopMath.h"

// Index of the profile of this camera model in this gamut, -1 when it was never measured.
int cameraProfile(const std::string& p_Model, int p_Gamut);
// True for an index of the table (a grade saved by a newer build may carry one this build lacks).
bool cameraMeasured(int p_Profile);
// Colori misurati on in p, with the profile's matrix at the Kelvin of the shot. False, p untouched, for no profile.
bool setCameraColour(int p_Profile, double p_Kelvin, DevelopParams* p);
// The "Misura" line of the panel.
std::string cameraProfileText(int p_Profile, double p_Kelvin);
