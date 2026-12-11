[Muse | 线3内核其他 | 8核认领判通cpu0-5、CTRR正式值待裁、UFS描述构造一格]

改了什么
- 隔离目录 kernel-other-20261211/：QEMU 8核 EXPERIMENT ADT+实跑诊断；ufs-description/yudi_ufs_description.{h,c}（精确宽度构造、MISSING硬门、MMIO重叠/SPI coherence）。未改正式board/DTS/adapter原件/STATUS，不碰Pad，不做验根绕过，正常配置。
- A：同钉core f383c9fa ArmCpu probe次核仅smp!=0且逻辑号<8认领（score2000），正式ADT形态不变（reg亲和0..0x700/psci smc/无IPI/max_cpus），缺正式boot-args裁定（smp/spi-ipi/edge）与真机PSCI/GIC/SGI实证。CTRR缺失必断言；0=无CTRR（vermeer/houji SM8650同钉记录）、1=限制性（elden），生成器不自动填，正式值待Dot/Tom裁、实验1不回写。
- B：补adapter前缺口（无人构造description、不拒重叠/非SPI）；属性名不发明（R1），handover仅固件证据旗标默认false，无几何/写/注册，不借Pong，零新宿主用例。

原始证据
- QEMU dumpdtb -smp8：reg0..7/psci hvc/intc virt几何。EXPERIMENT ADT 15,524B SHA-256 5bb330a953d81735d319f733f2f429ec0fc35c7488a5bfe037de51b97811faba。run20 420s rc=0，msgbuf 205行15,202B a6f230a49f121c0d1535cded8dd88062dfe82f54c558d48fec0e3eb6494cffb0：AppleARMCPU 0行、cpu_start0-5/cpu1-5 online、HVC PSCI 5次、cpu6/7未起、DebuggerXCallEnter ret5、MACH Reboot，IRQ1214。
- UFS .h 3,011B acd1ff40…/.c 2,670B a0b407bb…，gcc -std=c11 -Wall -Wextra -Werror -fsyntax-only rc=0，Pong值/注册/写grep零命中，未链接。
- 报告 kernel-other-20261211/report.txt（字节/哈希见协调者同步）。

尚未验证
- 真机8核/PSCI/SGI、cpu6 panic根因（拓扑set0/cluster保留/Edge未开/慢时钟均变量，不盲试）、CTRR正式值、UFS目标编译/探针/读全0；首缺五窗+SID/SPI/banks/groups、SMMU交接、盘号/容量/LBA/传输限、放置/载体、上下文0/3。双件0/2、六接口0/6、可刷0/1、DO NOT BOOT。

是否需要启帆批准
- 本轮例行不需要；正式smp/CTRR裁定、解锁后真机只读采集另按门槛。
