#include "se13_icc2.h"
#include <string.h>
const se13_icc_desc se13_icc_paths[SE13_ICC_N] = {
  {"qup-core","qup-core","clk_virt","QUP1",                 0x29u,0x240u, 1u,4u},
  {"snoc-llcc","qup-config","system_noc","SN2|SN3,SN0,SH0",0x0eu,0x235u, 2u,12u},
  /* public_master_id 1 = MASTER_QUP_1 in aggre1's table; the dtsi's
   * aggre2 phandle with id 1 is qhm_qup0 and is NOT recorded here. */
  {"qup-ddr","qup-memory","aggre1_noc","SN2,SN0,SH0,MC0,ACV",0x0au,0x200u, 1u,1u},
};
int se13_icc_make_plan(const se13_icc_inputs *in, se13_icc_plan *out){
  if(!in||!out) return SE13_ICC_E_ARG;
  memset(out,0,sizeof *out);
  if(in->bus_hz!=100000u && in->bus_hz!=400000u) return SE13_ICC_E_ARG;
  for(int i=0;i<SE13_ICC_N;i++)
    if(in->evidence[i]<0||in->evidence[i]>SE13_ICC_RPMH_APPLIED) return SE13_ICC_E_ARG;
  if(in->config_master<0||in->config_master>SE13_ICC_CFG_A2) return SE13_ICC_E_ARG;
  if(!in->evidence[SE13_ICC_CORE])   return SE13_ICC_E_CORE;
  if(!in->evidence[SE13_ICC_CONFIG]) return SE13_ICC_E_CONFIG;
  if(!in->evidence[SE13_ICC_DDR])    return SE13_ICC_E_DDR;
  if(in->config_master==SE13_ICC_CFG_UNPROVEN) return SE13_ICC_E_CFG_MASTER;
  /* GENI I2C request semantics unchanged from v1 (1/1/bus-kHz kBps,
   * avg=peak). BCM vote values are NOT computed: unit/width/vcd/addr
   * live in the firmware CMD DB, unread for yudi; keepalive BCMs
   * (QUP1/SN0/SH0/MC0) floor at vote 1 in Linux, but that is Linux
   * voter behaviour, not a board fact. Request record only. */
  out->avg_kbps[SE13_ICC_CORE]=1u;
  out->avg_kbps[SE13_ICC_CONFIG]=1u;
  out->avg_kbps[SE13_ICC_DDR]=in->bus_hz/1000u;
  for(int i=0;i<SE13_ICC_N;i++) out->peak_kbps[i]=out->avg_kbps[i];
  out->config_sn_bcm = in->config_master==SE13_ICC_CFG_A1 ? "SN2" : "SN3";
  out->entries=SE13_ICC_N;
  return SE13_ICC_OK;
}
