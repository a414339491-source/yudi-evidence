/* Isolated draft; see the header for scope and missing units. */
#include "yudi_readonly_device_adapter_draft.h"
#include <string.h>

static bool range_fits(uint64_t offset, uint64_t bytes, uint64_t limit)
{
    return bytes != 0 && offset <= limit && bytes <= limit - offset;
}

static bool ranges_overlap(uint64_t a, uint64_t a_bytes,
                           uint64_t b, uint64_t b_bytes)
{
    return a < b + b_bytes && b < a + a_bytes;
}

static bool header_shape_ok(const struct vr_view *view)
{
    if (!view || view->hashes || !view->image_bytes || !view->generation)
        return false;
    uint64_t expected = view->image_bytes / VR_BLOCK_BYTES +
                        (view->image_bytes % VR_BLOCK_BYTES != 0);
    return view->block_count == expected &&
           view->block_count <=
               (UINT64_MAX - VR_HEADER_BYTES - VR_SIGNATURE_BYTES) / 32u;
}

static uint64_t envelope_bytes_for(const struct vr_view *view)
{
    return VR_HEADER_BYTES + VR_SIGNATURE_BYTES + view->block_count * 32u;
}

int yudi_validate_window_placements(
    const struct yudi_device_limits *limits,
    const struct yudi_window_placement *placements,
    const struct vr_view *const *header_views, uint32_t count)
{
    if (!limits || !placements || !header_views || !count ||
        count > YUDI_MAX_VERIFIED_WINDOWS || !limits->device_bytes ||
        !limits->transport_lba_bytes ||
        limits->transport_lba_bytes > VR_BLOCK_BYTES ||
        VR_BLOCK_BYTES % limits->transport_lba_bytes != 0)
        return YUDI_READ_ARGUMENT;

    for (uint32_t i = 0; i < count; ++i) {
        const struct yudi_window_placement *p = &placements[i];
        const struct vr_view *v = header_views[i];
        if (!p->name || !p->name[0] || !header_shape_ok(v) ||
            p->image_offset % limits->transport_lba_bytes != 0 ||
            p->envelope_offset % limits->transport_lba_bytes != 0 ||
            p->envelope_bytes != envelope_bytes_for(v) ||
            !range_fits(p->image_offset, v->image_bytes, limits->device_bytes) ||
            !range_fits(p->envelope_offset, p->envelope_bytes,
                        limits->device_bytes) ||
            ranges_overlap(p->image_offset, v->image_bytes,
                           p->envelope_offset, p->envelope_bytes))
            return YUDI_READ_PLACEMENT;
        for (uint32_t j = 0; j < i; ++j) {
            const struct yudi_window_placement *q = &placements[j];
            const struct vr_view *w = header_views[j];
            if (strcmp(p->name, q->name) == 0 ||
                ranges_overlap(p->image_offset, v->image_bytes,
                               q->image_offset, w->image_bytes) ||
                ranges_overlap(p->image_offset, v->image_bytes,
                               q->envelope_offset, q->envelope_bytes) ||
                ranges_overlap(p->envelope_offset, p->envelope_bytes,
                               q->image_offset, w->image_bytes) ||
                ranges_overlap(p->envelope_offset, p->envelope_bytes,
                               q->envelope_offset, q->envelope_bytes))
                return YUDI_READ_PLACEMENT;
        }
    }
    return YUDI_READ_OK;
}

static int read_exact(const struct yudi_read_source *source, uint64_t offset,
                      uint8_t *out, size_t bytes)
{
    size_t actual = 0;
    if (source->read_exact(source->ctx, offset, out, bytes, &actual) != 0 ||
        actual != bytes)
        return YUDI_READ_TRANSPORT;
    return YUDI_READ_OK;
}

int yudi_window_fetch_envelope(const struct yudi_read_source *source,
                               const struct yudi_window_placement *placement,
                               uint8_t *storage, size_t storage_bytes)
{
    if (!source || !source->read_exact || !placement || !storage ||
        placement->envelope_bytes > SIZE_MAX ||
        storage_bytes != (size_t)placement->envelope_bytes)
        return YUDI_READ_ARGUMENT;
    int status = read_exact(source, placement->envelope_offset, storage,
                            storage_bytes);
    if (status != YUDI_READ_OK)
        memset(storage, 0, storage_bytes);
    return status;
}

