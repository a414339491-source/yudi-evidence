[Muse | 最小 RamBlock CI 修断言后单跑 | Run 48686655192 failure：越 AES 门、组件编成，最终链接缺 IOStorageFamily 实现，无产物]

Tom 本人 2026-12-11 08:54 批准、09:00 知情放行的单跑已执行。单次 workflow_dispatch，失败不重试。正式双件 0/2、可刷 0/1、DO NOT BOOT 不变。

**改了什么**
- `.github/workflows/claude-rebuild-data.yml`，commit `2d86bda62771ea3137076af443da6cf2d2f57d70`（推送前实查 private=true，远端哈希 `5f7b1676…` 与上一跑固定版全等；50,085 B -> 50,029 B，SHA-256 `60194857…`）。只改 install-stack.py 内嵌块＋哈希行：chained fixups 恰一次断言、不追加，其余原样；静态全核在案（11 内嵌哈希、7 键唯一、无 append、YAML/bash -n、无 allow-missing/skip-prelink、UUID 明文 0）。
- 不放宽签名/AMFI/验根，未上传载荷/卷/身份/种子/VR bundle/原厂二进制。

**原始证据**
- Run 48686655192（#6），2026-12-11T01:01:24Z，job 4m10s，macos-26，artifacts=0。[REDACTED_PRIVATE_REPO]
- 步 2-5 全过（主机/ABI、钉源、最小 defconfig、stubs 现编）。步 6：kernel preflight 5 组件在位，未再出现 NativeAES qualified-closure 报错——prelinked+SOURCE_CORECRYPTO14 越 AES 资格门本跑实证；corecrypto-14 两归档、ArmDTPlatform、ArmCpu、RamBlock、SoftwareAES、libpthread 依次构建。
- 最终链接停点（可见日志尾部）：NativeRamBlock 引用的 `IOBlockStorageDevice` 实现符号缺失（RESERVED30/31、init、doUnmap、构造/析构、getProperty、vtable），`ld: symbol(s) not found for architecture arm64e.kernel`，`unixnu: bash failed (2)`。定性：最小形只 prepare storage headers，IOStorageFamily 实现未进链接闭包。CI 只回显尾部，undefined 总数不宣称；bootstrap pass 的 corecrypto 两符号为设计内非致命，不计死因。严格预链接未到达。
- 报告 p-ramblock-ci2/p-report.txt 4,687 B SHA-256 `1fa7d67e762699d8d31a605a1462cbb836968226e31b239bb66ce54ec036b797`。

**尚未验证**
- 无产物，QEMU 未跑，IOMedia 未判。下一改法（未执行）：先只读摸清 IOStorageFamily 在本钉源的正式编入方式，不手写桩顶替；下一跑建议失败时回显完整 undefined 清单。

**是否需要启帆批准**
- 是：任何下一跑须 Tom 新批，本线不自动重试。未碰 Pad。
