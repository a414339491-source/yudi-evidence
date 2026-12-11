#include "se13_icc.h"
#include <stdio.h>
#include <string.h>
static int n,pass;
static void ck(const char*s,int c){n++;if(c)pass++;printf("%s %s\n",c?"PASS":"FAIL",s);}
static int zeroed(const se13_icc_plan*p){se13_icc_plan z;memset(&z,0,sizeof z);return !memcmp(p,&z,sizeof z);}
int main(void){
  se13_icc_inputs in; se13_icc_plan p;
  /* 1: current real state - no ICC evidence at all */
  memset(&in,0,sizeof in); in.bus_hz=100000;
  ck("icc-missing-core-zero-plan", se13_icc_make_plan(&in,&p)==SE13_ICC_E_CORE && zeroed(&p));
  /* 2: core only is not enough */
  in.evidence[SE13_ICC_CORE]=SE13_ICC_FIRMWARE_EXISTING;
  ck("config-missing-zero-plan", se13_icc_make_plan(&in,&p)==SE13_ICC_E_CONFIG && zeroed(&p));
  /* 3: DDR missing (FIFO does not waive it) */
  in.evidence[SE13_ICC_CONFIG]=SE13_ICC_FIRMWARE_EXISTING;
  ck("ddr-missing-zero-plan", se13_icc_make_plan(&in,&p)==SE13_ICC_E_DDR && zeroed(&p));
  /* 4: all evidenced but aggre1/aggre2 unresolved */
  in.evidence[SE13_ICC_DDR]=SE13_ICC_RPMH_APPLIED;
  ck("noc-unresolved-zero-plan", se13_icc_make_plan(&in,&p)==SE13_ICC_E_NOC && zeroed(&p));
  /* 5: full mock evidence, 100k: 1/1/100 kBps avg=peak (mock-only flags) */
  in.ddr_noc_resolved=1;
  ck("plan-100k", se13_icc_make_plan(&in,&p)==0 && p.entries==3 &&
     p.avg_kbps[0]==1 && p.avg_kbps[1]==1 && p.avg_kbps[2]==100 &&
     p.peak_kbps[0]==1 && p.peak_kbps[1]==1 && p.peak_kbps[2]==100);
  /* 6: 400k scales only DDR */
  in.bus_hz=400000;
  ck("plan-400k", se13_icc_make_plan(&in,&p)==0 && p.avg_kbps[2]==400 && p.avg_kbps[0]==1);
  /* 7: unevidenced bus rate refused, plan zeroed even after a good plan */
  in.bus_hz=123456;
  ck("bad-rate-zero-plan", se13_icc_make_plan(&in,&p)==SE13_ICC_E_ARG && zeroed(&p));
  /* 8: table pins F/P IDs, namespaces not mixed */
  ck("path-table", se13_icc_paths[0].stock_master_id==0x29 && se13_icc_paths[0].stock_slave_id==0x240 &&
     se13_icc_paths[0].public_master_id==1 && se13_icc_paths[0].public_slave_id==4 &&
     se13_icc_paths[1].stock_slave_id==0x235 && se13_icc_paths[1].public_slave_id==12 &&
     se13_icc_paths[2].stock_master_id==0xa && se13_icc_paths[2].stock_slave_id==0x200 &&
     !strcmp(se13_icc_paths[2].stock_name,"qup-ddr"));
  /* 9: bogus evidence value refused */
  in.bus_hz=100000; in.evidence[0]=7;
  ck("bad-evidence", se13_icc_make_plan(&in,&p)==SE13_ICC_E_ARG && zeroed(&p));
  printf("%d/%d\n",pass,n);
  return pass==n?0:1;
}
