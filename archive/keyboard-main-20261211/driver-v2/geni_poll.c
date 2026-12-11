/* SPDX-License-Identifier: BSD-2-Clause-Patent */
#include "geni_poll.h"

static uint32_t rd(GeniPoll *g, uint32_t r) { return g->read(g->ctx, r); }
static void wr(GeniPoll *g, uint32_t r, uint32_t v) { g->write(g->ctx, r, v); }

int gp_prepare(GeniPoll *g, void *ctx,
               uint32_t (*r)(void *, uint32_t),
               void (*w)(void *, uint32_t, uint32_t), uint8_t address)
{
    if (!g || !r || !w) return GpErrArg;
    for (unsigned i = 0; i < sizeof *g; i++) ((uint8_t *)g)[i] = 0;
    g->read = r; g->write = w; g->ctx = ctx; g->address = address;
    uint32_t proto = (rd(g, GP_FW_REVISION) >> 8) & 0xffu;
    if (proto != 3u || (rd(g, GP_IF_DISABLE) & 1u) ||
        !(rd(g, GP_CLK_CFG) & 1u) || !rd(g, GP_SCL_COUNTERS))
        return GpErrNotReady;
    wr(g, GP_DMA_MODE, 0);
    wr(g, GP_TX_PACK0, 0x7f8feu); wr(g, GP_TX_PACK1, 0xffefeu);
    wr(g, GP_RX_PACK0, 0x7f8feu); wr(g, GP_RX_PACK1, 0xffefeu);
    wr(g, GP_BYTE_GRAN, 0);
    wr(g, GP_TX_WATERMARK, 0);
    g->tx_words = (rd(g, GP_HW_PARAM_0) >> 16) & 0x3fu;
    g->rx_words = (rd(g, GP_HW_PARAM_1) >> 16) & 0x3fu;
    if (!g->tx_words) g->tx_words = 16;
    if (!g->rx_words) g->rx_words = 16;
    wr(g, GP_M_IRQ_CLEAR, 0xffffffffu);
    wr(g, GP_M_IRQ_EN, GP_IRQ_WANTED);
    wr(g, GP_SE_IRQ_EN, rd(g, GP_SE_IRQ_EN) | (1u << 2));
    return GpOk;
}

static uint32_t take_status(GeniPoll *g)
{
    uint32_t s = rd(g, GP_M_IRQ_STATUS);
    if (s) wr(g, GP_M_IRQ_CLEAR, s);
    if (s) g->last_status = s;
    return s;
}

static int give_up(GeniPoll *g, uint32_t max_polls)
{
    wr(g, GP_TX_WATERMARK, 0);
    wr(g, GP_M_CMD_CTRL, 1u << 2);                 /* cancel */
    for (uint32_t i = 0; i < max_polls; i++)
        if (take_status(g) & GP_CANCELLED) return GpErrTimeout;
    wr(g, GP_M_CMD_CTRL, 1u << 1);                 /* abort */
    for (uint32_t i = 0; i < max_polls; i++)
        if (take_status(g) & GP_ABORTED) break;
    return GpErrTimeout;
}

/* One write command; hold=1 keeps the stop condition for a following read. */
static int write_phase(GeniPoll *g, const uint8_t *bytes, uint32_t len,
                       int hold, uint32_t max_polls)
{
    uint32_t sent = 0;
    wr(g, GP_TX_LEN, len);
    wr(g, GP_M_CMD0, (1u << 27) | (uint32_t)g->address << 9 |
                     (hold ? (1u << 2) : 0u));    /* op WRITE, addr, stretch */
    wr(g, GP_TX_WATERMARK, 1);
    for (uint32_t i = 0; i < max_polls; i++) {
        uint32_t s = take_status(g);
        if (s & GP_ERRORS) { wr(g, GP_TX_WATERMARK, 0); return GpErrBus; }
        if (s & GP_TX_WM) {
            uint32_t used = rd(g, GP_TX_FIFO_STATUS) & 0x0fffffffu;
            uint32_t room = used < g->tx_words ? g->tx_words - used : 0;
            while (room && sent < len) {
                uint32_t word = 0;
                for (unsigned k = 0; k < 4 && sent < len; k++)
                    word |= (uint32_t)bytes[sent++] << (8 * k);
                wr(g, GP_TX_FIFO, word);
                room--;
            }
            if (sent == len) wr(g, GP_TX_WATERMARK, 0);
        }
        if (s & GP_DONE) {
            wr(g, GP_TX_WATERMARK, 0);
            return sent == len ? GpOk : GpErrState;
        }
    }
    return give_up(g, max_polls);
}

int gp_write(GeniPoll *g, const uint8_t *bytes, uint32_t len, uint32_t max_polls)
{
    if (!g || !bytes || !len || !max_polls) return GpErrArg;
    return write_phase(g, bytes, len, 0, max_polls);
}

int gp_read(GeniPoll *g, const uint8_t *cmd, uint32_t cmd_len,
            uint8_t *buf, uint32_t len, uint32_t max_polls)
{
    if (!g || !cmd || !cmd_len || cmd_len > 8 || !buf || !len || !max_polls)
        return GpErrArg;
    int rc = write_phase(g, cmd, cmd_len, 1, max_polls);
    if (rc) return rc;
    wr(g, GP_RX_WATERMARK, g->rx_words > 1 ? g->rx_words - 1 : 1);
    wr(g, GP_RX_RFR_WATERMARK, g->rx_words);
    wr(g, GP_M_IRQ_EN, GP_IRQ_WANTED | GP_RX_WM | GP_RX_LAST);
    wr(g, GP_RX_LEN, len);
    wr(g, GP_M_CMD0, (2u << 27) | (uint32_t)g->address << 9);  /* op READ */
    uint32_t got = 0;
    rc = GpErrTimeout;
    for (uint32_t i = 0; i < max_polls; i++) {
        uint32_t s = take_status(g);
        if (s & GP_ERRORS) { rc = GpErrBus; break; }
        if (s & (GP_RX_WM | GP_RX_LAST | GP_DONE)) {
            for (uint32_t n = rd(g, GP_RX_FIFO_STATUS) & 0x01ffffffu; n; n--) {
                uint32_t word = rd(g, GP_RX_FIFO);
                for (unsigned k = 0; k < 4 && got < len; k++)
                    buf[got++] = (uint8_t)(word >> (8 * k));
            }
        }
        if (s & GP_DONE) { rc = got == len ? GpOk : GpErrShort; break; }
        if (i + 1 == max_polls) rc = give_up(g, max_polls);
    }
    wr(g, GP_M_IRQ_EN, GP_IRQ_WANTED);
    return rc;
}
