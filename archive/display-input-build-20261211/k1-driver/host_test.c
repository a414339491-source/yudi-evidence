#include "yudi_keyboard_board.h"
#include "yudi_keyboard_core.h"
#include "geni_i2c_poll.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct { uint32_t txlen,rxlen,cmd,tx[32]; int ntx,rxpos; uint8_t rx[68]; } Fake;
static uint32_t rd(void*c,uint32_t r){ Fake*f=c;
  if(r==GENI_STATUS) return 0;
  if(r==GENI_RX_FIFOn){ uint32_t w=0; for(int j=0;j<4;j++){ int i=f->rxpos++; if(i<68) w|=(uint32_t)f->rx[i]<<(8*j);} return w; }
  return 0; }
static void wr(void*c,uint32_t r,uint32_t v){ Fake*f=c;
  if(r==GENI_I2C_TX_TRANS_LEN)f->txlen=v; else if(r==GENI_I2C_RX_TRANS_LEN)f->rxlen=v;
  else if(r==GENI_M_CMD0)f->cmd=v; else if(r==GENI_TX_FIFOn&&f->ntx<32)f->tx[f->ntx++]=v; }
int main(void){
  assert(YK_GPIO_IRQ==50&&YK_GPIO_RESET==83&&YK_GPIO_STATUS==46&&YK_GPIO_SLEEP==42);
  assert(YK_I2C_ADDR_7BIT==0x4c);
  Fake f; memset(&f,0,sizeof f);
  f.rx[0]=0x57; f.rx[3]=YK_REPORT_KEYBOARD; f.rx[4]=0x02; f.rx[6]=0x04; /* candidate: shift + 'a' usage */
  GeniI2cPoll g={&f,rd,wr,0,1000};
  uint8_t reg=YK_REG_READ, frame[68];
  assert(geni_i2c_poll_write_read(&g,YK_I2C_ADDR_7BIT,&reg,1,frame,68)==0);
  assert(f.txlen==1&&f.rxlen==68&&f.cmd==((3u<<27)|(0x4cu<<9))&&f.tx[0]==0x4c);
  YkFrame out;
  assert(yk_parse_frame_candidate(frame,0,&out)==YK_E_UNVERIFIED); /* production gate */
  assert(yk_parse_frame_candidate(frame,1,&out)==0&&out.report_id==5&&out.length==9&&out.report[1]==0x02&&out.report[3]==0x04);
  frame[3]=0x19; assert(yk_parse_frame_candidate(frame,1,&out)==0&&out.length==21);
  frame[3]=0x22; assert(yk_parse_frame_candidate(frame,1,&out)==0&&out.is_vendor);
  frame[0]=0; assert(yk_parse_frame_candidate(frame,1,&out)==YK_E_FRAME);
  uint8_t k[9],c[3],t[21]; yk_release_reports(k,c,t);
  assert(k[0]==5&&c[0]==6&&t[0]==0x19&&k[1]==0&&t[1]==0);
  assert(yk_load_firmware(0,0)==YK_E_FIRMWARE_MISSING);
  uint8_t rom[2]={YK_REG_WRITE,YK_ROM_ID};
  assert(geni_i2c_poll_write(&g,0x4c,rom,2)==0&&f.cmd==((1u<<27)|(0x4cu<<9)));
  puts("PASS k1 host: stock pins, GENI cmd encoding, fake-I2C frame read, candidate report conversion, gates");
  return 0;
}
