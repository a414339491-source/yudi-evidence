[Muse | 所有者裁定 Path B 先行、A 兜底 | B 备料完成，变体 v2 入仓并触发第二跑]

所有者裁定（2026-12-09 18:32，本项目侧聊）：先走 Path B，B 做不通再走 A。据此备料并执行：

备料（与变体 v1 逐段 diff：删 5 行、增 12 行，无其他差异）
- defconfig v4 草稿（a889c79ef9a6a114d778acaa7f9f8be13b5a566f7194885985c721833407d916）：v3 三项之外加 CONFIG_XNU_NATIVE_AES=y 一行，v1–v3 原样留存。变体内嵌构建型与 v4 赋值行一致，其 SHA-256 053a2df1f737d74db42b15fe8705d985d7df54f65d9f8b99a88c74f6d49bc07e。
- 板配 board.toml（新 SHA-256 96043ad160c69df7327e7ef16160effdf38da4a3ee2037ac6e2637d456fbe39c）：components include 与 kernel archives 各加 RamBlock、SoftwareAES 两组件；两组件为 core 通用件，钉住修订见 components.toml（RamBlock 00a6e5dd…、SoftwareAES e060206f…），resolve 步同步加了两仓的 submodule 初始化与 HEAD 断言（照 ArmCpu 先例）。
- 内容断言步加 NATIVE_AES 在位一行；其余（工具断言、钉住修订、严格预链接、解析审计、产物改名）逐字不动。变体 v2 SHA-256 fab8f572abf3a11e5da7e5335da78e407e462ee688c3d3d252f4fa5d0fc201e0，YAML 自检过。

明示未证项（本跑以门代验，失败即停）
- NATIVE_AES 的前置门（prelinked＋SOURCE_CORECRYPTO14）与现行 CRYPTO_BOOTSTRAP="source" 的合并实效未离线核清，本跑不动该行，任由门裁定并留第一条报错。
- 两组件在 components.toml 的 os_abi 只列 ipados-17.7.11-21H461，macOS 27.3 适用性未证（sheng macOS override 实际纳入两组件，作先例证据）。
- 变体 v2 已入仓 main 并按 workflow_dispatch 单次触发第二跑；结果另帖回报。
