#include "se13_icc2.h"
#include <stdio.h>
#include <string.h>
static int n,pass;
static void ck(const char*s,int c){n++;if(c)pass++;printf("%s %s\n",c?"PASS":"FAIL",s);}
static int zeroed(const se13_icc_plan*p){se13_icc_plan z;memset(&z,0,sizeof z);return !memcmp(p,&z,sizeof z);}
int main(void){
  se13_icc_inputs in; se13_icc_plan p;
  memset(&in,0,sizeof in); in.bus_hz=100000;
  ck("real-state-core-missing", se13_icc_make_plan(&in,&p)==SE13_ICC_E_CORE && zeroed(&p));
  in.evidence[0]=1;
  ck("config-missing", se13_icc_make_plan(&in,&p)==SE13_ICC_E_CONFIG && zeroed(&p));
  in.evidence[1]=1;
  ck("ddr-missing-fifo-no-waive", se13_icc_make_plan(&in,&p)==SE13_ICC_E_DDR && zeroed(&p));
  in.evidence[2]=2;
  ck("cfg-master-unproven-gates", se13_icc_make_plan(&in,&p)==SE13_ICC_E_CFG_MASTER && zeroed(&p));
  in.config_master=SE13_ICC_CFG_A1; /* mock-only evidence flags below */
  ck("plan-100k-a1-sn2", se13_icc_make_plan(&in,&p)==0 && p.entries==3 &&
     p.avg_kbps[0]==1 && p.avg_kbps[1]==1 && p.avg_kbps[2]==100 &&
     p.peak_kbps[2]==100 && !strcmp(p.config_sn_bcm,"SN2"));
  in.config_master=SE13_ICC_CFG_A2; in.bus_hz=400000;
  ck("plan-400k-a2-sn3", se13_icc_make_plan(&in,&p)==0 && p.avg_kbps[2]==400 &&
     !strcmp(p.config_sn_bcm,"SN3"));
  ck("ddr-provider-constant-aggre1", !strcmp(se13_icc_paths[2].master_provider,"aggre1_noc") &&
     se13_icc_paths[2].public_master_id==1 && se13_icc_paths[2].stock_master_id==0xa);
  ck("bcm-table", !strcmp(se13_icc_paths[0].bcms,"QUP1") &&
     !strcmp(se13_icc_paths[2].bcms,"SN2,SN0,SH0,MC0,ACV") &&
     strstr(se13_icc_paths[1].bcms,"SN2|SN3")!=NULL);
  ck("ids-not-mixed", se13_icc_paths[0].stock_master_id==0x29 && se13_icc_paths[0].public_slave_id==4 &&
     se13_icc_paths[1].stock_master_id==0xe && se13_icc_paths[1].public_master_id==2 &&
     se13_icc_paths[2].stock_slave_id==0x200 && se13_icc_paths[2].public_slave_id==1);
  in.bus_hz=123456;
  ck("bad-rate-zero", se13_icc_make_plan(&in,&p)==SE13_ICC_E_ARG && zeroed(&p));
  in.bus_hz=100000; in.config_master=9;
  ck("bad-cfg-master", se13_icc_make_plan(&in,&p)==SE13_ICC_E_ARG && zeroed(&p));
  in.config_master=1; in.evidence[0]=7;
  ck("bad-evidence", se13_icc_make_plan(&in,&p)==SE13_ICC_E_ARG && zeroed(&p));
  printf("%d/%d\n",pass,n);
  return pass==n?0:1;
}
