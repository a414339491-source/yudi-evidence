/* GENI I2C polling core (isolated, no DMA/IRQ). Register offsets/opcodes from
 * public Linux i2c-qcom-geni.c + qcom-geni-se.h; clock/DFS/pinctrl/rail setup
 * is board integration (PROBE on SM8475) and is NOT done here.
 * FIFO packing/watermark sequencing is a CANDIDATE: validate against public
 * sheng GeniI2c.h / Linux before any hardware use. */
#pragma once
#include <stdint.h>
#include <stddef.h>
#define GENI_STATUS 0x40u
#define GENI_I2C_TX_TRANS_LEN 0x26cu
#define GENI_I2C_RX_TRANS_LEN 0x270u
#define GENI_I2C_SCL_COUNTERS 0x278u
#define GENI_M_CMD0 0x600u
#define GENI_M_CMD_CTRL 0x604u
#define GENI_M_IRQ_STATUS 0x610u
#define GENI_M_IRQ_CLEAR 0x618u
#define GENI_TX_FIFOn 0x700u
#define GENI_RX_FIFOn 0x780u
#define GENI_TX_FIFO_STATUS 0x800u
#define GENI_RX_FIFO_STATUS 0x804u
#define GENI_STATUS_M_ACTIVE (1u<<0)
#define GENI_I2C_WRITE 0x1u
#define GENI_I2C_READ 0x2u
#define GENI_I2C_WRITE_READ 0x3u
typedef struct {
  void *ctx;
  uint32_t (*rd32)(void*,uint32_t);
  void (*wr32)(void*,uint32_t,uint32_t);
  void (*delay_us)(void*,uint32_t);
  uint32_t timeout_polls; /* bounded, never infinite */
} GeniI2cPoll;
static inline uint32_t geni_i2c_cmd(uint32_t op,uint32_t addr7){
  return (op<<27) | ((addr7&0x7fu)<<9); /* opcode<<27, SLV_ADDR shift 9 (Linux) */
}
int geni_i2c_poll_write(const GeniI2cPoll*,uint32_t addr7,const uint8_t*,size_t);
int geni_i2c_poll_write_read(const GeniI2cPoll*,uint32_t addr7,const uint8_t*,size_t,uint8_t*,size_t);
