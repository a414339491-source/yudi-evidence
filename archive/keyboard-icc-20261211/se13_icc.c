#include "se13_icc.h"
#include <string.h>
const se13_icc_desc se13_icc_paths[SE13_ICC_N] = {
  {"qup-core","qup-core",    0x29u,0x240u, 1u,4u},
  {"snoc-llcc","qup-config", 0x0eu,0x235u, 2u,12u},
  {"qup-ddr","qup-memory",   0x0au,0x200u, 1u,1u},
};
int se13_icc_make_plan(const se13_icc_inputs *in, se13_icc_plan *out){
  if(!in||!out) return SE13_ICC_E_ARG;
  memset(out,0,sizeof *out); /* gated => zeroed plan, nothing to apply */
  if(in->bus_hz!=100000u && in->bus_hz!=400000u) return SE13_ICC_E_ARG;
  for(int i=0;i<SE13_ICC_N;i++)
    if(in->evidence[i]<0||in->evidence[i]>SE13_ICC_RPMH_APPLIED) return SE13_ICC_E_ARG;
  /* All three mandatory here: Linux treats DDR as optional only when the
   * DT path is absent (-ENODATA); stock and public DT both carry it.
   * FIFO polling does not drop the gate without device evidence. */
  if(!in->evidence[SE13_ICC_CORE])   return SE13_ICC_E_CORE;
  if(!in->evidence[SE13_ICC_CONFIG]) return SE13_ICC_E_CONFIG;
  if(!in->evidence[SE13_ICC_DDR])    return SE13_ICC_E_DDR;
  if(!in->ddr_noc_resolved)          return SE13_ICC_E_NOC;
  /* Public GENI I2C semantics (i2c-qcom-geni.c / qcom-geni-se.c):
   * core=config=GENI_DEFAULT_BW=Bps_to_icc(1000)=1 kBps (a keep-on vote,
   * NOT a CORE_2X_* rate vote); ddr=Bps_to_icc(clk_freq_out) with the bus
   * Hz passed as Bps, so 100/400 kBps; avg=peak on every path. What the
   * SM8450 BCM provider maps these to is unproven here (no provider table
   * read), so this plan is a request record, never a hardware claim. */
  out->avg_kbps[SE13_ICC_CORE]=1u;
  out->avg_kbps[SE13_ICC_CONFIG]=1u;
  out->avg_kbps[SE13_ICC_DDR]=in->bus_hz/1000u;
  for(int i=0;i<SE13_ICC_N;i++) out->peak_kbps[i]=out->avg_kbps[i];
  out->entries=SE13_ICC_N;
  return SE13_ICC_OK;
}
