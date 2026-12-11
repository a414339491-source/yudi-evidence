#include "usb_clock.h"
#include <stdio.h>
#include <string.h>
/* Synthetic mock only: every "confirmed"/frequency input below is invented
 * test data, not a board measurement. */
typedef struct { uint32_t a[64],v[64]; int n,reads,writes; uint32_t wlog[64];
  uint32_t stuck; int gdsc_stuck; } mock;
static uint32_t *slot(mock*m,uint32_t a){ for(int i=0;i<m->n;i++) if(m->a[i]==a) return &m->v[i];
  m->a[m->n]=a; m->v[m->n]=0; return &m->v[m->n++]; }
static uint32_t mrd(void*c,uint32_t a){ mock*m=c; m->reads++; uint32_t *p=slot(m,a),o=a-USB_GCC_BASE;
  if((o==USB_RCG_MASTER_CMD||o==USB_RCG_MOCK_CMD)&&o!=m->stuck) *p&=~1u; /* update done */
  if(o==USB_GDSC&&!(*p&1u)&&!m->gdsc_stuck) *p|=1u<<31;
  if((*p&1u)&&o!=m->stuck&&(o==USB_CLKREF_EN||(o>=0x49018u&&o<=0x49088u))) *p&=~(1u<<31);
  return *p; }
static void mwr(void*c,uint32_t a,uint32_t v){ mock*m=c; m->wlog[m->writes++]=a-USB_GCC_BASE; *slot(m,a)=v; }
static void mud(void*c,unsigned u){(void)c;(void)u;}
static void fresh(mock*m){ memset(m,0,sizeof *m);
  *slot(m,USB_GCC_BASE+USB_GDSC)=(2u<<20)|(8u<<16)|(2u<<12)|1u; /* waits+collapsed */
  uint32_t b[]={USB_CLKREF_EN,USB_CBCR_SLEEP,USB_CBCR_MOCK_UTMI,USB_CBCR_CFG_NOC,USB_CBCR_AGGRE,USB_CBCR_MASTER};
  for(int i=0;i<6;i++) *slot(m,USB_GCC_BASE+b[i])=1u<<31;
  *slot(m,USB_GCC_BASE+USB_MOCK_POSTDIV)=3; }
static usb_clock_inputs full(void){ usb_clock_inputs in={1,1,1,600000000u,300000000u,
  19200000u,19200000u,1,200000000u}; return in; }
static int fails; static void ck(const char*s,int ok){ printf("%s %s\n",s,ok?"PASS":"FAIL"); if(!ok)fails++; }
int main(void){ mock m; usb_clock_io io={&m,mrd,mwr,mud}; usb_clock_result r; usb_clock_inputs in;
  /* each hard gate: refusal with zero reads and zero writes */
  const char *names[]={"rails/RPMh","CXO","GPLL0","FSEL ref","repeater"};
  for(int k=0;k<5;k++){ fresh(&m); in=full();
    if(k==0) in.rails_rpmh_confirmed=0;
    if(k==1) in.cxo_vote_confirmed=0;
    if(k==2) in.gpll0_main_hz=0;
    if(k==3) in.phy_ref_hz=0;
    if(k==4) in.repeater_ready=0;
    int e=usb_clock_bringup(&io,&in,&r); char b[80];
    snprintf(b,sizeof b,"missing %s: refuse, 0 reads 0 writes",names[k]);
    ck(b,e<0&&!m.reads&&!m.writes); }
  fresh(&m); in=full(); in.gpll0_main_hz=599000000u;
  ck("measured GPLL0 off-table: refuse, 0 MMIO",usb_clock_bringup(&io,&in,&r)==USB_CLK_E_RATE&&!m.reads&&!m.writes);
  fresh(&m); in=full(); in.master_hz=240000000u;
  ck("240M non-stock row: refuse",usb_clock_bringup(&io,&in,&r)==USB_CLK_E_RATE&&!m.writes);
  fresh(&m); in=full();
  int e=usb_clock_bringup(&io,&in,&r);
  uint32_t want[]={USB_GDSC,USB_RCG_MASTER_CMD+4,USB_RCG_MASTER_CMD,USB_RCG_MOCK_CMD+4,
    USB_RCG_MOCK_CMD,USB_CLKREF_EN,USB_CBCR_SLEEP,USB_CBCR_MOCK_UTMI,USB_CBCR_CFG_NOC,
    USB_CBCR_AGGRE,USB_CBCR_MASTER};
  ck("synthetic full sequence, exact write order",e==0&&m.writes==11&&!memcmp(m.wlog,want,sizeof want));
  ck("master CFG src1/hid5/hwctl, mock src0/hid1, postdiv raw kept",
     *slot(&m,USB_GCC_BASE+USB_RCG_MASTER_CMD+4)==((1u<<20)|(1u<<8)|5u)&&
     *slot(&m,USB_GCC_BASE+USB_RCG_MOCK_CMD+4)==((1u<<20)|1u)&&r.mock_postdiv_raw==3);
  ck("GDSC wait fields preserved",(*slot(&m,USB_GCC_BASE+USB_GDSC)&0xfff000u)==((2u<<20)|(8u<<16)|(2u<<12)));
  fresh(&m); in=full(); in.master_hz=66666667u;
  ck("HS row EVEN src6/hid8",usb_clock_bringup(&io,&in,&r)==0&&
     *slot(&m,USB_GCC_BASE+USB_RCG_MASTER_CMD+4)==((1u<<20)|(6u<<8)|8u));
  fresh(&m); m.gdsc_stuck=1; in=full();
  ck("GDSC timeout: stop, no clock writes",usb_clock_bringup(&io,&in,&r)==USB_CLK_E_GDSC_TIMEOUT&&m.writes==1);
  fresh(&m); m.stuck=USB_RCG_MASTER_CMD; in=full();
  ck("RCG update timeout: stop",usb_clock_bringup(&io,&in,&r)==USB_CLK_E_RCG_TIMEOUT&&m.writes==3);
  fresh(&m); m.stuck=USB_CBCR_MASTER; in=full();
  ck("branch halt timeout: refuse",usb_clock_bringup(&io,&in,&r)==USB_CLK_E_HALT);
  fresh(&m); *slot(&m,USB_GCC_BASE+USB_CBCR_CFG_NOC)|=3u; in=full(); /* already enabled */
  ck("live branch (unknown ABL state): refuse 0 writes",usb_clock_bringup(&io,&in,&r)==USB_CLK_E_BUSY&&!m.writes);
  fresh(&m); *slot(&m,USB_GCC_BASE+USB_GDSC)|=2u; in=full();
  ck("GDSC HW-control mode: refuse 0 writes",usb_clock_bringup(&io,&in,&r)==USB_CLK_E_GDSC_MODE&&!m.writes);
  fresh(&m); *slot(&m,USB_GCC_BASE+USB_CBCR_CFG_NOC)|=2u; /* HWCG, halt stays off */
  *slot(&m,USB_GCC_BASE+USB_CBCR_AGGRE)|=2u; m.stuck=USB_CBCR_CFG_NOC; in=full();
  ck("HWCG fabric branches skip halt",usb_clock_bringup(&io,&in,&r)==0);
  printf(fails?"FAILURES %d\n":"ALL 17/17\n",fails); return !!fails; }
