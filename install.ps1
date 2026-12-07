param(
    [switch]$AcceptDataAccess,
    [string]$PythonPath,
    [string]$ConfigPath,
    [switch]$SkipWechatCheck
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not $AcceptDataAccess) { throw '请先阅读部署手册，并用 -AcceptDataAccess 明确授权此电脑上的微信聊天数据访问。' }
if (-not $IsWindows -and $PSVersionTable.PSEdition -eq 'Core') { throw '仅支持 Windows。' }
if (-not $ConfigPath) {
    $codexBase = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $env:USERPROFILE '.codex' }
    $ConfigPath = Join-Path $codexBase 'config.toml'
}
$ConfigPath = [IO.Path]::GetFullPath($ConfigPath)
$state = Join-Path $root '.deploy-state'
$venv = Join-Path $root '.venv'
if (Test-Path $state) { throw '检测到已有安装状态；请先运行 uninstall.ps1。' }
if (Test-Path $venv) { throw '检测到已有 .venv；为避免覆盖，请先检查安装目录。' }

if ($PythonPath) {
    $candidate = @(@{path=$PythonPath; prefix=@()})
} else {
    $candidate = @()
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        foreach ($version in @('-3.13','-3.12','-3.11','-3.10')) {
            $candidate += @{path=$py.Source; prefix=@($version)}
        }
    }
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) { $candidate += @{path=$python.Source; prefix=@()} }
}
$selected = $null
foreach ($item in $candidate) {
    if (-not (Test-Path -LiteralPath $item.path)) { continue }
    $result = & $item.path @($item.prefix) -c 'import sys; print(sys.version_info >= (3,10) and sys.version_info < (3,14) and sys.maxsize > 2**32)' 2>$null
    if ($LASTEXITCODE -eq 0 -and ($result | Select-Object -Last 1) -eq 'True') { $selected = $item; break }
}
if (-not $selected) { throw '未找到 Python 3.10–3.13。请先安装 64 位 Python 并勾选加入 PATH，或使用 -PythonPath。' }
Write-Host "Python: $($selected.path) $($selected.prefix -join ' ')"
$vp = Join-Path $venv 'Scripts\python.exe'
try {
    & $selected.path @($selected.prefix) -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw '创建虚拟环境失败。' }
    & $vp -m pip install --disable-pip-version-check --no-input "${root}[visual]"
    if ($LASTEXITCODE -ne 0) { throw '安装依赖失败。' }
    & $vp -c 'import mcp, pyweixin, wechat_mcp, screen_ocr; print("依赖导入通过")'
    if ($LASTEXITCODE -ne 0) { throw '依赖导入失败。' }
    if (-not $SkipWechatCheck) {
        & $vp (Join-Path $root 'diagnose.py') --brief
        if ($LASTEXITCODE -ne 0) { throw '微信环境检查失败；请先启动并登录微信。' }
    }
    & $vp (Join-Path $root 'deploy_config.py') install --config $ConfigPath --state $state --python $vp
    if ($LASTEXITCODE -ne 0) { throw 'Codex 配置合并失败。' }
    Write-Host '安装完成。请重启 Codex，然后运行 check.ps1。'
} catch {
    if (-not (Test-Path $state) -and (Test-Path $venv)) { Remove-Item -LiteralPath $venv -Recurse -Force }
    throw
}
