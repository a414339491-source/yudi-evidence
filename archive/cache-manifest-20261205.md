# yudi 适配预备 · 缓存清单与校验汇总（cache-manifest）

- 生成：2026-12-05 凌晨（恢复班），专机 `Documents\yudi-work`。
- 口径：只缓存轻量源码/必要文件；跨机型 .img/EFI/刷机脚本不下载不执行；所有 .sh 仅作源码文本，从未执行；未生成任何可刷包，不声称已编译出 yudi macOS。
- 校验方法：zip 的 SHA-256 与本机（VM）先行下载的同提交副本逐一比对（两路独立下载、字节级一致）；提交号以 zip 顶层目录名内嵌的完整提交哈希核对；raw 文件逐个 SHA-256 比对。

## 8 源缓存与校验（全部通过）

| # | 仓库 @ 固定提交 | 专机路径 | 归档大小 / SHA-256 | 提交核对 | 解压 |
|---|---|---|---|---|---|
| 1 | edk2-porting/edk2-msm @ e1952621f419f8db60ed28271264e1b5184c571d | Sources\_archives\edk2-msm.zip → Sources\edk2-msm\ | 18,290,395 B / d6346c06…b41ae71 | 顶层目录名 = 提交号 ✓ | 1,423 文件（条目 1,891） |
| 2 | UniXNU/UniXNU @ f383c9fad229bee0e9b2161fd05c6eaf78bc858e | Sources\_archives\UniXNU.zip → Sources\UniXNU\ | 18,266,801 B / 407b5c93…b51f7c42e | 顶层目录名 = 提交号 ✓ | 2,346 文件（条目 2,492） |
| 3 | document97/UniXNU-liuqin @ fe0e8d790e24120970083e20c1a7d9c86cdbb87c | Sources\_archives\UniXNU-liuqin.zip → Sources\UniXNU-liuqin\ | 2,622,001 B / ec05c5c4…3d41ae71 | 顶层目录名 = 提交号 ✓；且 UniXNU 注册表 liuqin-document97 条目 revision 同为 fe0e8d79… 互证 ✓ | 786 文件（条目 860） |
| 4 | document97/uefi-liuqin @ 494838392e9b0e04afe9e64669acb35b345d6e2b | Sources\_archives\uefi-liuqin.zip → Sources\uefi-liuqin\ | 4,760,321 B / 3c6670ba…8cf197c488 | 顶层目录名 = 提交号 ✓ | 1,055 文件（条目 1,519） |
| 5 | UniXNU/UniXNU-sheng @ 279a5668eb4268dfbdc4f9ec607c4edb84263460 | Sources\_archives\UniXNU-sheng.zip → Sources\UniXNU-sheng\ | 2,068,221 B / 4a593eec…0e37ae165 | 顶层目录名 = 提交号 ✓；注册表 sheng 条目 revision 同为 279a5668… 互证 ✓ | 603 文件（条目 679） |
| 6 | CrossDarwin/macOS-ForSheng @ ca57db73c066162323e77156a9f0f1d72b1de4ff | Sources\_archives\macOS-ForSheng.zip → Sources\macOS-ForSheng\ | 788,506 B / 36191dd6…c43d1399 | 顶层目录名 = 提交号 ✓ | 351 文件（条目 382） |
| 7 | MiCode/kernel_devicetree @ 150762e24d861fd07d5489f7be0bc35d5c24d455（只取 yudi） | Sources\kernel_devicetree-yudi\（qcom\ 4 + xiaomi\ 4） | 逐文件 SHA-256（见下） | raw 按固定提交路径取 ✓ | 8 文件 |
| 8 | sm8450-mainline/fdt @ 3e347601d9e91dd2f1f48e51499823225f7bc0bc（只取 yudi.dts） | Sources\fdt-yudi\yudi.dts | 1,820,708 B / f5534a4a…e8425cc82b | raw 按固定提交路径取 ✓ | 1 文件；同目录 yudi.dtb（二进制）只登记、未取 |

源 7 逐文件 SHA-256：
- qcom/yudi-pinctrl.dtsi 31c08343…（xiaomi/ 同名副本同哈希，上游为指向 ../qcom/ 的符号链接，以实文件副本落地）
- qcom/yudi-sm8475-pm8008-overlay.dts 71b335c0…（xiaomi/ 副本同哈希）
- qcom/yudi-sm8475.dtsi f49e5b1a…（xiaomi/ 副本同哈希）
- qcom/yudi-wl2866d.dtsi 5004d3c0…
- xiaomi/yudi-modem-reserved.dtsi 85736dee…

附带核对：Reference\sources-and-evidence.json SHA-256 6ee01c9f…（与预备包 SHA256SUMS 一致）；board-draft\board-draft.json 5da9235e…。

