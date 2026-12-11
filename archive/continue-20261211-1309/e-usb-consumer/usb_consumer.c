#include "usb_consumer.h"

uc_result_t usb_consumer_plan(uint32_t evidence, const uc_ops_t *ops,
                              uc_plan_item_t *out, size_t cap,
                              size_t *out_count, uint32_t *missing)
{
    (void)ops; /* deliberately unused: this unit performs zero writes */
    if (!out || !out_count || cap < UC_STEP_COUNT)
        return UC_REFUSED_BAD_ARG;
    *out_count = 0;
    uint32_t miss = UC_EV_ALL & ~evidence;
    if (missing) *missing = miss;
    if (miss)
        return UC_REFUSED_MISSING_EVIDENCE;

    /* Synthetic-complete evidence: emit ordering plan only. Reset pulses
     * and PHY register init stay SPEC_ONLY; nothing here authorises a
     * BCR write (polarity/timing unproven on yudi, see report.txt). */
    static const uc_plan_item_t plan[UC_STEP_COUNT] = {
        { UC_STEP_POWER_DOMAIN,      1 },
        { UC_STEP_CORE_RESET_PULSE,  1 },
        { UC_STEP_CONTROLLER_CLOCKS, 0 },
        { UC_STEP_PHY_REGULATORS,    0 },
        { UC_STEP_REPEATER_INIT,     0 },
        { UC_STEP_PHY_REF_CLOCK,     0 },
        { UC_STEP_PHY_RESET_PULSE,   1 },
        { UC_STEP_PHY_INIT,          1 },
        { UC_STEP_CORE_REGISTER,     0 },
        { UC_STEP_INTERCONNECT,      0 },
        { UC_STEP_HOST_START,        0 },
    };
    for (size_t i = 0; i < UC_STEP_COUNT; i++)
        out[i] = plan[i];
    *out_count = UC_STEP_COUNT;
    return UC_PLAN_ONLY_NOT_EXECUTABLE;
}
