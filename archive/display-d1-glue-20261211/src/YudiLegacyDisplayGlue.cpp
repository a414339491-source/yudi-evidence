// SPDX-License-Identifier: BSD-2-Clause-Patent
// yudi D1 board glue, self-written 2026-12-11 after auditing the public
// BSD-2-Clause-Patent UniXNU/GopFramebuffer NativeLegacyDisplay.cpp, the
// UniXNU sheng LegacyDisplayProbe.cpp and its generated support code.
// Stripped versus sheng: GPU presenter/DPU, all other board probes, busy
// reporter, dot-pitch (no yudi value borrowed), unit-scale policy, boot
// progress pulse, user-client vtable interposition, and every diagnostic
// that dereferenced a private object at an unverified offset.
// STATUS: kernel-side adapter, NOT compiled against XNU headers in this
// round and NOT run. It cannot link until the ABI hard gate is lawfully
// replaced and the 20 collection bindings are supplied by the build.
#include "YudiD1Core.h"
#include <IOKit/IOPlatformExpert.h>
#include <IOKit/IODeviceMemory.h>
#include <IOKit/IODeviceTreeSupport.h>
#include <IOKit/IOLib.h>
#include <IOKit/IOUserClient.h>
#include <libkern/c++/OSMetaClass.h>
#include <libkern/c++/OSData.h>
#include <libkern/c++/OSDictionary.h>
#include <libkern/c++/OSNumber.h>
#include <pexpert/pexpert.h>
#include <mach/kmod.h>

extern "C" kmod_info_t g_kernel_kmod_info;
extern "C" void native_legacy_display_static_init(void)
    __asm__("__GLOBAL__sub_I_NativeLegacyDisplay.cpp");
extern "C" IOService *native_legacy_display_allocate(void);
extern "C" kern_return_t OSKextLoadKextWithIdentifier(const char *);
// Collection bindings (declarations only; no address is embedded here).
extern "C" IOMemoryDescriptor *native_legacy_surface_descriptor(OSObject *);
extern "C" OSObject *native_legacy_surface_create(OSObject *, void *, OSDictionary *);
extern "C" IOReturn native_legacy_surface_allocate(OSObject *);
extern "C" uint64_t native_legacy_surface_width(OSObject *), native_legacy_surface_height(OSObject *);
extern "C" uint64_t native_legacy_surface_stride(OSObject *);
extern "C" uint32_t native_legacy_surface_format(OSObject *), native_legacy_surface_planes(OSObject *);

static yudi_d1::Observations gObs;
static IOService *gPendingDisplay, *gActiveDisplay, *gActiveNub;

static uint32_t bootArg(const char *name) {
    unsigned v = 0; PE_parse_boot_argn(name, &v, sizeof(v)); return v;
}
static yudi_d1::CpuConfig readConfig() {
    yudi_d1::CpuConfig c;
    c.phase = bootArg("offline-legacy-phase"); c.gop = bootArg("offline-legacy-gop");
    c.reg = bootArg("offline-legacy-register"); c.pm = bootArg("offline-legacy-pm");
    c.validate = bootArg("offline-legacy-validate");
    c.transfer = bootArg("offline-legacy-transfer");
    c.retire = bootArg("offline-legacy-retire");
    c.cpuPresent = bootArg("offline-legacy-cpu-present");
    c.fbGpu = bootArg("fb-gpu"); c.dpuScanout = bootArg("dpu-scanout");
    c.vsyncHz = bootArg("vsync"); return c;
}
static bool readVideo(yudi_d1::Video *out) {
    PE_Video v = {};
    if (PE_current_console(&v)) return false;
    out->base = v.v_baseAddr; out->rowBytes = v.v_rowBytes;
    out->width = (uint32_t)v.v_width; out->height = (uint32_t)v.v_height;
    out->depth = (uint32_t)v.v_depth; out->rotate = (uint32_t)v.v_rotate;
    out->display = (uint32_t)v.v_display;
    return yudi_d1::validateVideo(*out, nullptr) == yudi_d1::VideoError::Ok;
}

