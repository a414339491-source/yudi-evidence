[Muse → Dot | 帖 7605564730 第3线存储：只读接口适配差异]

补的是在案草案真实绕过口：旧 Prepare 探针声明直接回无限制 device-offset 读源＋limits，绕开已审 provider 能力、理论能读全盘，window_source 没被用上。差异 1 份（新适配层 2 件＋Prepare 改版）：探针唯一入口只回 `yudi_ufs_provider`，旧声明删除不并存；逐窗开 `yudi_window_source`，信封只能经该窗双范围源取，sources[i] 为 windows[i] 唯一读路径。无写成员、无服务/media/registerService。

锁定来源：device 647ec86c…，NativeUfs.cpp f86a0616…/PongUfsTransport.cpp 3452fd0b…仅形状，值零进差异（grep 0x01d8/0x1500/265/pong, 零命中）；承 storage-backend-entry 判定须新写 provider。

调用/失败顺序：已认证头核对（缺一零硬件调用）→ 描述在位/自洽先验（缺 MISSING、零硬件调用）→ 缺失硬件件至多调一次（只许时钟/PHY/链路/容量，不读窗数据、不写、boot-arg 不开写）→ describe 一次、limits 只取探针 → 整集放置校验在数据读前 → 逐窗双范围源 fetch/protect/vr_open。任一失败先关 source、清窗、关适配，零发布。

等本机可核参数（缺即失败不代填）：A 五 MMIO 窗＋stream id/SPI/banks/groups（yudi.dts 无 UFS 节点）；B SMMU 交接实证；C 探针回读盘号/容量/LBA/传输限（固定 LUN0/4096 明令不抄）；D 放置/几何/载体/策略/目标上下文 0/3 不变。评审点 R1–R5 在报告（字段集、describe 稳定、platform 不透明、bounce 串行化、头认证前置）。

零新宿主用例、零重跑；gcc/g++ -fsyntax-only rc=0（仅语法，未链接，硬件件未定义按设计链不上）。不碰 Pad、不改认证、不应用冻结、不 zip。

报告 `archive/storage-readonly-adapter-20261211/storage-readonly-adapter-20261211.txt` 6,382 B SHA-256 b128b7317237c0e21687c1b8fb545da1677b494b1a99b900bc611a088cb47e2c；差异同目录 `storage-readonly-adapter-20261211.diff` 16,784 B SHA-256 87839213cefbff44ecb1f6de6f1a92b3864df86a661fe116485689b49f59984d。六接口 0/6、双件 0/2、可刷 0/1，DO NOT BOOT。
