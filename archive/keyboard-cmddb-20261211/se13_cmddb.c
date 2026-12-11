#include "se13_cmddb.h"
#include <string.h>
const char *const se13_cmddb_names[CDB_N] =
  { "QUP1","SN2","SN3","SN0","SH0","MC0","ACV" };
#define HDR 144u            /* offsetof(cmd_db_header,data) */
#define RSC(i) (8u+16u*(i)) /* rsc_hdr[i] */
#define ENT 24u
static uint16_t r16(const uint8_t*p){return (uint16_t)(p[0]|p[1]<<8);}
static uint32_t r32(const uint8_t*p){return (uint32_t)p[0]|(uint32_t)p[1]<<8
  |(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
static int fits(size_t len,size_t off,size_t n){return off<=len&&n<=len-off;}

int se13_cmddb_collect(const uint8_t *db,size_t len,se13_cmddb_set *out){
  static const uint8_t magic[4]={0xdb,0x30,0x03,0x0c};
  if(!db||!out) return CDB_E_ARG;
  memset(out,0,sizeof *out);
  if(!fits(len,0,HDR)) return CDB_E_BOUNDS;
  if(memcmp(db+4,magic,4)) return CDB_E_MAGIC;
  out->db_version=r32(db);
  for(int i=0;i<8;i++){
    const uint8_t *r=db+RSC(i); uint16_t slv=r16(r);
    if(!slv) break;                       /* upstream: 0 ends list */
    if(slv<3||slv>5) return CDB_E_SLAVE;  /* ARC/VRM/BCM only */
    uint32_t ho=r16(r+2),dof=r16(r+4),cnt=r16(r+6);
    if(slv==5) out->bcm_version=r16(r+8);
    if(!fits(len,HDR+ho,(size_t)cnt*ENT)) return CDB_E_BOUNDS;
    for(uint32_t j=0;j<cnt;j++){
      const uint8_t *e=db+HDR+ho+j*ENT; int k=-1;
      for(int n=0;n<CDB_N;n++){ char q[8]={0};
        memcpy(q,se13_cmddb_names[n],strlen(se13_cmddb_names[n]));
        if(!memcmp(e,q,8)) k=n; }
      if(k<0) continue;                   /* other resources: ignore */
      if(slv!=5) return CDB_E_SLAVE;      /* keyboard BCMs must be BCM */
      if(out->e[k].present) return CDB_E_DUP;
      uint32_t addr=r32(e+16); uint16_t alen=r16(e+20),aoff=r16(e+22);
      if(!addr||((addr>>16)&7)!=5) return CDB_E_SLAVE;
      if(alen<8) return CDB_E_AUX;        /* upstream only rejects 0 */
      if(!fits(len,HDR+dof+aoff,alen)) return CDB_E_BOUNDS;
      const uint8_t *a=db+HDR+dof+aoff;
      if(!r32(a)) return CDB_E_AUX;       /* unit is a divisor */
      out->e[k]=(se13_cmddb_ent){1,addr,r32(a),r16(a+4),a[6],
        (uint8_t)(alen>255?255:alen)};
      out->n_present++;
    }
  }
  return CDB_OK;
}
int se13_cmddb_ready(const se13_cmddb_set *s,int config_master){
  if(!s) return CDB_E_ARG;
  if(config_master!=CDB_CFG_A1&&config_master!=CDB_CFG_A2) return CDB_E_CFG;
  static const int always[]={CDB_QUP1,CDB_SN2,CDB_SN0,CDB_SH0,CDB_MC0,CDB_ACV};
  /* SN2 always: DDR chain is aggre1 (icc2 settled), config only adds SN3 */
  for(size_t i=0;i<sizeof always/sizeof*always;i++)
    if(!s->e[always[i]].present) return CDB_E_MISSING;
  if(config_master==CDB_CFG_A2&&!s->e[CDB_SN3].present) return CDB_E_MISSING;
  return CDB_OK;
}
