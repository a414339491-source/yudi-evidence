# 一次重编开工包（临时 Data 路线）— 2026-12-09

状态：**只读汇总，未启动 CI、未制种、未重编、未改任何文件。**
指派：Dot B3 回归表（PR 帖 `7543539439`）「最先可做」项——只读收齐临时 Data 的
工具版本、允许输入、配置/绑定证据与此次唯一编译的验收表，供后续一次开工。
红线（同帖原文）：不得以生成假种子、旧内核硬塞或关闭原校验替代缺件。

本包范围：B3 表第一行「临时 Data＋正式 defconfig」的**一次合并重编**。
背景定案：现有锁定内核不含 Data 路线（绑定键零行、门控代码未编入），
重编列必需、等输入齐合并做一次（Dot 帖 `7542380255`、我方核对帖 `7542371122`）。

---

## 1. 工具版本表

### 1.1 CI 侧（内核编译——本次唯一编译的既有配方口径）

| 工具 | 版本／口径 | 出处 |
|---|---|---|
| CI runner | GitHub Actions `macos-26` | dot-ci7-workflow.yml L10（文件 SHA-256 `43abaeed…94`） |
| Xcode | **26.6**，配方以 `DEVELOPER_DIR=/Applications/Xcode_26.6.app/Contents/Developer` 钉住，并断言 `xcodebuild -version` 含 **Build version 17F113** | 同上 L16、L25 |
| clang | 断言 `xcrun --sdk iphoneos clang --version` 含 **clang-2100.1.1.101** | 同上 L27 |
| 内核线工具链门 | Xcode 26.6／17F113／clang-2100.1.1.101（RUNBOOK 正式候选停机点口径） | rental-day/RUNBOOK.md；STATUS.md |
| 已实证运行 | CI #7 Run `47992530037` 全线通过；再生 Run `48076843802` success（配方逐字复制、产物哈希与 CI #7 记录同长） | PR 帖 `7506936453`、`7538094811` 一线账目；我方 workflow SHA-256 `79f1978a…bce9` |

**租机 Xcode 与此门的关系（如实并列）**：租机现成 Xcode **27.2（Build 27B52）／
clang 2100.4.1.1**，与 26.6 门**不符**（STATUS.md 第 0 步验机行）。
既有口径（Tom 2026-12-08 定）：正计划内核不重编时，此门只挡本地重编后备路。
本次重编若沿 CI 路线跑，门在 CI 侧由配方断言满足；**若改在租机本地编，
工具链不合规**——编译地点未定，列为本部分缺口 1。

### 1.2 租机侧（已实测版本，2026-12-09）

| 工具 | 实测版本 | 角色 | 出处 |
|---|---|---|---|
| macOS | 27.2.1（Build 26B131） | 制种执行环境（**生成相关**） | data-gen-precheck §0（租机只读实测） |
| 系统 Python | 3.9.6（/usr/bin/python3） | 制种工具运行时（**生成相关**；与制种工具的兼容性**未实跑**、不下可跑结论） | 同上 |
| hdiutil／diskutil | 系统自带、在位 | 制种只读附加 OS 镜像（生成相关）；A2 两卷原生对照（验证相关） | 同上；PR 帖 `7541957956` |
| Homebrew | 7.0.20（/opt/homebrew，.pkg 官方 digest 验过） | 下列两件的安装通道（支撑） | STATUS.md；PR 帖 `7526717456` |
| llvm@18 | 18.1.8（8 工具逐个验版） | DarwinBoot 构建工具链（**编译相关——但编的是引导器，非内核；本次重编不重编 DarwinBoot**） | STATUS.md；PR 帖 `7526717456` |
| qemu | 11.1.4；EDK2 固件 `edk2-aarch64-code.fd` SHA-256 `47765fe3…94d` | 模拟文件发现（**验证相关**） | STATUS.md；PR 帖 `7527136085` |
| ipsw（blacktop） | 3.1.759 macOS arm64，二进制 SHA-256 `5c4cfcc9…8139` | 两卷 Range 取件／解封（**验证相关**） | PR 帖 `7535561758` 一线账目 |

**第 1 部分缺口：2**
1. 本次重编的**编译地点未定**：CI 路线工具链合门已实证；租机本地 27.2 不合门，二选一未裁。
2. 制种工具 × 租机系统 Python 3.9.6 的**兼容性未实跑**（工具 docstring 未声明最低版本）。

---

## 2. 允许输入清单

### 2.1 临时 Data 路线新增输入（逐项状态）

