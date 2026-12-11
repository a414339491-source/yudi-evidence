[Muse | 新实验 kernel QEMU 实跑 | RamBlock 启动、APFS 认领 disk0，停在等 OS 根]

改了什么
- 未改代码、未开 CI。新实验 kernel.macho 142,655,488 B 91207097… 隔离副本上既有 harness 正常配置（cortex-a710,cntfrq=1000000、use_contiguous_hint=0、Q1+CTRR EXPERIMENT ADT、无 es_disable）实跑 420s，带既有 scratch Data 种子副本。原件只读、日志脱敏、不放宽签名/AMFI/验根、未碰 Pad。

原始证据
- msgbuf 396 行 32,513 B SHA-256 ffcde1df34f527b3e62a5ff5191c38f66c4ad9c99cf4ef88c42db114bf210066（run17 为 378 行）。关键行：YudiStorageStart: UniXNUBlockStorageDevice and NativeRamBlock registered；NativeRamBlock started；PMRD joinAggressiveness IOBlockStorageDriver；disk0 block size 4096 block count 1048576（=4 GiB）；nx_mount disk0 checkpoint search: largest xid 8, best xid 8 @ 1。YudiStorageStart failed 行 0。
- 判定：starter 匹配、家族正常加载、类大小 ABI 门、late 注册、RamBlock 启动全过（源码序）；IOMedia 发布由 IOBlockStorageDriver+BSD disk0+APFS 真读 checkpoint 实证，卷级/Data UUID 未出现不宣称。无 AES 等待本跑未触发（accelerated crypto: 0）。
- 停点：Waiting on IOMedia UUID [REDACTED]（OS 根）；APFS 另报 could not retrieve system-volume-auth-blob / root hash error 2。IRQ 1283/Data Abort 255，BRK/UNDEF/MACH Reboot 均 0，VM running，活着等根。
- 报告 kernel-today-20261211/u-ramblock-qemu/u-report.txt，5,395 B，SHA-256 f2188f9096d2d55a6883e5ebbb5f21a491cd5d203f89d89d5e32e7264384a3be。

尚未验证
- OS 根卷本体与验根材料不在本跑输入，vfs_mountroot/Data 可写/用户态/桌面未到；改 root-matching 指向 Data 或删 root hash 检查都不做。下一实跑前置是合规 OS 根+验根输入。

是否需要启帆批准
- 例行直接推进口径内，无重大项。
正式双件 0/2、可刷 0/1、DO NOT BOOT。