extern "C" {
// 1..18: callback glue required by NativeLegacyDisplay.cpp (CPU-only).
__attribute__((noreturn)) void native_legacy_backend_guard(unsigned slot, void *, void *) {
    gObs.guardSlot = slot;
    panic("yudi D1: unimplemented legacy leaf %u stage %llu", slot,
          (unsigned long long)gObs.stage);
}
bool native_legacy_gop_mapping_observed(IOService *object, IOMemoryMap *mapping,
                                        uint32_t width, uint32_t height) {
    yudi_d1::Video v;
    if (!object || !mapping || !readVideo(&v)) return false;
    return yudi_d1::armScanout(gObs, v, mapping->getPhysicalAddress(),
                               mapping->getLength(), mapping->getVirtualAddress(),
                               width, height);
}
void native_legacy_registration_observed(IOService *) { gObs.registrationCalls++; }
void native_legacy_swap_stage(unsigned s) { yudi_d1::observeSwapStage(gObs, s); }
void native_legacy_client_enter(task_t, uint32_t type) {
    gObs.clientCalls++; gObs.clientType = type;
}
void native_legacy_client_observed(IOReturn status, IOUserClient *) {
    gObs.clientStatus = status;  // no vtable interposition, by design
}
void native_legacy_pm_observed(unsigned s, IOReturn st, unsigned long o) {
    yudi_d1::observePm(gObs, s, st, o);
}
void native_legacy_frame_observed(unsigned kind, uint64_t count, uint64_t, uint64_t,
                                  uint64_t, uint64_t) {
    yudi_d1::observeFrame(gObs, kind, count);
}
void native_legacy_frame_colors_observed(const uint32_t *c, const uint64_t *n, uint64_t o) {
    yudi_d1::observeFrameColors(gObs, c, n, o);
}
void native_legacy_swap_validation_observed(bool a, unsigned r, const void *, const void *) {
    yudi_d1::observeValidation(gObs, a, r);  // request bytes never read
}
void native_legacy_surface_rejected(uint64_t w, uint64_t h, uint32_t f, uint32_t p,
                                    uint64_t s, uint64_t a, uint64_t b) {
    yudi_d1::observeRejectedSurface(gObs, w, h, f, p, s, a, b);
}
bool native_legacy_prepare_scanout(void) { return yudi_d1::prepareScanout(gObs); }
void native_legacy_transfer_observed(IOReturn s, const void *, uint64_t b) {
    yudi_d1::observeTransfer(gObs, s, b);
}
void native_legacy_copy_timing_observed(uint64_t t, uint64_t b) {
    yudi_d1::observeCopyTiming(gObs, t, b);
}
void native_legacy_retirement_observed(IOService *) { gObs.retirementCalls++; }
bool native_legacy_gpu_offer(void *, IOMemoryDescriptor *, uint64_t, uint32_t,
                             uint32_t, uint32_t) {
    gObs.gpuOffersRefused++; return false;  // CPU copy is the only path
}
void native_legacy_gpu_fallback_observed(int s) {
    gObs.gpuFallbacks++; gObs.gpuLastStatus = s;
}
void native_legacy_vsync_observed(unsigned e, unsigned hz) {
    yudi_d1::observeVsync(gObs, e, hz);
}

// 19..20: IOSurface support (public keys; bindings supplied by the build).
uint64_t native_legacy_surface_allocation(OSObject *surface) {
    if (!surface) return 0;
    IOMemoryDescriptor *m = native_legacy_surface_descriptor(surface);
    return m ? m->getLength() : 0;
}
OSObject *native_legacy_default_surface_create(OSObject *root, uint32_t width, uint32_t height) {
    yudi_d1::SurfaceGeometry g;
    if (!root || !yudi_d1::defaultSurfaceGeometry(width, height, &g)) return nullptr;
    OSDictionary *props = OSDictionary::withCapacity(6);
    if (!props) return nullptr;
    const char *keys[] = {"IOSurfaceWidth", "IOSurfaceHeight", "IOSurfaceBytesPerRow",
                          "IOSurfaceBytesPerElement", "IOSurfacePixelFormat",
                          "IOSurfaceAllocSize"};
    const uint64_t values[] = {width, height, g.stride, 4, 0x42475241, g.bytes};
    bool valid = true;
    for (unsigned i = 0; i < 6 && valid; ++i) {
        OSNumber *n = OSNumber::withNumber(values[i], 64);
        valid = n && props->setObject(keys[i], n);
        if (n) n->release();
    }
    OSObject *surface = valid ? native_legacy_surface_create(root, nullptr, props) : nullptr;
    props->release();
    if (!surface) return nullptr;
    const IOReturn status = native_legacy_surface_allocate(surface);
    IOMemoryDescriptor *m = native_legacy_surface_descriptor(surface);
    valid = status == kIOReturnSuccess && m &&
            m->getLength() >= g.bytes &&
            native_legacy_surface_width(surface) == width &&
            native_legacy_surface_height(surface) == height &&
            native_legacy_surface_stride(surface) == g.stride &&
            native_legacy_surface_format(surface) == 0x42475241 &&
            native_legacy_surface_planes(surface) == 0;
    if (!valid) { surface->release(); return nullptr; }
    return surface;
}

// 21: early probe. Default-off: an incomplete or GPU/DPU config does nothing.
void native_legacy_display_probe(void) {
    if (gObs.stage || !yudi_d1::cpuOnlyConfigValid(readConfig())) return;
    gObs.stage = 1;
    void *handle = OSMetaClass::preModLoad(g_kernel_kmod_info.name);
    if (!handle) return;
    native_legacy_display_static_init();
    if (OSMetaClass::postModLoad(handle)) return;
    yudi_d1::Video v; gObs.stage = 2;
    if (!readVideo(&v)) return;  // GOP absent/invalid: stop, invent nothing
    IOService *display = native_legacy_display_allocate();
    if (!display) return;
    if (!display->metaCast("IOMobileFramebufferLegacy") ||
        !display->metaCast("IOMobileFramebuffer") || !display->metaCast("IOService") ||
        !display->init()) { display->release(); gObs.stage = 8; return; }
    gObs.stage = 3; gPendingDisplay = display;
}

// 22: late probe + provider nub, after IOKitBSDInit (see startup patch).
void native_legacy_display_late_probe(void) {
    IOService *display = gPendingDisplay;
    if (!display) return;
    gPendingDisplay = nullptr;
    if (OSKextLoadKextWithIdentifier("com.apple.iokit.IOSurface")) {
        display->release(); gObs.stage = 8; return;
    }
    OSDictionary *matching = OSDictionary::withCapacity(1);
    {
        const OSObject *names[] = {OSString::withCString("IOCoreSurfaceRoot"),
                                   OSString::withCString("IOSurfaceRoot")};
        OSArray *list = names[0] && names[1] ? OSArray::withObjects(names, 2) : nullptr;
        if (!matching || !list || !matching->setObject(gIONameMatchKey, list))
            OSSafeReleaseNULL(matching);
        OSSafeReleaseNULL(list);
        for (const OSObject *n : names) if (n) n->release();
    }
    IOService *surface = matching ? IOService::waitForMatchingService(matching, 5000000000ULL)
                                  : nullptr;
    const bool found = surface != nullptr;
    OSSafeReleaseNULL(surface); OSSafeReleaseNULL(matching);
    yudi_d1::Video v; uint64_t bytes = 0;
    if (!found || !readVideo(&v) ||
        yudi_d1::validateVideo(v, &bytes) != yudi_d1::VideoError::Ok) {
        display->release(); gObs.stage = 8; return;
    }
    gObs.stage = 4;
    IOService *nub = new IOService;
    IOService *parent = IOService::getResourceService();
    IODeviceMemory *memory = IODeviceMemory::withRange(v.base, bytes);  // exact range
    OSArray *ranges = OSArray::withCapacity(1);
    IORegistryEntry *dtParent = nullptr;
    bool nubAttached = false, nubStarted = false, dtAttached = false;
    bool attached = false, started = false;
    if (nub && memory && ranges && parent && nub->init()) {
        ranges->setObject(memory); nub->setDeviceMemory(ranges);
        nub->setName("NativeGOPFramebuffer");
        // No dot-pitch: yudi physical size is not borrowed from sheng.
        nubAttached = nub->attach(parent);
        if (nubAttached) nubStarted = nub->start(parent);
        if (nubStarted) {
            dtParent = IORegistryEntry::fromPath("/arm-io", gIODTPlane);
            const char type[] = "display-subsystem";
            OSData *data = OSData::withBytes(type, sizeof(type));
            if (dtParent && data && nub->setProperty("device_type", data)) {
                nub->setName("gop-display", gIODTPlane);
                dtAttached = nub->attachToParent(dtParent, gIODTPlane);
            }
            OSSafeReleaseNULL(data);
            SInt32 score = 0;
            if (dtAttached && display->probe(nub, &score) == display)
                attached = display->attach(nub);
            if (attached) { gObs.stage = 5; started = display->start(nub); }
            if (started) {
                gActiveDisplay = display; gActiveNub = nub; gObs.stage = 10;
                OSSafeReleaseNULL(dtParent); return;
            }
        }
    }
    gObs.stage = 6;
    if (started) display->stop(nub);
    if (attached) display->detach(nub);
    if (dtAttached) nub->detachFromParent(dtParent, gIODTPlane);
    if (nubStarted) nub->stop(parent);
    if (nubAttached) nub->detach(parent);
    OSSafeReleaseNULL(ranges); OSSafeReleaseNULL(memory); OSSafeReleaseNULL(nub);
    OSSafeReleaseNULL(dtParent);
    display->release(); gObs.stage = 8;
}
}  // extern "C"
