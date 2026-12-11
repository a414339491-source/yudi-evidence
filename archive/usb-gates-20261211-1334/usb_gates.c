#include "usb_gates.h"
const uint32_t yu_repeater_seq_device[8]={0x40,0x6,0x1,0x7,0x65,0x8,0x3,0xa};
const uint32_t yu_repeater_seq_host[8]  ={0x30,0x6,0x0,0x7,0x64,0x8,0x3,0xa};
/* [S] Cape base regulator nodes; hsphy vdd/vdda12, repeater vdd18/vdd3.
 * hsphy qcom,vdd-voltage-level <0 880000 880000> equals ldob5 init. */
const yu_rail yu_rails[4]={
 {"ldob5","pm8350_l5", 720000, 958000, 880000},
 {"ldoc10","pm8350c_l10",1200000,1304000,1200000},
 {"smpb10","pm8350_s10",1800000,1800000,1800000},
 {"ldob2","pm8350_l2",2700000,3300000,3072000}};
const char *const yu_bcm_names[6]={"SN2","SN0","SH0","MC0","ACV","CN0"};
bool yu_rail_sane(const yu_rail *r){
    return r && r->resource && r->min_uv && r->min_uv<=r->init_uv && r->init_uv<=r->max_uv;
}
yu_input yu_real_input(void){ yu_input i={0,YU_USB_SID,YU_USB_SID_MASK}; return i; }
yu_plan yu_evaluate(const yu_input *in){
    yu_plan p={YU_REFUSED,YU_M_ALL,0,0};
    if(!in){ p.result=YU_BAD_ARG; return p; }
    if(in->evidence & ~YU_M_ALL){ p.result=YU_BAD_ARG; return p; }
    /* Static SID is closed; any other SID (incl. SM8550 0x40) is a hard
     * refusal regardless of claimed evidence. */
    if(in->sid!=YU_USB_SID || in->sid_mask!=YU_USB_SID_MASK) return p;
    for(size_t i=0;i<4;i++) if(!yu_rail_sane(&yu_rails[i])) return p;
    p.missing = YU_M_ALL & ~in->evidence;
    if(p.missing) return p;
    /* Synthetic full evidence only: still plan-only, never executable,
     * writes stay 0 by construction (no write path exists). */
    p.result=YU_PLAN_ONLY_NOT_EXECUTABLE; p.steps=6; p.writes=0; return p;
}
