#include "usb_gates.h"
#include <stdio.h>
#include <string.h>
static int n,ok;
#define T(c) do{n++; if(c)ok++; else printf("FAIL %d %s\n",n,#c);}while(0)
int main(void){
 yu_input r=yu_real_input(); yu_plan p=yu_evaluate(&r);
 T(p.result==YU_REFUSED && p.missing==YU_M_ALL && p.steps==0 && p.writes==0);
 T(r.sid==0 && r.sid_mask==0);
 for(int i=0;i<12;i++){ /* each gate load-bearing */
   yu_input in={YU_M_ALL & ~(1u<<i),0,0}; yu_plan q=yu_evaluate(&in);
   T(q.result==YU_REFUSED && q.missing==(1u<<i) && q.steps==0 && q.writes==0); }
 yu_input full={YU_M_ALL,0,0}; p=yu_evaluate(&full);
 T(p.result==YU_PLAN_ONLY_NOT_EXECUTABLE && p.writes==0 && p.steps==6);
 yu_input sheng={YU_M_ALL,0x40,0}; T(yu_evaluate(&sheng).result==YU_REFUSED);
 yu_input mask={YU_M_ALL,0,0x400}; T(yu_evaluate(&mask).result==YU_REFUSED);
 yu_input extra={YU_M_ALL|0x1000u,0,0}; T(yu_evaluate(&extra).result==YU_BAD_ARG);
 T(yu_evaluate(NULL).result==YU_BAD_ARG);
 for(int i=0;i<4;i++) T(yu_rail_sane(&yu_rails[i]));
 T(!strcmp(yu_rails[0].resource,"ldob5") && yu_rails[0].init_uv==880000);
 T(yu_rails[2].min_uv==yu_rails[2].max_uv); /* smpb10 fixed */
 yu_rail bad={"x","y",100,200,300}; T(!yu_rail_sane(&bad));
 T(yu_repeater_seq_host[0]==0x30 && yu_repeater_seq_device[0]==0x40);
 T(memcmp(yu_repeater_seq_host,yu_repeater_seq_device,sizeof yu_repeater_seq_host)!=0);
 T(!strcmp(yu_bcm_names[5],"CN0"));
 printf("%d/%d PASS\n",ok,n); return ok==n?0:1;
}
