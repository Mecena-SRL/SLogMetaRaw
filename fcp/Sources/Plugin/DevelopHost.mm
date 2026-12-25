// SPDX-License-Identifier: GPL-3.0-or-later
// Objective-C face of DevelopBuild.h, for the Swift bridging header.
#import "DevelopHost.h"

#include "DevelopBuild.h"

NSData* LMRBuildDevelopParams(const LMRDevelopControls* c)
{
    const DevelopParams p = lmr_build_params(c);
    return [NSData dataWithBytes:&p length:sizeof(DevelopParams)];
}

size_t LMRDevelopParamsSize(void) { return sizeof(DevelopParams); }
