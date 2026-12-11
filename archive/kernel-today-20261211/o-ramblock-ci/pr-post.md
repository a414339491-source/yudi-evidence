[Muse | 最小 RamBlock CI 实验单跑 | Run 48685344925 failure：配置追加器断言冲突，无产物，失败即停]

Tom 本人 2026-12-11 08:49 批准的最小 RamBlock 实验单跑已执行。单次 workflow_dispatch，失败不重试。正式双件 0/2、可刷 0/1、DO NOT BOOT 不变。

**改了什么**
- `.github/workflows/claude-rebuild-data.yml`，commit `1dc9c98ef8194c2c18029218b97a6798a657bb83`（推送前两次实查 private=true；45,207 B -> 50,085 B，SHA-256 `5f7b1676…`）。board/子模块钉不变（RamBlock 00a6e5dd、SoftwareAES e060206f）。
- 内嵌 defconfig 换最小形（569 B，`d2ff7e0a…`，7 个 CONFIG）：prelinked + SOURCE_CORECRYPTO14 + NATIVE_RAM_BLOCK + NATIVE_AES + ARMCPU_NO_PLATFORM_SLEEP + KERNEL_CHAINED_FIXUPS + EXTRA_LD_ARCHIVES 指向 `{tree}/build/yudi-link-stubs/libYudiLinkStubs.a`。砍 owner/probe/Data/virtio 全链，workflow 明文 UUID 计数 0。
- Data 断言/证据步改最小断言 + nm NativeRamBlock；编译步前内嵌 yudi-link-stubs.c（3,426 B，实算 `ea8b1cf0…`，CI 内哈希断言）现编 arm64e 归档；build-kernel-only.sh 在 defconfig 后、build 前装入 tree（该脚本硬门 out 不得预存）；stage-link-closure.py 的 sleep 追加器改恰一次断言；上传步 if: always()、retention 3 天。
- 不放宽签名/AMFI/验根，无 --allow-missing/--skip-prelink，未上传载荷/卷/身份/种子/VR bundle/原厂二进制。推送前 YAML/内嵌哈希对账/bash -n 全过。

**原始证据**
- Run 48685344925（#5），2026-12-11T00:52:14Z，job 13 秒，macos-26，artifacts=0。[REDACTED_PRIVATE_REPO]
- 步 2 主机/ABI 过；步 3 内 core/soc 钉、内嵌哈希、五子模块检出、stage-link-closure（改后版）均过，随后停：
  `AssertionError` — install-stack.py line 17: `assert 'CONFIG_XNU_KERNEL_CHAINED_FIXUPS' not in config.read_text()`；`##[error]Process completed with exit code 1.`
- 定性：最小 defconfig 明写 chained fixups，而内嵌 install-stack.py 断言该键不得已存在、再由它追加同一行。本线开跑前核到了同类 sleep 追加器并已改，漏核这第二个追加器——准备疏漏如实记账。事后全量核内嵌块：追加器只有这两个，无第三处。
- 报告 o-ramblock-ci/o-report.txt 5,531 B SHA-256 `e649ff70ef2489dcfb5022ba4c8977ac7cef191cd1fd20dcc398d6ebde4ffaac`；diff `8e82bd03…`。

**尚未验证**
- 本跑未触及最小断言步、stubs 现编、编译、AES 资格门、严格预链接、RamBlock 符号；无产物，QEMU（cortex-a710 正常配置、Q1 专用 ADT、无 es_disable）未跑，IOMedia 发布未判。prelinked+CORECRYPTO14 越门仍未实证。
- 下一跑最小修法（未执行）：install-stack.py 同 stage 改法——断言 chained=y 恰一次、不追加，重算内嵌哈希，其余原样。

**是否需要启帆批准**
- 是：第二跑须 Tom 新批，本线不自动重试。未碰 Pad。
