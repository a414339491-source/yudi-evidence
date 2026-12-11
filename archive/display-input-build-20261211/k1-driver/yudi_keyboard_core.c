#include "yudi_keyboard_core.h"
#include <string.h>
int yk_parse_frame_candidate(const uint8_t f[YK_FRAME_BYTES],int allow,YkFrame*out){
  if(!f||!out) return YK_E_ARG;
  if(!allow && !YK_FRAME_LAYOUT_VERIFIED) return YK_E_UNVERIFIED;
  if(f[0]!=0x57u) return YK_E_FRAME;
  memset(out,0,sizeof *out); out->report_id=f[3]; out->report=f+3;
  switch(f[3]){
    case YK_REPORT_KEYBOARD: out->length=YK_KBD_REPORT_BYTES; break;
    case YK_REPORT_CONSUMER: out->length=YK_CONSUMER_REPORT_BYTES; break;
    case YK_REPORT_TOUCHPAD: out->length=YK_TOUCHPAD_REPORT_BYTES; break;
    case 0x22: case 0x23: case 0x24: out->is_vendor=1; out->length=0; break; /* attach/accel/auth: layout PROBE */
    default: return YK_E_FRAME;
  }
  if(3u+out->length>YK_FRAME_BYTES) return YK_E_FRAME;
  return YK_OK;
}
void yk_release_reports(uint8_t k[YK_KBD_REPORT_BYTES],uint8_t c[YK_CONSUMER_REPORT_BYTES],uint8_t t[YK_TOUCHPAD_REPORT_BYTES]){
  memset(k,0,YK_KBD_REPORT_BYTES); k[0]=YK_REPORT_KEYBOARD;
  memset(c,0,YK_CONSUMER_REPORT_BYTES); c[0]=YK_REPORT_CONSUMER;
  memset(t,0,YK_TOUCHPAD_REPORT_BYTES); t[0]=YK_REPORT_TOUCHPAD;
}
int yk_load_firmware(const uint8_t*image,size_t size){
  (void)image; (void)size; return YK_E_FIRMWARE_MISSING;
}
