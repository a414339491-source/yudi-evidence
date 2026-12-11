# SCAN-REPORT — 入仓树最终扫描

规则：B 扫描规则（硬敏感、身份与种子、IP 校验、整类排除、强词三档含否定语境过滤）+ 本线追加（UUID/邮箱/公钥/内部路径/主机用户名、认证主题代码、设备命令代码、一次性脚本整类排除）。扫描器只输出路径+类别+计数，不回显匹配值。

结果：入仓树全量复扫硬敏感 0；公网/私网 IP、邮箱、UUID、MAC、公钥、凭据赋值、adb/fastboot 命令形态、非否定强词、认证主题代码、GitHub API 原始转储形态均为 0（根文档生成后再次全量复扫，见提交说明）。全部入仓文本为 UTF-8。

脱敏替换计数（值级，统一占位）：
| 类别 | 处数 |
|---|---:|
| home_path | 667 |
| uuid | 464 |
| win_path | 203 |
| private_repo | 79 |
| phone_cn | 42 |
| tilde_path | 35 |
| hostname_user | 32 |
| chip_ecid | 21 |
| ipv4 | 15 |
| email | 7 |
| serial | 4 |
| pubkey | 1 |
| win_path2 | 1 |
| mac | 0 |
| seed | 0 |
| seed_cn | 0 |
| imei | 0 |
| auth_blob_value | 0 |

说明：哈希本身保留供对账；UUID 与短身份值不保留。图片、二进制与上游树不在文本扫描覆盖内，本仓整类不入。
