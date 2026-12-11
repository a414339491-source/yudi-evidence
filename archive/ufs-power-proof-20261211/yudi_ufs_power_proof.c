/* Pure logic; see the header. No MMIO, no values, no sequence. */
#include "yudi_ufs_power_proof.h"

static bool live(const struct yudi_evidence *e)
{ return e->present && e->source == YUDI_SRC_LIVE_READBACK; }
static bool owner(const struct yudi_evidence *e)
{ return e->present && e->source == YUDI_SRC_OWNER_ATTESTATION; }
static bool documented(const struct yudi_evidence *e)
{ return e->present && (e->source == YUDI_SRC_EVIDENCED_DOC ||
                        e->source == YUDI_SRC_OWNER_ATTESTATION ||
                        e->source == YUDI_SRC_LIVE_READBACK); }

struct yudi_power_verdict yudi_smmu_clocks_power_on(
    enum yudi_power_mode mode, const struct yudi_smmu_power_evidence *e)
{
    struct yudi_power_verdict r = { false, 0 };
    if (!e) { r.reasons = YUDI_PR_ARGUMENT; return r; }
    if (mode != YUDI_POWER_STRICT_AS_WORDED && mode != YUDI_POWER_V1_RESCOPED)
        r.reasons |= YUDI_PR_MODE;
    /* Safety may be attested by the owner or shown live; DT/Android/
     * inference never make a first unclocked read safe. */
    if (!owner(&e->access_safety) && !live(&e->access_safety))
        r.reasons |= YUDI_PR_ACCESS_SAFETY;
    if (!live(&e->idr_stable_coherent)) r.reasons |= YUDI_PR_IDR;
    if (!live(&e->snapshot_stable))     r.reasons |= YUDI_PR_SNAPSHOT;
    if (!owner(&e->owner_holds_state))  r.reasons |= YUDI_PR_OWNER;
    if (mode == YUDI_POWER_STRICT_AS_WORDED) {
        /* As worded, only a direct live TCU/TBU status counts. IDR
         * reading back is config-path evidence, not translation. */
        if (!live(&e->tcu_direct_status)) r.reasons |= YUDI_PR_TCU_DIRECT;
    } else if (mode == YUDI_POWER_V1_RESCOPED) {
        if (!e->review_rescope.present ||
            e->review_rescope.source != YUDI_SRC_REVIEW_DECISION)
            r.reasons |= YUDI_PR_REVIEW;
        /* A claimed TCU status from inference/DT/Android is a false
         * claim even in rescoped mode: refuse rather than ignore it. */
        if (e->tcu_direct_status.present && !live(&e->tcu_direct_status))
            r.reasons |= YUDI_PR_TCU_DIRECT;
    }
    r.clocks_power_on = r.reasons == 0;
    return r;
}

struct yudi_hw_verdict yudi_ufs_hw_open_gate(const struct yudi_hw_open_claim *c)
{
    struct yudi_hw_verdict r = { false, false, 0 };
    if (!c) { r.reasons = YUDI_HR_ARGUMENT; return r; }
    const struct yudi_evidence *pre[] = {
        &c->description_validated, &c->handover_proven, &c->phy_layout,
        &c->regulators, &c->interconnect, &c->clock_sequence,
        &c->reset_line, &c->dma_buffers, &c->timeouts };
    for (unsigned i = 0; i < sizeof(pre) / sizeof(pre[0]); i++)
        if (!documented(pre[i])) r.reasons |= YUDI_HR_PREREQ;
    /* Handover is a live outcome, not a document. */
    if (!live(&c->handover_proven) && !owner(&c->handover_proven))
        r.reasons |= YUDI_HR_PREREQ;
    if (c->forbidden) r.reasons |= YUDI_HR_FORBIDDEN;
    r.may_start = !(r.reasons & (YUDI_HR_PREREQ | YUDI_HR_FORBIDDEN));

    bool gap = false, seen_undone = false, all = true;
    for (unsigned i = 0; i < YUDI_HW_STAGE_COUNT; i++) {
        if (!c->stage_done[i]) { seen_undone = true; all = false; }
        else if (seen_undone) gap = true; /* later stage without earlier */
    }
    if (gap) r.reasons |= YUDI_HR_STAGE_GAP;
    if (c->stage_failed && (!c->released_everything || !c->out_zeroed))
        r.reasons |= YUDI_HR_CLEANUP;
    if (all && !c->stage_failed && (!c->capacity_probed || !c->read_only))
        r.reasons |= YUDI_HR_CAPACITY;
    r.may_publish = r.may_start && r.reasons == 0 && all && !c->stage_failed;
    if (!r.may_start) r.may_publish = false;
    return r;
}
