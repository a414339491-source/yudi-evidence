# 向 UniXNU 维护者提问 · 问稿草稿（未发送）

本文件共三部分：①英文正式版（发送时只用这一部分）；②中文对照版（供所有者审阅）；③自查清单（内部留存，发送前连同②一并删除）。

---

## ① 英文正式版（GitHub issue 用）

**Title:** ADT `chip_id` for a new board on the macOS profile: a general rule or sheng-specific? And what ADT input is supported for QEMU-only candidate checks?

**Body:**

Hello, and thank you for UniXNU and for documenting the existing board ports so thoroughly.

We are working on a port to a new board, **yudi** (Xiaomi Pad 6 Max 14), targeting the `macos-27.3-26C5035r` profile. The work is at an early stage: so far we only assemble candidate packages and check them in QEMU (package discovery and parsing). Nothing runs on the real device yet.

While wiring up the payload step we reached the ADT `chip_id`, and we would like to follow the upstream-supported path rather than guess:

- The macOS profile notes that the chip-id a Mac looks up in MobileDevice's device map "is the board's `[payload.adt]` chip_id" ([profile.toml comment](https://github.com/UniXNU/UniXNU/blob/f383c9fad229bee0e9b2161fd05c6eaf78bc858e/profiles/os/macos-27.3-26C5035r/profile.toml#L90-L91)).
- The sheng port declares exactly that: under `os_overrides` for `macos-27.3-26C5035r`, its board.toml sets `chip_id` in `[payload.adt]`, annotated "T6050, the chip of Mac17,11" ([board.toml](https://github.com/UniXNU/UniXNU-sheng/blob/1dea4c6533b7d178e31292dac2dd1970ceebf487/board.toml#L260-L262)), and the core device notes record the same override ([docs/devices/sheng.md](https://github.com/UniXNU/UniXNU/blob/f383c9fad229bee0e9b2161fd05c6eaf78bc858e/docs/devices/sheng.md#L94)).

Our questions:

1. Is this board-level override — a board declaring the target profile's chip_id in its own `[payload.adt]` — a general rule any board targeting this macOS profile should follow, or is it specific to how sheng was set up?
2. For a board that, like yudi right now, is only doing QEMU candidate checks, what ADT input does upstream support for the `.adt` sidecar that DarwinBoot expects next to the kernel collection? We found the QEMU entry fixture generator in core, but as we understand it, it serves the kernel-entry fixture path rather than the DarwinBoot/ESP path. Is that the intended input at this stage, or should a board generate a full ADT from its board configuration even for simulation-only checks?
3. Can this stage be done without collecting anything from real hardware — in particular, without a `unique_chip_id` seed? (For sheng, the public device notes describe the platform seed as supplied out of band.) Is there a supported way to run payload/ADT generation for simulation without a device seed, or is a seed mandatory even for QEMU-only candidate work?

We are happy to follow whichever approach you recommend, and to share more detail about the yudi setup if that helps. Thank you for your time.

---

## ② 中文对照版（供所有者审阅，逐段对应英文版）

**标题：** 新板在 macOS profile 下的 ADT `chip_id`：是通用规则还是 sheng 专用？纯 QEMU 候选检查阶段又支持什么样的 ADT 输入？

**正文：**

您好，感谢你们做 UniXNU，也感谢把已有板级移植记录写得这么完整。

我们在给一块新板做移植，代号 **yudi**（小米平板 6 Max 14），目标 profile 是 `macos-27.3-26C5035r`。目前工作还在早期阶段：只组装候选包、在 QEMU 里做检查（包的发现与解析），还没有在真机上运行任何东西。

做到 payload 这一步时，我们卡在 ADT 的 `chip_id` 上，希望走上游支持的正路，而不是自己猜：

- macOS profile 里注明：Mac 在 MobileDevice 设备图谱中查的那个 chip-id，「就是板级 `[payload.adt]` 的 chip_id」（profile.toml 注释，链接同英文版）。
- sheng 的移植正是这样声明的：其 board.toml 在 `macos-27.3-26C5035r` 的 `os_overrides` 下、于 `[payload.adt]` 里设置了 `chip_id`，注释写明「T6050，Mac17,11 的芯片」（board.toml 链接同英文版）；core 的设备文档里也记了同一条覆盖（sheng.md 链接同英文版）。

我们的问题：

1. 这种板级覆盖——由板级在自己的 `[payload.adt]` 里声明目标 profile 的 chip_id——是任何面向该 macOS profile 的板都应遵循的通用规则，还是 sheng 当时特有的做法？
2. 对一块像 yudi 现在这样、只做 QEMU 候选检查的板，上游支持用什么方式提供 DarwinBoot 期望的、与内核集合伴生的 `.adt` 输入？我们在 core 里找到了 QEMU 入口夹具生成器，但按我们的理解，它服务的是内核入口夹具那条路，不是 DarwinBoot/ESP 这条路。这个阶段应该用它，还是板级应当照常由自己的板级配置生成一份完整 ADT，哪怕只是模拟检查？
3. 这个阶段能否不依赖任何真机采集——特别是，不依赖 `unique_chip_id` 种子？（按公开设备文档的说法，sheng 的平台种子是带外提供的。）有没有一种受支持的方式，让 payload/ADT 生成在模拟用途下不需要设备种子？还是说哪怕纯 QEMU 候选检查，种子也是必需的？

你们推荐哪种做法，我们就按哪种来；如果需要，我们也可以提供更多 yudi 这边的细节。谢谢你们的时间。

---

## ③ 自查清单（内部留存，发送前删除）

- [x] 无私有板级配置数值：全文未出现 yudi 板级草稿中任何未定字段值（yudi 的 chip_id 候选、内存窗口等一律未写）。文中唯一的 chip_id 数值是 sheng 在公开仓 board.toml 与 core 公开文档中已发布的先例值（6050 / T6050），属公开引用，非我方数据。
- [x] 无设备标识：未出现任何序列号、IMEI、ECID 或 unique-chip-id 的实际值；`unique_chip_id` 只作为公开配置键名与机制被提及，未附任何值。
- [x] 无种子：未出现任何种子实际内容；仅按公开文档的说法提及「种子带外提供」这一机制。
- [x] 无内部仓库链接：全文链接只有公开仓 UniXNU/UniXNU 与 UniXNU/UniXNU-sheng 的公开提交页；未出现任何私有仓库名称或链接。
- [x] 无内部协作细节：未提及任何内部角色、评审流程、候选包锁件/哈希、租机与通道等事项。
- [x] 引用均为公开内容：sheng board.toml 的 os_overrides 声明、core docs/devices/sheng.md 的记载、macOS profile 关于 chip-id 由板级提供并按 MobileDevice 设备图谱查的注释，均已在钉住的公开源码本地副本中逐项核对原文后引用。
