/* Host mock test for the self-written driver-v2 only. */
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include "yudi_keyboard.h"
#include "geni_poll.h"

typedef struct {
    uint32_t regs[0x1000 / 4], status, tx_len, tx_got, rx_len, rx_pos;
    uint8_t tx[1024], rx[256];
    int silent;
} Mock;

static uint32_t mrd(void *c, uint32_t r)
{
    Mock *m = c;
    if (r == GP_M_IRQ_STATUS) return m->status;
    if (r == GP_TX_FIFO_STATUS) return 0;
    if (r == GP_RX_FIFO_STATUS)
        return (m->rx_len - m->rx_pos + 3) / 4;
    if (r == GP_RX_FIFO) {
        uint32_t w = 0;
        for (unsigned k = 0; k < 4 && m->rx_pos < m->rx_len; k++)
            w |= (uint32_t)m->rx[m->rx_pos++] << (8 * k);
        return w;
    }
    return m->regs[r / 4];
}
static void mwr(void *c, uint32_t r, uint32_t v)
{
    Mock *m = c;
    m->regs[r / 4] = v;
    if (r == GP_M_IRQ_CLEAR) m->status &= ~v;
    else if (r == GP_TX_LEN) { m->tx_len = v; m->tx_got = 0; }
    else if (r == GP_RX_LEN) m->rx_len = v;
    else if (r == GP_M_CMD0 && !m->silent) {
        if ((v >> 27) == 1) m->status |= GP_TX_WM;
        else if ((v >> 27) == 2) { m->rx_pos = 0; m->status |= GP_RX_LAST | GP_DONE; }
    } else if (r == GP_TX_FIFO) {
        for (unsigned k = 0; k < 4 && m->tx_got < m->tx_len; k++)
            m->tx[m->tx_got++] = (uint8_t)(v >> (8 * k));
        if (m->tx_got >= m->tx_len) m->status |= GP_DONE;
    } else if (r == GP_M_CMD_CTRL && (v & 4u)) m->status |= GP_CANCELLED;
}

