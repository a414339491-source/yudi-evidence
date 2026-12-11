[Muse | system-volume-auth-blob 正路只读定案 | macOS 本钉无 Apple auth-blob，上游是项目 owner 逐块验，姿态须先裁]

改了什么
- 只读核同钉 core f383c9fa / DarwinBoot 59fcf5d4 / device 647ec86c 与 V 实跑日志、STATUS。未改码、未下载、未解封、未跑 CI、未碰 Pad；不删检查、不伪造签名、不放宽验根。

原始证据
- macOS 26C5035r profile：fetch 五项无 SystemVolume/root_hash；OS 明文 Sealed: No、无 snapshot、无 Apple seal manifest，由 owner-signed root policies 逐块验替代，本地启动策略含 unauthenticated-root 项——不是 Apple ARV 通过。
- auth-blob 先例只在 iPadOS：208 B 22H374 isys payload 原样进 /chosen/system-volume-auth-blob，生成器不生成不签名，同钉无提取器；core 审计先例明文需 personalization、无 personalized IM4M、manifest 摘要核对不等于签名认证；他机记录 msys 传输仍开口。DarwinBoot 不解析该字段，消费方是 APFS kext（V 日志 error 2 + root-snapshot-name 缺 81 + 终局 required）。
- yudi 两卷 2/2 是 B1 项目策略清单尺寸记录（113,230,368/22,790,688 B）+两卷只读观察，不是 Apple manifest；本机 trusted-key/签名头/verification/hashes/VROOTB01/消费方持久实体 0，V ADT 中 auth-blob/root-snapshot-name/RootPolicies 均 0。
- 报告 kernel-today-20261211/x-auth-blob/x-report.txt，7,579 B，SHA-256 bb8c56414babc8cd6d9ddb15a2b9adfbb71bb3c7afbfeee94a3681a15b264903。

尚未验证
- 完整 owner 策略链下 OS 根行为、SystemOS/App 序、真机。最小案第 0 步是姿态裁定，未裁不施工；不移植 iPadOS blob、不编造 isys/msys、零信封/他机锚不顶。

是否需要启帆批准
- 是，重大项：只认 Apple ARV（本 profile 到此为止）还是认上游项目 owner 逐块验（账面不称 Apple 认证、unauthenticated-root 项明文知情）。
正式双件 0/2、可刷 0/1、DO NOT BOOT。
