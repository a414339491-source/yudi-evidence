#pragma once
#include <stdint.h>
#include <stddef.h>
/* yudi SE13 CMD DB READ-ONLY parser, offline. DO NOT BOOT.
 *
 * Purpose: close the gap named in keyboard-icc2-20261211/report.txt -
 * BCM addr/aux (unit/width/vcd) are NOT in source; Linux reads them by
 * name from the firmware CMD DB. This piece only PARSES a byte snapshot
 * handed to it. It has no MMIO mapping, no RPMh/TCS/BCM write path, no
 * voltage value, and never modifies the snapshot (const + test-proven).
 * Acquiring the snapshot on hardware is a separate, approved probe item.
 *
 * Public format (torvalds/linux v6.12, ref/ in this dir):
 *  drivers/soc/qcom/cmd-db.c, include/soc/qcom/cmd-db.h,
 *  drivers/interconnect/qcom/icc-rpmh.{c,h} (bcm_db aux).
 *  header: le32 version; magic db 30 03 0c; rsc_hdr[8] (16 B each:
 *   le16 slv_id,header_offset,data_offset,cnt,version,reserved[3]);
 *   le32 checksum (unused upstream), le32 reserved; data[] at 144.
 *  entry (24 B): id[8] zero-padded; le32 priority[2]; le32 addr;
 *   le16 len; le16 offset. Entries at data+header_offset, aux at
 *   data+data_offset+entry.offset. slv_id 0 ends the slave list.
 *  hw types: ARC=3 VRM=4 BCM=5; slave id also in addr bits[18:16]
 *   (cmd_db_read_slave_id: (addr>>16)&7).
 *  bcm aux (8 B): le32 unit; le16 width; u8 vcd; u8 reserved.
 * Region: public sm8450.dtsi aop_cmd_db_mem 0x80860000/0x20000
 *  qcom,cmd-db; yudi reference-grade DTB decompile
 *  (dtb-check-20261210/yudi-from-dtb.dts:70-73) same base/size/compat.
 *  Reference-grade only (DTB identity not independently proven), and
 *  Cape/SM8475 DB contents have NEVER been read - no addr/aux value
 *  below is a board fact; all come from the snapshot or refusal.
 *
 * Stricter than upstream, by design (refuse, never guess):
 *  every offset/count bounds-checked vs snapshot length; aux len>=8
 *  (upstream only rejects 0); unit!=0; BCM slave + addr slave bits==5;
 *  duplicate name refused; addr!=0.
 *
 * Two tiers:
 *  collect() = evidence gathering, always read-only: looks up all 7
 *   keyboard names (QUP1 SN2 SN3 SN0 SH0 MC0 ACV), reports presence.
 *  ready()   = hard gate for any later voter design: config master
 *   A1/A2 must be EVIDENCED (icc2 gate; UNPROVEN = current real state
 *   => refuse), required set complete (A1: SN2, SN3 not required;
 *   A2: SN3 too). Even ready() emits no vote value and writes nothing:
 *   vote math + RPMh channel are later, separately approved batches. */
#define SE13_CMDDB_BASE 0x80860000u /* P + ref-grade DTB, see above */
#define SE13_CMDDB_SIZE 0x00020000u
enum se13_cmddb_name { CDB_QUP1=0,CDB_SN2,CDB_SN3,CDB_SN0,CDB_SH0,
  CDB_MC0,CDB_ACV,CDB_N };
enum se13_cmddb_cfg { CDB_CFG_UNPROVEN=0, /* current real state */
  CDB_CFG_A1=1, CDB_CFG_A2=2 };           /* only with evidence */
enum se13_cmddb_err { CDB_OK=0, CDB_E_ARG=-40, CDB_E_MAGIC=-41,
  CDB_E_BOUNDS=-42, CDB_E_DUP=-43, CDB_E_MISSING=-44, CDB_E_AUX=-45,
  CDB_E_SLAVE=-46, CDB_E_CFG=-47 };
typedef struct { int present; uint32_t addr, unit; uint16_t width;
  uint8_t vcd, aux_len; } se13_cmddb_ent;
typedef struct { uint32_t db_version; uint16_t bcm_version;
  se13_cmddb_ent e[CDB_N]; int n_present; } se13_cmddb_set;
extern const char *const se13_cmddb_names[CDB_N];
int se13_cmddb_collect(const uint8_t *db, size_t len, se13_cmddb_set *out);
int se13_cmddb_ready(const se13_cmddb_set *s, int config_master);