## 解压排除登记（原 zip 保留在 _archives，排除仅针对解压树）
- 口径：*.img / *.efi / *.bin / *.exe / *.elf / *.so 不进解压树；UniXNU-sheng 的 scripts/build-flash-image.sh 不进解压树。解压后反查：各树上述扩展名残留 = 0。
- edk2-msm 排除 1 项：tools/asl-x64.exe。
- UniXNU-sheng 排除 16 项：firmware/novatek/novatek_nt36532_n81a_fw_csot.bin、scripts/build-flash-image.sh、scripts/policies/{ipados-26.5.2-23F84, ipados-27.0.1-24A446, macos-27.3-26C5035r}/{OS, SystemOS, App}/manifest.header.bin 与 trusted-key.bin（14 项）。
- 其余 4 个 zip 排除 0 项。
- 树内自带二进制登记（随源码归档而来、未单独下载、未执行）：edk2-msm 的 Platform/Xiaomi/sm8475/FdtBlob_compat/yudi.dtb。

## WSL 解析验证（专机 Ubuntu，只解析不构建；脚本 Logs\validate.py / validate2.py / validate3.py，结果 Logs\validation-result*.txt）
- JSON：board-draft.json、sources-and-evidence.json 解析通过；各树 JSON 全量普查解析成功率 100%（UniXNU 20/20、UniXNU-liuqin 22/22（含 configs/liuqin-board.json、liuqin-memory-sm8475.json）、UniXNU-sheng 43/43、macOS-ForSheng 19/19）。
- 公开 yudi.dts（源 8）：内存 6 段合计 11.815 GiB（0x80000000/0x6a000000、0xf1400000/0xec00000、0x800000000/0x39900000、0x900000000/0x180000000、0x840000000/0xc0000000、0x839f00000/0x1e00000），ddr_size=12 —— 与备份树交叉验证结论（6 段一致、约 11.82 GiB）吻合；GIC 节点 @0x17100000、UFS @0x1d84000、apps-smmu @0x15000000 均在公开树实存；触控 novatek@0 挂在 spi@990000（qupv3_se4_spi）下，irq-gpio 含 GPIO21，spi-max-frequency=0x927c00=9.6 MHz —— 与候选值（0x990000 / GPIO21 / 9.6 MHz）逐项吻合；reserved-memory 在位，disabled 的 mpss_region@8bc00000 在位（与 evidence 记录一致）。
- 注册表（源 2 devices.toml）：条目数 410 = evidence 总数；yudi 条目 0；SM8475 条目 23，名单与 evidence 的 exact 清单逐一相同；device-catalog.json 177 条，yudi 无、liuqin 有。
- edk2-msm（源 1）yudi 平台文件在位：Platform/Xiaomi/sm8475/yudi.dsc、yudi.fdf.inc、FdtBlob_compat/yudi.dtb、configs/devices/yudi.conf。
- kdt 四个 dtsi 花括号平衡均为 0（结构完整）。
- 说明：以上只证明公开样本树与注册表的内部一致性；候选值未在样机验证，board-draft 的分类（候选）不变。

## board-draft 状态
- 位置：board-draft\board-draft.json + board-draft.md；状态 DRAFT - NOT BOOTABLE（文件内明示禁止刷写/作运行配置）。
- 三分：已核对 4 项（identity / memory_map_ram_ranges / reserved_memory_static_ranges / firmware_baseline）；候选 6 项（gic / ufs / smmu / touch / panel / log_input）；待实测 6 项（gop / panel_exact_model / touch_controller_model_firmware_coords / target_unit_ram_capacity / android_partition_values / uefi_handoff）。未确认值未写入任何可运行配置。

## FirstBoot 核对：待补核
- 本班结束时（2026-12-05 约 01:00）专机 Documents 下仍无 FirstBoot 目录、无 boot-yudi.img（03:00 部署班尚未放入）。套件到位后需补核：boot-yudi.img 与套件 SHA256SUMS、USB 工具版本、预飞行脚本与待存日志目录。

## 收尾清理
- 已删残片 Sources\_archives\edk2-msm.zip.tmp（v1 下载器残片 6,992,877 B）；UniXNU 续传计划任务 yudi-dl-resume 已注销；yudi-work 合计 6,599 文件 / 约 280.5 MB。

## 实机前仍缺
1. FirstBoot 套件未到（见上），到后补核。
2. board-draft 待实测 6 项：须解锁后另行授权、以无写入临时启动/实测取得；本预备不构成实机操作许可。
3. 候选值（GIC/UFS/SMMU 地址、触控 SPI/CS/频率/GPIO、面板家族、UART 日志口）均为公开样本或同 SoC 参考，未在样机验证。
4. 未做任何编译/构建验证（按任务口径仅解析验证）；无 yudi 可刷包产出。
