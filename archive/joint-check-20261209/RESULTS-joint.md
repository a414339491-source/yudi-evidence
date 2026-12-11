# GPT 修版 × 组包编排「合验」结果（Dot 帖 7541400216）

日期：2026-12-09。范围：本机合成样例端到端实跑；冻结件
（`rental-day/image_writer.py` cf5c7fff…、`image_writer_v2.py` 7bbc4d82…、
`verify_image.py` b85b6066…、`assemble-candidate.sh` 94c78d65…）与两份草稿
原件一字未动——跑前/跑后 16 个文件 SHA-256 快照逐字相同
（hashes-before.txt / hashes-after.txt）。产物为**合成样例，非正式候选**。

## 合验链构成

`run_joint_check.py`（新文件，SHA-256 `c7b945ad…526`）进程内垫片：

1. 把 round2 的 `image_writer_v2_layoutfix_draft.py`（8f7886da…a891）以模块名
   `image_writer_v2` 注册进 `sys.modules` 并执行；
2. 再加载编排草稿 `assemble-v2-draft.py`（d8fb5566…）——其顶层
   `import image_writer_v2 as w` 因此绑到布局修复模块（runner 内 assert
   `draft.w is fix` 通过），编排的 `w.GateFail` 即修复草稿自身的异常类；
3. 以 `--sample` 模式调编排 main()：同款进程内 `LOCKED_VOLUME_SHA384`
   覆盖（作用于修复模块的常量），输入为 `v2-selftest/work-pos`
   （6/6 含占位 ADT）。磁盘上的冻结 v2 从未被导入或修改。

编排三步实跑（joint-run.log）：清单门 6/6 → 修复版写入器组装 →
verify_image.py 回验 VERIFY PASSED（ESP 4 件哈希与输入逐字一致），
编排退出码 0。

## 产物

`joint-product.img`：74,465,792 B，SHA-256
`6bbde6df16bea3a15a709b1419b2091d57cdaa098ac14cc31717e0133ea106d8`。

## 三关逐项判定

| 关 | 判定 |
|---|---|
| 编排回验（verify_image.py） | VERIFY PASSED，ESP 4 件哈希对输入 |
| 语义检查 v2（gpt_semantic_check_draft_v2.py，b43b5c02…9c） | **STRUCTURAL CHECK PASSED ＋ SEMANTIC CHECK PASSED**，退出 0（semantic-check.log） |
| gpt_inspect.py 独立复核 | 主/备头 CRC ✓、主/**备条目 CRC ✓**、备 entries_lba=145408（total−33）、**无 OVERLAP**、主备条目数组逐字节一致 ✓（gpt-inspect-joint.txt） |

## 与未修复产物的差异范围

对照 `v2-selftest/gate-positive.img`（同输入、未修复 v2，6ba2a090…；
其 inspect 读数：备条目 CRC ✗、entries_lba=145409=total−32、OVERLAP 1 扇区、
主备数组不一致——缺陷如期在对照侧）。diff_images.py 逐扇区比对
（diff-report.txt）：

- 大小相同；分区表（名/类型/唯一 GUID/LBA/属性）逐字一致；
- 三个分区的 payload 字节逐扇区**全一致**（ESP 内容、两卷区未动）；
- 全盘 145,441 扇区仅 **3 个扇区不同、共 229 字节**：LBA 145408–145409
  （total−33/total−32，备份条目数组头扇区的位置互换）与 LBA 145440
  （total−1，备份头：PartitionEntryLBA 字段＋头 CRC）；
- 尾部 34 扇区 GPT 区之外的差异扇区数：**0**。

第一条不一致：无（差异全部落在预期的 GPT 布局区内）。

## 文件清单（本目录 joint-check-20261209/）

- run_joint_check.py（垫片 runner）、diff_images.py（逐扇区对照）
- joint-product.img、joint-run.log、semantic-check.log
- gpt-inspect-joint.txt、gpt-inspect-gate-positive.txt、diff-report.txt
- hashes-before.txt、hashes-after.txt、RESULTS-joint.md（本文件）