int main(void)
{
    /* stock board values */
    assert(YK_SE13_BASE == 0xa94000u && YK_SE13_SPI == 358u);
    assert(YK_GPIO_IRQ == 50 && YK_GPIO_RESET == 83 && YK_GPIO_SLEEP == 42);
    assert(YK_DVDD_MIN_UV == 1800000u && YK_VDD_MIN_UV == 2700000u);

    /* control command */
    uint8_t out[67], one = 1;
    assert(yk_control(out, YK_CMD_TOUCHPAD, &one, 1) == 67);
    assert(out[0] == 0x5c && out[1] == 0x32 && out[3] == 0x4e && out[7] == 0x21);
    assert(out[10] == yk_sum8(out + 3, 7));
    assert(yk_control(out, 0x21, out, 58) == 0);

    /* synthetic RAM image */
    static uint8_t img[0xa000];
    uint8_t *h = img + YK_IMAGE_HEADER;
    memcpy(h, "NANO IC", 7);
    uint32_t code = 600, s = 0;
    for (uint32_t i = 0; i < code; i++) { img[YK_IMAGE_CODE + i] = (uint8_t)(i * 7 + 3); s += img[YK_IMAGE_CODE + i]; }
    memcpy(h + 48, &code, 4); memcpy(h + 52, &s, 4); /* host is LE; test only */
    h[21] = 0x11; h[25] = 0x22; h[29] = 5; h[30] = 6;
    uint32_t cs = 0;
    assert(yk_image_check(img, sizeof img, &cs) == 0 && cs == 600);
    img[YK_IMAGE_CODE] ^= 1; assert(yk_image_check(img, sizeof img, 0) == -4);
    img[YK_IMAGE_CODE] ^= 1;
    assert(yk_image_check(img, 100, 0) == -1);
    assert(yk_production_ready(0, 0) == -10);            /* firmware missing */
    assert(yk_production_ready(img, sizeof img) == -11); /* gates closed */

    uint8_t hc[66];
    assert(yk_header_command(hc, img, cs) == 66);
    assert(hc[0] == 0x5c && hc[1] == 0x06 && hc[9] == 0x40 && hc[10] == 0x81);
    assert(hc[65] == yk_sum8(hc + 2, 63));
    uint8_t dc[513]; uint32_t next = 0;
    assert(yk_data_command(dc, img, cs, 0, &next) == 513 && next == 503);
    assert(dc[1] == 0x07 && dc[8] == (503 >> 8) && dc[9] == (503 & 0xff)); /* BE len */
    assert(yk_data_command(dc, img, cs, next, &next) == 513 && next == 600);
    assert(dc[4] == (503 >> 8) && dc[5] == (503 & 0xff));          /* BE offset */
    assert(yk_data_command(dc, img, cs, 600, &next) == 0);

    /* frames */
    uint8_t f[68]; YkFrame p;
    memset(f, 0, sizeof f); f[0] = 0x57; f[2] = 12; f[3] = 0x05; f[5] = 4;
    assert(yk_parse(f, &p) == YkKeyboard && p.length == 9 && p.report[2] == 4);
    f[3] = 0x06; assert(yk_parse(f, &p) == YkConsumer && p.length == 3);
    f[3] = 0x19; assert(yk_parse(f, &p) == YkTouchpad && p.length == 21);
    f[2] = 0;    assert(yk_parse(f, &p) == YkInvalid);
    f[2] = 1; f[0] = 0; assert(yk_parse(f, &p) == YkInvalid);
    memset(f, 0, sizeof f); f[0] = 0x57; f[2] = 9; f[3] = 0x22; f[5] = 0x38; f[6] = 0x80;
    f[7] = 0xa2; f[12] = 3; assert(yk_parse(f, &p) == YkAttach && p.attached == 1);
    f[12] = 0; assert(yk_parse(f, &p) == YkAttach && p.attached == 0);
    f[12] = 1; assert(yk_parse(f, &p) == YkAttach && p.attached == -1);
    f[7] = 0x64; f[8] = 6; f[9] = 0x00; f[10] = 0x10; /* x=+256 */
    assert(yk_parse(f, &p) == YkAccel && p.x == 256);
    f[7] = 0x24; assert(yk_parse(f, &p) == YkAuthRequest);
    f[5] = 0;    assert(yk_parse(f, &p) == YkOther);

    /* touchpad: Y flip with caller-supplied max, palm lift */
    uint8_t tp[21] = {0}, to[21];
    tp[0] = 0x19; tp[2] = 7; tp[6] = 100;              /* finger0 ok, Y=100 */
    tp[8] = 1;                                          /* finger1 palm */
    assert(yk_touchpad_report(tp, to, 1000) == 1);
    assert((to[6] | to[7] << 8) == 900 && (to[8] & 3) == 0);

    uint8_t kb[9], co[3], t2[21];
    yk_release_reports(kb, co, t2);
    assert(kb[0] == 5 && co[0] == 6 && t2[0] == 0x19 && kb[8] == 0);

    /* GENI mock */
    Mock m; memset(&m, 0, sizeof m);
    GeniPoll g;
    assert(gp_prepare(&g, &m, mrd, mwr, 0x4c) == GpErrNotReady);
    m.regs[GP_FW_REVISION / 4] = 3u << 8;
    m.regs[GP_CLK_CFG / 4] = 1;
    m.regs[GP_SCL_COUNTERS / 4] = 0x1234;
    m.regs[GP_HW_PARAM_0 / 4] = 16u << 16;
    m.regs[GP_HW_PARAM_1 / 4] = 16u << 16;
    assert(gp_prepare(&g, &m, mrd, mwr, 0x4c) == GpOk);
    assert(m.regs[GP_TX_PACK0 / 4] == 0x7f8feu && m.regs[GP_DMA_MODE / 4] == 0);
    uint8_t cmd[67]; yk_control(cmd, YK_CMD_BACKLIGHT, &one, 1);
    assert(gp_write(&g, cmd, 67, 100) == GpOk);
    assert(m.tx_got == 67 && !memcmp(m.tx, cmd, 67));
    assert((m.regs[GP_M_CMD0 / 4] >> 9 & 0x7f) == 0x4c);
    for (int i = 0; i < 68; i++) m.rx[i] = (uint8_t)i;
    m.rx[0] = 0x57; m.rx[2] = 5; m.rx[3] = 0x05;
    uint8_t reg = YK_REG_READ, frame[68];
    assert(gp_read(&g, &reg, 1, frame, 68, 100) == GpOk);
    assert(frame[0] == 0x57 && frame[67] == 67);
    assert(yk_parse(frame, &p) == YkKeyboard);
    m.silent = 1;
    assert(gp_write(&g, cmd, 2, 5) == GpErrTimeout);
    printf("PASS driver-v2 host mock\n");
    return 0;
}
