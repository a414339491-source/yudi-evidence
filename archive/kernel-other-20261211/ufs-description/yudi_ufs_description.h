/* Isolated yudi UFS board-description construction, 2026-12-11.
 * NOT production, NOT a formal storage interface (0/6), never compiled
 * in the pinned XNU context. DO NOT BOOT.
 *
 * One real offline step past storage-readonly-adapter-20261211: that
 * adapter consumes a caller-supplied yudi_ufs_board_description, but
 * nothing built one, and its description_status() did not reject
 * overlapping MMIO windows or a non-SPI interrupt id. This unit builds
 * the description from raw property blobs the target unit fetched
 * (property NAMES stay with the target/DT review point R1 -- none is
 * invented here), with the exact-width rule of the locked shape
 * (NativeUfs.cpp validateDescription at 647ec86c: u64 windows, u32
 * cells, wrong width refused before the first MMIO read; no value
 * from that file appears here), then applies coherence gates.
 *
 * Missing blob => present=false (adapter returns MISSING, zero
 * hardware calls). Wrong width => CAPABILITY, whole output zeroed.
 * smmu_handover_proven is NOT a blob: no DT property can prove a
 * firmware handover, so it is a separate evidence flag the caller may
 * set only from yudi firmware evidence; default construction leaves
 * it false. No geometry, disk number, LBA, placement, write, service
 * or registration exists here. */
#ifndef YUDI_UFS_DESCRIPTION_H
#define YUDI_UFS_DESCRIPTION_H
#include "yudi_ufs_readonly_adapter.h"
#ifdef __cplusplus
extern "C" {
#endif
/* One fetched property: data==NULL means absent (unknown, not zero). */
struct yudi_ufs_blob { const uint8_t *data; size_t bytes; };
/* Windows are (base,size) u64LE pairs (16B); cells are u32LE (4B).
 * ADT integers are little-endian (devicetree.py at core f383c9fa). */
struct yudi_ufs_description_blobs {
    struct yudi_ufs_blob host, phy, gcc, clkref, smmu;
    struct yudi_ufs_blob smmu_stream_id, spi;
    struct yudi_ufs_blob smmu_context_banks, smmu_match_groups;
};
/* OK even if fields are missing (presence carries that); CAPABILITY on
 * any wrong width, output zeroed; ARGUMENT on NULL. Handover stays
 * false unless handover_evidence_proven is true. */
int yudi_ufs_description_from_blobs(
    const struct yudi_ufs_description_blobs *blobs,
    bool handover_evidence_proven,
    struct yudi_ufs_board_description *out);
/* Coherence beyond presence, for the adapter to call after its
 * presence check and before any hardware call: present windows are
 * non-empty, non-wrapping and pairwise non-overlapping; a present SPI
 * is an architectural SPI INTID (32..1019, ArmCpu.cpp:1313 at core
 * f383c9fa; the distributor's implemented count is checked again by
 * ArmCpu at attach); present banks/groups are non-zero. No alignment
 * is imposed: yudi window alignment is unproven and guessing 4KiB
 * could reject a legitimate description. MISSING fields are skipped
 * here -- presence remains the adapter's MISSING gate. */
int yudi_ufs_description_coherence(
    const struct yudi_ufs_board_description *d);
#ifdef __cplusplus
}
#endif
#endif
