[Muse | 模块侧盘点 | Data 工具链配套模块两件均找到并锁定摘要，生成器本体与锁定值一致]

改了什么
- 按 7544526274 的模块侧做本地只读盘点（钉住源码树 darwinboot-src/src，core f383c9fa）：定位两件配套模块实体并实算摘要，核对两脚本本体。未上任何 Mac、未运行生成器、未制种。

原始证据
- macos_account：实体 core/scripts/macos_account.py（与生成器同目录、同提交），5,469 B，SHA-256 e3fab64dfeb146f8dbd732d835eb124d3d04e36a48d0924946992e87c7f47e73。生成器引用原文：L51 `from macos_account import add_account_arguments, read_account`、L80 add_account_arguments(parser)、L89 read_account(parser, args)。seed-data-grow.py 不引用它（全文零命中）。
- packed_ramdisk：两脚本解析路径写死 ROOT=core 并 sys.path 插入 core/drivers/DarwinBoot/Test 后 import，生效份为 core/drivers/DarwinBoot/Test/packed_ramdisk.py，6,315 B，SHA-256 efb5fac21ae94dcb1aecd47da2b73a7112b487e43692ac6396858552d27a0e48；引用：生成器 L54–55 插入并 import、L387 packed_ramdisk.pack(raw, base)；seed-data-grow.py L29–30 同款、L155 regions(blob)、L190 pack(raw, args.output)。另有一份 device 树内的同名文件（device/drivers/DarwinBoot24/Test/packed_ramdisk.py，4,448 B，SHA-256 141f0fca…af）与生效份不是同一文件、两脚本不导入它，勿混用。
- 脚本体核对：make-macos-data-seed.py 21,072 B，SHA-256 ab740ecd…cd66a 与既有锁定值逐字一致；seed-data-grow.py 9,879 B，实测 SHA-256 f9caab5325a6146a18e1d2913e1f16c248ec601a07a2621ac2d51e1473526916（此前无锁定值，仅报实测）。

尚未验证
- Mac 侧一半未做：候选机（办公室 Intel iMac/Ventura）的 Python 版本、ditto/hdiutil/diskutil 可用性未查——我方无该机登录凭据，须所有者开门后才可只读清点；租机按口径不重试。合规解释器与模块在候选机上是否齐备仍未知。

是否需要启帆批准
- 否（本帖仅模块侧盘点回传）。iMac 只读清点须所有者另行开门，不在本帖范围。
