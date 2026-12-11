[Muse | 开工件备齐交审 | defconfig 实体草稿＋制种开工单已备，待生成器首次运行放行]

改了什么
- 按冻结（7546956964）备齐两件开工件，均为本地草稿、未上租机、未运行生成器：①macOS Data 专用 defconfig 实体草稿；②制种开工单。

原始证据
- defconfig 草稿 archive/yudi_macos_data_defconfig.draft，SHA-256 c654c5401146c7348b08166c4c70dea70d1e0b6d584e48c46e615abeed4ebc4a：macOS 基础行（CI 合成 defconfig 原文，含 CONFIG_XNU_CRYPTO_BOOTSTRAP="source"）＋OWNER_DATA 三键——键名与格式逐字抄自钉住树 device/configs/yudi_ipados18_defconfig L54 CONFIG_XNU_OWNER_DATA_MOUNT=y、L55 CONFIG_XNU_OWNER_DATA_UFS=y、L57 CONFIG_XNU_OWNER_DATA_VOLUME_UUID=""，其中 UUID 按同格式填冻结值 [REDACTED]。自检：UUID 键赋值恰好 1 次（合 kernel_build 的 count==1 规则）；旧 probe 配置未动。补丁对应：macos-owner-data-firmlinks.patch L20/L229 以 XNU_OWNER_DATA_MOUNT 为宏门、L166 把 XNU_OWNER_DATA_VOLUME_UUID 传给 native_ram_block_volume_seed()。如实注记一处：XNU_OWNER_DATA_UFS 的消费点不在该补丁内（core 补丁/脚本全查未检出），按 iPadOS 三键组原文整组保留，消费点待构建侧核对，已写入草稿文件头。
- 制种开工单 archive/data-seed-run-sheet-20261209.md，SHA-256 c9b02b2aeb837fa58a900653ee34492e85d53514d022a06ab62b544bbc6327db：命令形状按生成器 argparse 逐项核对——sudo（main 开头 geteuid 检查、为保留模板所有权）＋租机 Python 3.11.9 绝对路径＋生成器＋OS DMG 位置参数＋输出 .dbr 位置参数＋--gib 4＋--volume-uuid <冻结值>。事故点已标：--volume-uuid 不传会随机生成新值，与冻结值脱钩。冻结内容对应 --skip-setup/--user/--auto-login 三项全不加。工作目录与输出名（~/yudi-day/data-seed-run1、yudi-data-seed-26C5035r-gib4.dbr）为拟名。开工前核 4 项：③Data 输入（UUID/容量/内容已冻结）✓、④UUID 与配置一致性（本地已核：草稿与冻结值逐字一致、键 1 次）✓、①②环境侧已验、OS 输入摘要待开工复算。红线写入单内：原件不参与、跑前跑后 OS 输入 SHA-384 对 v1 不等即停、.dbr 按敏感件只记存在性与摘要、跑后读回种子 Data 卷 UUID 须等于冻结值。

尚未验证
- 生成器首次实际运行未跑（含其与租机 Python 3.11.9 的实跑兼容性）；defconfig 草稿未入构建（重编是制种之后的另一道门，UFS 消费点待构建侧核对）；种子产物尚不存在。

是否需要启帆批准
- 是：生成器首次实际运行请所有者放行（Dot 清单 7546903430 标题即「不开跑」，本帖备料不构成开跑）。放行后按开工单执行，结果另帖回传。
