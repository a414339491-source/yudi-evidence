/* Host unit test for the SHARED Tier-A UFSGEO logic in g-probe-v22.c.
 * Same source, not a reimplementation: the probe's host main is renamed away
 * and emit_ug_media/emit_ug_path are called on synthetic buffers only.
 * All values invented. The HD-node case carries a recognisable fake GUID
 * payload (de ad be ef ...) so the Python checker can prove no payload byte
 * sequence reaches the output. */
#define PROBE_HOST_TEST 1
#define main g_probe_host_main_unused
#include "g-probe-v22.c"
#undef main
#include <string.h>

int main(void){
  /* 0: media revision gates (values must appear only at/above revision) */
  emit_ug_media(0,0x00010000,1,111,7,9);    /* all na */
  emit_ug_media(1,0x00020001,0,111,7,9);    /* granularity na */
  emit_ug_media(2,0x0002001f,3,111,7,9);    /* all present, wc normalised 1 */
  /* 10: UFS path: ACPI-ish node, UFS pun=0 lun=3, end */
  static const uint8_t ufs[]={2,1,12,0, 1,2,3,4,5,6,7,8,
                              3,25,6,0, 0,3,
                              0x7f,0xff,4,0};
  emit_ug_path(10,ufs);
  /* 11: SCSI pun=0x0102 lun=5 (u16LE) + HD node with fake GUID payload */
  uint8_t scsi[8+42+4]; memset(scsi,0,sizeof scsi);
  scsi[0]=3; scsi[1]=2; scsi[2]=8; scsi[4]=0x02; scsi[5]=0x01; scsi[6]=5;
  scsi[8]=4; scsi[9]=1; scsi[10]=42;
  for(int i=0;i<38;i++) scsi[12+i]=(uint8_t)(0xde + i);   /* payload, must not print */
  scsi[50]=0x7f; scsi[51]=0xff; scsi[52]=4;
  emit_ug_path(11,scsi);
  /* 12: absent */
  emit_ug_path(12,0);
  /* 13: len<4 malformed second node -> truncated, malformed node excluded */
  static const uint8_t badlen[]={2,1,12,0, 0,0,0,0,0,0,0,0, 3,25,3,0};
  emit_ug_path(13,badlen);
  /* 14: node crossing 1024-byte cap -> truncated */
  static uint8_t big[1100]; big[0]=1; big[1]=1; big[2]=0x00; big[3]=0x04; /* len 1024 */
  emit_ug_path(14,big);   /* exactly 1024, then no room for header: truncated */
  /* 15: 40 small nodes, no end -> stops at 32 nodes, truncated */
  static uint8_t many[40*4];
  for(int i=0;i<40;i++){ many[i*4]=1; many[i*4+1]=1; many[i*4+2]=4; }
  emit_ug_path(15,many);
  /* 16: two identity nodes (UFS+SCSI) -> skeleton only, NO identity line */
  static const uint8_t dual[]={3,25,6,0, 0,1, 3,2,8,0, 0,0,2,0, 0x7f,0xff,4,0};
  emit_ug_path(16,dual);
  /* 17: near-miss shapes (UFS len7, SCSI len10) -> no identity, not guessed */
  static const uint8_t near[]={3,25,7,0, 0,1,9, 3,2,10,0, 0,0,2,0,0,0,
                               0x7f,0xff,4,0};
  emit_ug_path(17,near);
  /* 18: vendor node + end-instance 7f/01 then real end */
  static const uint8_t vend[]={1,4,20,0, 9,9,9,9,9,9,9,9,9,9,9,9,9,9,9,9,
                               0x7f,1,4,0, 0x7f,0xff,4,0};
  emit_ug_path(18,vend);
  return 0;
}
