# ADT 裁定说明（yudi macOS 候选包，2026-12-10）

裁定人：Muse。授权：所有者 Tom 2026-12-10 00:56 命令（5 小时交付组装完成的候选镜像；Muse 与 Dot 出方案配合；A/B 与方案我方裁定；权限最大）。裁定记录同步发 PR #2 帖 7559237099。本文件与生成的 ADT 同为敏感件，只存本地/租机，不进 Git。

## 一、chip_id

- 取值：`"6050"`（生成器按十六进制解析 → u32 0x6050 = 24656）。
- 书面依据（可追溯）：
  1. 本板 os_profile `macos-27.3-26C5035r` 的 profile.toml：[ipsw] 段 `"chip_id" = [REDACTED]`（L28），即 Mac17,11 的 ApChipID（T6050）；L91 注释明示「The chip-id is the board's [payload.adt] chip_id」——该字段由板级供值，且其语义是目标机型（Mac17,11）的芯片身份，不是宿主 SoC 身份。
  2. sheng（本项目另一块板）对同一 profile 的 macOS override：`"chip_id" = "[REDACTED]"`，注释「T6050, the chip of Mac17,11」；其 porting.toml 同步记「The macOS override … sets ADT chip_id [REDACTED] (T6050, Mac17,11)」。
- 适用范围：仅 profile macos-27.3-26C5035r 的 macOS payload ADT。与 SM8475 的 SoC 身份无关（SM8475 是宿主 SoC 型号，另一命名空间）；iPadOS 线的板级值（如 sheng 的 "8142"、yudi 设备仓旧值 0x8010）不适用于 macOS 线。
- 证据等级：项目内同 profile 先例＋profile 自带书面指引（强旁证）；无 yudi 真机实证 → CANDIDATE。
- 此前 Dot 口径「chip_id 不放行适用性」（帖 7535224211）与验收 v1（帖 7539881101）的四要件（取值＋裁定人＋书面依据＋适用范围）本裁定逐项补齐；分歧与裁定已在 PR 方案帖如实记明，最终以所有者本次命令为准。

## 二、unique_chip_id 种子治理（按 ADT 验收 v1）

- 来源：生成时在租机本地以系统熵源新生成（64 位），与任何设备无关（本机设备种子从未读取，设备侧冻结）。
- 持有人：Muse 代管。
- 存放：只存租机一处 `~/yudi-day/adt-seed/seed.hex`，权限 0600；不进 Git/PR/日志/聊天/截图；本说明只记存在性。
- 传递方式：无跨机传递——在租机上生成、在租机上消费（make-adt.py 经环境变量 UNIXNU_UNIQUE_CHIP_ID 传入，命令行与日志不落值）。
- 保留期：首启验证完成或所有者下令销毁为止；到期处置在 PR 只记「已销毁」事实。
- 说明：该种子是本候选包的平台标识种子（与 sheng 用 Actions secret 供种同性质），不是从 Pad 读取的设备唯一标识——设备冻结口径不变。

## 三、板级参数逐项（yudi 证据 / 参考 / 未知）

| 参数 | 取值 | 依据与等级 |
|---|---|---|
| schema_version | 2 | 已证实（core payload.py 分支；设备仓 board.toml 同） |
| board.name / soc / os_profile | yudi / SM8475 / macos-27.3-26C5035r | 已证实（设备仓现行记录） |
| device_tree.source | device:dts/yudi.dts | 已证实（实体 SHA-256 8a3f6c24…，Mac 原生补测第 4 项换此 DTS 后 PASS） |
| payload.dram_size | 0xC0000000 | 已证实（DTS 唯一 memory 节点 reg size；生成器交叉核对） |
| payload.adt.chip_id | "6050" | 见第一节，CANDIDATE |
| payload.adt.unique_chip_id | "required"（占位声明） | 已证实（生成器语义） |
| payload.adt.owned_memory_size | 0xC0000000 | yudi 证据：DTS 唯一暴露区间 3 GiB，窗口取全区间；参考：sheng macOS 同字段有填（其值 6 GiB 为其板内存图，不搬）。CANDIDATE |
| payload.adt.loader_inputs | true | 参考：sheng macOS override；本线有 ramdisk/initrd 载荷。CANDIDATE |
| payload.adt.packed_data_ramdisk | true | yudi 证据：Data 种子由锁定种子工具链产出，其格式生效模块为 packed_ramdisk（工具链盘点帖在案）；参考：sheng base 同为 true。CANDIDATE |
| payload.adt.persistent_data | 不设 | 本包无持久 Data 分区；生成器默认 ephemeral-storage=1。口径项 |
| owned_memory_excluded_ranges | 不设 | yudi 证据：单连续区间无窗内空洞；sheng 的 64 槽源于其跨 bank 窗口，不适用 |
| owned_memory_outside_ranges / _reserved | 不设 | 未知：窗外 bank 的 XNU 采纳无 yudi 证据，不造表 |
| root_match_volume_uuid | （profile 供）[REDACTED] | 已证实（与 OS 卷 UUID 实读一致） |
| GOP/显示参数 | 不在本 ADT 板级另设 | 未实测 → 全包标 CANDIDATE / DO NOT BOOT |

## 四、生成与验收

- 生成：租机上以 core 的 make-adt.py（钉住 f383c9fa 树）合并 profile＋本裁定版板配，DTB 由 yudi.dts 编得，种子经环境变量带外传入，并带 --data-ramdisk（Data 种子在启动流内，ADT 写 RAMDisk 映射记录；packed 标记见上）。
- 验收（按 v1）：同一份受控 ADT 在租机实算 SHA-256；以锁定 DarwinBoot 的 ADT 解析路径只读解析（内核线 step 05 的 DarwinBoot 探针同源），关键字段与本裁定逐项核对，只回匹配状态、不转储敏感字段（unique-chip-id 只核存在与长度，不回值）。
- 解析过 ≠ EFI 已执行/设备已启动；真机放行另行验收。
