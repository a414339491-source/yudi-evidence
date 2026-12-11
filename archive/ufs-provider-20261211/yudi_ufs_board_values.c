/* See header for provenance and grades. No MMIO, no geometry. */
#include "yudi_ufs_board_values.h"
#include <string.h>

static void window(struct yudi_ufs_mmio_window *w, uint64_t base, uint64_t bytes)
{ w->present = true; w->base = base; w->bytes = bytes; }
static void cell(struct yudi_ufs_cell *c, uint32_t v)
{ c->present = true; c->value = v; }

int yudi_ufs_board_description_stock(struct yudi_ufs_board_description *out)
{
    if (!out) return YUDI_UFS_ARGUMENT;
    memset(out, 0, sizeof(*out));
    window(&out->host,   0x01d84000ULL, 0x3000ULL);   /* F */
    window(&out->phy,    0x01d80000ULL, 0x2000ULL);   /* F */
    window(&out->gcc,    0x00187000ULL, 0x1000ULL);   /* F+P base, C size */
    window(&out->clkref, 0x0019c000ULL, 0x1000ULL);   /* P base, C size */
    window(&out->smmu,   0x15000000ULL, 0x100000ULL); /* F */
    cell(&out->smmu_stream_id, 0xe0u);                 /* F */
    cell(&out->spi, YUDI_UFS_SPI_INTID);               /* F DT 265 + 32 */
    cell(&out->smmu_context_banks, 78u);               /* F override */
    cell(&out->smmu_match_groups, 120u);               /* F override */
    out->smmu_handover_proven = false; /* hard gate, see header */
    return YUDI_UFS_OK;
}