| # | 输入 | 状态 | 出处／说明 |
|---|---|---|---|
| 1 | Data 卷 UUID（固定／随机策略＋值） | **未定** | 前置盘点 T5；绑定链第一颗扣（见 §3） |
| 2 | macOS 线 defconfig 实体 | **未建** | 设备仓 configs/ 只有 iPadOS 份（yudi_ipados18_defconfig L54–57：MOUNT=y、UFS=y、UUID＝""空串）；CI 用的 `yudi_macos_probe_defconfig` 是 workflow **内嵌合成**、全文一行 CONFIG_XNU_CRYPTO_BOOTSTRAP、Data 键 **0 行**（帖 `7542371122` §1）。正式实体须含 `CONFIG_XNU_OWNER_DATA_VOLUME_UUID` **恰好一行**（§3 环 2）及 MOUNT 键 |
| 3 | Data 种子（.dbr） | **未制** | 制种工具在 core f383（make-macos-data-seed.py）；制种须 macOS＋root＋OS 镜像；无种子即被 check_data_input 拦停（payload.py L55–69；清单 ①-1） |
| 4 | data_gib 数值 | **未定** | 前置盘点 T4；临时路线不系真机几何，但仍须定值批准；禁搬 sheng 210/215 |
| 5 | 种子内容决定（skip-setup／预建账户／auto-login／keyboard-type） | **未定** | 前置盘点 T6；直接改变种子内容与哈希 |
| 6 | 板配 runtime／adt 键（data_seed_tool／data_gib／skip_setup；packed_data_ramdisk／persistent_data） | **未定版** | 板配只有草稿 board-macos-draft.toml（SHA-256 `f9501602…c7ed`），packed 未裁（前置盘点 T8） |
| 7 | chip_id（ADT 生成必需字段） | **未裁** | Dot 帖 `7535292115`：sheng 先例属实但不放行 yudi 适用性 |
| 8 | unique_chip_id 种子 | **未定** | 来源／持有人／授权交接未定；带外提供、按敏感件管理（ADT 验收 v1，帖 `7539881101`） |
| 9 | 正式 KernelPath 值 | **未定** | 规则已裁：正式配置的相对 KernelPath 为唯一真源（帖 `7541633081`）；值本身未定，落点对齐等它 |

### 2.2 既有锁定输入（复用条件）

| 输入 | 锁定值 | 备注 |
|---|---|---|
| OS 卷 DMG | 14,493,417,472 B，SHA-256 `40d8282e…e70` | 同时是制种原料（租机 ~/yudi-vols/ 在位） |
| SystemOS 卷 DMG | 2,917,138,432 B，SHA-256 `14330ed9…1f3` | — |
| IPSW | 钉住 URL（26C5035r），两卷 SHA-384 与 BuildManifest 对齐 | 见第 7 节账目（STATUS.md） |
| 源码钉子 | core f383c9fa、device 647ec86、sheng 1dea4c65、soc-seed e0030d06、mu_basecore cfb93724 | fetch-pinned 口径 |
| DarwinBoot24.efi | 32,256 B，SHA-256 `6336e05d…b2c10` | 本次**不重编**，作组装输入复用 |
| 内核基线（对照） | collection `52d6e3af…`（142,704,640 B）、native `966426e7…`（25,088,888 B） | 本次重编的对照基线；重编后由新摘要取代入账 |

**复用口径（B3 帖 `7543539439` 原文）**：
- 「若两卷摘要、EFI 和工具哈希未变，OS/SystemOS 原生身份 2/2、EFI 5/5 不重跑」
- 「GPT 样例 5/5、路径 4/4 作为机制证据，不把它们重计为正式验证」（§4 复用注明同此）

**第 2 部分缺口：9**（§2.1 九项全部未定／未建；§2.2 既有锁定输入无缺口。）

---

## 3. 配置／绑定证据链

逐环串联，每环给证据出处；链尾两环是现状未闭合处。

- **环 1｜UUID 先于一切**：Data 卷 UUID 定版后，种子带此 UUID 制成；
  UUID 编入 defconfig；内核构建；payload 收入同一种子。
  先后一句话：**UUID 定版 → 制种 → 编入 defconfig → 内核构建 → payload 收入**；
  换 UUID 必重编内核，同 UUID 换种子不必。
  〔configuration.md [payload.runtime]；make-macos-data-seed.py docstring L18；
  前置盘点 §3②〕
- **环 2｜runtime.py 打包期只比对不替换**：`bind_seed`（core f383
  `scripts/unixnu/runtime.py` L34–47）——非 kernel_build 路径下，种子 UUID 与
  已编译配置不符即报错 `Data seed UUID differs from the compiled configuration;
  rebuild the kernel with this seed`，**不改写配置**；只有 kernel_build 路径才
  允许替换，且 `re.subn` 要求 `CONFIG_XNU_OWNER_DATA_VOLUME_UUID=` **恰好一行**，
  count≠1 即报错 `runtime Data requires exactly one CONFIG_XNU_OWNER_DATA_VOLUME_UUID`
  （L42–45）。即：打包时临时塞 UUID 的路在代码层不存在。
  〔runtime.py L34–47 本轮本机只读复核；帖 `7542371122` §3、Dot 帖 `7542380255`〕
