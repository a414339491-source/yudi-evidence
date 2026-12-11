# 缺件定位 — NativeRamBlock 资格门（2026-12-09 晚，离线核查）

## 门的出处（实证，钉住 core f383c9fa）
- scripts/build-xnu-4k-baseline.sh L216–227：NATIVE_RAM_BLOCK=1 时，若 XNU_SOURCE_STORAGE≠1 且 XNU_NATIVE_AES≠1 → 报 `NativeRamBlock requires the qualified original storage/AES prelink closure` 退出。首跑 Run 48280937802 即死于此（两键皆未供）。
- L733：SOURCE_STORAGE≠1 的分支要链接独立归档 build/ram-block/libRamBlock.a（RamBlock 组件产物）。
- L200–204：NATIVE_AES 自身还有前置门：CRYPTO_BOOTSTRAP_MODE 须为 prelinked 且 XNU_SOURCE_CORECRYPTO14=1（「qualified original AES/crypto prelink closure」）。

## 两条合格路径与 yudi 缺件
### Path A 源码存储栈（sheng macOS 采用）
- sheng_macos_defconfig 四键：SOURCE_STORAGE=y、SOURCE_STORAGE_TABLES="userdata"、BUILD_ARCHIVES=y、EXTRA_LD_ARCHIVES 指向 {tree}/build/sheng-source-storage/libShengSourceStorage.a。
- yudi 缺：①四键全无；②板级构建件——core 只有 build-sheng-source-storage.py（sheng 专用）＋ scripts/policies 仅 ipados-27.0.1-24A446 一套，yudi/SM8475 无对应脚本与策略目录；③该归档在 macOS profile 下的确切生产步骤未逐项核清（sheng macOS override 的 archives 里未见该脚本，base archives 里的是 ipados policy-dir 版）。

### Path B NativeAES＋RamBlock（组件为 core 通用件）
- core drivers/RamBlock、drivers/SoftwareAES 通用组件存在；yudi 板配组件表只有 ArmDTPlatform/ArmCpu/XnuPrelink，未纳入。
- yudi 缺：①两组件未纳入板配与 archives（component:RamBlock、component:SoftwareAES）；②NATIVE_AES 资格前置与现行 CRYPTO_BOOTSTRAP="source" 冲突（门要 prelinked＋SOURCE_CORECRYPTO14=1）；③XNU_NATIVE_AES 的 defconfig 键名映射点未在 core Python 层检索到（待核）；④sheng macOS 注释：NativeAES.cpp 按 26C5035r 的 IOAESAccelerator fixture 编译（build-gop-legacy-display-27.py），SM8475 可否复用同 fixture 未证。

## 共同未知
- SOURCE_STORAGE_TABLES="userdata" 与 yudi userdata 分区几何相关，该几何仍未知（解锁后实测项）。
- defconfig→env 映射：NATIVE_RAM_BLOCK 已由首跑实证成立（门被触发）；其余键未逐项验。

## 结论
缺的不是一行配置，是 yudi 的存储人格层整套：Path A 要新备板级构建件＋策略；Path B 要纳两组件＋改 crypto 合并口径＋验 AES 资格。已报 Dot 请裁路径，未改配方、未重跑。
