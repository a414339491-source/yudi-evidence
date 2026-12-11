/* SPDX-License-Identifier: BSD-2-Clause-Patent */
/* Qualcomm GENI I2C, bounded polling core, self-written 2026-12-11 from
 * the register facts in the public sheng GeniI2c.{h,c}
 * (UniXNU/UniXNU-sheng @2f02cb9, BSD-2-Clause-Patent), consistent with
 * public Linux i2c-qcom-geni. FIFO mode only, no DMA. Fails closed if the
 * engine is not already running I2C firmware with clock+timing set:
 * SE13 clock/firmware bring-up on yudi is NOT solved by this file. */
#ifndef GENI_POLL_H
#define GENI_POLL_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

#define GP_CLK_CFG 0x48u
#define GP_IF_DISABLE 0x64u
#define GP_FW_REVISION 0x68u
#define GP_BYTE_GRAN 0x254u
#define GP_DMA_MODE 0x258u
#define GP_TX_PACK0 0x260u
#define GP_TX_PACK1 0x264u
#define GP_TX_LEN 0x26cu
#define GP_RX_LEN 0x270u
#define GP_SCL_COUNTERS 0x278u
#define GP_RX_PACK0 0x284u
#define GP_RX_PACK1 0x288u
#define GP_M_CMD0 0x600u
#define GP_M_CMD_CTRL 0x604u
#define GP_M_IRQ_STATUS 0x610u
#define GP_M_IRQ_EN 0x614u
#define GP_M_IRQ_CLEAR 0x618u
#define GP_TX_FIFO 0x700u
#define GP_RX_FIFO 0x780u
#define GP_TX_FIFO_STATUS 0x800u
#define GP_RX_FIFO_STATUS 0x804u
#define GP_TX_WATERMARK 0x80cu
#define GP_RX_WATERMARK 0x810u
#define GP_RX_RFR_WATERMARK 0x814u
#define GP_SE_IRQ_EN 0xe1cu
#define GP_HW_PARAM_0 0xe24u
#define GP_HW_PARAM_1 0xe28u

#define GP_DONE (1u << 0)
#define GP_ERRORS ((1u<<1)|(1u<<2)|(1u<<3)|(0x3fu<<9))
#define GP_CANCELLED (1u << 4)
#define GP_ABORTED (1u << 5)
#define GP_RX_WM (1u << 26)
#define GP_RX_LAST (1u << 27)
#define GP_TX_WM (1u << 30)
#define GP_IRQ_WANTED (GP_DONE|GP_ERRORS|GP_CANCELLED|GP_ABORTED|GP_TX_WM)

enum { GpOk = 0, GpErrArg = -1, GpErrNotReady = -2, GpErrBus = -3,
       GpErrTimeout = -4, GpErrState = -5, GpErrShort = -6 };

typedef struct {
    uint32_t (*read)(void *ctx, uint32_t reg);
    void (*write)(void *ctx, uint32_t reg, uint32_t value);
    void *ctx;
    uint8_t address;
    uint32_t tx_words, rx_words;   /* FIFO depths */
    uint32_t last_status;
} GeniPoll;

/* Check I2C firmware (proto 3), interface enabled, clock on, SCL counters
 * set; then FIFO 8-bit packing. GpErrNotReady otherwise -- do not proceed. */
int gp_prepare(GeniPoll *g, void *ctx,
               uint32_t (*rd)(void *, uint32_t),
               void (*wr)(void *, uint32_t, uint32_t), uint8_t address);
/* Bounded transfers: at most max_polls status reads per phase; on expiry
 * the command is cancelled, then aborted, then reported as timeout. */
int gp_write(GeniPoll *g, const uint8_t *bytes, uint32_t len, uint32_t max_polls);
int gp_read(GeniPoll *g, const uint8_t *cmd, uint32_t cmd_len,
            uint8_t *buf, uint32_t len, uint32_t max_polls);

#ifdef __cplusplus
}
#endif
#endif
