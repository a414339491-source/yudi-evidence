/* yudi SM8475 GPLL0 (LUCID_OLE) read-only decoder. Independently written;
 * semantic facts only (see report.txt). No MMIO, no writes, no enable/
 * configure path.
 *
 * Directly evidenced (local gcc-sm8450.c copy, sm8475 branch):
 *   gcc_gpll0 offset 0x0, enable_reg GCC+0x62018, enable_mask BIT(0),
 *   parent bi_tcxo, LUCID_OLE regs+fixed ops for qcom,sm8475-gcc;
 *   out_even offset 0x0, post_div_shift 10, width 4, table {0x1 -> 2}.
 * NOT directly evidenced this round (hence evidence-gated descriptor,
 * never hard-coded): LUCID_OLE register offsets for L/ALPHA/MODE/USER_CTL,
 * L/CAL_L/RINGOSC_CAL_L masks, alpha width/sign, lock/status bit.
 * A public mailing-list example (combined L word 0x4444003e discussed as
 * L 0x3e / CAL_L 0x44 / RINGOSC_CAL_L 0x44) shows the fields share one
 * register but does not prove masks; it is not used as a mask source. */
#ifndef YUDI_GPLL0_DECODE_H
#define YUDI_GPLL0_DECODE_H
#include <stdint.h>

#define GPLL0_GCC_BASE        0x00100000u
#define GPLL0_ENABLE_OFFSET   0x62018u
#define GPLL0_ENABLE_MASK     (1u << 0)
#define GPLL0_POSTDIV_SHIFT   10
#define GPLL0_POSTDIV_WIDTH   4
#define GPLL0_NOMINAL_MAIN_HZ 600000000ull /* comparison anchor only */
#define GPLL0_NOMINAL_EVEN_HZ 300000000ull /* comparison anchor only */

/* Field semantics that must be supplied from verified evidence.
 * verified==0 (the default/current state) => L/alpha/lock/rate unknown. */
typedef struct {
    int verified;
    uint32_t l_mask;        /* in-register mask of L field */
    unsigned l_shift;
    unsigned alpha_width;   /* 1..32, unsigned fraction (sign unproven) */
    int alpha_unsigned_verified;
    int lock_verified;
    uint32_t lock_mask;     /* in status/mode word supplied by caller */
} gpll0_fields_t;

typedef struct {
    uint32_t enable_word;   /* raw GCC+0x62018 */
    uint32_t postdiv_word;  /* raw word carrying post-divider field */
    uint32_t l_word;
    uint32_t alpha_word;
    uint32_t status_word;
    uint64_t tcxo_hz;       /* measured parent; 0 => rate unknown */
} gpll0_raw_t;

typedef struct {
    int enabled;            /* BIT0 of enable word */
    uint32_t postdiv_code;
    uint32_t postdiv;       /* 2 if code==1, else 0 (unknown code) */
    int l_known; uint32_t l;
    int lock_known; int locked;
    int rate_known;
    uint64_t main_hz;       /* tcxo*(L + alpha/2^width), truncated */
    uint64_t even_hz;       /* main/postdiv if postdiv known, else 0 */
    int main_is_nominal;    /* exact equality, comparison only */
    int even_is_nominal;
} gpll0_decoded_t;

int gpll0_decode(const gpll0_raw_t *raw, const gpll0_fields_t *f,
                 gpll0_decoded_t *out); /* 0 ok, -1 bad arg */

#ifdef YUDI_PLL_PROBE_CANDIDATES
/* Default NOT compiled into any probe. Only the enable register has a
 * concrete evidenced address; the rest stay symbolic until LUCID_OLE
 * offsets are directly verified. Separate approval required to read. */
typedef struct { const char *name; uint32_t gcc_offset; } gpll0_probe_t;
#define GPLL0_OFFSET_UNKNOWN 0xFFFFFFFFu
static const gpll0_probe_t gpll0_probe_candidates[] = {
    { "enable",   GPLL0_ENABLE_OFFSET },
    { "l_val",    GPLL0_OFFSET_UNKNOWN },
    { "alpha",    GPLL0_OFFSET_UNKNOWN },
    { "mode_status", GPLL0_OFFSET_UNKNOWN },
    { "user_ctl_postdiv", GPLL0_OFFSET_UNKNOWN },
};
#endif
#endif
