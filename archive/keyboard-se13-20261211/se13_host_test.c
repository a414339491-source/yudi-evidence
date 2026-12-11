#include "se13_clock.h"
#include <stdio.h>
#include <string.h>
#include <assert.h>
typedef struct{uint32_t a[64],v[64];int n,writes;} M;
static uint32_t rd(void*c,uint32_t a){M*m=c;for(int i=0;i<m->n;i++)if(m->a[i]==a)return m->v[i];return 0;}
static void wr(void*c,uint32_t a,uint32_t v){M*m=c;m->writes++;
 if(a==SE13_GCC_BASE+SE13_RCG_CMD) v&=~1u; /* HW clears UPDATE */
 for(int i=0;i<m->n;i++)if(m->a[i]==a){m->v[i]=v;return;}
 m->a[m->n]=a;m->v[m->n++]=v;}
static void ud(void*c,unsigned u){(void)c;(void)u;}
static void set(M*m,uint32_t a,uint32_t v){int w=m->writes;wr(m,a,v);m->writes=w;}
int main(void){ se13_io io={0,rd,wr,ud}; se13_result o; M m;
 se13_inputs in={0,1,1,1,400000};
 memset(&m,0,sizeof m); io.ctx=&m;
 assert(se13_clock_bringup(&io,&in,&o)==SE13_E_L13C && m.writes==0); puts("L13C missing: hard stop, 0 writes PASS");
 in.l13c_working_uv=3000000; /* mock-only evidenced input, not a board value */
 set(&m,SE13_BASE+SE13_GENI_FW_REVISION_RO,3u<<8);
 assert(se13_clock_bringup(&io,&in,&o)==SE13_OK);
 assert(rd(&m,SE13_GCC_BASE+SE13_RCG_CFG)==(1u|(1u<<20)));
 assert(rd(&m,SE13_GCC_BASE+SE13_VOTE_REG)==(SE13_VOTE_M_AHB|SE13_VOTE_S_AHB|SE13_VOTE_S5));
 assert(rd(&m,SE13_BASE+SE13_GENI_SER_M_CLK_CFG)==((2u<<4)|1u));
 assert(rd(&m,SE13_BASE+SE13_I2C_SCL_COUNTERS)==((5u<<20)|(11u<<10)|22u));
 puts("non-DFS 19.2MHz/400k sequence PASS");
 memset(&m,0,sizeof m); set(&m,SE13_GCC_BASE+SE13_RCG_DFSR,1);
 set(&m,SE13_GCC_BASE+SE13_RCG_PERF(2),1u|(1u<<20));
 set(&m,SE13_BASE+SE13_GENI_FW_REVISION_RO,3u<<8); in.bus_hz=100000;
 assert(se13_clock_bringup(&io,&in,&o)==SE13_OK && o.dfs && o.dfs_level==2);
 assert(rd(&m,SE13_BASE+SE13_GENI_CLK_SEL)==2);
 assert(rd(&m,SE13_BASE+SE13_I2C_SCL_COUNTERS)==((10u<<20)|(12u<<10)|26u));
 puts("DFS level select, no RCG reprogram PASS");
 memset(&m,0,sizeof m); set(&m,SE13_GCC_BASE+SE13_RCG_DFSR,1);
 assert(se13_clock_bringup(&io,&in,&o)==SE13_E_DFS); puts("DFS no 19.2 level: refuse PASS");
 memset(&m,0,sizeof m);
 assert(se13_clock_bringup(&io,&in,&o)==SE13_E_FW); puts("SE fw not I2C: refuse PASS");
 in.qup_core_icc_confirmed=0; memset(&m,0,sizeof m);
 assert(se13_clock_bringup(&io,&in,&o)==SE13_E_ICC && m.writes==0); puts("ICC missing: 0 writes PASS");
 puts("ALL 6/6"); return 0; }
