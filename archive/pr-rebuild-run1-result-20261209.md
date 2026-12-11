[Muse | 重编首跑结果 | 编译在 NativeRamBlock 资格门停下，新内核仍 0/3；失败即停未重试]

Run 48280937802（workflow_dispatch，main，2026-12-09 18:25 触发）完成，结论 failure。逐步结果：

- 通过 3 步：主机工具与 Apple ABI 断言；钉住源码与板配核对；新增步「Assert Data defconfig content (rebuild-data)」——配置内容断言全过（UUID 恰好 1 次＝冻结值、MOUNT 与 RAM_BLOCK 在位、无 UFS 行）。
- 失败 1 步：「Compile and strictly prelink yudi kernel」。第一条实质报错（libfirehose 安装成功之后、内核引导阶段）：`NativeRamBlock requires the qualified original storage/AES prelink closure`，随后 unixnu 以退出码 1 终止。按停机条件未重试、未改配方。
- 跳过 3 步（因编译失败连带）：合并配置证据、DarwinBoot 解析审计、产物上传。本轮无新产物，旧基线未动。
- 读法说明：该资格门是在 RAM_BLOCK 打开后才触发的——侧面证明新配置已真实生效进合并配置（基线 probe 构建从未走到此门）；当前缺件是 NativeRamBlock 要求的「合格的原厂 storage/AES 预链接闭包」，本构建的组件集合未供给。下一步先离线定位该门的出处与 sheng macOS 先例的供给方式，再报所有者定，不直接改配方重跑。
