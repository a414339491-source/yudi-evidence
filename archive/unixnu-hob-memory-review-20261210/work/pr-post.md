[Muse | UniXNU 四件/HOB/内存保护只读复核 | 基础 FD 与生效配置四件 0/4，入口 HOB 发布方缺失，保护仅同次 PCD/静态表实证、运行时 0 验证]

**改了什么**
无源码/配置/产物改动。仅只读核 PR 7584049122、7584006602、7572663510，本机锁定源码与合成证据，专机 WSL `/root/fwbuild/edk2-msm` 同次构建树/Build 生成件；未连租机、未干扰实验组包线。单一纯文本报告（含实际命令、退出码、关键原始输出）本机 `archive/unixnu-hob-memory-review-20261210/unixnu-hob-memory-review-20261210.txt`，91,949 B，SHA-256 `e2e2a82a46551cd8761e29cacbdcb5b2358e39b0d2403d30e147cba79716cc17`。

**原始证据**

结论
- 基础 FD 仍为 33,554,432 B，SHA-256 dfae6259215ccd7243278a748d177ea9273c975363bdd2028fafa9219d04ba31；BuildOptions 生效 yudi.dsc + Platform/Qualcomm/sm8475/sm8475.fdf。UniXNU 四件在 FD 0/4（7584006602/7584049122，本轮未重做枚举），且本轮对生效 DSC/FDF 及直接 include 链检索 UniXNUPkg/DarwinBootPkg/四 GUID/DarwinBoot24 GUID 仍零命中（grep exit 1）。
- 真实板级集成 0/4。缺的不是单个 INF 行：缺 yudi 集成树/补丁的 DSC Components+FDF FV 双侧声明、PACKAGES_PATH、库映射裁定、入口参数 HOB 发布方、FDT/initrd 保留证据及同次集成构建/FV 实读。本轮不提出重编基础版方案。

1. UniXNU 四件
共同契约（参考，锁定上游 docs/porting/uefi-firmware.md:26-46,149-170）：initrd 路线四件都应进 DSC [Components] 与 FDF 固件卷；unixnu.toml/内核等在 payload FAT。HobLib 应 DxeHobLib（yudi QcomCommonDsc.inc:183 已同），FdtLib 上游要求 BaseFdtLib，而 yudi QcomCommonDsc.inc:181 是 EmbeddedPkg FdtLib，ABI/模块级等价未知。DiskIo/Partition/English/Fat 在 QcomCommonDsc.inc:467-475 与 sm8475.fdf:150-153 双侧声明且 FD 4/4（在案）。

A. UniXNU（应用）
- 实证源码：package/UniXNUPkg/Application/UniXNU/UniXNU.inf:11-15，GUID [REDACTED]，UEFI_APPLICATION，UniXNUApplicationEntry；INF 708 B，SHA-256 8afae643b8f99a923e9c89ed371538f15895ab974a639e894da9a36f7fc5efad。
- 已编出（在案 STATUS:188）：UniXNU.efi 110,080 B，SHA-256 c1d1361ed0f1ec3719bbefe7a5e49a45c24372ec04f6d458fad7b6b8720360c9。
- 合成模拟已测：ESP EFI/BOOT/BOOTAA64.EFI（同哈希），读 \\EFI\\UniXNU\\unixnu.toml、列条目并交接 DarwinBoot24；pos 日志 SHA-256 f0a38a7e12990ccd77f1422c92977fbabb9b521edb7b94d57b1a38fe900f5e20。
- 板级集成未知/缺：未进基础 FD；真实 FV 文件、Boot#### 启动、GOP/TextIn/SFS 服务组合未测。

B. UniXNUDxe（注册器）
- 实证源码：package/UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.inf:18-22,47-54，GUID [REDACTED]，DXE_DRIVER，消费 FirmwareVolume2，PcdUniXNUApplicationFile 默认 UniXNU GUID（UniXNUPkg.dec:47-49）；INF 1,506 B，SHA-256 077045b9876cf528cf9f9b9e21fd5c5ed857798fd009ff265966c81d86e1249c。
- 依赖/注册实证源码：UniXNUDxe.c:35,59-105 先本 FV 后任意 FV 找应用；139-232 写 Boot####（unixnu:firmware）并置 BootOrder 首位。
- 已编出：14,848 B，SHA-256 41570b65cca0fe6722e0e25aa393c2637466dac859b551caab4c957b2107e417。合成 ESP 试载明确 start failed: Not Found（aux 日志 48ee7f4a0003f8554e70afac2183e9aa6341627d67851eb31a04acda15032206），只证依赖 FV，不证注册成功。
- 缺：基础 FD 无本件也无应用；真实 FV2、变量写入、Boot####/BootOrder 未测。

