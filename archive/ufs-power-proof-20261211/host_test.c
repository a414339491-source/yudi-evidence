/* Synthetic host tests only: no hardware, no MMIO, no real values. */
#include "yudi_ufs_power_proof.h"
#include <stdio.h>
#include <string.h>
static int n, bad;
static void ck(const char *name, bool ok)
{ n++; if (!ok) { bad++; printf("FAIL %s\n", name); } }
static struct yudi_evidence ev(enum yudi_evidence_source s)
{ struct yudi_evidence e = { true, s }; return e; }

static struct yudi_smmu_power_evidence good(void)
{
    struct yudi_smmu_power_evidence e; memset(&e, 0, sizeof e);
    e.access_safety = ev(YUDI_SRC_OWNER_ATTESTATION);
    e.idr_stable_coherent = ev(YUDI_SRC_LIVE_READBACK);
    e.snapshot_stable = ev(YUDI_SRC_LIVE_READBACK);
    e.owner_holds_state = ev(YUDI_SRC_OWNER_ATTESTATION);
    e.review_rescope = ev(YUDI_SRC_REVIEW_DECISION);
    return e; /* tcu_direct absent: the v1 reality */
}
static struct yudi_hw_open_claim hw(void)
{
    struct yudi_hw_open_claim c; memset(&c, 0, sizeof c);
    c.description_validated = ev(YUDI_SRC_LIVE_READBACK);
    c.handover_proven = ev(YUDI_SRC_LIVE_READBACK);
    c.phy_layout = c.regulators = c.interconnect = c.clock_sequence =
        c.reset_line = c.dma_buffers = c.timeouts = ev(YUDI_SRC_EVIDENCED_DOC);
    return c;
}
int main(void)
{
    struct yudi_smmu_power_evidence e = good(), x;
    /* The headline: as worded, v1 can never set the flag. */
    ck("strict-v1-refuses", !yudi_smmu_clocks_power_on(
        YUDI_POWER_STRICT_AS_WORDED, &e).clocks_power_on);
    ck("strict-reason-tcu", yudi_smmu_clocks_power_on(
        YUDI_POWER_STRICT_AS_WORDED, &e).reasons == YUDI_PR_TCU_DIRECT);
    ck("rescoped-with-review", yudi_smmu_clocks_power_on(
        YUDI_POWER_V1_RESCOPED, &e).clocks_power_on);
    x = e; x.review_rescope.present = false;
    ck("rescoped-no-review-refuses", !yudi_smmu_clocks_power_on(
        YUDI_POWER_V1_RESCOPED, &x).clocks_power_on);
    x = e; x.review_rescope = ev(YUDI_SRC_OWNER_ATTESTATION);
    ck("owner-cannot-self-review", !yudi_smmu_clocks_power_on(
        YUDI_POWER_V1_RESCOPED, &x).clocks_power_on);
    x = e; x.tcu_direct_status = ev(YUDI_SRC_INFERRED);
    ck("inferred-tcu-strict-refuses", !yudi_smmu_clocks_power_on(
        YUDI_POWER_STRICT_AS_WORDED, &x).clocks_power_on);
    ck("inferred-tcu-rescoped-refuses", !yudi_smmu_clocks_power_on(
        YUDI_POWER_V1_RESCOPED, &x).clocks_power_on);
    x = e; x.tcu_direct_status = ev(YUDI_SRC_LIVE_READBACK);
    ck("direct-live-tcu-strict-ok", yudi_smmu_clocks_power_on(
        YUDI_POWER_STRICT_AS_WORDED, &x).clocks_power_on);
    /* Each config item load-bearing, and weak sources never count. */
    struct yudi_evidence *items[4];
    const char *names[4] = {"safety","idr","snapshot","owner"};
    for (int i = 0; i < 4; i++) {
        x = e; items[0]=&x.access_safety; items[1]=&x.idr_stable_coherent;
        items[2]=&x.snapshot_stable; items[3]=&x.owner_holds_state;
        items[i]->present = false;
        char b[64]; snprintf(b, sizeof b, "missing-%s-refuses", names[i]);
        ck(b, !yudi_smmu_clocks_power_on(YUDI_POWER_V1_RESCOPED, &x).clocks_power_on);
        for (int s = YUDI_SRC_DT_ONLY; s <= YUDI_SRC_INFERRED; s++) {
            x = e; items[0]=&x.access_safety; items[1]=&x.idr_stable_coherent;
            items[2]=&x.snapshot_stable; items[3]=&x.owner_holds_state;
            *items[i] = ev((enum yudi_evidence_source)s);
            snprintf(b, sizeof b, "weak-source-%s-%d", names[i], s);
            ck(b, !yudi_smmu_clocks_power_on(YUDI_POWER_V1_RESCOPED, &x).clocks_power_on);
        }
    }
    ck("null-refuses", !yudi_smmu_clocks_power_on(YUDI_POWER_V1_RESCOPED, NULL).clocks_power_on);
    ck("bad-mode-refuses", !yudi_smmu_clocks_power_on(
        (enum yudi_power_mode)9, &e).clocks_power_on);

    struct yudi_hw_open_claim c = hw(), y;
    ck("hw-may-start", yudi_ufs_hw_open_gate(&c).may_start);
    ck("hw-not-publish-unstarted", !yudi_ufs_hw_open_gate(&c).may_publish);
    y = c; for (int i = 0; i < YUDI_HW_STAGE_COUNT; i++) y.stage_done[i] = true;
    y.capacity_probed = y.read_only = true;
    ck("hw-full-publish", yudi_ufs_hw_open_gate(&y).may_publish);
    /* Every prerequisite load-bearing. */
    struct yudi_evidence *pre[9];
    for (int i = 0; i < 9; i++) {
        y = c; pre[0]=&y.description_validated; pre[1]=&y.handover_proven;
        pre[2]=&y.phy_layout; pre[3]=&y.regulators; pre[4]=&y.interconnect;
        pre[5]=&y.clock_sequence; pre[6]=&y.reset_line; pre[7]=&y.dma_buffers;
        pre[8]=&y.timeouts; pre[i]->present = false;
        char b[64]; snprintf(b, sizeof b, "prereq-%d-refuses", i);
        ck(b, !yudi_ufs_hw_open_gate(&y).may_start);
    }
    y = c; y.handover_proven = ev(YUDI_SRC_EVIDENCED_DOC);
    ck("handover-not-a-document", !yudi_ufs_hw_open_gate(&y).may_start);
    y = c; y.phy_layout = ev(YUDI_SRC_DT_ONLY);
    ck("phy-dt-only-refuses", !yudi_ufs_hw_open_gate(&y).may_start);
    for (unsigned f = 0; f < 8; f++) {
        y = c; y.forbidden = 1u << f;
        char b[64]; snprintf(b, sizeof b, "forbidden-%u-refuses", f);
        ck(b, !yudi_ufs_hw_open_gate(&y).may_start &&
              !yudi_ufs_hw_open_gate(&y).may_publish);
    }
    y = c; y.stage_done[YUDI_HW_LINK_STARTUP] = true; /* gap before it */
    ck("stage-gap", (yudi_ufs_hw_open_gate(&y).reasons & YUDI_HR_STAGE_GAP) &&
                    !yudi_ufs_hw_open_gate(&y).may_publish);
    y = c; y.stage_done[0] = true; y.stage_failed = true;
    ck("failed-dirty-cleanup", yudi_ufs_hw_open_gate(&y).reasons & YUDI_HR_CLEANUP);
    y.released_everything = y.out_zeroed = true;
    ck("failed-clean-no-publish", !yudi_ufs_hw_open_gate(&y).may_publish &&
                                  !(yudi_ufs_hw_open_gate(&y).reasons & YUDI_HR_CLEANUP));
    y = c; for (int i = 0; i < YUDI_HW_STAGE_COUNT; i++) y.stage_done[i] = true;
    y.read_only = true; /* capacity not probed */
    ck("no-capacity-no-publish", !yudi_ufs_hw_open_gate(&y).may_publish);
    y.capacity_probed = true; y.read_only = false;
    ck("writable-no-publish", !yudi_ufs_hw_open_gate(&y).may_publish);
    ck("hw-null", !yudi_ufs_hw_open_gate(NULL).may_start);
    /* Today, honestly: nothing evidenced -> nothing starts. */
    memset(&y, 0, sizeof y);
    ck("today-all-absent-refuses", !yudi_ufs_hw_open_gate(&y).may_start);
    printf("%d/%d passed\n", n - bad, n);
    return bad != 0;
}
