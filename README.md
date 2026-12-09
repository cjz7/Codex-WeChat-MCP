# Codex / WorkBuddy 微信 MCP：Windows 安装手册

> WorkBuddy 用户请使用 [WorkBuddy 部署手册](WorkBuddy部署手册.md) 与 [独立安装脚本](install-workbuddy.ps1)，无需安装 Codex。此接入方式仍为实验性，尚未完成端到端验收；旧 Release ZIP 不包含新增脚本。下文为 Codex 安装流程。

## 先了解

本包将本机微信 4.x 的聊天数据提供给**您自己的** Codex 账号。安装前，请确认您有权访问该微信账号及其中的聊天数据，并明确同意本机读取。不要把本包安装到他人电脑或使用他人账号。安装脚本要求 `-AcceptDataAccess`，以记录您的主动授权。

默认配置只向 Codex 开放 14 个读取、摘要、草稿和监控工具。实际发送消息、发送文件、朋友圈发布和确认发送工具均不在白名单内。摘要与回复草稿可能有误，使用前请自行核对。监控在 MCP 进程退出后停止。微信数据库只读，安装和卸载均不修改聊天记录，也不调整系统安全设置。

## 安装前准备

1. Windows 10/11，当前用户已安装并登录桌面微信 4.x。此项目曾在微信 4.2.1.11 上验证；其他版本请运行安装后的检查。
2. 安装 64 位 Python 3.10–3.13，并在安装器中勾选加入 PATH。可在 PowerShell 执行 `py -3.13 --version` 或 `python --version` 检查。
3. 安装并登录 Codex。电脑需要联网，安装脚本会从 Python 软件源下载依赖。
4. 将 `Codex-WeChat-Deploy.zip` 解压到您有写入权限的任意文件夹。不要从 ZIP 内直接运行。路径可以有空格或中文。

## 一键安装

打开解压后的文件夹，在资源管理器地址栏输入 `powershell` 并回车。执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -AcceptDataAccess
```

若 Python 不在 PATH，指定解释器：

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -AcceptDataAccess -PythonPath "D:\Python313\python.exe"
```

脚本会创建包内 `.venv`，安装依赖，检查微信运行和登录，备份已有 Codex 配置至包内 `.deploy-state\config.before.toml`，然后只合并微信 MCP 服务段。其他 MCP、模型、插件、个人设置会保留。`CODEX_HOME` 环境变量存在时会使用它；否则使用当前用户的 `%USERPROFILE%\.codex\config.toml`。可用 `-ConfigPath` 显式指定特殊安装位置。安装完重启 Codex。

**隐私提示：** `.deploy-state` 中的本地配置备份可能包含原有账号配置，不要分享安装后的文件夹或将其重新打包。微信解密密钥缓存由数据库读取组件保存在本机用户目录，绝不属于分发包。

## 检查

```powershell
powershell -ExecutionPolicy Bypass -File .\check.ps1
```

检查脚本确认依赖、微信版本与登录状态、Codex 配置中的 14 个白名单，以及 MCP stdio 握手和状态调用。它只打印状态，不打印账号标识、联系人和聊天内容。若检查失败，先打开并登录微信、重启 Codex，再运行一次。微信自定义存储目录由组件从当前用户配置、注册表和文档目录识别；若账号目录无法识别，请检查微信自身的存储设置和当前用户权限。

## 卸载与恢复

```powershell
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
```

脚本恢复安装前的微信服务段，保留安装后对其他配置的改动，然后删除包内 `.venv` 和 `.deploy-state`。如果安装后手动改过微信服务段，脚本会停止自动恢复，备份仍在 `.deploy-state\config.before.toml`，请先手动比较。卸载不会删除微信数据库、聊天记录和本机密钥缓存。请重启 Codex。

## 测试范围与限制

复制后的项目保留全部自动化测试。部署模拟覆盖不同用户名、含空格或中文的安装目录、新配置和已有配置的合并与恢复。原项目的微信 4.2.1.11 真实测试记录只证明原电脑上的运行情况；本包尚未在另一台真实 Windows 电脑完成端到端验证。当前构建环境无法运行标准 Python 的 `venv` 创建流程，因此全新虚拟环境的一键安装尚未实测成功。首次使用时请运行 `check.ps1`，并将结果视为目标电脑上的实际验证。

## 常见问题

- **找不到 Python**：安装 64 位 Python 3.10–3.13，或传入 `-PythonPath`。
- **依赖下载失败**：确认网络与 Python 软件源可访问，重新安装前先检查包内是否残留 `.venv`。失败时脚本通常自动清理未完成的环境。
- **微信未登录**：在当前 Windows 用户会话中打开桌面微信并登录，不要切换到其他 Windows 用户。
- **配置合并失败**：检查 `config.toml` 是否为合法 TOML；安装前的内容不会因 TOML 校验失败而写入。若 `.deploy-state` 已创建，先保留备份并排查。
- **找不到账号数据**：检查微信版本与微信客户端里的存储位置。不要关闭系统防护或复制他人的微信数据库。

开源许可和第三方依赖说明见 `LICENSE`、`src/wechat_mcp/VENDOR_DB_LICENSE.txt` 和 `THIRD_PARTY_NOTICES.md`。
