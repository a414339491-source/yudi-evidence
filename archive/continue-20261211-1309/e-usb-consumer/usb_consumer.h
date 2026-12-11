/* yudi SM8475 USB consumer ordering: specification / planner only.
 * Independently written from register/sequencing semantic facts in public
 * sources (see report.txt); no GPL code copied.
 * HARD RULE: this unit never performs MMIO. A complete synthetic evidence
 * set yields a PLAN only, marked not executable; BCRs are never written
 * because yudi consumer timing and BCR polarity are unproven. */
#ifndef YUDI_USB_CONSUMER_H
#define YUDI_USB_CONSUMER_H
#include <stdint.h>
#include <stddef.h>

/* Evidence gates. Every bit is required; any missing bit => refusal, 0 steps. */
enum {
    UC_EV_RAILS_RPMH        = 1u << 0,  /* rails, RPMh votes, interconnect */
    UC_EV_CXO_VOTE          = 1u << 1,
    UC_EV_GDSC_ORDER        = 1u << 2,  /* genpd/GDSC timing vs resets proven */
    UC_EV_GPLL0_MEASURED    = 1u << 3,  /* real MAIN/EVEN/TCXO, not nominal */
    UC_EV_CLOCK_OWNERSHIP   = 1u << 4,  /* stock vs mainline order reconciled */
    UC_EV_CORE_RESET        = 1u << 5,  /* polarity + yudi timing proven */
    UC_EV_PHY_SELECTION     = 1u << 6,  /* eUSB2 (stock) vs hs-7nm (mainline) */
    UC_EV_PHY_REF_FSEL      = 1u << 7,  /* actual clkref Hz + FSEL evidence */
    UC_EV_PHY_RESET         = 1u << 8,
    UC_EV_REPEATER          = 1u << 9,  /* part number + protocol + ready */
    UC_EV_AHB2PHY           = 1u << 10, /* bridge gate disposition on cape */
    UC_EV_ABL_SNAPSHOT      = 1u << 11, /* no live/unknown ABL consumer */
    UC_EV_SMMU_SID          = 1u << 12,
    UC_EV_VBUS              = 1u << 13, /* real host VBUS source */
    UC_EV_XHCI_ABI          = 1u << 14   /* macOS XHCI ABI + host-HS behaviour */
};
#define UC_EV_ALL ((1u << 15) - 1u)

/* Plan steps, in the public-consumer semantic order documented in
 * report.txt. Steps tagged SPEC_ONLY must not be executed by any caller
 * on the basis of this unit alone. */
typedef enum {
    UC_STEP_POWER_DOMAIN = 0,     /* GDSC: DT power domain, timing unproven */
    UC_STEP_CORE_RESET_PULSE,     /* SPEC_ONLY: public glue pulses before clocks */
    UC_STEP_CONTROLLER_CLOCKS,    /* public glue: DT order (see divergence) */
    UC_STEP_PHY_REGULATORS,
    UC_STEP_REPEATER_INIT,
    UC_STEP_PHY_REF_CLOCK,
    UC_STEP_PHY_RESET_PULSE,      /* SPEC_ONLY */
    UC_STEP_PHY_INIT,             /* SPEC_ONLY: no yudi register sequence */
    UC_STEP_CORE_REGISTER,
    UC_STEP_INTERCONNECT,
    UC_STEP_HOST_START,
    UC_STEP_COUNT
} uc_step_t;

typedef enum {
    UC_REFUSED_MISSING_EVIDENCE = -2,
    UC_REFUSED_BAD_ARG = -1,
    UC_PLAN_ONLY_NOT_EXECUTABLE = 0
} uc_result_t;

typedef struct {
    uc_step_t step;
    int spec_only;      /* 1 => documented order, no executable action */
} uc_plan_item_t;

/* write32 is accepted only so tests can prove it is never called. */
typedef struct {
    void (*write32)(void *ctx, uint32_t addr, uint32_t val);
    void *ctx;
} uc_ops_t;

uc_result_t usb_consumer_plan(uint32_t evidence, const uc_ops_t *ops,
                              uc_plan_item_t *out, size_t cap,
                              size_t *out_count, uint32_t *missing);
#endif
