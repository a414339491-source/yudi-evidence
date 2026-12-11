/* yudi UFS board values, offline construction 2026-12-11. DO NOT BOOT.
 * NOT production, NOT a formal storage interface (0/6), never compiled
 * in the pinned XNU context, no MMIO access anywhere in this unit.
 *
 * Every value is derived from yudi's own stock package or public
 * SM8475/SM8450 same-table sources; no other board's value appears.
 * Stock source: V14.0.3.0.TMHCNXM vendor_boot (SHA-256 df95fb2b...,
 * base DTBs idx0 Cape LTE / idx1 Cape / idx2 CapeP -- all UFS-relevant
 * nodes byte-identical across the three, so the unproven sample silicon
 * does not move any value here) + DTBO entry 40 (999e7163..., fragments
 * 19/20 only enable PHY/host and attach supplies; no reg/irq/SID change).
 * Public source: Linux gcc-sm8450.c/.h (same table carries
 * qcom,sm8475-gcc; its SM8475 probe delta replaces UFS RCG parent maps
 * and frequency tables, not register offsets) and sm8450.dtsi.
 * Cross-check that binds the two: every vendor clock/reset ID in the
 * stock ufshc/PHY nodes equals the public binding ID of the same name
 * (AXI 151, AGGRE 10, AHB 150, UNIPRO 166, ICE 154, TX 164, RX0 160,
 * RX1 162, PHY_AUX 157, CLKREF_EN 149, symbol mux 161/163/165,
 * symbol 4/5/6, BCR reset 25).
 *
 * Grades: F = stock factory DTB, P = public same-table, C = construction
 * choice (mapping granularity, not a hardware claim).
 *   host   0x01d84000/0x3000  F reg ufs_mem (ICE 0x1d88000/0x8000 and
 *          HWKM 0x1d90000/0x9000 are stock regs deliberately NOT in
 *          the five-window shape; read-only unit must not need them)
 *   phy    0x01d80000/0x2000  F reg phy_mem. NOTE public sm8450.dtsi
 *          puts its PHY elsewhere with another size; that value is
 *          wrong for yudi and is not used. Stock compatible is
 *          qcom,ufs-phy-qmp-v4-cape (DTBO); PHY internal layout/init
 *          tables are NOT filled here (unproven for this board).
 *   gcc    0x00187000/0x1000  base F+P: stock GCC 0x100000/0x1f4200,
 *          stock GDSC node at 0x187004; public UFS BCR/GDSC/CBCR/RCG/
 *          mux offsets all lie in 0x87000..0x870d4. Size C: one page.
 *          The full GCC window must NOT be used: it would overlap
 *          clkref and fail the description coherence gate.
 *   clkref 0x0019c000/0x1000  base P (gcc_ufs_0_clkref_en halt/enable
 *          reg 0x9c000 BIT0; stock PHY qref_clk ID 149 = that clock),
 *          size C: one page around a single register.
 *   smmu   0x15000000/0x100000 F reg base (public sm8450 same).
 *          Stock tcu-base 0x151ce000/0x20 and the TBU children
 *          (0x151d1000..) lie OUTSIDE this window -- caught by the
 *          host test, not assumed. If the hardware unit needs TCU/TBU
 *          access the five-window shape needs a reviewed extra window;
 *          this unit does not silently widen the SMMU window.
 *   SID    0xe0               F iommus <apps-smmu 0xe0 0x0>
 *   SPI    DT 265 -> INTID 297 F interrupts <0 265 4> on GIC-v3
 *          (type 0 = SPI, level high). The description field is
 *          defined as architectural INTID (yudi_ufs_description.h),
 *          so 297 is filled; 265 is kept as a named constant so a
 *          review that wants the DT number cannot confuse the two.
 *   banks  78                 F qcom,num-context-banks-override
 *   groups 120                F qcom,num-smr-override (SMR = stream
 *          matching register groups). Both are vendor DT overrides:
 *          hardware IDR0 is unread, so the future hardware unit must
 *          cross-check IDR0 and refuse on mismatch, not trust blindly.
 *
 * Still hard-gated, deliberately absent: smmu_handover_proven stays
 * false (stock qcom,skip-init / qcom,handoff-smrs describe Android
 * firmware behaviour, not this boot chain leaving SID 0xe0 mapped);
 * disk number/capacity/LBA/transfer limit, placement/carrier, target
 * context, regulator voltages, interconnect votes, PHY init. With
 * handover false the adapter returns MISSING with zero hardware calls.
 */
#ifndef YUDI_UFS_BOARD_VALUES_H
#define YUDI_UFS_BOARD_VALUES_H
#include "yudi_ufs_readonly_adapter.h"
#ifdef __cplusplus
extern "C" {
#endif

#define YUDI_UFS_DT_SPI 265u
#define YUDI_UFS_SPI_INTID (32u + YUDI_UFS_DT_SPI) /* 297 */
#define YUDI_UFS_LANES_PER_DIRECTION 2u /* F, host and PHY agree */

/* GCC UFS page register offsets (P, gcc-sm8450.c; GDSC also F).
 * Data only: no sequence is asserted here. Branch CBCR enable BIT0
 * (hw_ctl BIT1 where present), clkref BIT0; RCG entries are cmd_rcgr. */
enum yudi_ufs_gcc_offset {
    YUDI_GCC_UFS_PHY_BCR = 0x000,
    YUDI_GCC_UFS_PHY_GDSC = 0x004,
    YUDI_GCC_UFS_AXI_CBCR = 0x018,
    YUDI_GCC_UFS_AHB_CBCR = 0x020,
    YUDI_GCC_UFS_TX_SYMBOL_CBCR = 0x024,
    YUDI_GCC_UFS_RX0_SYMBOL_CBCR = 0x028,
    YUDI_GCC_UFS_AXI_RCG_CMD = 0x02c,
    YUDI_GCC_UFS_TX_MUX = 0x050,
    YUDI_GCC_UFS_RX0_MUX = 0x060,
    YUDI_GCC_UFS_UNIPRO_CBCR = 0x064,
    YUDI_GCC_UFS_ICE_CBCR = 0x06c,
    YUDI_GCC_UFS_ICE_RCG_CMD = 0x074,
    YUDI_GCC_UFS_UNIPRO_RCG_CMD = 0x08c,
    YUDI_GCC_UFS_PHY_AUX_CBCR = 0x0a4,
    YUDI_GCC_UFS_PHY_AUX_RCG_CMD = 0x0a8,
    YUDI_GCC_UFS_RX1_SYMBOL_CBCR = 0x0c0,
    YUDI_GCC_UFS_RX1_MUX = 0x0d0,
    YUDI_GCC_UFS_AGGRE_AXI_CBCR = 0x0d4
};
#define YUDI_UFS_CLKREF_OFFSET 0x000u /* in clkref window, BIT0 */

/* Fill *out with the evidenced description. handover stays false.
 * Returns YUDI_UFS_OK, or YUDI_UFS_ARGUMENT on NULL. Presence of every
 * window/cell above is true; this does NOT make the adapter open --
 * its MISSING gate on handover (and later probed geometry) still fires. */
int yudi_ufs_board_description_stock(struct yudi_ufs_board_description *out);

#ifdef __cplusplus
}
#endif
#endif
