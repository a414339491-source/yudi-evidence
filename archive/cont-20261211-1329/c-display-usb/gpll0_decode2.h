/* Self-written. Register semantics read from mainline Linux (GPL-2.0)
 * clk-alpha-pll.c/.h + gcc-sm8450.c at torvalds b3b75d4f18c4; no code copied.
 * Read-only snapshot decoder: performs no MMIO, no writes. */
#ifndef GPLL0_DECODE2_H
#define GPLL0_DECODE2_H
#include <stdint.h>
/* SM8475 gcc_gpll0: offset 0x0 in GCC (0x100000), LUCID_OLE regs,
 * fixed ops = alias of fixed_lucid_evo_ops (clk-alpha-pll.h). */
#define YG_GCC_BASE        0x100000u
#define YG_OFF_MODE        0x00u
#define YG_OFF_OPMODE      0x04u
#define YG_OFF_STATE       0x08u
#define YG_OFF_STATUS      0x0cu
#define YG_OFF_L_VAL       0x10u
#define YG_OFF_ALPHA_VAL   0x14u
#define YG_OFF_USER_CTL    0x18u
#define YG_OFF_ENABLE_VOTE 0x62018u /* clkr enable_reg, BIT(0) */
#define YG_MODE_OUTCTRL    (1u<<0)
#define YG_MODE_LOCK_DET   (1u<<31)
#define YG_OPMODE_RUN      1u
#define YG_L_MASK          0xffffu /* recalc masks GENMASK(15,0) */
#define YG_ALPHA_WIDTH     16u     /* no ALPHA_VAL_U in OLE table -> 16 */
struct yg_snapshot { uint32_t mode, opmode, l_val, alpha, user_ctl, vote;
                     uint64_t tcxo_hz; int tcxo_measured; };
struct yg_result { int valid; int enabled; int lock_det; int vote_on;
                   uint32_t l; uint32_t alpha; int alpha_high_bits;
                   uint32_t postdiv_code; uint32_t postdiv; /*0=unknown code*/
                   uint64_t main_hz; uint64_t even_hz; /*0=not claimable*/ };
struct yg_result yg_decode(const struct yg_snapshot *s);
/* BCR polarity, pure model only (mainline drivers/clk/qcom/reset.c):
 * assert sets mask, deassert clears it, then readback; USB entries in
 * gcc-sm8450 reset map have bit=0/bitmask=0/udelay=0 -> BIT(0), generic
 * pulse 1us. Consumer delays differ and remain unproven for yudi:
 * this header authorizes no write. */
#define YB_USB30_PRIM_BCR   0x49000u
#define YB_QUSB2PHY_PRIM_BCR 0x22000u
#define YB_AHB2PHY_BCR      0x7a000u /* stock DT does not reference it */
#define YB_MASK             (1u<<0)
static inline uint32_t yb_next(uint32_t cur, int assert_)
{ return assert_ ? (cur | YB_MASK) : (cur & ~YB_MASK); }
#endif
