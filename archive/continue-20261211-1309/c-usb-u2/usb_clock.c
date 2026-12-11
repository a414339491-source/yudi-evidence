#include "usb_clock.h"
/* Register semantics used (facts, public mainline qcom clk model):
 * GDSCR: bit31 power-on status, bit2 SW override, bit1 HW control,
 *   bit0 SW collapse; wait fields [23:20]/[19:16]/[15:12] are preserved here.
 * RCG2: CFG hid[4:0] (rate = parent*2/(hid+1)), src[10:8], mode[13:12],
 *   bit20 HW clock control; CMD bit0 update (self-clearing), bit31 root off.
 *   Neither USB RCG is in the sm8450 DFS list (QUPV3 only), so no DFS path.
 * Branch2 CBCR: bit0 enable, bit31 clock-off, FSM[30:28] (2 = on);
 *   cfg_noc/aggre also have HWCG bit1. Enable is the CBCR itself: these
 *   branches have no separate vote register (unlike SE13); "voted" in the
 *   mainline table only changes disable-side halt handling. */
static uint32_t rd(const usb_clock_io*i,uint32_t o){return i->rd(i->ctx,USB_GCC_BASE+o);}
static void wr(const usb_clock_io*i,uint32_t o,uint32_t v){i->wr(i->ctx,USB_GCC_BASE+o,v);}

static int rcg_set(const usb_clock_io*i,uint32_t cmd,uint32_t src,uint32_t hid){
  uint32_t cfg=rd(i,cmd+4u);
  cfg &= ~((7u<<8)|31u|(3u<<12)|(1u<<20));   /* keep unrelated CFG bits */
  cfg |= (src<<8)|hid|(1u<<20);              /* mode 0: table rows have m=n=0 */
  wr(i,cmd+4u,cfg);
  wr(i,cmd,rd(i,cmd)|1u);
  for(int n=0;n<500;n++){ if(!(rd(i,cmd)&1u)) return 0; i->udelay(i->ctx,1); }
  return USB_CLK_E_RCG_TIMEOUT;
}
static int branch_on(const usb_clock_io*i,uint32_t cbcr,int hwcg){
  wr(i,cbcr,rd(i,cbcr)|1u);
  if(hwcg && (rd(i,cbcr)&2u)) return 0;      /* HW-gated: halt bit not meaningful */
  for(int n=0;n<200;n++){ uint32_t v=rd(i,cbcr);
    if(!(v&(1u<<31)) || ((v>>28)&7u)==2u) return 0;
    i->udelay(i->ctx,1); }
  return USB_CLK_E_HALT;
}
int usb_clock_bringup(const usb_clock_io *io,const usb_clock_inputs *in,
                      usb_clock_result *out){
  if(!io||!io->rd||!io->wr||!io->udelay||!in||!out) return USB_CLK_E_ARG;
  out->gdsc_before=0; out->mock_postdiv_raw=0; out->gdsc_was_on=0;
  /* Hard gates before ANY MMIO access. All are missing today, so the real
   * call path can only refuse. No defaults, no nominal-value substitution. */
  if(!in->rails_rpmh_confirmed) return USB_CLK_E_RAILS;
  if(!in->cxo_vote_confirmed) return USB_CLK_E_CXO;
  if(!in->gpll0_enabled || !in->gpll0_main_hz || !in->gpll0_even_hz || !in->tcxo_hz)
    return USB_CLK_E_GPLL0;
  if(!in->phy_ref_hz) return USB_CLK_E_FSEL;
  if(!in->repeater_ready) return USB_CLK_E_REPEATER;
  /* Only the three stock core rows, and only if the measured parent makes
   * the published divider exact. A different GPLL0 refuses; this piece
   * never invents a divider. src: BI_TCXO 0, GPLL0_MAIN 1, GPLL0_EVEN 6. */
  uint32_t src,hid;
  if(in->tcxo_hz!=19200000u) return USB_CLK_E_RATE;
  if(in->master_hz==200000000u){ if(in->gpll0_main_hz!=600000000u) return USB_CLK_E_RATE; src=1; hid=5; }
  else if(in->master_hz==133333333u){ if(in->gpll0_main_hz!=600000000u) return USB_CLK_E_RATE; src=1; hid=8; }
  else if(in->master_hz==66666667u){ if(in->gpll0_even_hz!=300000000u) return USB_CLK_E_RATE; src=6; hid=8; }
  else return USB_CLK_E_RATE;                /* 240M row: stock DT does not use it */
  /* Refuse to reprogram under a live/unknown consumer (ABL state unmeasured). */
  static const uint32_t br[]={USB_CLKREF_EN,USB_CBCR_SLEEP,USB_CBCR_MOCK_UTMI,
                              USB_CBCR_CFG_NOC,USB_CBCR_AGGRE,USB_CBCR_MASTER};
  for(unsigned k=0;k<sizeof br/sizeof *br;k++) if(rd(io,br[k])&1u) return USB_CLK_E_BUSY;
  uint32_t g=rd(io,USB_GDSC); out->gdsc_before=g;
  if(g&6u) return USB_CLK_E_GDSC_MODE;       /* HW control / SW override: don't clear blind */
  if((g&(1u<<31)) && (g&1u)) return USB_CLK_E_GDSC_MODE; /* on yet collapsed: unknown */
  out->gdsc_was_on=!!(g&(1u<<31));
  if(!out->gdsc_was_on){
    wr(io,USB_GDSC,g&~1u);                   /* drop SW collapse, keep wait fields */
    int on=0;
    for(int n=0;n<2000;n++){ if(rd(io,USB_GDSC)&(1u<<31)){on=1;break;} io->udelay(io->ctx,1); }
    if(!on) return USB_CLK_E_GDSC_TIMEOUT;   /* no clock writes after this */
    io->udelay(io->ctx,1);
  }
  int r=rcg_set(io,USB_RCG_MASTER_CMD,src,hid); if(r) return r;
  r=rcg_set(io,USB_RCG_MOCK_CMD,0,1); if(r) return r;  /* 19.2M = TCXO/1, pre-postdiv */
  out->mock_postdiv_raw=rd(io,USB_MOCK_POSTDIV)&15u;   /* raw; decode unproven */
  /* Proposed order only (consumer order unproven): ref, sleep, mock,
   * fabric, master last. BCR/PHY/DWC3 sequencing belongs to the consumer. */
  if((r=branch_on(io,USB_CLKREF_EN,0))) return r;
  if((r=branch_on(io,USB_CBCR_SLEEP,0))) return r;
  if((r=branch_on(io,USB_CBCR_MOCK_UTMI,0))) return r;
  if((r=branch_on(io,USB_CBCR_CFG_NOC,1))) return r;
  if((r=branch_on(io,USB_CBCR_AGGRE,1))) return r;
  return branch_on(io,USB_CBCR_MASTER,0);
}
