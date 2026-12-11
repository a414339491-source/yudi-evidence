/* Isolated yudi UFS read-only interface draft, 2026-12-10.
 *
 * NOT production code, NOT one of the six formal yudi storage
 * interfaces, and never compiled in the pinned XNU context. DO NOT BOOT.
 *
 * Boundary (Dot PR #2 7590333468, PongUfsTransport.cpp at 647ec86c):
 * L240-252 reads capacity from a device response but the existing path
 * fixes LUN 0 and 4 KiB; L533-576 mixes the low-level read call with
 * the old IOMedia/write loop in one class; L617-659 forces Pong
 * geometry after probing and directly constructs and publishes
 * windows. None of that is reused here: no fixed disk number, no Pong
 * partition range, no write path, no old publication. Only the shape
 * "a low-level block read exists below policy" carries over, and even
 * that shape stays unproven on target until same-version evidence.
 *
 * This layer sits below the read-only device adapter. A trusted
 * provider -- in production the still-missing SM8475 probe, never a
 * board guess -- describes read-only capability and capacity by value.
 * Opening validates capability, disk number, geometry, target context
 * and the already-authenticated policy range BEFORE any device read;
 * anything missing is an explicit failure with zero provider reads,
 * never a substituted default and never a real-device trigger from
 * this layer. Every read is complete-or-failed: chunked to the
 * provider limit, exact block counts required, and any short or failed
 * transfer zeroes the caller's whole output and bounce buffers.
 *
 * Ownership: output and bounce buffers are caller-owned per request.
 * The session copies capability and policy by value and retains no
 * buffer pointer, shared or otherwise; there is no global scratch.
 * The provider context pointer is the provider's own handle, not a
 * buffer. This layer constructs no service, publishes no media and
 * registers nothing; SourceStorage remains sole registrar. Data
 * preparation is a separate entry and does not pass through here.
 */
#ifndef YUDI_UFS_READONLY_INTERFACE_DRAFT_H
#define YUDI_UFS_READONLY_INTERFACE_DRAFT_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define YUDI_POLICY_BLOCK_BYTES 4096u

enum yudi_ufs_status {
    YUDI_UFS_OK = 0,
    YUDI_UFS_ARGUMENT = 1,
    YUDI_UFS_MISSING = 2,   /* disk number / geometry / context absent */
    YUDI_UFS_CAPABILITY = 3,/* not read-only, or incoherent capability */
    YUDI_UFS_POLICY = 4,    /* policy range invalid for this device */
    YUDI_UFS_RANGE = 5,
    YUDI_UFS_TRANSPORT = 6  /* error or short transfer */
};

/* Described by value by the trusted provider. Presence flags are
 * explicit because 0 is a legitimate disk number and must never be
 * confused with "unknown" -- and unknown must never become 0. */
struct yudi_ufs_capability {
    bool read_only;
    bool disk_number_present;
    uint32_t disk_number;        /* LUN, only if present */
    bool geometry_present;
    uint64_t capacity_bytes;     /* probed, only if geometry present */
    uint32_t lba_bytes;          /* probed; must divide 4096 */
    uint32_t max_transfer_bytes; /* provider limit; LBA multiple */
    bool target_context_present; /* same-version target context proven */
};

/* The one device operation. Block-addressed, read-only, exact: the
 * provider must report the blocks actually transferred and must not
 * write, erase, unmap or publish anything. There is no write member
 * to call. */
struct yudi_ufs_provider {
    int (*describe)(void *ctx, struct yudi_ufs_capability *out);
    int (*read_blocks)(void *ctx, uint32_t disk_number, uint64_t lba,
                       uint32_t block_count, uint8_t *out,
                       uint32_t *actual_blocks);
    void *ctx;
};

/* One already-authenticated policy window, copied by value. Image
 * length comes from the authenticated header in the layer above;
 * this layer revalidates it against probed capacity and alignment
 * and refuses to read one byte outside it. */
struct yudi_ufs_policy_range {
    bool authenticated;
    uint64_t image_offset;
    uint64_t image_bytes;
};

/* No buffer pointer lives here. */
struct yudi_ufs_readonly_session {
    bool open;
    struct yudi_ufs_capability capability;
    struct yudi_ufs_policy_range policy;
    struct yudi_ufs_provider provider;
};

/* Describe, then validate everything before any read: read-only,
 * disk number present, geometry present and coherent, target context
 * present, policy authenticated, non-empty, LBA-aligned offset and
 * wholly inside probed capacity. On failure *out stays zeroed and the
 * provider has seen zero reads. */
int yudi_ufs_readonly_open(const struct yudi_ufs_provider *provider,
                           const struct yudi_ufs_policy_range *policy,
                           struct yudi_ufs_readonly_session *out);

/* Read bytes at a policy-relative offset, wholly inside the signed
 * image. Unaligned heads/tails go through the caller-owned bounce
 * buffer (at least one LBA); aligned middles are chunked to the
 * provider limit directly into the caller's output. Complete or
 * failed: any short or failed transfer zeroes the whole output and
 * bounce buffers and reports zero actual bytes. Block verification
 * (vr_verify_block) remains the adapter layer's job above; this layer
 * guarantees only range, completeness and cleanup. */
int yudi_ufs_readonly_read(const struct yudi_ufs_readonly_session *session,
                           uint64_t policy_offset, uint8_t *out,
                           size_t bytes, uint8_t *bounce,
                           size_t bounce_bytes, size_t *actual_bytes);

/* Drop the session by value. No device call, no publication to undo;
 * caller buffers were never retained. */
void yudi_ufs_readonly_close(struct yudi_ufs_readonly_session *session);

#ifdef __cplusplus
}
#endif
#endif
