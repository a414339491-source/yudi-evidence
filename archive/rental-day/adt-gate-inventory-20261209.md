# 离线对照第 3 项：组包工具入口盘点与「缺 ADT 写前退出」核对

- 日期：2026-12-09（Dot 帖 7541196515 指派）
- 范围：`archive/rental-day/` 组包相关入口
- 方法：优先引用已有同版本证据；版本以 SHA-256 与账面锁定值/自测台清单对账。本轮未重跑任何入口（v2 证据同版本齐全；其余入口见逐条说明）。

## 版本对账（当前文件 == 锁定值）

| 文件 | SHA-256（前 8 位） | 对账 |
|---|---|---|
| image_writer.py | `cf5c7fff` | == 冻结原件锁定值；亦见于 v2-selftest/logs/sha256-inventory.log |
| image_writer_v2.py | `7bbc4d82` | == 交审锁定值；亦见于同一 inventory |
| verify_image.py | `b85b6066` | == 锁定值 |
| assemble-candidate.sh | `94c78d65` | == 锁定值 |
| build-darwinboot-local.sh | `980fcaa1` | == 锁定值 |
| build-darwinboot-local-v2-draft.sh | `cb1c6d8b` | == 修订后草稿锁定值 |
| v2-selftest/run_gate_tests.py | `fac7d427` | == 其 logs/sha256-inventory.log 记录值 |
| v2-selftest/logs/gate-tests.log | `258288ca` | == 同一 inventory 记录值（证据链未被改动） |

## 入口盘点

| 入口 | 能否独立跑 | 依赖 | 用途一句话 |
|---|---|---|---|
| image_writer_v2.py | 能（本机 Linux 实跑过自测台） | Python 3 标准库；candidate 模式需 workdir 输入布局（两卷 DMG、内核集合、ADT、EFI、board-sim-v2.toml） | 正式候选组包写入器：全部门控通过后才写 candidate 镜像 |
| image_writer.py（v1，冻结） | 能（仅 sample 模式有 CLI 入口） | Python 3 标准库 | 样例/对照用确定性写入器；无 candidate 入口、无任何输入门控 |
| verify_image.py | 能 | Python 3 标准库；需已有镜像＋调用方给的期望哈希清单 | 只读回验器：验 GPT CRC、分区不重叠、ESP 文件哈希；自身不写任何文件 |
| assemble-candidate.sh | 从未真跑过（见下） | bash、shasum、python3＋同目录 image_writer.py；workdir 需 inputs/（内核两件＋两卷 DMG）与 out-darwinboot/EFI | RUNBOOK 的正式组装编排：Gate 1 输入哈希→Gate 2 静态门→写布局计划→调 v1 build_image 出 candidate.img |
| build-darwinboot-local.sh | 仅 macOS（租机跑过原件配方） | brew、LLVM 18、fetch-pinned 拉齐的 src 树 | 本地构建 DarwinBoot24.efi |
| build-darwinboot-local-v2-draft.sh | 仅 macOS；草稿未上机 | 同上 | 同上＋工具预检与末段产物严校验（待上机复核版） |
| fetch-pinned.sh / fetch-pinned-v2-draft.sh | 能（联网） | git | 拉齐钉住源码，非组包入口，ADT 不涉 |

## 逐入口：缺 ADT 时的行为与证据

### 1. image_writer_v2.py —— 成立（引用同版本证据，未重跑）
- 代码：`build_candidate_image` 在写盘前先做输入存在性全查，ADT（`<workdir>/inputs/kernel-collection.macho.adt`）在列，缺失即 `GateFail('missing input: ADT sidecar')`；CLI candidate 模式捕获 GateFail 后 stderr 打 `GATE-FAIL` 并 `sys.exit(2)`，`build_image` 根本不被调用，输出文件不产出。
- 证据（同版本）：`v2-selftest/logs/gate-tests.log` Test D 原文 `PASS D-missing-adt-fails: GateFail: missing input: ADT sidecar (...); output exists: False`，整表 6/6 passed；`v2-selftest/logs/no-output-check.log` 复核 `gate-missing-adt.img: No such file or directory`。gate-tests.log 与被测模块哈希均与自测台 inventory 一致（见版本对账），证据与当前文件同版本。
- 注：Test D 是在进程内把两卷锁定摘要临时换成假输入真值后专测 ADT 门，隔离干净；CLI 真锁定值路径由 Test E 另证（退出 2、无产出）。

