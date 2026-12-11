/* Isolated yudi UFS read-only provider adapter, 2026-12-11.
 *
 * NOT production code, NOT a formal storage interface, never compiled
 * in the pinned XNU context. DO NOT BOOT.
 *
 * Seam closed (Dot PR #2 7605564730 line 3; backend-entry report
 * storage-backend-entry-20261211.txt): the previous prepare draft
 * declared yudi_sm8475_ufs_probe_readonly() returning an unrestricted
 * device-offset yudi_read_source plus limits. That bypassed the
 * reviewed provider capability (disk number / geometry / target
 * context / transfer limit) and could read anywhere on the device.
 * This adapter is the only probe entry: it validates a yudi board
 * description BEFORE any hardware call, opens the still-missing
 * hardware unit once, and exposes only a yudi_ufs_provider. Callers
 * must then open one yudi_window_source per authenticated window;
 * there is no whole-device read source to misuse, no write member,
 * no service/media construction and no registration.
 *
 * Locked controller-code source, shape only: device tree
 * 647ec86c19b8c82bfbb9a0ee31a40dbd4e9ccb17, NativeUfs.cpp
 * f86a0616daaf31a60645f90858d889a43eff37e14cf4ec40f96867ad6b591111
 * (validateDescription windows/cells; clock/PHY/UIC stages) and
 * PongUfsTransport.cpp
 * 3452fd0bd03583b4bf32d0827834350d7da245dc9fd7c745c735132c6cddcebb
 * (static hostBringUp/hostScsi/hostRead4k). No value from either file
 * appears below: field names follow what that code consumes, every
 * value must come from yudi's own DT / read-only capture, and the
 * field set itself is a review point until yudi DT evidence exists.
 */
#ifndef YUDI_UFS_READONLY_ADAPTER_H
#define YUDI_UFS_READONLY_ADAPTER_H

#include "yudi_readonly_device_adapter_draft.h"
#include "yudi_ufs_readonly_interface_draft.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Presence is separate from value: unknown must never become 0, and
 * a present 0 cell (where legitimate) must never read as unknown. */
struct yudi_ufs_mmio_window { bool present; uint64_t base, bytes; };
struct yudi_ufs_cell { bool present; uint32_t value; };

/* WAITING ON THIS MACHINE, all of it: yudi.dts has no UFS node today.
 * host/phy/gcc/clkref/smmu windows, stream id, SPI, context banks and
 * match groups need yudi DT or post-unlock read-only capture;
 * smmu_handover_proven needs yudi firmware evidence that the loader
 * leaves the UFS stream mapped (the locked transport assumes a Pong
 * handover). No instance, default or other board's value exists. */
struct yudi_ufs_board_description {
    struct yudi_ufs_mmio_window host, phy, gcc, clkref, smmu;
    struct yudi_ufs_cell smmu_stream_id, spi;
    struct yudi_ufs_cell smmu_context_banks, smmu_match_groups;
    bool smmu_handover_proven;
};

struct yudi_ufs_hw_handle {
    struct yudi_ufs_provider provider;
    void (*close)(void *ctx);
};

/* MISSING hardware unit, declared not stubbed; nothing links until it
 * exists. Contract: called at most once per adapter open, only with
 * an already-validated description; may bring up clocks/PHY/link and
 * read controller capacity, must not read window data, write, erase,
 * unmap, publish or register anything, and must not enable a write
 * path by boot-arg or otherwise. On success provider.describe is
 * pure and stable (no re-probe; window sources call it again) and
 * reports probed disk number / capacity / LBA / transfer limit --
 * WAITING ON THIS MACHINE: none is known for yudi today, and the
 * locked code's fixed LUN 0 / 4096 must not be copied in. On failure
 * it releases everything and leaves *out zeroed. platform is opaque
 * here; the target unit owns its IOKit type. */
int yudi_sm8475_ufs_hw_open_readonly(
    void *platform, const struct yudi_ufs_board_description *description,
    struct yudi_ufs_hw_handle *out);

struct yudi_ufs_readonly_adapter {
    bool open;
    struct yudi_ufs_hw_handle hw;
    struct yudi_ufs_capability capability; /* as described at open */
};

/* Validate description (missing/incoherent: explicit failure, zero
 * hardware calls), open hardware once, describe once, require
 * read-only plus present disk number / geometry / target context and
 * coherent geometry, and derive placement limits from the probed
 * capability only. Any failure closes hardware if opened and leaves
 * both outputs zeroed. Performs no device data read. */
int yudi_ufs_readonly_adapter_open(
    void *platform, const struct yudi_ufs_board_description *description,
    struct yudi_ufs_readonly_adapter *out,
    struct yudi_device_limits *limits);

/* Idempotent. Callers close every window source first. */
void yudi_ufs_readonly_adapter_close(struct yudi_ufs_readonly_adapter *a);

#ifdef __cplusplus
}
#endif
#endif
