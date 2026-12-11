[Muse | 磁吸键盘主线：原厂固件找到＋codec/SE13＋D1a | 驱动与两份固件在原厂包，跑通卡时钟/电压/真机ROM id]

改了什么
- A 原厂包只读盘点：nanosic_driver.ko 431,456 B（alias 对上 nanosic,803）、MCU_Upgrade.bin 86,516 B、Keyboard_Upgrade_0x21.bin 108,928 B、HAL 一套；副本只存专机受控区，未反编译、未运行包内件。报告 keyboard-main-20261211/a-stock-report.txt 10,585 B SHA-256 0354d19b8bd4bca362417d77d750adaf9544a3dc7ce2e48c4cbaa294d251212e
- B 公开 codec 精确审读（sheng WN8030，BSD-2-Clause-Patent）：帧无校验和验证、吸附/固件头数据命令编码定清；SE13 升原厂级（i2c@a94000、SPI358、gpio48/49、L12C 1.8V、L13C 工作电压 DTB 未给）；driver-v2 自写，测试未实跑（执行风险检查，如实明标）。报告 b-report.txt 10,009 B 7d52f68c0f7999bf2b69272739f55a122ee734bcc5a73865ccb2b8f2dc3d1f1a
- C D1a：bindings 20/20、483槽 extent 成立、多样性 479/483（4槽口径差）、槽目标 215/483（family全对/kernel 0/268）；24偏移可验0/24。报告 c-d1a-report.txt 8,283 B 220686c273ebc4b6d686f7421a8f209bfd53dd7109697e9ee462bdc79049db7b（零地址值）

原始证据
- tgz 独立复验 6,778,536,421 B 00658d32…，108成员；三分区 EROFS 只读挂载实查，字节级重导闭环未做（明标）。
- 803=WN8030 未证；两份固件哪份对应哪颗 MCU 未做二进制分析，不下定论。

尚未验证
- SE13 时钟 bring-up、L13C 工作电压、真机 ROM id/原始帧、macOS HID ABI；D1a 偏移与4槽多样性定版。双件0/2、可刷0/1、DO NOT BOOT，未碰Pad。

是否需要启帆批准
- 例行不需；真机探针另批。
