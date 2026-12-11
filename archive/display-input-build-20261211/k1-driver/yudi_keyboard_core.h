/* Nanosic candidate codec. Public reference: sheng (Xiaomi Pad 6S Pro, SM8550)
 * WN8030, UniXNU-sheng Wn8030.h (BSD-2-Clause-Patent) + device record.
 * yudi is nanosic,803: same-family CANDIDATE ONLY. Report-at-byte-3, checksum,
 * firmware header/data commands and touchpad geometry are UNVERIFIED for yudi
 * and gated below. No proprietary firmware, no downloaded code executed. */
#pragma once
#include <stdint.h>
#include <stddef.h>
#define YK_REG_WRITE 0x5cu
#define YK_REG_READ  0x4cu
#define YK_FRAME_BYTES 68u
#define YK_CANDIDATE_BOOT_ID 0xc8u
#define YK_ROM_ID 0x04u
#define YK_ROM_STATE 0x05u
#define YK_ROM_VERIFY 0x08u
#define YK_ROM_BOOT 0x09u
#define YK_REPORT_KEYBOARD 0x05u
#define YK_REPORT_CONSUMER 0x06u
#define YK_REPORT_TOUCHPAD 0x19u
#define YK_KBD_REPORT_BYTES 9u
#define YK_CONSUMER_REPORT_BYTES 3u
#define YK_TOUCHPAD_REPORT_BYTES 21u
#define YK_FRAME_LAYOUT_VERIFIED 0
enum { YK_OK=0, YK_E_ARG=-1, YK_E_FRAME=-3, YK_E_FIRMWARE_MISSING=-4, YK_E_UNVERIFIED=-5 };
typedef struct { uint8_t report_id; const uint8_t *report; uint32_t length; int is_vendor; } YkFrame;
/* Candidate parse: frame[0]==0x57, frame[3] names content (public sheng record).
 * Returns YK_E_UNVERIFIED unless caller explicitly opts into candidate layout
 * (host tests / probe capture), so production cannot silently trust it. */
int yk_parse_frame_candidate(const uint8_t frame[YK_FRAME_BYTES], int allow_candidate, YkFrame *out);
void yk_release_reports(uint8_t kbd[YK_KBD_REPORT_BYTES], uint8_t consumer[YK_CONSUMER_REPORT_BYTES],
                        uint8_t touchpad[YK_TOUCHPAD_REPORT_BYTES]);
/* Firmware load intentionally not implemented: yudi MCU image absent and
 * header/data-command codec must be reviewed from public source first. */
int yk_load_firmware(const uint8_t *image, size_t size);
