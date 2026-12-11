# 镜像组装线状态（2026-12-10 凌晨，5 小时交付令）

任务：Tom 2026-12-10 00:56 命令——05:56 前交付组装完成的候选镜像文件；
内核线并行攻带 Data 绑定的新内核，汇合后正式组装。

## 节点
- [x] 节点 1 方案发出：PR #2 评论 7559237099（plan-post.md）。
- [x] 节点 2 ADT 裁定＋生成＋验收：裁定说明 adt-adjudication-20261210.md；
      裁定版板配 board-macos-adjudicated.toml；租机生成 ADT 15,484 B
      （~/yudi-day/adt-run1/kernel-collection.macho.adt，只存租机）；
      字段核对 11/11 PASS（verify_adt.py）；PR #2 评论 7559608335。
      种子：租机 ~/yudi-day/adt-seed/seed.hex（0600，16 hex 字符），本地生成、
      同机消费，不传输、不入 PR/日志。
- [x] 节点 3 组装流程跑通（两层证据）：
      ① 全尺寸预演（assemble-formal.py＋layoutfix 写入器，旧基线原生内核＋
      真两卷＋真 EFI＋新 ADT）：17,482,924,544 B，SHA-256 d6a51de4…7be22，
      回读＋GPT 语义检查全过；246 秒，峰值 RSS 14.2 GiB、零换页（租机够用，
      不需要流式变体）。产物在租机 ~/yudi-day/asm/out/rehearsal.img，不算交付。
      ② 上游布局小样（assemble-payload.py layout-test）：74,465,792 B，
      ESP 五件（BOOTAA64.EFI、EFI/UniXNU/unixnu.toml、Payloads/{kernel.macho,
      kernel.macho.adt, scratch-data.img}）回读哈希全对，语义检查过；
      unixnu.toml 同时引用 kernel 与 initrd，Data 经配置引用入包。
      PR #2 评论 7559697994。
      读取路径源码定案：DarwinBoot24 是 Loader 协议实现（不自读配置），
      调用方读 unixnu.toml 装入 payload；DarwinBoot24 校验 ADT 的
      PackedRAMDisk 占位与 DBRDISK1 ramdisk 并回填地址/大小。
      → 正式组装用 assemble-payload.py formal 模式（上游布局），不用
      assemble-formal.py 的 ESP 根布局（后者仅作预演证据）。
- [ ] 节点 4 汇合正式组装：等内核线新原生内核（带 Data 绑定）＋其 04/05/06 证据。

## 关键裁定（已入方案帖）
- 载荷＝原生 kernel.macho（MH_EXECUTE），不用 142 MB 集合：DarwinBoot
  ParseKernel 只收 filetype 2、ReadFile 上限 128 MiB、写入器 ESP 68 MiB
  三项硬约束（集合样例实测在 FAT 分配处崩）。
- 组装两次比哈希用同一份 ADT 文件（生成器含随机种子字段，ADT 不重生成）。
- Data 种子 .dbr 进启动流的载体（Payloads/scratch-data.img＋initrd）与本
  写入器链 ESP 清单无对应槽位：汇合时以内核线 payload 产物为准对齐，
  不一致记未验证清单。
- ESP board.toml 内容＝链上既有 yudi 包配（pack 目录文件名 board-sim-v2.toml
  为写入器接口硬编码名，ESP 内名为 board.toml）。

## 文件（本地）
- plan-post.md / adt-post.md：PR 帖原件。
- board-macos-adjudicated.toml / adt-adjudication-20261210.md：ADT 裁定。
- gen-adt.sh：租机 ADT 生成脚本（种子机制在内，无种子值）。
- verify_adt.py：ADT 只读字段核对（不读出种子值）。
- assemble-formal.py：正式组装入口（无样例模式、无摘要覆写、载荷/ADT/EFI 前置门）。
- stage-and-run.sh：租机布防＋运行包装。
