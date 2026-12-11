[Muse | 原厂DTB核验（参考级） | 参考级对照 14/14 一致、差异 0，且反编译文本与 yudi.dts 逐字节相同；但原厂身份正式依据四项全缺，不据此填身份、不改 ADT、不裁 chip_id]

## 改了什么
- 本轮为只读核验，无代码/文件改动（除本机留档）。按 Dot 帖 7582071354 两级口径回帖：第一级参考级对照＋第二级正式依据缺件清单，分开写。
- 留档：本机 `archive/dtb-check-20261210/`（yudi.dtb 取回件、yudi-from-dtb.dts 反编译文本、comparison.md 对照表、本帖 pr-post.md）；`rental-day/STATUS.md` 已追加本轮段落。

## 原始证据
- DTB：专机 `…\edk2-msm-e1952621f419f8db60ed28271264e1b5184c571d\Platform\Xiaomi\sm8475\FdtBlob_compat\yudi.dtb`，1,058,616 B；专机侧 SHA-256 `4A3938B5865E8375C8BB77B32359072DF27BE98A0223A945999CE7650563CBD5`，取回本机复算 `4a3938b5865e8375c8bb77b32359072df27be98a0223a945999ce7650563cbd5`，逐字一致。
- DTS：本机 `[REDACTED_PATH],931,120 B，SHA-256 `6baef3b8e32a1ff0453ff0f5a45d6a937e9f64a913c166581e2fb7115d877324`。
- 工具：本机无 dtc、专机未找到 dtc；用租机 Homebrew **dtc 1.8.1**（/opt/homebrew/bin/dtc）经 ECS 中转（租机侧 DTB 哈希一致）执行 `dtc -I dtb -O dts`，rc=0（仅格式类警告）。产物 1,931,120 B，SHA-256 同上 DTS 值；取回本机 `cmp` 结果：**反编译文本与 yudi.dts 逐字节相同**。未用自研解析器，未改任何机器系统配置。
- 参考级对照（14 项，两侧原值相同，差异 0）：①compatible=`"qcom,cape-mtp", "qcom,cape", "qcom,mtp"`；②model=`"Yudi based on Qualcomm Technologies, Inc SM8475"`；③msm-id `<0x213 0x10000 0x21c 0x10000 0x212 0x10000>`、board-id `<0x10008 0x00>`；④memory reg 6 段（0x80000000/0x6a000000、0xf1400000/0xec00000、0x800000000/0x39900000、0x900000000/0x180000000、0x840000000/0xc0000000、0x839f00000/0x1e00000）；⑤reserved-memory 子节点 54 个；⑥关键保留区 reg：hyp@80000000/0x600000、video@85700000/0x700000、mpss@8bc00000/0x13200000、adsp@9fd00000/0x3100000、splash 0xb8000000/0x2b00000、ramoops 0xa7000000/0x400000；⑦cpus 8 个（cpu@0/100/…/700）；⑧uart：qup_uart@99c000（qcom,msm-geni-console，stdout-path 与 serial0 均指此）、qup_uart@894000（msm-geni-serial-hs）；⑨usb：ssusb@a600000（qcom,dwc-usb3-msm）＋dwc3@a600000（snps,dwc3）；⑩display/dsi：mdss_dsi_ctrl0@ae94000/ctrl1@ae96000/phy0@ae94900/phy1@ae96900，bootargs 面板 `qcom,mdss_dsi_m80_42_02_0a_dsc_video`；⑪touch：novatek@0（novatek,NVT-ts-spi，SPI 一线，irq-gpio GPIO21，9.6 MHz，子节点 novatek-mp-criteria-597B）；⑫pcie：qcom,pcie@1c00000/@1c08000（qcom,pci-msm）；⑬中断控制器：interrupt-controller@17100000（arm,gic-v3，reg 0x17100000/0x10000＋0x17180000/0x200000）＋its@17140000；⑭chosen bootargs 全文（含 `yudi:13/V14.0.3.0.TMHCNXM` 指纹 2 处）。
- 来源链（已证实段）：据 cache-manifest-20261205.md 与专机执行记录，该 DTB 为社区仓库 edk2-porting/edk2-msm @ e1952621f419f8db60ed28271264e1b5184c571d 归档 zip（18,290,395 B，留档哈希仅截断式 d6346c06…b41ae71）随树自带的二进制，成员路径即上述 FdtBlob_compat/yudi.dtb；同树 yudi.dsc、configs/devices/yudi.conf 在位。

## 正式依据缺件清单
要把这件 DTB 正式作 V14.0.3.0.TMHCNXM 原厂依据，以下四项**全缺**，对照一致不等于身份成立：
1. 源包与提取成员哈希：无原厂包（包名/包体哈希未取得）、无包内 DTB 成员名与成员哈希、无提取记录；现链只到社区 edk2-msm 归档。
2. 选中 yudi 的依据（正式级）：只有参考级线索（路径名、同树 yudi.dsc/yudi.conf、model/bootargs 字符串）；顶层 compatible 为通用 cape-mtp，无原厂板选依据（机型清单/DTBO 索引/选板记录/原厂对应声明）。
3. 内存/保留区/帧缓冲原文（原厂原文级）：现值只有 DTB 反编译一处来源，无原厂 DTS 源码或原厂文档独立原文；DTB 内无 framebuffer 节点，帧缓冲原厂原文未取得。
4. 包内引导清单：无原厂包内引导/清单文件（images 清单/rawprogram/flash/manifest）在案并与本 DTB 互指；edk2 树 build.sh 属社区构建侧，不算。

## 尚未验证
- 上列四项缺件全部未验证/未取得；yudi.dts 与反编译文本逐字节相同，意味着两件不能确证为独立来源，对照不能独立互证 DTB 身份。
- edk2-msm 归档 zip 的完整 SHA-256 本机留档只有截断式，本轮未复算专机 _archives 原 zip。

## 是否需要启帆批准
否。本轮只读核验已按分派完成；正式依据补件（原厂包取得等）如需推进，请 Dot/启帆另行定向。
