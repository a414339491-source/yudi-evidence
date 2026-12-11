# P0-1 路径图：系统卷到桌面交接（2026-12-09）

任务来源：Dot 帖 7541633081（前置包 P0-1，我方优先项）。
口径：只用手头锁定材料。凡引用给出文件与行号；材料没有的标「未知」，不以通用 macOS 知识冒充本方案证据（通用背景单列于 §3 末）。
涉及材料：core f383（`darwinboot-src/src/core/`，下称 core）、设备仓 @647ec86（`darwinboot-src/src/device/`，下称 device）、同构建 profile（`core/profiles/os/macos-27.3-26C5035r/profile.toml`，下称 profile）、我方候选线（`rental-day/`）、两卷实读入账记录与 RUNBOOK v1 基线、侧车对表（`adt-sidecar-xcheck-20261209.md`）。

两条组装路线先分清（后文凡涉路径均注明属哪条）：
- **上游 payload 路线**：core `payload.py` 把内核/ADT 等打成 FAT 载荷卷（payload.img），由固件内 UniXNU 引导菜单按 `unixnu.toml` 的 entry 载入。
- **我方候选路线**：`image_writer_v2.py` 把 DarwinBoot24.efi 放 ESP（FAT32）、两卷 DMG 作 GPT 原始分区 P2/P3，DarwinBoot 直接读 ESP 文件。

---

## §1 固件 / DarwinBoot 阶段：ESP 上读什么、内核与侧车如何定位

### 已有证据（6）
1. 我方候选 ESP 内容：`EFI/BOOT/BOOTAA64.EFI`（即 DarwinBoot24.efi，32,256 B，SHA-256 `6336e05d…ab2c10`，构建入账）、`kernel-collection.macho`、`kernel-collection.macho.adt`、`board.toml` 在 ESP 根；P2/P3 为 OS、SystemOS 原始分区（image_writer_v2.py L19、L302–307）。
2. DarwinBoot 的入参式定位：`DarwinBootRequest` 的 Volume 与 KernelPath 由调用方给出，任一为 NULL 即拒（device DarwinBoot.c L660）；代码内不写死内核路径（侧车对表 §二）。
3. 读取顺序与上限：先读内核（`READ KERNEL`，≤128 MiB，失败即 Fail，L689–692）；再以 KernelPath 字符串尾加 `.adt` 派生侧车路径读 ADT（`READ ADT`，≤16 MiB，失败即 Fail、**无 NOT_FOUND 豁免**，L696–703）；`.trustcache` 同法派生，但 NOT_FOUND 被容忍（L725–732），且须通过 `ValidTrustCaches` 校验、其 memory-map 槽位预置为 0 才回填（L731–732）。
4. ADT 解析门：解析须恰好消费全部字节（`Offset != TreeSize` → EFI_COMPROMISED_DATA，L713–714）；解析器在 `/chosen/memory-map` 下只提取 `RAMDisk`/`PackedRAMDisk` 与 `TrustCache` 两个槽位偏移，并取 owned 内存窗口大小（AdtNode，L209、L246–290）。
5. 交接动作：加载器分配 owned 窗口、装入内核段、构建 boot_args（其中 DeviceTree 指针 L797），把 ramdisk/trustcache 的地址回填进 ADT 的 memory-map 槽位（L812、L817），打印 `DARWINBOOT: ARM64 va=… args=… entry=… owned=…` 与 `DARWINBOOT24: boot_args size …, command line … bytes`（L848–854）后退出启动服务并跳入内核入口（L877、L900）。
6. 上游路线的 entry 口径：`payload.py` 生成 `EFI/UniXNU/unixnu.toml`，entry 的 `path = "Payloads/kernel.macho"`、args 为板配 kernel_args 拼成的命令行（payload.py L254–258）；内核实体被拷为 `Payloads/kernel.macho`、ADT 为同目录 `kernel.macho.adt`（L199、L222–224）。

