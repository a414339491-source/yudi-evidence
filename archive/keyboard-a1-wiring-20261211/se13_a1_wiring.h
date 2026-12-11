#pragma once
#include <stdint.h>
#include <stddef.h>
#include "copies/se13_icc2.h"
#include "copies/se13_cmddb.h"
#include "copies/se13_clock.h"
/* yudi SE13 keyboard A1 config wiring, offline glue only. DO NOT BOOT.
 * Keyboard 0/1, flashable 0/1. No Pad, no RPMh/TCS/BCM write path, no I2C
 * transfer, no Nanosic ROM command, no firmware load, no voltage value.
 *
 * What this closes (one gate only): config master A1/A2.
 * Evidence: keyboard-a1a2-20261211/report.txt (17/17) - MiCode
 * kernel_devicetree yudi-t-oss commit
 * 150762e24d861fd07d5489f7be0bc35d5c24d455, waipio-qupv3.dtsi:
 * qupv3_1 @ac0000 snoc-llcc = MASTER_A1NOC_SNOC, qup-ddr aggre1_noc
 * MASTER_QUP_1, iommu 0x43; _0/_2 are A2+aggre2. Cross-checked against
 * stock V14.0.3.0.TMHCNXM vendor_boot DTBs (cape-v2/cape/capep: _1
 * master id 0xe alone vs _0/_2 0xf, slave 0x235, aggre1@16e0000 id 0xa,
 * iommu 0x43) and yudi overlay (zero interconnects override).
 * Boundary kept, not hidden: qcom,waipio.h #define text was never
 * obtained, so 0xe=A1 rests on official-symbol + stock-DTB pattern
 * alignment, not a header read; official 2023-08 source is not proven
 * to be the V14 build. Upstream sm8450.dtsi A2 spelling is void for yudi
 * and is not copied here.
 *
 * Therefore A1 is a CONSTANT in this piece, not a caller input: there is
 * no config_master field to fill wrong. A2/UNPROVEN survive only in
 * se13_a1_check_config_pair() as refusal tests. Required BCM set is the
 * A1 six QUP1/SN2/SN0/SH0/MC0/ACV; SN3 is never required and, if a
 * snapshot contains it, never enters the plan. BCM name SN2=
 * qnm_aggre1_noc is still P-only (upstream sm8450.c); the Cape CMD DB
 * has never been read, so presence/addr/aux must come from a real
 * snapshot or the plan refuses. No vote value is computed.
 *
 * Gates deliberately NOT opened by A1 (current real state refuses):
 * real CMD DB snapshot, ABL existing votes / RPMh applied evidence per
 * path, RPMh channel, L13C working voltage, rails, pinctrl, bus rate,
 * SE firmware/DFS state, real Nanosic ROM id/frames, IOHIDDevice ABI.
 * Callers cannot assert qup_core_icc_confirmed: this glue derives it
 * only after snapshot+ready(A1)+icc plan all pass, so the clock piece
 * cannot be reached by setting a flag. Even then the clock hard gates
 * run before any MMIO write (missing voltage etc. = 0 writes).
 *
 * Underlying error codes pass through unchanged (clock -2x, icc -3x,
 * cmddb -4x); this piece adds -5x only. */
enum se13_a1_err { SE13_A1_OK=0, SE13_A1_E_ARG=-50,
  SE13_A1_E_SNAPSHOT=-51,  /* no real CMD DB snapshot: current state */
  SE13_A1_E_NOT_A1=-52,    /* A2/UNPROVEN/anything else */
  SE13_A1_E_DRIFT=-53,     /* icc path table no longer matches evidence */
  SE13_A1_E_ROM=-54,       /* real Nanosic ROM id/frames missing */
  SE13_A1_E_ABI=-55 };     /* IOHIDDevice ABI missing */
#define SE13_A1_BCM_N 6
typedef struct {
  const uint8_t *cmddb_snapshot; /* real snapshot only; NULL = missing */
  size_t cmddb_len;
  int icc_evidence[SE13_ICC_N];  /* enum se13_icc_evidence; NONE now */
  uint32_t bus_hz;               /* evidenced 100000/400000 only */
} se13_a1_inputs;
typedef struct { const char *name; uint32_t addr, unit; uint16_t width;
  uint8_t vcd; } se13_a1_bcm;    /* copied from snapshot, never invented */
typedef struct {
  se13_a1_bcm bcm[SE13_A1_BCM_N]; int n_bcm;
  int sn3_present_ignored;
  uint32_t avg_kbps[SE13_ICC_N], peak_kbps[SE13_ICC_N]; /* requests only */
  const char *config_sn_bcm;     /* always "SN2" on success */
  uint32_t db_version; uint16_t bcm_version;
} se13_a1_plan;
/* Clock gates the caller may supply. Note the absent field: no
 * qup_core_icc_confirmed - see above. */
typedef struct {
  uint32_t l13c_working_uv;      /* evidenced only; 0 = missing */
  int rails_on_confirmed;
  int pinctrl_confirmed;
} se13_a1_clock_gates;
int se13_a1_check_config_pair(int icc_cfg, int cdb_cfg);
int se13_a1_make_plan(const se13_a1_inputs *in, se13_a1_plan *out);
int se13_a1_clock_bringup(const se13_io *io, const se13_a1_inputs *in,
  const se13_a1_clock_gates *g, se13_a1_plan *plan, se13_result *out);
/* Usable-keyboard gate: clock success alone is never enough. */
int se13_a1_keyboard_usable(int clock_rc, int rom_id_evidenced,
  int iohid_abi_evidenced);
