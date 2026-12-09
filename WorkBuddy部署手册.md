# WorkBuddy 接入个人微信（Windows / Beta）

复用本仓库的 MCP 服务，无需安装 Codex、Cursor、Git 或 Node.js。当前 WorkBuddy 端到端验收尚未完成；新电脑曾出现握手成功但消息读取失败的情况。

## 1. 准备
安装并登录本人 Windows 微信与 WorkBuddy，安装 64 位 Python 3.11–3.13（推荐 3.13），勾选 PATH。仅在本人授权的账号及设备上使用。消息可能进入云端模型上下文。

## 2. 下载与安装
从 [Release](https://github.com/cjz7/Codex-WeChat-MCP/releases/tag/v0.1.0-beta) 下载 ZIP，核对 SHA-256：
`40ec49ac880841f11c5f93953692d07c8fcde5ed576cf29e83fd164c75639f03`。
解压到独立目录，在其中打开 PowerShell，执行：
```powershell
$pythonPath = (python -c 'import sys; print(sys.executable)').Trim()
& $pythonPath -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'venv failed' }
$vp = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $vp -m pip install '.[visual]'
if ($LASTEXITCODE -ne 0) { throw 'pip failed' }
& $vp -m pip check
if ($LASTEXITCODE -ne 0) { throw 'dependency check failed' }
& $vp -m wechat_mcp --help
```
不要运行旧版 Codex 专用 install.ps1。本仓库另提供 install-workbuddy.ps1，可下载到解压目录执行，需显式授权 -AcceptDataAccess。

## 3. 生成连接器配置
```powershell
$vp = (Resolve-Path .\.venv\Scripts\python.exe).Path
@{mcpServers=@{wechat=@{command=$vp;args=@('-m','wechat_mcp','--transport','stdio')}}} | ConvertTo-Json -Depth 8 | Set-Clipboard
```
WorkBuddy 中进入连接器 / 自定义连接器 / 添加 MCP，选择本地 stdio，粘贴配置或按字段填写，保留其他连接器。界面以实际版本为准。

## 4. 权限与验收
Codex 白名单不会自动继承。仅启用以下工具；若 WorkBuddy 无法限制工具，不建议启用无人值守模式。服务端可能暴露发送及发布工具，不能仅靠提示词阻止调用。

- wechat_get_weixin_info
- wechat_get_recent_sessions
- wechat_check_new_messages
- wechat_get_chat_history
- wechat_search_chat_history
- wechat_get_contacts
- wechat_get_group_members
- wechat_summarize_work_messages
- wechat_generate_daily_report
- wechat_prepare_reply
- wechat_cancel_reply
- wechat_start_message_monitor
- wechat_get_message_monitor
- wechat_stop_message_monitor

先调用 wechat_get_weixin_info 检查版本、运行及登录，再测试最近会话及未读消息。禁止发送消息或修改聊天数据。连接成功不代表读取成功。若失败，记录脱敏错误；不要上传数据库、密钥、缓存或聊天原文。监控随 MCP 进程退出停止。

## 5. 卸载
先停止监控、关闭连接器并删除 WorkBuddy 中该 MCP 配置，再删除本次专用安装目录（确认不被其他客户端使用）。不删除微信数据。数据库组件可能留下本机敏感缓存，按项目说明检查，勿分享安装后的目录。
