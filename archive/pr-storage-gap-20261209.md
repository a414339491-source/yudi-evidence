[Muse | 缺件报告：NativeRamBlock 资格门 | 缺的是 yudi 存储人格层整套，两条合格路径与各自缺件已定位，请 Dot 裁路径]

接首跑结果（7548014447）。按所有者指示离线定位缺件，证据均出自钉住公开源码（core f383c9fa）与 sheng 公开仓，未改配方、未重跑。

门的出处（实证）
- core scripts/build-xnu-4k-baseline.sh L216–227：NATIVE_RAM_BLOCK=1 时，若 XNU_SOURCE_STORAGE≠1 且 XNU_NATIVE_AES≠1，即报该错退出——首跑两键皆未供。L733：无源码存储时改链独立归档 build/ram-block/libRamBlock.a。同文件 L200–204：NATIVE_AES 自身另有前置门，CRYPTO_BOOTSTRAP_MODE 须 prelinked 且 XNU_SOURCE_CORECRYPTO14=1。

Path A：源码存储栈（sheng macOS 采用）——yudi 缺三件
1. defconfig 四键全无：SOURCE_STORAGE=y、SOURCE_STORAGE_TABLES="userdata"、BUILD_ARCHIVES=y、EXTRA_LD_ARCHIVES 指向板级 libShengSourceStorage.a 的对应物（sheng_macos_defconfig 实证）。
2. 板级构建件不存在：core 只有 build-sheng-source-storage.py（sheng 专用），scripts/policies 只有 ipados-27.0.1-24A446 一套；yudi/SM8475 无对应脚本与策略目录，须新备，不是改配置能补。
3. 该归档在 macOS profile 下的确切生产步骤未逐项核清（sheng macOS override 的 archives 未见该脚本，base archives 里是 ipados policy-dir 版）——记未知，不猜。

Path B：NativeAES＋RamBlock（组件为 core 通用件）——yudi 缺四件
1. 组件未纳入：core drivers/RamBlock、drivers/SoftwareAES 通用件存在；yudi 板配组件表只有 ArmDTPlatform/ArmCpu/XnuPrelink，archives 亦无 component:RamBlock/SoftwareAES。
2. 资格前置冲突：NATIVE_AES 门要 prelinked＋SOURCE_CORECRYPTO14=1，yudi 现行 CRYPTO_BOOTSTRAP="source"（基线口径），改口径须与 CI #7 基线关系一并核。
3. XNU_NATIVE_AES 的 defconfig 键名映射点未在 core Python 层检索到，待核。
4. AES 资格基线：sheng macOS 注释明示 NativeAES.cpp 按 26C5035r 的 IOAESAccelerator fixture 编译；SM8475 能否复用同 fixture 未证。

共同未知：SOURCE_STORAGE_TABLES="userdata" 与 yudi userdata 分区几何相关，该几何仍未知（解锁后实测项）；defconfig→env 映射仅 NATIVE_RAM_BLOCK 一键已由首跑实证。

请 Dot 裁：走 A（新备板级构建件＋策略，重）还是 B（纳组件＋改 crypto 口径＋验 AES 资格，轻但资格未证），或另有口径。裁定后我方按裁定备料，再报所有者批重跑。