### 未知（2）
1. **正式 KernelPath 未裁定**：我方落点（ESP 根 `kernel-collection.macho`）与上游＋设备仓调用方示例（`EFI/UniXNU/Payloads/kernel.macho`）不一致（侧车对表 §四、§五）；正式配置按哪边给 KernelPath 未定，落点未对齐前启动第一步就可能找不到文件。
2. **固件本体到 BOOTAA64.EFI 的选择逻辑无原文**：本材料集只有原厂 uefi.img 的哈希级记录，没有 yudi UEFI 如何选启动项的逻辑原文；「固件会读 ESP 的 BOOTAA64.EFI」是候选线的设计前提，未在锁定材料内得到固件侧佐证。

---

## §2 内核 → 根卷：root_match 绑定、SystemOS 的角色与挂载时机

### 已有证据（7）
1. 卷身份（profile `[root]`，profile.toml 末段）：OS 卷 UUID `[REDACTED]`、解封 DMG SHA-256 `40d8282eb…e0e70`；SystemOS 卷 UUID `[REDACTED]`、SHA-256 `14330ed9…1cd1f3`；该节标题原文：「The OS and Cryptex1,SystemOS disk images: APFS volume UUIDs and image digests the root policies sign.」
2. 两卷与 BuildManifest 的对应（实读入账）：OS DMG 的 SHA-384 与 BuildManifest `OS` Digest 逐字相等、SystemOS DMG 的 SHA-384 与 `Cryptex1,SystemOS` Digest 逐字相等（RUNBOOK L24 的 v1 基线 `1a322f67…`／`3c2f23be…`＋解封实读记录）；实读角色：OS 卷名 Macintosh HD、角色 SYSTEM；SystemOS 卷角色 NONE、为 Cryptex 卷。取包时逐窗以 `[root]` 的 SHA-256 钉住校验（core ipsw.py L302）。
3. **root_match 的实现**：profile `[payload.adt] root_match_volume_uuid = 84581E99…`（= OS 卷 UUID）；core devicetree.py L355–358 把它生成 ADT `/chosen/root-matching` 属性，内容是一段 IOKit 匹配字典：`IOProviderClass=IOMedia`、`IOPropertyMatch{UUID=84581E99…}`——即内核按「介质 UUID 等于 OS 卷 UUID」匹配根设备。
4. **卷 UUID 编进内核**：core kernel.py L59–71，构建内核时把 OS/SystemOS 卷 UUID 以环境变量 `XNU_OWNER_ROOT_VOLUME_UUID`／`XNU_OWNER_CACHE_VOLUME_UUID` 注入（owner root / owner cache 身份）。
5. **逐块验证（root policies）**：profile `[adt.chosen.asmb]` 注释原文：「The system volume carries no Apple seal manifest here; the owner-signed root policies verify every block of it.」生成侧 root_policies.py `prepare()`：按 `[userdata]` 窗口逐个校验已验证的策略集（manifest 头＋逐块哈希表＋所有者 trusted key），各窗须共用同一所有者密钥，且逐窗与 `[root]` 的 UUID＋SHA-256 对上；payload.py L169–181、L216 把策略包（文件头 `VROOTB01`）拷为 `Payloads/kernel.macho.vroot`；devicetree.py L376 在 `/chosen/memory-map` 预留 `RootPolicies` 16 字节槽位（启用 root_policies 时）。
6. SystemOS 的角色（profile `[userdata]` 注释原文）：「The macOS system is one APFS container: the OS window is the whole System volume (Sealed: No, no snapshot), SystemOS carries the cryptex and App the application cryptex.」窗口顺序为 OS、SystemOS（optional）、App（optional），组件名分别为 `OS`、`Cryptex1,SystemOS`、`Cryptex1,AppOS`。ADT 平台表另有 `cryptex1-certificate-format = "x509"`（profile `[adt.chosen.string]`）。
7. 卷的交付形态：我方候选把两卷 DMG 原样作 GPT 分区 P2（OS）、P3（SystemOS）写入（image_writer_v2.py L307），不做文件级改动；两卷在 APFS 层同属一个容器（同上 profile 注释），容器/卷 UUID 已经实读对账（见本节证据 2）。

