# 原厂 DTB 核验（参考级）对照表 — 2026-12-10

定级：**参考级**（Dot 帖 7582071354 两级口径）。本表只证明专机 DTB 与本机 yudi.dts 两件文件内容一致，**不**证明该 DTB 的原厂身份；正式依据缺件清单见文末及 PR 帖。

## 对象与工具（原始证据）
- DTB：专机 `[REDACTED_PATH],058,616 B。
  - 专机侧 SHA-256：`4A3938B5865E8375C8BB77B32359072DF27BE98A0223A945999CE7650563CBD5`
  - 取回本机 `yudi.dtb` 后 SHA-256：`4a3938b5865e8375c8bb77b32359072df27be98a0223a945999ce7650563cbd5`（逐字一致，无损）
- DTS：本机 `[REDACTED_PATH],931,120 B，SHA-256 `6baef3b8e32a1ff0453ff0f5a45d6a937e9f64a913c166581e2fb7115d877324`（与任务给定值、NAS Termux 备份一致）。
- 反编译工具：本机无 dtc；专机未找到 dtc（Get-Command/where 无结果）；**租机 Homebrew dtc 1.8.1**（`/opt/homebrew/bin/dtc`，Cellar dtc 1.8.1）经 ECS 中转送入 DTB（租机侧哈希与本机一致）后执行 `dtc -I dtb -O dts`，rc=0（仅 reg_format/unit_address 等警告，无致命错误），产物 `yudi-from-dtb.dts` 1,931,120 B，SHA-256 `6baef3b8e32a1ff0453ff0f5a45d6a937e9f64a913c166581e2fb7115d877324`，取回本机复核一致。未改专机/租机系统配置，未用自研解析器。
- **整文件结论：`cmp yudi-from-dtb.dts [REDACTED_PATH] = 逐字节相同（CMP_IDENTICAL）。** 即 yudi.dts 的文本正是 dtc 1.8.1 对该 DTB 的反编译输出形态——两件并非可确证的独立来源，对照一致不能独立互证 DTB 身份（见缺件清单）。

## 逐项对照（DTB 反编译 vs yudi.dts，两侧原值相同，差异 0）

| # | 项 | 两侧原值（DTB 反编译 = yudi.dts） | 判定 |
|---|---|---|---|
| 1 | 顶层 compatible | `"qcom,cape-mtp", "qcom,cape", "qcom,mtp"` | 一致 |
| 2 | 顶层 model | `"Yudi based on Qualcomm Technologies, Inc SM8475"` | 一致 |
| 3 | qcom,msm-id / board-id | msm-id `<0x213 0x10000 0x21c 0x10000 0x212 0x10000>`；board-id `<0x10008 0x00>` | 一致 |
| 4 | memory 节点 reg（6 段） | `<0x00 0x80000000 0x00 0x6a000000 0x00 0xf1400000 0x00 0xec00000 0x08 0x00 0x00 0x39900000 0x09 0x00 0x01 0x80000000 0x08 0x40000000 0x00 0xc0000000 0x08 0x39f00000 0x00 0x1e00000>` | 一致 |
| 5 | reserved-memory 子节点数 | 54 个 | 一致 |
| 6 | reserved-memory 关键条目 reg | hyp_region@80000000 `<0x00 0x80000000 0x00 0x600000>`；video_region@85700000 `<0x00 0x85700000 0x00 0x700000>`；mpss_region@8bc00000 `<0x00 0x8bc00000 0x00 0x13200000>`；adsp_region@9fd00000 `<0x00 0x9fd00000 0x00 0x3100000>`；splash_region `<0x00 0xb8000000 0x00 0x2b00000>`；ramoops/mem_dump `<0x00 0xa7000000 0x00 0x400000>` | 一致 |
| 7 | cpus 数量 | 8：CPU0–CPU7 = cpu@0/100/200/300/400/500/600/700 | 一致 |
| 8 | uart/serial | 控制台 `qcom,qup_uart@99c000` compatible `"qcom,msm-geni-console"` reg `<0x99c000 0x4000>` status ok；HS `qcom,qup_uart@894000` `"qcom,msm-geni-serial-hs"`；aliases serial0=`/soc/qcom,qup_uart@99c000`；chosen stdout-path=`/soc/qcom,qup_uart@99c000:115200n8` | 一致 |
| 9 | usb | `ssusb@a600000` compatible `"qcom,dwc-usb3-msm"` reg `<0xa600000 0x100000>`，子节点 `dwc3@a600000` `"snps,dwc3"` | 一致 |
| 10 | display/dsi | `qcom,mdss_dsi_ctrl0@ae94000`、`ctrl1@ae96000`、`phy0@ae94900`、`phy1@ae96900`；compatible 含 `qcom,dsi-display`/`qcom,dsi-ctrl-hw-v2.6`/`qcom,dsi-phy-v4.3.2`；bootargs `msm_drm.dsi_display0=qcom,mdss_dsi_m80_42_02_0a_dsc_video:` | 一致 |
| 11 | touch | `novatek@0` 挂 SPI（spi@990000 一线），compatible `"novatek,NVT-ts-spi"`，`novatek,irq-gpio = <0x3c 0x15 0x2001>`（GPIO21），spi-max-frequency `<0x927c00>`（9.6 MHz），pen-support/stylus-resol-double 在位，子节点 `novatek-mp-criteria-597B@0` | 一致 |
| 12 | pcie | `qcom,pcie@1c00000`（pcie0）、`qcom,pcie@1c08000`（pcie1），compatible `"qcom,pci-msm"` | 一致 |
| 13 | 中断控制器 | `interrupt-controller@17100000` compatible `"arm,gic-v3"`，reg `<0x17100000 0x10000 0x17180000 0x200000>`，#interrupt-cells `<0x03>`，子节点 `msi-controller@17140000` `"arm,gic-v3-its"`；顶层 interrupt-parent `<0x01>` | 一致 |
| 14 | chosen bootargs | 全文一致，含 `swinfo.fingerprint=yudi:13/V14.0.3.0.TMHCNXM:user`（出现 2 次，含 mtdoops.fingerprint） | 一致 |

**合计：一致 14 项 / 差异 0 项。** 差异逐条：无。

## DTB 来源链（核到哪算哪）
- 已证实（本机留档 cache-manifest-20261205.md＋专机执行记录）：该 DTB 是**随源码归档而来的树内自带二进制**——出自社区仓库 `edk2-porting/edk2-msm` @ `e1952621f419f8db60ed28271264e1b5184c571d` 的 GitHub 归档 zip（18,290,395 B，SHA-256 仅存截断式 `d6346c06…b41ae71`），包内成员路径 `Platform/Xiaomi/sm8475/FdtBlob_compat/yudi.dtb`；同树同目录有 yudi.dsc（PLATFORM_NAME=yudi、"Pad 6 Max 14"、2880×1800）、configs/devices/yudi.conf（SOC_PLATFORM="SM8475"、VENDOR_NAME="Xiaomi"、PLATFORM_NAME="yudi"）。
- **未验证**：该 DTB 与小米原厂包（V14.0.3.0.TMHCNXM）之间的任何链路——无原厂包、无提取记录、无成员哈希把这件 DTB 钉到原厂包上。edk2-msm 是社区移植仓库，不是原厂发布物。

## 正式依据缺件清单（要把这件 DTB 正式作 V14.0.3.0.TMHCNXM 原厂依据，还缺以下四项，缺哪项写哪项；不凭对照结果填身份）
1. **源包与提取成员哈希 — 缺**：无 V14.0.3.0.TMHCNXM 原厂包（包名/包体哈希未取得）；无该包内 DTB 成员名与成员哈希；无从原厂包提取这件 DTB 的记录。现只有社区 edk2-msm 归档 zip 链（见上），且 zip 哈希在留档中仅为截断式。
2. **选中 yudi 的依据 — 缺（正式级）**：参考级线索有（成员路径名 yudi.dtb、同树 yudi.dsc/yudi.conf、model 字符串含 "Yudi"、bootargs 指纹含 `yudi:13/V14.0.3.0.TMHCNXM`），但顶层 compatible 只是通用的 `qcom,cape-mtp/cape/mtp`，无原厂侧的板选依据（如原厂包内机型清单、DTBO 索引/板 ID 选板记录、原厂包与 yudi 板的对应声明）把这件 DTB 正式钉为 yudi 板 DTB。
3. **内存/保留区/帧缓冲原文 — 缺（原厂原文级）**：内存窗、54 条 reserved-memory、splash_region（0xb8000000/0x2b00000）等值目前只有 DTB 本体反编译一处来源，无原厂 DTS 源码/原厂文档等独立原文证据；且 DTB 内无名为 framebuffer 的节点（cont_splash/splash 与 non_secure_display_region 在位），帧缓冲原厂原文未取得。
4. **包内引导清单 — 缺**：无原厂包内的引导/清单文件（如原厂 images 清单、rawprogram/flash 脚本、包内 manifest）在案并与这件 DTB 互指；edk2 树的 build.sh/yudi.conf 属社区构建侧，不是原厂包清单。

## 红线遵守
全程只读：未改 DTB/DTS/ADT 任一文件；未碰 Pad、未解锁、未刷写；未据本对照改 ADT、未裁 chip_id。
