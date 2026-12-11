/* SPDX-License-Identifier: BSD-2-Clause-Patent */
/* Self-written from the protocol facts cited in yudi_keyboard.h. */
#include "yudi_keyboard.h"

static uint32_t rd_le32(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static void wr_le16(uint8_t *p, uint32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static void wr_le32(uint8_t *p, uint32_t v) { wr_le16(p, v); wr_le16(p + 2, v >> 16); }
static void wr_be32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16);
    p[2] = (uint8_t)(v >> 8);  p[3] = (uint8_t)v;
}
static void clear(uint8_t *p, uint32_t n) { while (n--) *p++ = 0; }
static int16_t sign12(uint32_t v)
{
    v &= 0xfffu;
    return (int16_t)((v & 0x800u) ? (int32_t)v - 0x1000 : (int32_t)v);
}

uint8_t yk_sum8(const uint8_t *p, uint32_t n)
{
    uint32_t s = 0;
    while (n--) s += *p++;
    return (uint8_t)s;
}

uint32_t yk_sum32le(const uint8_t *p, uint32_t n)
{
    uint32_t s = 0;
    for (uint32_t i = 0; i < n; i += 4) {
        uint32_t w = 0;
        for (uint32_t k = 0; k < 4 && i + k < n; k++)
            w |= (uint32_t)p[i + k] << (8 * k);
        s += w;
    }
    return s;
}

uint32_t yk_control(uint8_t out[1 + YK_COMMAND_BYTES], uint8_t cmd,
                    const uint8_t *payload, uint8_t len)
{
    if (len > YK_COMMAND_BYTES - 9u || (len && !payload)) return 0;
    uint8_t *f = out + 1;
    out[0] = YK_REG_WRITE;
    clear(f, YK_COMMAND_BYTES);
    f[0] = 0x32; f[2] = 0x4e; f[3] = 0x31; f[4] = 0x80; f[5] = 0x38;
    f[6] = cmd; f[7] = len;
    for (uint32_t i = 0; i < len; i++) f[8 + i] = payload[i];
    f[8 + len] = yk_sum8(f + 2, 6u + len);   /* sum over f[2..7+len] */
    return 1 + YK_COMMAND_BYTES;
}

int yk_image_check(const uint8_t *image, uint32_t size, uint32_t *code_size)
{
    static const char magic[7] = {'N','A','N','O',' ','I','C'};
    if (!image || size < YK_IMAGE_MIN) return -1;
    const uint8_t *h = image + YK_IMAGE_HEADER;
    for (unsigned i = 0; i < 7; i++)
        if (h[i] != (uint8_t)magic[i]) return -2;
    uint32_t code = rd_le32(h + 48);
    if (!code || code > size - YK_IMAGE_CODE) return -3;
    uint32_t s = 0;
    for (uint32_t i = 0; i < code; i++) s += image[YK_IMAGE_CODE + i];
    if (s != rd_le32(h + 52)) return -4;
    if (code_size) *code_size = code;
    return 0;
}

uint32_t yk_header_command(uint8_t out[1 + YK_HEADER_COMMAND_BYTES],
                           const uint8_t *image, uint32_t code_size)
{
    const uint8_t *h = image + YK_IMAGE_HEADER;
    uint8_t *c = out + 1;
    out[0] = YK_REG_WRITE;
    clear(c, YK_HEADER_COMMAND_BYTES);
    c[0] = 0x06;
    for (unsigned i = 0; i < 7; i++) c[1 + i] = h[i];
    wr_le16(c + 8, 0x8140);        /* chip id the sheng boot ROM expects */
    wr_le32(c + 10, 0x2345);       /* code source */
    wr_le32(c + 14, 0x40);         /* code destination */
    wr_le32(c + 18, code_size);
    for (unsigned i = 0; i < 4; i++) c[22 + i] = h[21 + i];  /* entry */
    for (unsigned i = 0; i < 4; i++) c[26 + i] = h[25 + i];  /* pid/vid */
    c[30] = h[29]; c[31] = h[30];  /* version */
    wr_le32(c + 53, yk_sum32le(image + YK_IMAGE_CODE, code_size));
    c[64] = yk_sum8(c + 1, 63);
    return 1 + YK_HEADER_COMMAND_BYTES;
}

