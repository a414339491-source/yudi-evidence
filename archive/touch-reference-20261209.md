# yudi 触控参考（离线对照）

日期：2026-12-09
范围：只读离线对照。来源三条——①原厂包 V14.0.3.0.TMHCNXM（本机提取子集＋专机官方线刷包全清单）；②小米公开内核源码 MiCode/Xiaomi_Kernel_OpenSource 分支 `yudi-t-oss`（HEAD `202c7eaa479bdee197467e5e9c044a0d07234bf6`）；③小米官方开源索引（MiCode 仓 README 设备表）。
红线：触控确切料号在任何来源中均无原文支持，本文不下料号结论；sheng 的 NT36532E 不作 yudi 证据。

## 1. 总线

- 触控节点挂在 Qualcomm QUPv3 GENI SPI 上：原厂板级 DTS（`[REDACTED_PATH] dtbo entry 40 反编译）中 `novatek@0` 位于 `qupv3_se4_spi: spi@990000`（SE4）之下，`reg = <0x00>`（片选 CS0），`status = "ok"`（yudi.dts:12991、13011–13014）。
- 速率上限：`spi-max-frequency = <0x927c00>` ＝ 9,600,000 Hz（9.6 MHz）（yudi.dts:13015）。
- 中断与引脚：`novatek,irq-gpio = <0x3c 0x15 0x2001>`；`pinctrl-names = "pmx_ts_active", "pmx_ts_suspend"`（yudi.dts:13016–13019）。
- 面板关联：节点含 `panel = <0x604>` 句柄（yudi.dts:13026）。
- 公开主线 DTS（sm8450-mainline/fdt 的 yudi.dts，Dot 帖 7538490890 引用）同样为启用的 GENI SPI＋Novatek 节点、SPI 最高 9.6 MHz、支持笔——与原厂 DTS 一致。

## 2. 芯片协议

- 系列定性（原厂原文）：板级 overlay fragment@33 为 `novatek@0`，`compatible = "novatek,NVT-ts-spi"`（原厂 dtbo；反编译 DTS yudi.dts:13012 同）。控制器系列＝Novatek NVT-ts（SPI），此为系列级、非料号级。
- 量产测试判据子节点：`novatek-mp-criteria-597B@0`，`compatible = "novatek-mp-criteria-597B"`，`X_Channel = <0x3c>`（60）、`Y_Channel = <0x28>`（40）、`IC_X_CFG_SIZE = <0x3c>`、`IC_Y_CFG_SIZE = <0x28>`（yudi.dts:13028–13036）。「597B」是 MP 测试判据集名，不是芯片料号（Dot 帖 7538490890 已定性）。
- 驱动源码（小米公开源码 `yudi-t-oss`，`drivers/input/touchscreen/nt36xxx/`）：NT36xxx 家族通用驱动，I2C 与 SPI 两变体并存（Kconfig 的 `TOUCHSCREEN_NT36XXX_I2C`／`TOUCHSCREEN_NT36XXX_SPI`；Makefile 分别生成 `nt36xxx-i2c.o`／`nt36xxx-spi.o`）。SPI 变体由垫片文件构成：`nt36xxx_spi.c` 全文仅 `#define NVT_NT36XXX_SPI`＋`#include "nt36xxx.c"`，另有 `nt36xxx_spi_fw_update.c`、`nt36xxx_spi_ext_proc.c` 两个同型垫片。
- 匹配表原文（驱动源码）：SPI 表 `nvt_spi_match_table`（nt36xxx.c:5968）与 I2C 表 `nvt_match_table`（nt36xxx.c:3395）均只有一条 `{ .compatible = "novatek,NVT-ts" }`；SPI 的 `id_table` 名为 `NVT-SPI`（`NVT_SPI_NAME`，nt36xxx.h:286）。
- **口径冲突（如实记录，未定）**：原厂 DTS 的 compatible 是 `novatek,NVT-ts-spi`，该字符串在 nt36xxx 驱动源码全文中零命中；驱动两张匹配表都只写 `novatek,NVT-ts`。两者如何对上，手头材料定不了（实际模块二进制的匹配表能定——该材料缺，见文末缺口）。
- **变体口径冲突（如实记录，未定）**：该分支的 yudi 配置 `arch/arm64/configs/vendor/yudi_GKI.config` 第 373–374 行是 `CONFIG_TOUCHSCREEN_NT36XXX_I2C=m`、`# CONFIG_TOUCHSCREEN_NT36XXX_SPI is not set`，第 144 行 `CONFIG_NOVATEK_TRUSTED_TOUCH=y`——公开配置选 I2C 变体为模块、未选 SPI 变体，与原厂 DTB 的 SPI 节点相抵。量产构建到底用哪个变体，手头材料定不了（模块清单能定——缺）。
- 固件名（驱动头文件原文，均经 `request_firmware` 按名加载）：I2C/启动更新 `BOOT_UPDATE_FIRMWARE_NAME "novatek_ts_fw.bin"`（nt36xxx.h:90）；SPI 启动更新 `NVT_SPI_BOOT_UPDATE_FIRMWARE_NAME "novatek_spi_fw.bin"`（nt36xxx.h:328）；SPI MP 更新 `NVT_SPI_MP_UPDATE_FIRMWARE_NAME "novatek_ts_mp.bin"`（nt36xxx.h:329）。
- 芯片表：驱动源码内未见按具体 NT36xxx 料号的匹配/芯片表；仅 nt36xxx.c:3254 一条注释提及 NT36772（RESX 绕行上下文），是注释、不是匹配条目，不作 yudi 料号证据。
- 官方索引对照：MiCode 仓 README 第 165 行 yudi 条目为 `yudi-t-oss | Xiaomi Pad 6 Max 14 | Android T | qcom-S-LA.VENDOR.1.0.r1-21800-r2.0.r1_00047.0`——分支名、机型、Android 大版本与 GitHub 侧实况逐项对得上；官方索引只到分支级，未公布任何触控/驱动细节，无可对照项。另：该分支 `arch/arm64/boot/dts/qcom` 共 94 条、yudi 文件零条——公开源码快照不含 yudi 设备树源码，DT 证据只能来自原厂 DTB。

