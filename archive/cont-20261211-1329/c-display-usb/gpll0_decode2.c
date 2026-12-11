#include "gpll0_decode2.h"
#include <stddef.h>
struct yg_result yg_decode(const struct yg_snapshot *s){
  struct yg_result r={0};
  if(!s) return r;
  r.valid=1;
  r.enabled=((s->opmode & YG_OPMODE_RUN)!=0)&&((s->mode & YG_MODE_OUTCTRL)!=0);
  r.lock_det=(s->mode & YG_MODE_LOCK_DET)!=0;
  r.vote_on=(s->vote & 1u)!=0;
  r.l=s->l_val & YG_L_MASK;
  r.alpha=s->alpha;
  r.alpha_high_bits=(s->alpha>>YG_ALPHA_WIDTH)!=0;
  r.postdiv_code=(s->user_ctl>>10)&0xfu;      /* shift 10, width 4 */
  r.postdiv=(r.postdiv_code==1u)?2u:0u;      /* table {1->2}; mainline
                                                 defaults unknown to 1,
                                                 we refuse to claim it */
  /* Mainline recalc: prate*l + ((prate*frac)>>16), frac UNMASKED.
   * Conservative: no rate unless TCXO measured and alpha fits 16 bits. */
  if(s->tcxo_measured && s->tcxo_hz && !r.alpha_high_bits && r.l){
    r.main_hz=s->tcxo_hz*r.l + ((s->tcxo_hz*r.alpha)>>YG_ALPHA_WIDTH);
    if(r.postdiv) r.even_hz=r.main_hz/r.postdiv;
  }
  return r;
}
