/* Minimal yudi storage component complement, 2026-12-11. Isolated,
 * not formal, never compiled in pinned XNU context. DO NOT BOOT.
 *
 * Real seam fixed: the reviewed device adapter reads by device offset
 * and must fetch the .vroot envelope outside the signed image, while
 * the reviewed UFS session only allows policy-relative image reads.
 * Marking the envelope "authenticated" to reuse that session would be
 * false. This source therefore gates two distinct ranges: an image
 * whose header was already authenticated above, and an unauthenticated
 * envelope that may only be fetched for vr_open() above. A read must lie
 * wholly in exactly one range. No write, geometry default, board value,
 * service, media or registration exists here. The SM8475 probe/provider
 * and same-version target context remain missing. */
#ifndef YUDI_WINDOW_SOURCE_H
#define YUDI_WINDOW_SOURCE_H
#include "yudi_ufs_readonly_interface_draft.h"
#include "yudi_readonly_device_adapter_draft.h"
#ifdef __cplusplus
extern "C" {
#endif
struct yudi_window_source {
    bool open;
    struct yudi_ufs_provider provider;
    struct yudi_ufs_capability capability;
    uint64_t image_offset, image_bytes;
    uint64_t envelope_offset, envelope_bytes;
    uint8_t *bounce; size_t bounce_bytes; /* caller-owned, serialized */
};
int yudi_window_source_open(const struct yudi_ufs_provider *provider,
    bool image_header_authenticated,
    uint64_t image_offset, uint64_t image_bytes,
    uint64_t envelope_offset, uint64_t envelope_bytes,
    uint8_t *bounce, size_t bounce_bytes,
    struct yudi_window_source *out);
int yudi_window_source_read_exact(void *ctx, uint64_t device_offset,
    void *out, size_t bytes, size_t *actual_bytes);
struct yudi_read_source yudi_window_source_as_read_source(
    struct yudi_window_source *source);
void yudi_window_source_close(struct yudi_window_source *source);
#ifdef __cplusplus
}
#endif
#endif
