/* Host test for this unit only (self-written). No prior unit is run. */
#include "yudi_ufs_board_values.h"
#include <stdio.h>
#include <string.h>
static int fails, total;
#define T(name, cond) do { total++; if (!(cond)) { fails++; \
    printf("FAIL %s\n", name); } else printf("ok %s\n", name); } while (0)
int main(void) {
    struct yudi_ufs_board_description d;
    T("null-argument", yudi_ufs_board_description_stock(0) == YUDI_UFS_ARGUMENT);
    memset(&d, 0xa5, sizeof d);
    T("fill-ok", yudi_ufs_board_description_stock(&d) == YUDI_UFS_OK);
    const struct yudi_ufs_mmio_window *w[5] =
        {&d.host, &d.phy, &d.gcc, &d.clkref, &d.smmu};
    int present = 1, sane = 1, overlap = 0;
    for (int i = 0; i < 5; i++) {
        present &= w[i]->present;
        sane &= w[i]->base && w[i]->bytes && w[i]->bytes <= UINT64_MAX - w[i]->base;
        for (int j = i + 1; j < 5; j++)
            overlap |= w[i]->base < w[j]->base + w[j]->bytes &&
                       w[j]->base < w[i]->base + w[i]->bytes;
    }
    T("five-present", present);
    T("windows-sane", sane);
    T("no-overlap", !overlap);
    T("host-stock", d.host.base == 0x01d84000ULL && d.host.bytes == 0x3000);
    T("phy-stock-not-sm8450", d.phy.base == 0x01d80000ULL && d.phy.bytes == 0x2000);
    /* stock TCU/TBU are outside the base window: pin that fact so a
     * future widening is a reviewed change, not an assumption */
    T("tcu-outside-smmu-window", 0x151ce000ULL >= d.smmu.base + d.smmu.bytes);
    T("sid", d.smmu_stream_id.present && d.smmu_stream_id.value == 0xe0);
    T("spi-intid-297", d.spi.value == 297 && d.spi.value >= 32 && d.spi.value < 1020);
    T("dt-spi-kept-separate", YUDI_UFS_DT_SPI == 265 && YUDI_UFS_SPI_INTID == 32 + 265);
    T("banks-groups", d.smmu_context_banks.value == 78 && d.smmu_match_groups.value == 120);
    T("handover-hard-gate-false", d.smmu_handover_proven == false);
    const unsigned offs[] = {YUDI_GCC_UFS_PHY_BCR, YUDI_GCC_UFS_PHY_GDSC,
        YUDI_GCC_UFS_AXI_CBCR, YUDI_GCC_UFS_AHB_CBCR, YUDI_GCC_UFS_TX_SYMBOL_CBCR,
        YUDI_GCC_UFS_RX0_SYMBOL_CBCR, YUDI_GCC_UFS_AXI_RCG_CMD, YUDI_GCC_UFS_TX_MUX,
        YUDI_GCC_UFS_RX0_MUX, YUDI_GCC_UFS_UNIPRO_CBCR, YUDI_GCC_UFS_ICE_CBCR,
        YUDI_GCC_UFS_ICE_RCG_CMD, YUDI_GCC_UFS_UNIPRO_RCG_CMD,
        YUDI_GCC_UFS_PHY_AUX_CBCR, YUDI_GCC_UFS_PHY_AUX_RCG_CMD,
        YUDI_GCC_UFS_RX1_SYMBOL_CBCR, YUDI_GCC_UFS_RX1_MUX, YUDI_GCC_UFS_AGGRE_AXI_CBCR};
    int in = 1;
    for (size_t i = 0; i < sizeof offs / sizeof *offs; i++)
        in &= offs[i] % 4 == 0 && offs[i] + 4 <= d.gcc.bytes;
    T("gcc-offsets-in-page", in);
    T("gdsc-matches-stock-node", d.gcc.base + YUDI_GCC_UFS_PHY_GDSC == 0x187004ULL);
    T("clkref-in-window", YUDI_UFS_CLKREF_OFFSET + 4 <= d.clkref.bytes);
    T("gcc-clkref-inside-stock-gcc",
      d.gcc.base >= 0x100000ULL && d.clkref.base + d.clkref.bytes <= 0x100000ULL + 0x1f4200ULL);
    printf("%d/%d passed\n", total - fails, total);
    return fails != 0;
}
