#pragma once
#include <stdint.h>
/* yudi SE13 (QUPV3 wrapper1 S5) clock bring-up, offline isolated piece.
 * Register facts: public Linux gcc-sm8450.c (qcom,sm8475-gcc shares it;
 * SM8475 deltas do not touch QUPV3), clk-rcg2.c, clk-branch.c,
 * i2c-qcom-geni.c. Board facts: stock DTB (GCC 0x100000, SE13 0xa94000,
 * vendor clock IDs 0x72/0x88/0x89 = 114/136/137, exact mainline match).
 * No voltage is embedded. Missing evidenced L13C working voltage = hard stop
 * before any MMIO write. DO NOT BOOT. */
#define SE13_GCC_BASE        0x00100000u
#define SE13_BASE            0x000a94000u
#define SE13_RCG_CMD         0x28618u  /* wrap1_s5 cmd_rcgr */
#define SE13_RCG_CFG         (SE13_RCG_CMD + 0x4u)
#define SE13_RCG_DFSR        (SE13_RCG_CMD + 0x14u)
#define SE13_RCG_PERF(l)     (SE13_RCG_CMD + 0x1cu + 4u*(uint32_t)(l))
#define SE13_BRANCH_CBCR     0x28610u
#define SE13_M_AHB_CBCR      0x28004u
#define SE13_S_AHB_CBCR      0x28008u
#define SE13_VOTE_REG        0x62008u
#define SE13_VOTE_M_AHB      (1u<<20)
#define SE13_VOTE_S_AHB      (1u<<21)
#define SE13_VOTE_S5         (1u<<27)
/* GENI offsets */
#define SE13_GENI_SER_M_CLK_CFG 0x48u
#define SE13_GENI_IF_DISABLE_RO 0x64u
#define SE13_GENI_FW_REVISION_RO 0x68u
#define SE13_GENI_CLK_SEL    0x7cu
#define SE13_I2C_SCL_COUNTERS 0x278u
enum se13_err { SE13_OK=0, SE13_E_L13C=-20, SE13_E_RAILS=-21, SE13_E_ICC=-22,
  SE13_E_PIN=-23, SE13_E_HALT=-24, SE13_E_RCG=-25, SE13_E_DFS=-26,
  SE13_E_FW=-27, SE13_E_ARG=-28 };
typedef struct { void *ctx; uint32_t (*rd)(void*,uint32_t);
  void (*wr)(void*,uint32_t,uint32_t); void (*udelay)(void*,unsigned); } se13_io;
typedef struct {
  uint32_t l13c_working_uv; /* evidenced only; 0 = missing, hard stop */
  int rails_on_confirmed;   /* L12C+L13C actually on (also feeds DSI) */
  int qup_core_icc_confirmed; /* MASTER_QUP_CORE_1 interconnect/RPMh vote */
  int pinctrl_confirmed;    /* gpio48/49 qup13 pull-up already applied */
  uint32_t bus_hz;          /* 100000 or 400000 only; stock DTB gives none */
} se13_inputs;
typedef struct { int dfs; int dfs_level; uint32_t fw_revision; } se13_result;
int se13_clock_bringup(const se13_io *io, const se13_inputs *in, se13_result *out);
