#include "se13_a1_wiring.h"
#include <stdio.h>
#include <string.h>
/* Host mock only. Every snapshot addr/unit/width/vcd, evidence flag and
 * voltage below is INVENTED TEST DATA, not a yudi board fact. The real
 * CMD DB has never been read and L13C working voltage is unknown. */
static int n,pass;
static void t(const char*name,int ok){n++;pass+=!!ok;
  printf("%s %d %s\n",ok?"PASS":"FAIL",n,name);}
/* Build a CMD DB snapshot with the named BCM entries (mock values). */
static void w16(uint8_t*p,uint32_t v){p[0]=v;p[1]=v>>8;}
static void w32(uint8_t*p,uint32_t v){p[0]=v;p[1]=v>>8;p[2]=v>>16;p[3]=v>>24;}
static size_t build(uint8_t*db,const char*const*names,int cnt){
  memset(db,0,1024); w32(db,7); /* mock db version */
  memcpy(db+4,(uint8_t[]){0xdb,0x30,0x03,0x0c},4);
  uint8_t*r=db+8; w16(r,5); w16(r+2,0); w16(r+4,(uint32_t)cnt*24);
  w16(r+6,(uint32_t)cnt); w16(r+8,3);
  for(int i=0;i<cnt;i++){ uint8_t*e=db+144+i*24;
    memcpy(e,names[i],strlen(names[i]));
    w32(e+16,(5u<<16)|(uint32_t)(0x100+i*0x10)); /* mock addr, slave 5 */
    w16(e+20,8); w16(e+22,(uint32_t)i*8);
    uint8_t*a=db+144+cnt*24+i*8;
    w32(a,1000u+(uint32_t)i); w16(a+4,4); a[6]=(uint8_t)i; }
  return 144u+(size_t)cnt*24+(size_t)cnt*8;
}
typedef struct { int writes; uint32_t last_addr,last_val; } mock;
static uint32_t mrd(void*c,uint32_t a){ (void)c;
  if(a==SE13_BASE+SE13_GENI_FW_REVISION_RO) return 3u<<8; /* proto I2C */
  return 0; /* CBCR on, DFS off, CMD_UPDATE already cleared, IF enabled */
}
static void mwr(void*c,uint32_t a,uint32_t v){ mock*m=c; m->writes++;
  m->last_addr=a; m->last_val=v; }
static void mud(void*c,unsigned u){ (void)c; (void)u; }

