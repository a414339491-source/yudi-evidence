#include "yudi_ufs_readonly_interface_draft.h"

#include <string.h>

static bool power_of_two(uint32_t v) { return v != 0 && (v & (v - 1)) == 0; }

int yudi_ufs_readonly_open(const struct yudi_ufs_provider *provider,
                           const struct yudi_ufs_policy_range *policy,
                           struct yudi_ufs_readonly_session *out)
{
    struct yudi_ufs_capability cap;

    if (out == NULL)
        return YUDI_UFS_ARGUMENT;
    memset(out, 0, sizeof(*out));
    if (provider == NULL || provider->describe == NULL ||
        provider->read_blocks == NULL || policy == NULL)
        return YUDI_UFS_ARGUMENT;

    memset(&cap, 0, sizeof(cap));
    if (provider->describe(provider->ctx, &cap) != 0)
        return YUDI_UFS_CAPABILITY;

    /* Missing is explicit and terminal: no default disk number, no
     * borrowed geometry, no host context standing in for target. */
    if (!cap.disk_number_present || !cap.geometry_present ||
        !cap.target_context_present)
        return YUDI_UFS_MISSING;
    if (!cap.read_only)
        return YUDI_UFS_CAPABILITY;
    if (!power_of_two(cap.lba_bytes) ||
        YUDI_POLICY_BLOCK_BYTES % cap.lba_bytes != 0 ||
        cap.capacity_bytes == 0 ||
        cap.capacity_bytes % cap.lba_bytes != 0 ||
        cap.max_transfer_bytes == 0 ||
        cap.max_transfer_bytes % cap.lba_bytes != 0)
        return YUDI_UFS_CAPABILITY;

    if (!policy->authenticated || policy->image_bytes == 0 ||
        policy->image_offset % cap.lba_bytes != 0 ||
        policy->image_offset > cap.capacity_bytes ||
        policy->image_bytes > cap.capacity_bytes - policy->image_offset)
        return YUDI_UFS_POLICY;

    out->capability = cap;
    out->policy = *policy;
    out->provider = *provider;
    out->open = true;
    return YUDI_UFS_OK;
}

static int read_blocks_exact(const struct yudi_ufs_readonly_session *s,
                             uint64_t lba, uint32_t blocks, uint8_t *out)
{
    uint32_t actual = 0;
    int rc = s->provider.read_blocks(s->provider.ctx,
                                     s->capability.disk_number, lba,
                                     blocks, out, &actual);
    if (rc != 0 || actual != blocks)
        return YUDI_UFS_TRANSPORT;
    return YUDI_UFS_OK;
}

int yudi_ufs_readonly_read(const struct yudi_ufs_readonly_session *session,
                           uint64_t policy_offset, uint8_t *out,
                           size_t bytes, uint8_t *bounce,
                           size_t bounce_bytes, size_t *actual_bytes)
{
    uint32_t lba_bytes;
    uint64_t device_offset, done = 0;
    int rc = YUDI_UFS_OK;

    if (actual_bytes != NULL)
        *actual_bytes = 0;
    if (session == NULL || !session->open || out == NULL || bytes == 0 ||
        bounce == NULL)
        return YUDI_UFS_ARGUMENT;
    lba_bytes = session->capability.lba_bytes;
    if (bounce_bytes < lba_bytes)
        return YUDI_UFS_ARGUMENT;
    if (policy_offset > session->policy.image_bytes ||
        (uint64_t)bytes > session->policy.image_bytes - policy_offset)
        return YUDI_UFS_RANGE; /* zero provider reads */

    device_offset = session->policy.image_offset + policy_offset;
    while (done < (uint64_t)bytes) {
        uint64_t at = device_offset + done;
        uint64_t left = (uint64_t)bytes - done;
        uint32_t skew = (uint32_t)(at % lba_bytes);

        if (skew != 0 || left < lba_bytes) {
            /* One LBA through the caller-owned bounce, copy the slice. */
            uint64_t take = lba_bytes - skew;
            if (take > left)
                take = left;
            rc = read_blocks_exact(session, at / lba_bytes, 1, bounce);
            if (rc != YUDI_UFS_OK)
                break;
            memcpy(out + done, bounce + skew, (size_t)take);
            done += take;
        } else {
            uint64_t chunk = left - (left % lba_bytes);
            if (chunk > session->capability.max_transfer_bytes)
                chunk = session->capability.max_transfer_bytes;
            rc = read_blocks_exact(session, at / lba_bytes,
                                   (uint32_t)(chunk / lba_bytes),
                                   out + done);
            if (rc != YUDI_UFS_OK)
                break;
            done += chunk;
        }
    }
    if (rc != YUDI_UFS_OK) {
        /* Complete-or-failed: no partial data survives anywhere. */
        memset(out, 0, bytes);
        memset(bounce, 0, bounce_bytes);
        return rc;
    }
    memset(bounce, 0, bounce_bytes); /* leave no device bytes behind */
    if (actual_bytes != NULL)
        *actual_bytes = bytes;
    return YUDI_UFS_OK;
}

void yudi_ufs_readonly_close(struct yudi_ufs_readonly_session *session)
{
    if (session != NULL)
        memset(session, 0, sizeof(*session));
}
