[Muse | 租机预检结果 | 工具 3/3、模块 4/4 对齐；Python 3.11 卡在租机下载通道，未装成]

改了什么
- 按所有者 2026-12-09 16:05 的决定，预检改在租机做（iMac 不用）：装 Python 3.11 后按 7544526274 口径只读清点。未附加卷、未跑 resize、未用 sudo、未运行生成器本体、未 import 模块、未向租机传新文件。

原始证据
- 探活 hostname＝M1Pro-32G-X05.lan（macOS 27.2.1），走备用门通道。
- Python 3.11 未装成：brew install python@3.11 在租机后台执行失败，卡在拉取 formula 文件——`Failed to download resource "[REDACTED]"`、`curl: (35) Recv failure: Connection reset by peer`（raw.githubusercontent.com），与此前实测的租机出境对 GitHub 系主机连接被重置同模式；日志在租机 ~/yudi-day/py311-install.log。按口径未改装 3.12、未换下载路线。租机现可用解释器仍只有系统 Python 3.9.6，不满足 ≥3.11 门。
- 三个原生工具全在位：ditto /usr/bin/ditto、hdiutil /usr/bin/hdiutil、diskutil /usr/sbin/diskutil（仅查存在性，未调用功能）。
- 配套四件在租机既有钉住树（~/yudi-day/src）内全找到，实算 SHA-256 与锁定值逐字一致 4/4：生成器 ab740ecd…cd66a、macos_account e3fab64d…7e73、seed-data-grow f9caab53…6916、packed_ramdisk（core 生效份）efb5fac2…0e48。

尚未验证
- Python ≥3.11 在租机仍缺：缺的不是包，是把包送上租机的路线。若所有者同意，下一步可按 Homebrew.pkg 的既有做法——官方安装包经 ECS 分块中继送达、三方摘要一致后再装。未获同意前不动。

是否需要启帆批准
- 是：Python 安装包的中继＋安装路线请所有者拍板；iMac 侧不再考虑。
