/* Self-written host test; synthetic snapshots only, no hardware. */
#include "yudi_smmu_handover.h"
#include <stdio.h>
#include <string.h>
static int fails,total;
#define T(n,c) do{total++;if(!(c)){fails++;printf("FAIL %s\n",n);}else printf("ok %s\n",n);}while(0)
static struct yudi_smmu_snapshot base(void){struct yudi_smmu_snapshot s;
 memset(&s,0,sizeof s);s.idr_read=true;s.idr_groups=120;s.idr_banks=78;
 s.stream_matching=true;s.page_geometry_read=true;s.pgshift=12;s.numpage=2;
 /* display-like other stream, must survive untouched */
 s.smr[0]=(struct yudi_smr_decoded){true,0x2800,0,YUDI_S2CR_TRANSLATE,0};
 return s;}
static struct yudi_smmu_proofs proofs(void){struct yudi_smmu_proofs p;
 memset(&p,0,sizeof p);p.single_smmu_owner=p.clocks_power_on=
 p.s2cr_write_behaviour=p.other_streams_preserved=p.ufs_dma_quiesced=
 p.own_page_tables=p.fault_irq_routed=p.tlb_sync_known=true;return p;}
int main(void){struct yudi_smmu_snapshot s;struct yudi_smmu_proofs p=proofs();
 struct yudi_smmu_plan r;
 T("null",yudi_smmu_evaluate(0,&p).reasons==YUDI_R_ARGUMENT);
 s=base();r=yudi_smmu_evaluate(&s,&p);
 T("absent-new-group",r.decision==YUDI_SMMU_PLAN_NEW_GROUP&&r.group==1);
 T("fresh-cb-not-display",r.cb==1);
 T("plan-never-proven",!r.handover_proven);
 s=base();s.smr[5]=(struct yudi_smr_decoded){true,0xe0,0,YUDI_S2CR_TRANSLATE,7};
 r=yudi_smmu_evaluate(&s,&p);
 T("exact-reprogram",r.decision==YUDI_SMMU_PLAN_REPROGRAM&&r.group==5);
 T("inherited-cb-not-reused",r.cb!=7&&r.cb!=0);
 s=base();s.smr[5]=(struct yudi_smr_decoded){true,0xe0,0,YUDI_S2CR_BYPASS,0xff};
 r=yudi_smmu_evaluate(&s,&p);
 T("bypass-not-inherited",r.decision==YUDI_SMMU_PLAN_REPROGRAM&&r.cb==1);
 s=base();s.idr_read=false;T("idr-unread",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_IDR_UNREAD);
 s=base();s.idr_banks=64;T("idr-mismatch",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_IDR_MISMATCH);
 s=base();s.idr_groups=128;T("groups-mismatch",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_IDR_MISMATCH);
 s=base();s.stream_matching=false;T("not-stream-match",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_NOT_STREAM_MATCH);
 s=base();s.pgshift=16;T("64k-cbs-overflow-window",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_GEOMETRY);
 s=base();s.page_geometry_read=false;T("geometry-unread",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_GEOMETRY);
 s=base();s.smr[5]=(struct yudi_smr_decoded){true,0xe0,0,YUDI_S2CR_FAULT,0};
 s.smr[6]=(struct yudi_smr_decoded){true,0xe0,0,YUDI_S2CR_FAULT,0};
 T("ambiguous",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_AMBIGUOUS_SID);
 s=base();s.smr[5]=(struct yudi_smr_decoded){true,0xc0,0x3f,YUDI_S2CR_TRANSLATE,3};
 T("masked-overlap",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_MASKED_OVERLAP);
 s=base();for(int i=1;i<120;i++)s.smr[i]=(struct yudi_smr_decoded){true,0x1000+i,0,YUDI_S2CR_FAULT,0};
 T("no-free-group",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_NO_FREE_GROUP);
 s=base();for(int i=0;i<78;i++)s.cb_reserved[i]=true;
 T("no-free-cb",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_NO_FREE_CB);
 s=base();s.smr[9]=(struct yudi_smr_decoded){true,0x999,0,YUDI_S2CR_TRANSLATE,78};
 T("cbndx-oob",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_SNAPSHOT);
 s=base();s.smr[9]=(struct yudi_smr_decoded){true,0x999,0,YUDI_S2CR_UNKNOWN,0};
 T("unknown-kind",yudi_smmu_evaluate(&s,&p).reasons&YUDI_R_SNAPSHOT);
 /* each proof is load-bearing */
 {int ok=1;for(int i=0;i<8;i++){struct yudi_smmu_proofs q=proofs();bool *f[8]=
  {&q.single_smmu_owner,&q.clocks_power_on,&q.s2cr_write_behaviour,
   &q.other_streams_preserved,&q.ufs_dma_quiesced,&q.own_page_tables,
   &q.fault_irq_routed,&q.tlb_sync_known};*f[i]=false;s=base();
  ok&=yudi_smmu_evaluate(&s,&q).decision==YUDI_SMMU_REFUSE;}
  T("all-8-proofs-load-bearing",ok);}
 s=base();r=yudi_smmu_evaluate(&s,&p);
 struct yudi_smmu_readback b={true,true,true,true,true,true};
 T("synthetic-full-readback",yudi_smmu_handover_proven(&r,&b));
 {int ok=1;for(int i=0;i<6;i++){struct yudi_smmu_readback c=b;bool *f[6]=
  {&c.group_exact,&c.cb_ours,&c.others_unchanged,&c.tlb_sync_done,
   &c.dma_probe_ok,&c.no_fault};*f[i]=false;ok&=!yudi_smmu_handover_proven(&r,&c);}
  T("all-6-readback-load-bearing",ok);}
 {struct yudi_smmu_plan x={YUDI_SMMU_REFUSE,0,1,1,false};
  T("refused-never-proven",!yudi_smmu_handover_proven(&x,&b));}
 /* evidenced window arithmetic (arch GR0 SMR 0x800 / S2CR 0xc00) */
 T("smr-s2cr-in-gr0-page",0x800+120*4<=0xc00&&0xc00+120*4<=0x1000);
 T("tcu-outside-window",0x151ce000u>=0x15000000u+YUDI_SMMU_WINDOW_BYTES);
 T("sid-in-anoc1-range-stock",0xe0<0x400);
 printf("%d/%d passed\n",total-fails,total);return fails!=0;}
