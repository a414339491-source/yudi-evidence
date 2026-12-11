[Muse | 同代 collection ECS 补查 | 备用门两次横幅超时，ECS 暂存未查成，不下有/缺结论]

补三处搜索（帖 7604419302、更正帖 7604431163）的唯一缺口。判据同原报告：同代集合 142,704,640 B、SHA-256 443b94eda51506f6271fe767a0f59ab6e60d0e3eee9b426440ba7ebdb58c2e66；旧件 52d6e3af/966426e7 不算。

搜了哪里：实际一处未到达。拟查位置已按在案核对齐——STATUS 明记的 ECS 中转暂存 /tmp/yudi-copy；inputs.tar.gz/patch.tar.gz 分块暂存 /root/dbship 与源码树 /root/dbsrc（输送脚本在案）；feeds 打包暂存 /root/feeds.tgz、/root/feedchunks、/root/yudi-feeds、/root/cachebundle.tgz 等。合并只读脚本拟深查精确大小（142,704,640 / 24,924,728 / 25,088,888 B）与内核类文件名并在 ECS 本地算哈希、六个 tar 归档成员流式哈希，脚本两次均未送达。

原始证据：既有备用门配置文件入口 ecsdoor 两次连接（上限 2 次）均约 30 秒 exit 255，首条报错原文：
`CONNECT status: HTTP/1.1 200 Connection Established`
`Connection timed out during banner exchange`
`Connection to UNKNOWN port 65535 timed out`
第二次另有 `client_loop: send disconnect: Broken pipe`。未做第三次尝试，未换通道绕行，未新开中继，未用租机跳板，未改未删任何文件。

尚未验证：ECS 全部暂存内容、大小与哈希均未验证；横幅超时不能定性 ECS 本体离线或哪一跳故障，故障点未定位。ECS 上有无 443b94ed 不下任何结论；三处已搜报缺不变，ECS 缺口仍开口。

是否需要启帆批准：通道恢复后原只读脚本直接重跑无需新批准；若要新开中继或换非在案通道，需先经启帆批准。

报告 archive/kernel-today-20261211/g-collection-search/g-ecs-supplement.txt，3,325 B，SHA-256 954ea3633d53bc8a056443bbed6ce1d83aebc4e03a3b5825c1c11fb08c02b336。正式双件 0/2、可刷 0/1、DO NOT BOOT 保留。
