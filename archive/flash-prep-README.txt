yudi 刷机准备区（Win11 专机 · 电脑端准备）
建立：2026-12-07
位置：[REDACTED_PATH]

本目录只是电脑端准备区。本目录的存在不授权任何刷机动作：
未解锁、未重启平板、未执行 flash / erase / lock。平板本体未动。

目录清单
========
tools\
  Google 官方 Windows Platform-Tools（platform-tools-latest-windows.zip，8,188,601 字节，原包保留）
  已解压至 tools\platform-tools\
  自检（离线、无设备）：
    adb      Android Debug Bridge version 1.0.41
    fastboot fastboot version 37.0.3-16887417
  专机既有工具（[REDACTED_PATH]
    adb 1.0.41 / fastboot 37.0.3-16887417 —— 既有即现行官方版，准备区留一份同版副本。
    来历（启帆 2026-12-07 说明）：该既有工具就是上次 Pad 降级时使用的官方工具，实战用过的同一套。
  自检日志：logs\platform-tools-check.txt
  未改全局 PATH，未安装任何系统驱动。

stock-recovery\   （官方线刷包已下载并验真，2026-12-07 启帆授权）
  机型：Xiaomi Pad 6 Max 14（yudi）；区域：中国（CNXM）；样机现装版本：MIUI V14.0.3.0.TMHCNXM（Android 13）
  官方回退包（Fastboot 线刷包）已落盘于本目录：
    yudi_images_V14.0.3.0.TMHCNXM_20230804.0000.00_13.0_cn_e44fe9dc5b.tgz
    6,778,536,421 字节；MD5 e44fe9dc5b90e94742411302fce37d78 与官方值逐字一致；
    来源为小米官方镜像 cdnorg.d.miui.com（主站 bigota 对专机出口 403）。
  同版本 Recovery 包（未下载）：
    miui_YUDI_V14.0.3.0.TMHCNXM_791c025ae6_13.0.zip（约 5.8 GB，MD5 791c025ae6fdb9834cf8635647fef174）
  partition-layout\ —— 自上述官方包提取的出厂分区布局参考（24 个文件＋解析报告 parse-report.txt）：
    gpt_main0-5.bin / gpt_backup0-5.bin / rawprogram0-5.xml / patch0-5.xml。
    解析结论：6 个 LUN、扇区 4096 B、六份 GPT 条目 CRC 全部有效、主备齐全；
    LUN0 放 super（11 GiB）与 userdata，LUN4 为 A/B 固件区（76 分区）。
    注意：包内 GPT 是出厂模板——userdata 末端、LastUseableLBA 与备份 GPT 位置由 patch*.xml
    在刷写时按真实盘容量（NUM_DISK_SECTORS）改写；本机真实总块数仍属解锁日实测项。
    本子目录是「出厂布局参考」，不是本机实测记录，不得混用。

candidates\   （空）
  暂无任何通过整机链接、预链接和根卷验收的 macOS 包。
  在三项验收通过前，此目录保持为空，不得放入未验收产物冒充候选包。

logs\
  platform-tools-check.txt —— 本轮工具自检记录。

特别标注
========
SystemOS 封装（141-22145-021.dmg.aea，2,483,027,968 字节，
SHA-256 00f80636bede8b709d0f6342ebefef3ec25ac43b3db03e544f4ccf692ada736d，
已下载并归入 [REDACTED_PATH] macOS 根卷校验用的原始输入，
**不是刷机包**，不得用于任何刷机或恢复操作。
