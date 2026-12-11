#pragma once
#include <stdint.h>
/* yudi SE13 (QUPV3 wrapper1 S5, i2c@a94000) interconnect model, offline only.
 * Pure logic: no MMIO, no RPMh, no BCM/TCS write path exists in this piece.
 * It only (a) tabulates the stock (F) and public mainline (P) paths,
 * (b) computes the Linux GENI I2C vote request, (c) hard-gates on externally
 * evidenced votes. Missing evidence => error and a zeroed plan (0 writes
 * downstream, unchanged from se13_clock). DO NOT BOOT.
 *
 * F (stock Cape DTB, wrapper /soc/qcom,qupv3_1_geni_se@ac0000, 1 cell,
 *    SE node itself has no interconnects):
 *   qup-core : clk_virt(waipio) 0x29 -> clk_virt 0x240
 *   snoc-llcc: system_noc@1680000 0xe -> gem_noc@19100000 0x235
 *   qup-ddr  : aggre1_noc@16e0000 0xa -> mc_virt 0x200
 * P (public sm8450.dtsi i2c13, 2 cells, tag 0; qcom,sm8450.h IDs):
 *   qup-core   : clk_virt MASTER_QUP_CORE_1=1 -> SLAVE_QUP_CORE_1=4
 *   qup-config : system_noc MASTER_A2NOC_SNOC=2 -> gem_noc SLAVE_LLCC=12
 *   qup-memory : aggre2_noc MASTER_QUP_1=1 -> mc_virt SLAVE_EBI1=1
 *   NOTE: P puts the DDR master on aggre2, F on aggre1, and in the P
 *   binding id 1 on aggre2 is MASTER_QUP_0's group. Unresolved; gated.
 * IDs are per-provider in P and vendor-global-looking in F: never mix. */
enum se13_icc_path { SE13_ICC_CORE=0, SE13_ICC_CONFIG=1, SE13_ICC_DDR=2, SE13_ICC_N=3 };
enum se13_icc_evidence { SE13_ICC_NONE=0,        /* current real state */
  SE13_ICC_FIRMWARE_EXISTING=1, /* ABL vote read back / evidenced on device */
  SE13_ICC_RPMH_APPLIED=2 };    /* a future, separately approved RPMh voter */
enum se13_icc_err { SE13_ICC_OK=0, SE13_ICC_E_ARG=-30, SE13_ICC_E_CORE=-31,
  SE13_ICC_E_CONFIG=-32, SE13_ICC_E_DDR=-33, SE13_ICC_E_NOC=-34 };
typedef struct { const char *stock_name,*public_name;
  uint32_t stock_master_id,stock_slave_id,public_master_id,public_slave_id;
} se13_icc_desc;
extern const se13_icc_desc se13_icc_paths[SE13_ICC_N];
typedef struct {
  int evidence[SE13_ICC_N]; /* enum se13_icc_evidence, per path */
  int ddr_noc_resolved;     /* aggre1(F) vs aggre2(P) settled with evidence */
  uint32_t bus_hz;          /* evidenced 100000/400000 only; stock DTB: none */
} se13_icc_inputs;
typedef struct { uint32_t avg_kbps[SE13_ICC_N], peak_kbps[SE13_ICC_N];
  int entries; /* 0 whenever gated */ } se13_icc_plan;
int se13_icc_make_plan(const se13_icc_inputs *in, se13_icc_plan *out);
