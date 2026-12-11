#include "se13_a1_wiring.h"
#include <string.h>
/* Settled A1, mapped explicitly per enum (their numeric equality is a
 * coincidence and is not relied on). */
#define A1_ICC SE13_ICC_CFG_A1
#define A1_CDB CDB_CFG_A1
static const int a1_required[SE13_A1_BCM_N] =
  { CDB_QUP1, CDB_SN2, CDB_SN0, CDB_SH0, CDB_MC0, CDB_ACV };

int se13_a1_check_config_pair(int icc_cfg, int cdb_cfg){
  return (icc_cfg==A1_ICC && cdb_cfg==A1_CDB) ? SE13_A1_OK : SE13_A1_E_NOT_A1;
}
/* Drift gate: refuse if the (copied) icc path table stops matching the
 * evidence A1 was settled on, instead of wiring A1 onto other topology. */
static int check_table(void){
  const se13_icc_desc *c=&se13_icc_paths[SE13_ICC_CORE],
    *f=&se13_icc_paths[SE13_ICC_CONFIG], *d=&se13_icc_paths[SE13_ICC_DDR];
  if(c->stock_master_id!=0x29u) return SE13_A1_E_DRIFT;
  if(f->stock_master_id!=0x0eu || f->stock_slave_id!=0x235u ||
     strcmp(f->master_provider,"system_noc")) return SE13_A1_E_DRIFT;
  if(d->stock_master_id!=0x0au || strcmp(d->master_provider,"aggre1_noc"))
    return SE13_A1_E_DRIFT; /* aggre2/id1 is qhm_qup0, never this plan */
  return SE13_A1_OK;
}
int se13_a1_make_plan(const se13_a1_inputs *in, se13_a1_plan *out){
  if(!in||!out) return SE13_A1_E_ARG;
  memset(out,0,sizeof *out);
  int r=se13_a1_check_config_pair(A1_ICC,A1_CDB); if(r) return r;
  r=check_table(); if(r) return r;
  if(!in->cmddb_snapshot||!in->cmddb_len) return SE13_A1_E_SNAPSHOT;
  se13_cmddb_set s;
  r=se13_cmddb_collect(in->cmddb_snapshot,in->cmddb_len,&s); if(r) return r;
  r=se13_cmddb_ready(&s,A1_CDB); if(r) return r;
  se13_icc_inputs ii; memset(&ii,0,sizeof ii);
  for(int i=0;i<SE13_ICC_N;i++) ii.evidence[i]=in->icc_evidence[i];
  ii.config_master=A1_ICC; ii.bus_hz=in->bus_hz;
  se13_icc_plan p;
  r=se13_icc_make_plan(&ii,&p); if(r) return r;
  if(!p.config_sn_bcm||strcmp(p.config_sn_bcm,"SN2")) return SE13_A1_E_DRIFT;
  for(int i=0;i<SE13_A1_BCM_N;i++){ int k=a1_required[i];
    if(!s.e[k].present) return CDB_E_MISSING; /* ready() said so; re-check */
    out->bcm[i]=(se13_a1_bcm){ se13_cmddb_names[k], s.e[k].addr,
      s.e[k].unit, s.e[k].width, s.e[k].vcd };
  }
  out->n_bcm=SE13_A1_BCM_N;
  out->sn3_present_ignored=s.e[CDB_SN3].present; /* present != voted */
  for(int i=0;i<SE13_ICC_N;i++){
    out->avg_kbps[i]=p.avg_kbps[i]; out->peak_kbps[i]=p.peak_kbps[i]; }
  out->config_sn_bcm=p.config_sn_bcm;
  out->db_version=s.db_version; out->bcm_version=s.bcm_version;
  return SE13_A1_OK; /* requests + snapshot facts only; no vote value */
}
int se13_a1_clock_bringup(const se13_io *io, const se13_a1_inputs *in,
    const se13_a1_clock_gates *g, se13_a1_plan *plan, se13_result *out){
  if(!io||!g||!plan||!out) return SE13_A1_E_ARG;
  int r=se13_a1_make_plan(in,plan); if(r) return r; /* 0 MMIO so far */
  se13_inputs ci; memset(&ci,0,sizeof ci);
  ci.l13c_working_uv=g->l13c_working_uv;
  ci.rails_on_confirmed=g->rails_on_confirmed;
  ci.pinctrl_confirmed=g->pinctrl_confirmed;
  ci.bus_hz=in->bus_hz;
  /* Derived, never asserted: plan success already required non-NONE
   * core/config/ddr evidence, a real-shaped snapshot and ready(A1).
   * This does not claim a vote was sent by this code - it sends none;
   * evidence means firmware-existing or RPMh-applied elsewhere. */
  ci.qup_core_icc_confirmed=1;
  return se13_clock_bringup(io,&ci,out); /* its gates precede any write */
}
int se13_a1_keyboard_usable(int clock_rc, int rom_id_evidenced,
    int iohid_abi_evidenced){
  if(clock_rc) return clock_rc;
  if(!rom_id_evidenced) return SE13_A1_E_ROM;
  if(!iohid_abi_evidenced) return SE13_A1_E_ABI;
  return SE13_A1_OK;
}
