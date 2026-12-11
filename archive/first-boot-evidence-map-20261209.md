# yudi 首启动故障定位证据表（P0-2）

适用：macOS 26C5035r 离线候选线，真机首启动（临时启动、不刷写）时的故障定位。
纪律：本表只从已有材料与已有日志核对可观测性，不含任何新实验结果。
**不把 QEMU 里能看串口说成真机能力，不把画面亮当内核已启动。**
判定口径分两维：QEMU/离线维度有实证的，注明维度；真机维度一律按真机实际通道判。

---

## 五关逐关证据

### 第 1 关｜固件（UEFI）

- **可区分信号**：触发候选启动后，屏幕上有没有出现 DarwinBoot 画出的第一行
Stage 文字（`REQUEST` / `READ KERNEL`，见第 2 关）。完全无字、且连原厂
splash 都没有 → 死在本关或更早（候选入口根本没被固件加载执行）；
出现 Stage 文字 → 本关已过，证据转第 2 关。
- **证据来源**：
- QEMU 冒烟的串口日志证明的是 **QEMU 自带 EDK II 固件**在 virt 机型上能
枚举 virtio 盘、解析 GPT、把 ESP 挂成 FS0（留档
`rental-artifacts-20261209/yudi-sim/dbtest/serial-dbpos.log`：EDK II
Shell、Mapping table FS0、GPT 分区 GUID；summary.txt 同账）。
**这不是 Pad 自己的 UEFI**——Pad 的原厂 UEFI（出厂镜像 uefi.img）在真机
上的日志输出通道，手头材料里没有任何一条。
- 真机侧目前唯一可用的固件存活判据是原厂通道本身：正常开机能否出厂商
splash、能否进原厂 fastboot/恢复界面（证明原厂固件链活着），与候选
路径是否被加载是两回事，须分开记。
- **现状判定：只有材料未实证**（QEMU 维度实证的是另一套固件；真机原厂
UEFI 无日志通道、无候选入口实跑记录）。

### 第 2 关｜DarwinBoot

- **可区分信号**：屏幕上的 Stage 文字停在哪一行，或出现
`BOOT FAILED <Stage> <Status十六进制>`。
Stage 序列（源码顺序）：`REQUEST` → `READ KERNEL` → `PARSE KERNEL` →
`READ ADT` → `PARSE ADT` → `READ TRUSTCACHE` → `PRIMARY RAM` →
`COPY PAYLOAD` → `MEMORY MAP`（/`EXTRA RAM`）→ `READY TO ENTER`；
交接段另有 `HANDOFF GETMAP ERROR / EXIT CALL / EXIT RETURN`（第 14 行）。
停在哪个 Stage 就是死在哪个子步；出现 `READY TO ENTER` 或 HANDOFF 行
→ 本关已过。
- **证据来源**：设备仓 DarwinBoot.c @647ec86——
- Stage 赋值与推进：L656 `REQUEST`、L689 `READ KERNEL`、L693
`PARSE KERNEL`、L701 `READ ADT`、L713 `PARSE ADT`、L727
`READ TRUSTCACHE`、L742 `PRIMARY RAM`、L775 `COPY PAYLOAD`、
L825 `MEMORY MAP`、L846 `READY TO ENTER`；任一步 EFI_ERROR 即
goto Fail。
- Fail 路径 L911：`BOOT FAILED %s %016lx`（Stage＋Status）经
DiagDraw 画出；另有 Print 行 `DARWINBOOT: boot refused: %r;
firmware retained`。
- **通道机制（关键）**：DiagDraw 不是串口输出——它把字形直接写进
GOP 帧缓冲（`Fb = (UINT32 *)(UINTN)Video[0]` 逐像素绘制＋
FlushRange，L396–430 一带；HandoffStage L443–449 同法）。
即：**真机上这一关的日志就是屏幕本身，不需要 UART**。
- 交接前 Print（L848–854）：`DARWINBOOT: ARM64 va=… args=… entry=…`、
`DARWINBOOT24: command line: %a`、`DARWINBOOT: inputs validated;
exiting boot services`；DEBUG 段（L862 起）`hand-off to the kernel`
等走固件 DEBUG 通道，真机落点未知，不计入可用证据。
- 条件与边界：DiagDraw 先调 ReadBootVideo，拿不到帧缓冲（Video[0]
为空）就**静默不画**——本关通道以 GOP/帧缓冲交接成功为前提，前提
不成立时本关失败也会无字。QEMU 冒烟只在 Shell 里列到
BOOTAA64.EFI 文件（文件发现级），**从未执行过 DarwinBoot 本体**，
Stage 推进无任何环境实证。
- **现状判定：只有材料未实证**（机制有源码级实证、信号格式确切；
未在任何环境实跑过 DarwinBoot 本体，真机更无）。

