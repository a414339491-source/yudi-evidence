#include "yudi_low_io.h"
#include <stdio.h>
#include <string.h>
static int fails, total, map_calls;
#define CK(c, n) do { total++; if (!(c)) { fails++; printf("FAIL %s\n", n); } \
                      else printf("ok   %s\n", n); } while (0)
static uintptr_t mock_map(void *ctx, uint64_t phys, uint64_t bytes)
{ (void)ctx; map_calls++; return (uintptr_t)(0xFFFF000000000000ULL + phys + bytes * 0); }
static uintptr_t fail_map(void *ctx, uint64_t p, uint64_t b)
{ (void)ctx; (void)p; (void)b; map_calls++; return 0; }

int main(void)
{
    CK(yudi_low_validate_table(yudi_low_windows, YUDI_LOW_COUNT) == 0, "table 7 windows valid/disjoint/in-parent");
    CK(YUDI_LOW_COUNT == 7, "7 windows");
    /* The M12 fact itself: generator arm-io base for any subset is 0. */
    CK(yudi_low_arm_io_base(yudi_low_windows, YUDI_LOW_COUNT) == 0, "arm-io base all = 0 (generator would refuse)");
    int all0 = 1;
    for (int i = 0; i < YUDI_LOW_COUNT; i++)
        if (yudi_low_arm_io_base(&yudi_low_windows[i], 1)) all0 = 0;
    CK(all0, "arm-io base each single window = 0");
    struct yudi_low_window intc = {"intc", 0x17100000, 0x10000, 0x17100000, 0x10000, 'F', "x", false};
    CK(yudi_low_arm_io_base(&intc, 1) == 0x17000000, "control: intc base 0x17000000 legal");

    uint64_t o;
    CK(yudi_low_offset(YUDI_LOW_GCC_QUP1, 0x100000 + 0x28618, &o) == 0 && o == 0x618, "SE13 RCG cmd in qup1 page");
    CK(yudi_low_offset(YUDI_LOW_GCC_QUP1, 0x100000 + 0x28004, &o) == 0 && o == 4, "SE13 M_AHB in qup1 page");
    CK(yudi_low_offset(YUDI_LOW_GCC_VOTE, 0x100000 + 0x62008, &o) == 0 && o == 8, "vote reg in vote page");
    CK(yudi_low_offset(YUDI_LOW_GCC_QUP1, 0x100000 + 0x62008, &o) == YUDI_LOW_E_RANGE, "vote reg NOT in qup1 page");
    CK(yudi_low_offset(YUDI_LOW_SE13_I2C, 0xa94000 + 0x3ffc, &o) == 0, "se13 last word ok");
    CK(yudi_low_offset(YUDI_LOW_SE13_I2C, 0xa94000 + 0x4000, &o) == YUDI_LOW_E_RANGE, "se13 past end refused");

    struct yudi_low_window bad[2] = {yudi_low_windows[0], yudi_low_windows[0]};
    CK(yudi_low_validate_table(bad, 2) == YUDI_LOW_E_TABLE, "overlap rejected");
    bad[1] = yudi_low_windows[2]; bad[1].base = 0x300000; /* outside GCC parent */
    CK(yudi_low_validate_table(bad, 2) == YUDI_LOW_E_TABLE, "outside stock parent rejected");
    bad[1] = yudi_low_windows[2]; bad[1].base |= 4;
    CK(yudi_low_validate_table(bad, 2) == YUDI_LOW_E_TABLE, "unaligned rejected");

    struct yudi_low_state st = {0}; uintptr_t va = 1; map_calls = 0;
    CK(yudi_low_map(&st, YUDI_LOW_SE13_I2C, "se13-keyboard", false, mock_map, 0, &va) == YUDI_LOW_E_BOARD
       && map_calls == 0 && va == 0, "board unconfirmed: refused, backend 0 calls");
    CK(yudi_low_map(&st, YUDI_LOW_SE4_SPI, "touch", true, mock_map, 0, &va) == YUDI_LOW_E_CONSUMER
       && map_calls == 0, "cut touch window: no live consumer, 0 calls");
    CK(yudi_low_map(&st, YUDI_LOW_GCC_UFS, "se13-keyboard", true, mock_map, 0, &va) == YUDI_LOW_E_CONSUMER
       && map_calls == 0, "wrong consumer refused, 0 calls");
    CK(yudi_low_map(&st, YUDI_LOW_SE13_I2C, "se13-keyboard", true, mock_map, 0, &va) == 0
       && map_calls == 1 && va != 0, "se13 map via mock backend");
    CK(yudi_low_map(&st, YUDI_LOW_GCC_VOTE, "se13-keyboard", true, mock_map, 0, &va) == 0, "vote claimed by se13");
    struct yudi_low_state st2 = {"ufs"};
    CK(yudi_low_map(&st2, YUDI_LOW_GCC_VOTE, "se13-keyboard", true, mock_map, 0, &va) == YUDI_LOW_E_VOTE,
       "vote already owned by another: refused");
    CK(yudi_low_map(&st, YUDI_LOW_GCC_UFS, "ufs", true, fail_map, 0, &va) == YUDI_LOW_E_MAP, "backend failure surfaced");
    CK(!strcmp(yudi_low_windows[YUDI_LOW_GCC_UFS].name, "gcc-ufs") &&
       yudi_low_windows[YUDI_LOW_GCC_UFS].base == 0x187000 &&
       yudi_low_windows[YUDI_LOW_GCC_CLKREF].base == 0x19c000,
       "UFS pages match yudi_ufs_board_values.c");
    printf("%d/%d passed\n", total - fails, total);
    return fails != 0;
}
