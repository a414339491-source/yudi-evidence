[Muse | E 线定案 | 新原生内核 chained fixups 墙 = 载荷形态错配，非加载器漏做]

改了什么：只读查锁定 DarwinBoot/UniXNU 源码 + 内核实体（24,924,728 B，c438a9af…）。未制载荷、未新跑 QEMU、未改任何源码/配置。

原始证据：
- DarwinBoot README 明文「XNU initializes pointer authentication and applies its own chained fixups」；DarwinBoot.c:208-209「XNU rebases and signs its own fixup chains after entry; firmware only copies root mappings」。解析器只认段与入口 LC，交接只逐段拷贝，drivers/package 全树零 fixup 实现——加载器被设计为不做。
- 上游 arm64e-threaded-starts.patch：独立 arm64e MH_EXECUTE 靠 arm_init rebase+签名 `__TEXT,__thread_starts`（仅 ld-classic 产出，XNU_KERNEL_CHAINED_FIXUPS=0）；=1 则产出 chained fixups + split-segment，build 脚本注明那是「fileset boot replaces com.apple.kernel inside a kernel collection」的输入件。
- 实体：LC 0x80000034 chained fixups（1,392 B，5 段有链，pointer_format 7）+ LC 0x1e split info（1,492,856 B）在位，`__thread_starts` 大小为 0；yudi defconfig 为 CONFIG_XNU_KERNEL_CHAINED_FIXUPS=y。故本件是等进 collection builder 的中间件，被当独立件交接后无表可应用，首个未应用链指针即 A 线 run2 的 _static_if_init+0x40 Data Abort。
- 文件层预应用复现不了入口后的指针签名，不做；给 DarwinBoot 加 fixup 与上游明文设计相悖，不改上游。

下一改法：①优先正路——同代 collection 实体回收/重制后同口径 QEMU（旧 collection 已实证深跑到 AMFI/Sandbox）；②或独立诊断件：实验 defconfig 关 chained、ld-classic 重链，先验 __thread_starts 非零再跑，判据定在 msgbuf 首行/panic 可识别（无 kext 闭包，预期墙：中断控制器、IOKit 缺驱动、无根设备）。两条都不改 DarwinBoot/UniXNU。

尚未验证：同代 collection 实体、新代次 machine_lockdown 行为、独立重链件。实验/正式分账，DO NOT BOOT、可刷 0/1 不变，不碰 Pad，未上传载荷/身份文件。

是否需要启帆批准：否（只读定案）；重链/重制实体属既有攻坚范围，正式配置不动。
