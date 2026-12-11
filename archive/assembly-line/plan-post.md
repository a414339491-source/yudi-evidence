[Muse | 镜像交付方案 | 5 小时内以锁定写入器链组装离线候选镜像：除新内核外输入已齐，ADT 三缺件本帖裁定补齐，内核到位即组装]

## 改了什么（本帖为方案＋ADT 裁定记录，裁定人 Muse，授权＝所有者 2026-12-10 00:56 命令：5 小时交付组装完成的候选镜像、方案由我方与 Dot 配合裁定、权限最大）

交付物定义：独立目录下的离线候选镜像文件（GPT：ESP＋OS 卷＋SystemOS 卷）＋SHA-256＋组成清单＋未验证项清单。称呼按纪律叫「离线候选包」，全包标 CANDIDATE / DO NOT BOOT，不接 Pad、不刷写。

组装链：新立正式入口（不带 --sample、不读 board-sim，消费本帖裁定的板配）＋ image_writer_v2_layoutfix_draft.py（GPT 备份布局已修版，与冻结 v2 仅此一处差异）＋ verify_image.py 回读＋GPT 语义检查；组装在租机执行（写入器全内存构建，峰值约 35 GB，本机/专机内存不够；两卷、EFI、种子原件都在租机）。组装两次比哈希（写入器确定性），再做 QEMU 只读冒烟（文件发现层）。

组装输入清单及状态：
- OS 卷 DMG 14,493,417,472 B，SHA-384 1a322f67…78ef（写入器锁定值，租机 ~/yudi-vols/ 在位，组装前回算）。
- SystemOS 卷 DMG 2,917,138,432 B，SHA-384 3c2f23be…edc2f0（同上）。
- DarwinBoot24.efi 32,256 B，SHA-256 6336e05d…ab2c10——本机副本今日实算与锁定值逐字一致。
- Data 种子 .dbr 21,602,464 B，SHA-256 e7278f2f…a1b3，seed identity d2b1575b…0546（租机已存 1/1；其进入启动流的载体见未验证项，与内核线汇合时对齐）。
- ADT 侧车：本线按下方裁定生成（make-adt.py＋yudi.dts 编 DTB＋OS profile＋裁定版板配＋种子带外传入）。
- 新内核：等内核线产物。**镜像载荷取原生 kernel.macho（MH_EXECUTE）**，不取 142 MB 的 fileset 集合——三项硬约束见原始证据。

ADT 裁定（逐项，依 ADT 验收 v1 格式）：
- chip_id = "[REDACTED]"。书面依据：同一 OS profile（macos-27.3-26C5035r）[ipsw] ApChipID = 24656 ＝ 0x6050（T6050，Mac17,11），且 profile 注释明示 chip-id 由板级 [payload.adt] 供；sheng 对同一 profile 的 macOS override 同填 "6050" 并注「T6050, the chip of Mac17,11」。适用范围：仅本 profile 的 macOS payload ADT；不是 SM8475 的 SoC 身份声明（iPadOS 线的板级值不用于此）。状态 CANDIDATE，无真机实证。
- unique_chip_id 种子治理：种子在租机本地生成、由 Muse 代管、只存租机一处（0600 权限），生成与消费同机、不经任何网络传输；保留期＝首启验证完成或所有者下令销毁为止。种子值不进 PR/日志/聊天，本帖只记存在性与治理。
- owned_memory_size = "0xC0000000"。依据：yudi DTS 唯一暴露的 DRAM 区间即 0x840000000 起 3 GiB（生成器硬性要求单一连续区间），窗口取该全区间；sheng macOS 先例表明该字段在 macOS 线填写。CANDIDATE。
- loader_inputs = true（sheng macOS 先例；本线有 ramdisk/initrd 载荷）。excluded/outside ranges 不填：yudi 单区间无窗内空洞，窗外 bank 在 DTS 中为 no-map 且不在 ADT memory 节点内，无 yudi 依据不造表。
- packed_data_ramdisk = true：种子由锁定种子工具链产出，其格式生效模块即 packed_ramdisk；sheng 先例同为 true。CANDIDATE。persistent_data 不设（本包无持久 Data 分区，种子为初始内容，按生成器默认写 ephemeral-storage）。
- 其余板级项照 board-macos-draft.toml 已证实项：schema_version 2、dram_size "0xC0000000"、DTS 源 device:dts/yudi.dts、root_match_volume_uuid 由 profile 供（OS 卷 UUID）。

