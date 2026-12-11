# A/B 裁定备忘 — Data 绑定内核重编（2026-12-10 00:53 所有者授权自裁）

## 门的机制（钉住 core f383c9fa，scripts/build-xnu-4k-baseline.sh）
- L200–206：XNU_NATIVE_AES=1 时，须 CRYPTO_BOOTSTRAP_MODE=prelinked 且 XNU_SOURCE_CORECRYPTO14=1，否则报 `NativeAES currently requires the qualified original AES/crypto prelink closure` 退出。step03f 即死于此。
- L606：CORECRYPTO14=1 且非 bootstrap 趟时，链接 build/corecrypto-2023/libcorecrypto_kernel_noasm-namespaced.a（test -f 把关）。
- L697–701：NATIVE_AES=1 时 force_load build/software-aes/libSoftwareAES.a；L733 起：RAM_BLOCK=1 且 SOURCE_STORAGE≠1 时 force_load build/ram-block/libRamBlock.a。

## 有效配置链（本板，board.toml config_fragments＋defconfig）
1. arch:configs/common.config（arm64e）：CONFIG_XNU_SOURCE_CORECRYPTO14=y。
2. soc:configs/sm8475.config：只有 ARMCPU／ARM_DT_PLATFORM／NATIVE_ARCH_TIMER，不碰 crypto 键。
3. os:configs/macos.config：**CONFIG_XNU_CRYPTO_BOOTSTRAP="prelinked"**（OS profile 本意即 prelinked）。
4. 板 defconfig v4 构建型：**CONFIG_XNU_CRYPTO_BOOTSTRAP="source"** —— 最后一层覆盖，把 profile 的 prelinked 改回 source，直接撞门。step03f 之死本身即为「defconfig 末层生效」的实证（raphael 记录同例：板 defconfig 重述可覆盖 fragment）。

## Path B 缺件核查（改配方）
- 唯一确定缺件：defconfig 那一行。v5 改法：CRYPTO_BOOTSTRAP 改 "prelinked"，并重述 CONFIG_XNU_SOURCE_CORECRYPTO14=y 保险（arch 层已有、链上无人关，重述零风险）。
- 实物闭包全在钉住树内：board archives 已含 build-corecrypto-14.py 两趟（普通＋--namespace）、component:RamBlock、component:SoftwareAES；prelink roots（OS profile）含 com.apple.iokit.IOCryptoAcceleratorFamily 与 com.apple.kec.corecrypto；XnuPrelink 套件已钉住。CI #7 已证同一 profile 的 prelink 闭包可过基线内核。
- XNU_NATIVE_AES 的 defconfig→env 映射已由 step03f 实证（触发的正是 AES 门而非 RamBlock 门）。
- 残余风险：NativeAES 对 IOAESAccelerator 的 ABI 适配（OriginalAESABI.h 自带 static_assert，编译期即验）；SM8475 复用同 ABI 的风险低（该类为苹果 kext、与 SoC 无关），跑一趟即知。

## Path A 缺件核查（源码存储）
- 四键之外，板级构建件整体缺失：core 只有 build-sheng-source-storage.py（sheng 专用），scripts/policies 只有 ipados 一套，yudi/macOS 无对应构建件与策略目录，须从零新备。
- SOURCE_STORAGE_TABLES="userdata" 依赖 userdata 分区几何，该几何仍未知（解锁后实测项）。
- 工作量与不确定性都远大于 B 的一行修正。

## 裁定
**先走 B**：新建 defconfig v5（不动已入账 v4），其余配方逐字不变，租机续跑。B 若撞到有实证的硬墙（prelink 闭包真缺件／ABI 断言失败且无正道修法），立即转 A 并在本备忘追记实证。
