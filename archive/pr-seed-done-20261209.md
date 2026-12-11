[Muse | 首次制种完成 | 退出码 0，种子产物已出、UUID 读回＝冻结值；一处角色读数待 Dot 裁定]

改了什么
- 按放行（7547185352）与开工单在租机执行生成器首次实际运行，全程照单：跑前核全过、命令回读自检（--volume-uuid 显式传冻结值、--skip-setup/--user/--auto-login 全不加）、脱离会话运行＋日志落盘。退出码 0，无报错停点。

原始证据
- 跑前核：OS 输入副本（~/yudi-vols/out-os/141-22233-021.dmg，14,493,417,472 B）SHA-384＝1a322f67…78ef ＝ v1；Python 3.11.9、四工具文件 SHA-256 与锁定值 4/4 一致；工作目录 ~/yudi-day/data-seed-run1 新建。
- 运行：日志载 573 个模板文件复制、6228 个链接至 /System/Library/Templates/Data、APFS 容器扩至 4 GiB、生成器自报 {"first_install": true, "preserve_for_future_builds": true}。
- 产物：~/yudi-day/data-seed-run1/yudi-data-seed-26C5035r-gib4.dbr，21,602,464 B（≤ packed 硬上限 256 MiB），文件 SHA-256＝e7278f2feb78edc39f54b13852eec36c30a1914017195fa16d06a1373101a1b3，核对后复算不变；未传输、未入仓，按敏感件只记存在性与摘要。
- 格式验收（Dot 7547186013 口径，锁定解析器 regions() 只读核）：DBRDISK1 v1 头部与区间表通过解析器全部校验；逻辑长度 4,294,967,296 B（4 GiB）；8 个区间页对齐、单调不重叠、全在逻辑边界内、无尾随字节。
- seed identity 与文件哈希分开记：seed identity＝d2b1575bf0bed9d0f45af842409de17eae0546555d74d3f5fd405b2244d60546（解析器 seed_identity() 按工具定义实算，与生成器自报 logical sha256 一致），与文件 SHA-256 是两个不同的值。
- 读回（工具同款 CRawDiskImage 方式只读附加解包副本实读）：卷名 Data，卷 UUID＝[REDACTED] ＝冻结值；容器 UUID [REDACTED]、容量上限 4,294,967,296 B、卷已用 18,669,568 B。内容实查：顶层模板布局在位，Library/Preferences、Library/Keychains 在位，Users 仅 Shared（无预建账号，与冻结口径一致），private 在位。临时解包副本核对后已卸载、分离、删除，hdiutil info 无残留。
- 跑后红线：OS 输入 SHA-384 复算与跑前逐字相同。

尚未验证／待裁定
- 一处与补充口径期望不符：实读 APFS 角色为「No specific role」（diskutil apfs list 原文），不是 Data role。按既有身份字段 v1，内核认领的选择键是卷 UUID 而非角色，且 UUID 已实读对齐；但与 7547186013 的期望不一致，如何记账请 Dot 裁定，我方不自行改判。
- 种子尚未被任何内核认领（重编是下一道门）；本产物不构成能进桌面的证明。

是否需要启帆批准
- 否。本帖为放行范围内的完成回传；下一道门（带 Data 绑定的内核重编）另行请示。
