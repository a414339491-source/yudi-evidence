/* yudi apps-SMMU handover: OFFLINE design unit, 2026-12-11. DO NOT BOOT.
 * Pure classification/gating over a DECODED snapshot. No MMIO, no raw
 * register bit decoding (EXIDS moves the SMR valid indication; the raw
 * layout is unproven until IDR0/IDR1 are read on hardware), no page
 * tables, no bypass, no inherited context bank, no other board's values.
 * Board facts (F=stock DTB, see ufs-provider-20261211): SMMU base window
 * 0x15000000/0x100000, UFS SID 0xe0 mask 0, banks override 78, SMR
 * groups override 120, qcom,skip-init present (other execution
 * environments may own banks/streams: this unit never resets globally).
 * TCU/TBU are deliberately absent: see report.txt (review pending). */
#ifndef YUDI_SMMU_HANDOVER_H
#define YUDI_SMMU_HANDOVER_H
#include <stdbool.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define YUDI_SMMU_SID_UFS 0xe0u
#define YUDI_SMMU_GROUPS_STOCK 120u
#define YUDI_SMMU_BANKS_STOCK 78u
#define YUDI_SMMU_WINDOW_BYTES 0x100000u
#define YUDI_SMMU_NONE 0xffffffffu

enum yudi_s2cr_kind { YUDI_S2CR_TRANSLATE, YUDI_S2CR_BYPASS,
                      YUDI_S2CR_FAULT, YUDI_S2CR_UNKNOWN };
struct yudi_smr_decoded { bool valid; uint32_t id, mask;
                          enum yudi_s2cr_kind kind; uint32_t cbndx; };
struct yudi_smmu_snapshot {
    bool idr_read; uint32_t idr_groups, idr_banks; /* hardware, not DT */
    bool stream_matching; bool page_geometry_read;
    uint32_t pgshift, numpage; /* CB n at (numpage+n)<<pgshift, arch. */
    struct yudi_smr_decoded smr[YUDI_SMMU_GROUPS_STOCK];
    bool cb_reserved[YUDI_SMMU_BANKS_STOCK]; /* owner-supplied: other EEs,
                                                display, coprocessors */
};
/* Every flag is an evidence claim a future hardware unit must earn;
 * none may be set from DT, from Android behaviour, or by default. */
struct yudi_smmu_proofs {
    bool single_smmu_owner;      /* one owner for all clients, not UFS */
    bool clocks_power_on;        /* SMMU/TCU path powered, no halt */
    bool s2cr_write_behaviour;   /* hypervisor/firmware mediation known */
    bool other_streams_preserved;/* snapshot kept, no global reset */
    bool ufs_dma_quiesced;       /* host stopped before any reprogram */
    bool own_page_tables;        /* least-privilege tables we built */
    bool fault_irq_routed;       /* global + chosen CB fault IRQ */
    bool tlb_sync_known;         /* invalidate+sync completion proven */
};
enum yudi_smmu_decision {
    YUDI_SMMU_REFUSE = 0,        /* default; reasons say why */
    YUDI_SMMU_PLAN_NEW_GROUP,    /* SID absent: free group + free CB */
    YUDI_SMMU_PLAN_REPROGRAM     /* exact SID present, CB NOT inherited */
};
enum yudi_smmu_reason {
    YUDI_R_ARGUMENT = 1u<<0, YUDI_R_IDR_UNREAD = 1u<<1,
    YUDI_R_IDR_MISMATCH = 1u<<2, YUDI_R_NOT_STREAM_MATCH = 1u<<3,
    YUDI_R_GEOMETRY = 1u<<4, YUDI_R_AMBIGUOUS_SID = 1u<<5,
    YUDI_R_MASKED_OVERLAP = 1u<<6, YUDI_R_NO_FREE_GROUP = 1u<<7,
    YUDI_R_NO_FREE_CB = 1u<<8, YUDI_R_PROOFS = 1u<<9,
    YUDI_R_SNAPSHOT = 1u<<10
};
struct yudi_smmu_plan { enum yudi_smmu_decision decision; uint32_t reasons;
                        uint32_t group, cb; bool handover_proven; };
/* handover_proven is ALWAYS false here: a plan is not a handover. */
struct yudi_smmu_plan yudi_smmu_evaluate(const struct yudi_smmu_snapshot *,
                                         const struct yudi_smmu_proofs *);
/* The only path to true, and only with post-programming evidence:
 * exact readback of our group/CB, every other valid stream unchanged,
 * TLB sync completed, and a fault-free bounded UFS DMA probe: the host
 * reads descriptors from and writes status/data only into our own
 * mapped buffers (storage itself stays read-only; DMA is not). Synthetic
 * host tests exercising it prove no hardware. */
struct yudi_smmu_readback { bool group_exact, cb_ours, others_unchanged,
                            tlb_sync_done, dma_probe_ok, no_fault; };
bool yudi_smmu_handover_proven(const struct yudi_smmu_plan *,
                               const struct yudi_smmu_readback *);
#ifdef __cplusplus
}
#endif
#endif
