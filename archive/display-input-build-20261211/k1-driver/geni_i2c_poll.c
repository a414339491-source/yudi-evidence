#include "geni_i2c_poll.h"
static int wait_idle(const GeniI2cPoll*g){
  for(uint32_t i=0;i<g->timeout_polls;i++){
    if(!(g->rd32(g->ctx,GENI_STATUS)&GENI_STATUS_M_ACTIVE)) return 0;
    if(g->delay_us) g->delay_us(g->ctx,10);
  }
  return -2; /* timeout: caller must abort/recover per Linux, not retry blindly */
}
static void feed_tx(const GeniI2cPoll*g,const uint8_t*p,size_t n){
  /* CANDIDATE 4-byte LE packing; real packing cfg/watermark = PROBE. */
  for(size_t i=0;i<n;i+=4){ uint32_t w=0;
    for(size_t j=0;j<4&&i+j<n;j++) w|=(uint32_t)p[i+j]<<(8*j);
    g->wr32(g->ctx,GENI_TX_FIFOn,w); }
}
int geni_i2c_poll_write(const GeniI2cPoll*g,uint32_t a,const uint8_t*p,size_t n){
  if(!g||!g->rd32||!g->wr32||!p||!n||!g->timeout_polls) return -1;
  if(wait_idle(g)) return -2;
  g->wr32(g->ctx,GENI_I2C_TX_TRANS_LEN,(uint32_t)n);
  g->wr32(g->ctx,GENI_M_CMD0,geni_i2c_cmd(GENI_I2C_WRITE,a));
  feed_tx(g,p,n);
  return wait_idle(g);
}
int geni_i2c_poll_write_read(const GeniI2cPoll*g,uint32_t a,const uint8_t*p,size_t n,uint8_t*out,size_t m){
  if(!g||!g->rd32||!g->wr32||!p||!n||!out||!m||!g->timeout_polls) return -1;
  if(wait_idle(g)) return -2;
  g->wr32(g->ctx,GENI_I2C_TX_TRANS_LEN,(uint32_t)n);
  g->wr32(g->ctx,GENI_I2C_RX_TRANS_LEN,(uint32_t)m);
  g->wr32(g->ctx,GENI_M_CMD0,geni_i2c_cmd(GENI_I2C_WRITE_READ,a));
  feed_tx(g,p,n);
  if(wait_idle(g)) return -2;
  for(size_t i=0;i<m;i+=4){ uint32_t w=g->rd32(g->ctx,GENI_RX_FIFOn);
    for(size_t j=0;j<4&&i+j<m;j++) out[i+j]=(uint8_t)(w>>(8*j)); }
  return 0;
}
