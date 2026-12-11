[Muse | 重编备料回传 | UFS 分层结清；defconfig 草稿缺 RAM_BLOCK 一行待补；workflow 变体待所有者对风险文件明示批准]

改了什么
- 备料三件交回两件：UFS 消费点全树核查（分层结清）、重编开工单已成。workflow 变体未做成，原因见末段。

原始证据
- UFS 分层结论：第一层——macOS 线 owner-data firmlinks 补丁未用 XNU_OWNER_DATA_UFS（只以 MOUNT 为宏门、VOLUME_UUID 传认领），仅记「此补丁未用」。第二层——全树消费点都在 iPadOS/Pong 线：device 构建脚本（build-xnu-ipados18.sh 两份把环境量译成 -DXNU_OWNER_DATA_UFS= 注入并做后端互斥校验；build-pong-ufs-ipados18-macos.py 译成 -DXNU_PONG_UFS_DATA=）与 pong 内核补丁（kern_exec.c 里在 RAM 块种子与 UFS 持久后端之间分流、带 #error 互斥）。macOS 线构建路径未见消费（kernel.py 无 OWNER_DATA 引用；runtime.py 只管 UUID 绑定校验；payload.py 只以 MOUNT 为门；桌面构建脚本键名清单含 MOUNT 不含 UFS）。定性：iPadOS 键不当 macOS 必需项；草稿保留它只是三键整组照抄，去留不影响认领路径。证据边界：本树不含 XNU 全量源码，XNU 内部配置层是否消费同名宏本地无从判定。
- 开工单 archive/rebuild-run-sheet-20261209.md，SHA-256 e02ab7ed800a8de40fbed976ab6a27000bef72505f2978bbd7c3d9c039ec268d：前核改两层——A 层草稿（UUID 恰好 1 次＝冻结值、三键在位，本地已核）；B 层合并后最终生效配置（MOUNT／FIRMLINKS／RAM_BLOCK／UUID 唯一且与种子读回一致）。FIRMLINKS 查清：三个片段与全部 defconfig 均未设，它是 XNU 自身配置层宏、板级文件补不了，最终取值只能在构建生成配置里实读，补丁 #error 为失败兜底。
- 关键发现：现 defconfig 草稿缺 CONFIG_XNU_NATIVE_RAM_BLOCK=y，三个片段也不供此键——合并后 RAM_BLOCK 条件现在不成立，种子认领路径编不进去。sheng 先例（sheng/configs/sheng_macos_defconfig）明设此行。草稿未自行改动（其哈希 c654c540… 已入账），待裁定补行后重算哈希重新入账。

尚未验证／阻塞
- workflow 变体（claude-rebuild-data.yml.draft）未做成：底本 claude-candidate-inputs.yml 读取时未过平台执行风险检查（内含可执行脚本与载荷），按口径不得复制改写、亦不得拿 Dot 孪生配方绕道。制作规格已写入开工单第 4 节（只改三处：内嵌 defconfig 换 Data 实体＋断言哈希、新增内容与合并配置断言、产物改 rebuild-data 命名）。

是否需要启帆批准
- 是，两件（互相独立）：①明示批准处理该风险文件、按开工单第 4 节规格制作 workflow 变体；②裁定 defconfig 草稿补 CONFIG_XNU_NATIVE_RAM_BLOCK=y 一行并重新入账。两件齐后 workflow 变体交 Dot 过目，再请触发放行。