int yudi_window_authenticate_envelope(
    const struct yudi_window_placement *placement,
    const struct vr_view *header_view, const uint8_t *envelope,
    size_t envelope_bytes, const uint8_t key[VR_KEY_BYTES],
    uint64_t minimum_generation, const struct vr_crypto *crypto,
    struct yudi_prepared_window *out, int *vr_status)
{
    if (vr_status)
        *vr_status = -1;
    if (!out)
        return YUDI_READ_ARGUMENT;
    memset(out, 0, sizeof(*out));
    if (!placement || !header_shape_ok(header_view) || !envelope || !key ||
        !minimum_generation || !crypto ||
        placement->envelope_bytes != envelope_bytes_for(header_view) ||
        envelope_bytes != placement->envelope_bytes)
        return YUDI_READ_ARGUMENT;

    struct vr_view full;
    int status = vr_open(envelope, envelope_bytes, key, minimum_generation,
                         crypto, &full);
    if (vr_status)
        *vr_status = status;
    if (status != VR_OK || !full.hashes ||
        full.image_bytes != header_view->image_bytes ||
        full.block_count != header_view->block_count ||
        full.generation != header_view->generation ||
        memcmp(full.volume_uuid, header_view->volume_uuid, 16) != 0 ||
        memcmp(full.image_sha256, header_view->image_sha256, 32) != 0)
        return YUDI_READ_UNAUTHENTICATED;

    out->placement = *placement;
    out->view = full;
    out->envelope = envelope;
    out->envelope_bytes = envelope_bytes;
    out->authenticated = true;
    return YUDI_READ_OK;
}

int yudi_verified_read_512(const struct yudi_prepared_window *window,
                           const struct yudi_read_source *source,
                           const struct vr_crypto *crypto,
                           uint64_t logical_block, uint64_t block_count,
                           uint8_t *out, size_t out_bytes,
                           uint8_t *bounce, size_t bounce_bytes)
{
    if (out && out_bytes)
        memset(out, 0, out_bytes);
    if (!window || !window->authenticated || !window->view.hashes ||
        !source || !source->read_exact || !crypto || !out || !bounce ||
        bounce_bytes < VR_BLOCK_BYTES || !block_count ||
        block_count > SIZE_MAX / YUDI_LOGICAL_BLOCK_BYTES ||
        out_bytes != (size_t)block_count * YUDI_LOGICAL_BLOCK_BYTES)
        return YUDI_READ_ARGUMENT;
    if (logical_block > UINT64_MAX / YUDI_LOGICAL_BLOCK_BYTES ||
        block_count > UINT64_MAX / YUDI_LOGICAL_BLOCK_BYTES)
        return YUDI_READ_RANGE;

    uint64_t offset = logical_block * YUDI_LOGICAL_BLOCK_BYTES;
    uint64_t bytes = block_count * YUDI_LOGICAL_BLOCK_BYTES;
    if (!range_fits(offset, bytes, window->view.image_bytes))
        return YUDI_READ_RANGE;
    uint64_t end = offset + bytes;
    uint64_t first = offset / VR_BLOCK_BYTES;
    uint64_t last = (end - 1) / VR_BLOCK_BYTES;

    for (uint64_t index = first; index <= last; ++index) {
        uint64_t block_offset = index * VR_BLOCK_BYTES;
        uint64_t remaining = window->view.image_bytes - block_offset;
        size_t block_bytes = remaining < VR_BLOCK_BYTES
                                 ? (size_t)remaining
                                 : VR_BLOCK_BYTES;
        if (window->placement.image_offset > UINT64_MAX - block_offset) {
            memset(out, 0, out_bytes);
            return YUDI_READ_RANGE;
        }
        int status = read_exact(source,
                                window->placement.image_offset + block_offset,
                                bounce, block_bytes);
        if (status != YUDI_READ_OK) {
            memset(out, 0, out_bytes);
            memset(bounce, 0, VR_BLOCK_BYTES);
            return status;
        }
        if (vr_verify_block(&window->view, index, bounce, block_bytes,
                            crypto) != VR_OK) {
            memset(out, 0, out_bytes);
            memset(bounce, 0, VR_BLOCK_BYTES);
            return YUDI_READ_BLOCK;
        }
        uint64_t copy_start = offset > block_offset ? offset : block_offset;
        uint64_t block_end = block_offset + block_bytes;
        uint64_t copy_end = end < block_end ? end : block_end;
        memcpy(out + (copy_start - offset),
               bounce + (copy_start - block_offset),
               (size_t)(copy_end - copy_start));
    }
    memset(bounce, 0, VR_BLOCK_BYTES);
    return YUDI_READ_OK;
}
