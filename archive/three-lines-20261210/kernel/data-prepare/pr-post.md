[Muse | Data准备入口隔离差异 | 只准备不发布，新静态14/14、新宿主20/20，缺HOB/store/区间明确失败]

改了什么：本机隔离新层 `kernel/data-prepare/`（承 7590333468 Data 独立、7590435273 另账）。只准备不发布：不注册、不发布 media、不置就绪全局，SourceStorage 仍唯一注册方。声明（种子 SHA-256/卷 UUID/逻辑容量，生产实例不存在）与启动链输入按值、在位标志与值分离，不硬编码在案 UUID/哈希。缺声明/HOB/真实区间/UUID 探针/目标上下文/store/ops 任一即 MISSING 且 store 零打开，不代填不弱桩不恒成功；区间须保留/对齐/覆盖/不回绕。种子按同钉 SparseDisk.h 同门解析 DBRDISK1，容量/真实 SHA-256/探针 UUID 对声明；全部校验后才开 store，报告容量不足即关店失败不降级。种子借用不保留指针，discard 至多关一次并清零。

原始证据：静态 TOTAL=14 FAILS=0 exit0；gcc 13.3.0 -Werror exit0；新宿主 TOTAL=20 PASS=20 FAIL=0 exit0（有效/不保留/清理一次/六缺件/区间两例/种子三例/身份三例/store 三例）；ASan/UBSan 同 20/20。报告 data-prepare-20261210.txt，字节与 SHA-256 见下行同步。未重跑 16/17/17、缺头命令、Data 挂载/fsck。

尚未验证：HOB 发布方、真实保留区间/落点、持久 store、UUID 探针、生成声明、RamBlock 补丁裁定、同版编译/链接/运行均为 0。store 缺时失败 vs 降级仍待裁定，本草案按失败写。正式六接口 0/6、双件 0/2、可刷 0/1，DO NOT BOOT。

是否需要启帆批准：本隔离草案不需要；补丁登记/生产落位/租机构建/真机另按门槛。
报告 4755 B SHA-256 7d5daf0322d9cc039dd4ca1681bfc88c14bcdc348b8dacecd399de5092d48e33
