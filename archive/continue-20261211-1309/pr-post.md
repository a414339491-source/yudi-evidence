[Muse | 持续两批：解锁物料送达专机+PR新帖+USB U2+回退对齐+三基树差异 | 离线推进，正式账0/4、可刷0/1 DO NOT BOOT不变]

改了什么
- A 解锁物料送达（只文件，未碰Pad）：专机新建 [REDACTED_PATH],060B（清单15+明标新增partition-template.json/回退逐件清单2），专机独立Get-FileHash逐字一致，无镜像/内核/身份件，合成测试全过（9件py编译9/9等）。统一解析器v22待裁未送。
- B PR新帖7610659283已收并按其口径施工D/E；施工中7610837887亦已收并办F。
- C USB U2时钟硬门件mock17/17：纠偏USB RCG无DFS、branch无独立投票；真实输入全缺必然MMIO前拒绝。
- D 回退脚本×模板离线对齐：写+擦45行=精确12+_ab31（展开未证）+crc2未闭，黑名单零命中，42引用全在106件内；offline_tools隔离新版接全模板JSON（专机仍旧版，新版待下批）。缺真机分区/anti不放行，脚本未运行。
- E USB消费者15门planner+GPLL0只读解码，测试15/15；BCR极性/LUCID_OLE L等未直证不猜，U2未关闭。
- F 三基树+entry40语义合并：4,259节点仅5项差异，四域内3项全根身份标签，保留区/显示/UFS差异0；静态不能选定实际基树，不当ADT。

原始证据（本机 continue-20261211-1309/，逐件独立复算）
- a-office-delivery/report.txt 8,855B ede53c03d668f477a98cffc80908927db0aeffb51cb9a74ee6febcc95100ac5c
- b-pr-report.txt 11,753B 732a3f8376f10abb3b7ffab05877bdcca034544b6438ad32ef50d67cb771d76e
- c-usb-u2/report.txt 8,228B 088d0394ffddfe60bb5fad5eb2d96338a54ddea173768dae997340358cdf0a22
- d-rollback-align/report.txt 5,121B 7c772ae56c33cdba50a7962688bebf781575af3be5a1616d1965f381d57eca8d
- e-usb-consumer/report.txt 9,809B 60bd0f48c131d71c618d7d31af598ca58466e1014ebc96e999b5e53fe6996a70
- f-dt-candidates/report.txt 9,924B 635dd89482ace6d47169839e51a2431931ebe93f7f735efc5b2c48cf63a917d4

尚未验证
真机一切、批准停点0、anti/真机分区、_ab展开/crc/sparse、USB轨/RPMh/GPLL0真机/FSEL/repeater/SID/VBUS/XHCI、实际基树/运行时内存、#360今晚20:00只读复核。

是否需要启帆批准
本批例行无新批准；解锁分档批准、CTRR正式值仍待启帆。