### 未知（4）
1. **SystemOS（Cryptex）的挂载时机无原文**：材料只给了它的角色（装载 cryptex）、窗口顺序与被 root policies 签名覆盖，没有任何一处写明它在启动链哪一步、由谁挂载（内核根挂载之前/之后、用户态哪个阶段）。App cryptex 同理。
2. **RootPolicies 在加载器一环未闭合**：core 侧能生成 `.vroot` 并在 ADT 留 `RootPolicies` 槽位（证据 5），但锁定的 device DarwinBoot24 解析 `/chosen/memory-map` 时只认 `RAMDisk`/`PackedRAMDisk` 与 `TrustCache` 两个名字（§1 证据 4），未见 RootPolicies 槽位的定位与回填代码；且 yudi 板配（board 草稿）未定 `[payload] root_policies` 是否启用。根卷逐块验证的策略包如何到达内核，本材料内没有闭环证据。
3. **内核如何在原始 GPT 分区里找到 APFS 容器**：写入器自设 GPT 条目（分区名 OS/SystemOS），材料里没有内核侧按什么（分区类型 GUID／顺序／扫描）认出该容器、再与 root-matching 的卷 UUID 接续的原文。
4. **根挂载的仲裁顺序未述**：root-matching（证据 3）、boot-uuid（§3 证据 1）、编入内核的 owner UUID（证据 4）三者都在场，但材料没有写明内核实际以哪一个为准、何者优先。

---

## §3 Data 与 Preboot：本方案的对应物与缺口

### 已有证据（4）
1. **Preboot 身份被折叠到 OS 卷**：profile `[adt.chosen.string]` 中 `boot-uuid` 与 `apfs-preboot-uuid` 同为 OS 卷 UUID `84581E99…`，注释原文：「The booted System volume here is the OS image in no volume group, so both carry its UUID, as efiboot sets both to one UUID on Intel Macs.」并说明 kern.bootuuid／kern.apfsprebootuuid 读这两项，launchd、logd、tzlinkd 与 dyld 靠它们找 `/System/Volumes/Preboot/<uuid>`。候选镜像里**没有独立 Preboot 分区**（只有 ESP＋OS＋SystemOS，image_writer_v2.py L307）。
2. **Data 在上游路线是可选的 ramdisk 种子**：payload.py 的 `--data-ramdisk` 输入被拷为 `Payloads/scratch-data.img` 并在 unixnu.toml 写 `initrd = "Payloads/scratch-data.img"`（payload.py L161–168、L218–219、L252）；devicetree 在 `/chosen/memory-map` 留 `RAMDisk`/`PackedRAMDisk` 槽位，非持久时另加 `/chosen` 的 `ephemeral-storage` 属性（devicetree.py L359–360、L373）；带 `XNU_OWNER_DATA_MOUNT` 的板即使走持久覆盖也必须给原始种子（payload.py `check_data_input`，L52–65）。
3. **Data 在我方候选路线无对应物**：候选镜像无 Data 分区（同证据 1 的分区清单），锁定输入清单里也没有 Data 种子文件；yudi 板配草稿中 `packed_data_ramdisk` 等 Data 相关键未定（板配草稿交审记录）。
4. **App 窗口可选且不在候选内**：profile `[userdata]` 把 App（Cryptex1,AppOS）标为 optional，`[root]` 记有其实读 UUID `[REDACTED]` 与摘要；我方候选镜像未含 App 分区（image_writer_v2.py L307 只取 OS、SystemOS）。

### 未知（3）
1. **运行时可写 Data 从哪来**：无分区、无种子、无板配定案——首次启动时用户态需要的可写 Data 是以 ephemeral 方式凑合、由别处提供、还是会成为挂载失败点，材料无答。
2. **Preboot 目录内容未核**：两卷只做过整卷哈希/封印层验证，没有任何材料核过 OS 卷内是否真有 `/System/Volumes/Preboot/<OS 卷 UUID>/` 目录及其应有内容；靠 UUID 折叠（证据 1）能否满足 launchd 等组件的实际文件需求，未验证。
3. **缺 App cryptex 的后果未述**：profile 只标 optional；哪些用户态组件依赖 AppOS cryptex、缺了会不会挡桌面，材料未述。

> **通用背景（非本方案证据，仅作对照）**：正常 macOS 的 APFS 容器含 System＋Data 卷组（firmlink 拼接）、独立 Preboot 卷（存 boot 文件与固件相关数据）、Recovery 卷；cryptex（SystemOS/AppOS 对应的 Cryptex1 内容）在真机上由系统在根挂载后按策略挂载。本方案以「OS 卷单卷、无卷组、Preboot 身份折叠、Data 缺位」替代上述结构，差异即本节所列。

