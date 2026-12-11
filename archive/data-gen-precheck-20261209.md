# yudi Data 生成前置盘点（2026-12-09）

状态：盘点 only。**未运行**制种工具、未运行初始化/安装入口、未生成任何种子、
未附加任何镜像、未动平板。指派：Dot 帖 7542190543（租机下一批第 2 项）。
底稿：data-route-requirements-20261209.md（9 项输入／绑定方式／持久两形态／8 条未证实）。

证据源（本轮本机只读复核，纯文本查看、未运行源码树任何脚本）：
- [core] archive/darwinboot-src/src/core @f383：
  scripts/make-macos-data-seed.py（docstring＋参数定义＋关键行号）、
  scripts/unixnu/payload.py（check_data_input L57–69、L156–162、L234、L286）、
  drivers/DarwinBoot/Test/packed_ramdisk.py（MAX_INPUT／MAX_LOGICAL L9–10）、
  docs/reference/configuration.md（[payload.adt] L197、[payload.runtime] L205–213）
- [租机] 2026-12-09 14:12 轻量只读查询（sw_vers／python3 --version／which／
  ls／df，未附加、未运行制种）

---

## 0. 租机环境实测（制种的执行环境一侧）

| 项 | 实测 | 备注 |
|---|---|---|
| macOS | 27.2.1（Build 26B131） | 制种工具用 hdiutil 自行只读附加 OS 镜像（工具 L102–121），属 macOS 专属动作 |
| 系统 Python | 3.9.6（/usr/bin/python3） | 工具为 Python 3 脚本、docstring 未声明最低版本；**未实跑，不下「可跑」结论** |
| hdiutil / diskutil | 均在位（/usr/bin/hdiutil、/usr/sbin/diskutil） | 本轮未调用 |
| OS 卷 DMG（制种原料） | 在：~/yudi-vols/out-os/141-22233-021.dmg，14,493,417,472 B | 与 A2 原生对照的锁定值一致；同目录另有 SystemOS DMG 与两份 .aea 原件 |
| 可用空间 | 372 GiB（/System/Volumes/Data，460 Gi 总量） | 对下文任何空间口径都不构成约束 |
| 管理员 | chuzu 可 sudo（本项目既有口径） | 制种工具硬性要求 root（工具 main：euid≠0 直接报错，理由是模板文件属主须保留） |

---

## 1. 临时路线（ephemeral：persistent_data 不设，ADT 带 ephemeral-storage）

| # | 必需项 | 归类 | 依据／现状 |
|---|---|---|---|
| T1 | OS 镜像（制种原料，与目标构建同一 OS 镜像） | **已有** | 租机 out-os DMG 在位（见 §0），哈希已入账 |
| T2 | 制种工具三件套（make-macos-data-seed.py＋macos_account.py＋packed_ramdisk.py） | **已有** | core f383 快照内实体俱在（材料层在手）；尚未部署到租机——部署是后续动作，不属缺件 |
| T3 | 制种执行（macOS＋root＋hdiutil 只读附加 OS 镜像） | **必须原生 Mac** | 工具本体即 macOS 口径（hdiutil、属主保留）；租机环境件已实测在位（§0），但动作只能在 Mac 上发生 |
| T4 | data_gib 数值（种子 Data 卷逻辑大小） | **缺批准输入** | yudi 专属值未定；临时路线下它不系于真机分区几何，但仍须定值批准；禁搬 sheng 210/215 |
| T5 | Data 卷 UUID 策略（固定 --volume-uuid 还是随机） | **缺批准输入** | 决定未做；值本身制种时才产生（见 §3 的确切动作与先后） |
| T6 | 种子内容决定（--skip-setup／预建账户／--auto-login／--keyboard-type） | **缺批准输入** | 无任何决定记录；直接改变种子内容与哈希、影响首启验收判定方式 |
| T7 | macOS 线 defconfig 实体（OWNER_DATA_MOUNT＋OWNER_DATA_VOLUME_UUID 落点） | **缺批准输入** | 实体不存在（只有 iPadOS 份且 UUID 空串）；且落定依赖 T5 的 UUID |
| T8 | 板配键落定（runtime：data_seed_tool／data_gib／skip_setup；adt：packed_data_ramdisk） | **缺批准输入** | 板配未定版、packed 与否未裁；packed 决定 payload 收入口径（--packed-data-ramdisk） |
| T9 | ADT 侧声明（RAMDisk／PackedRAMDisk 槽位＋ephemeral-storage=1） | **已有** | 机制层已有：generate() 随 payload 同次生成、非独立输入；前提（种子＋板配齐备）成立即自动对齐 |
| T10 | 内核接受性实证（内核认领种子发布的 Data 卷、firmlinks 落位） | **必须未来真机** | 运行时行为，离线不可验；临时路线无分区装配检查，但认领本身只能真机证 |

