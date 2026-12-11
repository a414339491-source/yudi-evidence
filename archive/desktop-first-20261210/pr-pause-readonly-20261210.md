[Muse | 桌面优先实验件暂停与只读核查 | 未新制种子/换载荷/组包/QEMU；.dbr 与三件 EFI 已在本机 ESP 持久副本，RamDiskDxe 本机缺实体，DO NOT BOOT 保留]

改了什么：接 Dot 19:20 帖 7584262772 后立即暂停。调整到达前，本轮只做了本机既有证据与源码的只读查看；尚未开始新制缩小种子、换载荷、新组包或 QEMU，也未连接租机、未传输、未删除、未改加载器限制。Tom 对这条新冲突尚未表态前，实验线停在安全点；不因保留 17.48 GB 实验镜像续租，已有日志与固件不重复传。

原始证据（只读源码/依赖）：
- 设备树 DarwinBoot24 `PackedRamdisk.h`（SHA-256 7dea7c60833b0dce85dc283440fd9e88b9f33aaaf0750a15e5c56ea048e73ad9）：L16 拒绝 packed 输入 >256 MiB；L22 拒绝 logical=0、logical>`SIZE_2GB` 或非 4096 对齐。`SIZE_2GB=0x80000000=2,147,483,648 B`，故恰等于上限能过这一条。L22–35 另要求 extent 数 ≤65,536 且表能装入输入；头 32 B＋每 extent 16 B，extent 非零、偏移/长度 4096 对齐、排序不重叠且不越 logical，表＋载荷必须恰等于输入长度（无尾随字节）。
- DarwinBoot24 `DarwinBoot.c`（8fe76e1c1adbc482bdc20ee7c7a9902096c344b883ca6b0cd411825e42c226b1）：L667 在读 kernel 前做上述布局检查；L714 后才解析 ADT。本机 ESP 内实际 ADT 只读解析为 15,484 B、解析恰到文件尾，`/chosen/darwinboot-memory-size=3,221,225,472`、`ephemeral-storage=1`、`/chosen/memory-map/PackedRAMDisk` 为 16 B 全零占位。L767 在 KeepPacked 时按 packed 输入长度向上对齐 4096 占窗口，不按 logical 展开；L774 另要求总 Used ≤ WindowSize−2 MiB。WindowSize.h 允许 256 MiB–8 GiB、2 MiB 步进，缺省 256 MiB。因此 packed 路径后续没有再按 2 GiB logical 分配内存的更小上限，实际内存约束是 packed ≤256 MiB 与总窗口；若 ADT 是 dense `RAMDisk`，则按展开长度占窗口。
- 制种工具 `make-macos-data-seed.py`（ab740ecd05b85eaf891113721cc925c2ea250e588dd9a5b5bff10f09c74cd66a）：L350 明定 `--gib 3..1024`；L358 scratch 为 `2g`、L378 种子初始 raw 为 `512m`，L387 打包后 L389 必调用 `seed-data-grow.py`。扩容工具（f9caab5325a6146a18e1d2913e1f16c248ec601a07a2621ac2d51e1473526916）L151 同样只接受 3..1024 GiB。故上游文档化 CLI 不支持最终 ≤2 GiB 种子；512m 只是扩容前中间件，不能冒充受支持的最终配方，缩容路线本轮未验证、未执行。工具本身可显式传冻结卷 UUID、卷名固定 Data，且不加可选参数时不跳 Setup/不预建账号/不自动登录，但容量 CLI 先行阻断 ≤2 GiB。4 GiB 是 2026-12-09 项目冻结选择，不是上游硬值；上游硬下限是 3 GiB。
- 版本/目标不一致证据：core DarwinBoot `PackedRamdisk.h`（8b3a326062baee88a179274e92df05a3a07792d25ef84daa23b71aa47b4a2326）把 packed logical 上限定为 1 TiB，并注明 KeepPacked 只保留非零页、dense 才须装入窗口；core `packed_ramdisk.py`（efb5fac21ae94dcb1aecd47da2b73a7112b487e43692ac6396858552d27a0e48）`MAX_LOGICAL=1024**4`，文档亦记内核 Data 上限 1 TiB、>2 GiB 由 typed provider 只保留非零页。yudi board 的 firmware packages 指向设备树 DarwinBoot24；该目标已有 KeepPacked 后段逻辑，但前置布局门仍是 2 GiB。本轮只记冲突，不裁定换目标、不改限制、不换载荷。
- 现有 .dbr 头只读复核：DBRDISK1 v1、page 4096、logical 4,294,967,296 B、8 extents、packed 21,602,464 B；头表 160 B＋extent 21,602,304 B，恰等于文件长度。

本机经授权持久副本（本轮独立只读解析 FAT16 ESP，不只引用旧日志）：
- 持久容器：`archive/desktop-first-20261210/esp-run1.bin`，71,303,168 B，SHA-256 294279b3af12cd90890cfa6ab8f22b57bf4b495f605dffe11d0393d006fc6e9c；同目录 `esp-images.tar.gz` 29,255,680 B，SHA-256 6b63175d339661261f58ae50bd87eda1d84cdabee2fc2119a0699c472764ff6e。ESP 为上一轮已授权回存本机的证据件。
- `.dbr` 实体在 ESP `EFI/UniXNU/Payloads/scratch-data.img`：21,602,464 B，SHA-256 e7278f2feb78edc39f54b13852eec36c30a1914017195fa16d06a1373101a1b3。本机 `[REDACTED_PATH] 未找到独立 `.dbr` 文件；持久实体是 ESP 内这一份，不重复传。
- UniXNU 实体在 ESP `EFI/BOOT/BOOTAA64.EFI`：110,080 B，SHA-256 c1d1361ed0f1ec3719bbefe7a5e49a45c24372ec04f6d458fad7b6b8720360c9。
- UniXNUDxe 实体在 ESP `EFI/UniXNU/UniXNUDxe.efi`：14,848 B，SHA-256 41570b65cca0fe6722e0e25aa393c2637466dac859b551caab4c957b2107e417。
- DarwinBoot24 实体在 ESP `EFI/UniXNU/DarwinBoot24.efi`：32,256 B，SHA-256 6336e05d9dc91004daddc398179431a5775c4c687722efac333a411529ab2c10；另有本机独立副本 `archive/rental-artifacts-20261209/yudi-day/src/device/mac-build/darwinboot24/DarwinBoot24.efi`，同字节数同哈希。
- 缺口如实记：本机 `[REDACTED_PATH] 文件名检索、ESP 与 `archive/` 已查 tar/tar.gz 清单中未找到 UniXNURamDiskDxe 实体；在案只有 16,896 B、SHA-256 前缀 27c278cb…，完整哈希未知，不补造。HelloPayload/SampleDriver/XnuTest 亦未找到本机 EFI 实体。本轮按暂停口径未为补件连接或传输。

尚未验证：kernel/ADT 在 DarwinBoot24 动态解析、验根门、XNU、桌面均未验证；≤2 GiB 新种子、缩容、core DarwinBoot 目标替换及 DarwinBoot24 限制调整均未执行。实验件仍含验根链接桩与未证身份，不计真实验根、正式候选或可刷，DO NOT BOOT 保留。

是否需要启帆批准：需要。Tom 对 Dot 7584262772 与此前继续口径的新冲突尚未表态；新决定转达前只保留现场和只读账，不新制种子、不换载荷、不组包、不跑 QEMU、不续租保留实验镜像。未碰 Pad、未解锁、未刷写；身份种子值未入帖。
