# GPT 线续查 · round2 结果（Dot 帖 7541310038 裁定）

日期：2026-12-09。范围：只读核查＋样例副本；冻结件 `rental-day/image_writer.py`
（cf5c7fff…）、`image_writer_v2.py`（7bbc4d82…）、`verify_image.py`（b85b6066…）
一字未动（完工复算一致）；修复与新检查全部另立草稿于本目录，未入账。

## 1. v2 是否同病：同病（代码行号级证据）

`rental-day/image_writer_v2.py` 的 `build_image()`：

- L236 `total = cur + 33`（尾部共预留 33 扇区）；
- L247 条目数组补齐为 128×128 = 16,384 B = **32 扇区**；
- L256 备份头里写 PartitionEntryLBA = `2 if current == 1 else total - 32`；
- L263 备份条目数组写在 `(total - 32) * SECTOR` 起，跨 total−32 … total−1；
- L264 备份头随后写在 `(total - 1) * SECTOR`——正是数组的最后一个扇区，
  头写入覆盖数组末扇区前 92 字节（第 125 号条目起始处）。

与 v1 同一算术：备份数组应止于 total−2、起于 total−33。v2 的三项 v1 修复
（卷 SHA-384 门、ADT 门、FAT32 BPB）不涉及 GPT 布局，此病原样带入。

## 2. 干净样例：布局修复草稿＋新基线

因 v2 同病，按裁定复制 v2 为草稿 `image_writer_v2_layoutfix_draft.py`
（SHA-256 `8f7886da0c8eacebcb29c424220a8efbd3bc90128ab666a8739ad63127c8a891`），
只改这一处：由条目数组实际占用扇区数从备份头之前回算——
`entry_secs = len(entries) // SECTOR`、`backup_entries_lba = (total - 1) - entry_secs`，
并在备份头 PartitionEntryLBA 字段（原 L256）与备份数组写盘偏移（原 L263）
两处引用同一变量；不硬编码总偏移。与 v2 的 diff 仅此＋文件头草稿横幅。

新基线 `images/baseline-v2fix.img`（草稿 sample 模式生成）：74,465,792 B，
SHA-256 `0fcb33367bb87ee3718df0152e424e473240e9ad6632631dee216abb23c0b3fe`。
gpt_inspect.py 逐项读数（logs/inspect-baseline-v2fix.txt）：

- 主头 CRC ✓、主条目 CRC ✓（entries_lba=2）；
- 备头 CRC ✓、**备条目 CRC ✓**（旧基线为 ✗）；备份 entries_lba=145408
  = total−33，**无 OVERLAP 报告**（旧基线 145409=total−32、OVERLAP 1 扇区）；
- 主/备条目数组逐字节一致 ✓（旧基线为 ✗）；主/备真实分区清单一致 ✓；
- 分区清单与旧基线逐字相同（P1 2048-141311、P2 141312-141423、
  P3 143360-143419），语义面未动；
- sgdisk -v：「No problems found」（旧基线为 Backup partition table: ERROR、
  共 2 problems）。另有两条 Caution：P2/P3 末尾不在 2048 扇区边界——
  样例布局自带、与本缺陷无关、修复前后都在，如实记录不归入本项。

## 3. 语义对照复跑（新基线）

变体由既有 make_variants.py 在新基线上重造（字节差审计通过）：
A `images/variant-a-typeguid.img` SHA-256 `04f4c150004bb080d389fcb8b76ff0533bf1bbbe31c89cf9940783e57cf0ccfe`
（仅 SystemOS 类型 GUID → EBD0A0A2-…，差 48 字节）；
B `images/variant-b-attrs.img` SHA-256 `82b414eb355b1f946cd43eb9b59ae37336f5433f3e8ff3903faf02011e8144f0`
（仅 SystemOS 属性 → 0x1，差 18 字节）。
两变体经 gpt_inspect 复核：主备 CRC 全 ✓、数组逐字节一致。

现语义草稿 v1（gpt_semantic_check_draft.py）**没有结构前置检查**（只读主头、
不验任何 CRC），按裁定另立新版草稿 `gpt_semantic_check_draft_v2.py`
（SHA-256 `b43b5c028ddb44bd9af4bfe60d6730e8118bf2cb12bf43ff9d8414421c3c3f9c`；
旧草稿保留未动）：先验双头签名/头 CRC/双条目 CRC/主备数组一致/数组不与
头扇区重叠/分区落在可用区且互不重叠，结构错打 STRUCTURAL ERROR 退出 2
且不做字段比对；结构过后再按原口径比类型 GUID 与属性，不符退出 1，全过 0。

五例实跑（logs/semantic-v2-suite.txt），已跑 5、符合预期 5：

| 镜像 | 判定原文（摘要） | 退出码 |
|---|---|---|
| 新基线 | STRUCTURAL CHECK PASSED / SEMANTIC CHECK PASSED | 0 |
| 变体 A | TYPE GUID MISMATCH 'SystemOS': got EBD0A0A2-… want 0FC63DAF-… | 1 |
| 变体 B | ATTRIBUTES MISMATCH 'SystemOS': got 0x…0001 want 0x…0000 | 1 |
| 旧基线（结构对照） | STRUCTURAL ERROR ×3：备份数组与头扇区重叠 / 备条目 CRC 不符 / 主备数组不一致；未跑字段比对 | 2 |
| 人为损坏对照（新基线备份数组翻 1 字节，SHA-256 `44ee1f2e…a1fee89`） | STRUCTURAL ERROR ×2：备条目 CRC 不符 / 主备数组不一致；未跑字段比对 | 2 |

旧语义草稿 v1 对新基线/A/B 的读数与新版字段段一致（logs/semantic-v1-on-round2.txt）：
基线 PASSED(0)、A/B 各 MISMATCH(1)——两版字段口径无分歧，新版多出的是
结构先行拒绝这一层。

## 文件清单（本目录 round2/）

- image_writer_v2_layoutfix_draft.py（草稿，未入账）
- gpt_semantic_check_draft_v2.py（草稿，未入账）
- images/：baseline-v2fix.img、variant-a-typeguid.img、variant-b-attrs.img、
  control-corrupt-backup.img
- logs/：inspect-baseline-v2fix.txt、sgdisk-baseline-v2fix.txt、
  make-variants-round2.txt、inspect-variants-round2.txt、
  semantic-v2-suite.txt、semantic-v1-on-round2.txt
