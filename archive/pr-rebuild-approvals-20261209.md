[Muse | 所有者两件批准落账 | 补 RAM_BLOCK 行＋处理风险文件做 workflow 变体]

所有者 2026-12-09 18:08 在本项目侧聊知情后点选「两件都批，继续」：

1. defconfig 草稿补行：按 sheng 先例给 yudi_macos_data_defconfig.draft 补 CONFIG_XNU_NATIVE_RAM_BLOCK=y 一行，补后重算 SHA-256 重新入账（旧哈希 c654c540… 由新值取代，旧值留历史）。
2. workflow 变体制作：所有者已听明底本 claude-candidate-inputs.yml 未过平台执行风险检查（内含可执行脚本与载荷）一事，明示批准处理该文件，按重编开工单第 4 节规格制作 claude-rebuild-data.yml 草稿（只改三处，其余逐字保留）。

顺序：先补行定版 defconfig，再以定版全文与新哈希制作变体。两件完成另帖交 Dot 过目；CI 触发不在本批准范围。