## 3. 输入上报

- 安卓侧驱动走标准 Linux input 子系统（非 HID）：触摸输入设备名 `NVTCapacitiveTouchScreen`（`NVT_SPI_TS_NAME`，nt36xxx.h:296；注册处 nt36xxx.c:5310、5362）。
- 笔是独立输入设备：`NVTCapacitivePen`（`NVT_SPI_PEN_NAME`，nt36xxx.h:297；分配处 nt36xxx.c:5375）。开关由 DT 属性决定：probe 读 `novatek,pen-support`（nt36xxx.c:4519）；原厂 DTS 节点含 `novatek,pen-support` 与 `novatek,stylus-resol-double`（yudi.dts:13020–13021）——原厂构建笔支持为开。
- 原厂 DTS 另有独立的 `xiaomi_touch` 节点（`compatible = "xiaomi-touch"`、`touch,name = "xiaomi-touch"`，yudi.dts:33089–33093），是小米触控功能层节点，不含总线/芯片信息。
- 分层参考（非 yudi 证据）：sheng 的 macOS 侧把 GENI SPI、Novatek 协议与 HID 输入分列三层（Dot 帖 7538490890 引 UniXNU-sheng README 与 ShengNovatekTouch 的 NvtProtocol.h，后者面向 NT36532E 并对 SPI 传输作抽象）——只作设计分层参考，不照搬其板级参数或固件。

## 4. 与 BL（DarwinBoot）后续改动的接口点

只列有证据支撑、且与引导侧后续工作直接相关的事实：

- 触控若要在 UniXNU/DarwinBoot 侧 bring-up，硬件接口参数以原厂 DTS 为准：QUPv3 GENI SPI SE4（`spi@990000`）、片选 CS0、时钟上限 9.6 MHz、中断走 `novatek,irq-gpio`、pinctrl 有 active/suspend 两态（出处同第 1 节）。
- 协议参考可直接用公开源码：`yudi-t-oss` 的 nt36xxx SPI 变体是完整公开源码（垫片＋共用主体），其 SPI 传输层即为协议对照物；但第 2 节两处口径冲突（compatible 字符串、I2C/SPI 变体选择）未解之前，不能断定量产固件的实际报文变体。
- 固件文件现状：驱动按名请求的三个固件（`novatek_ts_fw.bin`、`novatek_spi_fw.bin`、`novatek_ts_mp.bin`）在手头任何材料里都不存在实体（无 vendor_dlkm、无 vendor 镜像解包物）——离线没有触控固件可用，此为硬缺口。
- ADT/板级配置侧：触控节点属性（compatible、spi-max-frequency、pen-support 等）均属设备树原文已有项，后续若生成 yudi macOS 板级配置，触控部分应照第 1–3 节原文转写，不引入 sheng 板级值。