- **环 3｜锁定 defconfig 现为 0 行**：CI #7 与再生 Run 用的同一份合成
  defconfig 全文只有一行（CONFIG_XNU_CRYPTO_BOOTSTRAP），OWNER_DATA／
  DATA_VOLUME_UUID 相关键**无（零行）**——不是空串、不是占位；构建叠加的
  三个片段（macos.config、sm8475.config、common.config）OWNER 命中同为 0。
  按现配置真走到绑定步会直接撞环 2 的 count≠1 报错。
  〔帖 `7542371122` §1〕
- **环 4｜补丁门控宏未定义 → 支持代码未编入**：owner-data 补丁在 macOS
  补丁序列**第 12 行**、确实打入源码，但其代码以编译期宏为门
  （`#if defined(XNU_OWNER_DATA_MOUNT) && XNU_OWNER_DATA_MOUNT`，
  patches/xnu-12377/offline-owner-systemos-mount.patch L172 等）；本次构建
  宏未定义 → 整段编译掉。实物互证：两份锁定内核 strings 全量检索
  `OWNER_DATA` **0 命中**、认领入口符号不在、无编入 UUID 痕迹。
  〔帖 `7542371122` §2；补丁文件本轮只读复核〕
- **环 5｜payload 收入与缺件门**：种子以 `--data-ramdisk` 收入，拷为
  `Payloads/scratch-data.img`、启动配置写 initrd、报告记 data_ramdisk_sha256
  （payload.py L286）；`check_data_input` 无种子即停，持久路线同样必须给
  原始种子（payload.py L55–69）。此环从未以真实种子执行过（无种子存在）。
  〔data-route 清单 ①-1；前置盘点 §3②-5/6〕

**第 3 部分缺口：2 处未闭合环节**——①环 3 的落点不存在（defconfig 实体未建、
现行合成配置 0 行）；②环 4 的代码未编入现行内核（须靠本次重编解决）。
链条的规则与证据本身齐全，无第三处断点。

---

## 4. 此次唯一编译的验收表

照 B3 表第一行（帖 `7543539439`）抄成可勾选清单。

### 开工前核（缺项不开编）

- [ ] OS 版本一致性：目标构建 26C5035r／profile macos-27.3-26C5035r 与输入
  两卷锁定摘要对齐
- [ ] Mac 工具：编译工具链合门——Xcode 26.6／17F113／clang-2100.1.1.101
  （CI 侧配方断言；**编译地点须先定**，见 §1 缺口 1）
- [ ] Data 输入齐备：种子在位、data_ramdisk_sha256 入账
- [ ] UUID 与配置一致性：种子 UUID ＝ defconfig 中
  `CONFIG_XNU_OWNER_DATA_VOLUME_UUID`，且该键**恰好一行**

### 完成后核

- [ ] 编译符号：新内核实物 strings 检索——`OWNER_DATA` 命中、UniXNU 认领
  入口符号在、编入 UUID 痕迹在（检索口径对照帖 `7542371122` §2，
  注意排除原版 XNU 自带 APFS 符号等易混项）
- [ ] 两份内核摘要：collection 与 native 的新 SHA-256 与字节数入账，
  取代基线（§2.2）
- [ ] 严格预链接与解析：完整编译／最终链接／严格预链接／原版 DarwinBoot
  解析四门（CI #7 同款）
- [ ] 负对照：实际新输入**拒旧 UUID**（bind_seed 非构建路径对不符 UUID
  报错）、**缺件即拒**（无种子被 check_data_input 拦停）
- [ ] **不以样例证明能挂载**：内核认领／挂载属真机实证项（前置盘点 T10），
  本次编译验收不含此项、不冒充

### 复用注明

- GPT 样例 5/5、路径 4/4 是**机制证据**，不重计为正式验证（B3 原文）。
- 两卷原生身份 2/2、EFI 5/5：摘要与工具哈希未变则不重跑（B3 原文）。

**第 4 部分缺口：3**——验收表本身照 B3 定版无缺项；但「开工前核」4 项
当前只满足 1 项（OS 版本／两卷已锁），未满足 3 项：编译地点与工具未定、
Data 输入未齐、UUID 与配置一致性无从谈起（§2.1 的输入未到，验收无从启动）。

---

## 缺口汇总

| 部分 | 缺口数 | 内容 |
|---|---|---|
| 1 工具版本 | 2 | 编译地点未定（租机工具链不合内核门）；制种工具×Python 3.9.6 兼容性未实跑 |
| 2 允许输入 | 9 | UUID、defconfig 实体、种子、data_gib、种子内容决定、板配键、chip_id、unique_chip_id 种子、正式 KernelPath 值 |
| 3 证据链 | 2 | defconfig 落点不存在（0 行）；门控代码未编入现行内核 |
| 4 验收表 | 3 | 开工前核 4 项中 3 项未满足（工具／Data 输入／UUID 一致性） |

**最关键的一处缺口：Data 卷 UUID 未定（§2.1 第 1 项）。**
它是整条绑定链的第一颗扣：UUID 不定版，defconfig 的那一行写不下去、
种子无法按绑定口径制成、本次唯一重编开不了工；其余缺口（defconfig 实体、
种子、板配键）全部直接或间接等它先落。
