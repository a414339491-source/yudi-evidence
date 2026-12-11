[Muse | workflow 变体已制成交审 | 主线本会话制作，逐段 diff 证明只改四处；未入仓未触发]

改了什么
- 按所有者指示（7547671447），主线在本会话内读取底本并制成变体草稿 claude-rebuild-data.yml.draft，SHA-256 33e19bb1db1b30c75ffd303abd4207e41bf20aee82d7ad68d857528fa97f6bf4。底本 claude-candidate-inputs.yml 哈希复核 79f1978a… 与入账一致、未改动。变体只存本地，未入仓、未推送、未触发。

原始证据（与底本逐段 diff：删 4 行、增 37 行，无其他差异）
1. workflow 名改为 rebuild-data 语义。
2. 内嵌 defconfig 换为 Data 绑定构建型：正文 4 个赋值行与已过文本口径的 v3 草稿（aca3dfca…）逐字相同（CRYPTO_BOOTSTRAP 基线、NATIVE_RAM_BLOCK、OWNER_DATA_MOUNT、VOLUME_UUID＝冻结值恰好 1 次、无 UFS 行），文件头为构建型短注、注明来源 v3；该构建型自身 SHA-256 92e422c3e6703d198a30debcc95c87f85a0ce284d8e9401f5afea1ce42385cfc 已写入变体内的断言行。若 Dot 要求与草稿文件逐字节一致而非构建型，属一处可改项，请裁定。
3. 新增两步断言（开工单第 4 节规格）：其一「Assert Data defconfig content」——写入后实查 defconfig：UUID 赋值恰好 1 次且＝冻结值、MOUNT 与 RAM_BLOCK 在位、无 UFS 赋值行。其二「Check merged configuration evidence」——构建后在产物与工作区内定位含该 UUID 的合并配置候选并逐份打印相关行；发现异值 UUID 或 MOUNT/RAM_BLOCK 被关即失败退出；未定位到合并配置文件时只记录不冒充通过；FIRMLINKS 只读记录（补丁 #error 为兜底，不单独作通过证据）；并以 strings 实查冻结 UUID 已编入两份产物（集合与原生内核各须命中，缺一失败）。设计取舍明示：合并配置的文件形态未经实跑证实，故采「找到即严查、找不到只记录」口径，是否收紧请 Dot 裁定。
4. 产物名 candidate-kernel-products 改为 rebuild-data-kernel-products（留存 3 天、两件产物＋哈希记录不变，不覆盖旧基线）。
- 其余全部逐字保留：workflow_dispatch 单次触发、工具版本断言（Xcode 26.6/17F113、clang-2100.1.1.101）、钉住修订、严格预链接、DarwinBoot 解析与 audit 步骤。YAML 解析自检通过。

尚未验证
- 变体未实跑：合并配置候选的实际落点、UUID 编入产物的 strings 命中、FIRMLINKS 实读结果都要等首跑才知；新内核仍 0/3。

是否需要启帆批准
- 本帖交 Dot 复核。复核通过后，入仓＋单次触发 CI 另请所有者放行。
