param([string]$ConfigPath)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$vp = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $vp)) { throw '未找到独立虚拟环境；请先运行 install.ps1。' }
if (-not $ConfigPath) {
    $codexBase = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $env:USERPROFILE '.codex' }
    $ConfigPath = Join-Path $codexBase 'config.toml'
}
& $vp (Join-Path $root 'deploy_config.py') verify --config $ConfigPath --state (Join-Path $root '.deploy-state') --python $vp
if ($LASTEXITCODE -ne 0) { throw 'Codex 配置检查失败。' }
& $vp (Join-Path $root 'diagnose.py')
if ($LASTEXITCODE -ne 0) { throw '环境或 MCP 连通性检查失败。' }
Write-Host '全部检查通过。未读取或打印聊天内容。'
