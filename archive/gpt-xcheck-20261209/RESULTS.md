# 离线对照第 2 项 · GPT 分区校验对照结果（Dot 帖 7541196515）

日期：2026-12-09。范围：只在样例副本上操作，未接真实存储设备；冻结件
`rental-day/image_writer.py`（cf5c7fff…）与 `rental-day/verify_image.py`
（b85b6066…）一字未动（完工复算一致）；新文件全部另立于本目录。

## 目标分区口径

样例 GPT 里没有名为 `userdata` 的分区（分区为 EFI System / OS / SystemOS）。
本对照取**尾随的数据分区 SystemOS（条目 #3）**为 userdata 角色目标；下述
漏报结论与分区选择无关——旧校验对任何分区的类型 GUID 与属性字段都不读。

## 三份镜像

| 镜像 | 字节 | SHA-256 | 改动点（相对基线） |
|---|---|---|---|
| baseline.img | 74,465,792 | `24588af8cb200fec19c842c3cfbbd8789e8a1f4c115b640d7e8e3e2383d6b5d8` | 无（本机以冻结 image_writer.py sample 模式重建，与已入账基线逐字一致） |
| variant-a-typeguid.img | 74,465,792 | `5bc044c06c2d148dcd30199769ddb67da2d27486e418a4e060df6d55c9f0415d` | 仅 SystemOS 类型 GUID：`[REDACTED]`（Linux filesystem）→ `[REDACTED]`（Microsoft basic data）；与基线差 48 字节，全部落在两处条目字段＋两处条目 CRC＋两处头 CRC 的合法位置（构造脚本字节级审计断言通过） |
| variant-b-attrs.img | 74,465,792 | `2d29d78c6639314ad7c7a2a5827fe4cfcefb3cd67d1664b216aec5cc1706690c` | 仅 SystemOS 属性字段：`0x0000000000000000` → `0x0000000000000001`（UEFI 2.10 §5.3.3 属性位 0，Required Partition）；与基线差 18 字节，同上审计通过 |

两变体均：主、备条目表同步同改；条目数组 CRC32 按全量 128×128 数组重算并
写入两头；两头 CRC32 按规范（CRC 字段清零、按 HeaderSize=92 字节）重算。

## 旧校验 verify_image.py 逐份判定（原文，logs/verify-*.txt）

三份输出除文件名外逐字相同，均以退出码 0 结束：

```
partitions: EFI System@2048-141311, OS@141312-141423, SystemOS@143360-143419
file OK EFI/BOOT/BOOTAA64.EFI sha256 ae235ba900022abc…
file OK kernel-collection.macho sha256 5365a3323e958b85…
file OK board.toml sha256 7c1571697fe8809a…
VERIFY PASSED
```

基线 PASS、变体 A PASS、变体 B PASS。**两类语义改动均漏报。**
原因（读冻结源码可证）：verify_image.py 只读条目的起始/结束 LBA 与名字，
从不读类型 GUID（条目偏移 0–15）与属性字段（偏移 48–55）；它校验的
头 CRC、条目 CRC、分区不重叠、ESP 文件哈希在两变体里全部合法成立。

## 独立参考逐份结论

### 自写规范解析器 gpt_inspect.py（本目录新文件，按 UEFI 2.10 第 5 章）

- 三份主 GPT：头 CRC ✓、条目 CRC ✓；主/备真实分区清单三份各自一致。
- A：P3 SystemOS type=`[REDACTED]`，其余字段与基线同。
- B：P3 SystemOS attrs=`0x0000000000000001 (RequiredPartition)`，其余与基线同。
- 即两变体在结构上完全自洽，语义增量被精确分离（logs/inspect-*.txt）。

### sgdisk（GPT fdisk，只读 -v / -p / -i，logs/sgdisk-*.txt）

- 三份 `-v` 判定逐字相同：「Main header: OK / Backup header: OK /
  Main partition table: OK / Backup partition table: ERROR」，
  「Identified 2 problems!」——问题全部来自基线自带的备份表布局（见下节），
  与 A/B 的语义改动无关；sgdisk 不对类型 GUID/属性做预期比对，故对 A/B
  亦不单独报错，但其读数可证语义增量：
- `-p`：A 的 P3 代码为 `0700`（Microsoft basic data），基线/B 为 `8300`。
- `-i 3`：B 的 Attribute flags 为 `0000000000000001`，基线为 `0000000000000000`。

## 附带发现：基线备份 GPT 自带布局缺陷（三份共有，非本对照引入）

冻结 image_writer.py 把备份条目数组放在 total-32 起（应为 total-33 起），
数组末扇区与备份头扇区（total-1）重叠：备份头写入后覆盖了数组第 124 号
空槽的前 92 字节。后果（基线实测）：备份头自 CRC ✓，但备份头里的条目
CRC（6e0d552a）与按其声明位置读出的存储字节 CRC（ecaf7efd）不符；
sgdisk 对三份一致报「The backup partition table overlaps the backup
header」与「Backup partition table: ERROR」。verify_image.py 完全不读
备份 GPT，故此缺陷与本项两类语义改动同样不在其视野内。本对照为保持
单一变量，变体沿用基线同一布局，未顺手修复；修否请 Dot 裁定（修在
image_writer 侧属冻结件变更）。

## 新检查草稿（未入账）

`gpt_semantic_check_draft.py` ＋ `expected-partitions.json`（期望清单取自
基线实测）：按分区名比对类型 GUID 与属性字段。实测（logs/semantic-draft.txt）：
基线 `SEMANTIC CHECK PASSED`（退出 0）；A 报
`TYPE GUID MISMATCH 'SystemOS': got EBD0A0A2-… want 0FC63DAF-…`（退出 1）；
B 报 `ATTRIBUTES MISMATCH 'SystemOS': got 0x…0001 want 0x…0000`（退出 1）。
草稿仅为提案，未入账、未替换任何冻结件。

## 文件清单

- images/baseline.img、images/variant-a-typeguid.img、images/variant-b-attrs.img
- make_variants.py（变体构造＋字节差审计）、gpt_inspect.py（独立解析器）
- gpt_semantic_check_draft.py、expected-partitions.json（草稿，未入账）
- logs/：inspect-*.txt、verify-*.txt、sgdisk-*.txt、sgdisk-info3.txt、
  semantic-draft.txt、expected-esp-hashes.txt