### 2. image_writer.py（v1）—— 不成立（无 ADT 门）
- 代码通读：全文 `adt` 仅出现在文件头 docstring 一句（"…board config and ADT"），代码零引用；`build_image(esp_files, blobs, out_path)` 只写调用方给的文件，CLI 只有 sample 模式且样例 ESP 只有 3 件（BOOTAA64.EFI、kernel-collection.macho、board.toml）。
- 运行证据（同版本）：此前样例全链实跑即用本文件以 3 件 ESP 产出镜像并回验通过（镜像 SHA-256 `24588af8…`，租机重建复现一致）——即缺 ADT 时它照常写出正式输出，不退出。
- 定性：v1 本就无 ADT 概念，此即写入器 v2 要修的缺陷之二（STATUS.md 亦有此记录）；v1 已被 v2 取代、原件冻结，不得用作正式组包入口。

### 3. assemble-candidate.sh —— 不成立，且仅代码阅读、无运行证据
- 代码通读：`ADT` 全文仅出现 1 次，在 Gate 后写入的 layout-plan.txt 的一行文字里（"ESP (FAT): …, ADT"）；实际组装的 Python 段只放 3 个 ESP 文件（BOOTAA64.EFI、kernel-collection.macho、board.toml），不读、不查、不放任何 ADT 文件；Gate 1 只查内核集合、原生内核、EFI 三件，Gate 2 只查内存窗口。缺 ADT 时它不会停——若其余输入齐全，会静默产出无 ADT 的 candidate.img。
- 运行证据：无。STATUS.md 无其运行记录；正式组装从未启动（RUNBOOK 的 Xcode 门未过）。按指派口径如实标注：**仅代码阅读、无运行证据**，不含糊。
- 附带：其 Gate 1 对缺内核集合的设计是 fail→退出 2 且在写任何文件之前（check 函数在 layout-plan 与组装之前）；此为代码设计，无本地运行日志留档，本轮未补跑（假输入过不了 Gate 1 的锁定哈希、真输入组装属未放行的正式组装，均不在本项范围）。

### 4. verify_image.py —— 不适用（只读校验器，靠期望清单）
- 自身不写输出文件，`adt` 零引用。它对「镜像里缺 ADT」的检出完全取决于调用方是否把 `kernel-collection.macho.adt=<sha256>` 写进期望参数：写了则断言失败退出，未写则放行。
- 证据：`v2-selftest/logs/verify-gate-positive.log` 与 `verify-sample1.log` 均显示期望含 ADT 时逐件 `file OK kernel-collection.macho.adt` 并 VERIFY PASSED；v1 时代 3 件期望的回验同样 PASSED（无 ADT 期望即不查）。

### 5. build-darwinboot-local.sh 与 v2 草稿 —— 不适用（ADT 非其输入）
- 两者都是 EFI 构建入口，全文 `adt` 零引用；构建不消费 ADT。v2 草稿的写前退出门是工具预检（缺工具按名报错）与末段产物校验，与 ADT 无关。此二入口不承担组包输出，缺 ADT 之问不成立亦不缺口。

## 结论

- 已核：6 个入口（v2 写入器、v1 写入器、组装脚本、回验器、构建原件、构建 v2 草稿）。
- 成立：1 个 —— image_writer_v2.py（同版本运行证据齐全）。
- **第一条缺口：assemble-candidate.sh** —— 它是 RUNBOOK 名义上的正式组装入口，却完全没有 ADT 门：ADT 只活在布局计划的文字里，实际组装清单只有 3 个 ESP 文件；且从未真跑过、无运行证据。若按它组装正式候选，会静默产出无 ADT 的镜像（而 DarwinBoot 载入时缺 ADT 即中止启动、无豁免）。修法方向（待裁定）：正式组装改走 image_writer_v2 的 candidate 入口，或给组装脚本补 ADT 门并先跑样例口径，不动冻结件。
- 次缺口：image_writer.py（v1）同样无 ADT 门，但已被 v2 取代且冻结，仅限样例/对照用途则无碍。