uint32_t yk_data_command(uint8_t out[1 + YK_DATA_COMMAND_BYTES],
                         const uint8_t *image, uint32_t code_size,
                         uint32_t offset, uint32_t *next)
{
    if (offset >= code_size) return 0;
    uint32_t n = code_size - offset;
    if (n > YK_DATA_CHUNK) n = YK_DATA_CHUNK;
    uint8_t *c = out + 1;
    out[0] = YK_REG_WRITE;
    clear(c, YK_DATA_COMMAND_BYTES);
    c[0] = 0x07;
    wr_be32(c + 1, offset);        /* big-endian here, unlike the header */
    wr_be32(c + 5, n);
    for (uint32_t i = 0; i < n; i++) c[9 + i] = image[YK_IMAGE_CODE + offset + i];
    if (next) *next = offset + n;
    return 1 + YK_DATA_COMMAND_BYTES;
}

int yk_parse(const uint8_t frame[YK_FRAME_BYTES], YkFrame *out)
{
    clear((uint8_t *)out, sizeof *out);
    out->attached = -1;
    out->raw1 = frame[1];
    out->raw2 = frame[2];
    if (frame[0] != 0x57 || !frame[2]) return out->kind = YkInvalid;
    switch (frame[3]) {
    case 0x05: out->report = frame + 3; out->length = YK_KEYBOARD_REPORT;
               return out->kind = YkKeyboard;
    case 0x06: out->report = frame + 3; out->length = YK_CONSUMER_REPORT;
               return out->kind = YkConsumer;
    case 0x19: out->report = frame + 3; out->length = YK_TOUCHPAD_REPORT;
               return out->kind = YkTouchpad;
    case 0x22: case 0x23: case 0x24: break;   /* vendor */
    default: return out->kind = YkOther;
    }
    if (frame[5] != 0x38 || frame[6] != 0x80) return out->kind = YkOther;
    switch (frame[7]) {
    case 0x64:                                  /* accelerometer */
        if (frame[8] != 0x06) return out->kind = YkOther;
        out->x = sign12((uint32_t)frame[10] << 4 | frame[9] >> 4);
        out->y = (int16_t)-sign12((uint32_t)frame[12] << 4 | frame[11] >> 4);
        out->z = (int16_t)-sign12((uint32_t)frame[14] << 4 | frame[13] >> 4);
        return out->kind = YkAccel;
    case 0xa2:                                  /* attach state */
        out->attached = (frame[12] & 3) == 3 ? 1 : (frame[12] & 3) == 0 ? 0 : -1;
        return out->kind = YkAttach;
    case 0x24: return out->kind = YkAuthRequest;
    case 0x31: return out->kind = YkAuthInit;
    case 0x32: return out->kind = YkAuthChallenge;
    default:   return out->kind = YkOther;
    }
}

unsigned yk_touchpad_report(const uint8_t in[YK_TOUCHPAD_REPORT],
                            uint8_t out[YK_TOUCHPAD_REPORT], uint32_t y_max)
{
    unsigned lifted = 0;
    for (uint32_t i = 0; i < YK_TOUCHPAD_REPORT; i++) out[i] = in[i];
    for (uint32_t f = 0; f < YK_TOUCHPAD_FINGERS; f++) {
        uint8_t *p = out + 2 + 6 * f;   /* flags,id,X le16,Y le16 */
        uint32_t y = (uint32_t)p[4] | (uint32_t)p[5] << 8;
        if (y > y_max) y = y_max;
        wr_le16(p + 4, y_max - y);
        if ((p[0] & 1u) && !(p[0] & 4u)) { p[0] &= (uint8_t)~3u; lifted++; }
    }
    return lifted;
}

void yk_release_reports(uint8_t kb[YK_KEYBOARD_REPORT],
                        uint8_t consumer[YK_CONSUMER_REPORT],
                        uint8_t tp[YK_TOUCHPAD_REPORT])
{
    clear(kb, YK_KEYBOARD_REPORT);       kb[0] = 0x05;
    clear(consumer, YK_CONSUMER_REPORT); consumer[0] = 0x06;
    clear(tp, YK_TOUCHPAD_REPORT);       tp[0] = 0x19;
}

int yk_production_ready(const uint8_t *firmware, uint32_t size)
{
    if (!firmware || !size) return -10;              /* firmware missing */
    if (!YK_SE13_BASE_VERIFIED || !YK_SE13_CLOCK_VERIFIED ||
        !YK_FIRMWARE_PRESENT || !YK_CHIP_ID_VERIFIED ||
        !YK_FRAME_LAYOUT_VERIFIED) return -11;       /* gate still closed */
    return yk_image_check(firmware, size, 0);
}