### 第 3 关｜XNU 内核

- **可区分信号**：本关**没有独立的直接信号**。能用的只有两侧夹逼：
第 2 关出现 `READY TO ENTER`/HANDOFF（控制权已交出）＋第 4、5 关
信号迟迟不出现 → 怀疑死在本关。此为反推，不是本关证据。
- **证据来源（材料里有什么、为什么不够）**：
- 启动参数草稿含诊断三件套 keepsyms=1、debug=0x14e、serial=3
（`rental-day/board-sim-v2.toml` [kernel_args]；`yudi-macos-bootargs
-v1.md`：「与 sheng macOS 基线一致的诊断三件套；候选阶段以留痕
为先」）。serial=3 的意图是让内核往串口输出日志——但 **Pad 上没有
引出的串口**：项目红线不拆机、无焊接 UART，串口日志在真机上没有
接收端。
- 且这套参数本身未落地：Dot 2026-12-09 07:57 裁定（帖 7535224211，
账本 STATUS.md 同记）——board-sim-v2 启动参数**未接 core payload
的参数路径、只是候选**，serial=3 在锁定材料中无已验证依据。即真机
首启时这些参数到不到内核，尚无保证。
- 显示侧材料只证明「显示只走 splash 帧缓冲软件路径、参数不预设」
（bootargs v1「明确不带」节），**不证明 XNU 早期日志会落到该帧
缓冲**；内核 panic 文本（keepsyms 备的符号化也依赖先拿到 panic
文本）同样没有接收通道。
- **现状判定：缺口**（真机上无独立通道；参数未接通＋物理串口不存在，
双重缺失）。

### 第 4 关｜根卷挂载

- **可区分信号**：内核已跑、但根卷挂不上时的典型形态是 panic 文本
（root device 等待/挂载失败类）——该文本与第 3 关同命：没有接收
通道，本关信号在真机上**收不到**。能侧面用的只有第 5 关信号永不
出现这一否定事实，无法把「死在挂载」与「死在内核早期」分开。
- **证据来源**：
- 根绑定口径有材料：卷绑定不在启动参数里，由 ADT 承载——profile
已钉 root 匹配为 OS 卷 UUID `[REDACTED]`
（bootargs v1「来源与纪律」节；board-sim-v2.toml [volumes] os_uuid
同值）。
- 但挂载路径本身在候选线上是**明确未接通**的：board-sim-v2 已移除
native-ufs-root——注释原文：打包前置未满足（无 pmgr=2、内核缺
`_sheng_pmgr_run` 符号），且 allocation-only 练习拒绝带该参数的
条目；「Root-mount args return only with the UFS/PMGR integration
line」。即当前候选口径下，真机 UFS 根挂载不被声称可达，本关在
UFS 集成线落地前无从验起。
- GPT/卷结构层面的离线校验（gpt-xcheck、joint-check 的结构/语义
双过）只证明镜像文件结构自洽，与运行时挂载无关，不计本关证据。
- **现状判定：缺口**（绑定口径有材料；挂载路径未接通＋失败文本无
通道，双重缺失）。

### 第 5 关｜桌面 / 用户态

- **可区分信号**：屏幕内容跨过内核阶段、出现登录窗口或桌面，且输入
有响应、重启后能再进桌面——这正是第一版验收口径（Dot 三线帖
7541448144：稳定进桌面＋至少一种可用输入＋正常重启再进桌面；
不以亮屏或找到 EFI 结项）。出现登录界面本身即证明第 1–4 关全过。
- **证据来源**：
- 观察通道只有**屏幕内容＋输入响应**：画面由人（Tom）看/拍，
输入候选为原厂磁吸键盘（Nanosic I2C 节点有原厂 DTS 证据，Dot
支线帖 7541494817）与 USB 键鼠（备用）——均未上机实证。
- **日志级通道不存在**：bootargs v1 明列 wifi/蓝牙不带（QCA6490
射频固件缺失、macOS 侧无绑定），材料里没有网络/SSH/远程日志的
任何路径；系统日志、panic log 落盘后如何在本平台取回，材料未
给出路径。
- **现状判定：只有材料未实证**（验收信号定义清楚、观察方式可行；
日志级证据缺口，见缺口清单）。

### 五关判定汇总（真机口径）

