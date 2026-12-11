#include "usb_consumer.h"
#include "gpll0_decode.h"
#include <stdio.h>
#include <string.h>
static int pass, total, writes;
static void w32(void *c, uint32_t a, uint32_t v){(void)c;(void)a;(void)v;writes++;}
#define CHECK(name,cond) do{total++; if(cond){pass++; printf("ok %s\n",name);} \
  else printf("FAIL %s\n",name);}while(0)
int main(void){
  uc_ops_t ops={w32,NULL}; uc_plan_item_t p[UC_STEP_COUNT]; size_t n; uint32_t miss;
  int all_refused=1;
  for(int i=0;i<15;i++){ writes=0; n=99;
    if(usb_consumer_plan(UC_EV_ALL & ~(1u<<i),&ops,p,UC_STEP_COUNT,&n,&miss)
         !=UC_REFUSED_MISSING_EVIDENCE || n!=0 || writes!=0 || miss!=(1u<<i))
      all_refused=0; }
  CHECK("each-of-15-gates-missing-refuses-0-steps-0-writes",all_refused);
  writes=0;
  CHECK("no-evidence-refused",usb_consumer_plan(0,&ops,p,UC_STEP_COUNT,&n,&miss)
        ==UC_REFUSED_MISSING_EVIDENCE && miss==UC_EV_ALL && writes==0);
  CHECK("bad-arg",usb_consumer_plan(UC_EV_ALL,&ops,NULL,0,&n,&miss)==UC_REFUSED_BAD_ARG);
  writes=0;
  uc_result_t r=usb_consumer_plan(UC_EV_ALL,&ops,p,UC_STEP_COUNT,&n,&miss);
  CHECK("synthetic-complete-plan-only",r==UC_PLAN_ONLY_NOT_EXECUTABLE && n==UC_STEP_COUNT && writes==0);
  int order=1; for(size_t i=0;i<n;i++) if(p[i].step!=(uc_step_t)i) order=0;
  CHECK("plan-order",order);
  CHECK("resets-and-phy-init-spec-only",p[UC_STEP_CORE_RESET_PULSE].spec_only &&
        p[UC_STEP_PHY_RESET_PULSE].spec_only && p[UC_STEP_PHY_INIT].spec_only &&
        p[UC_STEP_POWER_DOMAIN].spec_only);

  /* Synthetic descriptor ONLY to exercise arithmetic; not a hardware claim. */
  gpll0_fields_t syn={1,0xFFu,0,16,1,1,1u<<5};
  gpll0_raw_t raw={1u, 1u<<10, 31u, 16384u, 1u<<5, 19200000ull};
  gpll0_decoded_t d;
  CHECK("default-descriptor-unknown-L-lock-rate",
        gpll0_decode(&raw,NULL,&d)==0 && d.enabled && d.postdiv==2 &&
        !d.l_known && !d.lock_known && !d.rate_known);
  gpll0_fields_t unv={0,0xFFu,0,16,1,1,1u<<5};
  CHECK("unverified-descriptor-same",gpll0_decode(&raw,&unv,&d)==0 && !d.rate_known);
  CHECK("synthetic-nominal-600-300",gpll0_decode(&raw,&syn,&d)==0 && d.l==31 &&
        d.main_hz==600000000ull && d.even_hz==300000000ull &&
        d.main_is_nominal && d.even_is_nominal && d.lock_known && d.locked);
  raw.l_word=30; raw.alpha_word=0;
  CHECK("synthetic-non-nominal",gpll0_decode(&raw,&syn,&d)==0 &&
        d.main_hz==576000000ull && !d.main_is_nominal && d.even_hz==288000000ull);
  raw.enable_word=0; raw.status_word=0;
  CHECK("disabled-unlocked-decoded-not-assumed",gpll0_decode(&raw,&syn,&d)==0 &&
        !d.enabled && d.lock_known && !d.locked);
  raw.postdiv_word=3u<<10;
  CHECK("unknown-postdiv-code-no-even",gpll0_decode(&raw,&syn,&d)==0 &&
        d.postdiv_code==3 && d.postdiv==0 && d.even_hz==0);
  raw.tcxo_hz=0;
  CHECK("no-measured-tcxo-no-rate",gpll0_decode(&raw,&syn,&d)==0 && !d.rate_known);
  syn.alpha_unsigned_verified=0; raw.tcxo_hz=19200000ull;
  CHECK("alpha-sign-unverified-no-rate",gpll0_decode(&raw,&syn,&d)==0 && !d.rate_known && d.l_known);
  CHECK("pll-bad-arg",gpll0_decode(NULL,&syn,&d)==-1);
  printf("%d/%d\n",pass,total);
  return pass==total?0:1;
}
