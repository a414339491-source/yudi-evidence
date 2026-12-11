#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint64_t UINT64; typedef uint32_t UINT32; typedef uint8_t UINT8;
typedef char CHAR8; typedef int BOOLEAN; typedef uintptr_t UINTN;
#define TRUE 1
#define FALSE 0
#define STATIC static
#define IN
#define OUT
#define CONST const
#include "new/Silicon/Qualcomm/QcomPkg/Library/MemoryInitPeiLib/YudiPayloadRanges.h"
int main(int argc,char**argv){
 int fails=0;
 for(int i=1;i<argc;i++){
  char *colon=strrchr(argv[i],':'); int exp=atoi(colon+1); *colon=0;
  FILE*f=fopen(argv[i],"rb"); static unsigned char buf[8192] __attribute__((aligned(8)));
  size_t n=fread(buf,1,sizeof buf,f); fclose(f); (void)n;
  UINT64 r[2][2]; int got=YudiParsePayloadRanges((UINT64)(UINTN)buf,r)?1:0;
  printf("%s expect=%d got=%d",argv[i],exp,got);
  if(got) printf(" fdt_len=%llu initrd=0x%llx-0x%llx",(unsigned long long)(r[0][1]-r[0][0]),(unsigned long long)r[1][0],(unsigned long long)r[1][1]);
  printf("\n"); if(got!=exp) fails++;
 }
 UINT64 r[2][2];
 printf("zero=%d unaligned=%d\n",YudiParsePayloadRanges(0,r),YudiParsePayloadRanges(0x1001,r));
 return fails?1:0;
}
