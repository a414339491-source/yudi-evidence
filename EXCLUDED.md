# EXCLUDED — 排除类别、件数与原因

> 只记类别与件数，不含敏感值、不抄被标记文件名。每件按第一道命中闸门计一次，故与 B 清单动作数不直接相加。

B 清单全量（237 件）：EXCLUDE 94、EXCLUDE_OR_REDACT_TO_CONCLUSION 14、REDACT 42、REVIEW 87。处置：EXCLUDE 与 EXCLUDE_OR_REDACT 一律不入；REVIEW 保守一律不入 archive（证据包原 7 件按定版保留，强词行整行替换后复扫）；REDACT 做值级脱敏且复扫干净才入，未被其他闸门排除者入仓 26 件。

| 类别 | 件数 | 原因 |
|---|---:|---|
| blacklist_top_tree | 18561 | 上游/克隆整树、工具运行时、安装包、原厂与内核类大件目录整排（darwinboot-src/ship/tools/agy-dist/py311/headertars/ship-stage/candidate-inputs/stock-v14/stage/sheng-touch-test） |
| blacklist_subtree_clone_or_binary | 756 | 克隆子树、fdtlib 宿主测试、固件/媒体/构建产物子目录整排 |
| extension_not_whitelisted | 414 | 二进制/镜像/系统卷/DTB/ADT/内核/固件/压缩分片/密钥证书/原始日志/图片/补丁/DTS/CI 等非白名单扩展名 |
| raw_dump_or_raw_output | 143 | 原始转储、原始输出、raw 路径件（含 GitHub API 转储主体） |
| executable_one_time_script | 105 | 一次性可执行脚本 .sh/.ps1/.bat（保守整类不入，含刷机/远程/取材脚本） |
| b_review_conservative | 51 | B 清单 REVIEW 保守一律不入 archive（认证代码/强词待签/命令提及/版本形等；未被更早闸门覆盖的部分） |
| workdir_open_archive | 50 | 本次整理工作区本身（只入经审成品文档，不整目录搬） |
| upstream_or_dts_reference_copy | 40 | 上游参考副本与 DTS/DTSI 文本副本（来源/许可不逐件证明） |
| sensitive_topic_code_path | 38 | 认证主题代码路径（桩/策略/补丁/组装类） |
| git_or_pycache_tree | 38 | .git 与 __pycache__ |
| auth_topic_code | 36 | 代码/配置触及认证主题 |
| device_or_image_write_code_path | 24 | 设备/镜像写入、解锁路径代码 |
| device_seed_or_disk_write_code | 20 | 代码/配置含设备命令、种子或磁盘写入词 |
| b_exclude_or_redact_conservative | 12 | B 清单 EXCLUDE_OR_REDACT 一律不入（未被更早闸门覆盖的部分） |
| unlock_command_card_or_runsheet | 9 | 解锁命令卡 / DO-NOT-EXECUTE / run-sheet 类 |
| apple_material_fetch_code | 8 | 取 Apple 材料的代码 |
| over_512kib | 7 | 单文件超过 512 KiB（大转储/清单只留报告结论） |
| b_exclude | 6 | B 清单 EXCLUDE（未被更早闸门覆盖的部分） |
| binary_nul | 4 | 含 NUL 的二进制文本名文件 |
| adb_fastboot_command_or_raw | 3 | adb/fastboot 命令或原始记录形态 |
| bypass_strong_nonnegated | 3 | 非否定语境强词（结论级之外） |
| raw_github_api_dump | 2 | 内容检出 GitHub API 原始转储形态 |
| internal_ledger | 1 | 内部账本原文（以 STATUS-public.md 策展摘要替代） |
| non_utf8 | 1 | 非 UTF-8 |

排除合计（第一道闸门口径）：20332 件。

专机：低敏候选 4 件已于 2026-12-11 补缺线只读回存、逐件敏感扫描（IP/序列号/身份/密钥 0，本机路径脱敏）后入 office/；探针原始日志 26 件与解锁演练残件 8 件默认不入；与本机同名同字节重复 11 件及 README 疑似同件 1 件无需回存。专机二进制/系统卷/身份/密钥不入。

绝不入：二进制、镜像、系统卷、DTB、ADT、内核、固件、工具、上游整树、密钥/种子/身份/IP 值；认证与签名强制的绕行步骤、补丁、代码与配置。
