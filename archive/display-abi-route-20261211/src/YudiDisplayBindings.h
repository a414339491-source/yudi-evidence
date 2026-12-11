// SPDX-License-Identifier: BSD-2-Clause-Patent
// Self-written declaration layer, 2026-12-11. Function names/signatures are
// the public UniXNU GopFramebuffer (BSD-2-Clause-Patent, pinned in the D1
// report) board contract and the D1 glue declarations.
// DECLARATIONS ONLY: no address, offset, instance size, vtable slot,
// diversity value, mangled private symbol, or link alias is supplied here.
// Including this header does NOT satisfy the ABI hard gate and does NOT
// make NativeLegacyDisplay compilable or linkable. The four Legacy body
// bindings (constructor/destructor/metaclass/vtable) are deliberately
// absent: they cannot be declared honestly without the supplied class ABI.
#pragma once
#include <cstdint>
class OSObject; class OSArray; class OSDictionary; class OSSet;
class IOMemoryDescriptor;
using YudiIOReturn = int32_t;  // host-neutral; kernel build uses IOKit's

extern "C" {
// IOSurface aliases 8/8 declared (definitions: HARD-MISSING, see ledger)
IOMemoryDescriptor *native_legacy_surface_descriptor(OSObject *);
OSObject *native_legacy_surface_create(OSObject *, void *, OSDictionary *);
YudiIOReturn native_legacy_surface_allocate(OSObject *);
uint64_t native_legacy_surface_width(OSObject *);
uint64_t native_legacy_surface_height(OSObject *);
uint64_t native_legacy_surface_stride(OSObject *);
uint32_t native_legacy_surface_format(OSObject *);
uint32_t native_legacy_surface_planes(OSObject *);
// IOMobileGraphicsFamily aliases 5/5 declared (definitions HARD-MISSING)
void native_legacy_vsync_notify(void *, uint64_t, uint64_t, uint64_t);
bool native_legacy_set_refresh_properties(void *);
void native_legacy_swap_info_dispatch(void *, void *);
YudiIOReturn native_legacy_relbufinfo_notify_dispatch(void *, uint32_t, uint64_t, uint64_t);
void native_legacy_hotplug_notify(void *, uint64_t);
// IOAVFamily aliases 3/3 declared (definitions HARD-MISSING)
OSObject *native_legacy_ioav_timing(const void *, uint32_t, uint32_t);
void native_legacy_ioav_timing_colors(OSObject *, OSArray *);
OSObject *native_legacy_ioav_color(uint32_t, uint32_t, uint32_t, uint32_t,
    uint32_t, uint32_t, bool, const OSDictionary *, const OSDictionary *,
    const OSDictionary *, const OSSet *);
}
namespace yudi_display_abi {
inline constexpr unsigned kBindingsTotal = 20;
inline constexpr unsigned kBindingsDeclared = 16;   // 8 + 5 + 3
inline constexpr unsigned kLegacyBodyDeclared = 0; // of 4, by design
inline constexpr unsigned kBindingsSupplied = 0;    // no lawful supply yet
inline constexpr unsigned kOffsetsSupplied = 0;     // of 24
inline constexpr unsigned kKernelTargetsSupplied = 0; // of 268
inline constexpr bool kAbiGateOpen = false;
static_assert(kBindingsDeclared + 4 == kBindingsTotal);
static_assert(!kAbiGateOpen, "declarations never open the ABI gate");
}
