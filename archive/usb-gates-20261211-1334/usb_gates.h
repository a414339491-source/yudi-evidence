/* yudi USB HS six-gate descriptor + hard gates. Offline, self-written.
 * NO MMIO, NO I2C, NO RPMh, NO writes of any kind: the only output is a
 * refusal bitmap or a PLAN_ONLY step list. Static facts below are tagged
 * [S]=stock FDT direct read (Cape base + yudi dtbo, 2026-12-11 extract),
 * [M]=mainline sm8450 in-case copies. Nothing here is device-verified.
 * Voltages are stock-DT evidence for range checking, never write values:
 * there is no RPMh channel in this file at all. */
#ifndef YUDI_USB_GATES_H
#define YUDI_USB_GATES_H
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/* Gate 4 (SMMU): static SID closed. [S] dwc3 iommus <apps_smmu 0 0>,
 * unique SID-0 apps client in full-tree census; [M] sm8450.dtsi usb@a600000
 * iommus <&apps_smmu 0x0 0x0> identical. anoc_1_tbu range <0 0x400> [S].
 * The SM8550 hardcoded 0x40 is explicitly rejected. */
#define YU_SMMU_BASE 0x15000000u
#define YU_USB_SID 0u
#define YU_USB_SID_MASK 0u

/* Gate 1 (repeater): [S] nxp,eusb2-repeater@4f on qupv3_se5_i2c
 * i2c@994000 (TLMM gpio206/207 qup5), reset pm8350c gpio7 flags 0,
 * vdd18=S10B(smpb10) vdd3=L2B(ldob2) via dtbo fixups. Part number,
 * sequence semantics, reset polarity/timing: UNPROVEN (PTN3222 candidate
 * only; mainline ptn3222 driver does no I2C programming, stock has
 * param-override sequences -- different shape, do not merge). */
#define YU_REPEATER_I2C_ADDR 0x4fu
#define YU_SE5_BASE 0x994000u
#define YU_FSA4480_ADDR 0x42u /* [S] same bus, compatible+reg only, role unproven */
extern const uint32_t yu_repeater_seq_device[8]; /* [S] raw cells, semantics unknown */
extern const uint32_t yu_repeater_seq_host[8];

/* Gate 2 (GCC) increment: repeater bus clocks [S] IDs 96/134/135 =
 * [M] GCC_QUPV3_WRAP0_S5_CLK / WRAP_0_M_AHB / WRAP_0_S_AHB; offsets [M]
 * only: S5 RCG cmd 0x27618 (DFS-capable), branch vote 0x62008 BIT15,
 * m/s AHB halt 0x27004/0x27008 vote BIT6/BIT7. USB core clock piece and
 * GPLL0 decode are the in-case 1309/1329 files; not duplicated here. */
#define YU_GCC_SE5_RCG_CMD 0x27618u
#define YU_GCC_VOTE_REG 0x62008u

/* Gate 3 (rails): [S] names/ranges/init. RPMh resource names are the
 * qcom,resource-name strings; addresses live in firmware CMD DB (unread),
 * TCS ownership / CXO vote / BCM aux: MISSING. qcom,set=3 all four [S].
 * Interconnect BCM names [M] sm8450 table: DDR SN2/SN0/SH0/MC0+ACV,
 * config CN0 (contains qhs_usb3_0 and both AHB2PHY slaves). Vote values
 * and CMD DB aux: MISSING. Stock has a third usb-ipa path [S] mainline
 * lacks -- unresolved, not silently dropped. */
typedef struct { const char *resource; const char *regulator;
    uint32_t min_uv, max_uv, init_uv; } yu_rail;
extern const yu_rail yu_rails[4]; /* ldob5, ldoc10, smpb10, ldob2 */
extern const char *const yu_bcm_names[6];

/* Gate 5 (VBUS): [S] negative static result -- no vbus/otg/boost
 * regulator, GPIO or property anywhere in Cape base or yudi dtbo; only
 * qcom,pmic-glink (PMIC_RTR_ADSP_APPS, lpass, msm/adsp/charger_pd) with
 * battery-charger + ucsi-glink, and dtbo fragment@25/26 role-switch
 * connector graph. So VBUS has no AP-DT control pin to find; owner
 * candidate is ADSP charger firmware. Whether it runs / supplies VBUS
 * in our boot chain: MISSING, device probe only.
 * Gate 6 (macOS XHCI ABI): no public source; unchanged hard gate. */

enum { /* MISSING bits; any set bit => refusal, 0 steps, 0 writes */
    YU_M_REPEATER_PART_PROTOCOL = 1u<<0,
    YU_M_FSA4480_ROLE           = 1u<<1,
    YU_M_GCC_DEVICE_STATE       = 1u<<2, /* GPLL0 measured, ABL snapshot, ownership */
    YU_M_PHY_FSEL_SELECTION     = 1u<<3,
    YU_M_AHB2PHY_GATE           = 1u<<4,
    YU_M_RPMH_CMDDB_TCS         = 1u<<5,
    YU_M_CXO_VOTE               = 1u<<6,
    YU_M_BCM_AUX_VOTES          = 1u<<7,
    YU_M_SMMU_OWNER_SNAPSHOT    = 1u<<8, /* IDR, SMR snapshot, single owner; SID itself closed */
    YU_M_VBUS_FIRMWARE          = 1u<<9,
    YU_M_XHCI_ABI               = 1u<<10,
    YU_M_PRELOAD_IRQ            = 1u<<11
};
#define YU_M_ALL 0xFFFu

typedef struct { uint32_t evidence; /* bits of YU_M_* actually proven */
                 uint32_t sid, sid_mask; } yu_input;
typedef enum { YU_REFUSED, YU_PLAN_ONLY_NOT_EXECUTABLE, YU_BAD_ARG } yu_result;
typedef struct { yu_result result; uint32_t missing; size_t steps; size_t writes; } yu_plan;

/* Real current state: no runtime evidence at all. */
yu_input yu_real_input(void);
yu_plan yu_evaluate(const yu_input *in);
bool yu_rail_sane(const yu_rail *r);
#endif
