# UPSTREAM — 上游钉版登记表

> ⛔ DO NOT BOOT。只登记在案文本可证字段（cache-manifest-20261205、已公开 archive 报告、清点报告）；未读本地 .git/config，未抄任何凭据 URL。拿不到的字段明标「缺」，不猜。许可证在案文本未登记者一律标缺，复用前须查上游原文。
> 整树未入仓通用原因：第三方上游/克隆整树（含 .git pack、测试证书/密钥类文件、二进制与 DTS/DTB 副本），来源与许可未逐件证明；本仓只留钉版登记与我方报告结论。

## A. 缓存清单 8 源（2026-12-05，两路独立下载字节级一致，提交号以归档顶层目录名核对）

| 上游项目 | 公开来源（在案） | 钉版提交 | 哈希/登记（在案为截断式） | 许可证 |
|---|---|---|---|---|
| edk2-msm | GitHub edk2-porting/edk2-msm | e1952621f419f8db60ed28271264e1b5184c571d | zip 18,290,395 B / SHA-256 d6346c06…b41ae71；解压 1,423 文件 | 缺 |
| UniXNU (core) | GitHub UniXNU/UniXNU | f383c9fad229bee0e9b2161fd05c6eaf78bc858e | zip 18,266,801 B / 407b5c93…b51f7c42e；2,346 文件 | 缺 |
| UniXNU-liuqin | GitHub document97/UniXNU-liuqin | fe0e8d790e24120970083e20c1a7d9c86cdbb87c | zip 2,622,001 B / ec05c5c4…3d41ae71；注册表 revision 互证 | 缺 |
| uefi-liuqin | GitHub document97/uefi-liuqin | 494838392e9b0e04afe9e64669acb35b345d6e2b | zip 4,760,321 B / 3c6670ba…8cf197c488；1,055 文件 | 缺 |
| UniXNU-sheng | GitHub UniXNU/UniXNU-sheng | 279a5668eb4268dfbdc4f9ec607c4edb84263460 | zip 2,068,221 B / 4a593eec…0e37ae165；注册表 revision 互证 | 缺 |
| macOS-ForSheng | GitHub CrossDarwin/macOS-ForSheng | ca57db73c066162323e77156a9f0f1d72b1de4ff | zip 788,506 B / 36191dd6…c43d1399；351 文件 | 缺 |
| kernel_devicetree（只取 yudi 8 文件） | GitHub MiCode/kernel_devicetree | 150762e24d861fd07d5489f7be0bc35d5c24d455 | 逐文件 SHA-256 截断式见 archive/cache-manifest-20261205.md | 缺 |
| fdt（只取 yudi.dts） | GitHub sm8450-mainline/fdt | 3e347601d9e91dd2f1f48e51499823225f7bc0bc | 1,820,708 B / f5534a4a…e8425cc82b；同目录 DTB 只登记未取 | 缺 |

## B. 后续在案钉版（已公开报告文本；短哈希者全长缺）

| 上游/树 | 公开来源（在案） | 钉版提交 | 登记 | 许可证 |
|---|---|---|---|---|
| DarwinBoot | GitHub UniXNU/DarwinBoot | 59fcf5d493a579d1a8a81b758a06686ff23f3910 | 锁定基线报告在案 | 缺 |
| XNU | 缺（在案只记名与提交） | ac9718fb1af618d5ce8678d0dc6e8a58f252216f | 锁定基线报告在案 | 缺 |
| mu_basecore | microsoft/mu_basecore（core feeds.toml 在案） | cfb93724a06ff86ff5ba971413368a7809ee42a5 | darwinboot-src/src/mu 对应树整排 | 缺 |
| edk2（edk2-msm 实际 gitlink） | GitHub tianocore/edk2 | e7aac7fc137e247edad22f7ee53b9a1fba227397 | 父仓锁定 tree 下钻实核，非 .gitmodules branch 声明 | 缺 |
| edk2-platforms（实际 gitlink） | 缺（在案只记 gitlink 名） | 982212662c71b6c734b7578526071d6b78da3bcc | 同上 | 缺 |
| darwinboot-src/src/device | 缺（yudi 设备仓，在案未记公开远端） | 647ec86c19b8c82bfbb9a0ee31a40dbd4e9ccb17 | 报告复核 HEAD 在案；可能混我方改动，整树排 | 缺 |
| darwinboot-src/src/sheng | 缺 | 1dea4c65（短，全长缺） | fetch-pinned 口径；与 A 表 UniXNU-sheng 缓存钉版不是同一登记，不合并 | 缺 |
| darwinboot-src/src/soc（soc-seed） | 缺 | e0030d06（短，全长缺） | fetch-pinned 口径 | 缺 |

## C. 整排未钉版登记（清点在案，钉版/来源/许可证均缺）

- ship/（core+soc 重复克隆+压缩包）、three-lines 克隆子树与 fdtlib 宿主测试、display-input-build 的 d1-src/u1-src、sheng-touch-test：克隆树整排，官方来源与提交在案文本未登记，缺。
- 工具/运行时（QEMU、Python、platform-tools 等）：二进制整排；platform-tools 版本见 office/platform-tools-check.txt，其余版本登记以各报告为准，未在案者缺。
- 编译 refer 库名单（xnu、AvailabilityVersions、IOHIDFamily、IOStorageFamily、corecrypto-2023、mu_basecore、libdispatch、libplatform、libpthread）在案仅名单与合计，除 B 表已记者外各钉版缺。
