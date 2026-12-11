#include "gpll0_decode.h"
#include <string.h>

int gpll0_decode(const gpll0_raw_t *raw, const gpll0_fields_t *f,
                 gpll0_decoded_t *out)
{
    if (!raw || !out) return -1;
    memset(out, 0, sizeof *out);
    out->enabled = (raw->enable_word & GPLL0_ENABLE_MASK) != 0;
    out->postdiv_code = (raw->postdiv_word >> GPLL0_POSTDIV_SHIFT) &
                        ((1u << GPLL0_POSTDIV_WIDTH) - 1u);
    out->postdiv = (out->postdiv_code == 0x1u) ? 2u : 0u;

    if (!f || !f->verified || !f->l_mask || f->l_shift >= 32)
        return 0; /* enable/postdiv only; L, lock, rate stay unknown */

    out->l_known = 1;
    out->l = (raw->l_word & f->l_mask) >> f->l_shift;
    if (f->lock_verified && f->lock_mask) {
        out->lock_known = 1;
        out->locked = (raw->status_word & f->lock_mask) != 0;
    }
    if (!raw->tcxo_hz || !out->l || !f->alpha_unsigned_verified ||
        f->alpha_width < 1 || f->alpha_width > 32)
        return 0;

    uint64_t alpha = (f->alpha_width == 32)
        ? raw->alpha_word
        : (raw->alpha_word & ((1ull << f->alpha_width) - 1ull));
    /* tcxo*L + tcxo*alpha/2^width; tcxo ~1e7 and alpha <=2^32 fits u64
     * for any plausible TCXO (<4 GHz); refuse absurd parents. */
    if (raw->tcxo_hz > 4000000000ull) return 0;
    out->main_hz = raw->tcxo_hz * out->l +
                   (raw->tcxo_hz * alpha) / (1ull << f->alpha_width);
    out->rate_known = 1;
    if (out->postdiv) out->even_hz = out->main_hz / out->postdiv;
    out->main_is_nominal = out->main_hz == GPLL0_NOMINAL_MAIN_HZ;
    out->even_is_nominal = out->even_hz == GPLL0_NOMINAL_EVEN_HZ;
    return 0;
}
