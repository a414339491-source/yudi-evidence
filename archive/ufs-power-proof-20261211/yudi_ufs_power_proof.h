/* yudi clocks_power_on proof + hw_open_readonly contract gate.
 * OFFLINE pure logic, 2026-12-11. DO NOT BOOT. 0/6.
 * No MMIO, no register values, no programming sequence, no window
 * widening, no other board's values. Inputs are claims a future,
 * separately reviewed capture/hardware unit must earn; this unit only
 * checks that each claim is present AND carries an acceptable source.
 * It cannot verify that a caller told the truth about a source.
 *
 * Why this exists (ufs-review4-20261211): the in-record flag
 * clocks_power_on was commented "SMMU/TCU path powered, no halt"
 * (ufs-smmu-20261211/yudi_smmu_handover.h:40), but TCU/TBU lie outside
 * the five windows and their register semantics are unproven, so no
 * honest way to set the flag as worded was designed. See report.txt.
 */
#ifndef YUDI_UFS_POWER_PROOF_H
#define YUDI_UFS_POWER_PROOF_H
#include <stdbool.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

/* Provenance of one evidence claim. DT presence, Android behaviour and
 * inference from a different block NEVER prove a live power state. */
enum yudi_evidence_source {
    YUDI_SRC_NONE = 0,
    YUDI_SRC_DT_ONLY,          /* node/property exists: not live state */
    YUDI_SRC_ANDROID,          /* another boot chain: not this one */
    YUDI_SRC_INFERRED,         /* e.g. IDR reads, therefore TCU runs */
    YUDI_SRC_LIVE_READBACK,    /* decoded read in THIS boot, in-window */
    YUDI_SRC_OWNER_ATTESTATION,/* single SMMU owner / platform service */
    YUDI_SRC_REVIEW_DECISION,  /* recorded Dot/Tom review outcome */
    YUDI_SRC_EVIDENCED_DOC     /* per-item F/P document, for static facts */
};
struct yudi_evidence { bool present; enum yudi_evidence_source source; };

/* ---- clocks_power_on, decomposed ------------------------------------
 * Config-path items are in the existing SMMU window; the translation
 * path (TCU/TBU actually translating) is NOT observable there. Two
 * modes, and the caller may not pick the easier one by itself:
 *  STRICT_AS_WORDED: original comment. Requires direct TCU/TBU status,
 *    which v1 cannot supply without a reviewed extra window plus
 *    proven semantics. Expected v1 result: refuse, forever, honestly.
 *  V1_RESCOPED: PROPOSAL only. Flag means "SMMU config path powered and
 *    held stable"; translation is proven later by the already-required
 *    bounded DMA probe in yudi_smmu_handover_proven(), never here.
 *    Usable only with a recorded review decision accepting the rescope.
 */
enum yudi_power_mode { YUDI_POWER_STRICT_AS_WORDED = 0, YUDI_POWER_V1_RESCOPED };
struct yudi_smmu_power_evidence {
    /* First MMIO read cannot wedge the boot: synchronous abort/SError
     * from an unclocked config port is recoverable in this context, or
     * the owner attests config access is safe. Public arm-smmu work
     * warns unclocked SMMU reads can raise NoC errors (report.txt). */
    struct yudi_evidence access_safety;
    /* IDR0/IDR1 decoded coherent and identical across two reads. */
    struct yudi_evidence idr_stable_coherent;
    /* Full SMR/S2CR snapshot identical across two reads (retention of
     * config state; proves nothing about translation). */
    struct yudi_evidence snapshot_stable;
    /* Single owner serialises access and holds power/clock state from
     * snapshot through the DMA probe: no gating transition between. */
    struct yudi_evidence owner_holds_state;
    /* Direct TCU/TBU halt/status. Out of window, semantics unproven:
     * absent in v1 by design. INFERRED is rejected in both modes. */
    struct yudi_evidence tcu_direct_status;
    /* Recorded review acceptance of the v1 rescope. */
    struct yudi_evidence review_rescope;
};
enum yudi_power_reason {
    YUDI_PR_ARGUMENT   = 1u<<0, YUDI_PR_ACCESS_SAFETY = 1u<<1,
    YUDI_PR_IDR        = 1u<<2, YUDI_PR_SNAPSHOT      = 1u<<3,
    YUDI_PR_OWNER      = 1u<<4, YUDI_PR_TCU_DIRECT    = 1u<<5,
    YUDI_PR_REVIEW     = 1u<<6, YUDI_PR_MODE          = 1u<<7
};
struct yudi_power_verdict { bool clocks_power_on; uint32_t reasons; };
/* Any missing/unacceptable item refuses the whole flag; no partial. */
struct yudi_power_verdict yudi_smmu_clocks_power_on(
    enum yudi_power_mode, const struct yudi_smmu_power_evidence *);

