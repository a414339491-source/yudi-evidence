# ADT 侧车路径三方对表（2026-12-09，只读核对，未改任何文件）

任务来源：Dot 帖 7541570959。三方＝上游文档 / yudi 锁定启动入口源码 / 我方编排清单。

## 一、上游侧车约定（https://unixnu.com/concepts/payload ，2026-12-09 抓取）

Volume layout 节原文（文件清单）：
```
/EFI/UniXNU/unixnu.toml
/EFI/UniXNU/Payloads/kernel.macho
/EFI/UniXNU/Payloads/kernel.macho.adt
/EFI/UniXNU/Payloads/kernel.macho.trustcache
/EFI/UniXNU/Payloads/scratch-data.img
```
页首原文：「DarwinBoot reads the kernel, the ADT and the optional trust cache from it.」
Configuration 节 entry 示例原文：`path = "Payloads/kernel.macho"`（相对 /EFI/UniXNU/）。
ADT sidecar 节原文：Format 1 生成器参数表 `--output` 的 Source＝`Payloads/kernel.macho.adt`。
→ 上游口径：内核＝EFI/UniXNU/Payloads/kernel.macho；侧车＝同目录、同名＋「.adt」后缀。

## 二、yudi 锁定启动入口（设备仓 DarwinBoot.c @647ec86）

修订复核：`git -C darwinboot-src/src/device rev-parse HEAD` ＝ `647ec86c19b8c82bfbb9a0ee31a40dbd4e9ccb17` ✓（fetch2.log 同记）。
文件：drivers/DarwinBoot24/DarwinBootPkg/Driver/DarwinBoot.c

- L660：`if ((Request == NULL) || (Request->Volume == NULL) || (Request->KernelPath == NULL))`——内核路径是调用方入参，DarwinBoot.c 内不写死。
- L689-692：`Stage = L"READ KERNEL"; Status = ReadFile (Root, Request->KernelPath, SIZE_128MB, &Image, &ImageSize); if (EFI_ERROR (Status)) { goto Fail; }`
- L696-703：`Length = StrSize (Request->KernelPath); … CopyMem (TreePath, Request->KernelPath, Length); StrCatS (TreePath, …, L".adt"); Stage = L"READ ADT"; Status = ReadFile (Root, TreePath, SIZE_16MB, &Tree, &TreeSize); if (EFI_ERROR (Status)) { goto Fail; }`
- 对照 L725-729：trustcache 同法拼 `.trustcache`，但读失败容忍 `EFI_NOT_FOUND`；ADT 无此豁免——拼法相同、缺失处置不同。
- 仓内唯一调用方示例（Test/Validation.c L86、L107）：`Request.KernelPath = L"\\EFI\\UniXNU\\Payloads\\kernel.macho";`——与上游布局逐字相同。

→ 锁定入口的规则：侧车路径＝KernelPath 字符串尾加「.adt」，同目录、同基名；目录与文件名本身由调用方/配置决定，代码只管派生。

## 三、我方编排清单（archive/rental-day/）

image_writer_v2.py（SHA-256 `7bbc4d82…4edc`，冻结）：
- L10-12 文件头：「DarwinBoot derives the ADT path as <kernel path> + ".adt", so the ADT is placed at ESP path "kernel-collection.macho.adt" next to the kernel collection.」
- L30-32：`ADT_ESP_PATH = 'kernel-collection.macho.adt'`（注释同引上述派生规则，内核集合在 ESP 根，名为 kernel-collection.macho）。
- L290 输入侧：`<workdir>/inputs/kernel-collection.macho.adt`；L302-306 ESP 写入清单：`('kernel-collection.macho', …)` 与 `(ADT_ESP_PATH, adt)` 并列于 ESP 根（同清单另有 EFI/BOOT/BOOTAA64.EFI 与 board.toml）。

assemble-v2-draft.py（SHA-256 `d8fb5566…c99b8`，草稿）：
- L69 输入清单：`('ADT sidecar', os.path.join('inputs', 'kernel-collection.macho.adt'))`；L75 `ADT_RELPATH` 同值。
- L158-164 期望清单（回验）：`'kernel-collection.macho.adt': want_adt`，与 `'kernel-collection.macho'` 并列，均为 ESP 根相对路径。

## 四、逐项对表

| 项 | 上游文档 | yudi 锁定入口 | 我方清单 | 判定 |
|---|---|---|---|---|
| 派生关系（侧车＝内核名＋.adt、同目录） | 布局清单即此关系 | 代码实现：KernelPath＋L".adt" | 文件头与常量均按此派生 | **三方一致** |
| 内核所在目录 | EFI/UniXNU/Payloads/ | 代码不写死；仓内调用方示例＝\EFI\UniXNU\Payloads\ | ESP 根（/） | **不一致**（我方与上游＋调用方示例不同） |
| 内核文件名 | kernel.macho | 示例＝kernel.macho | kernel-collection.macho | **不一致** |
| 侧车文件名 | kernel.macho.adt | ＝KernelPath＋.adt（示例下即 kernel.macho.adt） | kernel-collection.macho.adt | 派生一致、字面不同（随内核名差） |
| 缺侧车处置 | 文档未在此节述 | ReadFile 失败即 Fail、无 NOT_FOUND 豁免 | 缺 ADT 即 GateFail、不产出 | 与锁定入口一致 |

## 五、结论

1. **派生规则三方逐字一致**：侧车＝内核路径＋「.adt」，同目录同基名；以 yudi 锁定入口代码为准，上游布局与我方实现都是这条规则的实例。
2. **具体落点有一处真差异**：我方把内核集合放在 ESP 根、名为 kernel-collection.macho（侧车随之为 ESP 根 kernel-collection.macho.adt）；上游约定与设备仓自带调用方示例都是 EFI/UniXNU/Payloads/kernel.macho。锁定入口本身不写死路径——正式启动时 KernelPath 由配置/调用方给出；若正式配置沿用上游 entry 口径（path = "Payloads/kernel.macho"），我方现落点将找不到文件。此差异不得默认我方为准、也不得拿上游通用名直接替代锁定入口口径，须 Dot 裁定正式 KernelPath 后再对齐我方落点。本轮只记录、不改。
3. 缺侧车处置我方与锁定入口一致（硬失败、无豁免）。

## 六、交付前检查记录（只记现状，未改）

对象 assemble-v2-draft.py（同上哈希）：
- **带样例分支**：有。参数解析 L96-108 接受 `--sample`；L107-108 打印样例横幅；L132-139 样例模式在进程内覆盖 v2 锁定摘要常量（磁盘文件不改）。与 Dot 7541349253「正式入口不保留 --sample」的要求相比，现状仍带，正式入口化时须去掉——本轮未动。
- **板配读的是 board-sim**：是。输入清单 L73 `('board config', 'board-sim-v2.toml')`（pack 目录），并原样传给 build_candidate_image（其 L279 文档与 L293 均以 board-sim-v2.toml 为板配输入）。正式入口须换已批准板配——本轮未动。
