/* Isolated draft; see the header. No geometry, board value, write,
 * service or registration exists here. */
#include "yudi_ufs_readonly_adapter.h"
#include <string.h>

static int window_status(const struct yudi_ufs_mmio_window *w)
{
    if (!w->present)
        return YUDI_UFS_MISSING;
    if (!w->base || !w->bytes || w->bytes > UINT64_MAX - w->base)
        return YUDI_UFS_CAPABILITY;
    return YUDI_UFS_OK;
}

static int description_status(const struct yudi_ufs_board_description *d)
{
    const struct yudi_ufs_mmio_window *windows[] = {
        &d->host, &d->phy, &d->gcc, &d->clkref, &d->smmu };
    for (size_t i = 0; i < sizeof(windows) / sizeof(windows[0]); ++i) {
        int rc = window_status(windows[i]);
        if (rc != YUDI_UFS_OK)
            return rc;
    }
    if (!d->smmu_stream_id.present || !d->spi.present ||
        !d->smmu_context_banks.present || !d->smmu_match_groups.present ||
        !d->smmu_handover_proven)
        return YUDI_UFS_MISSING;
    if (!d->smmu_context_banks.value || !d->smmu_match_groups.value)
        return YUDI_UFS_CAPABILITY;
    return YUDI_UFS_OK;
}

static bool power_of_two(uint32_t v) { return v != 0 && (v & (v - 1)) == 0; }

int yudi_ufs_readonly_adapter_open(
    void *platform, const struct yudi_ufs_board_description *description,
    struct yudi_ufs_readonly_adapter *out,
    struct yudi_device_limits *limits)
{
    struct yudi_ufs_capability cap;
    int rc;

    if (!out || !limits)
        return YUDI_UFS_ARGUMENT;
    memset(out, 0, sizeof(*out));
    memset(limits, 0, sizeof(*limits));
    if (!platform || !description)
        return YUDI_UFS_ARGUMENT;

    /* Before the first hardware call, as in the locked source's
     * validateDescription -- but against yudi presence, not another
     * board's expected values. */
    rc = description_status(description);
    if (rc != YUDI_UFS_OK)
        return rc;

    if (yudi_sm8475_ufs_hw_open_readonly(platform, description, &out->hw) != 0) {
        memset(out, 0, sizeof(*out)); /* contract: unit already released */
        return YUDI_UFS_TRANSPORT;
    }
    if (!out->hw.provider.describe || !out->hw.provider.read_blocks ||
        !out->hw.close) {
        if (out->hw.close)
            out->hw.close(out->hw.provider.ctx);
        memset(out, 0, sizeof(*out));
        return YUDI_UFS_CAPABILITY;
    }

    memset(&cap, 0, sizeof(cap));
    rc = YUDI_UFS_CAPABILITY;
    if (out->hw.provider.describe(out->hw.provider.ctx, &cap) != 0)
        goto fail;
    if (!cap.disk_number_present || !cap.geometry_present ||
        !cap.target_context_present) {
        rc = YUDI_UFS_MISSING; /* probed-or-failed, never substituted */
        goto fail;
    }
    if (!cap.read_only || !power_of_two(cap.lba_bytes) ||
        YUDI_POLICY_BLOCK_BYTES % cap.lba_bytes != 0 ||
        !cap.capacity_bytes || cap.capacity_bytes % cap.lba_bytes != 0 ||
        !cap.max_transfer_bytes ||
        cap.max_transfer_bytes % cap.lba_bytes != 0)
        goto fail;

    out->capability = cap;
    out->open = true;
    limits->device_bytes = cap.capacity_bytes;
    limits->transport_lba_bytes = cap.lba_bytes;
    return YUDI_UFS_OK;
fail:
    out->hw.close(out->hw.provider.ctx);
    memset(out, 0, sizeof(*out));
    return rc;
}

void yudi_ufs_readonly_adapter_close(struct yudi_ufs_readonly_adapter *a)
{
    if (a && a->open && a->hw.close)
        a->hw.close(a->hw.provider.ctx);
    if (a)
        memset(a, 0, sizeof(*a));
}