/* ---- yudi_sm8475_ufs_hw_open_readonly contract gate ------------------
 * Shape only. Stage names follow the public Linux UFS order cited in
 * report.txt (supplies/clocks, variant+PHY power-up inside host
 * enable, link startup, device-init verify, descriptors); that is
 * direction, NOT an evidenced yudi sequence, and no step's register
 * contents, voltages, rates, votes or delays appear here.
 * Prerequisites are static facts, each needing its own F/P document or
 * a platform-service attestation -- several (regulators, interconnect
 * vote, reset GPIO, RPMh ref clock) are not in the five MMIO windows
 * and must arrive as platform services, never as silently added maps.
 */
enum yudi_hw_stage {
    YUDI_HW_SUPPLIES_ICC = 0, YUDI_HW_CLOCKS_RESET, YUDI_HW_PHY,
    YUDI_HW_HOST_ENABLE, YUDI_HW_LINK_STARTUP, YUDI_HW_DEVICE_INIT,
    YUDI_HW_DESCRIPTORS, YUDI_HW_STAGE_COUNT
};
enum yudi_hw_forbidden {
    YUDI_FB_STORAGE_WRITE = 1u<<0, YUDI_FB_ERASE_UNMAP   = 1u<<1,
    YUDI_FB_WINDOW_DATA   = 1u<<2, /* open reads no window data */
    YUDI_FB_OUT_OF_WINDOW = 1u<<3, /* TCU/TBU/ICE/HWKM/TLMM maps */
    YUDI_FB_WRITE_PATH    = 1u<<4, /* incl. boot-arg enablement */
    YUDI_FB_GLOBAL_RESET  = 1u<<5, /* SMMU or shared-domain reset */
    YUDI_FB_PUBLISH_EARLY = 1u<<6, /* provider before descriptors */
    YUDI_FB_GUESSED_VALUE = 1u<<7  /* any unevidenced numeric input */
};
struct yudi_hw_open_claim {
    struct yudi_evidence description_validated; /* adapter, before HW */
    struct yudi_evidence handover_proven;       /* see deadlock note */
    struct yudi_evidence phy_layout;            /* unproven today */
    struct yudi_evidence regulators;            /* voltages unproven */
    struct yudi_evidence interconnect;          /* vote unproven */
    struct yudi_evidence clock_sequence;        /* order/rates unproven */
    struct yudi_evidence reset_line;            /* GPIO service, unproven */
    struct yudi_evidence dma_buffers;   /* own least-privilege mapping */
    struct yudi_evidence timeouts;      /* bounded waits, evidenced */
    bool stage_done[YUDI_HW_STAGE_COUNT];
    bool stage_failed;          /* any stage returned failure */
    bool released_everything;   /* failure path cleanup complete */
    bool out_zeroed;            /* failure leaves *out zeroed */
    bool capacity_probed;       /* disk/LBA/limit from device, not DT */
    bool read_only;             /* provider exposes no write member */
    uint32_t forbidden;         /* enum yudi_hw_forbidden mask */
};
enum yudi_hw_reason {
    YUDI_HR_ARGUMENT = 1u<<0, YUDI_HR_PREREQ = 1u<<1,
    YUDI_HR_FORBIDDEN= 1u<<2, YUDI_HR_STAGE_GAP = 1u<<3,
    YUDI_HR_CLEANUP  = 1u<<4, YUDI_HR_CAPACITY = 1u<<5
};
struct yudi_hw_verdict { bool may_start, may_publish; uint32_t reasons; };
/* may_start: every prerequisite evidenced, nothing forbidden.
 * may_publish: additionally all stages done as a gap-free prefix, no
 * failure, capacity probed live, read-only. A failed open is only a
 * clean refusal if everything was released and *out zeroed; otherwise
 * HR_CLEANUP. Stages done out of order (gap) refuse the whole claim.
 *
 * DEADLOCK, recorded not solved here: the in-record adapter requires
 * smmu_handover_proven before any hardware call, while handover proof
 * requires a bounded UFS DMA probe, which needs the host brought up.
 * As written the chain can never open. Resolving it (owner-run bounded
 * probe before the adapter, or splitting bring-up from publish) is a
 * review decision; this gate keeps both requirements and refuses. */
struct yudi_hw_verdict yudi_ufs_hw_open_gate(const struct yudi_hw_open_claim *);

#ifdef __cplusplus
}
#endif
#endif