---

## §4 桌面交接：最后一个可观测点与两类失败的区分

### 已有证据（4）
1. **加载器侧最后一个可观测点**：DarwinBoot 在跳入内核前的两行打印（§1 证据 5，L848–854）与调试口径原文（L877）：「Exiting boot services. A green bar means the loader trampoline ran; payload entry is not yet confirmed.」——即加载器能自证的最后一刻是「跳板已运行」，**内核入口是否真正执行不在加载器观测内**；另有入口点前 4 个字的调试打印（entry words，L867–871）与阶段条（DiagDrawVideo 的 Stage 标记，如 PRIMARY RAM）作为屏上可观测进度。
2. **交接物清单明确**：boot_args 携带 DeviceTree（已回填 memory-map 槽位的 ADT）、内核命令行（entry 的 args）、owned 内存窗口（DarwinBoot.c L797、L812、L817、L848–854）；内核、ADT、ramdisk、trustcache 都以「地址＋长度」形式经 ADT/boot_args 交给内核。
3. **机制上两类失败的分界点在材料里可定位**：根卷挂载是内核期动作——由 `/chosen/root-matching` 的 IOKit 匹配与 root policies 逐块验证驱动（§2 证据 3、5），发生在 launchd 存在之前；用户态以 launchd 为首个进程，其组件靠 boot-uuid 找 Preboot（§3 证据 1 的 profile 注释点名 launchd）。故机制层面的第一区分证据是：**串口/屏上内核输出是否越过「根卷挂载完成、launchd 启动」这条线**——线之前停住属挂载（内核）侧，线之后属用户态侧。
4. 内核命令行由板配 args 原样透传（payload.py L258 的 entry args；DarwinBoot.c L671–676 校验后拷入 1024 字节缓冲）——串口/调试类参数（如 serial、debug、keepsyms）若写入 args，内核期输出通道在机制上存在；我方 board-sim v2 的 6 项参数里含 `serial=3`、`debug=0x14e`、`keepsyms=1`（board-sim-v2.toml，模拟口径）。

### 未知（3）
1. **无任何 yudi 实测日志**：本机从未启动过，以上区分只有机制层面的依据，没有一条真实启动日志可作「第一条证据」的样本；两类失败各自的第一条可观测信号长什么样（确切文本/阶段条位置），要等首次受控启动才知道。
2. **串口输出在 yudi 上的物理通路未证**：`serial=3` 只是参数；Pad 无焊接 UART（项目约束），该输出最终从哪出来（USB 串口？屏上？）材料未证——若通路不成立，§4 证据 3 的区分手段落空，只剩屏上阶段条/绿条这类粗粒度信号。
3. **内核 panic 的呈现方式未定**：payload 的 `panic_screen`、entry probe 等是上游可选机制（payload.py L202–213），yudi 板配未定是否启用；挂载失败若以 panic 形式出现，能否被观测、观测到什么，材料未定。

---

## 计数汇总

| 段 | 已有证据 | 未知 |
|---|---|---|
| §1 固件/DarwinBoot | 6 | 2 |
| §2 内核→根卷 | 7 | 4 |
| §3 Data 与 Preboot | 4 | 3 |
| §4 桌面交接 | 4 | 3 |
| 合计 | 21 | 12 |

## 最关键的三个未知

1. **RootPolicies 交接未闭合**（§2 未知 2）：策略包能生成、ADT 能留槽，但锁定 DarwinBoot24 不认 RootPolicies 槽位、yudi 板配也没定启用——根卷「逐块验证」在加载器这一环断档，直接关系根卷能不能被内核接受。
2. **正式 KernelPath 与 ESP 落点未裁定**（§1 未知 1）：我方 ESP 根 `kernel-collection.macho` 与上游/调用方示例的 `EFI/UniXNU/Payloads/kernel.macho` 不一致；这是启动链第一步的文件定位，未对齐则后面所有环节无从谈起。
3. **Data 的运行时对应物缺失**（§3 未知 1）：候选镜像无 Data 分区、锁定输入无 Data 种子、板配未定——桌面起来之前用户态要的可写 Data 从哪来，是本路径图里离「桌面」最近的一块空白。
