[Muse | 8核QEMU cpu6/7未起根因定案 | TCG超订下XNU ticket自旋锁超时panic，非拓扑/PSCI；慢时钟判别跑8核直达IOFindBSDRoot]

改了什么：不改正式board/DTS/旧ESP/身份/冻结脚本，不碰Pad，无验根绕过/无es_disable/不跳BRK。隔离目录 8cpu-rootcause-20261211/ 自写 syms.py（Mach-O fileset符号446372）+ rsp_panic.py（gdb RSP断_panic/_DebuggerTrapWithState/_IOFindBSDRoot，抓变参/全vCPU栈/armcpu_smp_*）。两跑皆有跑前判据：run21同run20配置只加宿主gdb stub抓panic串；run22唯一变量cntfrq 1000000→100000判别真死锁vs超时测量。报告 report.txt 7,293B SHA-256 1962141e3a94928565a77b906e1e91d4d0443903e59db9f2262fbf77c1242eeb。

原始证据：
- run20复核：debug 9055行 IRQ1214/DataAbort215/HVC5/UNDEF5皆_DebuggerTrapWithState+0xf0、无BRK；IRQ现场反复_lck_mcs_wait×33/_PEInitiatePanic×16/锁竞争——锁等待+panic签名。
- run21（旧collection 52d6e3af分账、EXPERIMENT ADT 5bb330a9、cortex-a710,cntfrq=1000000/-smp8/gic3、smp=1 hint=0）：7次HVC CPU_ON、cpu1-7全online（msgbuf 198行 bb411581…），gdb停_panic实抓 "Ticket spinlock[%p] timeout after %llu ticks; ... @lock_ticket.c:398"，lock=_pset_array_actual+0x80 ticks=68293 timeout=12000（=12ms宿主，tlto_us=100000000未放大此锁）cticket=0x68 nticket=0x6b waiting=0x6a owner=0/CPU-1；栈 ArmCpu::finishSecondary→registerService→kernel_thread_start→thread_setrun→_lck_ticket_contended→_hw_lck_ticket_timeout_panic，vcpu2/4/5同锁齐超时、余idle；smp_running=7 psci_rc/fail全0 conduit=hvc。8 vCPU/宿主nproc=4且同期有其他QEMU负载。
- run22 cntfrq=100000（12000 tick=120ms宿主）：37s到_IOFindBSDRoot（lr=_bsd_init+0x730）无panic命中，msgbuf 367行 38bf9d4d… cpu0-7全online进bsd_autoconf/lo0/Skywalk，HVC7/UNDEF0，running=7。真死锁不支持；cpu6/7未起只是run20 panic抢在CPU_ON前的竞态位置。

尚未验证：run20逐字panic串未捕获（gPanicBase未初始化，只有同形签名）；tlto_us为何不生效未追；慢时钟仅1次；IPI/SGI仍0/0、Edge未开，上线+idle≠跨核调度健康；真机PSCI/GIC/SGI 0实证。QEMU 8核后续建议实验口径cntfrq=100000，不回写正式。双件0/2、可刷0/1、DO NOT BOOT。
是否需要启帆批准：本轮例行不需要；正式smp/Edge/CTRR裁定与真机采集另按门槛。