int main(void){
  static const char*const six[]={"QUP1","SN2","SN0","SH0","MC0","ACV"};
  static const char*const seven[]={"QUP1","SN2","SN3","SN0","SH0","MC0","ACV"};
  static const char*const a2shape[]={"QUP1","SN3","SN0","SH0","MC0","ACV"};
  uint8_t db[1024],orig[1024]; size_t len=build(db,six,6); memcpy(orig,db,1024);
  se13_a1_inputs in; memset(&in,0,sizeof in);
  in.cmddb_snapshot=db; in.cmddb_len=len; in.bus_hz=400000;
  for(int i=0;i<SE13_ICC_N;i++) in.icc_evidence[i]=SE13_ICC_FIRMWARE_EXISTING;
  se13_a1_plan p;
  t("A1 six, no SN3: plan ok, SN2, 6 BCMs",
    se13_a1_make_plan(&in,&p)==0&&p.n_bcm==6&&!strcmp(p.config_sn_bcm,"SN2")
    &&!p.sn3_present_ignored);
  t("request kbps 1/1/400 avg=peak, no vote value field used",
    p.avg_kbps[0]==1&&p.avg_kbps[1]==1&&p.avg_kbps[2]==400
    &&p.peak_kbps[2]==400);
  t("BCM order/addr/unit copied from mock snapshot",
    !strcmp(p.bcm[0].name,"QUP1")&&!strcmp(p.bcm[1].name,"SN2")
    &&p.bcm[1].addr==((5u<<16)|0x110u)&&p.bcm[1].unit==1001u
    &&!strcmp(p.bcm[5].name,"ACV"));
  t("snapshot byte-identical after plan (0 writes to it)",
    !memcmp(db,orig,1024));
  uint8_t db7[1024]; se13_a1_inputs i7=in;
  i7.cmddb_snapshot=db7; i7.cmddb_len=build(db7,seven,7);
  int r7=se13_a1_make_plan(&i7,&p); int has_sn3=0;
  for(int i=0;i<p.n_bcm;i++) has_sn3|=!strcmp(p.bcm[i].name,"SN3");
  t("SN3 present: ignored, never in plan", r7==0&&p.n_bcm==6
    &&p.sn3_present_ignored&&!has_sn3);
  uint8_t dba[1024]; se13_a1_inputs ia=in;
  ia.cmddb_snapshot=dba; ia.cmddb_len=build(dba,a2shape,6);
  t("A2-shaped snapshot (SN3, no SN2) refused",
    se13_a1_make_plan(&ia,&p)==CDB_E_MISSING);
  static const char*const noqup[]={"SN2","SN0","SH0","MC0","ACV"};
  ia.cmddb_len=build(dba,noqup,5);
  t("missing QUP1 refused", se13_a1_make_plan(&ia,&p)==CDB_E_MISSING);
  static const char*const noacv[]={"QUP1","SN2","SN0","SH0","MC0"};
  ia.cmddb_len=build(dba,noacv,5);
  t("missing ACV refused", se13_a1_make_plan(&ia,&p)==CDB_E_MISSING);
  se13_a1_inputs x=in; x.cmddb_snapshot=NULL; x.cmddb_len=0;
  t("no snapshot (current real state) refused",
    se13_a1_make_plan(&x,&p)==SE13_A1_E_SNAPSHOT&&p.n_bcm==0);
  x=in; x.icc_evidence[SE13_ICC_CORE]=SE13_ICC_NONE;
  t("core evidence NONE refused", se13_a1_make_plan(&x,&p)==SE13_ICC_E_CORE);
  x=in; x.icc_evidence[SE13_ICC_CONFIG]=SE13_ICC_NONE;
  t("config evidence NONE refused",
    se13_a1_make_plan(&x,&p)==SE13_ICC_E_CONFIG);
  x=in; x.icc_evidence[SE13_ICC_DDR]=SE13_ICC_NONE;
  t("ddr evidence NONE refused", se13_a1_make_plan(&x,&p)==SE13_ICC_E_DDR);
  t("config pair A1/A1 only", se13_a1_check_config_pair(
    SE13_ICC_CFG_A1,CDB_CFG_A1)==0);
  t("icc A2 refused", se13_a1_check_config_pair(SE13_ICC_CFG_A2,CDB_CFG_A1)
    ==SE13_A1_E_NOT_A1);
  t("cmddb A2 refused", se13_a1_check_config_pair(SE13_ICC_CFG_A1,CDB_CFG_A2)
    ==SE13_A1_E_NOT_A1);
  t("UNPROVEN refused", se13_a1_check_config_pair(
    SE13_ICC_CFG_UNPROVEN,CDB_CFG_UNPROVEN)==SE13_A1_E_NOT_A1);
  x=in; x.bus_hz=123456;
  t("unevidenced bus rate refused", se13_a1_make_plan(&x,&p)==SE13_ICC_E_ARG);
  x=in; x.bus_hz=100000;
  t("100k mock: ddr request 100 kBps",
    se13_a1_make_plan(&x,&p)==0&&p.avg_kbps[2]==100);
  uint8_t bad[1024]; memcpy(bad,db,1024); bad[4]^=0xff; x=in;
  x.cmddb_snapshot=bad;
  t("bad magic refused", se13_a1_make_plan(&x,&p)==CDB_E_MAGIC);
  t("null args refused", se13_a1_make_plan(NULL,&p)==SE13_A1_E_ARG
    &&se13_a1_make_plan(&in,NULL)==SE13_A1_E_ARG);
  /* Clock chain: count MMIO writes. Mock voltage is test data only,
   * inside the stock DTB constraint range, not a working value. */
  mock m; se13_io io={&m,mrd,mwr,mud}; se13_result res;
  se13_a1_clock_gates g={3000000u,1,1};
  se13_a1_inputs real; memset(&real,0,sizeof real);
  se13_a1_clock_gates greal={0,0,0}; memset(&m,0,sizeof m);
  t("CURRENT REAL STATE: refused, 0 writes",
    se13_a1_clock_bringup(&io,&real,&greal,&p,&res)==SE13_A1_E_SNAPSHOT
    &&m.writes==0);
  memset(&m,0,sizeof m); se13_a1_clock_gates g2=g; g2.l13c_working_uv=0;
  t("L13C missing: refused, 0 writes",
    se13_a1_clock_bringup(&io,&in,&g2,&p,&res)==SE13_E_L13C&&m.writes==0);
  memset(&m,0,sizeof m); g2=g; g2.l13c_working_uv=1800000u;
  t("voltage below stock range: refused, 0 writes",
    se13_a1_clock_bringup(&io,&in,&g2,&p,&res)==SE13_E_L13C&&m.writes==0);
  memset(&m,0,sizeof m); g2=g; g2.rails_on_confirmed=0;
  t("rails unconfirmed: refused, 0 writes",
    se13_a1_clock_bringup(&io,&in,&g2,&p,&res)==SE13_E_RAILS&&m.writes==0);
  memset(&m,0,sizeof m); g2=g; g2.pinctrl_confirmed=0;
  t("pinctrl unconfirmed: refused, 0 writes",
    se13_a1_clock_bringup(&io,&in,&g2,&p,&res)==SE13_E_PIN&&m.writes==0);
  memset(&m,0,sizeof m); x=in; x.icc_evidence[SE13_ICC_CORE]=SE13_ICC_NONE;
  t("no flag bypass: ICC evidence missing, 0 writes despite mock gates",
    se13_a1_clock_bringup(&io,&x,&g,&p,&res)==SE13_ICC_E_CORE&&m.writes==0);
  memset(&m,0,sizeof m);
  int rc=se13_a1_clock_bringup(&io,&in,&g,&p,&res);
  t("full mock chain: clock ok, writes>0, SN2 plan",
    rc==0&&m.writes>0&&!strcmp(p.config_sn_bcm,"SN2"));
  t("ROM id missing: keyboard not usable",
    se13_a1_keyboard_usable(0,0,1)==SE13_A1_E_ROM);
  t("IOHID ABI missing: keyboard not usable",
    se13_a1_keyboard_usable(0,1,0)==SE13_A1_E_ABI);
  t("clock failure propagates",
    se13_a1_keyboard_usable(SE13_E_L13C,1,1)==SE13_E_L13C);
  t("all mock-evidenced: usable gate passes (mock only)",
    se13_a1_keyboard_usable(0,1,1)==0);
  printf("%d/%d PASS\n",pass,n);
  return pass==n?0:1;
}
