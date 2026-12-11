#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
/* yudi low-address MMIO windows, code-side values route (ADT M12, 2026-12-11).
 * ISOLATED OFFLINE PIECE. DO NOT BOOT. Not wired into any driver or build.
 *
 * Why code-side: the pinned generator (devicetree.py 25281602..., :189-202)
 * sets ARM_IO_ALIGN=1<<24 and arm-io base=min(exported reg)&~(16MiB-1),
 * refusing base==0. Every window below has base < 16 MiB, so giving any of
 * them unixnu,adt-name+reg makes the whole ADT generation Error. Its
 * whitelist (:205-256) also drops pins/banks/custom *-base properties.
 *
 * Upstream precedent (same pinned tree, read this round):
 *  - LiuqinTouch/liuqin_nvt.c:51-84,1068-1070: low SE 0x990000 + GCC
 *    0x100000 taken as absolute u64 metadata (spi-base/gcc-base, NO reg),
 *    exact-match board gate, then ml_io_map() per window.
 *  - device/scripts/make-pong-adt-ipados18.py:258-292: a FORKED ADT script
 *    writes that absolute metadata ("Absolute metadata avoids an incomplete
 *    arm-io interrupt/reg mapping") and keeps the UFS SPI as metadata because
 *    a standard interrupts property without a GIC provider loops in
 *    IODeviceTreeAlloc. pong.dts:53-63 pong-touch has no adt-name and no reg:
 *    the CURRENT generator would not export it at all. So upstream has no
 *    in-generator low-address route to copy; the choices are code-side
 *    constants (this piece), a generator change, a forked script, or
 *    [adt.chosen] children (typed u64, no upstream user found). A1 adjudication.
 *  - Mapping APIs in tree: ml_io_map (LiuqinTouch, permanent),
 *    ml_io_map_unmappable(flags=7 VM_WIMG_IO) (sheng BootReset.c:62-65, which
 *    warns ml_io_map mappings are KMA_PERMANENT and ml_io_unmap on them
 *    panics), IOMemoryDescriptor::withPhysicalAddress+kIOMapInhibitCache
 *    (NativeUfs.cpp:160-171, ArmCpu.cpp:151-153). A2: per-consumer choice.
 *
 * Page-granular disjoint windows, never the whole GCC (0x100000/0x1f4200
 * stock): the full window overlaps the UFS pages and gives every consumer
 * every clock. Grades: F=stock DTB / in-case evidence, R=reference,
 * C=chosen granularity. No voltage, no identity, no guessed address. */

enum yudi_low_id {
    YUDI_LOW_SE13_I2C = 0,   /* 0xa94000/0x4000 F (stock i2c@a94000) */
    YUDI_LOW_SE4_SPI,        /* 0x990000/0x4000 F (stock spi@990000; touch cut) */
    YUDI_LOW_GCC_QUP1,       /* 0x128000/0x1000 SE13 AHB/branch/RCG page */
    YUDI_LOW_GCC_QUP0,       /* 0x127000/0x1000 R: LiuqinTouch SE4 offsets */
    YUDI_LOW_GCC_VOTE,       /* 0x162000/0x1000 shared vote reg 0x62008 (A3) */
    YUDI_LOW_GCC_UFS,        /* 0x187000/0x1000 F+P base, C size */
    YUDI_LOW_GCC_CLKREF,     /* 0x19c000/0x1000 P base, C size */
    YUDI_LOW_COUNT
};

struct yudi_low_window {
    const char *name;
    uint64_t base, bytes;
    uint64_t parent_base, parent_bytes; /* stock node it must lie inside */
    char grade;                         /* 'F', 'R' or 'C' (weakest part) */
    const char *consumer;               /* "" = no live consumer yet */
    bool shared;                        /* more than one consumer may RMW it */
};

extern const struct yudi_low_window yudi_low_windows[YUDI_LOW_COUNT];

enum yudi_low_err {
    YUDI_LOW_OK = 0, YUDI_LOW_E_ARG = -1, YUDI_LOW_E_TABLE = -2,
    YUDI_LOW_E_BOARD = -3,   /* board identity not confirmed (A4) */
    YUDI_LOW_E_CONSUMER = -4,/* window has no live consumer / wrong consumer */
    YUDI_LOW_E_VOTE = -5,    /* shared vote page already claimed (A3) */
    YUDI_LOW_E_MAP = -6, YUDI_LOW_E_RANGE = -7
};

/* Table self-check: page-aligned, nonzero, base<16MiB, inside stock parent,
 * pairwise disjoint. Returns YUDI_LOW_OK or YUDI_LOW_E_TABLE. */
int yudi_low_validate_table(const struct yudi_low_window *w, size_t n);
/* What the pinned generator would compute as arm-io base for these windows
 * (0 = it would refuse). Pure arithmetic mirror of devicetree.py:194-202. */
uint64_t yudi_low_arm_io_base(const struct yudi_low_window *w, size_t n);
/* Offset of an absolute register address inside a window, or E_RANGE. */
int yudi_low_offset(enum yudi_low_id id, uint64_t phys_reg, uint64_t *out);

/* Mapping backend supplied by the (future, adjudicated) kernel adapter:
 * ml_io_map for early C, IOMemoryDescriptor for IOKit. Host tests mock it.
 * This piece itself performs no MMIO and declares no kernel symbols. */
typedef uintptr_t (*yudi_low_map_fn)(void *ctx, uint64_t phys, uint64_t bytes);

struct yudi_low_state { const char *vote_owner; };

/* Gate order, all before the backend is called: table valid -> board
 * confirmed -> window has this exact live consumer -> shared vote claim.
 * board_confirmed must come from an evidenced identity check (A4: with no
 * ADT values to exact-match like LiuqinTouch, the source of that check --
 * model/compatible -- is an adjudication item, not assumed here). */
int yudi_low_map(struct yudi_low_state *st, enum yudi_low_id id,
                 const char *consumer, bool board_confirmed,
                 yudi_low_map_fn fn, void *ctx, uintptr_t *out_va);