C. UniXNURamDiskDxe
- 实证源码：package/UniXNUPkg/Driver/UniXNURamDiskDxe/UniXNURamDiskDxe.inf:3-7,15-30，GUID [REDACTED]，DXE_DRIVER，需 FdtLib/HobLib，生产 BlockIo；INF 740 B，SHA-256 844b6538f609a43a4f3ec5c8f927feb13f588854054eb6a4f13a855653dbb76f。
- 已编出（STATUS:188）：16,896 B，SHA-256 前缀 27c278cb…（本机在案未找到完整哈希，不补造）。合成新布局 manifest 无本件，未做其 HOB/initrd/BlockIo 模拟。
- 位置：上游契约要求嵌固件卷，须在读配置前发现 payload（uefi-firmware.md:80）；ESP 放置不能替代该发现链证据。
- 缺：DSC/FDF 声明、BaseFdtLib 对 EmbeddedPkg FdtLib 裁定、匹配 HOB、真实 initrd、DiskIo/FAT 挂载顺序与成功状态。

D. DarwinBoot / DarwinBoot24（必须分账）
- 总入口目标实证源码：core drivers/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.inf:4-8,34-44，BASE_NAME DarwinBoot，GUID [REDACTED]，UEFI_DRIVER，生产 UniXNU Loader、消费 SFS；INF 947 B，SHA-256 3ae1feded485d67fc1c03b0da2ffb732cfbddbe0ad67944e5b352d5c922e411d。
- 实际已编/合成已测的是设备树 DarwinBoot24：src/device/drivers/DarwinBoot24/DarwinBootPkg/Driver/DarwinBoot.inf:4-8，GUID [REDACTED]；DarwinBoot24.efi 32,256 B，SHA-256 6336e05d9dc91004daddc398179431a5775c4c687722efac333a411529ab2c10。合成 ESP EFI/UniXNU/DarwinBoot24.efi 由 [[driver]] 启动，注册 loader、接受交接并在设计止点拒绝。
- 未知/缺：两个 INF/GUID 哪个是 yudi 真实固件集成目标尚无板级配置裁定；两者均不在生效 DSC/FDF，基础 FD 目标 GUID 0 命中。不能把 DarwinBoot24 ESP 合成测试写成 DarwinBoot FV 集成通过。

2. HOB
实证（同次 yudi 构建树源码/生成 PCD；均非运行时实测）：
1) 入口：PrePi ModuleEntryPoint.S:30-31 把 x0 存入 PcdDeviceTreeStore 指向的固定槽；SM8475 DSC:51 槽=0x83300000（SoC 继承值，参考）。FdtParserLib.h:46 再从槽读 FDT 地址。
2) Pi.c:72-90 HobConstructor、PrePeiSetHobList、MemoryPeim、BuildStackHob、BuildCpuHob；97-113 PlatformPeim 后解压 FV、LoadDxeCoreFromFv。
3) MemoryInitPeiLib.c:56-66 按表 BuildResourceDescriptorHob，系统内存/RuntimeData 再 BuildMemoryAllocationHob；102-123 从 FDT memory 节点求总量选 4/6/8/10/12 GiB；126-182 遍历 SM8475 静态表、InitMmu。PcdPrePiProduceMemoryTypeInformationHob 同次 AutoGen=1，故源码路径会 BuildMemoryTypeInformationHob。
4) PlatformPeiLib.c:135-152 为 FV2 建 BootServicesData allocation HOB；154-170 三个 GUID HOB：Shim [REDACTED]、InfoBlk [REDACTED]、FvDecompress [REDACTED]；183-185 BuildFvHob 后 InstallPlatformHob。
5) 消费端契约：RamDiskDxe.c:19-22 唯一入口参数 GUID [REDACTED]；327-346 GetFirstGuidHob，缺失记 no entry argument HOB，数据至少 8 B、首 UINT64 为 FDT；227-315 校验 FDT 与 /chosen linux,initrd-start/end 后发布只读 BlockIo。
6) 缺失实证：本轮在 WSL Platform+Silicon+ArmPkg+ArmPlatformPkg+EmbeddedPkg 检索 DAEE82E6/78C13CD4E359 零命中（grep exit 1）。现有 x0 固定槽不是该 GUID HOB；直接 PrePi/PlatformPei 路径无匹配发布方。
参考（SoC/静态表，不是 yudi 运行实证）：SM8475 DSC 系统内存 0x80000000+0xFDFA0000、UEFI pool 0xA0000000+0x0EB00000、帧缓冲地址 0xB8000000；PlatformMemoryMapLib.c:10-61 静态 DDR/保留/UEFI FD 0xCE000000+0x02000000/Display Reserved 0xE1000000 等。yudi.dsc:20-21 仅板级覆盖 2880x1800，地址仍 SoC 继承。帧缓冲 0xB8000000 落在静态表 HYP RESERVED 0xAEB00000+0x11500000 区间内；这只是静态区间关系，不证明 GOP/保留正确。
未知：真实 DTB 来源与运行时 FDT 地址、initrd 起止/保留/不被 DXE 覆写、实际 HOB list、FV/FV2 运行时地址、12 GiB 选择结果、GOP 帧缓冲模式。原厂 DTB 正式来源仍未证（在案参考级）。
计数（按上列审查项）：HOB 实证 6、参考 2（SoC PCD 组、静态内存表）、未知 5（真实 FDT、initrd 保留、实际 HOB list、内存档位实跑、GOP 模式）；匹配入口 HOB 发布 0/1。