| 关 | 判定 |
|---|---|
| 1 固件 UEFI | 只有材料未实证 |
| 2 DarwinBoot | 只有材料未实证（通道机制有源码实证） |
| 3 XNU 内核 | **缺口** |
| 4 根卷挂载 | **缺口** |
| 5 桌面/用户态 | 只有材料未实证 |

**已有实证 0 关／只有材料未实证 3 关／缺口 2 关。**
（QEMU 维度的实证只覆盖第 1 关的另一套固件的文件发现，不计入上表。）

---

## 三症状 × 先收什么证据

### 黑屏（触发启动后屏幕全黑、无任何文字）
- 映射关：**第 1 关为主**，第 2 关通道前提（帧缓冲）连带嫌疑。
- 先收：①先走原厂通道自检——正常开机能否出厂商 splash、能否进
原厂界面（分开「机器/原厂固件活着」与「候选路径死了」）；
②触发候选启动后给屏幕拍照/录像留证（确认是真无字，而非 Stage
文字一闪而过）；③若原厂通道正常而候选路径全黑无字，结论只能记
「死在固件加载候选入口处，或 DiagDraw 的帧缓冲前提未成立」——
两者在现有通道下**不可再分**，如实记不可分。

### 卡加载（画面停住不动）
- 映射关：**第 2 关为主**，越过 `READY TO ENTER` 后转第 3/4 关。
- 先收：①拍下屏幕上**最后一行 Stage 文字**或 `BOOT FAILED
<Stage> <Status>` 全行——这一行直接点名死在哪个子步（读内核/
解析 ADT/内存图等）与 EFI 状态码，是全表性价比最高的一条证据；
②若最后一行已是 `READY TO ENTER`/HANDOFF 而画面此后不变：已过
第 2 关，死点在第 3/4 关，但两关无独立通道，**只能记「内核/挂载
段，具体不可分」**，不许猜是哪一关。

### 卡登录（到了登录界面进不去/反复回登录）
- 映射关：**第 5 关**（到登录界面即证明第 1–4 关已全过，定位时
不要再往前四关查）。
- 先收：①登录界面照片（确认是登录窗口本身，而非内核阶段的静止
帧缓冲画面——两者区别在有无可交互的输入焦点/光标闪烁，录像数
秒可辨）；②输入响应实测：磁吸键盘/USB 键鼠敲入时密码框有无
回显（分开「输入链没通」与「用户态服务卡死」）；③重启一次看
是否稳定复现到同一界面（对应第一版验收的重启项）。系统日志在
本平台无取回通道，卡登录的日志级定位是缺口（见下）。

---

## 缺口清单（共 6 条）

1. **XNU 早期日志与 panic 文本在真机上没有接收端**：
serial=3 预设的串口输出无物理串口可接（红线：不拆机、无焊接
UART），且该参数集经 Dot 裁定尚未接进 payload 参数路径。第 3
关因此无独立通道，第 4 关的失败文本连带收不到——首启若死在
内核段，只能得到「DarwinBoot 已交棒、其后不可分」的结论。
2. **DarwinBoot 屏幕通道有前提**：DiagDraw 依赖 ReadBootVideo 拿到
GOP 帧缓冲；帧缓冲交接若失败，Stage/`BOOT FAILED` 也不画，
第 2 关会与第 1 关一起变黑、不可分。
3. **根卷挂载路径未接通**：UFS/PMGR 集成未落地（native-ufs-root
已因前置未满足移除），本关在集成线落地前不是「证据不足」，
是「尚不具备可验状态」。
4. **原厂 UEFI 无日志通道**：Pad 原厂固件不向我方输出任何启动
日志；QEMU 的 EDK II 串口日志是另一套固件的证据，不可迁移。
5. **用户态无日志取回路径**：无网络绑定（射频固件缺失）、无 SSH；
系统日志与 panic log 落盘后的取回路径，现有材料未给出。
6. **DarwinBoot 本体从未在任何环境被执行**：QEMU 冒烟只做到文件
发现（Shell 列出 BOOTAA64.EFI），Stage 推进、DiagDraw 绘制、
Fail 路径均只有源码依据、无一次运行记录。

---

*出处索引：DarwinBoot.c @647ec86（darwinboot-src/src/device/…/DarwinBoot.c）；
board-sim-v2.toml 与 yudi-macos-bootargs-v1.md（rental-day/ 及 yudi-prep/）；
QEMU 串口日志与 summary（rental-artifacts-20261209/yudi-sim/dbtest/）；
Dot 裁定帖 7535224211、7541448144、7541494817（PR #2，账本 STATUS.md 同记）。*
