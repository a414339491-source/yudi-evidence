/* E audit harness: links the ORIGINAL adt-probe-batch2 yudi_low_io.c
 * unchanged, mock backend only, no MMIO. Each CK asserts what the code
 * ACTUALLY does today; "FINDING" lines are confirmed gaps, not desired
 * behaviour. Build:
 *  cc -std=c11 -Wall -Wextra -I../../adt-probe-batch2-20261211 \
 *     e-low-io-audit-test.c ../../adt-probe-batch2-20261211/yudi_low_io.c
 * (paths adjusted by e-check.py) */
#include "yudi_low_io.h"
#include <stdio.h>
#include <string.h>
static int fails, total, calls;
#define CK(c,n) do{total++; if(!(c)){fails++;printf("FAIL %s\n",n);}else printf("ok   %s\n",n);}while(0)
static uintptr_t ok_map(void*ctx,uint64_t p,uint64_t b){(void)ctx;(void)b;calls++;return (uintptr_t)(0x100000000ULL+p);}
static uintptr_t bad_map(void*ctx,uint64_t p,uint64_t b){(void)ctx;(void)p;(void)b;calls++;return 0;}
int main(void){
  uintptr_t va=0;
  /* --- consumer census of the shipped table --- */
  int named=0, empty=0, shared=0;
  for(int i=0;i<YUDI_LOW_COUNT;i++){
    if(yudi_low_windows[i].consumer[0]) named++; else empty++;
    if(yudi_low_windows[i].shared) shared++;
    printf("win %-11s %#llx+%#llx grade=%c consumer=%s shared=%d\n",
      yudi_low_windows[i].name,(unsigned long long)yudi_low_windows[i].base,
      (unsigned long long)yudi_low_windows[i].bytes,yudi_low_windows[i].grade,
      yudi_low_windows[i].consumer[0]?yudi_low_windows[i].consumer:"(none)",
      (int)yudi_low_windows[i].shared);
  }
  CK(named==5&&empty==2&&shared==1,"table: 5 named-consumer, 2 none, 1 shared");

  /* FINDING 1: consumer identity is a caller-supplied string; any caller
   * that spells "ufs" + board_confirmed=true maps. No driver-instance,
   * build-presence or evidence binding exists in the API. */
  struct yudi_low_state st={0}; calls=0;
  CK(yudi_low_map(&st,YUDI_LOW_GCC_UFS,"ufs",true,ok_map,0,&va)==0&&calls==1,
     "FINDING self-asserted consumer+bool board maps (no evidence type)");

  /* FINDING 2: no per-window state -> same window maps again, backend
   * called twice (matters if backend is permanent ml_io_map). */
  CK(yudi_low_map(&st,YUDI_LOW_GCC_UFS,"ufs",true,ok_map,0,&va)==0&&calls==2,
     "FINDING double-map same window: backend called 2nd time, no cache/refuse");

  /* FINDING 3: E_VOTE is unreachable through the API. Vote window's
   * consumer is fixed "se13-keyboard", so every other consumer dies at
   * E_CONSUMER before the claim; vote_owner can only ever become
   * "se13-keyboard". The batch2 E_VOTE test pre-seeded state by hand. */
  struct yudi_low_state s2={0};
  CK(yudi_low_map(&s2,YUDI_LOW_GCC_VOTE,"touch",true,ok_map,0,&va)==YUDI_LOW_E_CONSUMER,
     "FINDING vote: 2nd real consumer gets E_CONSUMER, never reaches claim");
  CK(yudi_low_map(&s2,YUDI_LOW_GCC_VOTE,"se13-keyboard",true,ok_map,0,&va)==0
     && !strcmp(s2.vote_owner,"se13-keyboard"),"vote owner can only be table consumer");
  CK(yudi_low_map(&s2,YUDI_LOW_GCC_VOTE,"ufs",true,ok_map,0,&va)==YUDI_LOW_E_CONSUMER,
     "FINDING vote after claim: still E_CONSUMER not E_VOTE (claim is vacuous)");

  /* FINDING 4: claim is taken BEFORE backend; backend failure leaves the
   * page claimed with no mapping and no release API. */
  struct yudi_low_state s3={0};
  CK(yudi_low_map(&s3,YUDI_LOW_GCC_VOTE,"se13-keyboard",true,bad_map,0,&va)==YUDI_LOW_E_MAP
     && s3.vote_owner!=0,"FINDING failed map leaves vote claimed, no rollback/release");

  /* FINDING 5: state is caller-owned; two states = two owners. No
   * singleton/lock, so single-owner holds only if all callers share one
   * struct by convention. */
  struct yudi_low_state a={0},b={0};
  CK(yudi_low_map(&a,YUDI_LOW_GCC_VOTE,"se13-keyboard",true,ok_map,0,&va)==0
     && yudi_low_map(&b,YUDI_LOW_GCC_VOTE,"se13-keyboard",true,ok_map,0,&va)==0,
     "FINDING two state structs both claim+map vote page");

  /* FINDING 6: validate_table u64 overflow. base+bytes wraps to 0 and
   * passes the in-parent check. Shipped table is sane; the CHECK is not
   * a guard for future table edits. */
  struct yudi_low_window ov={"ov",0x1000,0xFFFFFFFFFFFFF000ULL,0x1000,0x1000,'F',"x",false};
  CK(yudi_low_validate_table(&ov,1)==YUDI_LOW_OK,
     "FINDING validate accepts base+bytes wrapping to 0");
  uint64_t o;
  CK(yudi_low_offset(YUDI_LOW_SE13_I2C,0xFFFFFFFFFFFFFFFEULL,&o)==YUDI_LOW_OK,
     "FINDING offset accepts phys near 2^64 (phys+4 wraps below window end)");

  /* Page rounding: table proves 4KiB disjoint only. If a backend rounds
   * to 16KiB the 7 spans stay pairwise disjoint (qup0 ends exactly where
   * qup1 starts) but 5 GCC windows expose up to 12KiB of neighbour regs. */
  int disj16=1, expanded=0;
  uint64_t lo[7],hi[7];
  for(int i=0;i<7;i++){uint64_t bs=yudi_low_windows[i].base,en=bs+yudi_low_windows[i].bytes;
    lo[i]=bs&~0x3FFFULL; hi[i]=(en+0x3FFF)&~0x3FFFULL;
    if(hi[i]-lo[i]>yudi_low_windows[i].bytes) expanded++;
    printf("16K %-11s [%#llx,%#llx) claimed %#llx\n",yudi_low_windows[i].name,
      (unsigned long long)lo[i],(unsigned long long)hi[i],
      (unsigned long long)yudi_low_windows[i].bytes);}
  for(int i=0;i<7;i++)for(int j=i+1;j<7;j++)
    if(lo[i]<hi[j]&&lo[j]<hi[i]) disj16=0;
  CK(disj16,"16KiB-rounded spans still pairwise disjoint");
  CK(expanded==5,"FINDING 5 GCC windows would expand beyond claimed 0x1000 at 16KiB");

  /* Vote bits: SE13 (se13_clock.h 20/21/27) vs QUP0 touch
   * (liuqin_nvt.c:159-163 bits 6/7/8/9/14) are bit-disjoint; the hazard
   * is unsynchronised RMW, not bit collision. */
  uint32_t se13=(1u<<20)|(1u<<21)|(1u<<27);
  uint32_t qup0=(1u<<6)|(1u<<7)|(1u<<8)|(1u<<9)|(1u<<14);
  CK((se13&qup0)==0,"vote bits SE13 vs QUP0 disjoint (RMW race, not bit clash)");

  printf("%d/%d passed\n",total-fails,total);
  return fails!=0;
}
