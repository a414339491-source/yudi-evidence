// SPDX-License-Identifier: BSD-2-Clause-Patent
// See YudiD1Core.h for provenance and the no-private-ABI rule.
#include "YudiD1Core.h"

namespace yudi_d1 {

VideoError validateVideo(const Video &v, uint64_t *bytesOut) {
    if (bytesOut) *bytesOut = 0;
    if (!v.base) return VideoError::NoBase;
    if (!v.width || !v.height) return VideoError::BadDimensions;
    if (v.depth != 32) return VideoError::BadDepth;
    if (v.rotate) return VideoError::Rotated;
    if (v.width > 16384 || v.height > 16384) return VideoError::TooLarge;
    if (v.rowBytes < uint64_t(v.width) * 4) return VideoError::ShortRow;
    if (v.rowBytes > UINT64_MAX / v.height) return VideoError::Overflow;
    if (bytesOut) *bytesOut = v.rowBytes * v.height;
    return VideoError::Ok;
}

bool mappingMatches(const Video &v, uint64_t physical, uint64_t length,
                    uint64_t virtualAddress, uint32_t width, uint32_t height) {
    uint64_t bytes = 0;
    // Exact equality, matching NativeLegacyDisplay::startHardware: the
    // provider range must be rowBytes*height, never a larger splash region.
    return validateVideo(v, &bytes) == VideoError::Ok && virtualAddress &&
           physical == v.base && length == bytes &&
           width == v.width && height == v.height;
}

bool cpuOnlyConfigValid(const CpuConfig &c) {
    return c.phase == 4 && c.gop == 1 && c.reg == 1 && c.pm == 1 &&
           c.validate == 1 && c.transfer == 1 &&
           (c.retire == 1 || c.cpuPresent == 1) &&
           c.fbGpu == 0 && c.dpuScanout == 0 && c.vsyncHz <= 240;
}

bool defaultSurfaceGeometry(uint32_t width, uint32_t height, SurfaceGeometry *out) {
    if (!out || !width || !height || width > 16384 || height > 16384) return false;
    const uint64_t stride = (uint64_t(width) * 4 + 127) & ~uint64_t(127);
    if (stride > UINT64_MAX / height) return false;
    const uint64_t raw = stride * height;
    if (raw > UINT64_MAX - 4095) return false;
    out->stride = stride;
    out->bytes = (raw + 4095) & ~uint64_t(4095);
    return true;
}

static void bump(uint64_t &n) { n = saturatingAdd(n, 1); }

void observePm(Observations &o, unsigned stage, int32_t status, unsigned long ordinal) {
    o.pmStage = stage; o.pmStatus = status; o.pmOrdinal = ordinal; bump(o.pmCalls);
    if (stage == 3) bump(o.pmCallbacks);
}
void observeSwapStage(Observations &o, unsigned stage) {
    if (stage < 3) bump(o.swapStage[stage]);
}
void observeValidation(Observations &o, bool accepted, unsigned reason) {
    bump(o.validationCalls); o.lastValidationReason = reason;
    if (accepted) { bump(o.accepted); observeSwapStage(o, 0); }
    else bump(o.rejected);
}
void observeRejectedSurface(Observations &o, uint64_t w, uint64_t h, uint32_t format,
                            uint32_t planes, uint64_t stride, uint64_t allocation, uint64_t bytes) {
    o.rejectedSurface[0]=w; o.rejectedSurface[1]=h; o.rejectedSurface[2]=format;
    o.rejectedSurface[3]=planes; o.rejectedSurface[4]=stride;
    o.rejectedSurface[5]=allocation; o.rejectedSurface[6]=bytes;
}
void observeFrame(Observations &o, unsigned kind, uint64_t count) {
    bump(o.frameCalls); o.frameLitLast = count;
    if (kind < 2) bump(o.frameKind[kind]);
}
void observeFrameColors(Observations &o, const uint32_t *colors, const uint64_t *counts, uint64_t other) {
    if (!colors || !counts) return;
    bump(o.frameColorCalls); o.frameColorOtherLast = other;
    for (unsigned i = 0; i < 4; ++i) {
        o.frameColorsLast[i] = colors[i]; o.frameCountsLast[i] = counts[i];
    }
}
void observeTransfer(Observations &o, int32_t status, uint64_t bytes) {
    bump(o.transferCalls); o.transferStatus = status; o.transferBytesLast = bytes;
    o.transferBytesSum = saturatingAdd(o.transferBytesSum, bytes);
    if (status == 0) observeSwapStage(o, 2);
}
void observeCopyTiming(Observations &o, uint64_t ticks, uint64_t bytes) {
    bump(o.copyCalls); o.copyTicksLast = ticks; o.copyBytesLast = bytes;
    if (ticks > o.copyTicksMax) o.copyTicksMax = ticks;
    o.copyTicksSum = saturatingAdd(o.copyTicksSum, ticks);
    o.copyBytesSum = saturatingAdd(o.copyBytesSum, bytes);
}
void observeVsync(Observations &o, unsigned event, unsigned hz) {
    o.vsyncHz = hz;
    if (event < 6) bump(o.vsyncEvents[event]); else bump(o.vsyncOutOfRange);
}
bool prepareScanout(Observations &o) {
    bump(o.prepareCalls);
    if (!o.scanoutArmed) { bump(o.prepareRefusals); return false; }
    return true;
}
bool armScanout(Observations &o, const Video &v, uint64_t physical, uint64_t length,
                uint64_t virtualAddress, uint32_t width, uint32_t height) {
    if (!mappingMatches(v, physical, length, virtualAddress, width, height)) {
        o.scanoutArmed = false; return false;
    }
    o.scanoutArmed = true; o.mappedWidth = width; o.mappedHeight = height;
    o.mappedBytes = length; return true;
}

} // namespace yudi_d1
