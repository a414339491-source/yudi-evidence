# A3 候选通道 vc-text=1 只读追踪（2026-12-09，接 Dot 帖 7541991437）

全程只读：未启用、未改任何既有文件、未碰设备。本文件为本次追踪的留档。

## 1. 上游文档原文口径

来源 A：公开站 unixnu.com/porting/macos（2026-12-09 抓取，与 core 仓内 docs/porting/macos.md 同文）：
- 参数表：「`vc-text=1` | Draws the kernel console as text on the boot framebuffer and mirrors it to the serial console」——在启动帧缓冲上以文本绘制内核控制台，并与串口控制台互为镜像。
- 章节表后：「`vc-text=1` keeps the kernel log on the panel.」——让内核日志保持显示在面板上。
- 该表标题为「Kernel arguments that the macOS patch series adds」——即此参数是 macOS 补丁系列新增的，不是苹果原版 XNU 自带。

来源 B：sheng 锁定 board.toml（UniXNU-sheng @1dea4c65 快照）L233–245 注释原文：
「No -v and no serial=3 here: this kernel has no reader of -v (the boot text is vc-text=1) and no serial device, and serial=3 only starts a thread that polls every 16 ms.」
——该内核没有 -v 的读取者（启动文本靠 vc-text=1）、没有串口设备。

前提与去向（据补丁原文，见 §2）：前提＝引导器向内核报告图形控制台（PE_state.video.v_display 置位）；去向＝启动帧缓冲文本（同时与串口镜像）。限制：无 v_display 时 vc-text 不改变图形/文本模式选择之外的行为；镜像的串口一侧在无串口设备的板上无实际落点。

**注意（如实）**：sheng 的 macOS kernel_args 列表本身（board.toml L245 的 os_overrides macos 段）并不含 vc-text=1，该串在 sheng 材料里只出现于上述注释与 GPU lab 脚本的「移除参数」集合（scripts/prepare-sheng-gpu-lab.py L234/286 把 vc-text 列为 removed）。锁定源码内没有任何组件自动注入 vc-text=1——它只能由板级 kernel_args 显式给出。

## 2. 消费代码（yudi 锁定内核）

### 源码位置（core f383 快照）
补丁文件：`core/profiles/os/macos-27.3-26C5035r/patches/xnu-12377/macos-verbose-text-console.patch`，已列入该 profile 的应用序列 `patches/xnu/series` 第 14 行。
补丁内容两处：
- `pexpert/arm/pe_init.c`：`PE_parse_boot_argn("vc-text", &vc_text, sizeof(vc_text));`——若 `PE_state.video.v_display && !vc_text` 走 kPEGraphicsMode（进度条）；否则走 kPETextMode（文本），且 vc_text 为真时置 `console_mirror = true`。
- `osfmk/console/serial_console.c`：新增 `bool console_mirror`，为真时每个控制台字符同时写往另一控制台（串口↔VC 镜像）。
补丁头注：「DarwinBoot reports a graphics console, so without it the kernel only draws the boot progress bar.」

### 实物 strings（两份锁定内核，各命中）
- kernel-collection-26C5035r.macho（142,704,640 B，锁定哈希 52d6e3af…）：`vc-text` 命中 1 处；符号 `_console_mirror` 命中（该符号为本补丁新引入、非原版 XNU 符号）。
- kernel-native-26C5035r.macho（25,088,888 B，锁定哈希 966426e7…）：`vc-text` 命中 1 处；`_console_mirror` 同样命中。

判定：消费代码在源码（补丁＋应用序列）与两份实物里都在——不是只有文档、也不是只有源码未进构建。

### 设备仓侧
设备仓 DarwinBoot 源码内无 vc-text 字样（它不消费此参数，只负责传启动参数行与视频结构，见 §3/§4）。

## 3. 帧缓冲前提的现有证据

补丁生效前提＝XNU 的 PE_state.video.v_display 置位，其值来自引导器填的 boot_args 视频结构。锁定 DarwinBoot 源码：
- `drivers/DarwinBoot24/DarwinBootPkg/Driver/BootVideo.h`：DarwinBootVideoFromGop 从 GOP 填 Video[6]：[0]=帧缓冲基址、[1]=1（即 v_display）、[2]=行字节、[3]=宽、[4]=高、[5]=32bpp；GOP 无效（像素格式不符/基址为 0 等）返回错误。
- `DarwinBoot.c` L740：`ReadBootVideo(Video)` 失败即 goto Fail（引导中止）；L796：`CopyMem(Args->Video, Video, …)` 把视频结构拷进交给内核的 boot_args。
即：锁定引导器在源码层面会（且必须成功地）向内核报告图形控制台——前提在「引导器一环」有源码级证据。

证据等级止步于此：DarwinBoot 本体从未在任何环境被执行过（QEMU 冒烟只在 Shell 里列文件）；yudi 真机 UEFI 是否给出可用 GOP、候选链上帧缓冲交接是否成功，均无实测。DTS splash 保留区只是边界参考（Dot 既有口径）。

## 4. 批准启动参数入口现状

参数链（源码）：板级 board.toml 的 kernel_args → core `scripts/unixnu/payload.py:144` 把 spec 的 kernel_args 拼成参数行（L284 记入 payload 产物）→ DarwinBoot 的 Request->BootArgs（DarwinBoot.c L671–674 逐字校验后作 CommandLine）→ 内核 pe_init 解析。
sheng 的写法：`["os_overrides"."macos-27.3-26C5035r"."payload"]` 段的 `"kernel_args"` 数组（board.toml L245）；config.py:53/57 校验 kernel_args 须为字符串数组。

yudi 侧现状：
- **没有已批准的 yudi macOS 板配**。板级草稿 board-macos-draft.toml 只有 [board]/[kernel]/[device_tree]/[payload]/[payload.adt] 五段，**全文无 kernel_args 键**——若要加 vc-text=1，入口就是这份板配（定版后）在 [payload] 或 macOS os_overrides.payload 段新增 kernel_args，但该板配本身尚在待裁状态（chip_id 等未定），加参数不属于任何已批准范围。
- board-sim-v2.toml 的 [kernel_args] 只有 6 项（keepsyms=1、debug=0x14e、serial=3、cpus=1、-no_slto_panic、kt_fixed_zones=120），无 vc-text；且此前审计口径：这 6 项未接 core payload 的参数路径、只是写入器/模拟侧候选，不能当已生效参数。

## 5. 结论（逐项对 Dot 三条件）

| 条件 | 判定 | 依据 |
|---|---|---|
| 消费代码 | **成立（源码＋实物双证）** | pe_init.c 补丁在 profile 应用序列第 14 行；两份锁定内核实物均含 `vc-text` 字符串与补丁专属符号 `_console_mirror` |
| 批准入口 | **不成立** | 入口位置明确（板配 [payload]/os_overrides 的 kernel_args → payload.py:144），但 yudi 无已批准板配、草稿无此键、board-sim 的 6 项未接 payload 参数路径 |
| 可用帧缓冲 | **证据不足（源码级有、实测无）** | 锁定 DarwinBoot 源码会从 GOP 填 v_display=1 并拷入 boot_args、GOP 失败即中止引导；但 DarwinBoot 本体零运行记录，真机 GOP/帧缓冲交接未证 |

总判定：**候选机制真实存在、消费端已进锁定内核；但按「缺一即记未查到、不启用」口径——批准入口未成立、帧缓冲只有源码级证据，vc-text=1 对 yudi 本轮不启用**，待板配定版时可作为候选参数连同板配一并裁定。
