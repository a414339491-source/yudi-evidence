/* See yudi_low_io.h. Isolated, offline, no MMIO. DO NOT BOOT. */
#include "yudi_low_io.h"
#include <string.h>

#define GCC_BASE 0x00100000ULL
#define GCC_BYTES 0x001f4200ULL /* stock clock-controller@100000 reg */

const struct yudi_low_window yudi_low_windows[YUDI_LOW_COUNT] = {
    /* F16: stock i2c@a94000 reg <0xa94000 0x4000>, SPI 0x166 (interrupt
     * delivery is NOT solved by constants: M11/M15, see header). */
    {"se13-i2c", 0x000a94000ULL, 0x4000, 0x000a94000ULL, 0x4000, 'F', "se13-keyboard", false},
    /* Stock spi@990000 reg <0x990000 0x4000>. Touch is cut from the current
     * config (yudi.dts yudi-touch disabled): no live consumer, map refused. */
    {"se4-spi", 0x000990000ULL, 0x4000, 0x000990000ULL, 0x4000, 'F', "", false},
    /* SE13 GCC regs (se13_clock.h): M_AHB 0x28004, S_AHB 0x28008, branch
     * 0x28610, RCG cmd 0x28618+cfg/dfsr/perf -- all in GCC+0x28000 page.
     * Register offsets are public gcc-sm8450 same-table (R), IDs stock (F). */
    {"gcc-qup1", GCC_BASE + 0x28000, 0x1000, GCC_BASE, GCC_BYTES, 'R', "se13-keyboard", false},
    /* LiuqinTouch SE4 offsets 0x27004..0x275xx, same SoC, not yudi-evidenced
     * and touch cut: R, no consumer. */
    {"gcc-qup0", GCC_BASE + 0x27000, 0x1000, GCC_BASE, GCC_BYTES, 'R', "", false},
    /* Vote register GCC+0x62008: SE13 (BIT20/21/27) and LiuqinTouch QUP0
     * both RMW it. Shared page, single-owner claim until A3 is adjudicated. */
    {"gcc-vote", GCC_BASE + 0x62000, 0x1000, GCC_BASE, GCC_BYTES, 'R', "se13-keyboard", true},
    /* ufs-provider-20261211: gcc 0x187000 F+P base / C size; clkref
     * 0x19c000 P base / C size. Same values as yudi_ufs_board_values.c. */
    {"gcc-ufs", 0x00187000ULL, 0x1000, GCC_BASE, GCC_BYTES, 'C', "ufs", false},
    {"gcc-clkref", 0x0019c000ULL, 0x1000, GCC_BASE, GCC_BYTES, 'C', "ufs", false},
};

int yudi_low_validate_table(const struct yudi_low_window *w, size_t n)
{
    if (!w || !n) return YUDI_LOW_E_ARG;
    for (size_t i = 0; i < n; i++) {
        if (!w[i].base || !w[i].bytes) return YUDI_LOW_E_TABLE;
        if (w[i].base & 0xfff || w[i].bytes & 0xfff) return YUDI_LOW_E_TABLE;
        if (w[i].base >= (1ULL << 24)) return YUDI_LOW_E_TABLE; /* low table only */
        if (w[i].base < w[i].parent_base ||
            w[i].base + w[i].bytes > w[i].parent_base + w[i].parent_bytes)
            return YUDI_LOW_E_TABLE;
        for (size_t j = i + 1; j < n; j++)
            if (w[i].base < w[j].base + w[j].bytes && w[j].base < w[i].base + w[i].bytes)
                return YUDI_LOW_E_TABLE;
    }
    return YUDI_LOW_OK;
}

uint64_t yudi_low_arm_io_base(const struct yudi_low_window *w, size_t n)
{
    uint64_t lo = ~0ULL;
    for (size_t i = 0; i < n; i++) if (w[i].base < lo) lo = w[i].base;
    return n ? lo & ~((1ULL << 24) - 1) : 0;
}

int yudi_low_offset(enum yudi_low_id id, uint64_t phys_reg, uint64_t *out)
{
    if (id < 0 || id >= YUDI_LOW_COUNT || !out) return YUDI_LOW_E_ARG;
    const struct yudi_low_window *w = &yudi_low_windows[id];
    if (phys_reg < w->base || phys_reg + 4 > w->base + w->bytes) return YUDI_LOW_E_RANGE;
    *out = phys_reg - w->base;
    return YUDI_LOW_OK;
}

int yudi_low_map(struct yudi_low_state *st, enum yudi_low_id id,
                 const char *consumer, bool board_confirmed,
                 yudi_low_map_fn fn, void *ctx, uintptr_t *out_va)
{
    if (!st || !consumer || !fn || !out_va || id < 0 || id >= YUDI_LOW_COUNT)
        return YUDI_LOW_E_ARG;
    *out_va = 0;
    int rc = yudi_low_validate_table(yudi_low_windows, YUDI_LOW_COUNT);
    if (rc) return rc;
    if (!board_confirmed) return YUDI_LOW_E_BOARD;
    const struct yudi_low_window *w = &yudi_low_windows[id];
    if (!w->consumer[0] || strcmp(w->consumer, consumer)) return YUDI_LOW_E_CONSUMER;
    if (w->shared) {
        if (st->vote_owner && strcmp(st->vote_owner, consumer)) return YUDI_LOW_E_VOTE;
        st->vote_owner = w->consumer;
    }
    uintptr_t va = fn(ctx, w->base, w->bytes);
    if (!va) return YUDI_LOW_E_MAP;
    *out_va = va;
    return YUDI_LOW_OK;
}