**临时路线计数：已有 3／缺批准输入 5／必须原生 Mac 1／必须未来真机 1（共 10 项）**

---

## 2. 持久路线（persistent_data=true，含临时路线全部项，另加下列 5 项）

| # | 必需项 | 归类 | 依据／现状 |
|---|---|---|---|
| P1 | userdata 分区几何（first_lba／last_lba／设备节点） | **必须未来真机** | 设备仓 [userdata] 段自注解锁后实测才落；现为空白 |
| P2 | data_gib 与持久窗口数值核算（避根镜像＋尾部 log-reserve 1 GiB） | **必须未来真机** | 公式在材料里（sheng 注释口径），但两个输入变量（yudi 根镜像大小、P1 几何）缺一不可算；数值最终仍须批准，主阻塞在真机变量 |
| P3 | log-reserve 取值（默认 1024 MiB 或改值）并落参数 | **缺批准输入** | 有默认值可循，但落进板配／启动参数须经批准口径 |
| P4 | 初始化入口与日常入口（[payload.install] 第二启动项带 data-reset=1；data-persist=1 只读验／=2 开写） | **缺批准输入** | 板配未建此项；我方现行参数集（board-sim v2 六项）无 data-persist／log-reserve |
| P5 | 候选镜像新增 userdata 分区（现镜像只有 ESP＋OS＋SystemOS 三分区） | **缺批准输入** | 镜像布局变更未批；且分区大小依赖 P1 的实测几何 |
| （含 T10 升级） | 内核装配检查实证（存储窗口装不进真实分区即拒绝） | **必须未来真机** | 即 T10 在持久路线下的加重形态：除认领外还要过「装得下」运行时检查 |

**持久路线计数：已有 3／缺批准输入 8（T4–T8＋P3–P5）／必须原生 Mac 1／必须未来真机 3（P1、P2、T10 升级形态）（共 15 项）**

---

## 3. 三件专列

### ① APFS 小试件（同批第 1 项）能证明与不能证明的边界

按其性质（租机上合成的小型 APFS 试件）划界，本盘点不预记其结果：

- **能证明**：原生工具链（hdiutil／diskutil／系统 Python）在该 macOS 版本上
  创建、附加、读取 APFS 容器与卷的行为口径；卷 UUID 的指定与读回一致性；
  若试件涉及 packed 格式，则 packed 编解码在原生环境的自洽
  （对照 packed_ramdisk.py 的边界常量）。这是**工具层**证据。
- **不能证明**：真实种子的内核接受性（认领走的是真内核＋写了 UUID 的
  defconfig，试件两者皆无）；UUID 绑定链的端到端成立（试件 UUID 不是
  编入 yudi 内核的那个值，链条一环未接）；持久窗口的装配检查
  （无真实分区几何）；真机 UFS 上的落盘行为；firmlinks 与首启登录
  行为。试件过 ≠ Data 路线过，只说明制种／读卷的工具口径在原生
  环境不缺件。

### ② 真实 Data UUID 绑定的确切动作（谁生成、何时编入、与种子的先后）

1. **先定策略**（决定项，T5）：固定还是随机。固定＝换种子免重编内核；
   随机＝每次制种换身份、必连带重编内核。
2. **生成**：固定路线由我方在制种前生成一个 UUID 值并入账
   （uuidgen／脚本 uuid4 同级动作，值是普通标识符、非种子敏感件，
   但按绑定件管理）；随机路线由制种工具运行时生成
   （--volume-uuid 缺省即「a new one」，工具参数定义原文）。
3. **制种**：以 `--volume-uuid <值>` 制种（固定路线），种子即带此 UUID；
   工具同时把模板内容按 KEEP／链接规则装入（工具 docstring）。
