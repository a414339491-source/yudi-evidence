#include "gpll0_decode2.h"
#include <stdio.h>
#include <stddef.h>
static int n,f; static void ck(int c,const char*m){n++; if(!c){f++; printf("FAIL %s\n",m);}}
int main(void){
  struct yg_snapshot s={0}; struct yg_result r;
  ck(!yg_decode(NULL).valid,"null");
  /* synthetic nominal: TCXO 19.2M measured, L=31, alpha=0.25<<16, code1 */
  s.mode=YG_MODE_OUTCTRL|YG_MODE_LOCK_DET; s.opmode=1; s.vote=1;
  s.l_val=31|(0x44u<<16)|(0x44u<<24); s.alpha=16384; s.user_ctl=1u<<10;
  s.tcxo_hz=19200000; s.tcxo_measured=1; r=yg_decode(&s);
  ck(r.enabled&&r.lock_det&&r.vote_on,"enabled/lock/vote");
  ck(r.l==31,"L masked 15:0, cal bits excluded");
  ck(r.main_hz==600000000ull,"nominal MAIN 600M arithmetic only");
  ck(r.even_hz==300000000ull&&r.postdiv==2,"EVEN 300M code1");
  s.tcxo_measured=0; ck(yg_decode(&s).main_hz==0,"unmeasured TCXO no rate");
  s.tcxo_measured=1; s.alpha=0x10000; r=yg_decode(&s);
  ck(r.alpha_high_bits&&r.main_hz==0,"alpha high bits refused (mainline unmasked)");
  s.alpha=16384; s.user_ctl=3u<<10; r=yg_decode(&s);
  ck(r.postdiv==0&&r.even_hz==0&&r.main_hz==600000000ull,"unknown postdiv code");
  s.opmode=0; ck(!yg_decode(&s).enabled,"standby not enabled");
  s.opmode=1; s.mode=YG_MODE_LOCK_DET; ck(!yg_decode(&s).enabled,"no OUTCTRL");
  s.l_val=0x44440000u; ck(yg_decode(&s).main_hz==0,"L=0 no rate");
  ck(yb_next(0xdead0000u,1)==0xdead0001u,"BCR assert sets BIT0 only");
  ck(yb_next(0xdead0001u,0)==0xdead0000u,"BCR deassert clears BIT0 only");
  ck(YG_OFF_L_VAL==0x10&&YG_OFF_ALPHA_VAL==0x14&&YG_OFF_USER_CTL==0x18,"OLE offsets");
  printf("%d/%d passed\n",n-f,n); return f!=0;
}
