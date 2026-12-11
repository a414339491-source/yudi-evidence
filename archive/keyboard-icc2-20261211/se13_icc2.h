#pragma once
#include <stdint.h>
/* yudi SE13 interconnect model v2, offline only (supersedes keyboard-icc
 * se13_icc gate logic; that piece stays as history). No MMIO/RPMh/BCM/TCS
 * write path. DO NOT BOOT.
 *
 * Provider table now read: torvalds/linux v6.12
 * (adc218676eef25575469234709c2d87185ca223a) drivers/interconnect/qcom/
 * sm8450.c + qcom,sm8450.h + icc-rpmh.c/bcm-voter.c (ref/ in this dir).
 * DDR NoC SETTLED = aggre1: stock Cape DTB aggre1@16e0000 (F) and the
 * provider table agree - aggre1_noc_nodes[MASTER_QUP_1=1]=qhm_qup1
 * (link SLAVE_A1NOC_SNOC), aggre2_noc_nodes[1]=qhm_qup0. The public
 * sm8450.dtsi "<&aggre2_noc MASTER_QUP_1 ...>" (14 QUP1 SEs, i2c13 incl.)
 * therefore resolves, via onecell index into aggre2's table, to QUP0's
 * node - a DTS error as written, not a topology alternative. So v2 takes
 * no ddr_noc input at all: the provider is a constant, nothing to get
 * wrong. Caveat: table is SM8450; yudi is Cape/SM8475 (no sm8475.dtsi in
 * v6.12), stock F corroborates aggre1 + NoC bases, BCM names stay P-only.
 *
 * BCM resources (P, sm8450.c; addr/aux unit/width/vcd come from firmware
 * CMD DB by name - cmd_db_read_addr - NOT in source, unproven for yudi):
 *  core  : QUP1 (keepalive, vote_scale=1, node qup1_core_slave)
 *  ddr   : SN2 (qnm_aggre1_noc) -> SN0 (keepalive, qns_gemnoc_sf)
 *          -> SH0 (keepalive, qns_llcc) -> MC0 (keepalive, ebi)
 *          + ACV (enable_mask 0x8, ebi); aggre1 provider BCM list empty
 *  config: as written in P, MASTER_A2NOC_SNOC => SN3 -> SN0 -> SH0.
 *          UNPROVEN: every QUP SE in P uses A2NOC uniformly, QUP1's own
 *          master sits on A1 (SN2), and stock system_noc id 0xe has no
 *          symbol table on hand (qcom,waipio.h not obtained). The A2
 *          path exists in the provider, so the table cannot settle it.
 *          => explicit hard gate config_master, evidenced A1 or A2. */
enum se13_icc_path { SE13_ICC_CORE=0, SE13_ICC_CONFIG=1, SE13_ICC_DDR=2, SE13_ICC_N=3 };
enum se13_icc_evidence { SE13_ICC_NONE=0, SE13_ICC_FIRMWARE_EXISTING=1, SE13_ICC_RPMH_APPLIED=2 };
enum se13_icc_cfg_master { SE13_ICC_CFG_UNPROVEN=0, /* current real state */
  SE13_ICC_CFG_A1=1, SE13_ICC_CFG_A2=2 };            /* only with evidence */
enum se13_icc_err { SE13_ICC_OK=0, SE13_ICC_E_ARG=-30, SE13_ICC_E_CORE=-31,
  SE13_ICC_E_CONFIG=-32, SE13_ICC_E_DDR=-33, SE13_ICC_E_CFG_MASTER=-35 };
typedef struct { const char *stock_name,*public_name,*master_provider,*bcms;
  uint32_t stock_master_id,stock_slave_id,public_master_id,public_slave_id;
} se13_icc_desc;
extern const se13_icc_desc se13_icc_paths[SE13_ICC_N];
typedef struct {
  int evidence[SE13_ICC_N];
  int config_master;  /* enum se13_icc_cfg_master */
  uint32_t bus_hz;    /* evidenced 100000/400000 only */
} se13_icc_inputs;
typedef struct { uint32_t avg_kbps[SE13_ICC_N], peak_kbps[SE13_ICC_N];
  const char *config_sn_bcm; /* "SN2" (A1) / "SN3" (A2), NULL when gated */
  int entries; } se13_icc_plan;
int se13_icc_make_plan(const se13_icc_inputs *in, se13_icc_plan *out);
