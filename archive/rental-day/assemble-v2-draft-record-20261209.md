# 薄编排草稿（assemble-v2-draft）样例检查记录

- 日期：2026-12-09（Dot 帖 7541266282 裁定后续：v2 为唯一写入器、旧组装脚本退为历史不打补丁）
- 草稿：`assemble-v2-draft.py`（新文件，SHA-256 见文末）——职责仅三步：①输入清单核对（6 项含 ADT，缺任一退出且不产出）→ ②调 `image_writer_v2.build_candidate_image`（candidate 入口）→ ③调 `verify_image.py` 按期望清单回验并比对哈希。
- 冻结件全程只读调用，跑后复算哈希与锁定值逐个一致（见文末对账）。
- 选 Python 不选 bash 的理由：合成样例跑通需要自测台 Test A 同款的进程内摘要覆盖手法，bash 也得垫一层 Python；且默认（正式）模式不做任何覆盖，v2 以其出厂锁定常量被调用，磁盘文件从不改动。

## 检查 A：缺 ADT（默认/正式模式）—— 通过

- 环境：`assemble-v2-selftest/work-noadt/`＝work-pos 拷贝删去 `inputs/kernel-collection.macho.adt`，其余 5 项齐备。
- 命令：`python3 assemble-v2-draft.py assemble-v2-selftest/work-noadt . assemble-v2-selftest/out-a/candidate.img`
- 结果：**退出码 2**，在第 1 步清单核对即退出、写入器未被调用；输出目录跑后为空，**无任何输出文件产生**。日志：`assemble-v2-selftest/check-a.log`。
- 报错原文：`ASSEMBLE-DRAFT FAIL: missing input(s): ADT sidecar (assemble-v2-selftest/work-noadt/inputs/kernel-collection.macho.adt) — writer not invoked, no output produced`

## 检查 B：完整合成样例（--sample 模式）—— 通过（合成样例，非正式候选）

- 环境：`v2-selftest/work-pos/` 原样只读输入（含占位 ADT 49 B）；`--sample` 模式在进程内把 v2 锁定摘要换成样例卷的实算 SHA-384（同 run_gate_tests.py Test A 手法；v2 文件本体未动）。合成卷过不了 v2 真锁定摘要——gate Test E 已证 CLI 真锁定路径退出 2——故样例跑通只能走此模式，产物明示为合成样例。
- 命令：`python3 assemble-v2-draft.py --sample v2-selftest/work-pos . assemble-v2-selftest/out-b/sample.img`
- 结果：**退出码 0**，三步全过。日志：`assemble-v2-selftest/check-b.log`。
- 产物：`assemble-v2-selftest/out-b/sample.img`，74,465,792 B，SHA-256 `6ba2a090acd47dc3c0ae3753f7ada8e2c1af281a653bf8e60c0b73bfabce9782`——与既有入账的 `v2-selftest/gate-positive.img` **逐字相同**（确定性写入器＋同输入的交叉复现）。
- ESP 文件清单与逐个 SHA-256（verify_image.py 回验 VERIFY PASSED，与 logs/gate-positive-expect.txt 逐字一致）：

| ESP 路径 | SHA-256 |
|---|---|
| EFI/BOOT/BOOTAA64.EFI | `953345103c26049ba615b50022d60478da756e9da3275a6b00017f72dfe8a2f5` |
| kernel-collection.macho | `1fbaa602983989db331b0ff04360cb614da96d467ce861bebaa858af33f8816f` |
| board.toml | `31540f0e372d2ff774b287e469c6208358d52531fa39f773efc1f6f7ad20bc80` |
| kernel-collection.macho.adt | `e770134300d79d7fb46b9bdf41ce81241818e829104617fcb091329a0fcf25c4` |

- 分区布局（verify 输出）：EFI System@2048-141311, OS@141312-141312, SystemOS@143360-143360，与 gate-positive 既有记录一致。
- 草稿自身另核：写入器返回值与磁盘实算的整镜像 SHA-256/字节数一致；ADT 返回摘要与输入 ADT 文件实算一致。

## 接口差异核对

- 与盘点记录无出入：v2 candidate 入口即 `build_candidate_image(workdir, pack_dir, out)`（CLI 只是其薄封装）；板配按 v2 接口从 pack 目录读 `board-sim-v2.toml`，不在 workdir 内——草稿清单已按此实际接口列项。
- 唯一须明示的口径：合成样例无法经 v2 CLI/默认模式跑通（真锁定摘要门，Test E 已证），检查 B 的 `--sample` 进程内覆盖是自测台既有手法在编排层的复用；正式模式下草稿不做任何覆盖。

## 冻结件跑后对账（与锁定值一致）

跑完后由执行者以 sha256sum 复核 image_writer.py / image_writer_v2.py / verify_image.py / assemble-candidate.sh / v2-selftest/logs/gate-tests.log，须与跑前记录逐个相同（对账输出附在本记录生成时的终端留档）。
