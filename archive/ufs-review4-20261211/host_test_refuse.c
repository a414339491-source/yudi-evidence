/* Self-written host test 2026-12-11: ownership/evidence-flag absence
 * must refuse the WHOLE transaction. Links the in-case pure-logic unit
 * ufs-smmu-20261211/yudi_smmu_handover.c (read in full first; no MMIO).
 * No hardware/programming/readback unit exists and none is approved:
 * mmio/publish here are harness counters that a would-be next stage
 * could only bump on a non-REFUSE plan -- synthetic, proves the gate
 * shape on host only, never target behaviour. Snapshot is synthetic
 * (pgshift/numpage chosen to fit, NOT a yudi hardware claim). */
#include "../ufs-smmu-20261211/yudi_smmu_handover.h"
#include <stdio.h>
#include <string.h>
static int passed, total, mmio_calls, publish_calls;
static void check(const char *n, int ok){ total++; if(ok){passed++;printf("PASS %s\n",n);}else printf("FAIL %s\n",n); }
/* Would-be next stage: unreachable on REFUSE, by construction. */
static void next_stage(struct yudi_smmu_plan p){
    if (p.decision==YUDI_SMMU_REFUSE || p.reasons) return;
    mmio_calls++; publish_calls++;
}
static struct yudi_smmu_snapshot snap(void){
    struct yudi_smmu_snapshot s; memset(&s,0,sizeof s);
    s.idr_read=true; s.idr_groups=120; s.idr_banks=78;
    s.stream_matching=true; s.page_geometry_read=true;
    s.pgshift=12; s.numpage=2; /* synthetic only */
    return s;
}
static struct yudi_smmu_proofs all_true(void){
    struct yudi_smmu_proofs p; memset(&p,1,sizeof p); return p;
}
static int refused_whole(struct yudi_smmu_plan p){
    mmio_calls=publish_calls=0; next_stage(p);
    return p.decision==YUDI_SMMU_REFUSE && p.group==YUDI_SMMU_NONE &&
           p.cb==YUDI_SMMU_NONE && !p.handover_proven &&
           mmio_calls==0 && publish_calls==0;
}
int main(void){
    struct yudi_smmu_snapshot s=snap(); struct yudi_smmu_proofs p=all_true();
    struct yudi_smmu_plan base=yudi_smmu_evaluate(&s,&p);
    check("baseline-all-flags-plans-not-proven",
          base.decision==YUDI_SMMU_PLAN_NEW_GROUP && !base.handover_proven);
    /* Each of the 8 evidence flags, cleared alone. */
    bool *flags[8]; const char *names[8]={
      "single_smmu_owner","clocks_power_on","s2cr_write_behaviour",
      "other_streams_preserved","ufs_dma_quiesced","own_page_tables",
      "fault_irq_routed","tlb_sync_known"};
    for(int i=0;i<8;i++){
        struct yudi_smmu_proofs q=all_true();
        flags[0]=&q.single_smmu_owner; flags[1]=&q.clocks_power_on;
        flags[2]=&q.s2cr_write_behaviour; flags[3]=&q.other_streams_preserved;
        flags[4]=&q.ufs_dma_quiesced; flags[5]=&q.own_page_tables;
        flags[6]=&q.fault_irq_routed; flags[7]=&q.tlb_sync_known;
        *flags[i]=false;
        struct yudi_smmu_plan r=yudi_smmu_evaluate(&s,&q);
        char buf[96]; snprintf(buf,sizeof buf,"missing-%s-whole-refuse-0mmio-0publish",names[i]);
        check(buf, refused_whole(r) && (r.reasons & YUDI_R_PROOFS));
    }
    struct yudi_smmu_proofs none; memset(&none,0,sizeof none);
    check("all-flags-missing-whole-refuse", refused_whole(yudi_smmu_evaluate(&s,&none)));
    check("null-proofs-whole-refuse", refused_whole(yudi_smmu_evaluate(&s,NULL)));
    /* Ownership missing also blocks the reprogram shape (exact SID). */
    struct yudi_smmu_snapshot s2=snap();
    s2.smr[3].valid=true; s2.smr[3].id=0xe0; s2.smr[3].mask=0;
    s2.smr[3].kind=YUDI_S2CR_FAULT;
    struct yudi_smmu_proofs q=all_true(); q.single_smmu_owner=false;
    check("exact-sid-no-owner-whole-refuse", refused_whole(yudi_smmu_evaluate(&s2,&q)));
    /* Every CB owned by others: refuse, never steal. */
    struct yudi_smmu_snapshot s3=snap();
    for(unsigned i=0;i<YUDI_SMMU_BANKS_STOCK;i++) s3.cb_reserved[i]=true;
    check("all-cb-reserved-whole-refuse", refused_whole(yudi_smmu_evaluate(&s3,&p)));
    /* A refused plan can never become proven, even with all-true readback. */
    struct yudi_smmu_readback b; memset(&b,1,sizeof b);
    struct yudi_smmu_plan r=yudi_smmu_evaluate(&s,&none);
    check("refused-never-proven", !yudi_smmu_handover_proven(&r,&b));
    printf("%d/%d passed\n",passed,total);
    return passed==total?0:1;
}
