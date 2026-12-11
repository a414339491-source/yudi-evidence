#include "yudi_window_source.h"
#include <stdio.h>
#include <string.h>
/* Synthetic host fixture only; never a production provider. */
static uint8_t disk[65536]; static int reads, short_read, missing;
static int describe(void *c,struct yudi_ufs_capability *o){(void)c;
 o->read_only=true;o->disk_number_present=true;o->disk_number=3;
 o->geometry_present=!missing;o->capacity_bytes=sizeof(disk);
 o->lba_bytes=4096;o->max_transfer_bytes=8192;o->target_context_present=true;return 0;}
static int rd(void *c,uint32_t d,uint64_t lba,uint32_t n,uint8_t *o,uint32_t *a){
 (void)c; if(d!=3)return 1; reads++;
 if(short_read){*a=n-1;return 0;}
 memcpy(o,disk+lba*4096,(size_t)n*4096);*a=n;return 0;}
int main(void){
 struct yudi_ufs_provider p={describe,rd,NULL};
 struct yudi_window_source s; uint8_t bounce[4096],buf[8192]; size_t act;
 int total=0,pass=0,before;
 for(size_t i=0;i<sizeof(disk);i++)disk[i]=(uint8_t)(i*7+1);
#define T(x) do{total++; if(x)pass++; else printf("FAIL %d\n",total);}while(0)
 T(yudi_window_source_open(&p,true,8192,16384,40960,4096,bounce,sizeof(bounce),&s)==0);
 struct yudi_read_source r=yudi_window_source_as_read_source(&s);
 T(r.read_exact(r.ctx,8192+100,buf,5000,&act)==0&&act==5000&&!memcmp(buf,disk+8292,5000));
 T(r.read_exact(r.ctx,40960,buf,4096,&act)==0&&!memcmp(buf,disk+40960,4096));
 before=reads; T(r.read_exact(r.ctx,24576,buf,512,&act)==YUDI_UFS_RANGE&&reads==before&&act==0);
 before=reads; T(r.read_exact(r.ctx,24000,buf,1024,&act)==YUDI_UFS_RANGE&&reads==before);
 memset(buf,0xaa,sizeof(buf)); short_read=1;
 T(r.read_exact(r.ctx,8192,buf,8192,&act)==YUDI_UFS_TRANSPORT&&act==0&&buf[0]==0&&buf[8191]==0);
 short_read=0;
 T(yudi_window_source_open(&p,false,8192,16384,40960,4096,bounce,sizeof(bounce),&s)==YUDI_UFS_POLICY);
 T(yudi_window_source_open(&p,true,8192,16384,16384,4096,bounce,sizeof(bounce),&s)==YUDI_UFS_POLICY);
 missing=1;
 T(yudi_window_source_open(&p,true,8192,16384,40960,4096,bounce,sizeof(bounce),&s)==YUDI_UFS_MISSING);
 printf("TOTAL=%d PASS=%d FAIL=%d\n",total,pass,total-pass);
 return pass==total?0:1;
}
