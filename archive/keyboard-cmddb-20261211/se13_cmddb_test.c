#include "se13_cmddb.h"
#include <stdio.h>
#include <string.h>
/* Synthetic MOCK DB only: addrs/units below are invented test values,
 * NOT yudi/Cape board facts (real CMD DB never read). */
static uint8_t db[1024]; static int pass,total;
static void w16(uint8_t*p,unsigned v){p[0]=v;p[1]=v>>8;}
static void w32(uint8_t*p,uint32_t v){for(int i=0;i<4;i++)p[i]=v>>8*i;}
#define T(name,cond) do{total++;int c=(cond);pass+=c; \
  printf("%s %s\n",c?"PASS":"FAIL",name);}while(0)
/* slaves: ARC(3,cnt1 unrelated) then BCM(5). entries from names[] */
static void build(const char **names,int n){
  memset(db,0,sizeof db); w32(db,0x00020001);
  memcpy(db+4,"\xdb\x30\x03\x0c",4);
  uint8_t *r=db+8; w16(r,3); w16(r+2,0); w16(r+4,400); w16(r+6,1); w16(r+8,0x0100);
  memcpy(db+144,"cx0",3); w32(db+144+16,0x30000);
  r=db+24; w16(r,5); w16(r+2,24); w16(r+4,400); w16(r+6,n); w16(r+8,0x0201);
  for(int i=0;i<n;i++){ uint8_t *e=db+144+24+i*24;
    memcpy(e,names[i],strlen(names[i]));
    w32(e+16,0x50000u+0x10u*i); w16(e+20,8); w16(e+22,i*8);
    uint8_t *a=db+144+400+i*8; w32(a,1000+i); w16(a+4,4); a[6]=i; }
}
int main(void){
  const char *all[]={"QUP1","SN2","SN3","SN0","SH0","MC0","ACV","ZZ9"};
  se13_cmddb_set s; uint8_t before[sizeof db];
  build(all,8); memcpy(before,db,sizeof db);
  T("valid collect 7/7, unrelated ignored",
    se13_cmddb_collect(db,sizeof db,&s)==0&&s.n_present==7
    &&s.e[CDB_QUP1].addr==0x50000&&s.e[CDB_ACV].unit==1006
    &&s.db_version==0x20001&&s.bcm_version==0x201);
  T("snapshot byte-identical after parse (0 writes)",
    !memcmp(before,db,sizeof db));
  T("config UNPROVEN (real state) refused",
    se13_cmddb_ready(&s,CDB_CFG_UNPROVEN)==CDB_E_CFG);
  T("A1 ready",se13_cmddb_ready(&s,CDB_CFG_A1)==0);
  T("A2 ready",se13_cmddb_ready(&s,CDB_CFG_A2)==0);
  const char *nosn3[]={"QUP1","SN2","SN0","SH0","MC0","ACV"};
  build(nosn3,6); se13_cmddb_collect(db,sizeof db,&s);
  T("no SN3: A1 ok, A2 missing",se13_cmddb_ready(&s,CDB_CFG_A1)==0
    &&se13_cmddb_ready(&s,CDB_CFG_A2)==CDB_E_MISSING);
  const char *noqup[]={"SN2","SN3","SN0","SH0","MC0","ACV"};
  build(noqup,6); se13_cmddb_collect(db,sizeof db,&s);
  T("missing QUP1 refused",se13_cmddb_ready(&s,CDB_CFG_A1)==CDB_E_MISSING);
  build(all,8); db[4]^=1;
  T("bad magic",se13_cmddb_collect(db,sizeof db,&s)==CDB_E_MAGIC);
  build(all,8);
  T("truncated header",se13_cmddb_collect(db,100,&s)==CDB_E_BOUNDS);
  T("truncated entries/aux",se13_cmddb_collect(db,300,&s)==CDB_E_BOUNDS);
  build(all,8); w16(db+24+2,60000);
  T("header_offset OOB",se13_cmddb_collect(db,sizeof db,&s)==CDB_E_BOUNDS);
  build(all,8); w16(db+24+6,0xFFFF);
  T("cnt overflow/OOB",se13_cmddb_collect(db,sizeof db,&s)==CDB_E_BOUNDS);
  const char *dup[]={"QUP1","QUP1"};
  build(dup,2);
  T("duplicate name",se13_cmddb_collect(db,sizeof db,&s)==CDB_E_DUP);
  build(all,8); w16(db+144+24+20,4);
  T("aux len 4 (upstream would accept)",se13_cmddb_collect(db,sizeof db,&s)==CDB_E_AUX);
  build(all,8); w32(db+144+400,0);
  T("unit 0",se13_cmddb_collect(db,sizeof db,&s)==CDB_E_AUX);
  build(all,8); w32(db+144+24+16,0x40000);
  T("addr slave bits != BCM",se13_cmddb_collect(db,sizeof db,&s)==CDB_E_SLAVE);
  build(all,8); w16(db+24,4);
  T("keyboard name under VRM slave",se13_cmddb_collect(db,sizeof db,&s)==CDB_E_SLAVE);
  build(all,8); w16(db+8,9);
  T("unknown slave id",se13_cmddb_collect(db,sizeof db,&s)==CDB_E_SLAVE);
  T("null arg",se13_cmddb_collect(0,0,&s)==CDB_E_ARG
    &&se13_cmddb_ready(0,CDB_CFG_A1)==CDB_E_ARG);
  build(all,8); w16(db+144+24+22,60000);
  T("aux offset OOB",se13_cmddb_collect(db,sizeof db,&s)==CDB_E_BOUNDS);
  printf("%d/%d\n",pass,total); return pass!=total;
}
