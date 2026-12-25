// SPDX-License-Identifier: GPL-3.0-or-later
// Bridge between the FxPlug panel (Swift) and the per-pixel maths of the OpenFX plugin (C++).
// Plain Objective-C so the Swift bridging header can import it; the C++ stays in DevelopHost.mm.
#import <Foundation/Foundation.h>

#include "DevelopControls.h"

#ifdef __cplusplus
extern "C" {
#endif

// DevelopParams as bytes, the render-time input of the Metal kernel (same layout in C++ and Metal).
NSData* LMRBuildDevelopParams(const LMRDevelopControls* controls);

// Size in bytes of that data, for the check at render time.
size_t LMRDevelopParamsSize(void);

#ifdef __cplusplus
}
#endif