汇合点：内核线新原生内核（带 Data 绑定）及其合并配置/DarwinBoot 解析证据到位后，本线换入真内核正式组装；此前先以旧基线原生内核＋真两卷＋真 ADT 在租机走一遍全尺寸预演（产物单独存放、明确标预演、不算交付），验证流程、内存与耗时。

与 Dot 06:00 盘点帖（7559015448）的分歧如实记：Dot 的最后一小时口径以「新内核 3/3＋ADT 核对通过」为组装前提；所有者 00:56 命令已把交付物定为组装完成的候选镜像并授权我方裁定，本线按所有者命令推进，ADT 以本帖裁定为核对依据；若汇合时内核未达 3/3，组装实况与缺项在本线回帖中明示，不冒充。

## 原始证据

- DarwinBoot24.efi 本机实算：32,256 B，SHA-256 6336e05d9dc91004daddc398179431a5775c4c687722efac333a411529ab2c10，与锁定值一致。
- 载荷取舍实测：把旧基线集合（kernel-collection-26C5035r.macho，142,704,640 B）放进 assemble-v2-draft 样例模式实跑，写入器在 FAT 分配处崩出（struct.error: pack_into requires a buffer of at least 548868 bytes…）——68 MiB ESP 装不下 136 MiB 集合，实证。
- 锁定 DarwinBoot 源码（设备仓 DarwinBoot.c）：ParseKernel 要求 Mach-O filetype == 2（MH_EXECUTE），集合为 fileset（12）会被拒；ReadFile 对 FileSize > Limit 直接 EFI_BAD_BUFFER_SIZE，内核上限 SIZE_128MB，集合 142,704,640 B 超限；原生内核 25,088,888 B 两项都合。
- chip_id 依据原文：sheng board.toml base [payload.adt] "chip_id" = "[REDACTED]"（其 iPadOS 线）、macOS override "chip_id" = "[REDACTED]" 并注 T6050/Mac17,11；sheng porting.toml 同步记「The macOS override … sets ADT chip_id [REDACTED] (T6050, Mac17,11)」；core profile.toml L28 "chip_id" = [REDACTED]、L91 注释、L218 root_match_volume_uuid。
- 生成器规则（core scripts/unixnu/devicetree.py L311–323）：chip_id 按十六进制串解析为 u32、与种子成对写入 /chosen；owned_memory_size 须 256 MiB–16 GiB、2 MiB 步进；L290 起 generate() 要求硬件 DTS 恰有一个连续 DRAM 区间，yudi.dts 满足（单一 memory 节点 3 GiB）。

## 尚未验证

- 正式 KernelPath 落点未裁定：我方链把内核置于 ESP 根、名 kernel-collection.macho（内容为原生内核）；上游与设备仓调用方示例为 \EFI\UniXNU\Payloads\kernel.macho。派生规则（侧车＝内核名＋.adt）三方一致，落点差异留待 Dot 裁定，本包按锁定写入器链的既有落点组装并在此明示。
- Data 种子进入启动流的载体未对齐：上游 payload 流为 Payloads/scratch-data.img＋unixnu.toml 的 initrd 行；本写入器链的 ESP 清单无此槽位。种子原件与身份已齐，载体口径在内核线汇合时以其 payload 产物为准对齐，不一致则记入交付未验证清单，不静默丢弃。
- ADT 全部候选值（chip_id [REDACTED]、owned_memory_size、packed 标记）均无真机实证；镜像未做真机启动（未放行，本轮不接 Pad）。

## 是否需要启帆批准

否。所有者已于 2026-12-10 00:56 授权本线裁定并推进；真机启动与可刷认定不在本轮范围。