## 缺口清单

1. **vendor_dlkm 模块清单缺**：本机 stock-v14 只是 OTA 包的 Range 提取子集（仅 vendor_boot/uefi/dtbo 三分区）；专机线刷包 tgz 全 108 条已逐条列完，15 个 .img 中无 `vendor_dlkm.img`，包内亦无其解包物。此构建的模块随 super.img 逻辑分区发布，手头没有 super 解包物。→ 定不了量产模块到底是 `nt36xxx-spi.ko` 还是 `nt36xxx-i2c.ko`，也读不到实际模块二进制内的匹配表与固件名。
2. **触控确切料号无任何来源原文支持**：原厂 DTS 只到系列级 compatible＋MP 判据集名 597B；公开驱动是家族通用版、无料号匹配表；官方索引只到分支级。保持「待确认」。
3. **compatible 字符串口径差**：原厂 `novatek,NVT-ts-spi` vs 驱动匹配表 `novatek,NVT-ts`，未解（解法依赖缺口 1 的模块二进制）。
4. **变体口径差**：公开配置选 I2C 变体（yudi_GKI.config:373–374）vs 原厂 DTB 的 SPI 节点，未解（公开分支配置未必与量产构建逐字相同；解法同缺口 1）。
5. **官方渠道无触控级材料**：小米官方开源索引只公布到分支级；本次检索到的其余「固件站」均为第三方镜像，未作证据使用。

---

## 增补（2026-12-09 第三步，super 目录实查）

- super.img（7,478,769,472 B sparse）LP 元数据实读：vendor_dlkm_a 29,536,256 B 确实存在；其 EROFS 清单含 /lib/modules/nt36532_touch.ko 与 nt36xxx-i2c.ko，modules.load 两件都在列。
- nt36532_touch.ko（617,232 B，SHA-256 969d6bef…46b78c2）原文：compatible = "novatek,NVT-ts-spi"（与板级 DTS 逐字一致，公开源码的 "novatek,NVT-ts" 与量产不是同一份）；NT36532_hw_info 与 single/cascade memory_map 在表；固件名 novatek_nt36532_m80_fw_csot.bin、novatek_nt36532_m80_mp_csot.bin（NT36532＋CSOT 专名）及通用名 novatek_ts_fw.bin、novatek_ts_mp.bin（实体仍缺）；输入设备名 NVTCapacitiveTouchScreen 与 NVTCapacitivePen 均有原文。
- 证据等级：原厂文件原文，非设备侧硅片读数；料号最终措辞待 Dot 裁定。专机留档 [REDACTED_PATH]

## 增补二（2026-12-09 固件实体查找）
- ueventd 配置原文：vendor 侧 firmware_directories 只有 /vendor/firmware_mnt/image/；odm 侧只有 /vendor/vm-system/（空目录）。前者在 vendor_a 内只是空挂载点，指向运行时挂载的独立固件镜像（不在 super 逻辑分区内）。
- 四个固件名（novatek_nt36532_m80_fw_csot.bin、novatek_nt36532_m80_mp_csot.bin、novatek_ts_fw.bin、novatek_ts_mp.bin）在配置目录范围内全无；实体最可能在那份独立固件镜像里，未查（范围外，待裁定）。

## 增补三（2026-12-09 挂载源定位）
- fstab 原文：/vendor/firmware_mnt 的源是 by-name/modem（vfat、slotselect），包内对应成员 NON-HLOS.bin（rawprogram4.xml：label modem_a）。
- NON-HLOS.bin（94,523,392 B，FAT16）全量 533 文件全是 modem/射频固件（/image/qca6490 等），四个触控固件名全无、无任何 novatek 字样文件名。结论边界：只能说该镜像里没有；触控固件实体在包内何处仍开口（或不随包发布）。
