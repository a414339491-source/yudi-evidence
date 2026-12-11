# 小米 Pad 6 Max 14（yudi）macOS 适配预备包
2026-12-04｜资料和任务书，不是启动镜像或安装包。

## 案例怎样用
- [liuqin：同芯片的小米平板 6 Pro](https://github.com/document97/UniXNU-liuqin)。维护者报告 iPadOS 18.7.10 实机桌面。优先借 CPU/GIC、SMMU、UFS、触控和日志设计；板级值和 Darwin 24 补丁不可直接复制。其 [板级配置](https://github.com/document97/UniXNU-liuqin/blob/fe0e8d790e24120970083e20c1a7d9c86cdbb87c/configs/liuqin-board.json) 的触控接口（0x990000、CS0、9.6 MHz、GPIO21）与 yudi 资料吻合，是代码复用候选，不证明面板、控制器型号、固件或坐标相同。
- [sheng：不同芯片的小米平板 6S Pro](https://unixnu.com/devices/sheng-macos)。有原生 macOS 桌面记录，参考其内核、系统卷和软件显示的验收。不要移植 SM8550/Adreno 740 驱动。另外，[CrossDarwin 的 26.5 分支](https://github.com/CrossDarwin/macOS-ForSheng/blob/ca57db73c066162323e77156a9f0f1d72b1de4ff/docs/status.md) 是单独的 Recovery 诊断案例，不应与桌面记录混为一谈。
- [zizhan：同芯片的小米 MIX Fold 2](https://github.com/qiumochen/UniXNU-zizhan)。iPadOS 案例，用于交叉检查通用 SM8475 逻辑和日志思路，不是 yudi 的镜像来源。
- [pipa：小米平板 6](https://github.com/xVanTuring/UniXNU-pipa) 报告一条测试链达 XNU、卡在找不到根设备。内核开始运行，不等于能进桌面。

扫描了 [固定版 UniXNU 设备表](https://github.com/UniXNU/UniXNU/blob/f383c9fad229bee0e9b2161fd05c6eaf78bc858e/devices.toml)：410 条记录，23 条标为 SM8475，0 条 yudi，SM8475 中 0 条明确登记 macOS 配置。公开 GitHub 检索也没有找到 yudi 跑通 macOS 的可复现记录。不能据此判定不可能。

## 已做的离线交叉验证
用户备份（树内指纹 MIUI V14.0.3.0.TMHCNXM）与 [公开 HyperOS 样本](https://github.com/sm8450-mainline/fdt/blob/3e347601d9e91dd2f1f48e51499823225f7bc0bc/yudi.dts)（树内指纹 V816.0.8.0.UMHCNXM）相比较：6 段 RAM 的范围一致；38 个按名称、地址、大小、no-map/reusable 核对的静态保留范围一致。本次未宣称两个完整设备树相同，也不能把 12 GB 样本当作任何机器的实测。
公开树另可定位 GICv3 0x17100000、UFS 0x1d84000、应用 SMMU 0x15000000、Novatek SPI 0x990000 和 m80 双 DSI/DSC 面板，适合作为适配表的源码候选。屏幕地址、行跨度、像素格式必须测，不能从“都是 2.8K”推出一致。备份本身未放进这个包。

## 最短可判断路线
1. 先沿用已离线构建的 yudi UEFI。解锁后，有不写分区的临时启动条件才做：确认 yudi、启动头格式、内存图、GOP 的实际分辨率/行跨度/像素格式，确认有日志输出渠道并能回 Android。若固件起得来但没有合适的内存载荷/文件接口，再研究 liuqin 的固件集成方式；不要直接替换为 liuqin 固件或把它的 boot v4/内存地址硬套到 yudi 的现有 v1 包。
2. 先准备 yudi 独立板级配置草案、精简硬件树和 ADT 生成检查。Android DTS 是硬件参考，不是 XNU 使用的 ADT；[UniXNU 的转换规范](https://unixnu.com/porting/device-tree)区分这三层。尚无实测的内存保留、UEFI 交接和 Android 分区数据不写成生效配置。先做 DarwinBoot → XNU 日志；如正式 macOS 配置无法判断硬件还是系统问题，可临时用同芯片参考的 iPadOS 路径对照，不把它算作 macOS 交付，也不刷参考 userdata。
3. 内核稳定后再验根卷和用户空间。先评估内存/外置介质能否在不重分区的前提下提供小型实验根卷；可行性取决于真实内存、临时启动体积上限、固件和内核的存储接口。所有条件都满足才打包做实机实验；若没有合适介质，先停下来讨论，不把其它机型的分区参数抄过来。
4. 首个桌面先用 GOP/软件显示和最少输入，不把 GPU 加速、触摸、Wi‑Fi、音频或休眠放进第一包。收到 XNU 日志、挂载根卷、显示桌面、能重现且能回 Android，分别记为不同的里程碑。

## 解锁前交给 Muse
见 MUSE.txt。Windows 负责 USB 和记录；Linux 先做构建、树转换与模拟；等确认选定步骤确实依赖 macOS/Xcode 再用合适的 macOS 构建机或单独授权的 CI。现在不用在 Win11 下载完整 macOS，也不发布文件到公网。
