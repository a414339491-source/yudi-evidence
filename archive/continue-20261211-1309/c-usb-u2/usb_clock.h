#pragma once
#include <stdint.h>
/* yudi (SM8475/cape) USB2 HS GCC clocks: offline, isolated, self-written.
 * Facts only (offsets/bit meanings/frequency rows) were read from public
 * mainline Linux qcom clk sources, which are GPL-2.0/GPL-2.0-only; no code
 * from them is reproduced here. Identification (IDs, GCC base, GDSC address,
 * stock core rates) was reconciled against stock DT in the U2 report;
 * every other GCC offset remains single-source (mainline) and unmeasured.
 * NOT a bring-up: no rails/RPMh, PHY/FSEL, repeater I2C, BCR, DWC3, SMMU or
 * VBUS work; no voltage embedded; nothing enabled by default. DO NOT BOOT. */
#define USB_GCC_BASE        0x00100000u
#define USB_BCR_CORE        0x49000u /* listed only; this piece never writes it */
#define USB_BCR_QUSB2PHY    0x22000u /* listed only; this piece never writes it */
#define USB_GDSC            0x49004u
#define USB_CBCR_MASTER     0x49018u
#define USB_CBCR_SLEEP      0x49020u
#define USB_CBCR_MOCK_UTMI  0x49024u
#define USB_RCG_MASTER_CMD  0x49028u /* CFG +4, M/N/D +8/+c/+10 (unused: m=n=0) */
#define USB_RCG_MOCK_CMD    0x49040u /* CFG +4; no MND */
#define USB_MOCK_POSTDIV    0x49058u /* read-only divider, width 4; raw only */
#define USB_CBCR_CFG_NOC    0x49084u
#define USB_CBCR_AGGRE      0x49088u
#define USB_CLKREF_EN       0x9c00cu /* eUSB clkref branch, not TCSR */
enum usb_clock_err { USB_CLK_OK=0, USB_CLK_E_ARG=-30, USB_CLK_E_RAILS=-31,
  USB_CLK_E_CXO=-32, USB_CLK_E_GPLL0=-33, USB_CLK_E_FSEL=-34,
  USB_CLK_E_REPEATER=-35, USB_CLK_E_RATE=-36, USB_CLK_E_BUSY=-37,
  USB_CLK_E_GDSC_MODE=-38, USB_CLK_E_GDSC_TIMEOUT=-39,
  USB_CLK_E_RCG_TIMEOUT=-40, USB_CLK_E_HALT=-41 };
typedef struct { void *ctx; uint32_t (*rd)(void*,uint32_t);
  void (*wr)(void*,uint32_t,uint32_t); void (*udelay)(void*,unsigned); } usb_clock_io;
typedef struct {
  int rails_rpmh_confirmed;  /* HS rails + interconnect/RPMh votes actually on */
  int cxo_vote_confirmed;    /* rpmhclk CXO (ref_clk_src) voted on */
  int gpll0_enabled;         /* measured on this unit, not nominal table value */
  uint32_t gpll0_main_hz;    /* measured; 0 = unknown */
  uint32_t gpll0_even_hz;    /* measured; 0 = unknown */
  uint32_t tcxo_hz;          /* measured BI_TCXO; 0 = unknown */
  uint32_t phy_ref_hz;       /* evidenced eUSB2 reference for FSEL; 0 = unknown.
                                Recorded as a gate only; PHY is another piece. */
  int repeater_ready;        /* NXP part identified + powered/reset/sequenced */
  uint32_t master_hz;        /* caller's stock row: 66666667/133333333/200000000 */
} usb_clock_inputs;
typedef struct { uint32_t gdsc_before, mock_postdiv_raw; int gdsc_was_on; } usb_clock_result;
int usb_clock_bringup(const usb_clock_io *io, const usb_clock_inputs *in,
                      usb_clock_result *out);