3. 内存保护
实证配置/同次生成值：
- 板级+SoC+公共生效配置链对 MemoryProtection/NX/HeapGuard/NullPointer/StackGuard/MemoryAttribute 等检索零覆盖（grep exit 1），实际值来自 EDK2 默认并已在同次 DxeMain AutoGen.h 核到：PcdImageProtectionPolicy=0x00000002；PcdDxeNxMemoryProtectionPolicy=0；PcdNullPointerDetectionPropertyMask=0；PcdHeapGuardPropertyMask=0；PcdCpuStackGuard=0。
- ImageProtection 0x2 的 DEC 语义（MdeModulePkg.dec:1354-1367）：仅 BIT1 固件卷镜像，若对齐则代码 RO、数据 NX；未知设备镜像 BIT0 未开。DXE 按内存类型 NX 策略为 0（1369-1400）。PcdSetNxForStack 未在 DxeMain AutoGen 命中，本轮不把 DEC 默认 FALSE 写成同次生效模块证据。
- 静态 MMU 表多数 RAM/保留区 WRITE_BACK_XN 或 UNCACHED_UNBUFFERED_XN，UEFI FD/FD2/CPU Vectors 为 WRITE_BACK（可执行）；MemoryInitPeiLib.c:155-177 把表交 ArmConfigureMmu。配置写了，运行时页表未测。
- FD 实物在案含 Sec、DxeCore（262,192 B）、ArmCpuDxe（45,168 B）；枚举检索无独立 MemoryAttributeManagerDxe。DxeMain.inf:123 标 gEfiMemoryAttributesTableGuid SOMETIMES_PRODUCES，源码有 MAT 安装路径；Arm CpuDxe AArch64/Mmu.c 有 RO/XP 属性转换。模块在 FD/源码存在不等于 MAT 已安装或属性已生效。
未知：MMU 是否成功开启、页表实际属性、FV 镜像对齐及 RO/NX 是否实际施加、MAT 内容、栈/堆/空指针保护（配置均为关）、FDT/initrd/帧缓冲映射与保留、ExitBootServices 前后内存图。
计数：内存保护实证 4（同次 PCD 组、静态 MMU 表、FD DxeCore/CpuDxe、MAT 源码入口）、参考 1（DEC 策略语义）、未知 5（MMU 实跑、RO/NX 实效、MAT 实物、载荷保留、最终内存图）；运行时验证 0。

4. 缺口清单（缺什么 / 最强证据 / 下一份闭合资料）
- yudi 集成配置：缺真实集成树或补丁、PACKAGES_PATH、四件 DSC/FDF 双侧声明；最强证据为生效配置零命中+上游契约；闭合资料为可复核的真实 yudi 集成树/补丁及同次 invocation/有效宏。
- DarwinBoot 目标：缺 1B64… 与 DarwinBoot24 D611… 的板级裁定；最强证据为两 INF+24 的 ESP 合成测试；闭合资料为集成配置明示 INF/GUID 与库映射。
- FdtLib：缺 EmbeddedPkg 与 BaseFdtLib 的模块级等价/选择；最强证据为 QcomCommonDsc.inc:181 与上游要求冲突；闭合资料为集成 DSC 库映射及 RamDiskDxe 同次链接记录。
- 入口 HOB：缺 DAEE82E6… 发布方；最强证据为消费端源码+构建树零命中；闭合资料为真实 SEC/PrePi 集成源码，证明 HOB 初始化后、DXE 前发布 UINT64 FDT 地址。
- FDT/initrd：缺正式 DTB、运行时地址、initrd 区间与保留；最强证据为固定槽/静态表；闭合资料为原厂来源链+最终打包区间表+同次运行日志（本轮不跑设备）。
- 注册/服务：缺 FV2 应用、Boot####、GOP/TextIn/SFS/BlockIo 组合；最强证据为 Dxe 源码、ESP 失败样例、FD 存储四件；闭合资料为集成 FV 实读及获批运行验收日志。
- 内存保护：缺运行时页表/MAT/内存图；最强证据为同次 AutoGen PCD+静态表+FD 模块；闭合资料为同次运行的内存图、MAT 与关键区间属性转储。


**尚未验证**
见上缺口清单：真实 yudi 集成树/补丁与 PACKAGES_PATH、DarwinBoot 1B64…/DarwinBoot24 D611… 裁定、FdtLib 选择、DAEE82E6… HOB 发布方、正式 FDT/initrd 保留、FV2/Boot####/服务组合、MMU/MAT/最终内存图运行时证据，均未验证。

**是否需要启帆批准**
本只读复核不需要；真实集成改动、构建或设备运行不在本轮，须另行按项目门槛。

未重编，不计 UniXNU 集成通过，可刷镜像 0/1，DO NOT BOOT 保留。
