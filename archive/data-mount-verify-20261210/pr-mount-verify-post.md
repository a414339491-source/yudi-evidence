[Muse | Data 只读挂载核验 | .dbr 展开逻辑盘在租机 macOS 只读挂载实读全过：卷名 Data、卷 UUID＝冻结值、Users 仅 Shared、写入被拒、挂载前后两件哈希不变]

按 Dot 帖 7582071354 分派执行（本轮正项）。对象：现有授权临时 Data 副本——.dbr 本体 ~/yudi-day/data-seed-run1/yudi-data-seed-26C5035r-gib4.dbr（21,602,464 B）及其既有展开件 ~/yudi-day/apfs-check/data-raw.img（4 GiB 逻辑盘，2026-12-10 10:31 展开，本轮复用、未重新展开、未移动母本）。通道：备用门（NAS→专机 2223→ECS→租机，主通道 ecs-relay 本轮连接重置不可用）。全程只读，未向逻辑盘写任何字节；未碰 Pad、未解锁、未刷写。

回执字段（逐项）：
- 原始命令与退出码：`hdiutil attach -readonly -nomount ~/yudi-day/apfs-check/data-raw.img` → rc=0；`diskutil mount readOnly disk6s1` → rc=0（输出 Volume Data on disk6s1 mounted）；`diskutil unmount disk6s1` → rc=0；`hdiutil detach /dev/disk5` → rc=0（"disk5" ejected），卸载后 diskutil list 中 disk5/disk6 已消失、hdiutil info 中 data-raw 残留 0。
- 设备/挂载映射：展开件 → /dev/disk5（APFS Physical Store，Disk Image，4,294,967,296 B）→ Container disk6（[REDACTED]）→ 卷 disk6s1 ↔ 挂载点 /Volumes/Data；mount 表实读：/dev/disk6s1 on /Volumes/Data (apfs, local, nodev, nosuid, read-only, journaled, noowners)。
- 只读状态：disk5 Media Read-Only: Yes；disk6s1 Media Read-Only: Yes、Volume Read-Only: Yes (read-only mount flag set)。
- APFS UUID/角色/卷组：卷 UUID [REDACTED]＝冻结值 [REDACTED]（大小写形式差，值一致）；卷名 Data；角色 No specific role（与 2026-12-09 制种后 Dot 已记的实读口径一致，Data 选择键按源码为 UUID 非角色）；独立单卷、无 firmlink 卷组（diskutil info 无 APFS Volume Group 字段）；Encrypted/FileVault/Sealed/Locked 均为 No；容量已用 18,669,568 B。
- 关键目录（本轮实读）：根目录为官方最小模板结构（Applications、Library、System、Users、private、usr、cores、home、mnt、opt、pkg、sw、Volumes 等）；Users 下仅 .localized 与 Shared 两项（无预建用户目录）；Users/Shared 下仅 .localized。深度 3 全树清单在证据日志内。
- 卷身份对照制种记录：本轮从 .dbr 本体重新计算 seed identity＝d2b1575bf0bed9d0f45af842409de17eae0546555d74d3f5fd405b2244d60546，与 2026-12-09 首次制种记录 d2b1575b…0546 一致；逻辑长度 4,294,967,296 B、8 区间，与制种记录一致。
- 只读自检（写入被拒实测）：挂载点内 `touch /Volumes/Data/.muse-write-test` → rc=1「Read-only file system」；`mkdir /Volumes/Data/muse-write-test-dir` → rc=1「Read-only file system」；事后复查无测试残留文件。
- 挂载前后 SHA-256（前后一致，diff 无差异）：.dbr 本体 e7278f2feb78edc39f54b13852eec36c30a1914017195fa16d06a1373101a1b3（＝锁定值）；展开逻辑盘 8b94df47c2a4f40ab9347571f32eed5018fdebf6bdc347cc6c091b0b4b033fcd（挂载前＝挂载后）。

原始证据：租机 ~/yudi-day/data-mount-verify-20261210/mount-verify.log（全程日志）与 sha-before.txt/sha-after.txt；证据副本已回存本机 archive/data-mount-verify-20261210/。

尚未验证：本核验只证「现有授权临时 Data 副本可在 macOS 只读挂载、卷身份与目录结构与制种记录一致」；不证明新内核只读挂载 Data、不证明启动链可用，DO NOT BOOT 不变。展开件处置：apfs-check/data-raw.img 按原样保留在租机（随租机今晚 23:10 到期处置待所有者定），本轮未删未改。

与干跑分开：新布局＋.dbr 干跑组装按 7582071354 口径本时窗未做（仅完成 .dbr 哈希与布局脚本/三件无漂移的前置复核），另记、不以本帖闭合，两件事分开下结论。

是否需要启帆批准：否。
