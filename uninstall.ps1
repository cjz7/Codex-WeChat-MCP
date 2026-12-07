param([string]$ConfigPath)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$state = Join-Path $root '.deploy-state'
if (-not (Test-Path $state)) { throw '未找到安装记录；没有执行卸载。' }
$record = Get-Content -LiteralPath (Join-Path $state 'state.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $ConfigPath) { $ConfigPath = $record.config }
$vp = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $vp)) { throw '虚拟环境缺失；请用 Python 3.10+ 手动运行 deploy_config.py uninstall。' }
& $vp (Join-Path $root 'deploy_config.py') uninstall --config $ConfigPath --state $state
if ($LASTEXITCODE -ne 0) { throw '配置恢复失败；未删除虚拟环境或备份。' }
# Only delete deployment-owned paths beneath this script directory.
$rootFull = [IO.Path]::GetFullPath($root).TrimEnd('\')
foreach ($name in @('.venv', '.deploy-state')) {
    $target = [IO.Path]::GetFullPath((Join-Path $root $name))
    if (-not $target.StartsWith($rootFull + '\', [StringComparison]::OrdinalIgnoreCase)) { throw '卸载路径越界。' }
    if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
}
Write-Host '卸载完成。微信数据库和聊天记录未触碰。请重启 Codex。'
