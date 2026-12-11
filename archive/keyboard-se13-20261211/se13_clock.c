#include "se13_clock.h"
static uint32_t grd(const se13_io*i,uint32_t o){return i->rd(i->ctx,SE13_GCC_BASE+o);}
static void gwr(const se13_io*i,uint32_t o,uint32_t v){i->wr(i->ctx,SE13_GCC_BASE+o,v);}
static int branch_on(const se13_io*i,uint32_t cbcr,uint32_t vote,int hwcg){
  gwr(i,SE13_VOTE_REG,grd(i,SE13_VOTE_REG)|vote);
  for(int n=0;n<200;n++){ uint32_t v=grd(i,cbcr);
    if(hwcg && (v&2u)) return 0; /* clk-branch: skip halt in HWCG mode */
    if(!(v&(1u<<31)) || ((v>>28)&7u)==2u) return 0; /* CLK_OFF clear or FSM ON(2) */
    i->udelay(i->ctx,1); }
  return SE13_E_HALT;
}
int se13_clock_bringup(const se13_io *io, const se13_inputs *in, se13_result *out){
  if(!io||!io->rd||!io->wr||!io->udelay||!in||!out) return SE13_E_ARG;
  out->dfs=0; out->dfs_level=-1; out->fw_revision=0;
  if(in->bus_hz!=100000u && in->bus_hz!=400000u) return SE13_E_ARG;
  /* Hard gates first: zero MMIO writes (and no SE access) if any is missing. */
  if(!in->l13c_working_uv) return SE13_E_L13C;
  if(in->l13c_working_uv<2700000u||in->l13c_working_uv>3544000u) return SE13_E_L13C;
  if(!in->rails_on_confirmed) return SE13_E_RAILS;
  if(!in->qup_core_icc_confirmed) return SE13_E_ICC;
  if(!in->pinctrl_confirmed) return SE13_E_PIN;
  int r=branch_on(io,SE13_M_AHB_CBCR,SE13_VOTE_M_AHB,1); if(r) return r;
  r=branch_on(io,SE13_S_AHB_CBCR,SE13_VOTE_S_AHB,1); if(r) return r;
  uint32_t dfsr=grd(io,SE13_RCG_DFSR);
  if(dfsr&1u){ /* DFS on: never reprogram RCG; find evidenced 19.2MHz TCXO level */
    out->dfs=1;
    for(int l=0;l<8;l++){ uint32_t c=grd(io,SE13_RCG_PERF(l));
      uint32_t hid=c&31u, src=(c>>8)&7u, mode=(c>>12)&3u;
      if(src==0 && mode==0 && (hid==1u)) { out->dfs_level=l; break; } }
    if(out->dfs_level<0) return SE13_E_DFS;
  } else {
    /* 19.2 MHz = F(19200000,P_BI_TCXO,1,0,0): src cfg 0, hid reg 2*1-1=1,
     * mode 0, hw_clk_ctrl BIT(20). Preserve unrelated CFG bits like clk-rcg2. */
    uint32_t cfg=grd(io,SE13_RCG_CFG);
    cfg &= ~((7u<<8)|31u|(3u<<12)|(1u<<20));
    cfg |= 1u | (1u<<20);
    gwr(io,SE13_RCG_CFG,cfg);
    gwr(io,SE13_RCG_CMD,grd(io,SE13_RCG_CMD)|1u); /* CMD_UPDATE */
    int ok=0; for(int n=0;n<500;n++){ if(!(grd(io,SE13_RCG_CMD)&1u)){ok=1;break;} io->udelay(io->ctx,1); }
    if(!ok) return SE13_E_RCG;
  }
  r=branch_on(io,SE13_BRANCH_CBCR,SE13_VOTE_S5,0); if(r) return r;
  /* SE firmware must already be I2C (proto 3); this piece loads no firmware. */
  uint32_t fw=io->rd(io->ctx,SE13_BASE+SE13_GENI_FW_REVISION_RO); out->fw_revision=fw;
  if(((fw>>8)&0xffu)!=3u) return SE13_E_FW;
  if(io->rd(io->ctx,SE13_BASE+SE13_GENI_IF_DISABLE_RO)&1u) return SE13_E_FW;
  if(out->dfs) io->wr(io->ctx,SE13_BASE+SE13_GENI_CLK_SEL,(uint32_t)out->dfs_level);
  /* Public 19.2MHz GENI I2C table: 100k {div7,hi10,lo12,cyc26},
   * 400k {div2,hi5,lo11,cyc22}. Bus rate is caller's evidenced choice. */
  uint32_t div,hi,lo,cyc;
  if(in->bus_hz==100000u){div=7;hi=10;lo=12;cyc=26;}else{div=2;hi=5;lo=11;cyc=22;}
  io->wr(io->ctx,SE13_BASE+SE13_GENI_SER_M_CLK_CFG,(div<<4)|1u);
  io->wr(io->ctx,SE13_BASE+SE13_I2C_SCL_COUNTERS,(hi<<20)|(lo<<10)|cyc);
  return SE13_OK;
}
