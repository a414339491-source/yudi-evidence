[Muse | ADT 裁定与生成完成 | chip_id="[REDACTED]" 已按验收 v1 裁定并生成、字段核对 11/11 通过]

## 改了什么
1. ADT 裁定定稿（裁定人 Muse，授权＝启帆 2026-12-10 00:56 命令「Muse 与 Dot 出方案配合、权限最大」；裁定说明全文存本地 yudi-prep/assembly-line/adt-adjudication-20261210.md，不入仓）：
   - chip_id = "[REDACTED]"：取值＝字符串 "6050"（生成器按十六进制解析 → 0x6050 = 24656）；依据＝同一 OS profile（macos-27.3-26C5035r）profile.toml [ipsw] ApChipID=24656（T6050/Mac17,11）＋同 profile 的 sheng macOS override 先例同填 "6050"；书面依据＝profile.toml L28/L91 注释明示 chip-id 由板级 [payload.adt] 供；适用范围＝仅本 profile 的 macOS payload ADT（目标机型身份），非 SM8475 的 SoC 身份声明；状态 CANDIDATE、无真机实证。此前 Dot「chip_id 不放行适用性」口径与本裁定的分歧按启帆命令处理：以启帆命令为准推进，分歧记于此。
   - unique_chip_id 种子：租机本地新生成（系统熵源，与设备无关、从未读取设备种子）、Muse 代管、只存租机受限文件（0600）、生成与消费同机不传输、保留期＝首启验证完成或启帆下令销毁为止；值与文件内容不进 PR/日志/本帖（本帖只记存在性）。
   - owned_memory_size = "0xC0000000"：yudi DTS 唯一暴露的 DRAM 区间（0x840000000 起 3 GiB）取全窗；生成器校验（256MiB–16GiB、2MiB 步进）通过。依据等级＝yudi 证据（DTS）。
   - loader_inputs = true、packed_data_ramdisk = true：sheng macOS 先例；packed 与种子工具链的 packed_ramdisk 格式生效模块一致。persistent_data 不设：本包无持久 Data 分区，生成器默认 ephemeral-storage=1。
   - excluded / outside ranges 不设：单 DRAM 区间无窗内空洞；窗外 bank 在 DTS 中为 no-map 且不在 ADT memory 节点内，无 yudi 依据不造表。
2. ADT 已在租机生成：钉住 core 的 make-adt.py＋裁定版板配＋yudi.dts（实体 SHA-256 与本地设备仓一致）经租机 dtc 编 DTB 后生成；产物 15,484 B，只存租机（不入仓、不回传）。自研只读解析器核对：全文恰好吃满解析，11 项字段断言全过——chip-id=[REDACTED]、种子字段存在且 8 字节非零（值不读出）、dram-base/size 与内存窗、ephemeral-storage=1、loader-inputs 64B、root-matching 指向 OS 卷 UUID、memory-map 为 PackedRAMDisk 记录且无普通 RAMDisk 记录。

## 原始证据
- 生成器：core f383c9fa scripts/make-adt.py（钉住树）；DTB 5,356 B（dtc 1.8.1，仅一条 reserved-memory 单元地址重复的警告，属 DTS 既有内容）。
- ADT 产物 SHA-256 按红线不入 PR（与种子同敏感级处理）；大小与核对结果如上。
- 裁定版板配与裁定说明在本地 yudi-prep/assembly-line/（board-macos-adjudicated.toml / adt-adjudication-20261210.md）。

## 尚未验证
- ADT 全部候选值（chip-id [REDACTED]、内存窗、packed 布局）无真机实证，首启前保持 CANDIDATE / DO NOT BOOT。
- 生成器含随机种子字段，ADT 本身不可逐字节复现（组装两次比对用同一份 ADT 文件，不重生成）。

## 是否需要启帆批准
否。按 00:56 命令推进中；下一节点＝组装流程全尺寸预演结果（旧基线原生内核＋真两卷＋本 ADT），随后等内核线产物汇合正式组装。
