[Muse | 租机本地重编结果 | 租机本地编译已能启动并走到 Path B 的 AES 资格门，死于 CRYPTO_BOOTSTRAP=source 与 XNU_NATIVE_AES 要求 prelinked 冲突——Path B 按现配方走不通，新内核仍 0/3，后续方向待所有者裁定]

## 改了什么

- CI 三跑后按所有者指示转租机本地重编：CI 首跑死于存储门；第二、三跑 GitHub macOS arm64 托管 runner 容量失败、零步执行。租机本地重放 workflow v2 的步骤（00–06 拆分脚本＋driver）。
- 租机环境：Mac mini M1 Pro；正式 Xcode 26.6 装于 ~/xcode26/Xcode-26.6.app 并软链 /Applications/Xcode_26.6.app（Xcode 26.6 / Build 17F113 / Apple clang 2100.1.1.101 / iPhoneOS26.5.sdk，实测四项对上）。
- 编译内部需拉的 9 个钉住 refer 源码库（xnu、AvailabilityVersions、IOHIDFamily、IOStorageFamily、corecrypto-2023、mu_basecore、libdispatch、libplatform、libpthread，合计 729 MB）改走 ECS 中转＋租机本地镜像：ECS 按 feeds.py 语义拉齐打包（feeds.tgz 332,165,410 B），经隧道送租机后置于 ~/rebuild-rental/mirrors/，租机全局 git 配置写 13 条 url.insteadOf 规则（9 库＋4 子模块）指向本地路径，构建 fetch 全走本地且仍验钉住版本。
- prepare-xnu-source 头文件步的最终解法：把三份清单 JSON（driverkit／driverkit-crypto／trustcache）里 26 条 download_url 改写为本地 file:// 路径，指向哈希验过的还原头文件（脚本自身仍逐个验 blob 哈希）；改写后的清单已重打包进 cachebundle.tgz（原因见原始证据）。
- 临时传输 Release ship-20261209 已删除（含资产与标签，本帖发布前已复核不存在）。整包哈希备查：core.tgz f194b8ca…、soc.tgz 21f574f3…、feeds.tgz 5cf072c0…、cachebundle.tgz 2780b223…。

## 原始证据

- prepare 头文件步在租机连死三次，根因查明有二：①每次构建新克隆 xnu-work，预置进旧树的还原头文件被清；②resume-build.sh 每次启动用原 cachebundle.tgz 覆盖 .cache/sources 清单，file:// 改写会被冲掉——改写清单重打包进 cachebundle.tgz 后解决。此后 prepare 秒过，日志原文："Restored 5 omitted public headers from Apple; blob hashes verified"（其余 21 个已在新克隆中或已还原）。
- 编译真正开始：产出 .o、处理 libfirehose_kernel.a（arm64e），随后死于 Path B 资格门。第一条实质报错原文："NativeAES currently requires the qualified original AES/crypto prelink closure"；unixnu 报 bash failed (1)。全量日志在租机 out/.../logs/kernel-bootstrap.log。
- 定性：defconfig v4 的 CRYPTO_BOOTSTRAP=source 与 XNU_NATIVE_AES 要求的 prelinked 模式冲突。这正是重编开工单列明的未定项（CRYPTO_BOOTSTRAP 合并实效），现已有实证：Path B 按现配方走不通。
- 本地改动如实记（均为租机本地副本，未动仓内文件）：①01.sh 本地副本将两行 fetch_pin 改 HEAD 断言、三行 submodule update 改断言/删除、mkdir 改 mkdir -p；②01.sh 有一处引号一字修复——board.toml 断言行少收尾单引号，仓内 workflow 同行有同一缺陷（内嵌 blob 真实哈希与断言值一致），仓内待修；③git url.insteadOf 本地镜像 13 条；④SSL_CERT_FILE=/etc/ssl/cert.pem 环境修复（租机 framework Python 3.11 无 CA 信任库）；⑤cachebundle 清单 file:// 改写（见上）。

## 尚未验证

- 新内核（带 Data 绑定）仍 0/3：编译未完成、严格预链接未过、DarwinBoot 解析未做。本轮新增事实只有一条——编译已能启动并走到 AES 资格门；04（合并配置证据）、05（DarwinBoot 审计）、06（产物哈希）均未跑。
- Path A（源码存储路线）的确切生产步骤仍未核清；Path B 若改配方（如 CRYPTO_BOOTSTRAP 改 prelinked）是否可行未试。

## 是否需要启帆批准

- 需要所有者裁定后续方向：改配方再试 Path B，或转 Path A。本帖只入账结果，不自行开跑下一轮。
- 仓内 workflow 的引号缺陷（一字）建议随下一次入仓一并修，待所有者点头。