4. **编入 defconfig**：[payload.runtime] 机制——「The Data seed's volume
   UUID is written to CONFIG_XNU_OWNER_DATA_VOLUME_UUID」
   （configuration.md [payload.runtime] 节原文）；落点是 macOS 线
   defconfig 实体（T7，现不存在）。
5. **内核构建必须在 UUID 落定之后**：种子 UUID 与已编译配置不一致时，
   payload 构建停下并要求先做内核构建（底稿 ①-5）；且带
   OWNER_DATA_MOUNT 的内核无种子即被 check_data_input 拦停
   （payload.py L67–69，持久路线同样要原始种子）。
6. **payload 收入**：--data-ramdisk 收入同一种子，拷为
   Payloads/scratch-data.img、启动配置写 initrd、报告记
   data_ramdisk_sha256（payload.py L286）。

**先后一句话：UUID 定版 →（种子带此 UUID 制成）→ UUID 编入 defconfig
→ 内核构建 → payload 收入同一种子。种子可先于内核构建制成，但内核
构建绝不能先于 UUID 定版；换 UUID 必重编内核，同 UUID 换种子不必。**

### ③ 输出空间估算

| 对象 | 估算口径 | 数值／缺口 |
|---|---|---|
| 种子文件（packed 形态，payload 随行形态） | 硬上限＝packed_ramdisk.MAX_INPUT | **≤256 MiB**（packed_ramdisk.py L9）；逻辑大小上限 1 TiB（MAX_LOGICAL L10）与文件大小脱钩 |
| 种子文件实际大小 | 由 KEEP 集（private/、Users/、Library/Preferences/、Library/Keychains/）的非零内容决定，模板其余部分以链接代替不进种子（工具 docstring：模板约 0.8 GiB 不整拷） | 确数给不出——**缺变量：yudi OS 卷模板里 KEEP 集的实际非零字节量，从未量过**。参照量级：上游实例 3 GiB 逻辑种子打包 1.2 MB（底稿 ③），只作量级感、不作 yudi 数 |
| 种子文件（非 packed 形态） | 文件实占随非零页走、上界即逻辑大小 data_gib | data_gib 未定（T4），估算无从起 |
| 制种工作区 | 输入 OS DMG 14,493,417,472 B（租机现成）＋scratch 卷 **固定 2 GiB**（工具 L358 `new_volume(..., '2g')`，注释：scratch 装整个模板约 0.8 GiB）＋输出镜像（工具 L348：输出必须是不存在的新文件） | 已知部分合计约 16.5 GiB＋输出；租机空闲 372 GiB，不构成约束 |
| payload／候选镜像增量 | 种子拷为 Payloads/scratch-data.img 随 payload 走 | ≈种子文件大小（packed 时 ≤256 MiB） |

---

## 4. 汇总

| 路线 | 已有 | 缺批准输入 | 必须原生 Mac | 必须未来真机 | 合计 |
|---|---|---|---|---|---|
| 临时（ephemeral） | 3 | 5 | 1 | 1 | 10 |
| 持久（persistent） | 3 | 8 | 1 | 3 | 15 |

**最先能补齐的三项**（都不依赖真机、材料或环境不缺件，只差决定／落文件）：
1. **Data 卷 UUID 策略与值**（T5）：固定与否一经裁定、值一经生成入账，
   T7 与制种两边同时解锁——它是整条绑定链的第一颗扣。
2. **macOS 线 defconfig 实体**（T7）：iPadOS 份已有同构模板，只差建
   macOS 实体并留出 UUID 落点（值随第 1 项填入）。
3. **种子内容决定**（T6）：skip-setup／预建账户／自动登录／键盘类型
   一次定清——它直接决定种子内容与哈希，拖着不定则将来制出的种子
   也无法入账。
（支撑事实：制种环境一侧已实测不缺件——租机 macOS 27.2.1、hdiutil／
diskutil／Python 在位、OS DMG 在位、空闲 372 GiB；缺的全在上表
「缺批准输入」栏，不在环境。）

**仍必须等真机的项**：临时路线 1 项（T10 内核认领实证）；
持久路线 3 项（P1 分区几何实测、P2 数值核算的真机变量、
T10 升级形态的装配检查实证）。两路线的真机项都收敛到同一件事：
解锁后在真机上测几何、验内核接受性——离线盘点到此为界。
