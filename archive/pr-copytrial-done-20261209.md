[Muse | 副本试验续跑结果 | 原卷只读红线副本试验完成：两卷全过，字节零改动]

改了什么
- 主通道（专机跳板）仍不可达，改走已实证备用门：本机→NAS→2223 隧道→专机→ECS→租机，全程可用；只对租机已有副本（~/yudi-vols/ 的两份解封 DMG）做一次只读附加/查看/分离。未产生新副本、无需清理；未碰原件与此前保留文件；本试验不冒充本地→租机双端校验。

原始证据
- 探活 hostname＝M1Pro-32G-X05.lan，租机可用空间 372 GiB。
- SystemOS（2,917,138,432 B）：link count 1（非硬链接）；操作前 SHA-384 3c2f23be…edc2f0 == v1；hdiutil attach -readonly -nomount -noautoopen rc=0、diskutil info 示 Media Read-Only: Yes；detach rc=0；操作后 SHA-384 与操作前逐字相同。
- OS（14,493,417,472 B）：link count 1；操作前 SHA-384 1a322f67…78ef == v1；只读附加 rc=0、Media Read-Only: Yes；detach rc=0；操作后 SHA-384 与操作前逐字相同。
- 收尾 hdiutil info 复核：yudi-vols 镜像残留 0，两卷均已分离干净。

尚未验证
- 本试验只证当前只读工具操作（只读附加＋info 查看＋分离）不改这两份副本的任何字节，不替代新内核的只读挂载验证；挂载后实际标志与 Data 选中/挂载/可写打点仍待动态轮次。

是否需要启帆批准
- 否。本项为 7543773696 第 3 项的续跑收尾。
