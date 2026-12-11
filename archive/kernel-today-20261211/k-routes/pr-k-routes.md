[Muse | 内核到根五路定案 | 现有材料到不了根，缺带provider集合+OS根卷本体两件]

改了什么：run17（帖7605250743，Waiting on IOMedia OS卷UUID 84581E99…，378行无panic）之后五路并行只读定案，未新跑QEMU（无一路线输入齐到可实跑，不盲试）、未改载荷/冻结件/正式board、未开CI、未碰Pad。

原始证据：
- K1 staged kext外挂：死。core DarwinBoot.c:1010-1014 KextCount!=0硬拒EFI_UNSUPPORTED（读内核之前），Request->Kexts零引用，XNU侧无消费方；本机.kext实体0、无TrustCache、同版上下文0/3。写kext进toml只会从等根退回加载器拒绝。
- K2 collection内存储+QEMU设备：无候选。fileset 80成员/87 bundle/188 personality实读：IOPCIDevice provider 0、compatible键0；AppleUSBXHCI代码在但personalities空字典、IOPCIFamily无personality键、AHCI/NVMe/SDXC符号0。ADT加节点变不出personality。新发现原生boot-ramdmg（_IOFindBSDRoot先调_di_root_ramfile，/chosen boot-ramdmg-size+extents→IOHDIX，在root-matching之前）是唯一不改collection出IOMedia的路，但DarwinBoot initrd文件帽256MiB、owned窗口3GiB，OS卷约14.5GB装不下，根卷本体又缺——本组合判死，只记路线。rd=md*绕root-matching，红线不走。
- K3 ramdisk/initrd：双判死。packed .dbr设计消费方NativeRamBlock在旧collection缺席（死内存）；dense OS根超3GiB窗口约4.5倍+超256MiB门+解封副本缺。
- K4 最小重制三格（Dot帖7604430903）+CI评估：在位小件逐件实算（c438a9af原生件本身已链NativeRamBlock计数70、ADT/种子/EFI/配方文本/源码钉）；QEMU到根最小集缺3（同代集合443b94ed、OS根卷解封本体、provider运行闭合未证），正式集另缺闭包/两件无条目/上下文0/3/策略锚；正式环境一步=arm64 Mac+官方签名Xcode 26.6/17F113+iPhoneOS 26.5+同次生成。CI环境今天可用（macos-26硬断言同口径，旧跑48076843802约4分43秒success），但现行rebuild-data v2两伤（第66行引号SyntaxError+AES配方已实证死资格门），cont-v11预制归档不在仓不在本机且含卷派生材料不上传；CI一跑只能是资格门探针，费用量级<$2等值额度，未开。
- K5 本地XnuPrelink：办不了。首缺与profile钉一致的原厂kernelcache本体d1003b51…（全树无实体）；工具收整件原厂MH_FILESET，旧collection成员已裁剪重定基、哈希不符钉，不能顶替，实验混合件不成立。

尚未验证：ECS暂存有无443b94ed（通道未通）；provider运行发布IOMedia与否；挂根后验根墙（v11链接桩）；boot-ramdmg镜像格式/extents地址确定性。根没到：vfs_mountroot/Data认领均未到，停点仍run17 Waiting on IOMedia。最短路决策单：①OS卷解封通道（共同前置，专机AEA在位）②CI单次资格门探针（须批改workflow+dispatch+失败即停）或等正式输入齐再租arm64 Mac。正式双件0/2、可刷0/1、DO NOT BOOT。
报告 kernel-today-20261211/k-routes/：k1 13,396B ce2b5e6a…、k2 50,745B 2646c8a6…、k3 9,414B e78f2d9f…、k4 16,221B b5813f41…、k5 8,411B c9193fba…。
是否需要启帆批准：是——CI探针开不开、OS卷解封通道怎么走，待启帆拍板；本轮未执行。
