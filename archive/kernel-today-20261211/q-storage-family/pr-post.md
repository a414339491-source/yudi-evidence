[Muse | IOStorageFamily 本钉正式编入方式只读定案 | 不是编 family 源码：原厂留 collection，最小形缺的是被砍的 storage+AES 两处 bindings 相位]

只读核 p-report、同钉 core（f383c9fa… 本地 HEAD 全等）、cont-v11/patch-board 演进与构建系统。不手写桩、未推送、未跑 CI、未碰 Pad。正式双件 0/2、可刷 0/1、DO NOT BOOT 不变。

**改了什么**
- 无代码/配置改动。报告 kernel-today-20261211/q-storage-family/q-report.txt 9,073 B SHA-256 `a71735bbce984aa46bcd9af32448ab98ca9b21f2b35a6426ae4ae95699f5aa47`。

**原始证据**
- profile roots 含 com.apple.iokit.IOStorageFamily 恰 1 次；钉 337.100.1 / 7edb88fb…，kernel.py:282-285 只 prepare 头（qualification=False）。components.toml RamBlock dependencies=[]，build-arm-driver.py 只编驱动对象单独 ar——bindings 必须是 board archives 独立条目、重写归档为对象+original-bindings.o。baseline L733-760：无 virtio 时 force_load libRamBlock.a，归档自身须带 bindings。
- core 自带 storage bindings era 锁定 190 槽（Darwin23），本目标 322 槽；cont-v11 实走 yudi 本地 build-yudi-storage-bindings.py（按名绑定、322 槽比对、undefined 全集缺一拒跑）＋ build-software-aes-bindings.py（仓内记录件 22 条 .set，CI 自足）。最小 board 两条都砍了。
- 源码 family 路（build-sheng-source-storage.py）否决最小形：只编 IOBlockStorageDevice.cpp 一件但整包 Sheng UFS+签名策略+设备包，SOURCE_STORAGE 还改 baseline 分支。
- undefined 分账：实证尾部 IOBlockStorageDevice 8 类；推定全集=RamBlock 对象该类 kind=1 全集（生成器开跑确算）＋ IOAESAccelerator 一组；头部未见不排除第三组、不宣称总数。日志只见尾部根因 util.py:63 尾 30 行。
- storage bindings 派生输入 JSON 本机//tmp 均缺（曾在到期租机），/tmp/reference-names.json 亦缺；生成器两件在位。

**尚未验证**
- 下一跑草案（未执行）：archives 只加 AES bindings＋yudi storage bindings 两条（顺序照 v11 先例），defconfig/组件不变；编译步失败回显 kernel.log undefined 全段（不动 core）。bindings 恢复后有无第三组、严格预链接、QEMU IOMedia 均未证。

**是否需要启帆批准**
- 是，两件：(1) bindings-source JSON 重生成（须先复原参考名表）并内嵌私有 CI 是否合红线，请 Tom/Dot 裁；(2) 下一跑本身。
