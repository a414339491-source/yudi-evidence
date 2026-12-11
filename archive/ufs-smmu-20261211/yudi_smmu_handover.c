#include "yudi_smmu_handover.h"
static bool matches(const struct yudi_smr_decoded *s, uint32_t sid)
{ return s->valid && (sid & ~s->mask) == (s->id & ~s->mask); }
static bool all_proofs(const struct yudi_smmu_proofs *p)
{ return p->single_smmu_owner && p->clocks_power_on &&
         p->s2cr_write_behaviour && p->other_streams_preserved &&
         p->ufs_dma_quiesced && p->own_page_tables && p->fault_irq_routed &&
         p->tlb_sync_known; }
struct yudi_smmu_plan yudi_smmu_evaluate(const struct yudi_smmu_snapshot *s,
                                         const struct yudi_smmu_proofs *p)
{
    struct yudi_smmu_plan r = { YUDI_SMMU_REFUSE, 0, YUDI_SMMU_NONE,
                                YUDI_SMMU_NONE, false };
    if (!s || !p) { r.reasons = YUDI_R_ARGUMENT; return r; }
    if (!s->idr_read) r.reasons |= YUDI_R_IDR_UNREAD;
    else if (s->idr_groups != YUDI_SMMU_GROUPS_STOCK ||
             s->idr_banks != YUDI_SMMU_BANKS_STOCK)
        r.reasons |= YUDI_R_IDR_MISMATCH; /* DT override != hardware: stop,
                                             a human re-derives the shape */
    if (!s->stream_matching) r.reasons |= YUDI_R_NOT_STREAM_MATCH;
    /* CB geometry must be read, sane, and fit the one evidenced window.
     * pgshift is not assumed (78 banks fit at 4K, not at 64K). */
    if (!s->page_geometry_read || s->pgshift < 12 || s->pgshift > 16 ||
        s->numpage == 0 ||
        ((uint64_t)s->numpage + YUDI_SMMU_BANKS_STOCK) << s->pgshift >
            YUDI_SMMU_WINDOW_BYTES)
        r.reasons |= YUDI_R_GEOMETRY;
    uint32_t hits = 0, hit = YUDI_SMMU_NONE, free_group = YUDI_SMMU_NONE;
    bool cb_used[YUDI_SMMU_BANKS_STOCK] = {0};
    for (uint32_t i = 0; i < YUDI_SMMU_GROUPS_STOCK; i++) {
        const struct yudi_smr_decoded *m = &s->smr[i];
        if (!m->valid) { if (free_group == YUDI_SMMU_NONE) free_group = i;
                         continue; }
        if (m->kind == YUDI_S2CR_UNKNOWN) r.reasons |= YUDI_R_SNAPSHOT;
        if (m->kind == YUDI_S2CR_TRANSLATE) {
            if (m->cbndx >= YUDI_SMMU_BANKS_STOCK) r.reasons |= YUDI_R_SNAPSHOT;
            else cb_used[m->cbndx] = true;
        }
        if (matches(m, YUDI_SMMU_SID_UFS)) { hits++; hit = i; }
    }
    if (hits > 1) r.reasons |= YUDI_R_AMBIGUOUS_SID;
    if (hits == 1 && (s->smr[hit].id != YUDI_SMMU_SID_UFS ||
                      s->smr[hit].mask != 0))
        r.reasons |= YUDI_R_MASKED_OVERLAP; /* a masked group swallowing
                                               0xe0 is someone else's */
    if (hits == 0 && free_group == YUDI_SMMU_NONE) r.reasons |= YUDI_R_NO_FREE_GROUP;
    uint32_t cb = YUDI_SMMU_NONE;
    for (uint32_t i = 0; i < YUDI_SMMU_BANKS_STOCK; i++)
        if (!cb_used[i] && !s->cb_reserved[i]) { cb = i; break; }
    if (cb == YUDI_SMMU_NONE) r.reasons |= YUDI_R_NO_FREE_CB;
    if (!all_proofs(p)) r.reasons |= YUDI_R_PROOFS;
    if (r.reasons) return r;
    r.cb = cb; /* always a fresh CB with our tables, even on reprogram:
                  the inherited bank's tables/owner are unknown */
    if (hits == 1) { r.decision = YUDI_SMMU_PLAN_REPROGRAM; r.group = hit; }
    else { r.decision = YUDI_SMMU_PLAN_NEW_GROUP; r.group = free_group; }
    return r;
}
bool yudi_smmu_handover_proven(const struct yudi_smmu_plan *r,
                               const struct yudi_smmu_readback *b)
{
    return r && b && r->decision != YUDI_SMMU_REFUSE && r->reasons == 0 &&
           b->group_exact && b->cb_ours && b->others_unchanged &&
           b->tlb_sync_done && b->dma_probe_ok && b->no_fault;
}
