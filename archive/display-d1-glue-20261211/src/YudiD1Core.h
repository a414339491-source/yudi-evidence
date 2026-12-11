// SPDX-License-Identifier: BSD-2-Clause-Patent
// yudi D1 CPU-only glue core, self-written 2026-12-11.
// Interface/geometry conditions audited against UniXNU/GopFramebuffer
// NativeLegacyDisplay.cpp (pinned in d1-report.txt) and the UniXNU sheng
// board probe; both BSD-2-Clause-Patent. No private ABI offset, address,
// vtable target, or Apple binary content appears here. Observation code
// deliberately never dereferences a display/request object.
#pragma once
#include <stdint.h>

namespace yudi_d1 {

struct Video {
    uint64_t base = 0;
    uint64_t rowBytes = 0;
    uint32_t width = 0, height = 0, depth = 0, rotate = 0, display = 0;
};

enum class VideoError : uint32_t {
    Ok = 0, NoBase, BadDimensions, BadDepth, Rotated, TooLarge,
    ShortRow, Overflow
};

VideoError validateVideo(const Video &v, uint64_t *bytesOut);
bool mappingMatches(const Video &v, uint64_t physical, uint64_t length,
                    uint64_t virtualAddress, uint32_t width, uint32_t height);

struct CpuConfig {
    uint32_t phase = 0, gop = 0, reg = 0, pm = 0, validate = 0;
    uint32_t transfer = 0, retire = 0, cpuPresent = 0;
    uint32_t fbGpu = 0, dpuScanout = 0, vsyncHz = 0;
};
// First version is CPU copy only: any GPU/DPU request is a hard refusal,
// not a silent fallback selection made on the user's behalf.
bool cpuOnlyConfigValid(const CpuConfig &c);

struct SurfaceGeometry { uint64_t stride = 0, bytes = 0; };
// 128-byte row / 4096-byte allocation alignment as in the audited public
// BSD-licensed support code; returns false outside the display's own gate.
bool defaultSurfaceGeometry(uint32_t width, uint32_t height, SurfaceGeometry *out);

inline uint64_t saturatingAdd(uint64_t a, uint64_t b) {
    return (UINT64_MAX - a < b) ? UINT64_MAX : a + b;
}

// Bounded, pointer-free diagnostics. Pointers supplied by callbacks are
// intentionally not retained (no kernel-address leak into a later report).
struct Observations {
    uint64_t stage = 0, registrationCalls = 0, clientCalls = 0;
    uint64_t pmCalls = 0, pmCallbacks = 0, pmStage = 0, pmOrdinal = 0;
    int32_t pmStatus = -1, clientStatus = -1, transferStatus = -1;
    uint32_t clientType = 0;
    uint64_t swapStage[3] = {}, validationCalls = 0, accepted = 0, rejected = 0;
    uint32_t lastValidationReason = 0;
    uint64_t rejectedSurface[7] = {};
    uint64_t frameCalls = 0, frameKind[2] = {}, frameLitLast = 0;
    uint64_t frameColorCalls = 0, frameColorOtherLast = 0;
    uint32_t frameColorsLast[4] = {}; uint64_t frameCountsLast[4] = {};
    uint64_t transferCalls = 0, transferBytesLast = 0, transferBytesSum = 0;
    uint64_t copyCalls = 0, copyTicksLast = 0, copyTicksMax = 0, copyTicksSum = 0;
    uint64_t copyBytesLast = 0, copyBytesSum = 0;
    uint64_t retirementCalls = 0, gpuOffersRefused = 0, gpuFallbacks = 0;
    int32_t gpuLastStatus = 0;
    uint64_t vsyncEvents[6] = {}, vsyncOutOfRange = 0; uint32_t vsyncHz = 0;
    uint64_t prepareCalls = 0, prepareRefusals = 0;
    bool scanoutArmed = false;
    uint32_t mappedWidth = 0, mappedHeight = 0; uint64_t mappedBytes = 0;
    uint32_t guardSlot = 0;
};

void observePm(Observations &, unsigned stage, int32_t status, unsigned long ordinal);
void observeSwapStage(Observations &, unsigned stage);
void observeValidation(Observations &, bool accepted, unsigned reason);
void observeRejectedSurface(Observations &, uint64_t w, uint64_t h, uint32_t format,
                            uint32_t planes, uint64_t stride, uint64_t allocation, uint64_t bytes);
void observeFrame(Observations &, unsigned kind, uint64_t count);
void observeFrameColors(Observations &, const uint32_t *colors, const uint64_t *counts, uint64_t other);
void observeTransfer(Observations &, int32_t status, uint64_t bytes);
void observeCopyTiming(Observations &, uint64_t ticks, uint64_t bytes);
void observeVsync(Observations &, unsigned event, unsigned hz);
// Fail closed until an exact GOP mapping has been observed.
bool prepareScanout(Observations &);
bool armScanout(Observations &, const Video &, uint64_t physical, uint64_t length,
                uint64_t virtualAddress, uint32_t width, uint32_t height);

} // namespace yudi_d1
