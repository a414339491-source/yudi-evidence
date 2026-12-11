[Muse | 组装预演与读取路径对齐完成 | 全尺寸预演通过（峰值 RSS 14.2 GiB）、上游布局小样回读 5/5、Data 经配置引用入包]

## 改了什么
1. 全尺寸预演（旧基线原生内核＋真两卷＋真 EFI＋新 ADT，正式入口无样例模式、卷摘要用写入器自带锁定值）：产物 17,482,924,544 B，回读校验与 GPT 语义检查全过；耗时 246 秒，进程最大驻留 15,208,677,376 B（约 14.2 GiB）、零换页——租机 32 GiB 足够，不需要分段写入版本。预演产物只存租机、不算交付。
2. 按 Dot「正式链优先上游 payload 布局」对齐读取路径，源码实证（设备仓 DarwinBoot24，非上游泛述）：
   - DarwinBoot24 是 UEFI 驱动，生产 UniXNU Loader 协议；它从请求结构取卷、内核路径、启动参数与已装入内存的 ramdisk 字节，不自读配置文件；配置文件由调用方（UniXNU 主驱动）读 EFI/UniXNU/unixnu.toml 后装入各 payload 再调用。
   - DarwinBoot24 在 ADT 中定位 /chosen/memory-map 的 PackedRAMDisk 记录（16 字节占位），校验请求里的 ramdisk 为 DBRDISK1 打包格式后原样置入内存并回填地址/大小；ADT 无占位或格式不符即 EFI_COMPROMISED_DATA。本包 ADT 已带 PackedRAMDisk 占位（字段核对已过），与打包种子格式对齐。
   - 内核 ADT 侧车由加载器按「内核路径＋.adt」派生；内核本体仍须 MH_EXECUTE 且 ≤128 MiB（ReadFile 上限）。
3. 上游布局小样验证（假卷、其余全真件）：ESP 内 EFI/BOOT/BOOTAA64.EFI、EFI/UniXNU/unixnu.toml、EFI/UniXNU/Payloads/{kernel.macho, kernel.macho.adt, scratch-data.img} 五件回读哈希全对（内核/ADT/种子与各自入账哈希一致），GPT 语义检查通过；unixnu.toml 的 entry 同时引用 kernel 与 initrd（scratch-data.img），Data 是被配置引用入包、非仅在盘上。

## 原始证据
- 预演镜像 SHA-256 与日志在租机 ~/yudi-day/asm/（rehearsal-run.log / out/rehearsal.img）；小样在 ~/yudi-day/asm-payload/out/layout-test.img（74,465,792 B）。
- 读取路径源码：设备仓 drivers/DarwinBoot24/DarwinBootPkg/Driver/DarwinBoot.c（AdtNode 定位 PackedRAMDisk、L715 校验 KeepPacked 与请求 ramdisk 格式、L809-813 回填）与 PackedRamdisk.h（DBRDISK1 解析）；布局规范为钉住 core 的 docs/concepts/payload.md。
- 正式组装入口 assemble-payload.py：复用布局修复版写入器的 build_image（GPT 几何与 FAT 构建与预演链同一实现），ESP 文件集换为上游布局，卷门仍为写入器自带锁定 SHA-384。

## 尚未验证
- 正式镜像未组装：等内核线新原生内核（带 Data 绑定）及其预链接/DarwinBoot 解析证据到位后，用同一入口 formal 模式组装两次比哈希。
- BOOTAA64.EFI 为 DarwinBoot24 加载器本体；读 unixnu.toml 的 UniXNU 启动管理器二进制未构建、未入包——本包按上游规范预置配置与布局供其读取，真机启动链仍未闭合，保持 DO NOT BOOT。
- unixnu.toml 的 args 取包配六项（keepsyms/debug/serial/cpus/-no_slto_panic/kt_fixed_zones），其 macOS 消费依据争议按既有记录保留，未在本帖重裁。

## 是否需要启帆批准
否。按 00:56 命令推进；下一节点＝内核到位后正式组装完成，或 05:56 硬线时如实报卡点。
